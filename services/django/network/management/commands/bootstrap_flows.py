import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from telemetry.search import Unavailable, call


class Command(BaseCommand):
    help = "Create the flow index if absent. Never replace an existing mapping."

    def handle(self, **options):
        path = Path(__file__).resolve().parents[5] / "infra/opensearch/flows-v1.json"
        definition = json.loads(path.read_text())
        try:
            if not call("HEAD", flows=True):
                call("PUT", body=definition, flows=True)
            actual = next(iter(call("GET", "/_mapping", flows=True).values()))[
                "mappings"
            ]
            if actual != definition["mappings"]:
                raise CommandError("Mapping mismatch. Use a new versioned index.")
        except Unavailable as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write("Flow mapping verified.")
