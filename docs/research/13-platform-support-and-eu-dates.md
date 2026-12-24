# R13 — Platform Support Windows and EU Dates

> **Status:** Research note dated 2026-12-24. Dates are read from the publishers' pages on that day and can change. This is
> not legal advice and makes no compliance claim.
> **Workstream:** R13 · **Last verified:** 2026-12-24

**Evidence legend:** **[FACT]** cited source or file in this repository · **[CALC]** calculated · **[EST]** estimate ·
**[REC]** Valtoryn recommendation · **[UNRESOLVED]** not established.

## 1. Scope and method

Two questions: how long are our pinned platforms supported, and which EU dates should a robotics project know? Safety
standards are covered in R08 and are not repeated.

## 2. Findings

### 2.1 Support windows

| Platform | Our use | End of support | Source |
|---|---|---|---|
| ROS 2 Jazzy | Pinned distribution | May 2029 | [R13-S01] |
| ROS 2 Lyrical | Not used; current long-term release | May 2031 | [R13-S01] |
| Gazebo Harmonic | Pinned simulator | May 2029 | [R13-S02] |
| Gazebo Jetty | Not used | May 2031 | [R13-S02] |
| Ubuntu 24.04 | Base of the ROS image | 2029-05-31 | [R13-S03] |
| Python 3.10 | Our stated minimum version | October 2026, already ended | [R13-S04] |
| Python 3.12 | Version used in CI and by Jazzy on Ubuntu 24.04 | October 2028, security fixes only | [R13-S04] |
| Python 3.15 | Version in the fleet API container image | October 2031 | [R13-S04] |

- [CALC] The Jazzy, Harmonic and Ubuntu 24.04 pins all end in May 2029, about 29 months from now. Moving is not urgent.
- [FACT] `pyproject.toml` promises Python 3.10 and later, but CI runs 3.12 only. The container runs 3.15, where CI checks
  a build and a self-check, not the test suite. The minimum version we promise and the version we ship are both untested.

### 2.2 EU dates

- [FACT] The Machinery Regulation (EU) 2023/1230 replaces Directive 2006/42/EC and applies from 20 January 2027. The
  Commission expects its guide to be complete during 2027 [R13-S05].
- [FACT] The Cyber Resilience Act entered into force on 10 December 2024. Reporting duties for manufacturers apply since
  11 September 2026, the main duties from 11 December 2027 [R13-S06].
- [FACT] Under that act, free and open-source software is in scope only when supplied in the course of a commercial
  activity. Legal persons that support such software on a sustained basis can be "open-source software stewards" with
  lighter duties [R13-S07]; their reporting duties apply from 11 December 2027 [R13-S08].
- [FACT] Manufacturers must send an early warning within 24 hours of learning of an actively exploited vulnerability, and a
  full notification within 72 hours [R13-S08].
- [UNRESOLVED] Whether any of this applies to a particular person or product built on this repository is a legal question.

## 3. Recommendations for Valtoryn

1. [REC] Raise the minimum Python version to 3.12, the version we test and Jazzy uses. Record it in the changelog.
2. [REC] Run the Python tests on 3.12 and on the container's version, or pin the container to 3.12.
3. [REC] Stay on Jazzy and Harmonic. Plan a trial build on Lyrical in 2027, and decide after it.
4. [REC] Keep the habits that help any later product: the SBOM, pinned dependencies, a private vulnerability channel and a
   record of affected versions. Tell integrators that conformity of a machine is their responsibility.
5. [REC] Review this page every six months, and whenever a pinned platform changes.

## 4. Limitations of this research

The regulation texts on EUR-Lex could not be opened from the research environment, so the EU statements rest on the
European Commission's own summary pages. Months without a day are quoted as published.

## 5. Unresolved questions

1. Do our Nav2 and `ros2_control` dependencies behave the same on Lyrical?
2. Is anyone using the packages on Python 3.10 or 3.11?

## 6. Sources

| ID | Title | Organization / author | URL | Published / revision date | Accessed | What it supports |
|---|---|---|---|---|---|---|
| R13-S01 | ROS 2 Distributions (source of the Releases page) | Open Robotics | https://raw.githubusercontent.com/ros2/ros2_documentation/rolling/source/Releases.rst | n/a (branch head) | 2026-12-24 | Jazzy and Lyrical end-of-life dates |
| R13-S02 | Gazebo Releases | Open Robotics / Gazebo | https://gazebosim.org/docs/latest/releases/ | n/a (not stated) | 2026-12-24 | Harmonic and Jetty end-of-life dates |
| R13-S03 | Ubuntu release data | endoflife.date | https://endoflife.date/api/ubuntu.json | n/a (API) | 2026-12-24 | Ubuntu 24.04 support end |
| R13-S04 | Status of Python versions | Python Software Foundation | https://devguide.python.org/versions/ | n/a (not stated) | 2026-12-24 | Python version status and end of life |
| R13-S05 | Machinery | European Commission | https://single-market-economy.ec.europa.eu/sectors/mechanical-engineering/machinery_en | n/a (not stated) | 2026-12-24 | Application date, guide status |
| R13-S06 | Cyber Resilience Act | European Commission | https://digital-strategy.ec.europa.eu/en/policies/cyber-resilience-act | 2026-11-23 (last update) | 2026-12-24 | Entry into force and application dates |
| R13-S07 | Cyber Resilience Act: open source | European Commission | https://digital-strategy.ec.europa.eu/en/policies/cra-open-source | 2026-11-30 (last update) | 2026-12-24 | Commercial-activity test; steward category |
| R13-S08 | Cyber Resilience Act: reporting obligations | European Commission | https://digital-strategy.ec.europa.eu/en/policies/cra-reporting | 2026-11-23 (last update) | 2026-12-24 | Reporting deadlines; steward date |
