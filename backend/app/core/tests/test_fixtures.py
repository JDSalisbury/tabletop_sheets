"""Fixture tests: game data loads cleanly, repeatably, and holds no user data.

Files come from the same FIXTURES glob load_game_data uses, so these
survive the fixtures moving (RF-022..RF-025).
"""
import json
from collections import Counter
from io import StringIO

from django.apps import apps
from django.core.management import call_command
from django.test import TestCase

from core.management.commands.load_game_data import FIXTURES

FILES = sorted(FIXTURES.glob("*/*.json"))

# Model names (any app label) that hold users or their data.
# Any name containing "character" is also forbidden.
FORBIDDEN = {"user", "token", "gear", "weapon", "inventoryitem"}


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
        out = StringIO()
        call_command("load_game_data", stdout=out)
        return out.getvalue()

    def test_fixture_files_are_found(self):
        # 10 today: 4 gamma_world, 4 mork_borg, 2 arc.
        self.assertTrue(FILES, f"no fixtures under {FIXTURES}")

    def test_every_fixture_file_is_loaded(self):
        out = self.load()
        loaded = [f for f in FILES if f"Loading {f.relative_to(FIXTURES)}" in out]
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
            if app_label == "authtoken" or name in FORBIDDEN or "character" in name:
                bad.append(f"{f.relative_to(FIXTURES)}: {row['model']} pk={row.get('pk')}")
        self.assertEqual(bad, [])
