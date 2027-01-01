# Project Ownership, Copyright and Maintainership

## Project identity and stewardship

- **Project:** Valtoryn Warehouse Robotics
- **Official repository:** https://github.com/valtoryn/warehouse-robotics
- **Project owner and steward:** Valtoryn
- **Copyright holders identified for the project-authored work:** Valtoryn, Ram Bhogesara, and Pandit Bhavik
- **License:** GNU Affero General Public License, Version 3 only (`AGPL-3.0-only`)

Valtoryn is the project's owner and steward. It is responsible for the official
project identity, roadmap, repository administration, release coordination,
and project-level governance.

## Project maintainers

- **Ram Bhogesara** — Project Maintainer
- **Pandit Bhavik** — Project Maintainer

The maintainers coordinate engineering work, review and triage contributions,
maintain project documentation, and help ensure that changes follow the
project's engineering, validation, security, and safety standards.

Maintainer status describes project responsibilities. It does not, by itself,
assign or transfer copyright, grant trademark rights, or make a maintainer the
author of every individual file.

### Reviewing a pull request

1. Give every pull request from outside a first review within 12 hours, or within 24 hours on a busy day. The [review times](CONTRIBUTING.md#review-times) allow 7 days for rare cases.
2. Read the change before you approve its workflow run.
3. Test it merged with the current `main`, and check that a new test fails without the change.
4. Say exactly what is missing, and use "Request changes" when something must change before the merge.
5. Check that the author disclosed AI use and confirmed the review of the change.

### After merging a pull request

1. Add a line to [CHANGELOG.md](CHANGELOG.md) if a user can notice the change. Name an outside author and link the pull request.
2. Update [IMPLEMENTATION_STATUS.md](docs/engineering/IMPLEMENTATION_STATUS.md) and the related document if behaviour or evidence changed.
3. If the change closes an audit finding, add it to the resolution log of the audit.
4. Remove closed issues from [ROADMAP.md](ROADMAP.md) and the [development roadmap](docs/engineering/DEVELOPMENT_ROADMAP.md). Give a new issue the milestone of its phase.

Several merges can share one documentation change.

### Operational review and status-doc ownership

| Artifact / cadence | Owner | Required review / trigger |
|---|---|---|
| `CHANGELOG.md`, `ROADMAP.md`, `IMPLEMENTATION_STATUS.md` | Project maintainers (Ram Bhogesara, Pandit Bhavik) | Every behavior/evidence change, regression, or claim narrowing |
| Validated-configurations & interoperability matrix | Project maintainers | Passing promoted calibration/simulation record or downgrade after incident |
| `config/safety/l0-l4-mapping.yaml`, `hazard-log.yaml`, `SAFETY_DISCLAIMER.md` | Project maintainers (technical accuracy); qualified independent assessor (for `L4` only) | Any safety-adjacent code change, hardware addition, or external assessment |
| `config/field_ops/regression-catalog.yaml` & CI checks | Project maintainers | Every `SEV-1`/`SEV-2` incident, near-miss, or resolved audit issue |
| Calibration artifacts (`check_field_ops.py --check-calibration`) | Project maintainers | Per field campaign / post-maintenance; never auto-promoted from `E0`/`E1` |
| Incident records & 5-yr / 10-yr audit retention | Site operator (capture) + maintainers (triage/archive) + safety owner (`SEV-1` clearance) | Every `SEV-1`/`SEV-2`/`SEV-3` event |

## Copyright and authorship

The project records Valtoryn, Ram Bhogesara, and Pandit Bhavik as the copyright
holders for the project-authored work, based on the ownership confirmation
provided by the project team. This attribution must not be read as a claim over
third-party dependencies, standards, specifications, external datasets,
images, or other materials owned by others.

The named copyright holders should maintain written records of their ownership
arrangement, including the identity and legal status of Valtoryn and any
agreement governing the holders' respective rights. This repository document
is an attribution notice, not a substitute for that underlying agreement.

## License and contribution policy

The project-authored work is licensed under the **GNU Affero General Public
License, Version 3 only (AGPL-3.0-only)**. The complete, unmodified license
text is in [LICENSE](LICENSE). The license is a standard open-source license;
it permits commercial use, but requires compliance with its copyleft,
corresponding-source, and network-interaction provisions.

Unless a separate written agreement says otherwise, contributions submitted
for inclusion are offered under AGPL-3.0-only. Contributors retain copyright
in their own contributions; no copyright assignment is required merely by
submitting a pull request. By submitting a contribution, a contributor
represents that they have the right to submit it under these terms and agrees
that the contribution may be distributed as part of the project under
AGPL-3.0-only.

Third-party components retain their own licenses. A dependency's license is
not changed by the project's license. See
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Historical license transition

Earlier published versions of this repository were made available under the
Apache License, Version 2.0. The project cannot revoke or withdraw permissions
already granted for those earlier copies. The current licensing policy applies
to the current repository version and future distributions authorized under
AGPL-3.0-only. See [RELICENSING.md](RELICENSING.md) for the transition details.

## Project name, logos and trademarks

The AGPL-3.0-only license grants copyright permissions; it does not grant a
general right to use Valtoryn's name, logos, or other project marks as branding
for another product or organization. Refer to [TRADEMARKS.md](TRADEMARKS.md).
Nominative use to identify the origin of the project is distinct from implying
endorsement, sponsorship, or affiliation.

## Governance changes

Changes to project ownership, copyright attribution, license policy, or
maintainer appointments should be documented by the project team and reflected
in the repository. No governance document can retroactively narrow rights
already granted to recipients under an earlier license.
