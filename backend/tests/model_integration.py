"""End-to-end test against mock_provider.py in an isolated Docker network."""
import json
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

from app.embedding import embed

client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))


def request(method, path, body=None, csrf=None):
    headers = {"Origin": "http://localhost:8080"}
    if csrf:
        headers["X-CSRF-Token"] = csrf
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request("http://frontend/api" + path, data=json.dumps(body).encode() if body is not None else None, headers=headers, method=method)
    try:
        with client.open(req) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as exc:
        return exc.code, json.load(exc)


status, login = request("POST", "/auth/login", {"username": "model-test-admin", "password": "temporary-model-test-password"})
assert status == 200
csrf = login["csrf_token"]
connection_data = {"name": "Mock", "protocol": "openai", "base_url": "http://deepagenix-model-test-provider:8081/v1", "credential": "temporary-provider-key"}
status, connection = request("POST", "/model-connections", connection_data, csrf)
assert status == 201 and "temporary-provider-key" not in json.dumps(connection)
connection_id = connection["id"]
status, result = request("POST", "/model-connections/" + connection_id + "/test", csrf=csrf)
assert status == 200 and result == {"ok": True}
model_data = {"connection_id": connection_id, "model_name": "test-embedding", "display_name": "Mock embedding", "enabled": True, "capabilities": ["embedding"], "input_modalities": ["text"], "output_modalities": ["vector"], "embedding_dimension": 3}
status, model = request("POST", "/models", model_data, csrf)
assert status == 201
model_id = model["id"]
status, result = request("POST", "/models/" + model_id + "/test", {"text": "hello"}, csrf)
assert status == 200 and result == {"ok": True, "dimension": 3}
assert embed(model_id, ["hello", "world"]) == [[0.1, 0.2, 0.3], [0.1, 0.2, 0.3]]
status, model = request("PUT", "/models/" + model_id, {**model_data, "embedding_dimension": 4}, csrf)
assert status == 200
status, result = request("POST", "/models/" + model_id + "/test", {"text": "hello"}, csrf)
assert status == 200 and result == {"ok": False, "error": "dimension_mismatch"}
assert request("DELETE", "/models/" + model_id, csrf=csrf)[0] == 200
assert request("DELETE", "/model-connections/" + connection_id, csrf=csrf)[0] == 200
print("mock provider connection, model test and business embedding passed")
