#!/usr/bin/env bash
set -euo pipefail

TEAMGPU_HOME="${TEAMGPU_HOME:-$HOME/services/teamgpu}"
BASE="$TEAMGPU_HOME"
cd "$BASE"

mkdir -p \
  "$BASE/data/prometheus" \
  "$BASE/data/grafana" \
  "$BASE/data/grafana-plugins" \
  "$BASE/config/grafana/provisioning/access-control" \
  "$BASE/config/grafana/provisioning/alerting" \
  "$BASE/config/grafana/provisioning/plugins" \
  "$BASE/logs" \
  "$BASE/run"

is_running() {
  local pid_file="$1"
  [[ -f "$pid_file" ]] && kill -0 "$(cat "$pid_file")" 2>/dev/null
}

start_background() {
  local name="$1"
  shift
  local pid_file="$BASE/run/$name.pid"
  if is_running "$pid_file"; then
    return
  fi
  rm -f "$pid_file"
  nohup "$@" >>"$BASE/logs/$name.log" 2>&1 &
  echo "$!" >"$pid_file"
}

start_background prometheus \
  "$BASE/apps/prometheus/prometheus" \
  --config.file="$BASE/config/prometheus.yml" \
  --storage.tsdb.path="$BASE/data/prometheus" \
  --storage.tsdb.retention.time="${PROMETHEUS_RETENTION_TIME:-30d}" \
  --storage.tsdb.retention.size="${PROMETHEUS_RETENTION_SIZE:-5GB}" \
  --web.listen-address=127.0.0.1:9091

start_background gpu-user-poller \
  python3 "$BASE/bin/gpu_user_poller.py" \
  --targets "$BASE/config/targets.tsv" \
  --secrets-dir "$BASE/secrets" \
  --listen 127.0.0.1:9840 \
  --interval "${GPU_POLL_INTERVAL_SECONDS:-60}"

if ! is_running "$BASE/run/grafana.pid"; then
  rm -f "$BASE/run/grafana.pid"
  GF_PATHS_DATA="$BASE/data/grafana" \
  GF_PATHS_LOGS="$BASE/logs" \
  GF_PATHS_PLUGINS="$BASE/data/grafana-plugins" \
  GF_PATHS_PROVISIONING="$BASE/config/grafana/provisioning" \
  GF_SERVER_HTTP_ADDR="${GRAFANA_HTTP_ADDR:-0.0.0.0}" \
  GF_SERVER_HTTP_PORT="${GRAFANA_HTTP_PORT:-3000}" \
  GF_SECURITY_ADMIN_USER="${GRAFANA_ADMIN_USER:-admin}" \
  GF_SECURITY_ADMIN_PASSWORD="$(cat "$BASE/secrets/grafana-admin-password")" \
  GF_DASHBOARDS_DEFAULT_HOME_DASHBOARD_PATH="$BASE/config/grafana/dashboards/gpu-overview.json" \
  TEAMGPU_HOME="$BASE" \
  nohup "$BASE/apps/grafana/bin/grafana" server \
    --homepath "$BASE/apps/grafana" \
    >>"$BASE/logs/grafana-console.log" 2>&1 &
  echo "$!" >"$BASE/run/grafana.pid"
fi

target_file_tmp="$BASE/config/gpu-exporters.yml.tmp"
printf '%s\n' '[]' >"$target_file_tmp"
index=0

while IFS=$'\t' read -r name destination ssh_port key_file; do
  [[ -z "${name:-}" || "$name" == \#* ]] && continue
  [[ "$name" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid target name: $name" >&2; exit 1; }
  [[ "$destination" =~ ^[A-Za-z0-9._@:-]+$ ]] || { echo "Invalid SSH destination for $name" >&2; exit 1; }
  [[ "$ssh_port" =~ ^[0-9]+$ ]] || { echo "Invalid SSH port for $name" >&2; exit 1; }
  key_file="${key_file:-id_ed25519_teamgpu}"
  if [[ ! "$key_file" =~ ^[A-Za-z0-9._-]+$ || ! -r "$BASE/secrets/$key_file" ]]; then
    echo "Invalid or unreadable SSH key for $name: $key_file" >&2
    exit 1
  fi

  exporter_port=$((9835 + index))
  poller_name="gpu-exporter-$name"
  server_address="${destination##*@}"
  ssh_command="ssh -i $BASE/secrets/$key_file -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=8 -o ServerAliveInterval=20 -o StrictHostKeyChecking=yes -p $ssh_port $destination nvidia-smi"
  start_background "$poller_name" \
    "$BASE/apps/nvidia-gpu-exporter/nvidia_gpu_exporter" \
    --web.listen-address="127.0.0.1:$exporter_port" \
    --collect.interval="${GPU_POLL_INTERVAL_SECONDS:-60}s" \
    --collect.timeout=15s \
    --nvidia-smi-command="$ssh_command"

  if [[ "$index" -eq 0 ]]; then
    : >"$target_file_tmp"
  fi
  {
    printf '%s\n' '- targets:'
    printf '    - "127.0.0.1:%s"\n' "$exporter_port"
    printf '%s\n' '  labels:'
    printf '    node: "%s"\n' "$name"
    printf '    server: "%s"\n' "$server_address"
    printf '    ssh_target: "%s"\n' "$destination"
  } >>"$target_file_tmp"
  index=$((index + 1))
done <"$BASE/config/targets.tsv"

mv "$target_file_tmp" "$BASE/config/gpu-exporters.yml"
