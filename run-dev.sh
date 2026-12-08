#!/usr/bin/env bash
# Local development runner for Battle It Out (Linux x86_64 or WSL2).
# Lives on the `dev` branch only: do not merge `dev` into `main`.
#
#   ./run-dev.sh setup              first-time install: engine, packages, database
#   ./run-dev.sh                    start database, API, website, worker and maintenance
#   ./run-dev.sh start --web        API and website only
#   ./run-dev.sh admin              create an Admin account
#   ./run-dev.sh manage ...         any Django command, e.g. manage password_reset_link a@uni.edu
#   ./run-dev.sh db start|stop|status|migrate|shell
#   ./run-dev.sh db backup          save the database and data directory
#   ./run-dev.sh db restore <dir>   put a backup back (the current state is saved first)
#   ./run-dev.sh db reset           start empty (the current state is saved first)
#   ./run-dev.sh status | check | test
#
# Needs: PostgreSQL 15+, uv, Node 20.19+ or 22.12+ with npm, JDK 21+, python3, bubblewrap.
# Settings, data, logs and backups are in ~/.local/share/bio-dev (override with BIO_DEV).

[ -s "$HOME/.nvm/nvm.sh" ] && . "$HOME/.nvm/nvm.sh"
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
cd "$ROOT"
DEV=${BIO_DEV:-$HOME/.local/share/bio-dev}
ENV_FILE=$DEV/env.sh
SERVICES=$DEV/services.json
PY=$ROOT/backend/.venvs/py3.15/bin/python
WEB=$ROOT/backend/.venvs/web/bin/python
MANAGE=$ROOT/backend/webapp/manage.py
PIDS=()

say() { printf '==> %s\n' "$*"; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }
port_open() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }
usage() { sed -n '2,/^$/p' "$ROOT/run-dev.sh" | sed 's/^# \{0,1\}//'; }

