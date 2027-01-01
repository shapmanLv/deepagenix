import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.embedding import embed
from app.models import CatalogModel
from app.provider_http import ProviderError


class FakeSession:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def get(self, kind, identifier):
        if kind is CatalogModel:
            return SimpleNamespace(enabled=True, capabilities=["embedding"], embedding_dimension=2, connection_id="connection", model_name="test-model")
        return SimpleNamespace(protocol="openai", credential_encrypted=None, base_url="https://example.com/v1")


class EmbeddingTests(unittest.TestCase):
    def test_success_sends_request_and_reorders_response(self):
        response = {"data": [{"index": 1, "embedding": [3, 4]}, {"index": 0, "embedding": [1, 2]}]}
        with patch("app.embedding.SessionLocal", FakeSession), patch("app.embedding.provider_request", return_value=response) as provider:
            self.assertEqual(embed("id", ["first", "second"]), [[1, 2], [3, 4]])
            provider.assert_called_once_with("https://example.com/v1", "/embeddings", None, {"model": "test-model", "input": ["first", "second"]})

    def test_invalid_responses(self):
        cases = [
            ({"data": [{"index": 0, "embedding": [1]}]}, "dimension_mismatch"),
            ({"data": [{"index": 0, "embedding": [1, float('nan')]}]}, "invalid_response"),
            ({"data": [{"index": 3, "embedding": [1, 2]}]}, "invalid_response"),
            ({"data": []}, "invalid_response"),
            (None, "invalid_response"),
        ]
        for response, code in cases:
            with self.subTest(response=response), patch("app.embedding.SessionLocal", FakeSession), patch("app.embedding.provider_request", return_value=response):
                with self.assertRaisesRegex(ProviderError, code):
                    embed("id", ["text"])

    def test_disabled_input_and_provider_errors(self):
        with self.assertRaisesRegex(ProviderError, "invalid_input"):
            embed("id", [""])
        class DisabledSession(FakeSession):
            def get(self, kind, identifier):
                value = super().get(kind, identifier)
                if kind is CatalogModel:
                    value.enabled = False
                return value
        with patch("app.embedding.SessionLocal", DisabledSession):
            with self.assertRaisesRegex(ProviderError, "model_unavailable"):
                embed("id", ["text"])
        with patch("app.embedding.SessionLocal", FakeSession), patch("app.embedding.provider_request", side_effect=ProviderError("timeout")):
            with self.assertRaisesRegex(ProviderError, "timeout"):
                embed("id", ["text"])


if __name__ == "__main__":
    unittest.main()
