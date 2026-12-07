"""latency_sample.first_turn (e2e first-input split)

Revision ID: e5f7a9b1c3d4
Revises: 9a2ee7347a0e
Create Date: 2026-12-07 03:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e5f7a9b1c3d4"
down_revision: str | Sequence[str] | None = "9a2ee7347a0e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("latency_sample", sa.Column("first_turn", sa.Boolean(), nullable=True))


def downgrade() -> None:
    op.drop_column("latency_sample", "first_turn")
