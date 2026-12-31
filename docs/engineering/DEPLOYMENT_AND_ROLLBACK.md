# Deployment Profiles, Health Checks, and Rollback Guide

This guide documents configuration profiles, validation checks, startup and
shutdown commands, and rollback steps for the warehouse robotics digital-twin
server. It intentionally does **not** introduce Kubernetes or claim that a live
production deployment has been executed.

## Environment Profiles

Templates live under `config/deployments/`:

- `config/deployments/dev.env.example` — local development (`127.0.0.1:8080`, in-memory replay).
- `config/deployments/sim.env.example` — reproducible simulation (`VALTORYN_PROFILE=sim`, optional SQLite replay DB).
- `config/deployments/hil.env.example` — hardware-in-the-loop template (`VALTORYN_PROFILE=hil`, defaults to virtual CAN bus `virtual:hil0`).
- `config/deployments/prod.env.example` — hardened template requiring `VALTORYN_API_TOKEN` or `VALTORYN_CREDENTIALS_FILE` and TLS (either direct or reverse proxy termination).
- `config/deployments/hardware.env.example` — supervised physical-hardware bench template (`VALTORYN_PROFILE=hardware`, requires credentials, robot/drive configs, non-virtual CAN bus, and explicit `VALTORYN_ALLOW_UNVALIDATED_HARDWARE=true` opt-in).

### Key Environment Variables

| Variable | Default | Description |
|---|---|---|
| `VALTORYN_PROFILE` | `sim` | One of `dev`, `sim`, `hil`, `prod`, `hardware`. |
| `VALTORYN_HOST` | `127.0.0.1` | Bind host (`0.0.0.0` without auth is rejected in `prod`). |
| `VALTORYN_PORT` | `8080` | TCP port (`1`–`65535`). |
| `VALTORYN_SYNC_HZ` | `4.0` | Digital-twin sync sampling frequency (`0.25`–`60.0` Hz). |
| `VALTORYN_STALE_AFTER_S` | `5.0` | Seconds without state update before marking `STALE`. |
| `VALTORYN_REPLAY_DB` | unset (`:memory:`) | Path to SQLite replay database file (WAL mode enabled on disk). |
| `VALTORYN_MAX_SESSIONS` | `50` | Max retained replay sessions per warehouse. |
| `VALTORYN_API_TOKEN` | unset | Bearer token for API authentication (required in `prod`/`hardware` if no credentials file). |
| `VALTORYN_CREDENTIALS_FILE` | unset | Path to scoped credentials file for RBAC. |
| `VALTORYN_TLS_CERT` / `VALTORYN_TLS_KEY` | unset | Optional TLS cert/key paths (warning issued in `prod` if unset). |
| `VALTORYN_ROBOT_CONFIG` | unset | Robot configuration YAML path (required in `hardware`). |
| `VALTORYN_DRIVE_CONFIG` | unset | Drive EDS configuration YAML path (required in `hardware`). |
| `VALTORYN_DRIVE_DAEMON_URL` | unset | Loopback/configured TCP endpoint for `DriveDaemon`. |
| `VALTORYN_CAN_BUS` | unset | CAN bus spec (`virtual:*` rejected in `hardware`; `socketcan:*` requires opt-in in `hil`). |
| `VALTORYN_ALLOW_UNVALIDATED_HARDWARE` | `false` | Explicit opt-in required for `hardware` profile or `socketcan:` under `hil`. |

## Configuration Validation & Health Checks

Validate the current environment without starting external infrastructure:

```powershell
$env:PYTHONPATH = "$PWD\src\valtoryn_facility;$PWD\src\valtoryn_drive;$PWD\src\valtoryn_lifecycle;$PWD\src\valtoryn_safety"
py -c "import json; from valtoryn_facility.deployment_config import evaluate_deployment; print(json.dumps(evaluate_deployment(), indent=2))"
```

While the server is running:

- `GET /api/v1/health` — core API liveness check.
- `GET /api/v1/v2/platform/sync` — digital-twin sync state, checksum, staleness, latency, active session, warehouse count, and deployment report.
- `GET /api/v1/v2/platform/deployment` — returns `"deployment_state": "configured_not_verified_live"`, runtime Python/OS metadata, validation `issues`, and `warnings`.

## Docker Build & Run (Single-Node)

Using the existing repository `Dockerfile`:

```bash
docker build -t valtoryn-warehouse:0.1.0 .
docker run --rm -p 8080:8080 \
  --env-file config/deployments/sim.env.example \
  valtoryn-warehouse:0.1.0
```

Stop cleanly with `Ctrl+C` or `docker stop <container>` so SQLite flushes its
WAL journal before exit.

## Backup & Rollback Procedure

1. **Back up replay data** before upgrading using `SessionReplayStore.backup_to(dest)`
   (SQLite online backup API) so the copy is consistent while running.
2. **Pin versions by Git commit SHA / container tag** before deployment.
3. **Roll back application** if health checks or sync invariants regress:
   - Stop the running container/process cleanly.
   - Start the previous known-good image tag or check out the previous commit SHA.
   - Restore the SQLite replay backup only if the schema version changed or data
     was corrupted.
4. **Verify recovery** via `GET /api/v1/health`, `GET /api/v1/v2/platform/sync`,
   and confirm `sync_state` transitions to `SYNCED` (or `REPLAY` when reviewing
   archived sessions).
