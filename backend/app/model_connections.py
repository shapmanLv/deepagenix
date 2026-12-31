from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import current_session, database, require_write
from app.credentials import CredentialKeyError, decrypt_credential, encrypt_credential
from app.models import AdminSession, ModelConnection
from app.provider_http import ProviderError, provider_request

router = APIRouter(prefix="/api/model-connections")


class ConnectionInput(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    protocol: str = Field(pattern="^openai$")
    base_url: str = Field(min_length=1, max_length=2048)
    credential: str | None = Field(default=None, max_length=8192)

    @field_validator("name")
    @classmethod
    def valid_name(cls, value):
        if not value.strip():
            raise ValueError("name is required")
        return value.strip()

    @field_validator("base_url")
    @classmethod
    def valid_url(cls, value):
        try:
            url = urlsplit(value)
            port = url.port
        except ValueError as exc:
            raise ValueError("invalid URL") from exc
        if url.scheme not in ("http", "https") or not url.hostname or url.username is not None or url.password is not None or url.query or url.fragment or (port is not None and not 1 <= port <= 65535):
            raise ValueError("invalid URL")
        return value.rstrip("/")


def public_connection(connection: ModelConnection):
    return {"id": connection.id, "name": connection.name, "protocol": connection.protocol, "base_url": connection.base_url, "credential_configured": bool(connection.credential_encrypted)}


def apply_input(connection: ModelConnection, body: ConnectionInput):
    connection.name, connection.protocol, connection.base_url = body.name, body.protocol, body.base_url
    if body.credential:
        try:
            connection.credential_encrypted = encrypt_credential(body.credential)
        except CredentialKeyError as exc:
            raise HTTPException(status_code=503) from exc


@router.get("")
def list_connections(_session: AdminSession = Depends(current_session), db: Session = Depends(database)):
    return [public_connection(item) for item in db.scalars(select(ModelConnection).order_by(ModelConnection.name, ModelConnection.id)).all()]


@router.post("", status_code=201)
def create_connection(body: ConnectionInput, _session: AdminSession = Depends(require_write), db: Session = Depends(database)):
    connection = ModelConnection()
    apply_input(connection, body)
    db.add(connection)
    db.commit()
    return public_connection(connection)


@router.put("/{connection_id}")
def update_connection(connection_id: str, body: ConnectionInput, _session: AdminSession = Depends(require_write), db: Session = Depends(database)):
    connection = db.get(ModelConnection, connection_id)
    if not connection:
        raise HTTPException(status_code=404)
    apply_input(connection, body)
    db.commit()
    return public_connection(connection)


@router.post("/{connection_id}/test")
def test_connection(connection_id: str, _session: AdminSession = Depends(require_write), db: Session = Depends(database)):
    connection = db.get(ModelConnection, connection_id)
    if not connection:
        raise HTTPException(status_code=404)
    try:
        credential = decrypt_credential(connection.credential_encrypted) if connection.credential_encrypted else None
        provider_request(connection.base_url, "/models", credential)
    except CredentialKeyError:
        return {"ok": False, "error": "credential_unavailable"}
    except ProviderError as exc:
        return {"ok": False, "error": exc.code}
    return {"ok": True}


@router.delete("/{connection_id}")
def delete_connection(connection_id: str, _session: AdminSession = Depends(require_write), db: Session = Depends(database)):
    connection = db.get(ModelConnection, connection_id)
    if not connection:
        raise HTTPException(status_code=404)
    db.delete(connection)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409) from exc
    return {"ok": True}
