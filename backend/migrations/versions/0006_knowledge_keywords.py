"""Store document chunks and their PostgreSQL keyword index."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import TSVECTOR

revision = "0006"
down_revision = "0005"


def upgrade():
    op.add_column("knowledge_index_tasks", sa.Column("lease_token", sa.String(36)))
    op.add_column("knowledge_index_tasks", sa.Column("lease_until", sa.DateTime(timezone=True)))
    op.add_column("knowledge_index_tasks", sa.Column("error", sa.String(64)))
    op.create_index("ix_knowledge_task_queue", "knowledge_index_tasks", ["status", "created_at", "file_id"])
    op.create_table(
        "knowledge_chunks",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("file_id", sa.String(36), sa.ForeignKey("knowledge_index_tasks.file_id", ondelete="CASCADE"), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("heading", sa.Text(), nullable=False),
        sa.Column("first_line", sa.Integer(), nullable=False),
        sa.Column("last_line", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("keywords", TSVECTOR(), nullable=False),
        sa.UniqueConstraint("file_id", "ordinal"),
    )
    op.create_index("ix_knowledge_chunks_keywords", "knowledge_chunks", ["keywords"], postgresql_using="gin")


def downgrade():
    op.drop_table("knowledge_chunks")
    op.drop_index("ix_knowledge_task_queue", table_name="knowledge_index_tasks")
    for name in ("error", "lease_until", "lease_token"):
        op.drop_column("knowledge_index_tasks", name)
    op.execute("UPDATE knowledge_index_tasks SET status = 'waiting_index'")
