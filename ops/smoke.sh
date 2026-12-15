#!/usr/bin/env bash
# Check a running packaged stack end to end (compose.yaml). Run from anywhere, after `docker compose up -d --wait`:
#   ops/smoke.sh
# It reads .env for the ports and the demo token (never printing either), seeds the demo shop if needed, and
# checks: health and readiness through the proxy, the dashboard, a structured entry posted and read back, the
# database's UTF-8 locale for Urdu-script matching, non-root users, and that no .env is inside either image.
# DOCKER names the docker command (default: docker). COMPOSE_PROJECT_NAME selects another project.
set -euo pipefail
cd "$(dirname "$0")/.."
DOCKER="${DOCKER:-docker}"
compose() { "$DOCKER" compose "$@"; }
[ -f .env ] || { echo "No .env: run python3 scripts/configure.py first." >&2; exit 1; }
set -a; . ./.env; set +a

base="https://localhost:${QWIKLOG_HTTPS_PORT:-8443}"
pass() { printf 'ok    %s\n' "$1"; }
fail() { printf 'FAIL  %s\n' "$1" >&2; exit 1; }

for path in /api/health /api/ready / /app; do
  curl -fsSk --max-time 30 -o /dev/null "$base$path" || fail "GET $path through the proxy"
  pass "GET $path through the proxy"
done
code=$(curl -sk -o /dev/null -w '%{http_code}' "$base/api/catalog")
[ "$code" = 401 ] || fail "an unauthenticated catalogue read answers 401 (got $code)"
pass "an unauthenticated catalogue read answers 401"

similarity=$(compose exec -T db psql -U postgres -d qwiklog -Atc "SELECT similarity('دودھ','دودھ')")
[ "$similarity" = 1 ] || fail "Urdu-script trigram similarity is 1 (got '$similarity')"
pass "Urdu-script trigram similarity is 1 (UTF-8 locale)"

[ "$(compose exec -T api id -u)" = 10001 ] || fail "the API runs as uid 10001"
[ "$(compose exec -T web id -u)" = 1000 ] || fail "the dashboard runs as uid 1000"
pass "the API and dashboard run as non-root users"
compose exec -T api sh -c '! ls -a / /app 2>/dev/null | grep -qx ".env"' || fail "no .env in the API image"
compose exec -T web sh -c '! ls -a / /app 2>/dev/null | grep -qx ".env"' || fail "no .env in the dashboard image"
compose exec -T api sh -c 'test -z "${POSTGRES_PASSWORD:-}" && test -z "${QWIKLOG_MIGRATOR_DSN:-}"' \
  || fail "the API has no administrator password or DSN"
compose exec -T db sh -c 'test -z "${GROQ_API_KEY:-}"' || fail "the database container has no model key"
pass "no .env in the images; the API has no administrator secret; the database has no model key"

compose run --rm -T manage seed-demo >/dev/null || fail "seed the demo shop"
QWIKLOG_TOKEN="$QWIKLOG_DEMO_TOKEN" python3 ops/fingerprint.py entry --base "$base" --insecure >/dev/null \
  || fail "a structured entry is posted, approved and read back"
pass "a structured entry is posted, approved and read back"
echo "Smoke test passed."