# PostgreSQL server programs; Debian and Ubuntu keep them off PATH.
pg_bin() {
  if have "$1"; then command -v "$1"; return; fi
  local found
  found=$(ls -d /usr/lib/postgresql/*/bin/"$1" 2>/dev/null | sort -V | tail -n 1 || true)
  [ -n "$found" ] || die "$1 not found: install PostgreSQL 15 or newer"
  printf '%s\n' "$found"
}

# A PostgreSQL client program, pointed at the development server.
pg() {
  local tool
  tool=$(pg_bin "$1")
  shift
  "$tool" -h "$BIO_PGHOST" -p "$BIO_PGPORT" -U "$BIO_PGUSER" "$@"
}

source_env() {
  set +u
  . "$ENV_FILE"
  set -u
  export PGPASSWORD=${BIO_PGPASSWORD:-}
}

load_env() {
  [ -f "$ENV_FILE" ] && [ -f "$SERVICES" ] || die "not set up yet: run ./run-dev.sh setup"
  source_env
}

db_running() { [ -d "$DEV/pg" ] && "$(pg_bin pg_ctl)" -D "$DEV/pg" status >/dev/null 2>&1; }

db_start() {
  # Without a cluster of our own, env.sh points at a server somebody else runs.
  [ -d "$DEV/pg" ] || return 0
  db_running && return 0
  ! port_open "$BIO_PGPORT" || die "port $BIO_PGPORT is used by another program"
  say "starting PostgreSQL on 127.0.0.1:$BIO_PGPORT"
  "$(pg_bin pg_ctl)" -D "$DEV/pg" -l "$DEV/pg.log" -w -o "-p $BIO_PGPORT -k '$DEV'" start >/dev/null \
    || die "PostgreSQL did not start, see $DEV/pg.log"
}

ensure_database() {
  local found
  found=$(pg psql -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = '$BIO_PGDATABASE'")
  [ "$found" = 1 ] || pg createdb "$BIO_PGDATABASE"
}

migrate() { "$WEB" "$MANAGE" migrate --noinput; }

find_jar() {
  local jar
  jar=$(find "${GRADLE_USER_HOME:-$HOME/.gradle}/caches/modules-2/files-2.1/org.battlecode/battlecode26-java/1.2.6" \
    -name battlecode26-java-1.2.6.jar 2>/dev/null | head -n 1 || true)
  [ -n "$jar" ] && printf '%s\n' "$jar"
}

setup() {
  local tool jar port password key version missing=()
  for tool in uv node npm java python3 bwrap; do have "$tool" || missing+=("$tool"); done
  [ ${#missing[@]} -eq 0 ] || die "install these first: ${missing[*]}"
  node -e 'const [a, b] = process.versions.node.split(".").map(Number);
           process.exit(a > 22 || (a === 22 && b >= 12) || (a === 20 && b >= 19) ? 0 : 1)' \
    || die "Node 20.19+ or 22.12+ is required"
  pg_bin pg_ctl >/dev/null

  if ! find_jar >/dev/null; then
    say "downloading the Battlecode engine (needs the network)"
    (cd backend/battlecode26-scaffold && ./gradlew build)
  fi
  jar=$(find_jar) || die "engine jar not found after the Gradle build"

  if ! { [ -x "$PY" ] && "$PY" backend/match_runner/launcher.py verify >/dev/null 2>&1; }; then
    say "creating the match environment"
    version=$(python3 -c 'import json; print(json.load(open("backend/match_runner/versions.lock.json"))["ci_python"]["3.15"])')
    python3 backend/match_runner/setup_env.py "$version"
  fi
  say "installing the web packages"
  [ -x "$WEB" ] || uv venv --python "$PY" backend/.venvs/web
  uv pip install --quiet --python "$WEB" -r backend/webapp/requirements.lock.txt
  if [ ! -f frontend/node_modules/.package-lock.json ] \
      || [ frontend/package-lock.json -nt frontend/node_modules/.package-lock.json ]; then
    npm ci --prefix frontend
  fi

  [ -d "$DEV" ] || mkdir -p -m 700 "$DEV"
  if [ ! -f "$ENV_FILE" ]; then
    port=${BIO_DEV_PGPORT:-55432}
    [ ! -e "$DEV/pg" ] || die "$DEV/pg exists without env.sh: move it away first"
    ! port_open "$port" || die "port $port is busy: run BIO_DEV_PGPORT=<free port> ./run-dev.sh setup"
    password=$(python3 -c 'import secrets; print(secrets.token_hex(24))')
    key=$(python3 -c 'import secrets; print(secrets.token_hex(48))')
    say "creating a database cluster in $DEV/pg"
    "$(pg_bin initdb)" -D "$DEV/pg" -U bio --auth=scram-sha-256 --pwfile=<(printf '%s\n' "$password") >/dev/null
    (
      umask 077
      cat >"$ENV_FILE" <<EOF
export BIO_WEB_DEBUG=1
export BIO_WEB_SECRET_KEY=$key
export BIO_PGHOST=127.0.0.1 BIO_PGPORT=$port BIO_PGUSER=bio BIO_PGDATABASE=battle_it_out
export BIO_PGPASSWORD=$password
export BIO_DATA_DIR=$(printf %q "$DEV/data")
export BIO_ENGINE_JAR=$(printf %q "$jar")
EOF
    )
  fi
  source_env
  mkdir -p "$BIO_DATA_DIR"
  if [ ! -f "$SERVICES" ]; then
    (
      umask 077
      python3 -c 'import json, sys; print(json.dumps({"data_dir": sys.argv[1], "engine_jar": sys.argv[2],
        "python_version": "3.15", "interval_seconds": 15, "adapter_factory": None}, indent=2))' \
        "$BIO_DATA_DIR" "$jar" >"$SERVICES"
    )
  fi
  db_start
  ensure_database
  migrate
  say "ready. Next: ./run-dev.sh admin   then   ./run-dev.sh"
}

stop_all() {
  local pid
  for pid in "${PIDS[@]}"; do kill -TERM -- "-$pid" 2>/dev/null || true; done
  wait 2>/dev/null || true
}

start() {
  local mode=${1:-} port role api site
  [ -z "$mode" ] || [ "$mode" = --web ] || die "unknown option $mode"
  load_env
  [ -x "$WEB" ] && [ -x frontend/node_modules/.bin/vite ] || die "packages missing: run ./run-dev.sh setup"
  for port in 8000 5173; do
    ! port_open "$port" || die "port $port is busy: is the project already running?"
  done
  db_start
  migrate

  trap stop_all EXIT
  trap 'exit 130' INT TERM
  # Each service gets its own process group, so stopping also stops what it started.
  setsid "$WEB" "$MANAGE" runserver 127.0.0.1:8000 &
  api=$!
  PIDS+=("$api")
  (cd frontend && exec setsid node_modules/.bin/vite --host 127.0.0.1 --strictPort) &
  site=$!
  PIDS+=("$site")
  if [ -z "$mode" ]; then
    mkdir -p "$DEV/logs"
    for role in maintenance worker; do
      setsid "$PY" -m backend.services.runner --config "$SERVICES" "$role" >>"$DEV/logs/$role.log" 2>&1 &
      PIDS+=("$!")
      sleep 2
      kill -0 "$!" 2>/dev/null || say "warning: the $role stopped, see $DEV/logs/$role.log"
    done
  fi
  say "website: http://localhost:5173   (Ctrl+C stops it; the database keeps running)"
  wait -n "$api" "$site" || true
  say "the API or the website stopped"
}

stopped() { ! port_open 8000 || die "stop the project first (Ctrl+C in its terminal)"; }

confirm() {
  local answer
  read -rp "$1 Type the database name ($BIO_PGDATABASE) to continue: " answer
  [ "$answer" = "$BIO_PGDATABASE" ] || die "cancelled"
}

# `backup copy` keeps the data directory in place; `backup move` leaves an empty one.
backup() {
  local dir
  dir=$DEV/backups/$(date +%Y%m%d-%H%M%S)-$$
  (umask 077 && mkdir -p "$dir")
  pg pg_dump -Fc -f "$dir/database.dump" "$BIO_PGDATABASE"
  if [ -d "$BIO_DATA_DIR" ]; then
    if [ "$1" = move ]; then mv "$BIO_DATA_DIR" "$dir/data"; else cp -a "$BIO_DATA_DIR" "$dir/data"; fi
  fi
  mkdir -p "$BIO_DATA_DIR"
  say "saved to $dir"
}

fresh_database() {
  pg dropdb --if-exists --force "$BIO_PGDATABASE"
  pg createdb "$BIO_PGDATABASE"
}

db() {
  local from
  load_env
  case ${1:-status} in
    start) db_start && ensure_database ;;
    stop) stopped; "$(pg_bin pg_ctl)" -D "$DEV/pg" stop ;;
    status)
      if db_running; then say "PostgreSQL is running on 127.0.0.1:$BIO_PGPORT"
      else say "PostgreSQL is stopped"; fi ;;
    migrate) db_start; migrate ;;
    shell) db_start; pg psql "$BIO_PGDATABASE" ;;
    backup) db_start; backup copy ;;
    restore)
      [ -f "${2:-}/database.dump" ] || die "give a backup directory that holds database.dump"
      from=$(cd "$2" && pwd)
      stopped
      db_start
      confirm "This replaces the database and data directory with $from."
      backup move
      fresh_database
      pg pg_restore --exit-on-error -d "$BIO_PGDATABASE" "$from/database.dump"
      [ ! -d "$from/data" ] || cp -a "$from/data/." "$BIO_DATA_DIR/"
      say "restored" ;;
    reset)
      stopped
      db_start
      confirm "This empties the database and the data directory."
      backup move
      fresh_database
      migrate ;;
    *) usage; exit 1 ;;
  esac
}

run_tests() {
  local scratch labels
  "$PY" backend/run_tests.py
  load_env
  db_start
  # Tests must never touch the development data.
  scratch=$(mktemp -d)
  mapfile -t labels < <("$WEB" -c 'from pathlib import Path
print("\n".join(sorted("backend.webapp." + p.stem for p in Path("backend/webapp").glob("tests*.py"))))')
  env -u BIO_ENGINE_JAR BIO_DATA_DIR="$scratch/state" "$WEB" "$MANAGE" test "${labels[@]}" --noinput
  rm -rf "$scratch"
  npm run build --prefix frontend
}

command=${1:-start}
[ $# -eq 0 ] || shift
case $command in
  setup) setup ;;
  start) start "${1:-}" ;;
  admin) load_env; db_start; "$WEB" "$MANAGE" createsuperuser ;;
  manage) load_env; db_start; "$WEB" "$MANAGE" "$@" ;;
  db) db "$@" ;;
  status)
    db status
    for port in 8000 5173; do
      if port_open "$port"; then say "port $port: running"; else say "port $port: stopped"; fi
    done
    "$PY" -m backend.services.runner --config "$SERVICES" status ;;
  check) load_env; "$PY" -m backend.services.runner --config "$SERVICES" check-worker ;;
  test) run_tests ;;
  help | -h | --help) usage ;;
  *) usage; exit 1 ;;
esac
