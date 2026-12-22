import json
from pathlib import Path
from unittest.mock import patch

from accounts.models import Workspace
from django.test import TestCase

from .library import ENCODER, catalog, digest, publish
from .models import Collection


class IncrementalKnowledge(TestCase):
    @patch("knowledge.library.internal")
    @patch("knowledge.library.call")
    def test_only_missing_verified_sections_are_embedded(self, call, embed):
        w = Workspace.objects.create(name="Research")
        docs = {}
        mapping = json.loads(
            (
                Path(__file__).resolve().parents[3]
                / "infra/opensearch/knowledge-v1.json"
            ).read_text()
        )["mappings"]

        def search(method, path="", body=None, **kwargs):
            self.assertTrue(kwargs["knowledge"])
            if method == "HEAD":
                return True
            if path == "/_mapping":
                return {"knowledge": {"mappings": mapping}}
            if path == "/_search":
                return {
                    "timed_out": False,
                    "_shards": {"failed": 0},
                    "hits": {
                        "hits": [
                            {"_id": key, "_source": doc} for key, doc in docs.items()
                        ]
                    },
                }
            if path == "/_refresh":
                return {"_shards": {"failed": 0}}
            self.assertEqual(method, "PUT")
            docs[digest(body)] = body
            return {"result": "created"}

        call.side_effect = search
        embed.side_effect = lambda op, body: dict(
            encoder=ENCODER, vectors=[[1.0] + [0.0] * 383 for _ in body["texts"]]
        )
        pins = publish(w.pk)
        Collection.objects.create(workspace=w, encoder=ENCODER, pins=pins)
        self.assertEqual(len(pins), len(catalog()))
        self.assertEqual(publish(w.pk), pins)
        embed.assert_called_once()
        docs[next(iter(docs))]["text"] = "tampered"
        self.assertEqual(publish(w.pk), pins)
        self.assertEqual(len(embed.call_args.args[1]["texts"]), 1)
