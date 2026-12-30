# Drive/CAN bench bring-up runbook (issue #18)

> **Status:** Procedure only. No physical drive, CAN adapter or robot has been
> used in this repository. **Virtual-bus evidence is E1 only** and is never
> physical validation. This runbook does not implement or certify a safety
> function; the safety chain is a prerequisite owned by issue #20 and the
> safety workstream.

This runbook is the supervised procedure for the first physical bring-up of the
drive daemon and CiA 402 master described in
[CAN_BENCH_VALIDATION.md](CAN_BENCH_VALIDATION.md). Read that document and
[FAULT_REACTION_MATRIX.md](FAULT_REACTION_MATRIX.md) first.

## 1. Evidence boundary

| Evidence | What produced it | What it proves |
|---|---|---|
| E1 (software) | `python tools/run_drive_bench_check.py --simulate`, unit tests, virtual bus | The harness, codec and master-side code path run; **nothing about a real drive** |
| E2 (component hardware) | `python tools/run_drive_bench_check.py --bus socketcan:can0 ...` against a real drive | That drive accepted the sequence, moved and reported sanely on the bench |

The virtual bus uses in-process `VirtualCiA402Drive` slaves and a
`VirtualCanBus`. A passing `--simulate` run is a tool self-test, not a bench
result. Never copy a simulated conformance record into a hardware evidence
slot or emit its parameters as `MEASURED`; `--emit-params` marks simulated
values `REC`/`UNRESOLVED` for this reason.

## 2. Safety perimeter and supervision

The bench is supervised-only. No unattended operation and no operation near
people.

- Mark a physical perimeter around the bench; keep people outside it while
  power is applied. Use a barrier or tape and a second person as observer.
- Secure the drive or lift the wheels so the robot cannot drive away; clamp
  the bench fixture and keep loose cables clear of rotating parts.
- Use a bench-rated power supply with a current limit and a physical
  disconnecting device in reach of the operator.
- Only one person commands motion; that person owns the emergency stop and
  announces every enable and motion command.
- Stop immediately for smoke, unusual noise, uncontrolled motion, a loose
  cable, or any unexpected feedback. Do not troubleshoot with power applied.

## 3. Safety chain requirements (hard prerequisites)

These items are not implemented in this repository and must be provided by the
physical setup (issue #20; [FAULT_REACTION_MATRIX.md](FAULT_REACTION_MATRIX.md)
rows 12–14):

| Function | Requirement | Status in repository |
|---|---|---|
| Emergency stop | Hardwired stop in an independent safety circuit; does not depend on ROS, the daemon, or the CAN bus | `[UNRESOLVED]` — no circuit; only the software `SafetyStatus` message exists, fed by a simulated source in tests |
| Safe torque off / safe stop | Drive STO or equivalent safety input wired to the safety circuit; reaction time measured and recorded | `[UNRESOLVED]` — no wiring, drive not selected |
| Protective scanner / field | Scanner outputs into the safety domain where the bench or vehicle uses one; field violation removes motion enable independently of software | `[UNRESOLVED]` — no scanner source outside simulation |
| Holding brake / power loss | Defined behaviour on power loss or fault (brake or controlled stop), recorded | `[UNRESOLVED]` — no brake in the reference configuration |

The ROS safety gate and `safety_gate_consumer` are software-side groundwork
only. A Boolean ROS topic is not a safety channel. Do not start the physical
bring-up until the E-stop and STO requirements are satisfied and witnessed.

## 4. Equipment checklist

- [ ] CiA 402 drive (or ODrive in CiA 402 mode) with its EDS/manual.
- [ ] SocketCAN-capable CAN adapter or the robot CAN bus.
- [ ] Bench power supply with current limit and disconnect.
- [ ] Correct bus termination (120 Ω at both ends `[REC]` — standard CAN bus practice, verify against drive manual; see [CAN_BENCH_VALIDATION.md](CAN_BENCH_VALIDATION.md)) and a common ground.
- [ ] Drive configured for the intended node id and bitrate.
- [ ] Wired E-stop and STO/safety input verified before motion.
- [ ] Linux bench host with `python-can` installed (`pip install "python-can>=4.2,<5.0"`).
- [ ] `candump`/`cansend` from `can-utils` for independent bus inspection.
- [ ] Observer present; perimeter marked; no people or property in the motion envelope.

## 5. EDS mapping requirements

`config/drives/ref-amr-diff-v1.yaml` is a placeholder mapping and must be filled
from the delivered drive's EDS before the bench run:

| Field | Requirement | Current state |
|---|---|---|
| `model` | Drive model from its EDS | `unconfigured` (`[UNRESOLVED]`) |
| `node_id` | Matches the drive's configured node id | placeholder `[REC]` |
| `heartbeat_period` | Drive producer period from its EDS | placeholder `[REC]` |
| `heartbeat_timeout` | Node-guarding deadline, ≥ 2× measured heartbeat period | placeholder `[REC]` |
| `rpdo1` / `tpdo1` / `tpdo2` | Mapped objects, byte lengths, signedness, scaling from the drive EDS | Valtoryn default layout `[REC]` |
| `sdo_timeout` | Drive SDO response budget | placeholder `[REC]` |

