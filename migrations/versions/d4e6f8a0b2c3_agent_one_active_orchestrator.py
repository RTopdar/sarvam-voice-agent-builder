"""one active orchestrator per app (partial unique index)

Revision ID: d4e6f8a0b2c3
Revises: c3d5e7f9a1b2
Create Date: 2026-12-06 22:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d4e6f8a0b2c3"
down_revision: str | Sequence[str] | None = "c3d5e7f9a1b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "uq_agent_one_active_orchestrator",
        "agent",
        ["app_id"],
        unique=True,
        postgresql_where=sa.text("is_orchestrator AND is_active"),
    )


def downgrade() -> None:
    op.drop_index("uq_agent_one_active_orchestrator", table_name="agent")
