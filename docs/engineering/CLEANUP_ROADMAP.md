# Cleanup roadmap — make the repository read and behave like hand-built engineering

> **Status:** Active, first priority. New feature work waits until the exit criteria below are met, unless the
> owner decides otherwise. Findings here are labelled with the tags from `CLAUDE.md` ([FACT], [CALC], [EST],
> [REC], [UNRESOLVED]). The audit that fills in the detail is described in
> [AUDIT_PROMPTS.md](AUDIT_PROMPTS.md); its report goes to `docs/engineering/CLEANUP_AUDIT_REPORT.md`.

## Why this comes first

The repository has grown quickly and much of it reads as generated: broad claims, inflated names, three
overlapping front-ends in one visual template, long chronological logs, and media made from demo data. A reader
cannot tell what is real from how it is written. That makes the evidence discipline in `CLAUDE.md` harder to
trust. Cleaning up is cheaper now than after more features sit on top.

## Starting point (21 December 2026)

All counts come from `git ls-files` and `git grep` on `main` at commit `d839f46`.

| Area | Observation | Tag |
|---|---|---|
| Size | Python 42,909 lines in 158 files; C++ 1,997 lines (1,411 `.cpp`, 586 `.hpp`); JavaScript 6,382; TypeScript/TSX 4,295; HTML 1,551; CSS 1,505; Markdown 9,257 lines in 43 files | [FACT] |
| Large files | `api.py` 2,450 lines, `dashboard/app.js` 2,233, `coordinator.py` 2,123, `twin_engine.py` 1,585, `dashboard/styles.css` 1,453, `tools/wms_dashboard.html` 1,035, `WarehouseScene3D.tsx` 925 | [FACT] |
| Front-ends | Three for one product: `/` (vanilla JS, `dashboard/`), `/wms` (single `tools/wms_dashboard.html`), `/twin` (React, TypeScript, Three.js, plus a committed 794 kB build) | [FACT] |
| Names | Lines matching in README, docs, `src`, `tools`, `frontend/src`: "Digital Twin" 51, "AI 2.0" 23, "Smart" 16, "Predictive" 15, "Advanced" 10, "Next-gen" 4, "Enterprise" 3. The "AI 2.0" features are rule-based software (the README says so) with no trained model | [FACT] counts; [EST] that the names outrun the evidence |
| Labels | 130 lines contain "Phase N" in README, docs, `src`, `tools` and `frontend/src` | [FACT] |
| Logs and reports | `docs/WORK_PROGRESS.md` is 888 lines of chronological log; `docs/ARCHITECTURE_MILESTONE_REPORT.md` and `docs/RESEARCH_AUDIT.md` sit beside the maintained documents | [FACT] |
| Media | `docs/images/` holds four files (three PNG screenshots, one 380 kB GIF). All show simulated demo data ("Seed Demo"); two screenshots show the same map with a different side panel. There are no photographs of hardware because no hardware has been built | [FACT] |
| Visual style | The three UIs share one template: near-black background, cyan and purple glow, monospace uppercase micro-labels, dense rows of small status chips, a `VALTORYN // FLEET CONTROL` header | [EST] |
| Languages | ADR-011 (2026-11-07, status Proposed) chooses C++20 for the control path and Python elsewhere and excludes Rust until `rclrs` matures. It has not been re-checked against the code or recent sources | [FACT] |

## Quality bar

Everything that remains after this work should meet these.

**Prose and documentation**
- Say what a thing does, in plain sentences. A name describes the function, not the ambition.
- No adjective that needs proof (advanced, smart, intelligent, seamless, enterprise, next-gen, production-grade).
- Every number has a source, a command, or a calculation. A claim of "implemented" matches
  `IMPLEMENTATION_STATUS.md`.
- One disclaimer, in one place (`SAFETY_DISCLAIMER.md`), linked from where it matters. No repeated warning boxes.
- The README is a landing page: what it is, what works, what does not, how to run it, where the rest is.
  History belongs in git, not in a growing log.

**Code**
- A comment explains why, never what the next line does. No file-header essays, no banner comments.
- Names say what something is. Generic suffixes (`Manager`, `Engine`, `Handler`, `Helper`, `Utils`) need a
  reason.
- No dead code, speculative options, or defensive branches for states that cannot occur. No stub that presents
  itself as a feature.
- Files stay small enough to read in one sitting; split by responsibility, not by line count alone.
- Tests describe behaviour. A test that only checks prose or a constant is removed or replaced.

**Interface and media**
- One front-end and one design language. Interface text is written for the operator: short, concrete, no slogans.
- Colour, type and spacing are chosen for readability under real conditions, not to look like a control room.
- Media shows the real, current product and says what it is (simulation, demo data). Nothing implies hardware
  that does not exist. A screenshot or recording that adds nothing is removed.

## Work packages

Order matters: earlier packages make later ones smaller. Each ends with checks that can be run.

| # | Package | Done when |
|---|---|---|
| 0 | **Baseline.** Record the metrics above in `CLEANUP_AUDIT_REPORT.md` with the commands used; list every finding with path and line. No code changes | Report exists; every number reproducible |
| 1 | **Names and claims.** Rename or drop feature names that outrun the evidence (starting with "AI 2.0", "Digital Twin", "Predictive Maintenance", "Smart"); remove "Phase N" labels from user-facing text; align wording with the status taxonomy | The terms in the table above are gone from README, UI text and doc headings, or each remaining use is justified in the report |
| 2 | **Documentation.** Cut the README to a landing page; move the feature catalogue into one document; archive or delete `WORK_PROGRESS.md`, the milestone report and the audit report once nothing links to them; remove duplicated disclaimers | `python tools/check_docs.py` clean; a new reader finds what runs and what does not within five minutes |
| 3 | **One front-end.** Inventory what each of the three UIs does; decide which stack stays (owner decision, recorded as an ADR); merge the useful screens; delete the rest and the committed build if the stack changes | One UI is served; no route is left pointing at a removed page |
| 4 | **Design and copy.** Replace the template look with a plain, readable design; rewrite interface text | Screens reviewed by someone who did not build them |
| 5 | **Media.** Remove the current screenshots and GIF; capture new ones only from the cleaned UI, labelled as simulation | Every image is referenced, current, and honestly captioned |
| 6 | **Code health.** Split the oversized modules by responsibility; delete dead code (use the coverage report to find it); strip narrating comments; fix generic names. No behaviour change | Tests and the full CI gate stay green at every step |
| 7 | **Languages and platform.** Research and record the options in `docs/architecture/LANGUAGE_AND_RUNTIME_OPTIONS.md`, with ADRs only for decisions actually taken; reconcile ADR-002, ADR-005, ADR-011 and ADR-013 with the code and CI | Every recommendation rests on a measurement or an opened source; the default answer is "do not adopt" |

## Exit criteria

New feature work resumes when all of the following hold [REC]:
1. Packages 0 to 6 are done and package 7 is written.
2. The terms listed under "Names" do not appear in user-facing text without a recorded reason.
3. No front-end duplication remains, and the README is short enough to read in a few minutes.
4. The CI gate (`bash .github/scripts/python-checks.sh` and the workflows) passes.
5. Someone who did not write the code reads the README and runs the app cold, and the issues they raise are
   closed or recorded.

## What is not decided here

- Which front-end stack stays (package 3), and whether any language or runtime is added (package 7).
  Both need the owner and rest on evidence the audit collects. [UNRESOLVED]
- Whether to keep any chronological history in the repository or rely on git alone. [UNRESOLVED]
