"""Rotate stored credentials with the old and new keys supplied via environment."""
import os

from sqlalchemy import select

from app.config import get_settings
from app.credentials import cipher_for
from app.db import SessionLocal
from app.models import ModelConnection


def main():
    old_cipher = cipher_for(get_settings().credential_key)
    new_cipher = cipher_for(os.environ.get("DEEPAGENIX_NEW_CREDENTIAL_KEY"))
    with SessionLocal.begin() as db:
        connections = db.scalars(select(ModelConnection).where(ModelConnection.credential_encrypted.is_not(None)).with_for_update()).all()
        for connection in connections:
            plaintext = old_cipher.decrypt(connection.credential_encrypted.encode("ascii"))
            connection.credential_encrypted = new_cipher.encrypt(plaintext).decode("ascii")
    print(f"Rotated credentials for {len(connections)} connections")


if __name__ == "__main__":
    main()
