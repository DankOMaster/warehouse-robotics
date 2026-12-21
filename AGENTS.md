# Project notes for coding agents

## Current priority

Cleanup comes before new features. The plan, the starting measurements and the quality bar for prose, code,
interface and media are in [docs/engineering/CLEANUP_ROADMAP.md](docs/engineering/CLEANUP_ROADMAP.md). The prompts
for the audit and the language research are in [docs/engineering/AUDIT_PROMPTS.md](docs/engineering/AUDIT_PROMPTS.md).
New feature work waits for the roadmap's exit criteria unless the owner says otherwise.

## Working here

- Evidence and status rules are in [CLAUDE.md](CLAUDE.md). Follow them for every claim and every number.
- Run `bash .github/scripts/python-checks.sh` before committing. It is the same set of checks the CI gate runs.
- Write plainly: say what a thing does, use names that describe function, skip adjectives that need proof, and
  keep comments to the reason for the code.
