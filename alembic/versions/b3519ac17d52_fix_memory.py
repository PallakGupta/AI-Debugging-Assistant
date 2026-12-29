"""Keep the proposed change, retrieval evidence and user feedback."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "b3519ac17d52"
down_revision = "6cb889e4f905"
branch_labels = depends_on = None


def upgrade():
    op.add_column("debug_sessions", sa.Column("guidance", JSONB(), nullable=True))
    op.add_column("debug_sessions", sa.Column("outcome", sa.Text(), nullable=True))


def downgrade():
    op.drop_column("debug_sessions", "outcome")
    op.drop_column("debug_sessions", "guidance")
