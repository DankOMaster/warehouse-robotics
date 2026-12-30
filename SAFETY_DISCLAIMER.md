# Safety Disclaimer

This repository contains software for warehouse robotics. It is an engineering prototype. It is not certified, safety-rated, or validated for operation near people or property.

## What this software is not

- It is not a safety controller.
- It is not a certified protective function.
- It does not implement emergency stop, protective stop, or safety-rated monitoring.
- Simulation, mock hardware, and software-in-the-loop tests are not physical validation.

## Physical hardware

The drive layer can talk to a real CAN bus (SocketCAN / CiA 402). Running it on physical motors can cause injury or damage. Because of that:

- The daemon refuses a `socketcan:` bus unless `--allow-unvalidated-physical-bus` is passed.
- The TCP endpoint of the drive daemon has no authentication. Do not expose it to an untrusted network.
- ROS must not command the independent safety domain. Protective functions, emergency-stop circuits, scanner safety outputs, STO, brakes, and battery management must be implemented and validated independently.
- Docking and payload pick/drop nodes are non-functional stubs that fail closed.

## Safety certification track (L0–L4)

No certified safety function exists in this repository today. All safety-adjacent software sits at **L0** (simulation/unit-test groundwork) at most, and docking/payload behavior-tree stubs (`DockRobotStub`, `PayloadPickStub`, `PayloadDropStub`) fail closed at **NONE**. **L1–L4** evidence requires independent certified hardware, physical fault-injection and stopping tests, a completed risk assessment, and external qualified conformity assessment (never self-certification). Multi-site configuration generation, software fleet-scale simulation, interoperability matrices, Config C passive deck declarations, ecosystem certification candidates/tooling, field-operations/calibration templates, and pre-`v1.0` release-criteria checks are software engineering artifacts only and do not establish physical fleet validation, live VDA 5050 interoperability, third-party certification, production deployment, or safety compliance. No third-party module may weaken fail-closed behavior, safety gates, or fault-reaction requirements. See [`docs/engineering/SAFETY_CERTIFICATION_TRACK.md`](docs/engineering/SAFETY_CERTIFICATION_TRACK.md), [`docs/engineering/ECOSYSTEM_CERTIFICATION_PROGRAM.md`](docs/engineering/ECOSYSTEM_CERTIFICATION_PROGRAM.md), [`docs/engineering/FIELD_OPERATIONS_RUNBOOK.md`](docs/engineering/FIELD_OPERATIONS_RUNBOOK.md), [`docs/engineering/RESIDUAL_GAP_REGISTER.md`](docs/engineering/RESIDUAL_GAP_REGISTER.md), [`config/safety/l0-l4-mapping.yaml`](config/safety/l0-l4-mapping.yaml), [`config/safety/hazard-log.yaml`](config/safety/hazard-log.yaml), and `tools/check_safety_track.py`.

## Your responsibility

If you run this code on physical hardware, you take full responsibility for safety. You must perform a documented risk assessment, use suitable safety-rated hardware, validate physically, and obtain any required conformity assessment under the regulations of your jurisdiction.

Do not use this repository alone to operate a robot around people or property. The software is provided "AS IS" without warranty, as stated in the GNU Affero General Public License v3.0 (see LICENSE).
