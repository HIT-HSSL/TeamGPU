# TeamGPU

TeamGPU is a lightweight GPU fleet dashboard for research teams. A central Linux host polls NVIDIA GPU servers over SSH, stores metrics in Prometheus, and presents fleet status in Grafana. GPU nodes do not run a persistent monitoring agent.

## Features

- Fleet-wide GPU utilization, VRAM, temperature, power, and clock metrics.
- Readable `Server | GPU | Model` identities instead of UUID-only legends.
- Top two Linux users per GPU, ranked by allocated VRAM.
- Per-target SSH identities and non-default SSH ports.
- Restricted-command SSH setup for read-only monitoring.
- Grafana Viewer accounts for team access.
- Runtime data, targets, credentials, and vendor binaries excluded from Git.

## Architecture

```text
GPU nodes -- SSH/nvidia-smi + ps --> central exporters
central exporters --> Prometheus --> Grafana
```

The central host runs one `nvidia_gpu_exporter` process per target and a small Python user-attribution poller. Prometheus and the exporters listen only on loopback; Grafana is the only service intended for team access.

## Tested Versions

| Component | Version |
| --- | --- |
| Grafana OSS | 13.3.2 |
| Prometheus | 3.16.0 |
| nvidia_gpu_exporter | 2.0.0 |
| Python | 3.8+ |

Other recent versions may work, but the versions above match the tested deployment.

## Quick Start

1. Follow [Deployment](docs/deployment.md) to install dependencies and enroll GPU nodes.
2. Review [Security](docs/security.md) before granting the polling key access.
3. Use [Grafana Users](docs/grafana-users.md) to create Viewer accounts.

The default installation root is `$HOME/services/teamgpu`. Override it by exporting `TEAMGPU_HOME` before running any script.

## Repository Contents

```text
bin/                 Runtime, SSH wrapper, and user-polling scripts
config/              Prometheus and Grafana configuration
examples/            Safe configuration examples
docs/                Deployment and operations guides
tests/               Runtime, dashboard, and leak-prevention tests
```

## Verification

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

To add organization-specific leak checks locally:

```bash
export TEAMGPU_FORBIDDEN_TERMS='internal-user,internal-host-alias'
python3 tests/test_repository_safety.py
```

Do not commit the real `config/targets.tsv`, anything under `secrets/`, or runtime directories.

## License

MIT
