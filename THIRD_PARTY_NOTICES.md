# Third-party notices

This file lists third-party software used by the repository and the licenses identified for those components. It is not the license notice for Valtoryn-authored code: project-authored material is licensed under GNU AGPL-3.0-only; see LICENSE, NOTICE, and COPYRIGHT.md. Third-party dependencies are not relicensed by the project's AGPL license and remain subject to their own terms.

The dependency and license audit is still a release task; entries below reflect the dependencies named in the repository today. Versions are pinned where the repository pins them. Review license compatibility and redistribution obligations for the exact dependency versions and distribution model before shipping a combined product.

## Python (offline tools and tests)

| Package | Version | License | Source |
|---|---|---|---|
| PyYAML | 6.0.5 (pinned in `requirements.txt`) | MIT | https://github.com/yaml/pyyaml |
| jsonschema | 4.26.0 (pinned in `requirements.txt`) | MIT | https://github.com/python-jsonschema/jsonschema |
| ruff | 0.17.8 (pinned in `requirements-ci.txt`, dev only) | MIT | https://github.com/astral-sh/ruff |

## Python (optional runtime extras)

| Package | Version constraint | License | Source |
|---|---|---|---|
| paho-mqtt | >=2.0,<3.0 (`vda-mqtt` extra) | EPL-2.0 / EDL-1.0 | https://github.com/eclipse/paho.mqtt.python |
| python-can | not pinned (SocketCAN only) | LGPL-3.0 | https://github.com/hardbyte/python-can |

## JavaScript (3D digital twin frontend, served at `/twin`)

Source in `frontend/`; the compiled build is committed in `src/valtoryn_facility/valtoryn_facility/digital_twin/` (see ADR-016). Versions and licenses are those recorded in `frontend/package-lock.json`.

Code from these packages is part of the shipped bundle:

| Package | Version | License | Source |
|---|---|---|---|
| react | 18.3.1 | MIT | https://github.com/facebook/react |
| react-dom | 18.3.1 | MIT | https://github.com/facebook/react |
| three | 0.170.0 | MIT | https://github.com/mrdoob/three.js |
| zustand | 5.1.0 | MIT | https://github.com/pmndrs/zustand |
| lucide-react | 0.468.0 | ISC | https://github.com/lucide-icons/lucide |

Build-time only, not shipped: Vite 6.4.6, `@vitejs/plugin-react` 4.7.0, TypeScript 5.9.3 (Apache-2.0), Tailwind CSS 3.4.19, PostCSS, Autoprefixer and the `@types/*` packages (MIT), plus their dependencies. Across all locked development-only packages the lockfile reports MIT (167), ISC (10), Apache-2.0 (4), BSD-3-Clause (2) and CC-BY-4.0 (1).

The committed bundle does not embed per-library license banners; this table and the lockfile are the record. Whether that satisfies the notice requirements for redistributing the bundle has not been legally reviewed.

## ROS 2 / system dependencies (Jazzy on Ubuntu 24.04)

Installed through `rosdep` and the ROS 2 distribution. These include, but are not limited to:

- ROS 2 Jazzy (`rclpy`, `std_msgs`, `geometry_msgs`, `nav_msgs`, `sensor_msgs`, `tf2_ros`, `tf2_geometry_msgs`, `launch`, `launch_ros`)
- Nav2 (navigation stack)
- Gazebo Harmonic (`ros_gz_sim`, `ros_gz_bridge`)
- `python3-yaml`, `python3-jsonschema` (system packages)

Each ROS package keeps its own license. See the `package.xml` of each package under `src/` and the upstream ROS 2 / Nav2 / Gazebo distributions for the exact license terms.

## Standards and trademarks

This project references industrial and robotics standards and platforms (VDA 5050, CiA 402, ROS 2, Gazebo, Nav2). Those names and marks belong to their respective owners. See TRADEMARKS.md.

## Note

This notice file is a best-effort summary, not a complete Software Bill of Materials. Run a dependency audit before any release.
