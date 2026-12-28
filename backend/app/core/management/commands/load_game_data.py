"""Load every game's reference data (origins, gear, cards...) from JSON.

Fixtures live in core/fixtures/<game>/*.json. They hold game data only,
never users or their characters. Loading is safe to repeat: rows are
matched by primary key and overwritten.

Refresh the JSON after changing game data in the DB:
    python manage.py dumpdata core.alphacard --indent 2 \
        -o core/fixtures/gamma_world/alpha_cards.json
"""
from pathlib import Path

from django.core.management import BaseCommand, call_command

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"


class Command(BaseCommand):
    help = "Load game reference data from core/fixtures/<game>/*.json"

    def handle(self, *args, **options):
        files = sorted(FIXTURES.glob("*/*.json"))
        for f in files:
            self.stdout.write(f"Loading {f.relative_to(FIXTURES)}")
            call_command("loaddata", str(f), verbosity=0)
        self.stdout.write(self.style.SUCCESS(f"Loaded {len(files)} fixtures"))
