#!/usr/bin/env bash
set -euo pipefail

TEAMGPU_HOME="${TEAMGPU_HOME:-$HOME/services/teamgpu}"
BASE="$TEAMGPU_HOME"

if [[ "$#" -lt 2 || "$#" -gt 4 ]]; then
  echo "Usage: $0 NAME USER@HOST [SSH_PORT] [KEY_FILE]" >&2
  exit 2
fi

name="$1"
destination="$2"
ssh_port="${3:-22}"
key_file="${4:-id_ed25519_teamgpu}"

[[ "$name" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid name" >&2; exit 2; }
[[ "$destination" =~ ^[A-Za-z0-9._@:-]+$ ]] || { echo "Invalid SSH destination" >&2; exit 2; }
[[ "$ssh_port" =~ ^[0-9]+$ ]] || { echo "Invalid SSH port" >&2; exit 2; }
[[ "$key_file" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid key file" >&2; exit 2; }
[[ -r "$BASE/secrets/$key_file" ]] || { echo "Unreadable key file: $key_file" >&2; exit 2; }

if awk -F '\t' -v name="$name" '$1 == name { found=1 } END { exit !found }' "$BASE/config/targets.tsv"; then
  echo "Target already exists: $name" >&2
  exit 1
fi

ssh -i "$BASE/secrets/$key_file" -o IdentitiesOnly=yes \
  -o BatchMode=yes -o ConnectTimeout=10 -o StrictHostKeyChecking=accept-new \
  -p "$ssh_port" "$destination" \
  'nvidia-smi --query-gpu=name,memory.total --format=csv,noheader'

printf '%s\t%s\t%s\t%s\n' "$name" "$destination" "$ssh_port" "$key_file" >>"$BASE/config/targets.tsv"
"$BASE/bin/stop-all.sh"
"$BASE/bin/start-all.sh"
