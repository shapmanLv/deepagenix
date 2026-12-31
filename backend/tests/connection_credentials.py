"""Exercise connection credential handling against an isolated running stack."""
import json
import os
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

from cryptography.fernet import Fernet
from sqlalchemy import select

from app.config import get_settings
from app.credentials import decrypt_credential
from app.db import SessionLocal
from app.init_admin import create_admin
from app.models import ModelConnection
from app.rotate_credentials import main as rotate

origin = "http://localhost:8080"
client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
password = "temporary-model-test-password"
secret = "temporary-provider-secret-for-testing"
replacement = "temporary-replacement-for-testing"
create_admin("model-test-admin", password)


def request(method, path, payload=None, csrf=None):
    headers = {"Origin": origin}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if csrf is not None:
        headers["X-CSRF-Token"] = csrf
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request("http://frontend/api" + path, data=body, headers=headers, method=method)
    try:
        with client.open(req) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as exc:
        return exc.code, json.load(exc)


status, login = request("POST", "/auth/login", {"username": "model-test-admin", "password": password})
assert status == 200
csrf = login["csrf_token"]
data = {"name": "Test connection", "protocol": "openai", "base_url": "https://example.com/v1", "credential": secret}
assert request("POST", "/model-connections", data)[0] == 403
status, created = request("POST", "/model-connections", data, csrf)
assert status == 201 and created["credential_configured"] is True
assert secret not in json.dumps(created)
status, listed = request("GET", "/model-connections")
assert status == 200 and secret not in json.dumps(listed)
connection_id = created["id"]
with SessionLocal() as db:
    stored = db.get(ModelConnection, connection_id).credential_encrypted
    assert secret not in stored and decrypt_credential(stored) == secret
data["credential"] = None
assert request("PUT", "/model-connections/" + connection_id, data, csrf)[0] == 200
with SessionLocal() as db:
    assert db.get(ModelConnection, connection_id).credential_encrypted == stored
data["credential"] = replacement
status, updated = request("PUT", "/model-connections/" + connection_id, data, csrf)
assert status == 200 and replacement not in json.dumps(updated)
with SessionLocal() as db:
    assert decrypt_credential(db.get(ModelConnection, connection_id).credential_encrypted) == replacement
new_key = Fernet.generate_key().decode()
os.environ["DEEPAGENIX_NEW_CREDENTIAL_KEY"] = new_key
rotate()
os.environ["DEEPAGENIX_CREDENTIAL_KEY"] = new_key
get_settings.cache_clear()
with SessionLocal() as db:
    assert decrypt_credential(db.get(ModelConnection, connection_id).credential_encrypted) == replacement
print("connection credential encryption, redaction, replacement and rotation passed")
