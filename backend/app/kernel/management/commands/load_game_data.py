"""Load every game's reference data (origins, gear, cards...) from JSON.

Fixtures live in games/<game>/fixtures/*.json (core/fixtures/<game>/ until
that game moves). They hold game data only,
never users or their characters. Loading is safe to repeat: rows are
matched by primary key and overwritten.

Refresh the JSON after changing game data in the DB:
    python manage.py dumpdata gamma_world.alphacard --indent 2 \
        -o games/gamma_world/fixtures/alpha_cards.json
"""
from pathlib import Path

from django.core.management import BaseCommand, call_command

APP = Path(__file__).resolve().parents[3]  # backend/app


class Command(BaseCommand):
    help = "Load game reference data from games/*/fixtures and core/fixtures/*"

    def handle(self, *args, **options):
        files = sorted([*APP.glob("core/fixtures/*/*.json"), *APP.glob("games/*/fixtures/*.json")])
        for f in files:
            self.stdout.write(f"Loading {f.relative_to(APP)}")
            call_command("loaddata", str(f), verbosity=0)
        self.stdout.write(self.style.SUCCESS(f"Loaded {len(files)} fixtures"))
