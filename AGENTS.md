# Guidance for AI coding agents

This file is for any AI coding tool or assistant working in this repository, whichever vendor it comes from. It tells an agent what the project is, how to check its work, and which rules apply. The same rules apply to people.

[CLAUDE.md](CLAUDE.md) holds the project owner's permanent rules. Where this file and `CLAUDE.md` differ, `CLAUDE.md` wins. Do not edit `CLAUDE.md`, `LICENSE`, `COPYRIGHT.md`, `NOTICE` or `RELICENSING.md`.

## What this project is

An open-source platform for autonomous warehouse robots: ROS 2 Jazzy packages, fleet and order software in Python, a software simulator, Gazebo and Nav2 checks, and web pages. It is a research and engineering prototype. **Nothing here is physically validated, safety-rated or ready for production**, and no change may say or imply otherwise. Read [README.md](README.md), [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/engineering/IMPLEMENTATION_STATUS.md](docs/engineering/IMPLEMENTATION_STATUS.md) before changing anything.

## Current priority

The plan has ten phases, 0 to 9, in [ROADMAP.md](ROADMAP.md). The project is in phase 1: correct what exists before the project grows. Each step and its "done when" are in [docs/engineering/DEVELOPMENT_ROADMAP.md](docs/engineering/DEVELOPMENT_ROADMAP.md). Work that has an open issue is welcome, also for a later phase, and so are bug fixes and tests. Do not add planners, UI panels, simulated subsystems, ROS packages or dependencies that no step or issue names. A step without an issue needs a discussion first. Some steps (module splits, UI consolidation) are led by the maintainers; `ROADMAP.md` says which. If a task would collide with one of them, stop and ask.

## Commands

```bash
pip install -r requirements-ci.txt
pip install --no-deps -e ./src/valtoryn_facility -e ./src/valtoryn_drive \
  -e ./src/valtoryn_lifecycle -e ./src/valtoryn_safety -e .

bash .github/scripts/python-checks.sh        # everything the CI gate runs; lists every failure at the end
python tools/check_docs.py                   # links, anchors, source IDs, document structure
python -m unittest tests.test_facility       # one test module
python tools/serve_fleet_api.py --sim --facility facilities/warehouse_ai2.yaml --robots 6   # run the app on port 8080
cd frontend && npm ci && npm run build       # rebuild the 3D view; commit all of src/valtoryn_facility/valtoryn_facility/digital_twin/
```

The ROS 2 and Gazebo checks need ROS 2 Jazzy and Gazebo Harmonic on Ubuntu 24.04 and run in CI. If you cannot run something, say so; do not say it passed.

## Rules that are easy to get wrong

- **Evidence.** Every number, version, date and claim in a document comes from a command you ran or a source you opened. Tag claims `[FACT]`, `[CALC]`, `[EST]`, `[REC]` or `[UNRESOLVED]`. Say whether something is *implemented*, *build-tested*, *simulated* or *physically validated*; a passing simulation is never physical validation. Never invent sources, benchmarks, specifications, test results or authorship.
- **Safety stubs.** Docking and payload pick/drop nodes fail closed on purpose. Never make them return success to turn a check green.
- **Tests and CI.** Do not delete, skip, weaken or special-case a test or a CI check to make it pass. Fix the cause. The guard tests (`tests/test_ci_workflows.py`, `tests/test_v2_authorization.py`, `tests/test_requirements_status.py`, `tests/test_project_metadata.py`) encode project policy; change them only when the policy itself is being changed, and say so.
- **Dependencies.** Pins in `requirements*.txt` are exact and Dependabot owns bumps. A new dependency or framework needs an ADR in `docs/architecture/ARCHITECTURE_DECISION_RECORDS.md` first.
- **Project documents.** The maintainers write `README.md`, `ROADMAP.md`, `CHANGELOG.md`, the other top-level documents and everything under `docs/`. If you act for someone who is not a maintainer, do not edit them unless the issue asks for a document. Write docstrings and help texts, and describe the effect on users in the pull request. [CONTRIBUTING.md](CONTRIBUTING.md#documentation) has the details.
- **Generated output.** Never hand-edit `digital_twin/`; rebuild it from `frontend/` and commit the whole directory with the source change. `generated/` stays untracked.
- **Authorship and history.** Use the git identity already configured and do not change it. Do not add `Co-authored-by` trailers, tool signatures or bot contributors to commits; the human who submits a change is its author and is responsible for it. Never force-push or rewrite published history. Never commit credentials or personal data.
- **Wording.** Write plain, specific text. No marketing adjectives, emoji or decorative banners, and no phase numbers in code, configuration or tests. Phase numbers belong in the roadmap, in issues and in documents that link to the roadmap. Comments explain why, not what.

## Working next to other people and agents

Several people and agents may be working at once.

1. Start from the latest `main`, and read the open pull requests and issues first so you do not duplicate or contradict work in progress.
2. Keep one change focused: one problem, with its tests, docstrings and help texts. No drive-by reformatting, renames or unrelated fixes.
3. Touch only the files your change needs. Large files (`dashboard/app.js`, `tools/fleet_ros_bridge.py`) are shared hot spots: keep edits there small and local.
4. Update your branch from `main` before you finish (`git merge origin/main`, or rebase only a branch you have not published) and rerun the checks.
5. If you are unsure, or two instructions conflict, stop and ask in the issue or pull request instead of guessing.

## Pull requests

If you are acting for someone who is not a project maintainer, tell them that the pull request must disclose AI assistance, and fill in the template's AI assistance section truthfully: the tool, the model and what it did. Put it in the description, not in commit trailers. Do not claim a human reviewed or ran something unless they did.

The description belongs to the author. If you review a pull request, write your findings and summaries as review comments; never edit, shorten or replace the description, and never tick its boxes or add a confirmation for the author.

Open the pull request against `main`. Use the template: state the problem and approach, list the commands you ran with their results, name the evidence level, and call out risks and anything you could not run. Use scoped, descriptive commit messages such as `fix(drive): reject non-finite wheel commands`.

## Where things are

| Path | Contents |
|---|---|
| `src/valtoryn_facility/` | Fleet and order software, the HTTP API and the web pages |
| `src/valtoryn_drive/`, `src/valtoryn_lifecycle/`, `src/valtoryn_safety/` | Drive daemon, lifecycle supervision, safety-gate software |
| `src/valtoryn_diff_drive/`, `src/valtoryn_task_bt/`, `src/valtoryn_bringup/`, `src/valtoryn_interfaces/` | ROS 2 packages (C++ and launch/config) |
| `tools/` | Command-line tools and checks; installed as `valtoryn_tooling` |
| `tests/` | Unit and integration tests |
| `config/`, `modules/`, `schemas/`, `facilities/`, `worlds/`, `maps/` | Robot configuration, module manifests, schemas, facility maps, Gazebo worlds |
| `frontend/` | Source of the 3D fleet view |
| `docs/` | Architecture, engineering, research, references and `archive/` |
