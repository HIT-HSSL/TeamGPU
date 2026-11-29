# Security

TeamGPU uses SSH to execute read-only GPU inspection commands. Treat the central host as monitoring infrastructure and keep its credentials narrowly scoped.

## Dedicated Key

Use a dedicated polling key rather than a personal SSH key. Store the private key only under `$TEAMGPU_HOME/secrets`, set mode `600`, and never copy it into the repository.

Each target row may name a different key file. This is useful when servers have different owners or access policies.

## Forced Command

The recommended `authorized_keys` entry disables forwarding, PTY allocation, user startup files, and arbitrary commands. The provided `gpu-dashboard-nvidia-smi` wrapper accepts only:

- `nvidia-smi` and validated arguments
- `.local/bin/gpu-user-snapshot`

The snapshot helper runs fixed `nvidia-smi` and `ps` queries. It does not accept user-controlled arguments.

## Host-Key Verification

Runtime polling uses `StrictHostKeyChecking=yes`. Enroll and verify each target host key before unattended polling. Investigate host-key changes instead of disabling verification.

## Network Exposure

Prometheus, exporters, and the GPU-user poller listen on loopback. Expose only Grafana to the team network. Use a firewall, reverse proxy, TLS, or VPN when the network is not fully trusted.

## User Visibility

The dashboard reports Linux usernames associated with GPU processes. Limit Grafana access to the intended team and follow local privacy policy. Viewer accounts are sufficient for most users.

## Repository Hygiene

The following paths are ignored and must remain untracked:

- `config/targets.tsv`
- `secrets/`
- `data/`, `logs/`, `run/`, and `apps/`
- downloaded archives and key files

Run the repository safety test before every push:

```bash
python3 tests/test_repository_safety.py
```

Use `TEAMGPU_FORBIDDEN_TERMS` locally to scan organization-specific host aliases and usernames without writing them into the repository.

## Rotation and Removal

To revoke monitoring access, remove the polling public-key line from the target user's `authorized_keys`. To rotate a key, create a new key pair, install the new public key, update the target's key filename, verify polling, and then remove the old key.
