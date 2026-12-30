"""Add shared login attempt windows."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("login_attempts", sa.Column("client", sa.String(64), primary_key=True), sa.Column("window_start", sa.DateTime(timezone=True), nullable=False), sa.Column("attempts", sa.Integer(), nullable=False))


def downgrade():
    op.drop_table("login_attempts")
