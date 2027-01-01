# Work progress

Newest first. Each entry says what changed and links the pull request; results and evidence levels are in
[IMPLEMENTATION_STATUS.md](engineering/IMPLEMENTATION_STATUS.md), which is the source of truth for what is true now.
Everything before 12 December 2026 is in the [archived log](archive/WORK_PROGRESS_2026_11_12.md).

## 2027-01-01: contributor changes

- evgeniia-dev renamed the forecast tab to "Forecasts" and made the operations panel show failed requests ([#631](https://github.com/valtoryn/warehouse-robotics/pull/631)). Checked in a browser with the simulator and with one request that was made to fail. The Node test of this change now runs with the Python tests.
- evgeniia-dev corrected the Replenish button of the 3D view ([#633](https://github.com/valtoryn/warehouse-robotics/pull/633)). Checked in a browser with the simulator: 20 units, then 18, then a full shelf.
- Djekia added checks for unknown robots and stock items to new tasks, customer orders and custom scenarios ([#458](https://github.com/valtoryn/warehouse-robotics/pull/458)), and a finished mission can no longer be confirmed again ([#606](https://github.com/valtoryn/warehouse-robotics/pull/606)).
- After #458, a restored task whose stock item no longer exists took the item of its pickup place. The first correction ([#634](https://github.com/valtoryn/warehouse-robotics/pull/634)) removed the item from the task, but the pickup then still took the stock of the other item. Now the task keeps the name of its old item, and a simulated delivery in the tests changes no stock.
- The Node test of the Replenish button is not part of the automatic checks yet.

## 2027-01-01: review of the hardware adapter, the operations panel and the forecasts

The three large changes of panditbhavik15 ([#601](https://github.com/valtoryn/warehouse-robotics/pull/601), [#602](https://github.com/valtoryn/warehouse-robotics/pull/602), [#603](https://github.com/valtoryn/warehouse-robotics/pull/603)) were reviewed after their merge. No hardware was used.

- How: the new modules were read, then used with a real order service, the HTTP server, the simulated driver and a small test server. The comments of the review bot were checked one by one, and only what could be reproduced on `main` was filed.
- What held up: roles and filters of the new routes are checked, the new panels escape their text, and the earlier CANopen corrections are intact.
- Found: 21 new issues, [#609](https://github.com/valtoryn/warehouse-robotics/issues/609) to [#629](https://github.com/valtoryn/warehouse-robotics/issues/629), in steps 1.1 to 1.7 and 6.5 of the roadmap. The most important are a stop that does not reach the driver ([#610](https://github.com/valtoryn/warehouse-robotics/issues/610)), a motion gate that accepts an old message ([#609](https://github.com/valtoryn/warehouse-robotics/issues/609)), and pages that answer 500 in normal use ([#616](https://github.com/valtoryn/warehouse-robotics/issues/616), [#617](https://github.com/valtoryn/warehouse-robotics/issues/617)).
- [#527](https://github.com/valtoryn/warehouse-robotics/issues/527) now also lists the parts of these changes that the running fleet does not use.

## 2026-12-31: contributor changes and reviews

- kragent66-glitch made the API refuse wrong query parameters with 400 ([#590](https://github.com/valtoryn/warehouse-robotics/pull/590)). A review with 26 more unusual values found no server error. The filters of the fulfillment routes and the layout export followed in [#594](https://github.com/valtoryn/warehouse-robotics/pull/594).
- blazze-dev corrected the handling of CANopen error reset messages ([#438](https://github.com/valtoryn/warehouse-robotics/pull/438)), which fixes audit finding `DRV-04`. Virtual bus only.
- xxyy2024 added tests for the end of the task executor when it waits for its start ([#597](https://github.com/valtoryn/warehouse-robotics/pull/597)). In separate builds with ROS 2 Jazzy the tests failed when the shutdown call was missing or came too early.
- Saksham576 added the place of an unexpected error to the server log ([#599](https://github.com/valtoryn/warehouse-robotics/pull/599)).

## 2026-12-31: audit of the new fleet code

The fleet software, its API and the web pages were checked again after the many changes of December. The ROS 2 and C++ code was not part of this audit, and nothing was tested on hardware.

- How: nearly all API handlers were called with wrong values (about 3,500 calls), 87 random sequences of fleet operations ran in the simulator, and every tab of the three web pages was opened in a browser.
- What held up: the 87 sequences ended without a violation or a stuck order, almost all older API routes refused wrong values in a request body, and the pages loaded without errors.
- Found: 22 new issues, [#567](https://github.com/valtoryn/warehouse-robotics/issues/567) to [#588](https://github.com/valtoryn/warehouse-robotics/issues/588), in steps 1.1 to 1.5 of the roadmap. The most important are a simulation that stops without a message ([#567](https://github.com/valtoryn/warehouse-robotics/issues/567)), a robot that uses lanes it no longer holds ([#568](https://github.com/valtoryn/warehouse-robotics/issues/568)) and a reservation that makes the state unreadable for the control page ([#570](https://github.com/valtoryn/warehouse-robotics/issues/570)). Further targeted runs found the second one, not the 87 sequences.
- [#405](https://github.com/valtoryn/warehouse-robotics/issues/405), [#318](https://github.com/valtoryn/warehouse-robotics/issues/318) and [#527](https://github.com/valtoryn/warehouse-robotics/issues/527) were extended instead of repeated in new issues.
- [#588](https://github.com/valtoryn/warehouse-robotics/issues/588) asks for a decision about the robot choice formula that was compared in [#553](https://github.com/valtoryn/warehouse-robotics/pull/553).

## 2026-12-29: plan for research tools

- The [roadmap](../ROADMAP.md#research-tools) now says how the project plans to use Exa to find sources and to notice when they change. The decision is proposed in [ADR-018](architecture/ARCHITECTURE_DECISION_RECORDS.md#adr-018--exa-for-finding-and-watching-sources). Three requests were tried by hand; nothing in the repository uses it yet.

## 2026-12-30: contributor changes and reviews

- xxyy2024 limited the time that the C++ drive client waits for a connection ([#551](https://github.com/valtoryn/warehouse-robotics/pull/551)), which fixes audit finding `ROS-08`. In a separate test the old client was still waiting after 25 seconds; the new one stopped after 99 ms with a limit of 100 ms. No drive was used.
- Anand0295 corrected the metric totals and the circuit breaker ([#530](https://github.com/valtoryn/warehouse-robotics/pull/530)).
- magixx259 separated CAN error frames from drive messages and made bus-off a fault ([#491](https://github.com/valtoryn/warehouse-robotics/pull/491)), which fixes audit finding `DRV-03`. Virtual bus only.
- Anand0295 made the Kubernetes files run one fleet API ([#554](https://github.com/valtoryn/warehouse-robotics/pull/554)).
- Nandanaaaah made the API refuse numbers that are too large ([#561](https://github.com/valtoryn/warehouse-robotics/pull/561)). The review found one case that was there before and is still open: [#564](https://github.com/valtoryn/warehouse-robotics/issues/564).
- dlanov corrected the orchestration benchmark ([#562](https://github.com/valtoryn/warehouse-robotics/pull/562)) and the recording of the 3D view ([#563](https://github.com/valtoryn/warehouse-robotics/pull/563)). A repeated run of the benchmark gave exactly the reported numbers, and the four policies do not differ in it. In 400 simulated steps at the default rate, the old recording took no frame after the first step and the new one took 400.
- abhinav343 compared the current robot choice and rerouting limits with the old ones ([#553](https://github.com/valtoryn/warehouse-robotics/pull/553)). Neither has a measured advantage in 100 simulated runs, and the document proposes to go back to the old values; that is not decided. In a separate check, the old formula in the tool gave the same ranking and scores as the original code in 600 random cases.
- panditbhavik15 added recovery and traffic routes, battery profiles, an assignment solver, layout comparison and incident analysis ([#555](https://github.com/valtoryn/warehouse-robotics/pull/555) to [#560](https://github.com/valtoryn/warehouse-robotics/pull/560)). They were reviewed after their merge. The solver found the lowest cost for 1,500 random matrices. The reviews list defects that were reproduced on `main` and are still open, and parts that the running fleet does not use yet.

## 2026-12-29: contributor changes and reviews

- h55n made the total distance count every trip ([#485](https://github.com/valtoryn/warehouse-robotics/pull/485)). Before, it held only the last trip of each robot. A separate simulation with 4 robots and 4 seeds showed the same total as the driven distance, within 0.01 m.
- The changes of panditbhavik15 from [#488](https://github.com/valtoryn/warehouse-robotics/pull/488) to [#495](https://github.com/valtoryn/warehouse-robotics/pull/495) were reviewed after their merge. The reviews list defects that were reproduced on `main` and are still open, and modules that the running system does not use yet.
- [#496](https://github.com/valtoryn/warehouse-robotics/pull/496) and [#498](https://github.com/valtoryn/warehouse-robotics/pull/498) were reviewed too. They had removed three benchmarks from CI and three links from the implementation status; [#500](https://github.com/valtoryn/warehouse-robotics/pull/500) puts them back.
- The defects from these reviews are now 27 issues, [#501](https://github.com/valtoryn/warehouse-robotics/issues/501) to [#527](https://github.com/valtoryn/warehouse-robotics/issues/527), in steps 1.2, 1.4, 1.5 and 1.10 of the roadmap.
- Anand0295 fixed eleven of these issues on the same day, in [#529](https://github.com/valtoryn/warehouse-robotics/pull/529) and [#531](https://github.com/valtoryn/warehouse-robotics/pull/531) to [#540](https://github.com/valtoryn/warehouse-robotics/pull/540). Eight of them were changed after the first review. All of them passed the full test suite together. The running fleet uses two of the changes: the robot choice ([#538](https://github.com/valtoryn/warehouse-robotics/pull/538)) and the shorter charging station status ([#540](https://github.com/valtoryn/warehouse-robotics/pull/540)). The other modules are still not connected to it.
- Because the safety check of the self-optimization now needs every value, `benchmark_self_optimization.py` refuses all its candidates: it does not measure congestion ([#518](https://github.com/valtoryn/warehouse-robotics/issues/518)).
- panditbhavik15 added a hardware layer with simulated devices ([#541](https://github.com/valtoryn/warehouse-robotics/pull/541)). The review found defects that are still open. It is not connected to the fleet or to the drive code, and nothing was tested on hardware. The change had removed the check of the deployment files from CI; it is back.
- abhinav343 made the odometry calibration report only the factors that the runs determine ([#545](https://github.com/valtoryn/warehouse-robotics/pull/545)). In a separate simulation with 5 mm of noise, the real errors matched the estimated ones, and 150 random paths that determine both factors gave the same results as before. A second change prints a note when a reported factor depends on a missing one ([#549](https://github.com/valtoryn/warehouse-robotics/pull/549)); on 400 simulated zigzag paths the predicted effect matched the real one.

## 2026-12-27: new roadmap

- The [roadmap](../ROADMAP.md) was written new. It has ten phases, 0 to 9, with ten steps each, from the finished foundation to a pilot in a warehouse. The project is in phase 1. The [development roadmap](engineering/DEVELOPMENT_ROADMAP.md) says when each step is done and translates the old numbers.
- The quality roadmap is archived. Its open steps are part of the new phases, so there is one plan and one numbering.
- Every open issue belongs to one step and has the milestone of its phase.
- Phase numbers of old plans were removed from code, configuration and tests, and a test keeps them out ([#415](https://github.com/valtoryn/warehouse-robotics/issues/415)). The field `phase5_closure` of the site pilot file keeps its name, so existing files stay valid.
- Paused robots no longer get new orders ([#278](https://github.com/valtoryn/warehouse-robotics/issues/278)). This came with [#393](https://github.com/valtoryn/warehouse-robotics/pull/393) and was checked again today.

## 2026-12-28: contributor guide and new issues

- [CONTRIBUTING.md](../CONTRIBUTING.md) now says how fast pull requests are reviewed and how to choose an issue. The setup starts with a virtual environment. The steps were followed from a fresh clone: 19 seconds for the installation, and every check passed in 6 minutes and 39 seconds (Linux, 4 cores, Python 3.13).
- There is a form for setup problems and a template for tasks. In the pull request template, the confirmation of the author is its own checkbox, because several pull requests waited only for it.
- Thirteen issues were opened, [#471](https://github.com/valtoryn/warehouse-robotics/issues/471) to [#483](https://github.com/valtoryn/warehouse-robotics/issues/483). Each defect in them was reproduced on `main` first.

## 2026-12-28: fleet coordination and contributor changes

- panditbhavik15 added task reassignment ([#460](https://github.com/valtoryn/warehouse-robotics/pull/460)), deadlock recovery ([#461](https://github.com/valtoryn/warehouse-robotics/pull/461)), robot health ([#462](https://github.com/valtoryn/warehouse-robotics/pull/462)) and charging stations with a queue ([#463](https://github.com/valtoryn/warehouse-robotics/pull/463)). The measurements are in the linked documents of the [changelog](../CHANGELOG.md); all of them come from software simulation.
- The review of #462 and #463 found defects that were fixed before the merge. The two that mattered most: a health report without the failing signal returned a critical robot to dispatch, and a robot on its way to a charger could lose the lane it was driving in.
- Still open: maintenance started through `/api/v1/health/maintenance` and maintenance in the 3D fleet view are two separate records.
- panditbhavik15 added digital twin analytics and a simulation benchmark ([#466](https://github.com/valtoryn/warehouse-robotics/pull/466)). In the first version the compared strategies were not applied and every order used the same two places; both were fixed before the merge.
- abhinav343 made the odometry calibration refuse runs that it cannot use ([#467](https://github.com/valtoryn/warehouse-robotics/pull/467)). The review showed that some paths, also the usual square, do not determine both factors. That is open as [#468](https://github.com/valtoryn/warehouse-robotics/issues/468).
- xxyy2024 made the inventory refuse an SKU that already exists; before, the stored item was overwritten ([#456](https://github.com/valtoryn/warehouse-robotics/pull/456)).
- h55n made the self-check of the API server work with TLS and the start message show the options in use ([#452](https://github.com/valtoryn/warehouse-robotics/pull/452)). This closes audit finding `PY-13`.
- xxyy2024 fixed connection resets on macOS when many requests arrive at once ([#360](https://github.com/valtoryn/warehouse-robotics/pull/360)), and improved the test for it. The macOS item of [#306](https://github.com/valtoryn/warehouse-robotics/issues/306) is done; the Windows items are open.

## 2026-12-27: contributor changes

- h55n fixed the shared temporary file of the rate-limit data ([#435](https://github.com/valtoryn/warehouse-robotics/pull/435)). This closes audit finding `PY-15`.
- Djekia made the facility map check refuse NaN and infinite numbers and stop after schema errors ([#450](https://github.com/valtoryn/warehouse-robotics/pull/450)).
- Djekia made the obstacle route refuse wrong and unknown ids, and added a test that restores a snapshot with an obstacle ([#433](https://github.com/valtoryn/warehouse-robotics/pull/433)).
- aikyaam made the simulation launch name a missing robot file and removed an unused argument ([#357](https://github.com/valtoryn/warehouse-robotics/pull/357)). This closes audit finding `ROS-11`.
- dantebo3010 added the first direct tests for the link, citation and structure rules of `tools/check_docs.py` ([#233](https://github.com/valtoryn/warehouse-robotics/pull/233)).

## 2026-12-26: new contributor issues

- The API, the order and inventory code, the command-line tools and the web panels were tested with wrong and unusual input. The problems that had no issue yet are now #394 to #415; each defect in them was reproduced on `main` first.
- Two of them concern the pilot gate: it passes when it cannot read the fault table ([#394](https://github.com/valtoryn/warehouse-robotics/issues/394)), and it refuses every report that the campaign tool writes ([#395](https://github.com/valtoryn/warehouse-robotics/issues/395)).
- Open issues now have an `area:` label for the part of the project. [CONTRIBUTING.md](../CONTRIBUTING.md#report-a-problem) describes what a useful report contains.
- DankOMaster fixed the first three of them: the priority of customer orders ([#419](https://github.com/valtoryn/warehouse-robotics/pull/419)), the limits of inventory items ([#421](https://github.com/valtoryn/warehouse-robotics/pull/421)) and the start and end of maintenance ([#422](https://github.com/valtoryn/warehouse-robotics/pull/422)).

## 2026-12-26: E3 validation enablement and E4 readiness gate ([#392](https://github.com/valtoryn/warehouse-robotics/pull/392))

- E3 physical-validation enablement for issue #21: the [E3 campaign plan](engineering/E3_CAMPAIGN_PLAN.md), the machine-checkable report schema `schemas/e3-report.schema.json`, the validator `tools/e3_report.py`, and the report template `config/e3/report-template.json`. `tools/e3_campaign.py` now records `schema_version`, `acceptance_criteria` and `fault_injection`, and campaign manifests accept an optional `fault_injection` list.
- E4 readiness gate for issue #22: `tools/site_pilot_readiness.py` validates the E3 report with the validator (new `SP-2b` check) and still requires a `pass` status and an in-domain floor, payload and speed. `tools/site_pilot_eval.py` gained `--e3-report` and blocks a claim when site missions carry floor/payload/speed without a valid passing E3 report or fall outside its envelope.
- Drive/CAN bench bring-up for issue #18: added the supervised [bring-up runbook](engineering/DRIVE_BENCH_BRINGUP_RUNBOOK.md) with the safety perimeter, E-stop/STO/protective-scanner prerequisites, EDS mapping requirements, supervised-only flag and rollback procedure; linked it from [CAN_BENCH_VALIDATION.md](engineering/CAN_BENCH_VALIDATION.md). Virtual-bus evidence is E1 only.
- Evidence boundary unchanged: the new checks and tests are software-only and unit-tested offline; no physical drive, E3 campaign or E4 site pilot has been executed, and the F-dimension registry still has 0 `MEASURED` rows.

## 2026-12-25: first fixes from the audit

What changed for users is in the [changelog](../CHANGELOG.md). This entry covers the rest.

- Milestone 1: the high-severity findings about commands, orders and checks are fixed ([#276](https://github.com/valtoryn/warehouse-robotics/pull/276), [#277](https://github.com/valtoryn/warehouse-robotics/pull/277), [#279](https://github.com/valtoryn/warehouse-robotics/pull/279), [#280](https://github.com/valtoryn/warehouse-robotics/pull/280)). The motion gate was run in Gazebo with two robots; a denial was tested on one of them. Open in this milestone: [#278](https://github.com/valtoryn/warehouse-robotics/issues/278), [#281](https://github.com/valtoryn/warehouse-robotics/issues/281), [#282](https://github.com/valtoryn/warehouse-robotics/issues/282) and the tasks added on this day.
- Outside contributions: Muzzy5150 fixed the task executor's loop rate ([#283](https://github.com/valtoryn/warehouse-robotics/pull/283)); osamaPY fixed integer, SKU and token checks ([#285](https://github.com/valtoryn/warehouse-robotics/pull/285), [#288](https://github.com/valtoryn/warehouse-robotics/pull/288), [#355](https://github.com/valtoryn/warehouse-robotics/pull/355)); DankOMaster fixed the replenish and battery checks and added API tests ([#286](https://github.com/valtoryn/warehouse-robotics/pull/286), [#289](https://github.com/valtoryn/warehouse-robotics/pull/289), [#290](https://github.com/valtoryn/warehouse-robotics/pull/290)). Later that day osamaPY added VDA 5050 orders with a single node ([#358](https://github.com/valtoryn/warehouse-robotics/pull/358)), and Vuap12 fixed heading anchors with underscores in `check_docs.py` ([#253](https://github.com/valtoryn/warehouse-robotics/pull/253)), and tsomoore added input checks to the maintenance routes, inventory items and the scenario builder ([#364](https://github.com/valtoryn/warehouse-robotics/pull/364), [#367](https://github.com/valtoryn/warehouse-robotics/pull/367), [#366](https://github.com/valtoryn/warehouse-robotics/pull/366)). On 26 December, DankOMaster's check of robot ids, nodes and edges in the scenario builder was merged ([#374](https://github.com/valtoryn/warehouse-robotics/pull/374)), and z4forzubair made the stop, auto-assign and auto-dispatch fields accept only `true` and `false` ([#378](https://github.com/valtoryn/warehouse-robotics/pull/378)). Nurik0016 made `check_params.py` print readable errors for files it cannot read or parse ([#381](https://github.com/valtoryn/warehouse-robotics/pull/381)) and removed an API-key check without effect from the assistant ([#385](https://github.com/valtoryn/warehouse-robotics/pull/385)), which completes step 3.1 of the quality roadmap. Nurik0016 also added checks for the parameter list ([#387](https://github.com/valtoryn/warehouse-robotics/pull/387)) and for obstacles ([#388](https://github.com/valtoryn/warehouse-robotics/pull/388)), and luxiaoyu070 fixed the benchmark summary for runs without simulated time ([#376](https://github.com/valtoryn/warehouse-robotics/pull/376)).
- The remaining audit findings were checked against `main` and filed as #291 to #346 under seven parent issues, #347 to #353 ([#354](https://github.com/valtoryn/warehouse-robotics/pull/354)).
- The maintainers now write the project documents. Contributors document their change in the code and in the pull request ([CONTRIBUTING.md](../CONTRIBUTING.md#documentation)).

## 2026-12-24: audit verification, research and a new roadmap

- [#255](https://github.com/valtoryn/warehouse-robotics/pull/255) added research notes R09 to R14 and an addendum to the repository audit: seven findings re-checked on Linux and eleven new ones.
- The [roadmap](../ROADMAP.md) is now six milestones with exit criteria in the [development roadmap](engineering/DEVELOPMENT_ROADMAP.md). Nineteen contributor issues (#256 to #274) were opened; each defect in them was reproduced, or confirmed in the code, before the issue was opened.
- Corrected stale statements that the audit listed: cancellation status, VDA test coverage, gate dates, module sizes and phase status (`DOC-01` to `DOC-09`, `DOC-12`).

## 2026-12-22: quality roadmap, phases 0 and 1

Work follows [QUALITY_ROADMAP.md](archive/QUALITY_ROADMAP.md): reduce claims that outrun the evidence before building anything new.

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

The steps of phase 1 in the [roadmap](../ROADMAP.md). Issues of phases 2 to 6 can be taken at the same time. Physical hardware validation is not demonstrated; see issues #18 to #23.
