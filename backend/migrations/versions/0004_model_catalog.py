"""Add model connections, catalog, and references."""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "model_connections",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("protocol", sa.String(64), nullable=False),
        sa.Column("base_url", sa.String(2048), nullable=False),
        sa.Column("credential_encrypted", sa.String(), nullable=True),
    )
    op.create_table(
        "catalog_models",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("connection_id", sa.String(36), sa.ForeignKey("model_connections.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("model_name", sa.String(256), nullable=False),
        sa.Column("display_name", sa.String(128), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("capabilities", sa.JSON(), nullable=False),
        sa.Column("input_modalities", sa.JSON(), nullable=False),
        sa.Column("output_modalities", sa.JSON(), nullable=False),
        sa.Column("embedding_dimension", sa.Integer(), nullable=True),
        sa.CheckConstraint("embedding_dimension IS NULL OR embedding_dimension > 0", name="ck_model_embedding_dimension_positive"),
    )
    op.create_index("ix_catalog_models_connection_id", "catalog_models", ["connection_id"])
    op.create_table(
        "model_references",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("model_id", sa.String(36), sa.ForeignKey("catalog_models.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("owner_type", sa.String(64), nullable=False),
        sa.Column("owner_id", sa.String(128), nullable=False),
        sa.UniqueConstraint("owner_type", "owner_id", "model_id", name="uq_model_reference_owner_model"),
    )
    op.create_index("ix_model_references_model_id", "model_references", ["model_id"])


def downgrade():
    op.drop_table("model_references")
    op.drop_table("catalog_models")
    op.drop_table("model_connections")
