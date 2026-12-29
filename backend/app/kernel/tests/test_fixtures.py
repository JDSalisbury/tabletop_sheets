"""Fixture tests: game data loads cleanly, repeatably, and holds no user data.

Files are found on their own (any JSON under a fixtures/ dir in BASE_DIR),
not through load_game_data's glob, so a file the command misses after the
fixtures move (RF-022..RF-025) fails these tests.
"""
import json
from collections import Counter
from io import StringIO
from pathlib import Path
from unittest import mock

from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

BASE = Path(settings.BASE_DIR).resolve()
SKIP = {"node_modules", ".venv"}
FILES = sorted(
    p for p in BASE.rglob("*.json")
    if "fixtures" in p.relative_to(BASE).parts[:-1]
    and not SKIP & set(p.relative_to(BASE).parts)
)

# Model names (any app label) that hold users or their data.
# Any name containing "character" (except mork_borg.characterclass) is also forbidden.
FORBIDDEN = {"user", "token", "gear", "weapon", "inventoryitem"}
# App labels whose tables hold tokens, sessions or admin actions.
FORBIDDEN_APPS = {"authtoken", "sessions", "admin"}


def records():
    for f in FILES:
        for row in json.loads(f.read_text()):
            yield f, row


def fixture_rows():
    """Rows per model label across every fixture file."""
    return Counter(row["model"] for _, row in records())


def db_rows(labels):
    return {label: apps.get_model(label).objects.count() for label in labels}


class LoadGameDataTests(TestCase):
    def load(self):
        call_command("load_game_data", stdout=StringIO())

    def test_fixture_files_are_found(self):
        # 10 today: 4 gamma_world, 4 mork_borg, 2 arc.
        self.assertTrue(FILES, f"no fixtures under {BASE}")

    def test_every_fixture_file_is_loaded(self):
        with mock.patch(
            "kernel.management.commands.load_game_data.call_command",
            wraps=call_command,
        ) as spy:
            self.load()
        loaded = sorted(
            Path(c.args[1]).resolve() for c in spy.call_args_list
            if c.args[0] == "loaddata"
        )
        self.assertEqual(loaded, FILES)

    def test_every_fixture_row_is_in_the_db(self):
        self.load()
        expected = fixture_rows()
        self.assertEqual(db_rows(expected), dict(expected))

    def test_loading_twice_keeps_the_same_row_counts(self):
        self.load()
        first = db_rows(fixture_rows())
        self.load()
        self.assertEqual(db_rows(fixture_rows()), first)


class FixtureContentTests(TestCase):
    def test_no_fixture_holds_users_tokens_or_characters(self):
        bad = []
        for f, row in records():
            app_label, name = row["model"].lower().split(".")
            if app_label in FORBIDDEN_APPS or name in FORBIDDEN or ("character" in name and row["model"].lower() != "mork_borg.characterclass"):  # a class is game data
                bad.append(f"{f.relative_to(BASE)}: {row['model']} pk={row.get('pk')}")
        self.assertEqual(bad, [])

    def test_no_fixture_model_links_to_users(self):
        User = get_user_model()
        bad = sorted(
            label for label in fixture_rows()
            if any(
                getattr(field, "related_model", None) is User
                for field in apps.get_model(label)._meta.get_fields()
            )
        )
        self.assertEqual(bad, [])
