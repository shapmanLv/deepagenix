"""Exercise catalog validation and reference protection in the isolated stack."""
import json
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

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


assert request("GET", "/models")[0] == 401
status, login = request("POST", "/auth/login", {"username": "model-test-admin", "password": "temporary-model-test-password"})
assert status == 200
csrf = login["csrf_token"]
body = {"connection_id": "connection-2", "model_name": "example", "display_name": "Example", "enabled": True, "capabilities": ["embedding", "image"], "input_modalities": ["text"], "output_modalities": ["vector"], "embedding_dimension": 3}
assert request("POST", "/models", {**body, "embedding_dimension": 0}, csrf)[0] == 422
assert request("POST", "/models", {**body, "embedding_dimension": None}, csrf)[0] == 422
assert request("POST", "/models", {**body, "connection_id": "missing"}, csrf)[0] == 422
status, model = request("POST", "/models", body, csrf)
assert status == 201 and model["callable_capabilities"] == ["embedding"]
model_id = model["id"]
assert any(item["id"] == model_id for item in request("GET", "/models?callable_embedding=true")[1])
status, disabled = request("PUT", "/models/" + model_id, {**body, "enabled": False}, csrf)
assert status == 200 and disabled["callable_capabilities"] == []
assert all(item["id"] != model_id for item in request("GET", "/models?callable_embedding=true")[1])
assert request("DELETE", "/models/" + model_id, csrf=csrf)[0] == 200
status, references = request("GET", "/models/model-1/references")
assert status == 200 and references == [{"owner_type": "test", "owner_id": "owner-1"}]
referenced = {"connection_id": "connection-1", "model_name": "shared", "display_name": "First", "enabled": False, "capabilities": ["embedding"], "input_modalities": ["text"], "output_modalities": ["vector"], "embedding_dimension": 3}
assert request("PUT", "/models/model-1", referenced, csrf)[0] == 409
assert request("DELETE", "/models/model-1", csrf=csrf)[0] == 409
assert request("PUT", "/models/model-1", {**referenced, "confirm_impact": True}, csrf)[0] == 200
status, result = request("POST", "/models/model-1/test", {"text": "sample"}, csrf)
assert status == 200 and result == {"ok": False, "error": "model_unavailable"}
assert request("PUT", "/models/model-1", {**referenced, "enabled": True, "confirm_impact": True}, csrf)[0] == 200
print("catalog validation, filtering, reference protection and confirmation passed")
