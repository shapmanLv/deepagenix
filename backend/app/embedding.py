"""Stable business boundary for invoking enabled Embedding models."""
import asyncio
import hashlib
import json
import math

from app.credentials import CredentialKeyError, decrypt_credential
from app.db import SessionLocal
from app.models import CatalogModel, ModelConnection
from app.provider_http import ProviderError, provider_request


def valid_number(value) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def embedding_signature(model_id, model, connection):
    identity = [model_id, model.connection_id, connection.protocol, connection.base_url,
                model.model_name, model.embedding_dimension]
    return hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode("utf-8")).hexdigest()


def embed(model_id: str, inputs: list[str], *, expected_signature: str | None = None) -> list[list[float]]:
    if not inputs or len(inputs) > 100 or any(not isinstance(text, str) or not text.strip() or len(text) > 8192 for text in inputs):
        raise ProviderError("invalid_input")
    with SessionLocal() as db:
        model = db.get(CatalogModel, model_id)
        if not model or not model.enabled or "embedding" not in model.capabilities or not model.embedding_dimension:
            raise ProviderError("model_unavailable")
        connection = db.get(ModelConnection, model.connection_id)
        if not connection or connection.protocol != "openai":
            raise ProviderError("model_unavailable")
        if expected_signature and embedding_signature(model_id, model, connection) != expected_signature:
            raise ProviderError("model_changed")
        try:
            credential = decrypt_credential(connection.credential_encrypted) if connection.credential_encrypted else None
        except CredentialKeyError as exc:
            raise ProviderError("credential_unavailable") from exc
        base_url, model_name, dimension = connection.base_url, model.model_name, model.embedding_dimension
    response = provider_request(base_url, "/embeddings", credential, {"model": model_name, "input": inputs})
    if not isinstance(response, dict) or not isinstance(response.get("data"), list) or len(response["data"]) != len(inputs):
        raise ProviderError("invalid_response")
    vectors = [None] * len(inputs)
    for item in response["data"]:
        if not isinstance(item, dict):
            raise ProviderError("invalid_response")
        index, vector = item.get("index"), item.get("embedding")
        if type(index) is not int or not 0 <= index < len(inputs) or vectors[index] is not None or not isinstance(vector, list):
            raise ProviderError("invalid_response")
        if len(vector) != dimension:
            raise ProviderError("dimension_mismatch")
        if any(not valid_number(value) for value in vector):
            raise ProviderError("invalid_response")
        vectors[index] = vector
    return vectors


async def async_embed(model_id: str, inputs: list[str], *, expected_signature: str | None = None) -> list[list[float]]:
    """Run the synchronous adapter off the event loop; cancellation does not stop its thread."""
    if expected_signature is None:
        return await asyncio.to_thread(embed, model_id, inputs)
    return await asyncio.to_thread(embed, model_id, inputs, expected_signature=expected_signature)
