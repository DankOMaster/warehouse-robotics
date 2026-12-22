# Roadmap

This page is for people who want to contribute. It says what the project is working on now, where help is welcome, what the maintainers are handling themselves, and what is on hold. The detailed engineering plan is in [docs/engineering/QUALITY_ROADMAP.md](docs/engineering/QUALITY_ROADMAP.md) and the longer-term phases are in [docs/engineering/DEVELOPMENT_ROADMAP.md](docs/engineering/DEVELOPMENT_ROADMAP.md). What is true about the code today is in [IMPLEMENTATION_STATUS.md](docs/engineering/IMPLEMENTATION_STATUS.md).

## Where the project is

A research and engineering prototype: fleet and order software, a software simulator, ROS 2 packages and Gazebo/Nav2 checks, all tested in simulation. Nothing is validated on physical robots or certified for safety. See the [README](README.md) for the overview.

## Current focus: making the repository trustworthy

Before new features, the project is bringing claims, documentation, code structure and the web interface in line with what the evidence supports. Phases 0 and 1 (claims, names, screenshots, status documents) are done and phase 2 (documentation) is in progress; the roadmap's status table has the current state.

What this means for a contribution:

- **Welcome:** bug fixes, tests, documentation corrections, measurements, hardware validation, and the open steps listed below.
- **On hold:** new planners, UI panels, simulated subsystems, ROS packages and new dependencies. If you have an idea, open a [discussion](https://github.com/valtoryn/warehouse-robotics/discussions) before writing code.

## Where help is welcome

| What | Why it helps | How to check it |
|---|---|---|
| **Small defects and dead code** (roadmap steps 3.1 and 3.3): `tools/check_params.py` ignores the file you pass it and prints `OK` (exit 0) for the default one, even if your path does not exist; never-reached branches; packaging of a dashboard file | Each is a contained fix with a clear test | `bash .github/scripts/python-checks.sh` |
| **Tests**: the coverage gate is 65% and the target is 75% | Raises confidence for the later refactoring | Coverage report from `python-checks.sh` |
| **Verify open requirement rows**: some rows in [PRODUCT_REQUIREMENTS.md](docs/architecture/PRODUCT_REQUIREMENTS.md) are marked `[UNRESOLVED]` | Turns a guess into a checked statement with evidence | `python tools/check_docs.py` and `python -m unittest tests.test_requirements_status` |
| **Decision records** (step 3.4): the embedded MQTT broker, the C++ JSON parser and the `/api/v1/v2` modules have no ADR | Records why they exist, or whether they should | See [ARCHITECTURE_DECISION_RECORDS.md](docs/architecture/ARCHITECTURE_DECISION_RECORDS.md) for the format |
| **One copy of the worlds and maps** (step 6.2): `worlds/` and `maps/` are duplicated under `src/valtoryn_bringup/` and kept in sync by tests | Removes a source of drift | The consistency tests plus the ROS build in CI |
| **Measured baselines** (steps 7.1 and 7.2): coordinator throughput, API latency, coverage, complexity | Gives later changes numbers to be compared with | Record the command, machine and commit with every figure |
| **Hardware bring-up**: CAN bench validation of the drive daemon, IMU integration, safety-channel definition (issues #18 to #22) | The drive path has only ever run against a virtual bus | Needs a CAN adapter and a CiA 402 drive; start from [CAN_BENCH_VALIDATION.md](docs/engineering/CAN_BENCH_VALIDATION.md) |
| **Review and reproduction**: review open pull requests, reproduce reported bugs | Catches problems early | Comment with what you ran and what you saw |

Small, self-contained tasks are labelled [good first issue](https://github.com/valtoryn/warehouse-robotics/labels/good%20first%20issue); larger ones that need no hardware are [help wanted](https://github.com/valtoryn/warehouse-robotics/labels/help%20wanted). To avoid two people doing the same work, comment on the issue before you start. If you want to work on a step that has no issue yet, open one named after it (for example "Roadmap step 3.1").

## Led by the maintainers

These touch many of the same files at once, so please do not start them in parallel:

- **Splitting the large modules** (`api.py`, `coordinator.py`, `twin_engine.py`, `tools/fleet_ros_bridge.py`).
- **Consolidating the three web pages** (`/`, `/wms`, `/twin`) into one interface, and the visual redesign.
- **Condensing the research documents** (steps 2.3 and 2.4).
- **Language and runtime changes.** [ADR-017](docs/architecture/ARCHITECTURE_DECISION_RECORDS.md) is a proposal, not a plan; nothing is migrated without measurements and a decision.

If you want to help with one of these, say so in a discussion and the maintainers will tell you how to fit in.

## Longer term

Not commitments, and none of it starts before the work above: more than one chassis type, physical validation of the drive and safety paths, a site pilot, and richer fleet integration. The phases and their evidence gates are in the [development roadmap](docs/engineering/DEVELOPMENT_ROADMAP.md).

## Getting started

Read [CONTRIBUTING.md](CONTRIBUTING.md). If you use an AI coding tool, point it at [AGENTS.md](AGENTS.md). Questions go to [SUPPORT.md](SUPPORT.md).
