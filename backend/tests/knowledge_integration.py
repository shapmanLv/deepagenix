"""Run inside the isolated backend container with a disposable test administrator."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4, UUID

from app.db import SessionLocal
from app.models import KnowledgeEntry, KnowledgeIndexTask

headers = {"Origin": os.environ["DEEPAGENIX_APP_ORIGIN"]}


def call(method, path, data=None, expected=200):
    raw = isinstance(data, bytes)
    body = data if raw or data is None else json.dumps(data).encode()
    mime = "application/octet-stream" if raw else "application/json"
    request = Request("http://localhost:8000/api/" + path, body,
                      {**headers, "Content-Type": mime}, method=method)
    try:
        response = urlopen(request, timeout=10)
    except HTTPError as error:
        response = error
    assert response.status == expected, (path, response.status, expected)
    if path == "auth/login":
        headers["Cookie"] = response.headers["Set-Cookie"].split(";")[0]
    return json.load(response)


call("GET", "knowledge/", expected=401)
login = call("POST", "auth/login", {"username": "admin", "password": "123"})
call("POST", "knowledge/", {"name": "blocked"}, 403)
headers["X-CSRF-Token"] = login["csrf_token"]
a, b = ["knowledge/" + call("POST", "knowledge/", {"name": str(uuid4())})["id"] for _ in range(2)]
folder = {"name": "dir"}
file = {"name": "test.txt", "size": 3}
target = call("POST", a + "/prepare", {"items": [folder]})["ids"][0]
call("POST", b + "/prepare", {"parent_id": target, "items": [file]}, 404)
call("POST", a + "/prepare", {"items": [{"name": ".."}]}, 422)
assert call("POST", a + "/prepare", {"items": [file, file, folder]}, 409)["conflicts"] == [1, 2]
assert len(call("GET", a)) == 1


def reserve(_):
    try:
        return call("POST", a + "/prepare", {"items": [file]})["ids"][0]
    except AssertionError as exc:
        assert exc.args[0][1] == 409
        return None


with ThreadPoolExecutor(2) as pool:
    results = list(pool.map(reserve, range(2)))
assert results.count(None) == 1
uid = next(filter(bool, results))
url = "knowledge/uploads/" + uid
call("PUT", url, b"xx", 422)
call("PUT", url, b"xxxx", 413)
with SessionLocal() as db:
    assert db.get(KnowledgeIndexTask, uid) is None
call("PUT", url, b"abc")
call("PUT", url, b"abc", 404)
with SessionLocal() as db:
    assert db.get(KnowledgeIndexTask, uid).status in {"waiting_index", "indexing", "keyword_ready"}
    stored = db.get(KnowledgeEntry, uid).storage_id
    assert str(UUID(stored)) == stored
    assert (Path("knowledge-data") / stored).read_bytes() == b"abc"
assert call("GET", b) == []
call("DELETE", b + "/entries/" + uid, expected=404)
call("DELETE", a + "/entries/" + uid)
assert not (Path("knowledge-data") / stored).exists()
with SessionLocal() as db:
    assert db.get(KnowledgeIndexTask, uid) is None
nested, child = call("POST", a + "/prepare", {"parent_id": target, "items": [
    {"name": "nested"}, {**file, "parent": 0}]})["ids"]
call("DELETE", a, expected=409)
call("DELETE", a + "/entries/" + target, expected=409)
call("PUT", "knowledge/uploads/" + child, b"abc")
with SessionLocal() as db:
    stored = db.get(KnowledgeEntry, child).storage_id
assert call("DELETE", a + "/entries/" + target)["cleanup_failed"] == 0
assert not (Path("knowledge-data") / stored).exists()
assert call("GET", a) == []
uid = reserve(None)
call("PUT", "knowledge/uploads/" + uid, b"abc")
with SessionLocal() as db:
    stored = db.get(KnowledgeEntry, uid).storage_id
call("DELETE", a)
assert not (Path("knowledge-data") / stored).exists()
call("GET", a, expected=404)
assert call("GET", b) == []
call("DELETE", b)
print("knowledge integration passed")
