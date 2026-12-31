"""Independent knowledge bases, file reservations and index tasks."""
from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"


def upgrade():
    op.create_table(
        "knowledge_bases",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(255), unique=True, nullable=False),
    )
    op.create_table(
        "knowledge_entries",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("base_id", sa.String(36), sa.ForeignKey("knowledge_bases.id"), nullable=False),
        sa.Column("parent_id", sa.String(36), sa.ForeignKey("knowledge_entries.id")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("original_name", sa.String(255), nullable=False),
        sa.Column("size", sa.BigInteger()),
        sa.Column("storage_id", sa.String(36), unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("base_id", "parent_id", "name", name="uq_knowledge_path",
                            postgresql_nulls_not_distinct=True),
    )
    op.create_table(
        "knowledge_index_tasks",
        sa.Column("file_id", sa.String(36), sa.ForeignKey("knowledge_entries.id"), primary_key=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade():
    op.drop_table("knowledge_index_tasks")
    op.drop_table("knowledge_entries")
    op.drop_table("knowledge_bases")
