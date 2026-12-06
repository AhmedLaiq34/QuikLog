# Run targets with "make -C ops <target>" from the repository root.
ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/..)
UV ?= $(if $(wildcard $(ROOT)/.venv/bin/uv),$(ROOT)/.venv/bin/uv,uv)
PY := .venv/bin/python
# Use the checkout name for the Compose project and retain its existing volumes.
COMPOSE := docker compose --project-directory . --env-file .env -f ops/compose.yaml

.PHONY: up down logs smoke setup local-db stop-local-db compose-db stop-compose-db init-db api web test lint e2e shop-token create-shop
setup:
	cd "$(ROOT)" && python3 scripts/configure.py
	cd "$(ROOT)" && UV_PROJECT_ENVIRONMENT="$(ROOT)/.venv" "$(UV)" sync --project services/api --locked
	cd "$(ROOT)" && npm ci --prefix apps/web

local-db:
	@cd "$(ROOT)" && set -a && . ./.env && set +a && $(PY) scripts/local_postgres.py start

stop-local-db:
	@cd "$(ROOT)" && set -a && . ./.env && set +a && $(PY) scripts/local_postgres.py stop

compose-db:
	cd "$(ROOT)" && $(COMPOSE) up -d --wait db

stop-compose-db:
	cd "$(ROOT)" && $(COMPOSE) stop db

init-db:
	@cd "$(ROOT)" && set -a && . ./.env && set +a && for action in provision migrate seed-demo; do $(PY) -m qwiklog.platform.manage $$action || exit 1; done

api:
	@cd "$(ROOT)" && set -a && . ./.env && set +a && unset POSTGRES_PASSWORD QWIKLOG_MIGRATOR_DSN QWIKLOG_DEMO_TOKEN && exec $(PY) -m uvicorn qwiklog.main:app --host 127.0.0.1 --port 8000

web:
	cd "$(ROOT)" && npm run dev --prefix apps/web -- --hostname 127.0.0.1

test:
	@cd "$(ROOT)" && set -a && . ./.env && set +a && $(PY) -m pytest --rootdir=. -c services/api/pyproject.toml tests

lint:
	cd "$(ROOT)" && .venv/bin/ruff check --config services/api/pyproject.toml services tests research scripts evals ops

# Browser tests: start the database first. The model is replaced by recorded replies.
e2e:
	@cd "$(ROOT)" && set -a && . ./.env && set +a && npm run e2e --prefix apps/web

# make -C ops create-shop SHOP_NAME="Ali General Store"
create-shop:
	@cd "$(ROOT)" && set -a && . ./.env && set +a && $(PY) -m qwiklog.platform.manage create-shop --shop-name "$$SHOP_NAME"

shop-token:
	@cd "$(ROOT)" && . ./.env && printf '%s\n' "$$QWIKLOG_DEMO_TOKEN"

# The packaged stack (compose.yaml at the repository root): python3 scripts/configure.py first.
STACK := docker compose --project-directory . -f compose.yaml

up:
	cd "$(ROOT)" && $(STACK) up -d --wait --build

down:
	cd "$(ROOT)" && $(STACK) down

logs:
	cd "$(ROOT)" && $(STACK) logs --tail 200

smoke:
	cd "$(ROOT)" && ops/smoke.sh
