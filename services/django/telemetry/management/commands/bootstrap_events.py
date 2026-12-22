import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from telemetry.search import Unavailable, call


class Command(BaseCommand):
    help = "Create the event index if absent. Never replace an existing mapping."

    def handle(self, **options):
        path = Path(__file__).resolve().parents[5] / "infra/opensearch/events-v1.json"
        definition = json.loads(path.read_text())
        try:
            if not call("HEAD"):
                call("PUT", body=definition)
            actual = next(iter(call("GET", "/_mapping").values()))["mappings"]
            if actual != definition["mappings"]:
                raise CommandError("Mapping mismatch. Use a new versioned index.")
        except Unavailable as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write("Event mapping verified.")
