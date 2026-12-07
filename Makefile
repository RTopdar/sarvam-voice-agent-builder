.PHONY: dev test smoke test-py test-web db live

dev:
	bash scripts/dev.sh

test:
	bash scripts/test.sh

test-py:
	bash scripts/test.sh --py

test-web:
	bash scripts/test.sh --web

smoke:
	uv run python scripts/smoke.py

# spends real Sarvam quota (cap INR 15)
live:
	VAP_LIVE=1 uv run python scripts/live/run_all.py

db:
	docker compose up -d postgres
