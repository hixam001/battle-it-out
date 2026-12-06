#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only
set -euo pipefail
export LC_ALL=C.UTF-8 DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l

uv_tmp=$(mktemp -d)
trap 'rm -rf -- "$uv_tmp"; systemctl poweroff' EXIT
snapshot=20261206T100000Z
apt-get -o Acquire::Retries=2 update --snapshot "$snapshot" -qq
apt-get -o Acquire::Retries=2 install --snapshot "$snapshot" -y --no-install-recommends \
    bubblewrap openjdk-21-jdk-headless ca-certificates curl
apt-get clean

uv_url=https://github.com/astral-sh/uv/releases/download/0.13.10/uv-x86_64-unknown-linux-gnu.tar.gz
uv_sha256=bf65ac1a0af10f92c522d91ac096c7c0a39657647b155577e7836c2cbbb4526c
curl --proto '=https' -fsSL --retry 2 --connect-timeout 15 --max-time 180 "$uv_url" -o "$uv_tmp/uv.tar.gz"
printf '%s  %s\n' "$uv_sha256" "$uv_tmp/uv.tar.gz" | sha256sum -c
tar -xzf "$uv_tmp/uv.tar.gz" -C "$uv_tmp" --strip-components=1 uv-x86_64-unknown-linux-gnu/uv
install -m 0755 "$uv_tmp/uv" /usr/local/bin/uv

useradd --create-home --shell /usr/sbin/nologin bio
app=/opt/battle-it-out
install -d -o bio -g bio -m 0755 "$app"
runuser -u bio -- tar -xzf "$1" -C "$app"
cd -- "$app"
read -r python_family python_patch < <(python3 -c '
from backend.match_runner.launcher import load_lock
lock = load_lock()
family = lock["primary_python"]
print(family, lock["ci_python"][family])
')
venv_python="backend/.venvs/py$python_family/bin/python"
runuser -u bio -- uv python install --no-bin "$python_patch"
runuser -u bio -- env UV_LINK_MODE=copy python3 backend/match_runner/setup_env.py "$python_patch"
mapfile -t pg_packages < <(sed -nE '/^psycopg(-binary)?==/p' backend/webapp/requirements.lock.txt)
if (( ${#pg_packages[@]} != 2 )); then
    printf 'The worker requires both pinned psycopg packages.\n' >&2
    exit 1
fi
runuser -u bio -- uv pip install --link-mode copy --no-deps --python "$venv_python" "${pg_packages[@]}"
runuser -u bio -- "$venv_python" - "$python_patch" <<'PY'
import sys
from pathlib import Path

import psycopg

from backend.services.runner import sandbox_starts

if sys.version.split()[0] != sys.argv[1] or not sandbox_starts(Path(sys.executable)):
    raise SystemExit("Worker runtime or sandbox check failed")
print(f"CPython {sys.argv[1]}, psycopg {psycopg.__version__}")
PY
runuser -u bio -- uv cache clean
runuser -u bio -- backend/battlecode26-scaffold/gradlew --version
bwrap --version
rm -f -- /etc/ssh/ssh_host_*_key /etc/ssh/ssh_host_*_key.pub
cloud-init clean --logs --machine-id
printf '%s\n' BIO_WORKER_IMAGE_READY
