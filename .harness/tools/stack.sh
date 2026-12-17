#!/usr/bin/env bash
# Boot or stop an isolated, disposable Battle It Out stack for one worktree:
# its own PostgreSQL cluster, Django API and Vite website, all on random free ports, with the
# browser fixture seeded. Parallel worktrees never share a port, database or data directory.
#
#   .harness/tools/stack.sh up   <worktree> <state-dir>   # last stdout line: JSON with the URLs
#   .harness/tools/stack.sh down <worktree> <state-dir>
#   .harness/tools/stack.sh env  <worktree> <state-dir>   # print the env file to source
#
# It never reads a developer's .env (BIO_ENV_FILE is empty) and drops inherited BIO_* settings,
# so no command here can reach a real database or store.
set -euo pipefail

action=${1:?up|down|env}
WT=$(cd "${2:?worktree}" && pwd)
STATE=${3:?state directory}
mkdir -p "$STATE"
STATE=$(cd "$STATE" && pwd)
ENV_FILE=$STATE/stack.env

say() { printf '[stack] %s\n' "$*" >&2; }
die() { say "error: $*"; exit 1; }

pg_bin() {
  if command -v "$1" >/dev/null 2>&1; then command -v "$1"; return; fi
  local found
  found=$(ls -d /usr/lib/postgresql/*/bin/"$1" 2>/dev/null | sort -V | tail -n 1 || true)
  [ -n "$found" ] || die "$1 not found: install PostgreSQL 15 or newer"
  printf '%s\n' "$found"
}

free_port() { python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()'; }

clean_env() {
  local name
  for name in $(compgen -e); do
    case $name in BIO_BROWSER_PATH) ;; BIO_*) unset "$name" ;; esac
  done
  export BIO_ENV_FILE=
}

down() {
  [ -f "$ENV_FILE" ] || return 0
  . "$ENV_FILE"
  local pid
  for pid in ${STACK_PIDS:-}; do kill "$pid" 2>/dev/null || true; done
  sleep 1
  for pid in ${STACK_PIDS:-}; do kill -9 "$pid" 2>/dev/null || true; done
  if [ -d "$STATE/pg" ]; then
    "$(pg_bin pg_ctl)" -D "$STATE/pg" -m fast stop >/dev/null 2>&1 || true
  fi
  say "stopped"
}

up() {
  clean_env
  local web_python=$WT/backend/.venvs/web/bin/python
  [ -x "$web_python" ] || die "no web environment at backend/.venvs/web: run ./run-dev.sh setup in the primary checkout (or .harness/verify.sh --bootstrap)"
  [ -d "$WT/frontend/node_modules" ] || die "frontend/node_modules missing: npm ci --prefix frontend"
  [ ! -e "$STATE/data" ] || die "$STATE/data exists: use a new state directory"

  local db_port api_port web_port secret
  db_port=$(free_port); api_port=$(free_port); web_port=$(free_port)
  secret=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')

  say "PostgreSQL on 127.0.0.1:$db_port"
  "$(pg_bin initdb)" -D "$STATE/pg" -U bio_harness --auth=trust -E UTF8 >"$STATE/initdb.log" 2>&1 \
    || die "initdb failed, see $STATE/initdb.log"
  "$(pg_bin pg_ctl)" -D "$STATE/pg" -l "$STATE/pg.log" -w \
    -o "-p $db_port -k $STATE -c listen_addresses=127.0.0.1 -c fsync=off" start >/dev/null \
    || die "PostgreSQL did not start, see $STATE/pg.log"
  "$(pg_bin createdb)" -h 127.0.0.1 -p "$db_port" -U bio_harness bio_qa_harness

  umask 077
  cat >"$ENV_FILE" <<EOF
export BIO_ENV_FILE=
export BIO_WEB_DEBUG=1
export BIO_WEB_SECRET_KEY='$secret'
export BIO_PGHOST=127.0.0.1 BIO_PGPORT=$db_port BIO_PGDATABASE=bio_qa_harness BIO_PGUSER=bio_harness BIO_PGPASSWORD=
export BIO_DATA_DIR='$STATE/data'
export BIO_ENGINE_JAR='$STATE/data/fixture-engine.jar'
export BIO_WEB_ORIGINS='http://127.0.0.1:$web_port,http://localhost:$web_port'
export BIO_WEB_API_URL='http://127.0.0.1:$api_port'
export BIO_WEB_BASE_URL='http://127.0.0.1:$web_port'
export STACK_API_PORT=$api_port STACK_WEB_PORT=$web_port STACK_DB_PORT=$db_port
EOF
  . "$ENV_FILE"

  cd "$WT"
  "$web_python" backend/webapp/manage.py migrate --noinput >"$STATE/migrate.log" 2>&1 || die "migrate failed, see $STATE/migrate.log"
  "$web_python" -m frontend.tests.seed_fixture >"$STATE/seed.log" 2>&1 || die "fixture seed failed, see $STATE/seed.log"

  "$web_python" backend/webapp/manage.py runserver "127.0.0.1:$api_port" --noreload >"$STATE/django.log" 2>&1 &
  local django_pid=$!
  npm run dev --prefix frontend -- --port "$web_port" --strictPort >"$STATE/vite.log" 2>&1 &
  local vite_pid=$!
  printf 'export STACK_PIDS="%s %s"\n' "$django_pid" "$vite_pid" >>"$ENV_FILE"

  local timeout=${STACK_BOOT_TIMEOUT:-120}
  curl --fail --silent --show-error --max-time 2 --retry "$timeout" --retry-delay 1 --retry-all-errors \
    "http://127.0.0.1:$web_port/api/v1/health/" >/dev/null \
    || { tail -n 40 "$STATE/django.log" "$STATE/vite.log" >&2; down; die "stack did not become healthy"; }
  curl --fail --silent --max-time 5 "http://127.0.0.1:$web_port/" >/dev/null || { down; die "website did not answer"; }
  say "healthy: web http://127.0.0.1:$web_port api http://127.0.0.1:$api_port"
  printf '{"web_url": "http://127.0.0.1:%s", "api_url": "http://127.0.0.1:%s/api/v1", "env": "%s"}\n' \
    "$web_port" "$api_port" "$ENV_FILE"
}

case $action in
  up) up ;;
  down) down ;;
  env) cat "$ENV_FILE" ;;
  *) die "unknown action $action" ;;
esac
