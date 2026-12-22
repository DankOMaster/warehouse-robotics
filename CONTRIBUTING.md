# Contributing

Thank you for considering a contribution to Valtoryn Warehouse Robotics. Contributions are welcome through issues and pull requests. The repository is an active engineering prototype; the [implementation status](docs/engineering/IMPLEMENTATION_STATUS.md) is the current reference for what exists and what remains unvalidated.

## Ways to contribute

Bug reports, fixes, tests, documentation corrections, measurements and hardware validation are all welcome. [ROADMAP.md](ROADMAP.md) lists where help is most useful right now, what the maintainers are handling themselves, and what is on hold. New features are paused while the project reduces its quality debt, so for anything larger than a fix, start a [discussion](https://github.com/valtoryn/warehouse-robotics/discussions) or an issue before you write code. Questions go to [SUPPORT.md](SUPPORT.md).

## Your first contribution

1. Fork the repository on GitHub and clone your fork.
2. Create a branch from the latest `main`: `git switch -c fix/short-description`.
3. Install the tools (see [Local validation](#local-validation)) and make one focused change with its tests and documentation.
4. Run `bash .github/scripts/python-checks.sh` and `python tools/check_docs.py`. They are what CI runs, so a clean local run means CI should pass.
5. Push your branch and open a pull request against `main`. The template asks for the problem, what you ran, the evidence level and the risks.
6. Wait for CI and a review. For a first pull request a maintainer may need to approve the workflow run. Reviews are volunteer work and take time; a short, focused change is reviewed faster than a large one.

Commit messages are scoped and descriptive. You keep the copyright in your work; see the next section for the license terms.

## License for contributions

The project-authored work is distributed under the GNU Affero General Public
License, Version 3 only (AGPL-3.0-only). By submitting a pull request or other
contribution for inclusion, you confirm that you have the right to submit the
material and agree that the contribution may be distributed as part of this
project under AGPL-3.0-only, unless a separate written agreement explicitly
states otherwise. You retain copyright in your contribution; this project
does not require a copyright assignment merely for contribution.

Do not submit third-party code, datasets, images, specifications, or other
materials unless you have verified that their licenses and terms permit the
proposed inclusion and distribution. Identify the source and license of
third-party material in the relevant change and update
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) where appropriate. The
project's AGPL license does not override or relicense third-party materials.

See [LICENSE](LICENSE), [COPYRIGHT.md](COPYRIGHT.md), and
[RELICENSING.md](RELICENSING.md).

## Development baseline

The maintained CI baseline is ROS 2 Jazzy on Ubuntu 24.04 with Gazebo Harmonic. The static/offline checks use Python 3.12 in CI. ROS/Gazebo integration work should be tested in the same supported environment where possible.

Before making a change:

1. Read the relevant architecture specification and the implementation-status document.
2. Check open issues and recent commits so work does not duplicate or contradict an active change.
3. Keep changes focused. Record a significant dependency or architecture change in an ADR before introducing it.
4. Do not represent simulation, mock, or generated evidence as physical validation.

## Current engineering focus

Reducing quality debt comes before new capability work: claims that outrun the evidence, duplicated and oversized documents and modules, overlapping web interfaces, and committed build output. The sequenced plan, targets and exit criteria are in [docs/engineering/QUALITY_ROADMAP.md](docs/engineering/QUALITY_ROADMAP.md). New planners, UI panels, simulated subsystems and ROS packages wait until the repository-hygiene phase there is complete; bug fixes, security patches and the roadmap steps themselves go ahead as normal.

## Local validation

For documentation, configuration, facility, and Python changes, install the workspace packages once, then run the applicable checks:

```bash
pip install -r requirements-ci.txt
pip install --no-deps -e ./src/valtoryn_facility -e ./src/valtoryn_drive \
  -e ./src/valtoryn_lifecycle -e ./src/valtoryn_safety -e .
```

The editable install puts `valtoryn_tooling` (the `tools/` directory) and the library packages on the import path. The tools and tests then import by package name, without `sys.path` edits.

```bash
bash .github/scripts/python-checks.sh
```

That script is what the CI gate runs: `ruff`, the documentation, configuration, threshold, interface and facility checks, the fleet and API smoke tests, the generators and the unit-test suite. It runs every check and lists all failures at the end. To run one check on its own, for example the unit tests, use `python -m unittest discover -s tests -p "test_*.py"`.

For ROS 2 and simulation changes, also build the workspace with `colcon build` in a sourced ROS 2 Jazzy environment and run the relevant integration tool, such as `tools/run_spike.py`, `tools/run_scenarios.py`, or `tools/run_multi_robot_check.py`. State exactly which commands ran and where. Do not say a check passed if it was not executed.

## Pull request expectations

A pull request should:

- Explain the user-visible or engineering problem and the chosen approach.
- Identify affected packages, interfaces, configuration, documentation, and compatibility assumptions.
- Include tests for changed behavior and regression coverage for fixed defects.
- Include a concise validation record with commands, environment, and results.
- Call out unresolved risks, skipped tests, hardware dependencies, and evidence limitations.
- Update the implementation-status and related documents when implementation or validation status changes.
- Be current with `main` when you merge. Two pull requests that each pass CI can fail together (on 12 December 2026 a new test file broke a packaging guard added by another pull request). Update your branch from `main` and rerun the local checks before merging.

Use descriptive titles and conventional, scoped commits (for example, `fix(drive): reject non-finite wheel commands`). Keep the PR focused; avoid unrelated formatting or generated artifacts.

## Evidence and safety rules

| Label | Meaning |
|---|---|
| `[FACT]` | Supported by a source that was actually opened and read |
| `[CALC]` | Derived calculation with formula and input provenance |
| `[EST]` | Engineering estimate or assumption with its basis |
| `[REC]` | Recommendation or proposal, not an established fact |
| `[UNRESOLVED]` | Not established; state what would resolve it |

Distinguish **implemented**, **build-tested**, **simulated**, and **physically validated**. E0–E4 engineering evidence and L0–L4 safety evidence are separate. A passing simulation test is never physical validation or safety certification.

Do not claim that a component is safe around people, that a safety function is implemented, or that a physical robot was tested unless traceable evidence supports that exact statement. The docking and material-handling stubs are intentionally fail-closed. Do not make them return success merely to obtain a green simulation.

## Repository integrity

- Never fabricate authorship, commits, timestamps, test results, benchmarks, sources, or hardware measurements.
- Do not add bots or AI tools as contributors, commit co-authors, or repository members.
- Do not manipulate Git author or committer metadata.
- Never rewrite published history or force-push shared branches.
- Never commit credentials, tokens, private data, temporary files, or unrelated artifacts.
- Follow the [Code of Conduct](CODE_OF_CONDUCT.md) and the [Security Policy](SECURITY.md).

## Using AI tools

You may use AI coding tools. The rules are the same as for any change: you are responsible for everything you submit, it must be correct and tested, and the claims in it must be backed by evidence you can show.

**Contributors who are not project maintainers must disclose AI assistance in the pull request description.** The pull-request template has a section for it: say whether you used a tool, which tool and model, and what it did (code, tests, documentation, review). Confirm that you reviewed every line, ran the checks yourself and can explain the change. Disclosure is about transparency, not a penalty; AI-assisted pull requests are welcome. A pull request whose AI use turns out to be undisclosed, or that the author cannot explain, may be closed. Put the disclosure in the description only; do not add AI tools as commit co-authors or trailers. Point the tool at [AGENTS.md](AGENTS.md); it summarizes these rules for agents (the project owner's permanent rules are in [CLAUDE.md](CLAUDE.md) and win if they differ). Do not add an AI tool as a commit co-author or contributor; the person who submits a change is its author.

## Documentation

Technical sources belong under `docs/` in the appropriate research, architecture, engineering, or references directory. Cite only sources actually inspected. Record title, organization, URL, revision/publication date when available, access date, and the claim the source supports. For paywalled standards, state that the full text was not inspected unless it was.

Run `python tools/check_docs.py` before opening a documentation PR. It checks internal links, anchors, source IDs, and document structure.
