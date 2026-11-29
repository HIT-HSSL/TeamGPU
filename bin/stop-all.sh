#!/usr/bin/env bash
set -euo pipefail

TEAMGPU_HOME="${TEAMGPU_HOME:-$HOME/services/teamgpu}"
BASE="$TEAMGPU_HOME"
shopt -s nullglob

for pid_file in "$BASE"/run/*.pid; do
  pid="$(cat "$pid_file")"
  if kill -0 "$pid" 2>/dev/null; then
    kill "$pid"
  fi
  rm -f "$pid_file"
done
