# Audit prompts

Two self-contained prompts for an AI coding assistant. They are written to be cheap to run: staged, read-only,
limited in how much they read, and each ends by writing a file and stopping. Run them in order and read the
output before going further.

- **Prompt A** diagnoses what makes the repository read and behave like generated filler, and turns the findings
  into an ordered plan. It feeds work packages 0 to 6 of [CLEANUP_ROADMAP.md](CLEANUP_ROADMAP.md).
- **Prompt B** researches languages, runtimes and desktop/web shells, and records options and migrations. It is
  work package 7.

---

## Prompt A: inspect, diagnose, plan (read-only)

```text
You are auditing the repository in the current folder. Goal: find everything that makes the project read and
behave like generated filler instead of hand-built engineering, and turn it into an ordered cleanup plan.
This run is READ-ONLY. Do not edit, rename or delete any existing file. You may create exactly one file:
docs/engineering/CLEANUP_AUDIT_REPORT.md, and you may add a short "Findings" section to
docs/engineering/CLEANUP_ROADMAP.md. Then stop.

Be economical. Sample; do not read everything. Never open generated or vendored files: frontend/package-lock.json,
src/valtoryn_facility/valtoryn_facility/digital_twin/assets/*, generated/, any *.gif/*.png (look at the four
files in docs/images only by name and size unless you can view images). Use `git ls-files`, `wc -l` and
`git grep` first, then open only the files they point at. Read at most ~12 files fully; for the rest read the
matching lines.

STAGE 0: Read CLAUDE.md, AGENTS.md, docs/engineering/CLEANUP_ROADMAP.md (the quality bar and the starting
point), and the first 60 lines of docs/engineering/IMPLEMENTATION_STATUS.md. Follow the evidence rules in
CLAUDE.md: every number comes from a command you ran (write the command next to it), nothing invented.

STAGE 1: Measure. Re-run the counts in the roadmap's "Starting point" table and add: files over 600 lines;
functions over 80 lines in the five largest Python files; comment-to-code ratio of the five largest files;
number of classes whose name ends in Manager/Engine/Handler/Service/Helper/Utils; number of markdown files and
their line counts; markdown files nothing links to; images and whether each is referenced.

STAGE 2: Diagnose, one category at a time. For each category list at most 15 findings, the worst first. Each
finding is at most three lines: id, `path:line`, the evidence (quote under 15 words or give a count), why it
reads as generated, and one action (delete / rewrite / merge / rename / keep-with-reason). Categories:

A. Names and claims: feature or product names that promise more than the code does (check "AI 2.0", "Digital
   Twin", "Predictive Maintenance", "Smart", "Optimization", "Phase N"); status claims that disagree with
   IMPLEMENTATION_STATUS.md; numbers without a source.
B. Prose tells: repeated disclaimer boxes, triplet-of-adjectives lists, "not just X but Y", headings that are
   slogans, bold labels on every bullet, summaries that restate the section, tables where a sentence would do,
   long chronological logs. Judge by reading the actual text, not by keywords alone.
C. Code tells: comments that narrate the next line; banner and header-essay comments; docstrings that restate
   the signature; generic names; wrapper layers with one caller; options and parameters nothing passes; dead or
   unreachable code (confirm with `git grep` for callers); defensive branches for impossible states;
   copy-pasted blocks; god modules; stubs or placeholders presented as features; mocks that stand in for real
   behaviour without saying so.
D. Interface: for each of the three UIs (`/`, `/wms`, `/twin`) list the screens and what the operator can do
   there; mark overlap. Describe the visual template (palette, type, header style, widget density) and what
   makes it look stock. Read the UI copy (button labels, headings, empty states, error text) and quote the
   weakest ten strings. Say which UI is closest to a real operator tool and why.
E. Media: for each file in docs/images say what it shows, where it is referenced, whether it is real or demo
   data, and whether it should be deleted, recaptured, or kept.
F. Documentation bloat: duplicated content across README, docs/ and in-code docstrings; documents with no
   inbound links; documents that are logs or reports, not maintained references; what a five-minute landing
   README would keep.
G. Tests: tests that assert prose or constants, tests with generated-looking names, tests that duplicate each
   other, fixtures that are demo data.
H. Artifacts and sprawl: committed build output, large data, dependencies that nothing imports, tools in tools/
   nothing calls, workflows or scripts that overlap.

STAGE 3: Write docs/engineering/CLEANUP_AUDIT_REPORT.md with: the measurements and commands; the findings
by category; then a proposed order of work as packages (use the roadmap's packages 0 to 6, split or reorder only
with a stated reason). For each package give: scope, files touched, how to verify no behaviour changed,
risk, rough effort in hours [EST], and what would need the owner's decision. Mark each fact [FACT] and each
judgement [EST]. End with at most eight questions for the owner (for example: which UI stack stays; whether to
keep any history log; what the product should be called).

STAGE 4: Reply with: the three worst problems in your own words, the package you would do first and why, and
the questions. Do not start fixing anything.
```

