"""Encrypt stored provider credentials with a deployment-managed Fernet key."""
from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings


class CredentialKeyError(RuntimeError):
    pass


def cipher_for(key: str | None) -> Fernet:
    if not key:
        raise CredentialKeyError("Credential encryption key is not configured")
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeError) as exc:
        raise CredentialKeyError("Credential encryption key is invalid") from exc


def encrypt_credential(value: str) -> str:
    return cipher_for(get_settings().credential_key).encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_credential(value: str) -> str:
    try:
        return cipher_for(get_settings().credential_key).decrypt(value.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeError) as exc:
        raise CredentialKeyError("Credential could not be decrypted") from exc
