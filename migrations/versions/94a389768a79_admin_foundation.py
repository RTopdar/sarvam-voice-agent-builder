"""admin_foundation

Revision ID: 94a389768a79
Revises: 58fb6ce680eb
Create Date: 2026-12-06 20:23:36.274009

"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "94a389768a79"
down_revision: str | Sequence[str] | None = "58fb6ce680eb"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _require_empty(*tables: str) -> None:
    # greenfield assumption: agent rows are not migrated, so refuse rather than lose data
    for table in tables:
        if op.get_bind().execute(sa.text(f"SELECT count(*) FROM {table}")).scalar_one():  # noqa: S608
            msg = "admin_foundation migration requires empty agent tables; migrate data manually"
            raise RuntimeError(msg)


def upgrade() -> None:
    """Upgrade schema."""
    _require_empty("agent", "agent_link")
    op.create_table(
        "app",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("slug", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("general_instruction", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("default_language", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("orchestrator_agent_id", sa.Uuid(), nullable=True),
        sa.Column("history_window", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_app_slug"), "app", ["slug"], unique=True)
    op.create_table(
        "price",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("model_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column(
            "unit",
            sa.Enum("token_in", "token_cached", "token_out", "stt_second", "tts_char", name="priceunit"),
            nullable=False,
        ),
        sa.Column("plan_tier", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("inr_per_unit", sa.Numeric(precision=18, scale=8), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("source_note", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("model_id", "unit", "plan_tier", "effective_from"),
    )
    op.create_table(
        "prompt_template",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("kind", sa.Enum("instructions", "tone", name="templatekind"), nullable=False),
        sa.Column("body", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("description", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.drop_index(op.f("ix_agent_link_source_agent_id"), table_name="agent_link")
    op.drop_index(op.f("ix_agent_link_target_agent_id"), table_name="agent_link")
    op.drop_table("agent_link")
    op.add_column("agent", sa.Column("app_id", sa.Uuid(), nullable=False))
    op.add_column("agent", sa.Column("instructions", sqlmodel.sql.sqltypes.AutoString(), nullable=False))
    op.add_column("agent", sa.Column("tone", sqlmodel.sql.sqltypes.AutoString(), nullable=False))
    op.add_column("agent", sa.Column("languages", sa.JSON(), nullable=False))
    op.add_column("agent", sa.Column("voice", sa.JSON(), nullable=False))
    op.add_column("agent", sa.Column("is_orchestrator", sa.Boolean(), nullable=False))
    op.add_column("agent", sa.Column("source_template_id", sa.Uuid(), nullable=True))
    op.drop_constraint("agent_owner_id_slug_key", "agent", type_="unique")
    op.drop_index(op.f("ix_agent_owner_id"), table_name="agent")
    op.create_index(op.f("ix_agent_app_id"), "agent", ["app_id"], unique=False)
    op.create_unique_constraint("agent_app_id_slug_key", "agent", ["app_id", "slug"])
    op.drop_constraint("agent_owner_id_fkey", "agent", type_="foreignkey")
    op.create_foreign_key("agent_app_id_fkey", "agent", "app", ["app_id"], ["id"])
    op.create_foreign_key(
        "agent_source_template_id_fkey", "agent", "prompt_template", ["source_template_id"], ["id"]
    )
    op.drop_column("agent", "voice_config")
    op.drop_column("agent", "max_delegation_depth")
    op.drop_column("agent", "owner_id")
    op.drop_column("agent", "model_provider")
    op.drop_column("agent", "citation_mode")
    op.drop_column("agent", "system_prompt")
    op.add_column("user", sa.Column("preferred_language", sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    sa.Enum(name="citationmode").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="linktype").drop(op.get_bind(), checkfirst=True)


def downgrade() -> None:
    """Downgrade schema."""
    _require_empty("agent")
    op.drop_column("user", "preferred_language")
    postgresql.ENUM("required", "optional", "off", name="citationmode").create(op.get_bind(), checkfirst=True)
    postgresql.ENUM("delegate", "handoff", name="linktype").create(op.get_bind(), checkfirst=True)
    op.add_column("agent", sa.Column("system_prompt", sa.VARCHAR(), autoincrement=False, nullable=False))
    op.add_column(
        "agent",
        sa.Column(
            "citation_mode",
            postgresql.ENUM("required", "optional", "off", name="citationmode", create_type=False),
            autoincrement=False,
            nullable=False,
        ),
    )
    op.add_column("agent", sa.Column("model_provider", sa.VARCHAR(), autoincrement=False, nullable=False))
    op.add_column("agent", sa.Column("owner_id", sa.UUID(), autoincrement=False, nullable=False))
    op.add_column(
        "agent", sa.Column("max_delegation_depth", sa.INTEGER(), autoincrement=False, nullable=False)
    )
    op.add_column(
        "agent",
        sa.Column("voice_config", postgresql.JSON(astext_type=sa.Text()), autoincrement=False, nullable=True),
    )
    op.drop_constraint("agent_source_template_id_fkey", "agent", type_="foreignkey")
    op.drop_constraint("agent_app_id_fkey", "agent", type_="foreignkey")
    op.create_foreign_key(op.f("agent_owner_id_fkey"), "agent", "user", ["owner_id"], ["id"])
    op.drop_constraint("agent_app_id_slug_key", "agent", type_="unique")
    op.drop_index(op.f("ix_agent_app_id"), table_name="agent")
    op.create_index(op.f("ix_agent_owner_id"), "agent", ["owner_id"], unique=False)
    op.create_unique_constraint(
        op.f("agent_owner_id_slug_key"), "agent", ["owner_id", "slug"], postgresql_nulls_not_distinct=False
    )
    op.drop_column("agent", "source_template_id")
    op.drop_column("agent", "is_orchestrator")
    op.drop_column("agent", "voice")
    op.drop_column("agent", "languages")
    op.drop_column("agent", "tone")
    op.drop_column("agent", "instructions")
    op.drop_column("agent", "app_id")
    op.create_table(
        "agent_link",
        sa.Column("id", sa.UUID(), autoincrement=False, nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), autoincrement=False, nullable=False),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True), autoincrement=False, nullable=False),
        sa.Column("source_agent_id", sa.UUID(), autoincrement=False, nullable=False),
        sa.Column("target_agent_id", sa.UUID(), autoincrement=False, nullable=False),
        sa.Column(
            "link_type",
            postgresql.ENUM("delegate", "handoff", name="linktype", create_type=False),
            autoincrement=False,
            nullable=False,
        ),
        sa.Column("tool_name_override", sa.VARCHAR(), autoincrement=False, nullable=True),
        sa.Column("instructions", sa.VARCHAR(), autoincrement=False, nullable=True),
        sa.Column("is_active", sa.BOOLEAN(), autoincrement=False, nullable=False),
        sa.CheckConstraint("source_agent_id <> target_agent_id", name=op.f("agent_link_check")),
        sa.ForeignKeyConstraint(
            ["source_agent_id"], ["agent.id"], name=op.f("agent_link_source_agent_id_fkey")
        ),
        sa.ForeignKeyConstraint(
            ["target_agent_id"], ["agent.id"], name=op.f("agent_link_target_agent_id_fkey")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("agent_link_pkey")),
        sa.UniqueConstraint(
            "source_agent_id",
            "target_agent_id",
            name=op.f("agent_link_source_agent_id_target_agent_id_key"),
            postgresql_include=[],
            postgresql_nulls_not_distinct=False,
        ),
    )
    op.create_index(op.f("ix_agent_link_target_agent_id"), "agent_link", ["target_agent_id"], unique=False)
    op.create_index(op.f("ix_agent_link_source_agent_id"), "agent_link", ["source_agent_id"], unique=False)
    op.drop_table("prompt_template")
    op.drop_table("price")
    sa.Enum(name="templatekind").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="priceunit").drop(op.get_bind(), checkfirst=True)
    op.drop_index(op.f("ix_app_slug"), table_name="app")
    op.drop_table("app")
