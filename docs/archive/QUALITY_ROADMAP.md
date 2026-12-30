# Quality-debt remediation roadmap

> **Archived 27 December 2026.** This plan is no longer followed. Its phase numbers are not the ones of the current
> [development roadmap](../engineering/DEVELOPMENT_ROADMAP.md), which contains the steps that were still open and a table of old and new numbers.
> The text below is unchanged since then, apart from links.
>
> **Status:** Active priority (baseline recorded 2026-12-21 at commit `d839f46`, audited in [Repository quality audit](../engineering/REPO_QUALITY_AUDIT.md)).
> **Purpose:** Reversible steps that bring claims, documents, modules, web pages, media and packaging in line with the evidence.
> **Place in the plan (24 December 2026):** this is upkeep that runs next to the milestones in [ROADMAP.md](../../ROADMAP.md). Defects from the [December audit](../engineering/QA_AUDIT_2026-12-25.md) come first, in milestone 1 of the [development roadmap](../engineering/DEVELOPMENT_ROADMAP.md). The table below is the only place that records the status of these phases.
> **Evidence tags:** `[FACT]`, `[CALC]`, `[EST]`, `[REC]`, `[UNRESOLVED]` per [Implementation status](../engineering/IMPLEMENTATION_STATUS.md).

## Current status