Record every changed value and its source (EDS page/section) in the change
description. Do not invent a specification: if the EDS does not state a value,
measure it on the bench and mark it measured with the record. A wrong mapping
fails `pdo_layout` or produces wrong velocity; it must not be worked around in
code (ADR-014 keeps `ros2_canopen` as the fallback if the daemon shows a real
protocol gap).

## 6. Supervised-only flags and sequence

The daemon refuses a `socketcan:` bus unless `--allow-unvalidated-physical-bus`
is passed (`src/valtoryn_drive/valtoryn_drive/daemon_cli.py`). This flag:

- is **supervised bench use only**;
- acknowledges that the physical path is unvalidated and has no safety channel;
- must never be enabled by default, in launch files, in containers or in CI;
- is removed again (command and any override file) at the end of the session.

The bench harness `tools/run_drive_bench_check.py` opens the bus directly and
does not host virtual slaves when `--simulate` is absent. Run the self-test
first, then the supervised hardware run:

```bash
# 0. First verify the tool itself, no hardware (E1 only).
python tools/run_drive_bench_check.py --simulate \
    --eds config/drives/ref-amr-diff-v1.yaml

# 1. Bring up the interface and confirm the drive transmits.
#    500000 is an illustrative example [REC]; match the delivered drive's EDS/manual.
ip link set can0 up type can bitrate 500000   # illustrative [REC]; must match the drive
candump can0                                  # expect heartbeats / boot-up

# 2. Supervised hardware bench run (E2 only if a real drive moves).
python tools/run_drive_bench_check.py --bus socketcan:can0 \
    --eds config/drives/ref-amr-diff-v1.yaml \
    --out generated/drive_conformance.json
```

Exit codes: 0 all checks pass, 3 skipped (no `python-can` or no interface),
4 a check failed. Record the commit, host, adapter, drive firmware, EDS file
and operator with the output.

## 7. Bring-up checklist

- [ ] Safety chain (§3) verified and witnessed; observer present.
- [ ] Bench power off; wheels secured or lifted; perimeter clear.
- [ ] EDS mapping filled in and reviewed against the drive manual.
- [ ] Termination and common ground checked with power off.
- [ ] Interface up at the drive bitrate; heartbeats visible in `candump`.
- [ ] `--simulate` self-test passes (E1; does not substitute for the bench run).
- [ ] Power on with current limit; no motion enabled yet.
- [ ] Run the bench harness; check `bus`, `nmt_enable`, `statusword`,
      `heartbeat`, `pdo_layout`, `rpdo_motion`, `tpdo_feedback` results.
- [ ] If a check fails, stop and record the detail; do not disable checks.
- [ ] Disable the drive, power down, remove the supervised flag override.
- [ ] Keep `generated/drive_conformance.json` out of git; it is untracked.
- [ ] Only for an E2 record (`evidence: E2`, real hardware): merge
      `--emit-params` output into `config/parameters/ref-amr-diff-v1.yaml`
      and run `python tools/check_params.py config/parameters/ref-amr-diff-v1.yaml`.
- [ ] Close issue #18 only with the recorded conformance evidence attached.

## 8. Abort and rollback procedure

When motion is unexpected or any safety concern occurs:

1. Press the hardwired emergency stop.
2. Remove drive motion enable / STO and switch off bench power at the
   disconnecting device.
3. Do not reset or re-enable until the cause is understood; keep everyone
   clear of the bench.
4. Save the console output and `candump` capture as evidence. Record the
   anomaly in the campaign log; do not delete an aborted run.

Rollback after the session or a failed run:

- remove `--allow-unvalidated-physical-bus` from commands and any wrapper;
- revert any unverified `config/drives/*.yaml` mapping change (or mark it
  `[UNRESOLVED]` with the failure detail) so it is not treated as verified;
- discard or mark invalid any conformance record not produced by the real
  hardware run — simulated values stay `REC`/`UNRESOLVED`;
- re-run `python tools/run_drive_bench_check.py --simulate` and the unit tests
  to confirm the software path is intact;
- record the rollback and open or update the relevant issue with the evidence.

## 9. What remains hardware-only

A real drive accepting NMT/PDO, moving and reporting correctly; actual
heartbeat period, node-guard deadline and PDO mapping from its EDS; per-drive
CiA 402 conformance with optional-function variance; electrical checks
(termination, bitrate, wiring, power); and the independent safety chain. None
of these exists in this repository today, and no E2 record has been produced.

Related: [CAN_BENCH_VALIDATION.md](CAN_BENCH_VALIDATION.md),
[E3_CAMPAIGN_PLAN.md](E3_CAMPAIGN_PLAN.md),
[Fault-reaction matrix](FAULT_REACTION_MATRIX.md), issue #18.
