#!/usr/bin/env bash
set -u

TEAMGPU_HOME="${TEAMGPU_HOME:-$HOME/services/teamgpu}"
BASE="$TEAMGPU_HOME"
shopt -s nullglob

for pid_file in "$BASE"/run/*.pid; do
  name="$(basename "$pid_file" .pid)"
  pid="$(cat "$pid_file")"
  if kill -0 "$pid" 2>/dev/null; then
    printf '%-30s running (pid %s)\n' "$name" "$pid"
  else
    printf '%-30s stopped (stale pid %s)\n' "$name" "$pid"
  fi
done

printf 'Grafana:    '
curl -fsS --max-time 3 "http://127.0.0.1:${GRAFANA_HTTP_PORT:-3000}/api/health" || true
printf '\nPrometheus: '
curl -fsS --max-time 3 http://127.0.0.1:9091/-/ready || true
printf '\n'