---

## Prompt B: languages, runtimes and platforms (research and document)

```text
Research and document the language, runtime and desktop/web-shell options for this project, for today and for
the next few years. Output is documentation only: create docs/architecture/LANGUAGE_AND_RUNTIME_OPTIONS.md, and
add an ADR to docs/architecture/ARCHITECTURE_DECISION_RECORDS.md only for a decision that is actually taken
(none are required). Do not change code. Follow CLAUDE.md strictly: cite only sources you opened and read, with
title, organisation, URL, publication or revision date and access date; tag every statement [FACT], [CALC],
[EST], [REC] or [UNRESOLVED]; invent no benchmark, version, date or specification. If you cannot browse, say
so and mark the affected items [UNRESOLVED] instead of answering from memory.

Be economical: start from what the repository already says, then research only the gaps.

STAGE 0: Read CLAUDE.md, docs/engineering/CLEANUP_ROADMAP.md, docs/architecture/TECHNOLOGY_DECISIONS.md and
ADR-002, ADR-005, ADR-011, ADR-013 in docs/architecture/ARCHITECTURE_DECISION_RECORDS.md. Note where those
disagree with what the code and .github/workflows actually use (ROS distribution, Gazebo version, language
split) and list the disagreements first.

STAGE 1: Measure the current state, with commands: lines and files per language; which code runs where
(ROS 2 hardware plugin and nodes, the fleet server, tools, the browser UIs); runtime dependencies actually
imported. Run `python tools/benchmark_fleet.py --quick` and the profile of the slowest unit tests so that any
claim about speed rests on a number from this repository. Test the claim "Python is the problem" properly:
is it dependency count, GC pauses, startup time, memory, code volume, or packaging? Say which, with data, or
mark it [UNRESOLVED].

STAGE 2: For each candidate give: the specific role it would have in THIS project; evidence from opened
sources; the measured baseline it would have to beat; migration cost [EST] in files and lines; build, CI and
packaging impact; hiring and maintenance impact for a small team; risk; reversibility; and a recommendation
[REC]. The default recommendation is "do not adopt"; an adoption needs a named, measured problem it solves.
Candidates:
- C++ (more of it): which modules, if any, belong in the real-time or heavy-compute path; current standard and
  ROS 2 guidance.
- Rust: current state of ROS 2 support (rclrs and alternatives) and whether it is released and stable; roles
  outside the ROS control path (for example a path-planning or reservation core exposed to Python); build and
  FFI cost.
- Python: what stays Python and why; version floor; dependency and packaging footprint; where its libraries
  help and where they are dead weight here.
- Go: any real requirement for a multi-site or cloud service (fleet-wide coordination, telemetry ingestion,
  API gateway)? If there is none today, say so and describe the trigger that would create one.
- TypeScript and JavaScript for the operator UI; compare with a no-framework approach.
- Desktop and kiosk shells: Electron, Tauri, a Chromium kiosk, an installable web app, plain browser.
  What an operator workstation needs (offline, auto-start, updates, hardware access, size, security).
- Anything else with a concrete role (for example a messaging or storage layer, WebAssembly, Java/Kotlin where
  VDA 5050 or WMS integrations live). Include a short list of options you screened out and why.

STAGE 3: Migrations. List the small moves worth considering (language-version floors, ROS and simulator
version alignment, replacing the standard-library HTTP server, splitting the server, packaging, the front-end
stack) with cost, benefit and order. Separate "do while cleaning up" from "do later" from "do not do".

STAGE 4: Horizon. Three columns, now / about one year / three years or more: what is true today, what is
likely, what would change the recommendation. Label projections [EST] and say what evidence would confirm them.

STAGE 5: Write the document with this order: disagreements found; measured current state; candidate table
(one row per candidate: role, evidence, cost, recommendation); migrations; horizon; questions for the owner
(hardware targets, team skills, cloud needs, offline needs, support horizon). Reply with a five-line summary
and the questions. Do not start any migration.
```
