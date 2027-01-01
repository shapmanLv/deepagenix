"""Seed an empty, loopback-only disposable Compose test environment."""
import os
from urllib.parse import urlsplit

from pwdlib import PasswordHash

from app.db import SessionLocal
from app.models import Admin

origin = urlsplit(os.environ["DEEPAGENIX_APP_ORIGIN"])
if origin.hostname not in {"localhost", "127.0.0.1", "::1"}:
    raise SystemExit("Local tests only")
with SessionLocal.begin() as db:
    if db.get(Admin, 1):
        raise SystemExit("An administrator already exists")
    db.add(Admin(id=1, username="admin", password_hash=PasswordHash.recommended().hash("123")))
