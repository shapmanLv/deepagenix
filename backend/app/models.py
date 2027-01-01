from datetime import datetime
from uuid import uuid4

from sqlalchemy import BigInteger, Boolean, func, CheckConstraint, DateTime, ForeignKey, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Admin(Base):
    __tablename__ = "admins"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)


class AdminSession(Base):
    __tablename__ = "admin_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    admin_id: Mapped[int] = mapped_column(ForeignKey("admins.id", ondelete="CASCADE"), nullable=False)
    csrf_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    client: Mapped[str] = mapped_column(String(64), primary_key=True)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(nullable=False)


def new_id() -> str:
    return str(uuid4())


class ModelConnection(Base):
    __tablename__ = "model_connections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    protocol: Mapped[str] = mapped_column(String(64), nullable=False)
    base_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    credential_encrypted: Mapped[str | None] = mapped_column(String, nullable=True)


class CatalogModel(Base):
    __tablename__ = "catalog_models"
    __table_args__ = (CheckConstraint("embedding_dimension IS NULL OR embedding_dimension > 0", name="ck_model_embedding_dimension_positive"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    connection_id: Mapped[str] = mapped_column(ForeignKey("model_connections.id", ondelete="RESTRICT"), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(256), nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    capabilities: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    input_modalities: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    output_modalities: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    embedding_dimension: Mapped[int | None] = mapped_column(nullable=True)


class ModelReference(Base):
    __tablename__ = "model_references"
    __table_args__ = (UniqueConstraint("owner_type", "owner_id", "model_id", name="uq_model_reference_owner_model"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    model_id: Mapped[str] = mapped_column(ForeignKey("catalog_models.id", ondelete="RESTRICT"), nullable=False, index=True)
    owner_type: Mapped[str] = mapped_column(String(64), nullable=False)
    owner_id: Mapped[str] = mapped_column(String(128), nullable=False)


class KnowledgeBase(Base):
    __tablename__ = "knowledge_bases"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    embedding_model_id: Mapped[str | None] = mapped_column(ForeignKey("catalog_models.id"))
    embedding_signature: Mapped[str | None] = mapped_column(String(64))
    vector_revision: Mapped[str | None] = mapped_column(String(36))


class KnowledgeEntry(Base):
    __tablename__ = "knowledge_entries"
    __table_args__ = (
        UniqueConstraint("base_id", "parent_id", "name", name="uq_knowledge_path",
                         postgresql_nulls_not_distinct=True),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    base_id: Mapped[str] = mapped_column(ForeignKey("knowledge_bases.id"))
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("knowledge_entries.id"))
    name: Mapped[str] = mapped_column(String(255))
    original_name: Mapped[str] = mapped_column(String(255))
    # Directories have no size. Pending files have an expiry instead of storage.
    size: Mapped[int | None] = mapped_column(BigInteger)
    storage_id: Mapped[str | None] = mapped_column(String(36), unique=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class KnowledgeIndexTask(Base):
    __tablename__ = "knowledge_index_tasks"
    file_id: Mapped[str] = mapped_column(ForeignKey("knowledge_entries.id"), primary_key=True)
    status: Mapped[str] = mapped_column(String(32))
    lease_token: Mapped[str | None] = mapped_column(String(36))
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(String(64))
    vector_status: Mapped[str] = mapped_column(String(32), server_default="waiting_vector")
    vector_error: Mapped[str | None] = mapped_column(String(64))
    vector_attempts: Mapped[int] = mapped_column(server_default="0")
    vector_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
