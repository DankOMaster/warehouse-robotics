# Changelog

Changes that matter to someone who runs the software, connects to it or builds on it, newest first. The maintainers write this file. There has been no release yet, so everything is under *Unreleased*; the package version is 0.1.0.

This file starts on 22 December 2026. Earlier changes, and internal work such as module splits, are in the [work log](docs/WORK_PROGRESS.md). What works today, and with which evidence, is in the [implementation status](docs/engineering/IMPLEMENTATION_STATUS.md). Nothing listed here has been tested on a physical robot.

## Unreleased

### Changed: check these if you use the API, the gateway or the tools

- **VDA 5050 orders:** an order that is not fully released is refused. Before, the robot was driven past the released part. An order update is refused, and so is an `orderId` that another robot already uses. A repeated message is ignored. ([#280](https://github.com/valtoryn/warehouse-robotics/pull/280))
- **VDA 5050 orders with one node:** accepted when the robot is on that node, and completed at dispatch without driving. Refused when the robot is elsewhere or the node has actions. Before, every such order was refused. (osamaPY, [#358](https://github.com/valtoryn/warehouse-robotics/pull/358))
- **Whole numbers in the API:** `priority`, `quantity` and other integer fields refuse text, `true`/`false`, `null` and fractions with 400. `1.0` is still accepted. (osamaPY, [#285](https://github.com/valtoryn/warehouse-robotics/pull/285))
- **Robot ids:** a new robot id must have 1 to 64 letters, digits or `. _ : -` and start with a letter or digit. The scenario builder does not check this yet ([#368](https://github.com/valtoryn/warehouse-robotics/issues/368)). ([#356](https://github.com/valtoryn/warehouse-robotics/pull/356))
- **Inventory items:** a new item with an unknown `location_node`, a negative weight or threshold, or a text field that is blank or not text is refused with 400. Fields that are left out keep their defaults. (tsomoore, [#367](https://github.com/valtoryn/warehouse-robotics/pull/367))
- **Scenario builder:** numbers sent as text, fractions for whole numbers, `null` for a list and list entries of the wrong type are refused with 400. Before, they were converted, dropped or caused a 500. (tsomoore, [#366](https://github.com/valtoryn/warehouse-robotics/pull/366))
- **Customer orders:** an order line without a `sku` is refused with 400. Before, it silently became `SKU-102`. ([#242](https://github.com/valtoryn/warehouse-robotics/pull/242))
- **Server token:** `serve_fleet_api.py` and `fleet_ros_bridge.py` stop with an error when the token on the command line is empty. (osamaPY, [#355](https://github.com/valtoryn/warehouse-robotics/pull/355))
- **Checks without evidence:** `run_scenarios.py` fails when scenario metrics are missing or unreadable, `check_identity.py` fails when a motion module declares no identity, and `check_config.py` refuses a version range it cannot read. ([#276](https://github.com/valtoryn/warehouse-robotics/pull/276))
- **Simulated robot:** the base has two driven wheels and two passive casters, like the reference specification. ([#235](https://github.com/valtoryn/warehouse-robotics/pull/235))

### Fixed

Orders and fleet

- A cancelled order stays cancelled. Clearing tasks or cancelling a customer order used to leave it in the queue, and it was dispatched later. ([#276](https://github.com/valtoryn/warehouse-robotics/pull/276))
- A robot that is paused or on its way to a charger is no longer sent to a siding to let others pass. ([#276](https://github.com/valtoryn/warehouse-robotics/pull/276))
- The shift log keeps recording after the event buffer is full. ([#276](https://github.com/valtoryn/warehouse-robotics/pull/276))
- The simulated clock continues after a restart from a state file. Older state files still load. ([#279](https://github.com/valtoryn/warehouse-robotics/pull/279))
- Battery levels and distances that are not finite numbers in range are refused, so a battery level stays between 0 and 1. (DankOMaster, [#290](https://github.com/valtoryn/warehouse-robotics/pull/290))

HTTP API and server

- A request with a robot id, start node or SKU that is not text is refused before anything changes. Before, such a robot id could make later requests fail with 500. ([#356](https://github.com/valtoryn/warehouse-robotics/pull/356))
- A maintenance fault or service job for an unknown robot returns 404, and an id that is not text returns 400. Before, both were recorded. (tsomoore, [#364](https://github.com/valtoryn/warehouse-robotics/pull/364))
- Adding or replenishing an item without a valid `sku` returns 400. An unknown SKU still returns 404 when replenishing. (DankOMaster, [#289](https://github.com/valtoryn/warehouse-robotics/pull/289); osamaPY, [#288](https://github.com/valtoryn/warehouse-robotics/pull/288))
- An empty, missing or unreadable token file stops the server with one clear line. (osamaPY, [#355](https://github.com/valtoryn/warehouse-robotics/pull/355))

ROS 2 and simulation

- With `safety_gate:=True`, the motion gate is the only publisher of the drive command, and each robot has its own gate. Before, Nav2's collision monitor published next to it, and the extra robots had no gate. The gate is a software function, not a certified safety function. ([#277](https://github.com/valtoryn/warehouse-robotics/pull/277))
- The gate sends zero velocity when the last request is older than 0.5 s. Before, it repeated the last request without end. ([#277](https://github.com/valtoryn/warehouse-robotics/pull/277))
- The Nav2 dock is at the charger and names the right plugin. No docking run has been done yet. ([#279](https://github.com/valtoryn/warehouse-robotics/pull/279))
- The task executor refuses a `loop_rate_hz` that is zero, negative or not finite, and shuts down on every exit path. (Muzzy5150, [#283](https://github.com/valtoryn/warehouse-robotics/pull/283))

Tools

- `run_scenarios.py --runs` with a simulation that is already running resets the robot's position estimate between runs, and prints a warning when that fails. Before, the reset message was malformed and the error was hidden. Not yet run in a live simulation. ([#373](https://github.com/valtoryn/warehouse-robotics/pull/373))
- The ROS and Gazebo check launchers work from a folder whose name has spaces or shell characters, and do not run such a name as a command. ([#371](https://github.com/valtoryn/warehouse-robotics/pull/371))
- `check_params.py` uses the path it is given. (Nurik0016, [#234](https://github.com/valtoryn/warehouse-robotics/pull/234))
- `check_docs.py` checks only files that git knows, so a virtual environment in the checkout is not scanned. (omar-aloush, [#240](https://github.com/valtoryn/warehouse-robotics/pull/240))
- `check_docs.py` keeps underscores in heading anchors, as GitHub does. (Vuap12, [#253](https://github.com/valtoryn/warehouse-robotics/pull/253))
- `check_docs.py --build-sources` no longer deletes sources. ([#247](https://github.com/valtoryn/warehouse-robotics/pull/247))

### Known gaps

- The gateway does not follow the route of a VDA 5050 order. It plans its own way from the first to the last node, and reports an order that returns to its start as completed without driving ([#363](https://github.com/valtoryn/warehouse-robotics/issues/363)).
- Nothing tells the drive to stop when the drive daemon dies ([#334](https://github.com/valtoryn/warehouse-robotics/issues/334)).
- The gateway accepts VDA 5050 orders of two or more nodes with actions, but does not perform the actions ([#323](https://github.com/valtoryn/warehouse-robotics/issues/323)).
- Adding an SKU that already exists overwrites the stored item ([#291](https://github.com/valtoryn/warehouse-robotics/issues/291)).

The other open work is in the [roadmap](ROADMAP.md).
