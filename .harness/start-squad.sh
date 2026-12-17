#!/usr/bin/env bash
# Open a tmux dashboard: one pane per worker (antigravity, claude, local_qwen), the merge daemon,
# and a live queue table. Each pane is an independent process on the shared state.db, so you can
# stop one (Ctrl-C) and restart it (Enter) without disturbing the others.
#
#   .harness/start-squad.sh                     # the three-agent squad + merge daemon
#   .harness/start-squad.sh --dry-run           # simulated agents, no git, verify.sh or GitHub
#   .harness/start-squad.sh --backends claude,local_qwen --profile squad
#   .harness/start-squad.sh --solo local_qwen   # one agent drains the queue alone
#
# Attach later: tmux attach -t bio-squad        Stop everything: tmux kill-session -t bio-squad
set -euo pipefail

SESSION=bio-squad
BACKENDS=antigravity,claude,local_qwen
PROFILE=()
DRY=()
SOLO=()
while [ $# -gt 0 ]; do
  case $1 in
    --backends) BACKENDS=$2; shift 2 ;;
    --profile) PROFILE=(--profile "$2"); shift 2 ;;
    --solo) SOLO=(--solo); BACKENDS=$2; shift 2 ;;
    --dry-run) DRY=(--dry-run); shift ;;
    --session) SESSION=$2; shift 2 ;;
    -h|--help) sed -n '2,/^set -euo/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown argument $1" >&2; exit 2 ;;
  esac
done

command -v tmux >/dev/null || { echo "tmux is not installed" >&2; exit 1; }
ROOT=$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)
cd "$ROOT"
tmux has-session -t "$SESSION" 2>/dev/null && { echo "session $SESSION exists: tmux attach -t $SESSION" >&2; exit 1; }

ORCH=(python3 "$ROOT/.harness/orchestrator.py" "${PROFILE[@]}")
"${ORCH[@]}" init >/dev/null
if [ ${#DRY[@]} -gt 0 ]; then
  "${ORCH[@]}" dryrun-reset
  WORKER_POLL=0.5 MERGE_POLL=0.5
else
  WORKER_POLL=8 MERGE_POLL=5
fi

PANES=$(mktemp -d "${TMPDIR:-/tmp}/bio-squad.XXXXXX")
pane_script() {  # name, command...: a script that titles the pane, runs, and offers a restart
  local name=$1; shift
  local file=$PANES/$name.sh
  {
    printf '#!/usr/bin/env bash\ncd %q\n' "$ROOT"
    printf 'while true; do\n  printf "\\033]2;%s\\033\\\\"\n  ' "$name"
    printf '%q ' "$@"
    printf '\n  echo; read -rp "[%s stopped] Enter restarts, Ctrl-C closes: " _ || exit 0\ndone\n' "$name"
  } >"$file"
  printf 'bash %q' "$file"
}

IFS=, read -ra names <<<"$BACKENDS"
first=1
for name in "${names[@]}"; do
  cmd=$(pane_script "$name" "${ORCH[@]}" worker --backend "$name" "${SOLO[@]}" --poll "$WORKER_POLL" "${DRY[@]}")
  if [ $first = 1 ]; then
    tmux new-session -d -s "$SESSION" -n squad -x 220 -y 60 -c "$ROOT" "$cmd"
    first=0
  else
    tmux split-window -t "$SESSION:squad" -c "$ROOT" "$cmd"
  fi
  tmux select-layout -t "$SESSION:squad" tiled >/dev/null
done
tmux split-window -t "$SESSION:squad" -c "$ROOT" \
  "$(pane_script merge-daemon "${ORCH[@]}" merge-daemon --poll "$MERGE_POLL" "${DRY[@]}")"
tmux split-window -t "$SESSION:squad" -c "$ROOT" \
  "$(pane_script queue "${ORCH[@]}" status --watch 2 "${DRY[@]}")"
tmux select-layout -t "$SESSION:squad" tiled >/dev/null
tmux set-option -t "$SESSION" pane-border-status top >/dev/null
tmux set-option -t "$SESSION" pane-border-format " #{pane_title} " >/dev/null
echo "tmux session $SESSION started: tmux attach -t $SESSION"
if [ -z "${TMUX:-}" ] && [ -t 1 ]; then exec tmux attach -t "$SESSION"; fi
