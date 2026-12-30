# VDA 5050 v3 live fleet-master interoperability procedure

> **Status: `BLOCKED-HW/LIVE` (untested).** No independent third-party VDA 5050 fleet master has been tested against `VdaMqttGateway` in this repository. Current automated evidence covers unit tests and an embedded/containerized **Eclipse Mosquitto 2 broker smoke test** (`tools/mosquitto_smoke_check.py`, `tests.test_vda_mqtt_live`) — broker transport only, **not** live fleet-master interoperability.
> **Related:** [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md), [FLEET_SCALE_AND_MULTI_SITE.md](FLEET_SCALE_AND_MULTI_SITE.md), [R10 — VDA 5050 conformance](../research/10-vda5050-conformance.md), issues `#256`, `#259`, `#322`, `#323`, `#329`, `#347`, `#363`.

## 1. Current tested vs untested boundary

| Scope | Status | Evidence |
|---|---|---|
| Topic layout, serialization, fake-client unit tests | **Tested** (`E0`) | `tests/test_vda5050.py`, `tests/test_vda_addressing.py`, `tests/test_vda_mqtt.py`, `tests/test_vda_orders.py` |
| Eclipse Mosquitto 2 broker round-trip (CI container) | **Tested** (`E1`) | `tools/mosquitto_smoke_check.py`, `tests/test_vda_mqtt_live.py` |
| Independent live third-party VDA 5050 fleet master | **`BLOCKED-HW/LIVE` — Untested** | No live master available in CI or in the current development environment |

## 2. Known open gaps (must be resolved or scoped before claiming conformance)

- `#363` — gateway plans its own path from first to last node instead of following the released order route.
- `#329` — orders with a horizon and order updates are refused.
- `#323` — multi-node orders with node actions are accepted without executing actions.
- `#256` — single-vehicle last will still publishes `CONNECTIONBROKEN` instead of `CONNECTION_BROKEN` (§7.7).
- `#322` — 3.0.1 schema validation reports conforming `instantActions` messages refused.
- `#347` / `#259` — live interoperability run against an independent master (e.g. NVIDIA Mission Dispatch or equivalent).
- QoS alignment: `order` and `instantActions` subscribe at QoS 1 (§4.1 specifies QoS 0), and last will is registered for a single vehicle only.

## 3. Repeatable live-test procedure

When a live independent VDA 5050 v3 master and test broker are available:

1. **Isolate broker and credentials:** launch a dedicated Mosquitto 2 (or site broker) with TLS enabled, per-site ACLs, and namespace `vda5050/v3/<manufacturer>/<serialNumber>/#` (never share production credentials).
2. **Start gateway against the broker using `tools/run_vda_bridge.py`:**
   ```bash
   python tools/run_vda_bridge.py \
     --broker-host <host> \
     --broker-port 8883 \
     --tls-ca /path/to/ca.pem \
     --manufacturer valtoryn \
     --facility facilities/warehouse_ref.yaml \
     --sim
   ```
   Notes:
   - Use `--sim` (software simulation backend) first; never connect physical motors without closing issues `#18`–`#20` and establishing an independent certified safety domain.
   - `DEFAULT_ROBOT_SERIALS` maps `amr_01` → `AMR-001` and `amr_02` → `AMR-002`; pass `--username` / `--password` only if required by a test broker (avoid putting real credentials in shell history or process argv).
   - For local smoke checks without an external broker, use `--local-broker` instead of a remote host.
3. **Verify master-to-gateway flows (record every message verbatim):**
   - `connection` message (`ONLINE`, `OFFLINE` on clean `close()`, last-will behavior on drop).
   - `state` messages validate against `schemas/vda5050/state.schema.json` and the master's own schema validator.
   - Multi-node fully released `order` accepted, executed in simulation, and reported completed.
   - Partial/horizon order and order update refused cleanly with explicit error state (until `#329` lands).
   - Supported `instantActions` (`startPause`, `stopPause`, `cancelOrder`, `clearInstantActions`, `stateRequest`) produce expected `instantActionStates` transitions.
   - Unknown `instantActions` fail closed (`FAILED` + error reported).
   - Duplicate/replayed `orderId` across robots refused; repeated identical message ignored.
   - Broker disconnect/reconnect reconciles state without ghost order execution.
4. **Capture evidence & provenance:** save raw MQTT transcript (redacting credentials), broker version, master name/version, repository commit SHA, UTC timestamps, and SHA-256 checksums under `generated/vda_live_<date>/`.
5. **Update boundary claim:** update `config/interop/interoperability-matrix.yaml` and `IMPLEMENTATION_STATUS.md` **only** for the exact master name, version, and flows verified in step 3. Keep all untested flows and conformance gaps explicitly labelled.

## 4. Pass/fail gate for claiming live interoperability

A claim of "tested with `<Master Name vX.Y>`" requires:

- 100% of step 3 checks executed with retained, checksummed transcripts;
- zero unhandled exceptions or silent state desyncs;
- explicit scope statement listing the master version, broker version, commit SHA, and remaining gaps (`#256`, `#322`, `#323`, `#329`, `#363` if still open).

Until such a record exists, **do not claim live VDA 5050 interoperability**.
