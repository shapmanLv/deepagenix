"""Isolated Compose migration, auth, persistence, and backup/restore smoke test.

Run from the repository root with Docker Compose available. Creates and removes
only a uniquely named test project and its database volume.
"""
import os
from pathlib import Path
import subprocess
import uuid

ROOT = Path(__file__).resolve().parents[2]
PROJECT = 'deepagenix-deploy-test-' + uuid.uuid4().hex[:12]
ENV = os.environ.copy()
ENV.update({
    'POSTGRES_PASSWORD': 'TemporaryDeployPassword123',
    'DEEPAGENIX_APP_ORIGIN': 'http://localhost:8080',
    'DEEPAGENIX_COOKIE_SECURE': 'false',
    'DEEPAGENIX_CREDENTIAL_KEY': '',
    'DEEPAGENIX_MODEL_ALLOWED_PRIVATE_CIDRS': '',
})


def run(*args, input_data=None):
    result = subprocess.run(args, cwd=ROOT, env=ENV, input=input_data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
    if result.returncode:
        raise RuntimeError(f'{args[0]} operation failed (exit {result.returncode}): {result.stderr.decode(errors="replace")[-2000:]}')
    return result.stdout


def compose(*args):
    return run('docker', 'compose', '-p', PROJECT, *args)


def container(service):
    return compose('ps', '-q', service).decode().strip()


def db(*args, input_data=None):
    return run('docker', 'exec', '-i', container('db'), *args, input_data=input_data)


def main():
    try:
        compose('up', '--build', '-d', 'backend')
        backend = container('backend')
        assert backend
        seed = b"from app.init_admin import create_admin\nassert create_admin('deploy-test-admin', 'temporary-deploy-password')\n"
        run('docker', 'exec', '-i', backend, 'python', '-', input_data=seed)
        check = b'''import json, urllib.error, urllib.request
base = "http://127.0.0.1:8000/api"
assert json.load(urllib.request.urlopen(base + "/health"))["status"] == "ok"
req = urllib.request.Request(base + "/auth/login", data=json.dumps({"username":"deploy-test-admin","password":"temporary-deploy-password"}).encode(), headers={"Content-Type":"application/json","Origin":"http://localhost:8080"})
with urllib.request.urlopen(req) as response:
    assert response.status == 200 and response.headers.get("Set-Cookie")
'''
        run('docker', 'exec', '-i', backend, 'python', '-', input_data=check)
        db_id = container('db')
        run('docker', 'restart', db_id)
        compose('up', '-d', 'backend')
        value = db('psql', '-U', 'deepagenix', '-d', 'deepagenix', '-Atc', 'SELECT count(*) FROM admins;').decode().strip()
        assert value == '1'
        dump = db('pg_dump', '-U', 'deepagenix', '-d', 'deepagenix')
        db('createdb', '-U', 'deepagenix', 'restore_check')
        db('psql', '-v', 'ON_ERROR_STOP=1', '-U', 'deepagenix', '-d', 'restore_check', input_data=dump)
        restored = db('psql', '-U', 'deepagenix', '-d', 'restore_check', '-Atc', 'SELECT count(*) FROM admins;').decode().strip()
        assert restored == '1'
        print('migration, health, login, database restart and backup/restore passed')
    finally:
        compose('down', '-v', '--remove-orphans')


if __name__ == '__main__':
    main()
