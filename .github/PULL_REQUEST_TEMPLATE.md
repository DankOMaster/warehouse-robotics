## What and why

<!-- The problem this solves and the approach you took. Link the issue or roadmap step (for example "roadmap step 3.1"). -->

## What changed

<!-- Affected packages, interfaces and configuration. Keep the change to one problem. -->

**What a user will notice** (a new option, a different answer, an input that is now refused, or "nothing"):

## Validation

<!-- Commands you ran, where you ran them, and the result. Do not write that a check passed if you did not run it. -->

```text
bash .github/scripts/python-checks.sh   ->
python tools/check_docs.py              ->
```

Environment (operating system, Python, ROS and Gazebo if used):

## Evidence level

<!-- Pick the highest level you actually reached. Simulation is never physical validation. -->

- [ ] Implemented
- [ ] Build-tested
- [ ] Simulated
- [ ] Physically validated (say how, with traceable evidence)
- [ ] Documentation only

## AI assistance

<!-- Required for contributors who are not project maintainers. Maintainers may delete this section. Disclose here, in the description; do not add AI tools as commit co-authors. -->

- [ ] I did not use an AI tool to write, change or review any part of this pull request.
- [ ] I used an AI tool. Tool and model:
  What it did (code, tests, documentation, review, other):

Every author, with or without an AI tool, confirms this personally. We cannot merge without it:

- [ ] I reviewed every line, ran the checks above myself, and can explain and defend the change.

## Checklist

- [ ] The change is focused on one problem, with tests for changed behavior (and a regression test for a fixed defect).
- [ ] Docstrings, comments and help texts match the change. I left the project documents (`docs/`, `README.md`, `CHANGELOG.md` and similar) to the maintainers, unless the issue asks for a document.
- [ ] No test or check was deleted, skipped or weakened to make it pass.
- [ ] No new dependency, or an ADR records it. Third-party material is listed in `THIRD_PARTY_NOTICES.md`.
- [ ] If `frontend/` changed, `digital_twin/` was rebuilt and committed in the same change.
- [ ] No credentials or private data, no force-push, and my branch is up to date with `main`.
- [ ] I read [CONTRIBUTING.md](../CONTRIBUTING.md), and I am responsible for everything in this pull request.

## Risks and open questions

<!-- Unresolved risks, skipped tests, hardware dependencies, evidence limits. -->
