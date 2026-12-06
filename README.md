# Voice Agent Platform (base app)

Auth + SQLModel schemas + structlog + Langfuse request tracing. No agent code yet; see `IMPLEMENTATION_PLAN.md`.

```bash
uv sync
docker compose up -d postgres                 # Postgres on 127.0.0.1:5436
cp .env.example .env                          # set JWT_SECRET (openssl rand -hex 32) + Langfuse keys
uv run alembic upgrade head
uv run uvicorn vap.main:create_app --factory --reload   # docs: /docs
uv run pytest && uv run ruff check . && uv run pyright
```

Langfuse: uses your existing local instance (`LANGFUSE_HOST`, default `http://localhost:3000`). Create a project there and paste its keys into `.env`; empty keys disable tracing.

New migration after model edits: `uv run alembic revision --autogenerate -m "msg"`.
