.PHONY: dev test smoke test-py test-web db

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

db:
	docker compose up -d postgres
