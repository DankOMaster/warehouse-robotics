# E4 site pilot — protocol and evidence gate

> **Status:** Protocol defined, tooling implemented (readiness gate validates the E3 report
> and envelope; evaluation enforces the E3 envelope), pilot **not executed**. Blocked on the
> physical vehicle (phases 6 and 7, issues #18–#20), site access, and the ISO 3691-4
> safety-case workstream output. No site evidence exists in this repository.
> **Basis:** [VALIDATION_STRATEGY.md](VALIDATION_STRATEGY.md) sections 3–4 (E4 = matched mission
> KPIs vs logged fleet operation; F19 throughput, F20 paired task validation),
> [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) step 9.7.

## 1. What E4 is, and what it is not

E4 means *operating-environment validated*: a comparison performed in the actual operating
environment across the operating domain, producing site-specific estimates with intervals.
For this platform the E4 deliverable is a **site pilot**: the validated reference vehicle
executes the reference task mix in a customer warehouse, and the logged fleet KPIs are compared
with the same task mix in simulation.

E4 is **not** any of the following, and this protocol never claims them:

- Gazebo fleet runs, two-robot bring-up, the fleet API or the coordinator — simulation
  evidence, at best E1. Simulation never substitutes for site evidence.
- A safety validation. Protective-function evidence follows the independent L0–L4 ladder;
  ISO 3691-4 conformance is the safety workstream's output, not a pilot KPI.
- A production-readiness or deployment claim. A pilot is bounded in time, area, payload and
  speed, and its results are labelled E4 for the validated domain only.

## 2. Prerequisites (all must hold before a pilot date is booked)

| ID | Prerequisite | Evidence expected |
|---|---|---|
| SP-1 | Bench and vehicle acceptance met: HIL loop stable, E2 component data collected, safety state consumed on the real channel | Bench closure record (`phase5_closure`, a field name from an earlier plan); issues #18–#20 closed with bench evidence |
| SP-2 | Physical E3 vehicle validation completed for the variant used at site | `tools/e3_campaign.py` report validated by `tools/e3_report.py` (`schemas/e3-report.schema.json`): labelled `E3`, status `pass`, >= 5 repeats per condition and scored metric, ground-truth calibration/uncertainty/clock sync (VS-2), measured passing thresholds, passing fault-injection checks, fresh (`generated_at` within `--max-e3-age-days`), and signed (`signature`) |
| SP-3 | Written site agreement: area, hours, task mix, supervision, exclusion zones, emergency stop ownership | Signed site document |
| SP-4 | ISO 3691-4 safety-case workstream sign-off for the pilot's operating domain; any deployment claim requires that workstream's output | Safety-case reference passed to the tool as `--safety-case` |
| SP-5 | Site survey: geometry deviation against the authored world, floor types and slopes, people/vehicle traffic observation | Survey record plus optional `site_survey_checklist` (`floor_condition`, `aisle_widths_measured`, `obstacles_mapped`, `charging_zones_verified`, `network_coverage_logged`) |
| SP-6 | Logging in place on both sides: site missions and the matched simulation missions, same task identifiers | Two JSONL logs in the section 3 schema plus matched `sim_baseline` for the same site layout |

If any prerequisite is missing, the pilot does not start. Recording a pilot without SP-4 would
produce data that cannot be used for a deployment claim.

### Safety boundary (software groundwork only)

The software-side safety gate and readiness checker in this repository are **groundwork only**.
Any real site pilot additionally requires:

- an independent safety controller (outside ROS),
- a safety-rated protective scanner,
- a hardwired emergency stop (E-stop),
- Safe Torque Off (STO),
- a documented risk assessment, and
- a qualified conformity assessment under the applicable regulations.

Behavior-tree docking and payload pick/drop nodes remain intentional fail-closed stubs until
physical mechanisms are implemented and validated.

### Site survey checklist (SP-5)

| Checklist key | Item | Verification |
|---|---|---|
| `floor_condition` | Floor surfaces, transitions, slopes, expansion joints | Labelled consistently with E3 domain floors |
| `aisle_widths_measured` | Minimum clear aisle widths | Compared against E3-validated `min_aisle_width_m` (`DOM-4`) |
| `obstacles_mapped` | Fixed racks, bollards, doorways, blind corners | Matched to the simulation baseline layout |
| `charging_zones_verified` | Charger location, clearance, electrical supply | Verified for safe entry/exit (docking BT remains fail-closed) |
| `network_coverage_logged` | Site Wi-Fi/RF coverage, dropouts, latency | Feeds netem replay for matched simulation (F16/F17) |

### Instrumentation requirements

- **Ground-truth pose:** calibrated reference (motion capture, surveyed marks, or total station; VS-2) with recorded frame transform and uncertainty.
- **Timestamps:** shared clock between robot and ground-truth/site logs with recorded offset and drift.
- **Logs:** raw, unmodified mission logs (JSONL per section 3; optional MCAP/rosbag2 capture) retaining all runs including aborts and failures.
- **Evidence labels:** engineering evidence uses **E0–E4**; safety-case evidence uses the independent **L0–L4** ladder (never substituted for one another).

## 3. Mission log schema (JSONL, one object per mission)

| Field | Required | Meaning |
|---|---|---|
| `task_id` | yes | Stable mission identifier, identical for the site mission and its simulation counterpart |
| `source` | yes | `site`/`physical` in the site log; `sim`/`simulated`/`simulation` in the simulation log |
| `duration_s` | yes | Mission wall-clock duration / cycle time (s) |
| `success` | yes | Mission result (boolean), per the mission's own pass criterion |
| `wait_s` | optional | Time spent waiting for a lane/reservation (s) |
| `deadlocks` | optional | Deadlock events observed during the mission |
| `deviation_m` | optional | Observed path/pose deviation from planned route (m) |
| `interventions` | optional | Human intervention count during the mission |
| `downtime_s` | optional | Unplanned downtime during the mission (s, used for availability) |
| `fault_recovery_s` | optional | Elapsed time from fault onset to resumed operation (s) |
| `floor` | optional | Floor label for E3 envelope checking |
| `payload_kg` | optional | Payload mass for E3 envelope checking (kg) |
| `speed_mps` | optional | Max commanded speed for E3 envelope checking (m/s) |
| `robot` | optional | Robot identifier; combined with `task_id` to form the pairing key |
| `run` | optional | 0-based repeat index for the same task/robot (default 0) |

A record is identified by `(task_id, robot, run)`, so repeats of a mission are runs `0..N-1`
rather than duplicate keys; identical records for the same run are still refused. Comparison
pairs records by `(task_id, robot)` and uses the mean of the repeats in each log, so the site
campaign and its simulation replay may use different repeat counts.

The `source` field is the anti-relabelling gate: the evaluation tool refuses a site claim if a
record in the site log is labelled simulated, so a Gazebo run cannot be copied into the site
slot.

## 4. Pilot design

1. **Fixed task mix.** Choose the reference missions (pick/drop pairs, aisle transits, cross-aisle
   routes) before the pilot and derive the simulation counterpart from the same facility model,
   the same start poses and the same task identifiers (F20 paired validation).
2. **Bounded domain.** Record speed limit, payload range and floor types used; these bound the
   validated domain that any later claim may cite. Data outside the domain is not E4.
3. **Repeats.** Run each mission enough times for an interval to be meaningful, logging each
   execution as its own `run` index; the repeat count is VS-1 and is set from measured spread, not
   assumed here (see the [E3 threshold protocol](E3_THRESHOLD_PROTOCOL.md#5-repeat-count-n)). A
   single run per task cannot establish a paired comparison.
4. **Replay the site traffic.** Site observation data (people/vehicle speeds, routes) parameterises
   the simulation run so the comparison is not site-versus-empty-warehouse (F17).
5. **Capture, do not curate.** Every mission is logged, including failures and aborts; the tool
   summarises the log, it does not select favourable runs.

## 5. Gates

| Gate | Check | Pass condition |
|---|---|---|
| SP-G1 Readiness | Section 2 table complete, pilot plan signed off | Every prerequisite has its evidence |
| SP-G2 Capture | Both logs validate against section 3; site records labelled physical | `site_pilot_eval` reports no schema or labelling errors |
| SP-G3 Evaluation | KPI comparison per section 6 | Report produced with E4 label and the safety-case reference; divergence reported as a finding |
| SP-G4 Claims review | Safety workstream plus owner review the report and its domain bounds | Claim wording matches the validated domain; no safety or production claim added |

SP-G1 is executable. `tools/site_pilot_readiness.py` takes a readiness record ([schema](../../schemas/site-pilot-conditions.schema.json);
start from [`config/e4/site-pilot-template.yaml`](../../config/e4/site-pilot-template.yaml)) and checks that
SP-1..SP-6 each carry a reference, that the E3 report for this variant validates against
`schemas/e3-report.schema.json` and `tools/e3_report.py` (it is an `e3_campaign` report labelled E3
with complete ground-truth and acceptance evidence), that its status is `pass`, and that the site's
floors, maximum payload and maximum speed sit inside the domain that report records. It exits 2
while any prerequisite is missing or still a placeholder, when the report or its evidence is invalid,
or when the site is outside the E3-validated envelope, so a pilot cannot be started on an incomplete
or out-of-domain evidence package. It checks that the SP-4 reference exists — it cannot verify the
safety case, and the readiness record it writes says so.

## 6. KPIs and evaluation

| KPI | Source field | Comparison |
|---|---|---|
| Throughput | derived (`success`, `duration_s`) | Successful missions per hour of total logged duration |
| Cycle time / duration | `duration_s` | Interval overlap plus paired per-task difference |
| Mission success rate | `success` | Site vs simulation interval overlap |
| Path/pose deviation | `deviation_m` | Interval overlap plus paired per-task difference |
| Intervention count | `interventions` | Interval overlap plus paired per-task difference |
| Availability | derived (`duration_s`, `downtime_s`) | `(total_duration - total_downtime) / total_duration` |
| Fault recovery time | `fault_recovery_s` | Interval overlap plus paired per-task difference |
| Lane/reservation wait | `wait_s` | Interval overlap plus paired per-task difference |
| Deadlock events | `deadlocks` | Site vs simulation rate |

Pass `--e3-report <path>` to `tools/site_pilot_eval.py` to flag site mission records whose
`floor`, `payload_kg`, or `speed_mps` exceed the E3-validated domain. The report also flags
statistically weak comparisons (sample size `< 5` per side, `< 3` paired groups, or 95% CI
half-width `> 25%` of the mean).

Each KPI is reported with n, mean, sample standard deviation and a 95% interval. Intervals are
descriptive: the acceptance thresholds are set from measured data (VS-1; proposed limits and the
confirmation rule are in the [E3 threshold protocol](E3_THRESHOLD_PROTOCOL.md#8-proposed-e4-site-pilot-acceptance-limits))
and passed in by the reviewer — the tool never invents a tolerance.

Usage once a pilot has produced logs:

```
python tools/site_pilot_eval.py site_missions.jsonl --sim sim_missions.jsonl \
    --evidence E4 --safety-case <iso-3691-4-case-ref> \
    --e3-report generated/e3_campaign.json \
    --out generated/site_pilot_report.json
```

The tool exits 2 and prints the blocking reasons when the evidence gate fails: wrong evidence
level, missing safety-case reference, an empty log, a mislabelled record, duplicate mission
keys, a missing/invalid/non-passing E3 report when site records carry `floor`, `payload_kg` or
`speed_mps`, or any site mission outside the E3-validated floor/payload/speed envelope. The
`envelope` block of the report records what was checked and every violation; out-of-envelope
missions block the claim and no KPI verdict is produced. Exit 0 means the report is a valid E4
claim for the logged domain; the `verdict` field reports what the numbers say.

The verdict uses both the marginal KPI intervals and the paired per-task differences
(`verdict_reasons` names the failing ones):

| Verdict | Meaning |
|---|---|
| `match` | Every comparable KPI interval overlaps **and** every paired difference interval contains zero |
| `divergent` | A KPI interval does not overlap, or a paired difference excludes zero — including when the marginal intervals overlap but the difference is consistent across tasks |
| `insufficient_data` | A KPI or paired difference has fewer than two observations per side, so no comparison can be made |

## 7. Exit criteria, issue mapping, and open items

Step 9.7 of the roadmap closes when: SP-G1..SP-G4 pass, a site report exists with the E4 label and
its safety-case reference, F-dimension thresholds for the validated domain are recorded, and the
domain bounds are written into the validation record. Until then the step remains open and no
site, safety or deployment claim is made anywhere in the documentation.

| Issue | Relevance to E4 site pilot |
|---|---|
| #18 | CAN bench validation of drive daemon + CiA 402 (SP-1 hardware prerequisite) |
| #19 | IMU driver and real-sensor Allan variance (SP-1 hardware prerequisite) |
| #20 | Safety-domain physical channel (HA-6) and MCU link (HA-5) (SP-1 / SP-4) |
| #21 | Physical E3 vehicle validation runs (SP-2 prerequisite, envelope source) |
| #22 | E4 site pilot execution and gate enforcement (SP-G1..SP-G4) |
| #23 | F-dimension thresholds from measured data (required for E3 `pass` status) |

Open items: VS-1 (repeat count and tolerance bands — proposed protocol in the
[E3 threshold protocol](E3_THRESHOLD_PROTOCOL.md)), VS-2 (ground-truth method), VS-3 (ISO
3691-4 licensed verification requirements), site selection and agreement (SP-3), and charger
contention / multi-robot throughput at site scale beyond the single-host benchmark.
