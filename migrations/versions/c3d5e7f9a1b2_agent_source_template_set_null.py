"""agent.source_template_id ON DELETE SET NULL

Revision ID: c3d5e7f9a1b2
Revises: 94a389768a79
Create Date: 2026-12-06 21:00:00.000000

"""

from collections.abc import Sequence

from alembic import op

revision: str = "c3d5e7f9a1b2"
down_revision: str | Sequence[str] | None = "94a389768a79"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("agent_source_template_id_fkey", "agent", type_="foreignkey")
    op.create_foreign_key(
        "agent_source_template_id_fkey",
        "agent",
        "prompt_template",
        ["source_template_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("agent_source_template_id_fkey", "agent", type_="foreignkey")
    op.create_foreign_key(
        "agent_source_template_id_fkey", "agent", "prompt_template", ["source_template_id"], ["id"]
    )
