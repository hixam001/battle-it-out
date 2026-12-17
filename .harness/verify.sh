#!/usr/bin/env bash
# Full-product verification gate for one worktree. Mirrors .github/workflows/ (backend-units,
# engine-smoke, web-tests, frontend, security) on this machine, in order:
#
#   static    Django check, migrations check, TypeScript check, secret scan, advisories, npm audit
#   preflight disposable PostgreSQL + migrations + seeded fixture + API/website on random ports,
#             readiness, and the worker preflight (runtime, map catalogue, sandbox)
#   unit      backend unit tests (primary Python; VERIFY_MATRIX=1 for every locked Python)
#   web       Django web tests and the service library suites on PostgreSQL
#   engine    real Battlecode games: live boards and replays (host-wide lock: port 27185 is fixed)
#   build     frontend production build (tsc + vite + pre-render)
#   e2e       Playwright against the live isolated stack
#
#   .harness/verify.sh                       all stages
#   .harness/verify.sh --stage static,unit   a subset (the gate always runs all)
#   .harness/verify.sh --bootstrap           first install the runtimes it needs, then verify
#
# Every port is random and every state directory is new, so parallel worktrees never collide.
# Not here (CI only): the full four-Python integration suite and the PostgreSQL-storage browser
# matrix. A stage that cannot run fails; nothing is skipped silently.
set -euo pipefail

ALL=static,preflight,unit,web,engine,build,e2e
STAGES=$ALL
BOOTSTRAP=0
while [ $# -gt 0 ]; do
  case $1 in
    --stage|--stages) STAGES=$2; shift 2 ;;
    --bootstrap) BOOTSTRAP=1; shift ;;
    -h|--help) sed -n '2,/^set -euo/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown argument $1" >&2; exit 2 ;;
  esac
done

ROOT=$(git rev-parse --show-toplevel)
cd "$ROOT"
HARNESS=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
PY=$ROOT/backend/.venvs/py3.15/bin/python
WEB=$ROOT/backend/.venvs/web/bin/python
MANAGE=backend/webapp/manage.py
RUN=$(mktemp -d "${TMPDIR:-/tmp}/bio-verify.XXXXXX")
LOCK=${XDG_RUNTIME_DIR:-/tmp}/battle-it-out-engine.lock
STACK_UP=0
STARTED=$(date +%s)

say() { printf '\n==> [verify %s] %s\n' "$(date +%H:%M:%S)" "$*"; }
die() { printf '\nVERIFY FAILED: %s\n' "$*" >&2; exit 1; }
want() { [[ ",$STAGES," == *",$1,"* ]]; }
need() { [ -x "$1" ] || die "$1 missing: $2"; }

cleanup() {
  local status=$?
  if [ "$STACK_UP" = 1 ]; then bash "$HARNESS/tools/stack.sh" down "$ROOT" "$RUN/stack" >/dev/null 2>&1 || true; fi
  if [ $status -ne 0 ] && [ -d "$RUN/stack" ]; then
    tail -n 40 "$RUN/stack/django.log" "$RUN/stack/vite.log" 2>/dev/null || true
  fi
  rm -rf "$RUN/stack/pg" 2>/dev/null || true
  # The website stores bot uploads read-only, so give write access back before deleting.
  if [ $status -eq 0 ]; then chmod -R u+w "$RUN" 2>/dev/null || true; rm -rf "$RUN" || true; fi
  printf '\nverify.sh: %s in %ss (state: %s)\n' "$([ $status -eq 0 ] && echo PASSED || echo FAILED)" \
    "$(( $(date +%s) - STARTED ))" "$([ $status -eq 0 ] && echo removed || echo "$RUN")"
}
trap cleanup EXIT

# The locked engine JAR from Gradle's cache, as run-dev.sh finds it.
find_jar() {
  find "${GRADLE_USER_HOME:-$HOME/.gradle}/caches/modules-2/files-2.1/org.battlecode/battlecode26-java/1.2.6" \
    -name battlecode26-java-1.2.6.jar 2>/dev/null | head -n 1
}

bootstrap() {
  say "bootstrap: engine, Python environments, web packages, browser"
  if [ -z "$(find_jar)" ]; then (cd backend/battlecode26-scaffold && ./gradlew build); fi
  local version
  version=$(python3 -c 'import json; print(json.load(open("backend/match_runner/versions.lock.json"))["ci_python"]["3.15"])')
  [ -x "$PY" ] || python3 backend/match_runner/setup_env.py "$version"
  [ -x "$WEB" ] || uv venv --python "$PY" backend/.venvs/web
  uv pip install --quiet --python "$WEB" -r backend/webapp/requirements.lock.txt
  [ -d frontend/node_modules ] || npm ci --prefix frontend --no-audit --no-fund
  if [ -z "${BIO_BROWSER_PATH:-}" ]; then (cd frontend && npx playwright install chromium); fi
}

