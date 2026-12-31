"""Exercise connection management against the isolated schema test stack."""
import json
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
origin = "http://localhost:8080"


def request(method, path, body=None, csrf=None, request_origin=origin):
    headers = {"Origin": request_origin}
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


assert request("GET", "/model-connections")[0] == 401
status, login = request("POST", "/auth/login", {"username": "model-test-admin", "password": "temporary-model-test-password"})
assert status == 200
csrf = login["csrf_token"]
valid = {"name": "Example", "protocol": "openai", "base_url": "https://example.com/v1"}
assert request("POST", "/model-connections", valid, csrf, "https://unexpected.example")[0] == 403
assert request("POST", "/model-connections", {**valid, "name": "   "}, csrf)[0] == 422
assert request("POST", "/model-connections", {**valid, "protocol": "other"}, csrf)[0] == 422
assert request("POST", "/model-connections", {**valid, "base_url": "https://user:pass@example.com"}, csrf)[0] == 422
status, created = request("POST", "/model-connections", valid, csrf)
assert status == 201 and not created["credential_configured"]
connection_id = created["id"]
status, updated = request("PUT", "/model-connections/" + connection_id, {**valid, "name": "Renamed"}, csrf)
assert status == 200 and updated["name"] == "Renamed"
assert request("PUT", "/model-connections/" + connection_id, {**valid, "base_url": "http://127.0.0.1:8000"}, csrf)[0] == 200
status, tested = request("POST", "/model-connections/" + connection_id + "/test", csrf=csrf)
assert status == 200 and tested == {"ok": False, "error": "address_blocked"}
assert request("DELETE", "/model-connections/connection-1", csrf=csrf)[0] == 409
assert request("DELETE", "/model-connections/" + connection_id, csrf=csrf)[0] == 200
assert request("DELETE", "/model-connections/" + connection_id, csrf=csrf)[0] == 404
print("connection validation, authorization, update and reference protection passed")
