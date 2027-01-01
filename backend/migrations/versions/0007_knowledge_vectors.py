"""Persist embedding bindings, progress and vectors."""
from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.add_column("knowledge_bases", sa.Column("embedding_model_id", sa.String(36)))
    op.create_foreign_key("fk_knowledge_embedding_model", "knowledge_bases", "catalog_models",
                          ["embedding_model_id"], ["id"])
    op.add_column("knowledge_bases", sa.Column("embedding_signature", sa.String(64)))
    op.add_column("knowledge_bases", sa.Column("vector_revision", sa.String(36)))
    op.add_column("knowledge_index_tasks", sa.Column("vector_status", sa.String(32),
                                                    server_default="waiting_vector", nullable=False))
    op.add_column("knowledge_index_tasks", sa.Column("vector_error", sa.String(64)))
    op.add_column("knowledge_index_tasks", sa.Column("vector_attempts", sa.Integer(), server_default="0", nullable=False))
    op.add_column("knowledge_index_tasks", sa.Column("vector_retry_at", sa.DateTime(timezone=True)))
    op.create_index("ix_knowledge_vector_queue", "knowledge_index_tasks", ["status", "vector_status", "created_at", "file_id"])
    op.execute("""
        CREATE TABLE knowledge_vectors (
            chunk_id bigint PRIMARY KEY REFERENCES knowledge_chunks(id) ON DELETE CASCADE,
            revision varchar(36) NOT NULL,
            embedding vector NOT NULL
        )
    """)
    op.create_index("ix_knowledge_vectors_revision", "knowledge_vectors", ["revision"])


def downgrade():
    op.execute("DELETE FROM model_references WHERE owner_type = 'knowledge_base'")
    op.drop_table("knowledge_vectors")
    op.drop_index("ix_knowledge_vector_queue", table_name="knowledge_index_tasks")
    for name in ("vector_retry_at", "vector_attempts", "vector_error", "vector_status"):
        op.drop_column("knowledge_index_tasks", name)
    op.drop_constraint("fk_knowledge_embedding_model", "knowledge_bases", type_="foreignkey")
    for name in ("vector_revision", "embedding_signature", "embedding_model_id"):
        op.drop_column("knowledge_bases", name)