[ "$BOOTSTRAP" = 1 ] && bootstrap

if want preflight || want unit || want engine; then
  need "$PY" "run .harness/verify.sh --bootstrap (or ./run-dev.sh setup) in the primary checkout"
fi
need "$WEB" "run .harness/verify.sh --bootstrap (or ./run-dev.sh setup)"
[ -d frontend/node_modules ] || die "frontend/node_modules missing: npm ci --prefix frontend"

# Settings for commands that do not need the live stack: never a developer's .env.
for name in $(compgen -e); do case $name in BIO_BROWSER_PATH) ;; BIO_*) unset "$name" ;; esac; done
export BIO_ENV_FILE= BIO_WEB_DEBUG=1
BIO_WEB_SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')
export BIO_WEB_SECRET_KEY

if want static; then
  say "static: Django check, migrations, TypeScript, secret scan, advisories"
  "$WEB" "$MANAGE" check
  "$WEB" "$MANAGE" makemigrations --check --dry-run
  (cd frontend && npx --no-install tsc --noEmit)
  python3 -m backend.ci.secret_scan
  python3 -m backend.ci.advisories
  npm audit --package-lock-only --prefix frontend
fi

stack_up() {
  [ "$STACK_UP" = 1 ] && return 0
  say "preflight: isolated PostgreSQL, API and website on random ports"
  bash "$HARNESS/tools/stack.sh" up "$ROOT" "$RUN/stack" >"$RUN/stack.json"
  STACK_UP=1
  set -a
  . "$RUN/stack/stack.env"
  set +a
  tail -n 1 "$RUN/stack.json"
}

if want preflight || want web || want e2e; then
  stack_up
fi

if want preflight; then
  say "preflight: database readiness and worker prerequisites"
  curl --fail --silent --show-error "http://127.0.0.1:$STACK_API_PORT/api/v1/ready/" >/dev/null
  jar=$(find_jar)
  [ -n "$jar" ] || die "engine JAR not in the Gradle cache: run .harness/verify.sh --bootstrap"
  printf '{"data_dir": "%s", "engine_jar": "%s", "python_version": "3.15"}\n' "$RUN/worker-data" "$jar" >"$RUN/worker.json"
  "$PY" -m backend.services.runner --config "$RUN/worker.json" check-worker
  [ ! -e "$RUN/worker-data" ] || die "worker preflight created its data directory"
fi

if want unit; then
  say "unit: backend unit tests${VERIFY_MATRIX:+ (all locked Pythons)}"
  if [ -n "${VERIFY_MATRIX:-}" ]; then flock "$LOCK" "$PY" backend/run_tests.py --matrix
  else flock "$LOCK" "$PY" backend/run_tests.py; fi
fi

if want web; then
  say "web: Django tests and service library suites on PostgreSQL"
  mapfile -t modules < <("$WEB" -c 'from pathlib import Path; print("\n".join(sorted("backend.webapp." + p.stem for p in Path("backend/webapp").glob("tests*.py"))))')
  "$WEB" "$MANAGE" test "${modules[@]}" --noinput
  "$WEB" "$MANAGE" test backend.webapp.postgres_library_suite --noinput
fi

if want engine; then
  say "engine: real games, live boards and replays (waiting for the host-wide engine lock)"
  flock "$LOCK" "$PY" backend/run_tests.py --integration --require-no-skips --verbose \
    backend.live_view backend.match_orchestrator.tests.test_replays
fi

if want build; then
  say "build: frontend production build"
  npm run build --prefix frontend
fi

if want e2e; then
  say "e2e: Playwright on the isolated stack ($BIO_WEB_BASE_URL)"
  if [ -z "${BIO_BROWSER_PATH:-}" ] && ! ls "${PLAYWRIGHT_BROWSERS_PATH:-$HOME/.cache/ms-playwright}"/chromium*/INSTALLATION_COMPLETE >/dev/null 2>&1; then
    die "no browser: set BIO_BROWSER_PATH or run .harness/verify.sh --bootstrap"
  fi
  npm test --prefix frontend -- --max-failures=1
fi
