UV ?= $(if $(wildcard .venv/bin/uv),.venv/bin/uv,uv)
PY := .venv/bin/python

.PHONY: setup local-db stop-local-db init-db api web test
setup:
	python3 scripts/configure.py
	$(UV) sync --locked
	npm ci --prefix apps/web

local-db:
	@set -a; . ./.env; set +a; $(PY) scripts/local_postgres.py start

stop-local-db:
	@set -a; . ./.env; set +a; $(PY) scripts/local_postgres.py stop

init-db:
	@set -a; . ./.env; set +a; for action in provision migrate seed; do $(PY) -m qwiklog.platform.manage $$action || exit 1; done

api:
	@set -a; . ./.env; set +a; unset POSTGRES_PASSWORD QWIKLOG_MIGRATOR_DSN QWIKLOG_DEMO_TOKEN; exec $(PY) -m uvicorn qwiklog.main:app --host 127.0.0.1 --port 8000

web:
	npm run dev --prefix apps/web -- --hostname 127.0.0.1

test:
	@set -a; . ./.env; set +a; $(PY) -m pytest

.PHONY: shop-token
shop-token:
	@. ./.env; printf '%s\n' "$$QWIKLOG_DEMO_TOKEN"
