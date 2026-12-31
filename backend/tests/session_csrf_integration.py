"""Exercise multiple browser sessions against an isolated running stack."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.cookiejar import CookieJar
import json
import urllib.error
import urllib.request

from app.auth import digest
from app.db import SessionLocal
from app.init_admin import create_admin
from app.models import Admin, AdminSession, LoginAttempt

origin = 'http://localhost:8080'
password = 'temporary-csrf-test-password'
if not create_admin('csrf-test-admin', password):
    with SessionLocal() as db:
        assert db.get(Admin, 1).username == 'csrf-test-admin', 'Use a fresh isolated test database'
with SessionLocal.begin() as db:
    db.query(LoginAttempt).delete()


def make_client(jar):
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def request(client, method, path, body=None, csrf=None, request_origin=origin):
    headers = {'Origin': request_origin}
    if body is not None:
        headers['Content-Type'] = 'application/json'
    if csrf is not None:
        headers['X-CSRF-Token'] = csrf
    encoded = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request('http://frontend/api' + path, data=encoded, headers=headers, method=method)
    try:
        with client.open(req, timeout=10) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as exc:
        return exc.code, json.load(exc)


def login(client):
    status, data = request(client, 'POST', '/auth/login', {'username': 'csrf-test-admin', 'password': password})
    assert status == 200
    return data['csrf_token']


def update_with_csrf(client, csrf, expected=201):
    body = {'name': 'CSRF test', 'protocol': 'openai', 'base_url': 'https://example.com/v1'}
    status, result = request(client, 'POST', '/model-connections', body, csrf)
    assert status == expected, status
    if status == 201:
        assert request(client, 'DELETE', '/model-connections/' + result['id'], csrf=csrf)[0] == 200


jar_a = CookieJar()
tab_a, tab_b = make_client(jar_a), make_client(jar_a)
first_token = login(tab_a)
with ThreadPoolExecutor(max_workers=2) as executor:
    results = list(executor.map(lambda client: request(client, 'GET', '/auth/me'), (tab_a, tab_b)))
assert all(status == 200 and data['csrf_token'] == first_token for status, data in results)
update_with_csrf(tab_a, first_token)
update_with_csrf(tab_b, results[1][1]['csrf_token'])

jar_b = CookieJar()
other = make_client(jar_b)
other_token = login(other)
assert other_token != first_token
update_with_csrf(tab_a, other_token, 403)
assert request(tab_a, 'POST', '/auth/logout', csrf=first_token, request_origin='https://invalid.example')[0] == 403
assert request(tab_a, 'POST', '/auth/logout', csrf='incorrect')[0] == 403

session_token = next(cookie.value for cookie in jar_a if cookie.name == 'deepagenix_session')
legacy_token = 'temporary-legacy-csrf-token'
with SessionLocal.begin() as db:
    db.get(AdminSession, digest(session_token)).csrf_hash = digest(legacy_token)
assert request(tab_b, 'GET', '/auth/me')[1]['csrf_token'] == first_token
update_with_csrf(tab_a, legacy_token)
update_with_csrf(tab_b, first_token)

other_session = next(cookie.value for cookie in jar_b if cookie.name == 'deepagenix_session')
with SessionLocal.begin() as db:
    db.get(AdminSession, digest(other_session)).expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
assert request(other, 'GET', '/auth/me')[0] == 401
assert request(other, 'POST', '/auth/logout', csrf=other_token)[0] == 401
assert request(tab_a, 'POST', '/auth/logout', csrf=first_token)[0] == 200
assert request(tab_b, 'GET', '/auth/me')[0] == 401
with SessionLocal.begin() as db:
    db.query(LoginAttempt).delete()
assert request(other, 'POST', '/auth/login', {'username': 'csrf-test-admin', 'password': password}, request_origin='https://invalid.example')[0] == 403
for _ in range(10):
    assert request(other, 'POST', '/auth/login', {'username': 'csrf-test-admin', 'password': 'invalid-password'})[0] == 401
assert request(other, 'POST', '/auth/login', {'username': 'csrf-test-admin', 'password': 'invalid-password'})[0] == 429
print('multi-tab, legacy token, cross-session, origin, expiry, logout and login rate limit passed')
