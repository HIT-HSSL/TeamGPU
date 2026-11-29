# Deployment

This guide installs TeamGPU on one central Linux host and enrolls remote NVIDIA GPU nodes without a persistent node-side agent.

## 1. Prerequisites

Central host:

- Linux x86-64
- Python 3.8 or newer
- OpenSSH client, `curl`, and `tar`
- Network access to GPU nodes over SSH
- Network access from team browsers to the Grafana port

GPU nodes:

- Linux with NVIDIA drivers and `nvidia-smi`
- OpenSSH server
- `bash`, `ps`, `awk`, and `xargs`

## 2. Clone the Repository

```bash
export TEAMGPU_HOME="${TEAMGPU_HOME:-$HOME/services/teamgpu}"
git clone https://github.com/HIT-HSSL/TeamGPU.git "$TEAMGPU_HOME"
cd "$TEAMGPU_HOME"
mkdir -p apps secrets data logs run
chmod 700 secrets
```

Keep `TEAMGPU_HOME` exported when using a non-default location.

## 3. Install Runtime Dependencies

Download the tested releases from their official release pages:

- [Prometheus releases](https://github.com/prometheus/prometheus/releases)
- [Grafana OSS downloads](https://grafana.com/grafana/download)
- [nvidia_gpu_exporter releases](https://github.com/utkuozdemir/nvidia_gpu_exporter/releases)

Extract or copy them into this layout:

```text
$TEAMGPU_HOME/apps/prometheus/prometheus
$TEAMGPU_HOME/apps/grafana/bin/grafana
$TEAMGPU_HOME/apps/nvidia-gpu-exporter/nvidia_gpu_exporter
```

The tested versions are listed in the project README. Vendor archives and extracted application trees are intentionally ignored by Git.

## 4. Create the Grafana Administrator Password

```bash
openssl rand -base64 24 > "$TEAMGPU_HOME/secrets/grafana-admin-password"
chmod 600 "$TEAMGPU_HOME/secrets/grafana-admin-password"
```

The initial administrator username is `admin` unless `GRAFANA_ADMIN_USER` is set. Grafana stores the account in its database after first startup.

## 5. Create a Dedicated Polling Key

```bash
ssh-keygen -t ed25519 \
  -f "$TEAMGPU_HOME/secrets/id_ed25519_teamgpu" \
  -C teamgpu-poller
chmod 600 "$TEAMGPU_HOME/secrets/id_ed25519_teamgpu"
```

Do not add either key file to Git.

## 6. Install the Restricted Helpers on Each GPU Node

Use an existing administrator login for initial enrollment:

```bash
ssh gpuadmin@gpu-a.example.org 'mkdir -p ~/.local/bin && chmod 700 ~/.local/bin'
scp bin/gpu-dashboard-nvidia-smi bin/gpu-user-snapshot \
  gpuadmin@gpu-a.example.org:.local/bin/
ssh gpuadmin@gpu-a.example.org \
  'chmod 700 ~/.local/bin/gpu-dashboard-nvidia-smi ~/.local/bin/gpu-user-snapshot'
```

Append the polling public key to the node user's `~/.ssh/authorized_keys` with this prefix:

```text
no-agent-forwarding,no-port-forwarding,no-pty,no-user-rc,no-X11-forwarding,command=".local/bin/gpu-dashboard-nvidia-smi"
```

The complete line is the prefix, one space, and the contents of `secrets/id_ed25519_teamgpu.pub`. The forced-command wrapper permits only `nvidia-smi` queries and the fixed user snapshot helper.

Verify that the central host knows the node host key and that the restricted key works:

```bash
ssh -i "$TEAMGPU_HOME/secrets/id_ed25519_teamgpu" \
  -o IdentitiesOnly=yes gpuadmin@gpu-a.example.org nvidia-smi -L
```

## 7. Create the Target Inventory

```bash
cp "$TEAMGPU_HOME/examples/targets.tsv" "$TEAMGPU_HOME/config/targets.tsv"
```

Edit `config/targets.tsv`. It is tab-separated:

```text
name    user@host    ssh_port    key_file
```

Alternatively, start with only the comment line and enroll a target through the helper:

```bash
TEAMGPU_HOME="$TEAMGPU_HOME" bin/add-target.sh \
  gpu-a gpuadmin@gpu-a.example.org 22 id_ed25519_teamgpu
```

The helper verifies `nvidia-smi` before writing the target.

## 8. Start TeamGPU

```bash
chmod +x bin/*.sh bin/gpu-dashboard-nvidia-smi bin/gpu-user-snapshot bin/gpu_user_poller.py
TEAMGPU_HOME="$TEAMGPU_HOME" bin/start-all.sh
TEAMGPU_HOME="$TEAMGPU_HOME" bin/status.sh
```

Open Grafana at:

```text
http://monitor.example.org:3000
```

Sign in with the administrator username and the password created in step 4. The `TeamGPU Overview` dashboard is provisioned automatically.

## 9. Operations

Stop all managed processes:

```bash
TEAMGPU_HOME="$TEAMGPU_HOME" bin/stop-all.sh
```

Configuration changes:

- Grafana reloads dashboard files every 60 seconds.
- Prometheus requires a restart after editing `config/prometheus.yml`.
- Target changes are applied by restarting through `bin/stop-all.sh` and `bin/start-all.sh`.

Optional environment variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `TEAMGPU_HOME` | `$HOME/services/teamgpu` | Installation root |
| `GPU_POLL_INTERVAL_SECONDS` | `60` | SSH polling interval |
| `GRAFANA_HTTP_ADDR` | `0.0.0.0` | Grafana listen address |
| `GRAFANA_HTTP_PORT` | `3000` | Grafana listen port |
| `PROMETHEUS_RETENTION_TIME` | `30d` | Time-series retention |
| `PROMETHEUS_RETENTION_SIZE` | `5GB` | Storage cap |

## Troubleshooting

Target is down:

```bash
TEAMGPU_HOME="$TEAMGPU_HOME" bin/status.sh
tail -n 100 "$TEAMGPU_HOME/logs/gpu-exporter-gpu-a.log"
```

User table is stale:

```bash
curl -fsS http://127.0.0.1:9840/metrics | grep gpu_user_poll_success
tail -n 100 "$TEAMGPU_HOME/logs/gpu-user-poller.log"
```

No dashboard data:

```bash
curl -fsS http://127.0.0.1:9091/-/ready
curl -fsS http://127.0.0.1:9091/api/v1/targets
```
