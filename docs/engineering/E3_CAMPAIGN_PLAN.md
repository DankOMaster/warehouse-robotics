# E3 campaign plan — physical vehicle validation (issue #21)

> **Status:** Plan and tooling only. No E3 campaign has been executed and no
> E3 data exists in this repository. Every limit and series below is a proposal
> (`[REC]`) or a calculation (`[CALC]`); none is a measured robot result.
> **Evidence level of this document:** E0/E1 (software and documentation).
> **Basis:** [VALIDATION_STRATEGY.md](VALIDATION_STRATEGY.md) §4,
> [E3_THRESHOLD_PROTOCOL.md](E3_THRESHOLD_PROTOCOL.md),
> [FAULT_REACTION_MATRIX.md](FAULT_REACTION_MATRIX.md), issue #21.

## 1. Purpose and scope

E3 means **vehicle validation in the real environment with a ground-truth
referent**. This plan makes the first E3 campaign repeatable and
machine-checkable. It defines what to measure, how to record it, and which
conditions a report must satisfy before the E4 readiness gate accepts it.

E3 is not safety validation and not a production claim. Protective functions
follow the separate L0–L4 safety ladder and the ISO 3691-4 workstream
(issue #20 and SP-4 in [SITE_PILOT.md](SITE_PILOT.md)).

Scope of the first campaign (`[REC]`, protocol v0):

- pose and yaw error against ground truth (F4, F14);
- commanded-vs-actual velocity error (F5);
- payload sensitivity (F9) and floor-type effect (F18 prerequisite);
- fault-injection checks required by VALIDATION_STRATEGY §2.6.

Out of scope for v0 and still open: stopping distance (F6), slip (F7), motor
electrical curves (F8), sensor noise (F10–F12), latency percentiles (F13),
energy (F15) and site network/traffic distributions (F16–F17). See
[E3_THRESHOLD_PROTOCOL.md](E3_THRESHOLD_PROTOCOL.md) §10.

## 2. Robot configuration and variant

The vehicle under test must be recorded by its configuration and variant so the
E4 gate can check the same variant later. The reference configuration is
`config/robots/ref-amr-diff-v1.yaml` (variant `diff-v1`); a second variant
exists in `config/robots/ref-amr-diff-v2.yaml`. Before a campaign:

- record `robot`, `variant`, and the exact configuration file revision used;
- record the drive EDS values measured on the bench (issue #18) in
  `config/drives/ref-amr-diff-v1.yaml` — the file is a placeholder today;
- confirm IMU and sensor parameters have measured provenance (issue #19) or
  state that they remain assumed, which caps dependent results at E0/E1.

No physical robot has been built and validated against this configuration in
this repository. The configuration values include estimates and are not a
frozen bill of materials ([IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md)).

## 3. Instrumentation and ground truth (VS-2)

Prerequisites before the first run:

| Item | Requirement | Status |
|---|---|---|
| Ground-truth pose | Motion capture or total station; method, reference and calibration recorded | `[REC]`; method not selected (`[UNRESOLVED]`, VS-2) |
| Ground-truth uncertainty | Measured and recorded in `ground_truth.uncertainty_m`; must be smaller than the tightest limit being tested | `[UNRESOLVED]` |
| Clock alignment | Ground-truth and robot streams share a clock (PTP, NTP with measured offset, or hardware trigger); record method and drift | `[UNRESOLVED]` |
| Robot pose stream | Localisation estimate in the `map` frame, ≥ 20 Hz | `[REC]` |
| Ground-truth stream | Pose in the same frame after recorded frame transform, ≥ 50 Hz | `[REC]` |
| Command/telemetry | Commanded body velocity and actual body velocity recorded per sample | required by `tools/eval_run.py` |
| Logging storage | Raw JSONL retained with checksum; no post-capture editing | required |

A run with unsynchronised streams or an unrecorded ground-truth transform
cannot support `position_rmse_m` or `yaw_rmse_rad`.

## 4. Condition matrix

Proposed series (`[REC]`, subject to the rated payload and site survey):

| Axis | Proposed levels | Note |
|---|---|---|
| Floor | `concrete`, `epoxy`, `expansion_joint` | Survey labels; F18 settles the geometry |
| Payload | 0, 25, 50, 75 kg | Top of series depends on rated payload `[UNRESOLVED]` |
| Speed | 0.3, 0.6, 1.0 m/s | Below the 1.2 m/s configured maximum `[EST]` |
| Manoeuvre | `straight_10m`, `turn_360`, `closed_square_10m`, `narrow_aisle`, `stop_restart` | Fixed command sequence, no manual jogging |

The full cross-product is not mandatory for every campaign, but the validated
domain is only what the manifest actually records. A campaign with one floor
or one payload level narrows the E4 envelope and emits a warning from
`tools/e3_campaign.py`. Each condition needs at least `N = 5` repeats
(`[REC]`, protocol §5); a pass report with fewer repeats is rejected by
`tools/e3_report.py`.

## 5. Data capture format

One JSONL log per run, matching the schema in `tools/eval_run.py`:

| Field | Meaning |
|---|---|
| `t` | timestamp (s), monotonic |
| `gt_x`, `gt_y`, `gt_yaw` | ground-truth pose in `map` |
| `est_x`, `est_y`, `est_yaw` | robot estimate in `map` |
| `cmd_vx`, `cmd_vyaw` | commanded body velocities |
| `act_vx`, `act_vyaw` | actual body velocities |
| `payload_kg` | payload carried for the run |
| `floor` | floor label from the survey |

Rules:

- `floor` and `payload_kg` in the log must match the condition in the manifest;
- no row may carry `"synthetic": true` — generated logs are E0/E1 fixtures and
  `tools/e3_campaign.py` refuses them;
- timestamps must be numeric and non-decreasing;
- list every repeat in the campaign manifest (start from
  `config/e3/campaign-template.yaml`), including aborted runs; an aborted run is
  a data point, not a deletion;
- record a SHA-256 checksum per log when possible; a mismatch is refused.

## 6. Fault injection

VALIDATION_STRATEGY §2.6 makes fault injection a mandatory scenario class. In
the E3 manifest and report, each check is recorded under `fault_injection`:

| Field | Meaning |
|---|---|
| `id` | stable check id, e.g. `FI-01` |
| `fault` | fault injected (for example CAN cable disconnect, drive disable) |
| `expected_reaction` | reaction required by the fault-reaction matrix / safety workstream |
| `result` | `pass`, `fail`, or `not_run` |
| `log` | optional reference to the evidence log |

A report with status `pass` must contain at least one check with result
`pass`. Candidate fault classes are listed in
[FAULT_REACTION_MATRIX.md](FAULT_REACTION_MATRIX.md) §2 (emergency stop,
protective scanner field, STO/SS1, CAN loss, compute hang). Their reactions are
`[UNRESOLVED]` today because no hardware safety channel exists (issue #20);
until the safety workstream defines them, `expected_reaction` is filled from
its output and is never invented by the test operator. A software safety gate
is not a substitute for the physical safety chain.

## 7. Evidence labels E0–E4

| Label | Meaning | Example in this repository |
|---|---|---|
| E0 | Static/code inspection, no execution | design review, configuration check |
| E1 | Software simulation, no hardware referent | virtual-bus drive tests, Gazebo runs, `run_drive_bench_check.py --simulate` |
| E2 | Component hardware measurement | real drive on the CAN bench (issue #18) |
| E3 | Vehicle validation with ground truth | this campaign, on the real robot |
| E4 | Operating-environment (site) validation | matched site-vs-simulation pilot (issue #22) |

Simulation evidence never substitutes for E2–E4. Virtual-bus evidence is E1
only. A report is labelled `E3` only when it comes from real hardware logs; the
tool refuses synthetic logs rather than relabelling them.

## 8. Acceptance thresholds and F-dimension criteria

Each report condition carries the threshold rows applied from
`config/thresholds/f-dimensions.yaml` and the resulting verdicts. The
acceptance rule is the one-sided 95 % Student-t bound `U(M,C) ≤ L(M,C)` over
the repeats (protocol §3), not the mean. Proposed limits (`[REC]`, not
measured):

| ID | Metric | Proposed limit | F-dimension |
|---|---|---|---|
| E3-T1 | `position_rmse_m` | ≤ 0.05 m | F4/F14 |
| E3-T2 | `position_max_m` | ≤ 0.15 m | F4 |
| E3-T3 | `yaw_rmse_rad` | ≤ 0.02 rad | F4 |
| E3-T4 | `yaw_max_rad` | ≤ 0.05 rad | F4 |
| E3-T5 | `vel_rmse_mps` | ≤ 0.02 m/s | F5 |
| E3-T6 | `vel_max_mps` | ≤ 0.05 m/s | F5 |
| E3-T7 | `wvel_rmse_rads` | ≤ 0.02 rad/s | F5 |
| E3-T8 | `wvel_max_rads` | ≤ 0.05 rad/s | F5 |
| E3-T9 | `payload_sensitivity_m_per_kg` | ≤ 0.002 m/kg, sign matching the plant | F9 |
| E3-T10 | per-floor `position_rmse_m` spread | ≤ 0.03 m | F14 |
| E3-T11 | run-to-run coefficient of variation | ≤ 0.25 | F4 |
| E3-T12 | null metric count | 0 | all |

Derivations are in [E3_THRESHOLD_PROTOCOL.md](E3_THRESHOLD_PROTOCOL.md) §4.
Every row in the registry is currently `PROPOSED` or `UNRESOLVED`
(issue #23); `tools/e3_campaign.py` refuses to score against a row that is not
`MEASURED`, so a real campaign produces `thresholds_unmeasured` until measured
thresholds exist. `tools/e3_report.py` rejects a `pass` report whose applied
threshold rows are not `MEASURED` with verdict `pass`.

## 9. Running the campaign and checking the report

```bash
# 1. Check the manifest structure before recording anything.
python tools/e3_campaign.py config/e3/campaign-template.yaml --validate-only

# 2. Reduce one run log (evidence E3 is refused for synthetic logs).
python tools/eval_run.py generated/e3/<run>.jsonl --evidence E3 \
    --out generated/e3/<run>.metrics.json

# 3. Run the campaign over the manifest and measured threshold registry.
python tools/e3_campaign.py <campaign>.yaml --out generated/e3_campaign.json

# 4. Validate the machine-checkable report.
python tools/e3_report.py generated/e3_campaign.json

# 5. Check the E4 readiness gate against the report.
python tools/site_pilot_readiness.py <site-pilot-record>.yaml \
    --out generated/site_pilot_readiness.json
```

Exit codes: `e3_campaign.py` 0 pass, 1 measured threshold breached, 2 refused or
incomplete; `e3_report.py` 0 valid, 1 invalid; `site_pilot_readiness.py` 0 ready,
1 invalid record, 2 blocked.

Report format: `schemas/e3-report.schema.json`; skeleton:
`config/e3/report-template.json` (deliberately rejected by the validator);
manifest format: `schemas/e3-campaign.schema.json`.

## 10. Issue map (#18–#23) and current evidence

| Issue | Scope | Software present | Hardware evidence |
|---|---|---|---|
| #18 | CAN bench validation of drive daemon + CiA 402 | `tools/run_drive_bench_check.py`; `--simulate` self-test runs in CI | None; virtual-bus only (E1). See [DRIVE_BENCH_BRINGUP_RUNBOOK.md](DRIVE_BENCH_BRINGUP_RUNBOOK.md) |
| #19 | IMU driver and Allan variance | `tools/allan_variance.py` | None |
| #20 | Physical safety channel and MCU link | safety-gate software logic only | None; no E-stop/STO/scanner chain |
| #21 | E3 vehicle validation | this plan, `tools/e3_campaign.py`, `tools/e3_report.py`, report schema/template | None; no E3 run exists |
| #22 | E4 site pilot | protocol, readiness gate, evaluation with envelope check | None; blocked by SP-1..SP-6 |
| #23 | F-dimension thresholds from measured data | registry, checker, scoring rule | None; 0 MEASURED rows |

No physical validation claim is made. Every item above remains blocked until
measured hardware evidence exists.
