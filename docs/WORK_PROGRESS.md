# Work progress

Newest first. Each entry says what changed and links the pull request; results and evidence levels are in
[IMPLEMENTATION_STATUS.md](engineering/IMPLEMENTATION_STATUS.md), which is the source of truth for what is true now.
Everything before 12 December 2026 is in the [archived log](archive/WORK_PROGRESS_2026_11_12.md).

## 2026-12-25: first fixes from the audit

What changed for users is in the [changelog](../CHANGELOG.md). This entry covers the rest.

- Milestone 1: the high-severity findings about commands, orders and checks are fixed ([#276](https://github.com/valtoryn/warehouse-robotics/pull/276), [#277](https://github.com/valtoryn/warehouse-robotics/pull/277), [#279](https://github.com/valtoryn/warehouse-robotics/pull/279), [#280](https://github.com/valtoryn/warehouse-robotics/pull/280)). The motion gate was run in Gazebo with two robots; a denial was tested on one of them. Open in this milestone: [#278](https://github.com/valtoryn/warehouse-robotics/issues/278), [#281](https://github.com/valtoryn/warehouse-robotics/issues/281), [#282](https://github.com/valtoryn/warehouse-robotics/issues/282) and the tasks added on this day.
- Outside contributions: Muzzy5150 fixed the task executor's loop rate ([#283](https://github.com/valtoryn/warehouse-robotics/pull/283)); osamaPY fixed integer, SKU and token checks ([#285](https://github.com/valtoryn/warehouse-robotics/pull/285), [#288](https://github.com/valtoryn/warehouse-robotics/pull/288), [#355](https://github.com/valtoryn/warehouse-robotics/pull/355)); DankOMaster fixed the replenish and battery checks and added API tests ([#286](https://github.com/valtoryn/warehouse-robotics/pull/286), [#289](https://github.com/valtoryn/warehouse-robotics/pull/289), [#290](https://github.com/valtoryn/warehouse-robotics/pull/290)). Later that day osamaPY added VDA 5050 orders with a single node ([#358](https://github.com/valtoryn/warehouse-robotics/pull/358)), and Vuap12 fixed heading anchors with underscores in `check_docs.py` ([#253](https://github.com/valtoryn/warehouse-robotics/pull/253)), and tsomoore added input checks to the maintenance routes, inventory items and the scenario builder ([#364](https://github.com/valtoryn/warehouse-robotics/pull/364), [#367](https://github.com/valtoryn/warehouse-robotics/pull/367), [#366](https://github.com/valtoryn/warehouse-robotics/pull/366)).
- The remaining audit findings were checked against `main` and filed as #291 to #346 under seven parent issues, #347 to #353 ([#354](https://github.com/valtoryn/warehouse-robotics/pull/354)).
- The maintainers now write the project documents. Contributors document their change in the code and in the pull request ([CONTRIBUTING.md](../CONTRIBUTING.md#documentation)).

## 2026-12-24: audit verification, research and a new roadmap

- [#255](https://github.com/valtoryn/warehouse-robotics/pull/255) added research notes R09 to R14 and an addendum to the repository audit: seven findings re-checked on Linux and eleven new ones.
- The [roadmap](../ROADMAP.md) is now six milestones with exit criteria in the [development roadmap](engineering/DEVELOPMENT_ROADMAP.md). Nineteen contributor issues (#256 to #274) were opened; each defect in them was reproduced, or confirmed in the code, before the issue was opened.
- Corrected stale statements that the audit listed: cancellation status, VDA test coverage, gate dates, module sizes and phase status (`DOC-01` to `DOC-09`, `DOC-12`).

## 2026-12-22: quality roadmap, phases 0 and 1

Work follows [QUALITY_ROADMAP.md](engineering/QUALITY_ROADMAP.md): reduce claims that outrun the evidence before building anything new.

- Phase 0: a short "current engineering focus" note in `CONTRIBUTING.md`; clean baseline (CI green on `main`).
- Phase 1, five pull requests:
  [#213](https://github.com/valtoryn/warehouse-robotics/pull/213) captioned the README screenshots as simulator data and removed a GIF that showed one moving robot under the Gazebo section;
  [#214](https://github.com/valtoryn/warehouse-robotics/pull/214) replaced the "AI 2.0" branding and marketing names with descriptive ones;
  [#215](https://github.com/valtoryn/warehouse-robotics/pull/215) made metrics with no data show a dash instead of 100%, separated standby from traction energy, and labelled simulator data "SIMULATION" instead of "LIVE";
  [#216](https://github.com/valtoryn/warehouse-robotics/pull/216) reconciled the status documents with the code and CI (operator cancel and the VDA 5050 instant actions have existed since 15 December);
  [#217](https://github.com/valtoryn/warehouse-robotics/pull/217) labelled all 34 requirements with a current status.
- Phase 2 so far: [#218](https://github.com/valtoryn/warehouse-robotics/pull/218) archived the dated reports and the old work log, so this log went from 9,111 to about 600 words at that time. The README went from 3,975 to 1,425 words; its endpoint and web-page reference moved, with the "Phase N" labels removed, to [WEB_INTERFACES_AND_API.md](architecture/WEB_INTERFACES_AND_API.md). The three synthetic screenshots and the GIF were replaced by captures of the current UI (an 8-second animation and two stills, 1.8 MB in total) with provenance and a capture recipe in [docs/images](images/README.md).
- Contributor readiness: a public [ROADMAP.md](../ROADMAP.md) (where help is welcome, what the maintainers lead, what is on hold), [AGENTS.md](../AGENTS.md) for AI coding tools, `SUPPORT.md`, issue forms, a pull-request template, `CODEOWNERS` and `.editorconfig`, and a newcomer path in `CONTRIBUTING.md`. `tests/test_community_files.py` keeps them valid and checks that every path they name exists.
- Outside contributions: [#234](https://github.com/valtoryn/warehouse-robotics/pull/234) fixed `tools/check_params.py`, which ignored its path argument (issue #222), with six tests; [#240](https://github.com/valtoryn/warehouse-robotics/pull/240) made `tools/check_docs.py` take its file list from git so a virtual environment inside the checkout is no longer scanned (issue #237). Tests for `tools/check_docs.py` ([#233](https://github.com/valtoryn/warehouse-robotics/pull/233)) has changes requested.
- Simulated platform (issue #82): the base is now a two-wheel differential drive with two passive casters, matching the drive configuration and the reference specification. Static and software checks pass; on the new base three of the four live Gazebo checks passed all 7 runs and the three-robot congestion check passed 5 of 7, against 8 of 8 and 7 of 8 on the old base (too few runs to show a difference). Details in [SIMULATION_REQUIREMENTS.md](engineering/SIMULATION_REQUIREMENTS.md).
- 2026-12-23, roadmap step 3.1 (mostly): removed the old numbered feature phases from source, replaced a stale claim about Gazebo in `sim.py`, and made a missing `sku` on a customer-order line a 400 error instead of defaulting to `SKU-102`. Guard: `tests/test_source_hygiene.py`.
- 2026-12-23, roadmap step 3.2 done: one graph search (`FacilityMap.search_route`) behind `shortest_path` and `find_path`, checked against a golden snapshot of 14,320 route queries; one wait-for cycle detector, in the coordinator's order; replay recorders reviewed and found not to be duplicates. Earlier the same day, the tools part: `_sha256`, `_rmse`, `load_yaml` and the JSON-lines parsing moved into `tools/_common.py`, with tests and a guard against new copies. The three `_semantic_errors` functions were left alone because they are different checks.
- 2026-12-23, flaky test: `tests/test_drive_tcp_limits.py` failed intermittently (7 of 40 runs) because the drive daemon published its listening socket before binding it; callers that waited for it read port 0 or connected too early. Fixed in the daemon (0 of 40 runs fail) with a deterministic regression test.
- 2026-12-23, roadmap step 3.3 done (also: the documented `check_docs.py --build-sources` deleted 35 sources from `SOURCES.md` without any error; it now keeps them, and `[LRS-Sxx]` citations are checked). Earlier the same day: tests for the four tools that ran nowhere (`export_factsheet`, `gen_map` against the committed maps, `run_hil_check`, `run_vda_bridge` end to end). The HIL parity check was too weak (an extra wheel in the URDF passed); it now compares the URDF with the drive configuration in both directions. The server self-check, which the container smoke test runs, now also requests `/`, `/wms` and `/twin`. Installing the wheel on its own is documented as unsupported (checked by installing it in a clean environment).
- 2026-12-23, roadmap step 4.1 done: the new API modules are typed (the 16 `getattr(self.server, ...)` workarounds are gone, mypy exemptions 27 to 26) and the read/command sides of `OrderService` share one views module. Earlier the same day, the split: `api.py`, 2,450 lines, is now a 164-line facade over eleven modules of at most 418 lines. A size ratchet (`tests/test_module_sizes.py`) lists the seven files still over 600 lines. Typing the new modules is next.
- 2026-12-23, roadmap step 4.2 done: `coordinator.py`, 2,131 lines, is now a facade over eight modules of at most 470 lines, typed (mypy exemptions 26 to 25). Verified by a seeded 1,517-step state fingerprint over five facilities, identical before and after. The check of old lines against new modules caught a dropped class attribute (`MAX_EVENTS`) before it shipped.
- 2026-12-23, roadmap step 4.3 done: the assistant's `handle()` is 19 lines over an ordered table of 13 small rules, verified identical on 1,052 prompts against the original. Earlier the same day, the split: `twin_engine.py`, 1,602 lines, is a facade over nine modules of at most 344 lines, typed, with its 16 section banners removed. The original code and the split produce identical state fingerprints over a 450-step seeded workload. The assistant's `handle()` rewrite is next.
- Open: condensing and deduplicating the research and specification documents (steps 2.3 and 2.4) is not started; it deletes or relocates text, so it waits for a decision.

## 2026-12-21: license change, 3D fleet view, quality audit

- The project moved to AGPL-3.0-only (copyright and relicensing documents, package metadata, legal notices on the dashboards).
- [#209](https://github.com/valtoryn/warehouse-robotics/pull/209) landed the 3D fleet view from #208 (React, Three.js, `/twin`) together with the review fixes: scope enforcement on every `/api/v1/v2` route, a pause regression in the simulation tick, a crashing assistant, the twin missing from the wheel, and the README safety sections. ADR-016 records the frontend decision. The same change fixed `main`, which was red because the license audit flagged the project's own AGPL packages.
- [#210](https://github.com/valtoryn/warehouse-robotics/pull/210) (simulation reliability): yield livelock, orders preserved on a failed reservation, bounded runner timeouts.
- The repository quality audit, the quality roadmap and the language and runtime strategy (ADR-017, proposed) were added. [#212](https://github.com/valtoryn/warehouse-robotics/pull/212) fixed two mypy errors and two audit findings that the repository contradicted.

## 2026-12-20

- [#201](https://github.com/valtoryn/warehouse-robotics/pull/201): the pull-request gate no longer fails on version bumps (tests stopped hard-coding pinned versions) and no longer depends on the network (the vulnerability audit moved to the weekly `audit.yml`). Dependabot bumps of ruff and PyYAML went green and were merged.

## 2026-12-17

- [#194](https://github.com/valtoryn/warehouse-robotics/pull/194): actions pinned by commit and images by digest, a release workflow (wheels, SBOM, containers), mypy and a 65% coverage gate, cppcheck, a container build job and a live Mosquitto broker job.

## 2026-12-16

- [#192](https://github.com/valtoryn/warehouse-robotics/pull/192): CI rewritten. `ci.yml` gates changes on deterministic checks; the live Gazebo and Nav2 checks moved to `simulation.yml` (weekly and on demand), one runner per check. The old workflow had failed mostly in the live simulation jobs.

## 2026-12-15

- [#188](https://github.com/valtoryn/warehouse-robotics/pull/188) landed #187 (WMS dispatcher, VDA 5050 instant actions with an embedded MQTT broker, a three-robot Gazebo scenario) and fixed its CI job: the tooling package was not installed, the world's moving obstacle sat on a lane, and the order time budget was too short. Operator cancellation (`cancel_order`) and the VDA instant actions date from this work (commit `58be80a`).

## Next

The open tasks of milestone 1, then milestones 2 to 5 in the [roadmap](../ROADMAP.md), which can run side by side. Physical hardware validation is not demonstrated; see issues #18 to #23.
