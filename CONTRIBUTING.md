# Contributing

Thank you for considering a contribution to Valtoryn Warehouse Robotics. Contributions are welcome through issues and pull requests. The repository is an active engineering prototype; the [implementation status](docs/engineering/IMPLEMENTATION_STATUS.md) is the current reference for what exists and what remains unvalidated.

## Ways to contribute

Bug reports, fixes, tests, reports of wrong documentation, measurements and hardware validation are all welcome. [ROADMAP.md](ROADMAP.md) lists where help is most useful right now, what the maintainers are handling themselves, and what is on hold. The project is in phase 1, which corrects what exists before anything new is added, so for anything larger than a fix that has no issue yet, start a [discussion](https://github.com/valtoryn/warehouse-robotics/discussions) or an issue before you write code. Questions go to [SUPPORT.md](SUPPORT.md).

## Report a problem

You do not need a fix to help. A report is useful when someone else can repeat it:

1. Try it on the latest `main`, and search the [issues](https://github.com/valtoryn/warehouse-robotics/issues?q=is%3Aissue), open and closed.
2. Describe one problem per issue. Give the exact command or request, what happened and what you expected. Name the file if you know it.
3. Say what would show that it is fixed, for example an answer with status 400 in place of 500.
4. If you found it by reading the code and did not run it, say so. If an AI tool found it, repeat the steps yourself before you report it.

[#402](https://github.com/valtoryn/warehouse-robotics/issues/402) is an example. Say in the issue if you want to fix it yourself. Report a suspected security problem privately, as described in [SECURITY.md](SECURITY.md).

## Your first contribution

1. Fork the repository on GitHub and clone your fork.
2. Create a branch from the latest `main`: `git switch -c fix/short-description`.
3. Install the tools (see [Local validation](#local-validation)) and make one focused change with its tests. Describe the change in the code and in the pull request; see [Documentation](#documentation) for who writes what.
4. Run `bash .github/scripts/python-checks.sh` and `python tools/check_docs.py`. They are what CI runs, so a clean local run means CI should pass.
5. Push your branch and open a pull request against `main`. The template asks for the problem, what you ran, the evidence level and the risks.
6. Wait for CI and a review; see [Review times](#review-times). For a first pull request a maintainer may need to approve the workflow run. A short, focused change is reviewed faster than a large one.

Commit messages are scoped and descriptive. You keep the copyright in your work; see the next section for the license terms.

## Choose an issue

- Take an open issue with the label [good first issue](https://github.com/valtoryn/warehouse-robotics/labels/good%20first%20issue) or [help wanted](https://github.com/valtoryn/warehouse-robotics/labels/help%20wanted). The [roadmap](ROADMAP.md#pick-something-to-work-on) sorts them by what you know.
- Look at the comments and at the linked pull requests, so that you do not repeat work that someone has started.
- Write a comment before you start. You do not have to wait for an answer or for an assignment.
- If you cannot continue, say so; that is no problem. If nothing happens for 7 days after your comment and there is no pull request, someone else may take the issue.
- An issue with the label `needs decision` is not ready for code. Your opinion in a comment helps.

## Review times

We review every pull request, normally **within 12 hours**, and within 24 hours when we are busy. A review is an approval, a question or a list of changes. When a pull request is merged depends on the result of the review and on your answers.

<sub>In rare cases the first review can take up to 7 days. If you have heard nothing by then, write a comment in the pull request.</sub>

These times are a goal of volunteers, not a guarantee. **[CALC]** By 28 December 2026, 41 pull requests from outside contributors had an answer from a maintainer: 40 within 12 hours, and one, the first, after 8 days. Counted from the opening of the pull request to the first review, comment or merge by a maintainer, with data from the GitHub API.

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

The plan has ten phases, 0 to 9, in [ROADMAP.md](ROADMAP.md), and the project is in phase 1: make the existing software correct. An open issue with the label `help wanted` or `good first issue` can be taken now, also one of a later phase. A step without an issue, and planners, UI panels, simulated subsystems, ROS packages and dependencies that no step names, need a discussion first. The [development roadmap](docs/engineering/DEVELOPMENT_ROADMAP.md) says when each step is done.

## Local validation

For documentation, configuration, facility, and Python changes you need Python 3.10 or newer. Make a virtual environment first, because current Linux distributions refuse `pip install` outside of one:

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows PowerShell: .venv\Scripts\Activate.ps1
```

Install the workspace packages once, then run the applicable checks:

```bash
pip install -r requirements-ci.txt
pip install --no-deps -e ./src/valtoryn_facility -e ./src/valtoryn_drive \
  -e ./src/valtoryn_lifecycle -e ./src/valtoryn_safety -e .
```

The editable install puts `valtoryn_tooling` (the `tools/` directory) and the library packages on the import path. The tools and tests then import by package name, without `sys.path` edits.

```bash
bash .github/scripts/python-checks.sh
```

That script is what the CI gate runs: `ruff`, the documentation, configuration, threshold, interface and facility checks, the fleet and API smoke tests, the generators and the unit-test suite. It runs every check and lists all failures at the end. A full run took about 7 minutes on a Linux machine with 4 cores. While you work, run only what you need: one test file with `python -m unittest tests.test_roadmap`, all unit tests with `python -m unittest discover -s tests -p "test_*.py"`, or the lint with `ruff check .`.

The script needs Bash. On Windows, use WSL; some tests do not pass on Windows itself yet ([#306](https://github.com/valtoryn/warehouse-robotics/issues/306)).

For ROS 2 and simulation changes, also build the workspace with `colcon build` in a sourced ROS 2 Jazzy environment and run the relevant integration tool, such as `tools/run_spike.py`, `tools/run_scenarios.py`, or `tools/run_multi_robot_check.py`. State exactly which commands ran and where. Do not say a check passed if it was not executed.

## Pull request expectations

A pull request should:

- Explain the user-visible or engineering problem and the chosen approach.
- Identify affected packages, interfaces, configuration, documentation, and compatibility assumptions.
- Include tests for changed behavior and regression coverage for fixed defects.
- Include a concise validation record with commands, environment, and results.
- Call out unresolved risks, skipped tests, hardware dependencies, and evidence limitations.
- Say in the description what a user will notice: a new option, a different answer, an input that is now refused. The maintainers use this for the project documents.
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

### Automatic reviews

Review tools such as Sourcery and Greptile may comment on your pull request. Their comments are suggestions and can be wrong: fix what is right, and answer in one line when you disagree. A maintainer decides about the merge.

The description of a pull request belongs to its author. Review tools must not change or remove what you wrote; if one does, restore your text and tell us in a comment. Text that a tool adds does not replace your own AI disclosure and confirmation.

## Documentation

### Who writes what

| Text | Written by |
|---|---|
| Docstrings, code comments, `--help` texts, error messages, test names | The author of the change, in the same pull request |
| What changed for users, and how it was checked | The author, in the pull request description |
| `README.md`, `ROADMAP.md`, `CHANGELOG.md` and the other documents at the top level; everything under `docs/` | The maintainers |

If you are not a maintainer, please leave the project documents out of your pull request. The maintainers update them after the merge, so that status claims, wording and evidence labels stay consistent, and two pull requests do not edit the same table. The changelog names you and links your pull request.

There are two exceptions:

- **An issue asks for a document**, for example an ADR, a comparison or a measurement report. Include your draft in the pull request, or post it in the issue. A maintainer may edit the text before or after the merge.
- **You add third-party material.** Then update `THIRD_PARTY_NOTICES.md` in the same pull request.

If a document is wrong or unclear, open a [documentation issue](https://github.com/valtoryn/warehouse-robotics/issues/new/choose). Quote the sentence and say what the code does instead. That is a useful contribution too.

### Rules for documents

Technical sources belong under `docs/` in the appropriate research, architecture, engineering, or references directory. Cite only sources actually inspected. Record title, organization, URL, revision/publication date when available, access date, and the claim the source supports. For paywalled standards, state that the full text was not inspected unless it was.

Run `python tools/check_docs.py` after changing a document. It checks internal links, anchors, source IDs, and document structure.
