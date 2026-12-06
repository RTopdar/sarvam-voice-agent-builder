"""latency created_at index and enum names

Revision ID: 29fc7982a0dc
Revises: a0474f6e25ee
Create Date: 2026-12-06 22:39:34.998008

"""
from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '29fc7982a0dc'
down_revision: str | Sequence[str] | None = 'a0474f6e25ee'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # RENAME TO keeps the type's oid and every stored value; autogenerate would emit a lossy type change.
    op.execute("ALTER TYPE stage RENAME TO latency_stage")
    op.execute("ALTER TYPE samplesource RENAME TO latency_source")
    op.create_index("ix_latency_sample_created_at", "latency_sample", ["created_at"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_latency_sample_created_at", table_name="latency_sample")
    op.execute("ALTER TYPE latency_source RENAME TO samplesource")
    op.execute("ALTER TYPE latency_stage RENAME TO stage")
