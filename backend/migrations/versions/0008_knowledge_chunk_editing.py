"""Track edited knowledge chunk versions for optimistic concurrency."""
from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"


def upgrade():
    op.add_column("knowledge_chunks", sa.Column("edit_version", sa.BigInteger(), server_default="0", nullable=False))


def downgrade():
    op.drop_column("knowledge_chunks", "edit_version")
