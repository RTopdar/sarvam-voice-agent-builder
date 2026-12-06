"""voice_runtime

Revision ID: 9a2ee7347a0e
Revises: 29fc7982a0dc
Create Date: 2026-12-06 23:30:35.990850

"""
from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '9a2ee7347a0e'
down_revision: str | Sequence[str] | None = '29fc7982a0dc'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # ADD VALUE cannot run inside a transaction block; a downgrade leaves the value behind.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE latency_stage ADD VALUE IF NOT EXISTS 'greet'")
    turn_kind = postgresql.ENUM("greeting", "caller", name="turnkind")
    turn_kind.create(op.get_bind(), checkfirst=True)
    op.create_table('handoff_event',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('conversation_id', sa.Uuid(), nullable=False),
    sa.Column('run_id', sa.Uuid(), nullable=False),
    sa.Column('from_agent_id', sa.Uuid(), nullable=False),
    sa.Column('to_agent_id', sa.Uuid(), nullable=False),
    sa.Column('issue_summary', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('announcement', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('confirmed', sa.Boolean(), nullable=True),
    sa.ForeignKeyConstraint(['conversation_id'], ['conversation.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['from_agent_id'], ['agent.id'], ),
    sa.ForeignKeyConstraint(['run_id'], ['agent_run.id'], ),
    sa.ForeignKeyConstraint(['to_agent_id'], ['agent.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_handoff_event_conversation_id'), 'handoff_event', ['conversation_id'], unique=False)
    op.create_table('tool_call',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('conversation_id', sa.Uuid(), nullable=False),
    sa.Column('run_id', sa.Uuid(), nullable=False),
    sa.Column('agent_id', sa.Uuid(), nullable=False),
    sa.Column('tool', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('args_hash', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('idempotency_key', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('status', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('result', sa.JSON(), nullable=True),
    sa.Column('duration_ms', sa.Integer(), nullable=False),
    sa.Column('cached_hit', sa.Boolean(), nullable=False),
    sa.ForeignKeyConstraint(['agent_id'], ['agent.id'], ),
    sa.ForeignKeyConstraint(['conversation_id'], ['conversation.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['run_id'], ['agent_run.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('conversation_id', 'idempotency_key')
    )
    op.create_index(op.f('ix_tool_call_conversation_id'), 'tool_call', ['conversation_id'], unique=False)
    op.create_table('usage_event',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('conversation_id', sa.Uuid(), nullable=False),
    sa.Column('run_id', sa.Uuid(), nullable=False),
    sa.Column('agent_id', sa.Uuid(), nullable=True),
    sa.Column('stage', postgresql.ENUM('llm', 'stt', 'tts', 'eos', 'e2e', 'greet', name='latency_stage', create_type=False), nullable=False),
    sa.Column('model_id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('input_tokens', sa.Integer(), nullable=False),
    sa.Column('cached_tokens', sa.Integer(), nullable=False),
    sa.Column('output_tokens', sa.Integer(), nullable=False),
    sa.Column('reasoning_tokens', sa.Integer(), nullable=False),
    sa.Column('audio_ms', sa.Integer(), nullable=False),
    sa.Column('chars', sa.Integer(), nullable=False),
    sa.Column('latency_ms', sa.Integer(), nullable=True),
    sa.Column('ttft_ms', sa.Integer(), nullable=True),
    sa.Column('price_ids', sa.JSON(), nullable=False),
    sa.Column('cost_inr', sa.Numeric(precision=18, scale=8), nullable=True),
    sa.Column('estimated', sa.Boolean(), nullable=False),
    sa.Column('request_id', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('langfuse_trace_id', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.ForeignKeyConstraint(['agent_id'], ['agent.id'], ),
    sa.ForeignKeyConstraint(['conversation_id'], ['conversation.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['run_id'], ['agent_run.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_usage_event_conversation_id'), 'usage_event', ['conversation_id'], unique=False)
    op.create_index(op.f('ix_usage_event_run_id'), 'usage_event', ['run_id'], unique=False)
    op.add_column('agent_run', sa.Column('index', sa.Integer(), nullable=False))
    op.add_column('agent_run', sa.Column('kind', postgresql.ENUM('greeting', 'caller', name='turnkind', create_type=False), nullable=False))
    op.add_column('agent_run', sa.Column('interrupted', sa.Boolean(), nullable=False))
    op.add_column('agent_run', sa.Column('eos_ms', sa.Integer(), nullable=True))
    op.add_column('agent_run', sa.Column('stt_ms', sa.Integer(), nullable=True))
    op.add_column('agent_run', sa.Column('llm_ttft_ms', sa.Integer(), nullable=True))
    op.add_column('agent_run', sa.Column('tts_ttfb_ms', sa.Integer(), nullable=True))
    op.add_column('agent_run', sa.Column('gap_ms', sa.Integer(), nullable=True))
    op.add_column('agent_run', sa.Column('greet_ms', sa.Integer(), nullable=True))
    op.create_unique_constraint('agent_run_conversation_id_index_key', 'agent_run', ['conversation_id', 'index'])
    op.drop_constraint(op.f('agent_run_parent_run_id_fkey'), 'agent_run', type_='foreignkey')
    op.drop_column('agent_run', 'depth')
    op.drop_column('agent_run', 'parent_run_id')
    op.add_column('conversation', sa.Column('app_id', sa.Uuid(), nullable=False))
    op.add_column('conversation', sa.Column('active_agent_id', sa.Uuid(), nullable=False))
    op.add_column('conversation', sa.Column('caller_ref', sqlmodel.sql.sqltypes.AutoString(), nullable=False))
    op.add_column('conversation', sa.Column('ended_reason', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.add_column('conversation', sa.Column('duration_ms', sa.Integer(), nullable=True))
    op.add_column('conversation', sa.Column('handoff_count', sa.Integer(), nullable=False))
    op.create_index(op.f('ix_conversation_app_id'), 'conversation', ['app_id'], unique=False)
    op.create_foreign_key('conversation_active_agent_id_fkey', 'conversation', 'agent', ['active_agent_id'], ['id'])
    op.create_foreign_key('conversation_app_id_fkey', 'conversation', 'app', ['app_id'], ['id'])
    op.add_column('message', sa.Column('agent_id', sa.Uuid(), nullable=True))
    op.add_column('message', sa.Column('interrupted', sa.Boolean(), nullable=False))
    op.add_column('message', sa.Column('language', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.add_column('message', sa.Column('input_tokens', sa.Integer(), nullable=True))
    op.add_column('message', sa.Column('output_tokens', sa.Integer(), nullable=True))
    op.add_column('message', sa.Column('reasoning_tokens', sa.Integer(), nullable=True))
    op.create_foreign_key('message_agent_id_fkey', 'message', 'agent', ['agent_id'], ['id'])
    op.drop_column('message', 'audio_ref')


def downgrade() -> None:
    """Downgrade schema."""
    op.add_column('message', sa.Column('audio_ref', sa.VARCHAR(), autoincrement=False, nullable=True))
    op.drop_constraint('message_agent_id_fkey', 'message', type_='foreignkey')
    op.drop_column('message', 'reasoning_tokens')
    op.drop_column('message', 'output_tokens')
    op.drop_column('message', 'input_tokens')
    op.drop_column('message', 'language')
    op.drop_column('message', 'interrupted')
    op.drop_column('message', 'agent_id')
    op.drop_constraint('conversation_app_id_fkey', 'conversation', type_='foreignkey')
    op.drop_constraint('conversation_active_agent_id_fkey', 'conversation', type_='foreignkey')
    op.drop_index(op.f('ix_conversation_app_id'), table_name='conversation')
    op.drop_column('conversation', 'handoff_count')
    op.drop_column('conversation', 'duration_ms')
    op.drop_column('conversation', 'ended_reason')
    op.drop_column('conversation', 'caller_ref')
    op.drop_column('conversation', 'active_agent_id')
    op.drop_column('conversation', 'app_id')
    op.add_column('agent_run', sa.Column('parent_run_id', sa.UUID(), autoincrement=False, nullable=True))
    op.add_column('agent_run', sa.Column('depth', sa.INTEGER(), server_default='0', autoincrement=False, nullable=False))
    op.create_foreign_key(op.f('agent_run_parent_run_id_fkey'), 'agent_run', 'agent_run', ['parent_run_id'], ['id'])
    op.drop_constraint('agent_run_conversation_id_index_key', 'agent_run', type_='unique')
    op.drop_column('agent_run', 'greet_ms')
    op.drop_column('agent_run', 'gap_ms')
    op.drop_column('agent_run', 'tts_ttfb_ms')
    op.drop_column('agent_run', 'llm_ttft_ms')
    op.drop_column('agent_run', 'stt_ms')
    op.drop_column('agent_run', 'eos_ms')
    op.drop_column('agent_run', 'interrupted')
    op.drop_column('agent_run', 'kind')
    op.drop_column('agent_run', 'index')
    op.drop_index(op.f('ix_usage_event_run_id'), table_name='usage_event')
    op.drop_index(op.f('ix_usage_event_conversation_id'), table_name='usage_event')
    op.drop_table('usage_event')
    op.drop_index(op.f('ix_tool_call_conversation_id'), table_name='tool_call')
    op.drop_table('tool_call')
    op.drop_index(op.f('ix_handoff_event_conversation_id'), table_name='handoff_event')
    op.drop_table('handoff_event')
    postgresql.ENUM(name='turnkind').drop(op.get_bind(), checkfirst=True)
