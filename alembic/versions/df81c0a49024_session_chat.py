"""Save follow-up conversations with their debug sessions."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "df81c0a49024"
down_revision = "b3519ac17d52"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("debug_sessions", sa.Column("conversation", JSONB(), nullable=True))


def downgrade():
    op.drop_column("debug_sessions", "conversation")