| Phase | Scope | Status | Exit target `[REC]` | Steps done | Notes |
|---|---|---|---|---|---|
| Preparation | Diagnosis & roadmap (`REPO_QUALITY_AUDIT.md`, `QUALITY_ROADMAP.md`, `LANGUAGE_AND_RUNTIME_STRATEGY.md`, `ADR-017`) | Complete | Audit, roadmap, language strategy, and ADR-017 merged | 3 / 3 docs | Merged to `main` 2026-12-21 |
| Phase 0 | Feature freeze & baseline gate | Complete | Active PR policy + clean test/doc baseline | 2 / 2 | `CONTRIBUTING.md` focus note; baseline: CI run [50843419540](https://github.com/valtoryn/warehouse-robotics/actions/runs/50843419540) green on `main` at `1f4fe1f` |
| Phase 1 | Truthfulness pass (names, claims, screenshots, status docs) | Complete | `0` unverified `"AI 2.0"`/`"LIVE"` claims; aligned status dates | 5 / 5 | Fixes highest-credibility findings (`A-01`..`A-08`, `E-01`..`E-04`) |
| Phase 2 | Documentation consolidation | In progress | Active Markdown `<= 75,000` words `[REC]`; `0` stale duplicates | 2 / 4 | Preserves `Rxx-Syy` traceability under `check_docs.py` |
| Phase 3 | Dead-code, speculative-path & duplication removal | In progress | `0` dead branches/broken CLI entrypoints; shared graph/replay helpers | 2 / 4 | Executed behind existing and added unit tests |
| Phase 4 | Behavior-preserving splits of oversized modules | In progress | Python modules `<= 600` lines `[REC]` (`<= 500` target); `mypy` overrides `0` (25 today) | 3 / 4 | Splits `api.py`, `coordinator.py`, `twin_engine.py`, `fleet_ros_bridge.py` |
| Phase 5 | UI consolidation and visual redesign | Not started | `1` operator UI at `/`; `0` clipping/overlap/`< 12px` UI text; `390px` usable | 0 / 4 | Retires `/wms` and merges 2D/3D workflow |
| Phase 6 | Repository hygiene | In progress | `generated/` untracked (met); single asset tree; CI bundle check | 1 / 4 | Fixes `F-01`..`F-07` |
| Phase 7 | Measurement baselines | Not started | Recorded CPU, memory, latency, FPS, coverage, and complexity baselines | 0 / 3 | Supplies measured numbers before any runtime migration |

---

## Global quantitative targets `[REC]`

| Metric | Baseline `[FACT]` | Target `[REC]` | Verification command |
|---|---|---|---|
| Active Markdown words | `154,743` (`43` files) | `<= 75,000` (`~69,000` target) | Python word-count scan over active `.md` (excluding `docs/archive/`) |
| `README.md` words | `3,826` | `<= 1,500` | `python -c "print(len(open('README.md').read().split()))"` |
| `docs/WORK_PROGRESS.md` words | `9,176` (`888` lines) | `<= 1,500` active | Word-count check on active log |
| Research docs (`docs/research/01..08`) | `8,135`–`12,203` each | `3,000`–`4,000` each | Word-count scan + `python tools/check_docs.py` |
| Python module max length | `2,450` lines (`api.py`) | `<= 600` (`<= 500` preferred) | Line count over `src/**/*.py` |
| Frontend component max length | `925` lines (`WarehouseScene3D.tsx`) | `<= 450` (`<= 350` for UI panels) | Line count over `frontend/src/**/*.tsx` |
| Python `mypy` ignored modules | `27` modules | `0` modules | Inspect `[[tool.mypy.overrides]]` in `pyproject.toml` |
| Web UI route count | `3` (`/`, `/wms`, `/twin`) | `1` (`/`) | Inspect route table in `api.py` |
| Minimum UI / map text size | `8px` DOM, `2.3px` SVG mobile | `>= 12px` UI, `>= 10px` map labels | Browser DOM computed-style inspection at `1440x900` & `390x844` |
| Python test coverage floor | `65%` (`pyproject.toml`) | `>= 75%` (`>= 80%` on `valtoryn_facility`) | `bash .github/scripts/python-checks.sh` |

---

## Phase 0 — Pause new features (bug fixes excepted)

**Goal:** Prevent new surface features, UI panels, or unverified documentation claims from compounding existing debt while Phases 1–7 execute.

**Exit criteria:**
1. Feature-freeze notice is active in `DEVELOPMENT_ROADMAP.md` and `CONTRIBUTING.md`.
2. A clean pre-remediation CI/test baseline passes on the target branch.

- [x] **Step 0.1 — Record temporary feature pause in `CONTRIBUTING.md`**
  - **Goal:** Document that new capability additions (planners, UI panels, simulated subsystems, or ROS packages) pause until Phase 6 completes; bug fixes, security patches, and quality-debt steps proceed normally.
  - **Exact files:** `CONTRIBUTING.md`, `docs/engineering/DEVELOPMENT_ROADMAP.md`.
  - **Exact commands:**
    - Inspect `CONTRIBUTING.md` sections, add a short "Current engineering focus" note referencing `QUALITY_ROADMAP.md`, then run `python tools/check_docs.py`.
  - **Acceptance check:** `Select-String -Path CONTRIBUTING.md,docs\engineering\DEVELOPMENT_ROADMAP.md -Pattern "QUALITY_ROADMAP"` returns matches in both files; `python tools/check_docs.py` exits `0`.
  - **Risk and rollback:** Low risk; rollback via `git revert <commit>`.
  - **Size `[EST]`:** S (`0.5 h`).
  - **Dependencies:** Audit and roadmap merged on `main`.

- [x] **Step 0.2 — Capture clean pre-remediation verification baseline**
  - **Goal:** Confirm every existing deterministic check passes before altering code or docs, establishing a known-good reference commit.
  - **Exact files:** `.github/scripts/python-checks.sh` (read-only execution).
  - **Exact commands:**
    - `pip install -r requirements-ci.txt`
    - `pip install --no-deps -e ./src/valtoryn_facility -e ./src/valtoryn_drive -e ./src/valtoryn_lifecycle -e ./src/valtoryn_safety -e .`
    - `bash .github/scripts/python-checks.sh`
  - **Acceptance check:** `python-checks.sh` exits `0` with `All Python checks passed.`
  - **Risk and rollback:** Zero repo change; flags any pre-existing host environment issues early.
  - **Size `[EST]`:** S (`0.5 h`).
  - **Dependencies:** Step 0.1.

---

## Phase 1 — Truthfulness pass (names, claims, screenshots, status docs)

**Goal:** Align every repository name, UI badge, screenshot caption, status date, and architectural decision note with verified software/simulation reality (`A-01`..`A-08`, `E-01`..`E-04`).

**Exit criteria:**
1. Zero occurrences of `"AI 2.0"`, `"Enterprise Client"`, `"production-grade"`, or `"ultra-low-latency"` in code, UI, and active docs (outside historical archives).
2. Zero uncaptioned simulator screenshots; `congestion-3robot-sim.gif` removed or replaced by an accurate capture.
3. `README.md`, `IMPLEMENTATION_STATUS.md`, `FACILITY_AND_FLEET_LAYER.md`, `SYSTEM_ARCHITECTURE.md`, `DEVELOPMENT_ROADMAP.md`, `TECHNOLOGY_DECISIONS.md`, and `ARCHITECTURE_DECISION_RECORDS.md` agree on baseline date, CI workflow/runs, Jazzy/Lyrical status, and `cancel_order`/`vda_mqtt` state.
4. `EFFICIENCY 100%` at `0` completed tasks and `"LIVE"` simulator badges replaced with honest values.

- [x] **Step 1.1 — Remove `congestion-3robot-sim.gif` and add provenance captions to README screenshots**
  - **Goal:** Eliminate the misleading 1-moving-robot 2D clip positioned under the Gazebo 3-robot section (`E-04`), and label `wms-dispatcher-dashboard.png`, `wms-order-builder.png`, and `kpi-bottleneck-analytics.png` (`E-01`..`E-03`) as synthetic `Seed Demo` software-simulator captures with facility/commit/date provenance.
  - **Exact files:** `docs/images/congestion-3robot-sim.gif` (delete), `README.md`.
  - **Exact commands:**
    - `git rm docs/images/congestion-3robot-sim.gif`
    - Edit `README.md` (`L41`, `L47`, `L52`, `L58`) to add provenance captions and remove the GIF embed.
    - `python tools/check_docs.py`
  - **Acceptance check:** `docs/images/` contains `3` PNGs and `0` GIFs; every image in `README.md` has an explicit caption stating `"Software simulator (Seed Demo), facility warehouse_3robot_congestion, 2026-12-15"`; `python tools/check_docs.py` exits `0`.
  - **Risk and rollback:** Low risk; `git revert` restores the GIF if needed.
  - **Size `[EST]`:** S (`1 h`).
  - **Dependencies:** Phase 0.
  - **Superseded 2026-12-22:** the three screenshots were replaced by captures of `warehouse_ai2`, and a new captioned GIF was added; [docs/images/README.md](../images/README.md) records them. The GIF is 1.57 MB; step 5.4 replaces it.

- [x] **Step 1.2 — Relabel `"AI 2.0"`, marketing adjectives, and passive `"V2X"`/`"Predictive"` names**
  - **Goal:** Replace `"AI 2.0"` (`29` matches across `18` files), `"Smart"`, `"Advanced"`, `"Comprehensive"`, `"Enterprise Client"`, `"production-grade"`, and `"ultra-low-latency"` with plain descriptive terms (`3D Fleet Visualizer`, `Simulated Health Model`, `Horizon Conflict Monitor`, `Multi-Aisle Grid`).
  - **Exact files:** `README.md`, `docs/engineering/DEVELOPMENT_ROADMAP.md`, `docs/engineering/IMPLEMENTATION_STATUS.md`, `src/valtoryn_facility/valtoryn_facility/api.py`, `src/valtoryn_facility/valtoryn_facility/assistant.py`, `src/valtoryn_facility/valtoryn_facility/coordination.py`, `src/valtoryn_facility/valtoryn_facility/inventory.py`, `src/valtoryn_facility/valtoryn_facility/maintenance.py`, `src/valtoryn_facility/valtoryn_facility/optimization.py`, `src/valtoryn_facility/valtoryn_facility/pathfinding.py`, `src/valtoryn_facility/valtoryn_facility/twin_engine.py`, `frontend/index.html`, `frontend/src/components/TopBar.tsx`, `frontend/src/components/OverviewPanel.tsx`, `frontend/src/components/CoordinationPanel.tsx`, `frontend/src/components/MaintenancePanel.tsx`, `src/valtoryn_facility/valtoryn_facility/dashboard/index.html`, `tests/test_advanced_warehouse_ai.py`.
  - **Exact commands:**
    - Apply wording edits (keeping `/api/v1/v2` URL paths intact for API compatibility until Phase 5), rebuild `digital_twin/` via `cd frontend && npm ci && npm run build && cd ..`, then run:
    - `python tools/check_docs.py`
    - `bash .github/scripts/python-checks.sh`
  - **Acceptance check:** Regex scan for `AI\s*2\.0|Enterprise Client|production-grade|ultra-low-latency` returns `0` matches in `src/`, `frontend/`, `README.md`, and active `docs/` (the audit, this roadmap and the language strategy are excluded because they quote the old names as evidence); all unit tests pass. Done 2026-12-22: the user-visible product label is now "Valtoryn 3D Fleet View"; the facility identifier `warehouse-ai-2`, the file `facilities/warehouse_ai2.yaml` and the `/api/v1/v2` paths are unchanged and belong to later steps.
  - **Risk and rollback:** Medium risk if tests assert old UI text strings; inspect `tests/test_project_metadata.py`, `tests/test_warehouse_ai2.py`, and `tests/test_advanced_warehouse_ai.py` first; rollback with `git revert`.
  - **Size `[EST]`:** M (`5 h`).
  - **Dependencies:** Step 1.1.

- [x] **Step 1.3 — Fix misleading `"LIVE"` badges and idle KPI calculations in web UIs and backend**
  - **Goal:** Change `"LIVE"` / `"1000ms LIVE"` / `"LIVE EVENT STREAM"` to `"SIMULATION (POLL 1s)"` when `--sim` is active (`D-07`), fix `EFFICIENCY 100%` when `completed_tasks == 0` (`A-08`), and separate standby idle energy from traction energy (`D-10`).
  - **Exact files:** `src/valtoryn_facility/valtoryn_facility/twin_engine.py`, `src/valtoryn_facility/valtoryn_facility/optimization.py`, `src/valtoryn_facility/valtoryn_facility/dashboard/app.js`, `src/valtoryn_facility/valtoryn_facility/dashboard/index.html`, `tools/wms_dashboard.html`, `frontend/src/components/OverviewPanel.tsx`, `frontend/src/components/AnalyticsPanel.tsx`, `frontend/src/components/SnapshotsPanel.tsx`, `tests/test_warehouse_ai2.py`, `tests/test_advanced_warehouse_ai.py`.
  - **Exact commands:**
    - Update `v2_analytics` (`twin_engine.py:966`) and `analyze_warehouse` (`optimization.py:30`) to report `None` (`"—"` in UI) for route/fulfillment efficiency when `tasks_completed == 0`, add explicit `idle_energy_wh` vs `traction_energy_wh`, rebuild `digital_twin/`, and run:
    - `python -m unittest tests.test_warehouse_ai2 tests.test_advanced_warehouse_ai tests.test_twin_review_fixes -v`
    - `bash .github/scripts/python-checks.sh`
  - **Acceptance check:** With `0` completed tasks on a fresh `--sim` run, `Overview` displays `—` (not `100%`) and `Traction Energy` shows `0.0 Wh`; no `"LIVE"` badge appears next to simulator clock `t=...s`. Done 2026-12-22 and checked in headless Chromium: Efficiency shows `—` in both the Overview tile and the status bar, Traction Energy `0.0 Wh` with standby energy shown separately, and `/` and `/wms` read `SIMULATION · poll 1000ms`. The same default-to-100% pattern was also removed from the delivery-success and fulfillment rates (engine and order summary), the optimization score and the replay recorder, which now return `None`; `tests/test_unmeasured_metrics.py` covers them. The energy constants are labelled as unmeasured placeholders `[EST]`.
  - **Risk and rollback:** Low risk; tests verifying `efficiency_score > 0` in `test_advanced_warehouse_ai.py:112` may need assertion updates to match `tasks_completed == 0` semantics; rollback via `git revert`.
  - **Size `[EST]`:** M (`4 h`).
  - **Dependencies:** Step 1.2.

- [x] **Step 1.4 — Reconcile contradictory status documents and dated CI references**
  - **Goal:** Bring `README.md`, `IMPLEMENTATION_STATUS.md`, `FACILITY_AND_FLEET_LAYER.md`, `SYSTEM_ARCHITECTURE.md`, `DEVELOPMENT_ROADMAP.md`, `TECHNOLOGY_DECISIONS.md`, and `ARCHITECTURE_DECISION_RECORDS.md` (`ADR-011`, `ADR-015`) into factual agreement (`A-05`, `A-06`, `A-07`).
  - **Exact files:** `README.md`, `docs/engineering/IMPLEMENTATION_STATUS.md`, `docs/architecture/FACILITY_AND_FLEET_LAYER.md`, `docs/architecture/SYSTEM_ARCHITECTURE.md`, `docs/engineering/DEVELOPMENT_ROADMAP.md`, `docs/architecture/TECHNOLOGY_DECISIONS.md`, `docs/architecture/ARCHITECTURE_DECISION_RECORDS.md`.
  - **Exact commands:**
    - Update baseline dates to current verified commit date; add historical status notes to `ADR-011` (Jazzy baseline in `ADR-013`) and `ADR-015` (`cancel_order` and `vda_mqtt` `instantActions` implemented since 15 Dec; commit `58be80a`); reconcile `G-A`/`G-B` in `TECHNOLOGY_DECISIONS.md`; update `FACILITY_AND_FLEET_LAYER.md` (`L83`, `L146-152`) and `SYSTEM_ARCHITECTURE.md` (`L179`) to reference `ci.yml` instead of retired run `48998213658`; run `python tools/check_docs.py`.
  - **Acceptance check:** `Select-String -Path docs\architecture\*.md,docs\engineering\*.md,README.md -Pattern "48998213658|checks-and-ros-build|Operator cancellation is not implemented|Tests inject a fake MQTT client"` returns hits only inside explicitly marked historical notes; `python tools/check_docs.py` exits `0`.
  - **Risk and rollback:** Low risk; preserves immutable ADR decision text while appending dated status notes; rollback via `git revert`.
  - **Size `[EST]`:** S (`3 h`).
  - **Dependencies:** Step 1.1.

- [x] **Step 1.5 — Tag unimplemented target specifications clearly**
  - **Goal:** Ensure `PRODUCT_REQUIREMENTS.md` and `SYSTEM_ARCHITECTURE.md` distinguish `confirmed requirement` / `proposed architecture` items (`FR-M2` swerve/omni, `FR-A3` payload switching, `FR-D2` MCAP snapshots, `C5` safety hash) from `implemented` software (`B-06`).
  - **Exact files:** `docs/architecture/PRODUCT_REQUIREMENTS.md`, `docs/architecture/SYSTEM_ARCHITECTURE.md`.
  - **Exact commands:**
    - Add a `Current status` column in `PRODUCT_REQUIREMENTS.md` §3 tables using the status taxonomy, add cross-references in `SYSTEM_ARCHITECTURE.md`, and run `python tools/check_docs.py`.
  - **Acceptance check:** Every `FR-*` and `NFR-*` row carries a verified status label aligned with `IMPLEMENTATION_STATUS.md`; `python tools/check_docs.py` exits `0`. Done 2026-12-22: all 34 rows carry a label (Implemented, Simulated, Partial or Proposed) with the evidence behind it, and `tests/test_requirements_status.py` fails if a row is added without one. Where a claim could not be verified the row says so with `[UNRESOLVED]`. The status table's "current CI job" wording was corrected in the same change.
  - **Risk and rollback:** Low risk; rollback via `git revert`.
  - **Size `[EST]`:** S (`2 h`).
  - **Dependencies:** Step 1.4.

---

## Phase 2 — Documentation consolidation

**Goal:** Reduce total active Markdown from `154,743` words to `~69,000` words `[REC]` (`<= 75,000` ceiling) by eliminating cross-file duplication, archiving historical snapshots, and condensing research surveys to decision-relevant tables (`B-01`..`B-05`).

**Exit criteria:**
1. Active Markdown word count `<= 75,000` words (`README.md <= 1,500`, `WORK_PROGRESS.md <= 1,500`).
2. `docs/archive/` holds historical logs and milestone audits cleanly, with zero broken links under `python tools/check_docs.py`.
3. Canonical facts (Jazzy pin, SocketCAN virtual-bus boundary, E0–E4/L0–L4 ladders) each live in one primary file and are linked elsewhere.

- [x] **Step 2.1 — Archive dated milestone reports and pre-Dec-12 work log entries**
  - **Goal:** Move `docs/RESEARCH_AUDIT.md`, `docs/ARCHITECTURE_MILESTONE_REPORT.md`, and pre-2026-12-12 sections of `docs/WORK_PROGRESS.md` into `docs/archive/`, reducing `WORK_PROGRESS.md` from `9,176` words to `<= 1,500` words `[REC]` and making chronology strictly reverse- or forward-ordered (`B-03`, `B-05`).
  - **Exact files:** `docs/RESEARCH_AUDIT.md` (move to `docs/archive/RESEARCH_AUDIT.md`), `docs/ARCHITECTURE_MILESTONE_REPORT.md` (move to `docs/archive/ARCHITECTURE_MILESTONE_REPORT.md`), `docs/WORK_PROGRESS.md`, `docs/archive/WORK_PROGRESS_2026_11_12.md`, plus inbound links in `README.md`, `docs/architecture/*.md`, `docs/engineering/*.md`.
  - **Exact commands:**
    - `git mv docs/RESEARCH_AUDIT.md docs/archive/RESEARCH_AUDIT.md`
    - `git mv docs/ARCHITECTURE_MILESTONE_REPORT.md docs/archive/ARCHITECTURE_MILESTONE_REPORT.md`
    - Split `docs/WORK_PROGRESS.md` cleanly, update inbound relative links, and run `python tools/check_docs.py`.
  - **Acceptance check:** `docs/WORK_PROGRESS.md` word count `<= 1,500`; `python tools/check_docs.py` reports `0` errors and `0` warnings. Done 2026-12-22: `WORK_PROGRESS.md` is 553 words and newest-first; the full old log is kept unedited (with a note at its top) as `docs/archive/WORK_PROGRESS_2026_11_12.md`, and the two dated reports moved with `git mv`. Links into the moved files were repointed.
  - **Risk and rollback:** Low risk; `git mv` preserves history and `check_docs.py` catches any missed link; rollback via `git revert`.
  - **Size `[EST]`:** S (`2.5 h`).
  - **Dependencies:** Phase 1.

- [x] **Step 2.2 — Slim `README.md` to a concise project entry point (`<= 1,500` words `[REC]`)**
  - **Goal:** Move the `/api/v1/v2` endpoint reference table (`README.md` `L209-245`) and detailed simulator subsystem table into `docs/architecture/FACILITY_AND_FLEET_LAYER.md`, remove colliding `"Phase 6..13"` labels (`B-04`), and keep `README.md` focused on project purpose, ownership/license, quick start, verified limitations, CI overview, and the Repository guide table.
  - **Exact files:** `README.md`, `docs/architecture/FACILITY_AND_FLEET_LAYER.md`.
  - **Exact commands:**
    - Refactor both files, run `python -c "print(len(open('README.md', encoding='utf-8').read().split()))"` and `python tools/check_docs.py`.
  - **Acceptance check:** `README.md` word count `<= 1,500`; `FACILITY_AND_FLEET_LAYER.md` word count `<= 2,200`; `python tools/check_docs.py` exits `0`. Done 2026-12-22: `README.md` is 1,425 words (from 3,975). The endpoint reference and the web-page and module tables moved to a new `docs/architecture/WEB_INTERFACES_AND_API.md` instead of `FACILITY_AND_FLEET_LAYER.md`, which is already 2,496 words and over its own budget; the "Phase N" labels were removed from the moved text. The three synthetic screenshots and the GIF were replaced by captures of the current UI with provenance (`docs/images/README.md`); the 2D map labels in the new control-room capture are still small, which Phase 5 addresses.
  - **Risk and rollback:** Low risk; rollback via `git revert`.
  - **Size `[EST]`:** S (`2.5 h`).
  - **Dependencies:** Step 2.1.

- [ ] **Step 2.3 — Deduplicate repeated baseline caveats across architecture and engineering specs**
  - **Goal:** Remove repeated multi-paragraph restatements of the SocketCAN/virtual-bus boundary (`12` files), Jazzy/Harmonic pins (`10`–`12` files), and E0–E4/L0–L4 definitions (`12` files), keeping canonical definitions in `IMPLEMENTATION_STATUS.md`, `CAN_BENCH_VALIDATION.md`, `TECHNOLOGY_DECISIONS.md`, and `VALIDATION_STRATEGY.md` (`B-02`).
  - **Exact files:** `docs/architecture/HARDWARE_ABSTRACTION.md`, `docs/architecture/SYSTEM_ARCHITECTURE.md`, `docs/architecture/MODULARITY_SPECIFICATION.md`, `docs/engineering/E3_THRESHOLD_PROTOCOL.md`, `docs/engineering/DECISION_GATES.md`, `docs/engineering/HARDWARE_INTERFACE_SPECIFICATION.md`, `docs/engineering/SIMULATION_REQUIREMENTS.md`.
  - **Exact commands:**
    - Replace duplicated blocks with single-sentence links to the canonical section; run `python tools/check_docs.py` and verify per-document word budgets from `REPO_QUALITY_AUDIT.md`.
  - **Acceptance check:** Each engineering/architecture file meets its `[REC]` budget in `REPO_QUALITY_AUDIT.md` (combined `<= 21,000` words `[REC]`); `python tools/check_docs.py` exits `0`.
  - **Risk and rollback:** Low risk; avoid altering normative requirements (`FR-*`, `SR-*`, `HA-*`); rollback via `git revert`.
  - **Size `[EST]`:** M (`4 h`).
  - **Dependencies:** Step 2.2.

- [ ] **Step 2.4 — Condense `docs/research/01..08` (`85,786` -> `<= 32,000` words `[REC]`) while preserving citations**
  - **Goal:** Move encyclopedic background surveys (such as non-adopted middleware/fieldbus/commercial-vendor prose) into `docs/archive/research/` and condense active `docs/research/01..08` files to `3,000`–`4,000` words each (`B-01`), retaining the `**Status:**` header, evidence legend, decision-relevant tables, and actively cited `Rxx-Syy` rows so `tools/check_docs.py` stays valid.
  - **Exact files:** `docs/research/01-robotics-ecosystem.md` through `docs/research/08-safety-and-verification.md`, `docs/archive/research/` (new directory for full originals), `docs/references/SOURCES.md` (regenerated via `--build-sources` while retaining architecture `[LRS-Sxx]` rows).
  - **Exact commands:**
    - Copy full originals to `docs/archive/research/` (preserving non-`Rxx-Syy` citation blocks or keeping `docs/archive/` free of duplicate `ROW_RE` definitions so `check_docs.py` reads only `docs/research/`), condense `docs/research/01..08`, run `python tools/check_docs.py --build-sources` (keeping `[LRS-Sxx]` rows if checker support is added in Phase 3 or restoring section cleanly), then run `python tools/check_docs.py`.
  - **Acceptance check:** Each `docs/research/0x-*.md` is `<= 4,000` words; total active Markdown across repo is `<= 75,000` words; `python tools/check_docs.py` reports `0` errors and `0` uncited-source warnings.
  - **Risk and rollback:** Medium risk of breaking `Rxx-Syy` citation checks in `check_docs.py` or deleting a figure cited by an ADR; verify every `Rxx-Syy` referenced in `docs/architecture/` and `docs/engineering/` remains defined in `docs/research/`; rollback via `git revert`.
  - **Size `[EST]`:** L (`10 h`).
  - **Dependencies:** Step 2.3.

---

## Phase 3 — Dead-code and duplication removal behind tests

**Goal:** Eliminate dead branches, broken tool entrypoints, speculative fallbacks, duplicate pathfinding/cycle/replay implementations, and repetitive CLI helpers (`C-02`, `C-04`, `C-05`, `C-07`, `C-08`, `C-09`, `C-10`) without changing intended behavior.

**Exit criteria:**
1. Zero broken or dead paths (`assistant.py` env-var branch removed, `check_params.py` fixed and tested, missing-SKU fallback rejected cleanly).
2. Single shared implementation for graph routing (`facility_model.py` + `pathfinding.py`) and deadlock cycle detection (`coordinator.py` + `pathfinding.py`).
3. Missing ADRs recorded for `mqtt_broker.py`, `api.py`, `json_minimal.hpp`, and `/api/v1/v2` simulation subsystems.
4. Full test suite and `python-checks.sh` pass cleanly.

- [x] **Step 3.1 — Remove dead/speculative code and fix broken `check_params.py` entrypoint**
  - **Goal:** Remove the dead `OPENAI_API_KEY`/`GEMINI_API_KEY` check in `assistant.py:40-43`; fix `argv[1]` off-by-one bug in `tools/check_params.py:51` and add unit tests; reject missing `sku` in `twin_engine.py:1426` instead of defaulting to `"SKU-102"`; replace `"Enterprise Client"` default (`twin_engine.py:1413`) with `""` or `"Unassigned"`; clean `"Phase N"` comments (`C-02`, `C-04`, `C-05`).
  - **Exact files:** `src/valtoryn_facility/valtoryn_facility/assistant.py`, `src/valtoryn_facility/valtoryn_facility/twin_engine.py`, `tools/check_params.py`, `tests/test_tools.py`, `tests/test_warehouse_ai2.py`, `tests/test_advanced_warehouse_ai.py` (plus docstring cleanup across `coordination.py`, `maintenance.py`, `optimization.py`, `orders_oms.py`, `snapshots.py`, `scenario_builder.py`).
  - **Exact commands:**
    - `python -m unittest tests.test_tools tests.test_warehouse_ai2 tests.test_advanced_warehouse_ai -v`
    - `python tools/check_params.py config/parameters/ref-amr-diff-v1.yaml`
    - `bash .github/scripts/python-checks.sh`
  - **Acceptance check:** `check_params.py` fails when given an invalid path (verifying the CLI argument is no longer ignored); regex scan for `Phase [6-9]|Phase 1[0-3]|OPENAI_API_KEY|GEMINI_API_KEY|Enterprise Client` in `src/` returns `0` matches; `python-checks.sh` exits `0`.
  - **Risk and rollback:** Low risk; add tests for `check_params.py` and missing-SKU HTTP `400` validation before editing; rollback via `git revert`.
  - **Size `[EST]`:** M (`4 h`).
  - **Dependencies:** Phase 2 (or executable independently after Phase 1).
  - **Progress (22 December 2026):** the `check_params.py` part is done. An outside contributor fixed the ignored path argument and added six tests ([#234](https://github.com/valtoryn/warehouse-robotics/pull/234), issue #222). On 23 December 2026 the old numbered feature phases were removed from the source, a missing `sku` on an order line is now rejected instead of defaulting to `SKU-102`, and `tests/test_source_hygiene.py` guards both; `Enterprise Client` was already gone.
  - **Done 2026-12-26:** Nurik0016 removed the `assistant.py` key check and added a test ([#385](https://github.com/valtoryn/warehouse-robotics/pull/385), issue #223). The regex scan of `src/` returns 0 matches, and `check_params.py` fails for a path that does not exist.

- [x] **Step 3.2 — Deduplicate Dijkstra routing, cycle detection, and `tools/` helpers**
  - **Goal:** Unify graph search between `facility_model.shortest_path` and `pathfinding.find_path`, unify directed wait-for cycle detection (`coordinator.py:1580` and `pathfinding.py:356`), consolidate replay frame serialization (`telemetry_store.py` vs `snapshots.py`), and extract `_sha256`, `_semantic_errors`, `_rmse`, `load_jsonl`, and `load_yaml` into `tools/_common.py` (`C-08`).
  - **Exact files:** `src/valtoryn_facility/valtoryn_facility/facility_model.py`, `src/valtoryn_facility/valtoryn_facility/pathfinding.py`, `src/valtoryn_facility/valtoryn_facility/coordinator.py`, `src/valtoryn_facility/valtoryn_facility/snapshots.py`, `src/valtoryn_facility/valtoryn_facility/telemetry_store.py`, `tools/_common.py` (new), `tools/build_packages.py`, `tools/check_thresholds.py`, `tools/e3_campaign.py`, `tools/site_pilot_readiness.py`, `tools/eval_run.py`, `tools/gen_validation_log.py`, `tools/site_pilot_eval.py`, `tools/gen_sbom.py`, `tools/check_config.py`, `tools/check_identity.py`.
  - **Exact commands:**
    - `bash .github/scripts/python-checks.sh`
  - **Acceptance check:** Duplicate top-level symbol scan across `src/` and `tools/` shows `0` duplicated `_sha256`/`_semantic_errors`/`_rmse`/`load_jsonl`/`load_yaml` helpers; `test_facility.py`, `test_deadlock_stress.py`, `test_zone_cache.py`, and `test_tools.py` pass with unchanged behavior.
  - **Risk and rollback:** Medium risk of subtle tie-breaking or speed-cache changes in `shortest_path` vs `find_path`; keep existing `Route` return contract and run full `test_facility.py` + `run_fleet_sim.py` + `deadlock_stress_scenario.py`; rollback via `git revert`.
  - **Size `[EST]`:** M (`6 h`).
  - **Dependencies:** Step 3.1.
  - **Done 2026-12-23:** (1) `FacilityMap.shortest_path` and `pathfinding.find_path` now both call one search, `FacilityMap.search_route`. A golden snapshot of 14,320 route queries (every facility file, blocked nodes and edges, all three algorithms) is byte-identical before and after, and `shortest_path` runs as fast as before (best of nine, 279 ms against 276 to 279 ms for 992 queries). `find_path` no longer routes through an edge with no positive speed, which only affects an invalid facility. (2) Wait-for cycle detection has one implementation, `pathfinding.detect_deadlock_cycles`, in the coordinator's enumeration order (identical cycle sets on 20,000 random graphs); the twin engine's log can show a different cycle first when a graph has several. (3) `tools/_common.py` holds the shared helpers; the three `_semantic_errors` functions are different checks and stay. (4) Replay serialization: reviewed, not a duplicate. `SnapshotManager` keeps in-memory frames for the 3D view; `ShiftRecorder` writes an SQLite shift history with discrete-event detection. Tests: `tests/test_route_search.py`, `tests/test_deadlock_cycles.py`, `tests/test_tools_common.py`.

- [x] **Step 3.3 — Audit and test standalone `tools/` scripts plus fix `WMS_DASHBOARD_FILE` packaging**
  - **Goal:** Add smoke/unit tests for the `7` untested `tools/` scripts (`allan_variance.py`, `umbmark.py`, `check_identity.py`, `export_factsheet.py`, `run_hil_check.py`, `site_pilot_eval.py`, `run_vda_bridge.py`) or archive obsolete one-offs, and resolve `WMS_DASHBOARD_FILE` (`api.py:107`) before Phase 5 removes `/wms` (`C-04`). Also extend `tools/check_docs.py` to support architecture source tables (`F-07`).
  - **Exact files:** `tools/check_docs.py`, `tests/test_tools.py`, `tests/test_fleet_bridge_callbacks.py` (label mock-only scope clearly in docstrings, `C-09`), `tests/test_project_metadata.py` (use `packaging.specifiers` if available or keep minimal stdlib check documented).
  - **Exact commands:**
    - `python tools/check_docs.py --build-sources` (verify `[LRS-Sxx]` preserved)
    - `bash .github/scripts/python-checks.sh`
  - **Acceptance check:** Every active file in `tools/` has at least one unit test or CI invocation; `check_docs.py --build-sources` preserves both `docs/research/*.md` and architecture source tables.
  - **Risk and rollback:** Low risk; rollback via `git revert`.
  - **Size `[EST]`:** M (`4 h`).
  - **Dependencies:** Step 3.2.
  - **Done 2026-12-23:** every file in `tools/` now has a real test or a CI invocation (checked file by file). The gap was four scripts, not seven: `export_factsheet`, `gen_map`, `run_hil_check`, `run_vda_bridge` now have tests (`tests/test_tools_offline.py`; an end-to-end bridge test in `tests/test_vda_mqtt_live.py` that runs in the `vda-mosquitto` job). `run_hil_check`'s parity check passed with an extra wheel in the URDF; it now compares the URDF with the drive configuration both ways. `WMS_DASHBOARD_FILE` was reproduced and is not a defect in a supported mode (the wheel is not standalone; the container runs from the checkout layout): the run modes are documented and the container self-check requests `/`, `/wms` and `/twin`. `F-07`: following the documented `check_docs.py --build-sources` used to delete the 35 `[LRS-Sxx]` sources from `SOURCES.md` and still report 0 errors; it now keeps them, the real file is a fixed point of its generator, and `[LRS-Sxx]` citations are validated (`tests/test_check_docs_sources.py`). `C-09`: the mock-only tests state their scope, and a tautological assertion was made real.

- [ ] **Step 3.4 — Record missing ADRs for reinvented components**
  - **Goal:** Add explicit Architecture Decision Records covering `LocalMqttBroker` (`mqtt_broker.py` vs Mosquitto), the stdlib `ThreadingHTTPServer` + regex router (`api.py`), `json_minimal.hpp` (`valtoryn_diff_drive` vs `nlohmann_json`), and the simulated `/v2` engine (`twin_engine.py`, `telemetry_store.py`) (`C-10`), documenting whether each is kept as zero-dependency stdlib or slated for replacement in `LANGUAGE_AND_RUNTIME_STRATEGY.md`.
  - **Exact files:** `docs/architecture/ARCHITECTURE_DECISION_RECORDS.md`, `docs/architecture/FACILITY_AND_FLEET_LAYER.md`.
  - **Exact commands:**
    - `python tools/check_docs.py`
  - **Acceptance check:** Every custom infrastructure component identified in `REPO_QUALITY_AUDIT.md` (`C-10`) maps to a numbered ADR with explicit trade-offs and revisit triggers; `python tools/check_docs.py` exits `0`.
  - **Risk and rollback:** Low risk (documentation only); rollback via `git revert`.
  - **Size `[EST]`:** S (`3 h`).
  - **Dependencies:** Step 3.3.

---

## Phase 4 — Behavior-preserving splits of oversized modules

**Goal:** Decompose every oversized Python module (`api.py` `2,450` lines, `coordinator.py` `2,123`, `twin_engine.py` `1,585`, `tools/fleet_ros_bridge.py` `857`) into cohesive single-purpose modules under `600` lines `[REC]` (`<= 500` target), eliminate the `16` defensive `getattr` patterns in `api.py`, and remove `mypy` error suppression (`27` modules -> `0` `[REC]`) (`C-01`, `C-03`, `C-06`, `C-07`).

**Exit criteria:**
1. Zero Python files under `src/` or `tools/` exceed `600` lines `[REC]`.
2. Zero functions/methods under `src/` exceed `80` lines `[REC]` (`<= 60` target).
3. `[[tool.mypy.overrides]]` `ignore_errors = true` list in `pyproject.toml` reduced to `0` modules `[REC]`.

**Not an exit criterion:** function length. The audit counted 26 functions over 80 lines under `src/`. They are shortened when a step touches them, not for their own sake.
4. All existing tests pass without weakening or deleting assertions; public symbols re-exported for compatibility.

- [x] **Step 4.1 — Split `api.py` (`2,450` -> `<= 500` lines per file `[REC]`) and type `FleetApiServer`**
  - **Goal:** Separate `api.py` into `auth.py` (credentials, scopes, rate limiting, audit log), `order_service.py` (`OrderService`), `v2_routes.py` (simulation/v2 HTTP endpoints), and `http_server.py` (`FleetApiHandler`, `FleetApiServer`, `make_server`), re-exporting public symbols from `api.py`. Replace all `16` `getattr(self.server, ...)` workarounds with explicit typed attributes on `FleetApiServer` and `FleetApiHandler`.
  - **Exact files:** `src/valtoryn_facility/valtoryn_facility/api.py`, new submodules under `src/valtoryn_facility/valtoryn_facility/`, `pyproject.toml` (remove `valtoryn_facility.api` from `mypy` ignore list).
  - **Exact commands:**
    - `mypy src/valtoryn_facility/valtoryn_facility`
    - `python -m unittest tests.test_fleet_api tests.test_api_scopes tests.test_api_audit tests.test_api_http_framing tests.test_api_ids tests.test_api_rate_limit_state tests.test_api_tls_and_timeouts tests.test_v2_authorization -v`
    - `bash .github/scripts/python-checks.sh`
  - **Acceptance check:** Every file produced from `api.py` is `<= 550` lines; `0` `getattr(self.server, ...)` calls remain; `mypy` passes with `valtoryn_facility.api` typed; all API tests pass.
  - **Risk and rollback:** Medium risk of import cycles or missing re-export in tests; keep `api.py` as a clean facade re-exporting `ApiError`, `OrderService`, `FleetApiHandler`, `FleetApiServer`, `make_server`, `load_credentials_file`; rollback via `git revert`.
  - **Size `[EST]`:** L (`8 h`).
  - **Dependencies:** Phase 3.
  - **Done 2026-12-23:** `api.py` (2,450 lines) is a 164-line facade over eleven modules of at most 418 lines: `api_common`, `api_auth`, `order_service` (core), `order_views`, `order_queries`, `order_commands`, `api_handler_base`, `api_routes_v1`, `api_routes_v2`, `api_http`, `api_server`. It was a pure move (#248): the recorded public surface (77 routes, the scope table, 112 handler methods, 37 service methods, class attribute sets) is identical, and every code line of the old file after its docstring and imports appears unchanged in the new modules except three class-assembly lines. Then the typing: `FleetApiServer` declares what the handler reads from it, the handler declares its per-request state with class-level defaults, and the mixins inherit from their host class for the type checker only. `getattr(self.server, ...)` calls: 0 (were 16); `type: ignore` in the API modules: 0; mypy passes with the API modules removed from the exemption list (27 to 26 modules; the monolith never type-checked). One real finding while typing: `_is_number` is now a `TypeGuard`, which removed seven errors that had been hidden. `tests/test_api_modules.py`, `tests/test_module_sizes.py` (a ratchet over the seven files still above 600 lines) and `tests/test_typing_ratchet.py` keep it that way.

- [x] **Step 4.2 — Split `coordinator.py` (`2,123` -> `<= 500` lines per file `[REC]`)**
  - **Goal:** Extract `models.py` (`OrderState`, `ChargeTask`, `RobotHold`, `ProgressReport`, `Order`), `deadlock_resolver.py` (`detect_deadlocks`, `resolve_deadlocks`, `yield_to_siding`, `reroute_impacted`), and `fleet_analytics.py` (`analytics` `229` lines + blocker tracking) from `coordinator.py`, leaving `FleetCoordinator` focused on intake, dispatch, reservations, and execution state (`<= 550` lines).
  - **Exact files:** `src/valtoryn_facility/valtoryn_facility/coordinator.py`, new submodules, `pyproject.toml` (remove `valtoryn_facility.coordinator` from `mypy` ignore list).
  - **Exact commands:**
    - `mypy src/valtoryn_facility/valtoryn_facility`
    - `python -m unittest tests.test_facility tests.test_deadlock_stress tests.test_coordinator_completion tests.test_coordinator_integrity tests.test_robot_hold tests.test_robot_progress -v`
    - `bash .github/scripts/python-checks.sh`
  - **Acceptance check:** `coordinator.py` and extracted files each `<= 550` lines; `mypy` passes with `coordinator` typed; `run_fleet_sim.py` and `deadlock_stress_scenario.py` pass.
  - **Risk and rollback:** Medium risk because `state_io.py` and `sim.py` access internal coordinator attributes (`_active`, `_pending`, `_log`); preserve internal attribute names or migrate `state_io.py` together; rollback via `git revert`.
  - **Size `[EST]`:** L (`8 h`).
  - **Dependencies:** Step 4.1.
  - **Done 2026-12-23:** `coordinator.py` (2,131 lines, one 1,911-line class) is a 78-line facade over eight modules of at most 470 lines: `coordinator_models`, `coordinator_core` (state and accessors), `coordinator_orders`, `coordinator_execution`, `coordinator_charging`, `coordinator_traffic`, `coordinator_deadlocks` and `fleet_analytics`; `FleetCoordinator` is the core with six mixins. All state stays in one `__init__`, so `state_io` and `sim` reach the same private fields. Evidence: (1) a seeded random workload drives the coordinator through intake, dispatch, route advance, completion, outcomes, cancels, pause/resume, offline/online, batteries and charging, progress reports, obstacles, rerouting, sidings and deadlock resolution on five facilities, and fingerprints the whole observable state at every step: **1,517 fingerprints and the full state dumps are byte-identical** before, after the split and after the typing (the run is deterministic); (2) the recorded public surface is identical (65 methods with signatures, attribute set, record classes); (3) every code line of the old file after its docstring and imports appears unchanged in the new modules except `class FleetCoordinator:`. That check caught a real slip: the class attribute `MAX_EVENTS`, defined between two methods, had been dropped by the first version of my splitter, which would have crashed the first logged event. Typing: the mixins inherit from the core for the type checker only, the 14 methods they call across mixins are declared once on the core (mypy checks them against the real definitions), and one local variable used for two types in `resolve_deadlocks` was renamed. mypy passes with `valtoryn_facility.coordinator` off the exemption list (26 to 25 modules). `tests/test_coordinator_modules.py` pins the facade, the 65 methods (each defined once) and the private state; the size and typing ratchets drop the coordinator.

- [x] **Step 4.3 — Split `twin_engine.py` (`1,585` -> `<= 450` lines per file `[REC]`)**
  - **Goal:** Break `TwinEngine` (`1,517` lines) into focused collaborators (`sim_telemetry.py` for energy/collision/edge tracking, `v2_fleet_ops.py` for robot add/remove/estop/reset, `v2_state_builder.py` for `v2_analytics`/`v2_state`/CSV export), keep `TwinEngine` as a thin facade (`<= 450` lines), and remove all section banners (`# ---- ... ----`).
  - **Exact files:** `src/valtoryn_facility/valtoryn_facility/twin_engine.py`, new submodules, `src/valtoryn_facility/valtoryn_facility/assistant.py` (split `256`-line `handle()` into a dispatch table of small handlers `<= 40` lines each).
  - **Exact commands:**
    - `mypy src/valtoryn_facility/valtoryn_facility`
    - `python -m unittest tests.test_warehouse_ai2 tests.test_advanced_warehouse_ai tests.test_twin_review_fixes -v`
    - `bash .github/scripts/python-checks.sh`
  - **Acceptance check:** `twin_engine.py`, `assistant.py`, and extracted modules each `<= 500` lines; `assistant.handle` `<= 50` lines; `python-checks.sh` passes.
  - **Risk and rollback:** Low-to-medium risk; preserve `service.twin` public methods tested in `test_warehouse_ai2.py` and `test_advanced_warehouse_ai.py`; rollback via `git revert`.
  - **Size `[EST]`:** M (`6 h`).
  - **Dependencies:** Step 4.2.
  - **Done 2026-12-23:** (1) `twin_engine.py` (1,602 lines, one 1,533-line class) is a 63-line facade over nine modules of at most 344 lines (`twin_core`, `twin_tick`, `twin_routing`, `twin_fleet`, `twin_tasks`, `twin_orders`, `twin_scenarios`, `twin_state`, `twin_operations`); all 16 section banners are gone. A seeded workload on three fleets (450 steps over 25 kinds of operation: tasks, fleet changes, e-stops, obstacles, routing, snapshots and restores, maintenance, optimization, customer orders with cancel and retry, scenarios, custom scenarios, resets, CSV export) fingerprints the whole state at every step with a fake clock and fake ids: the original code, run from a pristine worktree, and the split, typed code give **identical output (450 fingerprints and the full dumps)**, and the baseline is deterministic (two runs identical). The recorded public surface (44 methods with signatures, attribute set, constants) is identical, and every old code line except the class header appears unchanged in the new modules. `twin_engine` was already type-checked, so the split adds no exemption: mypy passes on all 53 files. (2) `assistant.handle()` (256 lines) is 19 lines: an ordered table of 13 rule methods (`WarehouseAssistant._RULES`, the first that returns a reply wins), the longest 37 lines, with the drop-node code that two rules had copied now one helper (`_drop_node`). A golden of 1,052 prompts (realistic phrases plus seeded random combinations of every trigger word, so that rules matching the same prompt are pinned), run in sequence against a live twin whose state keeps changing, fingerprints each reply and the state after it: the original code and the refactored code give **identical output on all 1,052**, the baseline is deterministic (a run from the live tree and one from a pristine worktree agree), and all 18 intents were reached. `tests/test_assistant_rules.py` pins the rule order, priority cases (confirmed to hold on the original code too), the scenario fall-through and the size limits; `tests/test_twin_modules.py` pins the twin facade. The `OPENAI_API_KEY` check in `assistant.mode` (#223) was deliberately left untouched.

- [ ] **Step 4.4 — Split `tools/fleet_ros_bridge.py` (`857` lines) and clear remaining `mypy` ignores**
  - **Goal:** Separate ROS node wiring (`fleet_ros_bridge.py`) from goal dispatching/odometry mapping (`bridge_goals.py`, `bridge_telemetry.py`), replace the `13` broad `except Exception` catches (`fleet_ros_bridge.py`) with specific exception types + explicit error logging, and remove the remaining `25` modules from `[[tool.mypy.overrides]]` in `pyproject.toml`.
  - **Exact files:** `tools/fleet_ros_bridge.py`, `pyproject.toml`, remaining `src/` and `tools/` modules listed in `pyproject.toml:58-86`.
  - **Exact commands:**
    - `mypy src/valtoryn_facility/valtoryn_facility src/valtoryn_drive/valtoryn_drive src/valtoryn_lifecycle/valtoryn_lifecycle src/valtoryn_safety/valtoryn_safety tools`
    - `bash .github/scripts/python-checks.sh`
  - **Acceptance check:** `pyproject.toml` has `0` modules under `ignore_errors = true`; `fleet_ros_bridge.py` `<= 500` lines; `test_fleet_bridge_callbacks.py` and `python-checks.sh` pass.
  - **Risk and rollback:** Medium risk of ROS runtime attribute stubs needing type annotations when removing `ignore_errors`; handle cleanly with `TYPE_CHECKING` imports; rollback via `git revert`.
  - **Size `[EST]`:** L (`8 h`).
  - **Dependencies:** Step 4.3.

---

## Phase 5 — UI consolidation and visual redesign

**Goal:** Replace the three overlapping neon-on-dark UIs (`/`, `/wms`, `/twin`) with **one calm, task-first operator UI at `/`** (`D-01`..`D-10`, `E-01`..`E-03`) built around real physical units, legible map callouts, accessible contrast/typography, and mobile responsiveness.

**Exit criteria:**
1. Only one operator web UI exists (served at `/`; `/wms` and `/twin` either redirect to `/` or are retired cleanly with updated docs/tests).
2. Browser audit at `1440x900` and `390x844` confirms: `0` console errors (`favicon.ico` included), `0` horizontal overflow, `0` clipped controls (`E-STOP` and map reachable at `390px`), `0` overlapping map labels, `0` text elements `< 12px` in UI chrome (`< 10px` on map labels).
3. Fresh screenshots captured under Phase 1/Category E capture rules replace the stale PNGs in `docs/images/`.

- [ ] **Step 5.1 — Immediate emergency fixes on existing UIs before consolidation (if kept transiently)**
  - **Goal:** Define `--accent` and use dynamic map `viewBox` in `tools/wms_dashboard.html` (`D-02`), serve an inline SVG favicon in `api.py` (`D-08`), and fix mobile header/drawer collapse in `frontend/src/App.tsx` (`w-full` overlay drawer below `md:` instead of side-by-side `56px + 345px > 390px`, `D-01`) so no broken UI ships while consolidation runs.
  - **Exact files:** `tools/wms_dashboard.html`, `src/valtoryn_facility/valtoryn_facility/api.py`, `frontend/src/App.tsx`, `frontend/src/components/TopBar.tsx`, `src/valtoryn_facility/valtoryn_facility/dashboard/styles.css`.
  - **Exact commands:**
    - Rebuild `frontend` (`cd frontend && npm ci && npm run build && cd ..`).
    - Run `python tools/serve_fleet_api.py --sim --facility facilities/warehouse_ai2.yaml --robots 6` and inspect `/`, `/wms`, `/twin` at `1440x900` and `390x844` in browser.
    - `bash .github/scripts/python-checks.sh`
  - **Acceptance check:** On `/wms`, `Live (1000ms)` and `1x` buttons are legible and all `32` nodes fit inside the SVG; on `/twin` at `390x844`, the 3D `<canvas>` renders with width `>= 300px` and `E-STOP` is clickable; `/` produces `0` `404 /favicon.ico` errors.
  - **Risk and rollback:** Low risk; rollback via `git revert`.
  - **Size `[EST]`:** S (`4 h`).
  - **Dependencies:** Phase 1.

- [ ] **Step 5.2 — Consolidate `/`, `/wms`, and `/twin` onto a single operator shell (`/`), and retire `/wms`**
  - **Goal:** Select one frontend technology path per `LANGUAGE_AND_RUNTIME_STRATEGY.md` and `ADR-017` (either a unified modular Vanilla JS / SVG + optional lazy-loaded WebGL 3D view, or a single unified TypeScript app replacing `dashboard/`, `wms_dashboard.html`, and the 14-tab `App.tsx` drawer), move any unique `/wms` features (CSV/JSON shift export, replay slider, instant actions) into the single `/` interface (`4` task-first tabs max: `Operations`, `Replay & Export`, `Scenarios [Sim]`, `Auth & Audit`), and remove `tools/wms_dashboard.html`.
  - **Exact files:** `src/valtoryn_facility/valtoryn_facility/api.py`, `src/valtoryn_facility/valtoryn_facility/dashboard/*`, `tools/wms_dashboard.html` (delete), `frontend/src/*` (restructure or retire per ADR-017), `tests/test_project_metadata.py`, `tests/test_fleet_dashboard_api.py`.
  - **Exact commands:**
    - `bash .github/scripts/python-checks.sh`
  - **Acceptance check:** `GET /` serves the single unified UI; `tools/wms_dashboard.html` is deleted (`api.py` returns `301`/`410` or redirects `/wms` -> `/`); every panel in the single UI uses one polling endpoint and displays `1` shared replay timeline.
  - **Risk and rollback:** High-touch UI refactor; keep `/api/v1/*` JSON contracts unchanged so existing API tests continue to protect backend behavior; rollback via `git revert`.
  - **Size `[EST]`:** XL (`24 h`).
  - **Dependencies:** Step 5.1, `ADR-017` decision.

- [ ] **Step 5.3 — Apply calm visual redesign, label collision avoidance, and accessible states**
  - **Goal:** Replace `#05080d` neon-glow styling (`D-05`) with a high-contrast neutral surface theme (WCAG AA `>= 4.5:1`), enforce `>= 12px` UI text and `>= 10px` screen-space map labels (`D-04`), implement collision-free node/robot/zone label placement on 2D/3D maps (`D-03`), add explicit loading skeletons, empty states, error banners, and `<label for>` accessibility on every input (`D-08`).
  - **Exact files:** Unified UI stylesheets, map renderer, component modules (`<= 350` lines each `[REC]`, `WarehouseScene3D.tsx <= 450` lines `[REC]`).
  - **Exact commands:**
    - Live browser verification at `1440x900` and `390x844` across all `4` tabs and `facilities/warehouse_ref.yaml`, `warehouse_3robot_congestion.yaml`, and `warehouse_ai2.yaml`.
  - **Acceptance check:** DOM script reports `0` visible UI elements `< 12px`, `0` map labels `< 10px`, `0` label bounding-box collisions, `0` console warnings/errors, and `scrollWidth <= innerWidth` at `390x844` and `1440x900`.
  - **Risk and rollback:** Low-to-medium risk; validate AGPL-3.0-only notice presence (`tests/test_project_metadata.py`); rollback via `git revert`.
  - **Size `[EST]`:** L (`12 h`).
  - **Dependencies:** Step 5.2.

- [ ] **Step 5.4 — Recapture README screenshots from the redesigned UI**
  - **Goal:** Replace the `3` dated PNGs in `docs/images/` (`E-01`..`E-03`) using the Capture Rules defined in `REPO_QUALITY_AUDIT.md`, showing non-overlapping labels, real units, explicit `SIMULATION` mode banner, and commit/date captions.
  - **Exact files:** `docs/images/*.png`, `README.md`.
  - **Exact commands:**
    - Capture PNGs from `tools/serve_fleet_api.py --sim --facility facilities/warehouse_ai2.yaml --robots 6`, verify file sizes (`<= 250 KB` each `[REC]`), run `python tools/check_docs.py`.
  - **Media budget `[REC]`:** `docs/images/` at most 1.5 MB in total (1.85 MB today, of which the GIF is 1.57 MB).
  - **Acceptance check:** All committed images pass legibility and provenance checks; `docs/images/` total size `<= 1 MB` `[REC]`; `python tools/check_docs.py` exits `0`.
  - **Risk and rollback:** Low risk; rollback via `git revert`.
  - **Size `[EST]`:** S (`1.5 h`).
  - **Dependencies:** Step 5.3.

---

## Phase 6 — Repo hygiene

**Goal:** Eliminate unverified committed build artifacts, duplicated asset trees, and unmonitored dependency locks (`F-01`..`F-07`).

**Exit criteria:**
1. `generated/` stays untracked and git-ignored (already true; `git ls-files generated` is empty).
2. `worlds/` and `maps/` exist in one canonical tree (`src/valtoryn_bringup/`), with `0` duplicate copies required.
3. Frontend build reproducibility (if retained) and npm dependency advisories are verified automatically in CI and Dependabot.
4. Container/runtime Python versions (`Dockerfile`, `ci.yml`, `pyproject.toml`) are aligned.

- [x] **Step 6.1 — Confirm ephemeral build outputs stay untracked (already satisfied)**
  - **Goal:** Keep `generated/` out of version control. A first draft of the audit wrongly reported committed files there (`F-02` is corrected); on `main`, `generated/` is ignored and has `0` tracked files.
  - **Exact files:** `.gitignore` (line `generated/`).
  - **Exact commands:** `git ls-files generated | wc -l`
  - **Acceptance check:** the command prints `0`.
  - **Risk and rollback:** none; nothing to change.
  - **Size `[EST]`:** none.
  - **Dependencies:** Phase 0.

- [ ] **Step 6.2 — Deduplicate `worlds/` and `maps/` into `src/valtoryn_bringup/`**
  - **Goal:** Point `tools/gen_map.py`, launch scripts, and docs to `src/valtoryn_bringup/{worlds,maps}/` as the single source of truth, remove root `worlds/` and `maps/` (`F-03`), and retire the byte-identity workaround in `tests/test_repo_consistency.py`.
  - **Exact files:** `tools/gen_map.py`, `tools/run_scenarios.py`, `tools/run_3robot_gazebo_check.py`, `src/valtoryn_bringup/launch/*.launch.py`, `tests/test_repo_consistency.py`, `README.md`, `docs/WORK_PROGRESS.md`, `worlds/*` (remove), `maps/*` (remove).
  - **Exact commands:**
    - `Select-String -Path src\*,tests\*,tools\*,.github\* -Pattern "worlds/|maps/"`
    - Update paths to `src/valtoryn_bringup/worlds/` and `src/valtoryn_bringup/maps/`, remove root copies, run `bash .github/scripts/python-checks.sh` and `python tools/check_docs.py`.
  - **Acceptance check:** Only one copy of `warehouse.sdf`, `warehouse_3robot_congestion.sdf`, `warehouse_map.yaml`, and `warehouse_map.pgm` exists in `git ls-files`; `python-checks.sh` and `check_docs.py` pass. (Note: ROS Gazebo simulation workflow `simulation.yml` needs a follow-up trigger to verify Gazebo world loading.)
  - **Risk and rollback:** Medium risk if a launch file or doc still resolves relative to repo root; check every hit from `Select-String` before removing; rollback via `git revert`.
  - **Size `[EST]`:** S (`3 h`).
  - **Dependencies:** Step 6.1.

- [ ] **Step 6.3 — Guard frontend bundle reproducibility and npm Dependabot (or remove frontend build if Phase 5 drops Vite/React)**
  - **Goal:** If the TypeScript/Vite frontend remains after Phase 5 (`ADR-017`), add a CI verification job (`npm ci && npm run build && git diff --exit-code`) or build the asset during wheel/Docker builds (`F-01`), add `"npm"` (`directory: "/frontend"`) to `.github/dependabot.yml` (`F-05`), and update `tests/test_ci_workflows.py:176-180`. If Phase 5 retires the SPA in favor of dependency-free SVG/WebGL, delete `frontend/` and `digital_twin/`.
  - **Exact files:** `.github/workflows/ci.yml`, `.github/dependabot.yml`, `tests/test_ci_workflows.py`, `frontend/` (kept or removed per Phase 5).
  - **Exact commands:**
    - `python -m unittest tests.test_ci_workflows tests.test_project_metadata -v`
    - `bash .github/scripts/python-checks.sh`
  - **Acceptance check:** Either `ci.yml` proves committed `digital_twin/` matches `frontend/` on every PR and `dependabot.yml` covers `npm`, or zero npm packages/lockfiles remain in the repo.
  - **Risk and rollback:** Low risk; rollback via `git revert`.
  - **Size `[EST]`:** S (`2.5 h`).
  - **Dependencies:** Phase 5.

- [ ] **Step 6.4 — Align Python container/CI pins and prune stale Dependabot branches**
  - **Goal:** Align `Dockerfile` (`python:3.15-slim` -> tested `python:3.12-slim` digest matching `ci.yml`, `F-06`), decide whether `frontend/package.json` uses exact pins, and review/close stale remote `dependabot/*` branches (`11` branches observed).
  - **Exact files:** `Dockerfile`, `frontend/package.json` (if retained), `README.md` / `IMPLEMENTATION_STATUS.md` if runtime version changes.
  - **Exact commands:**
    - `python -m unittest tests.test_ci_workflows tests.test_project_metadata -v`
    - Verify container build smoke test in CI (`docker build . && docker run --rm ... --self-check --port 0 --quiet`).
  - **Acceptance check:** `Dockerfile` Python minor version matches `ci.yml` (`3.12`); `test_ci_workflows.py` passes; stale Dependabot PRs/branches are resolved.
  - **Risk and rollback:** Low risk; keep digest-pinned base image per `test_ci_workflows.py:88`; rollback via `git revert`.
  - **Size `[EST]`:** S (`1.5 h`).
  - **Dependencies:** Step 6.3.

---

## Phase 7 — Measurement baselines

**Goal:** Establish repeatable, hardware- and commit-tagged quantitative baselines (coordinator throughput, HTTP API latency, memory footprint, UI frame pacing, test coverage, cyclomatic complexity) so future performance or migration claims rest on measured data rather than estimates (`A-09`).

**Exit criteria:**
1. Committed baseline report (`docs/engineering/MEASUREMENT_BASELINES.md`) recording host specs, commit SHA, exact commands, and measured distributions for `benchmark_fleet.py`, unit coverage, complexity metrics, and UI rendering.
2. Concrete trigger thresholds established for every item in `LANGUAGE_AND_RUNTIME_STRATEGY.md` §5.

- [ ] **Step 7.1 — Run and record full coordinator and HTTP API benchmark baseline**
  - **Goal:** Execute `tools/benchmark_fleet.py` (full workload, not `--quick`) plus `/api/v1/v2/state` payload/polling profiling across `6`, `15`, and `30` simulated robots, recording machine specs, Python version, commit SHA, and p50/p95/p99 latencies.
  - **Exact files:** `tools/benchmark_fleet.py` (optionally extend to cover `warehouse_ai2.yaml` `30`-robot scaling), `docs/engineering/MEASUREMENT_BASELINES.md` (new).
  - **Exact commands:**
    - `python tools/benchmark_fleet.py --report generated/benchmark_full.json` (inspect JSON locally without committing raw `generated/` output; transcribe verified results with hardware/commit metadata into `MEASUREMENT_BASELINES.md`).
  - **Acceptance check:** `MEASUREMENT_BASELINES.md` documents exact command, commit SHA, CPU/RAM/OS, Python version, and p50/p95/max numbers for `6`, `15`, and `30` AMRs.
  - **Risk and rollback:** Low risk; never commit synthetic or unlabelled estimates as benchmarks; rollback via `git revert`.
  - **Size `[EST]`:** M (`4 h`).
  - **Dependencies:** Phases 3–4 (measure on cleaned modules so numbers reflect current code).

- [ ] **Step 7.2 — Record coverage, mypy strictness, and cyclomatic-complexity baseline**
  - **Goal:** Measure per-package line/branch coverage (`coverage`) and cyclomatic complexity / module size (`ruff` C901 or `radon` run locally without adding permanent dependencies), raising `fail_under` in `pyproject.toml` from `65` to `>= 75` `[REC]` once Phase 4 splits complete.
  - **Exact files:** `pyproject.toml`, `docs/engineering/MEASUREMENT_BASELINES.md`, `docs/engineering/IMPLEMENTATION_STATUS.md`.
  - **Exact commands:**
    - `python -m coverage run -m unittest discover -s tests -p "test_*.py" && python -m coverage report`
    - `ruff check --select C901 --config "lint.mccabe.max-complexity=10" src tools`
  - **Acceptance check:** Per-package coverage and worst-10 function complexity metrics are recorded with commit SHA; `python-checks.sh` passes at the updated coverage gate.
  - **Risk and rollback:** Low risk; rollback `fail_under` if any platform-skipped test varies coverage unexpectedly; rollback via `git revert`.
  - **Size `[EST]`:** S (`2 h`).
  - **Dependencies:** Phase 4, Step 7.1.

- [ ] **Step 7.3 — Measure single-UI browser render frame time and memory footprint**
  - **Goal:** Profile the consolidated `/` UI at `1440x900` across `6` and `24` robots (including optional 3D mode if retained) using Chrome DevTools performance trace, recording heap size, JS/CSS transfer weight, poll payload KB/s, and p95 frame time.
  - **Exact files:** `docs/engineering/MEASUREMENT_BASELINES.md`.
  - **Exact commands:**
    - Launch `python tools/serve_fleet_api.py --sim --facility facilities/warehouse_ai2.yaml --robots 24` and capture a 10 s Chrome DevTools trace and network summary.
  - **Acceptance check:** `MEASUREMENT_BASELINES.md` includes browser/GPU/OS metadata, commit SHA, transfer size, heap MB, poll bandwidth, and frame-time distribution (`[FACT]` or `[UNRESOLVED]` if headless GPU falls back to SwiftShader).
  - **Risk and rollback:** Low risk; label software-rasterizer vs hardware-GPU measurements clearly; rollback via `git revert`.
  - **Size `[EST]`:** S (`2.5 h`).
  - **Dependencies:** Phase 5, Step 7.1.
