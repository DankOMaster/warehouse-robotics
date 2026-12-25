# Roadmap

What the project is working on, in order, and where you can help. What is true about the code today is in [IMPLEMENTATION_STATUS.md](docs/engineering/IMPLEMENTATION_STATUS.md). The exit criteria for each milestone are in the [development roadmap](docs/engineering/DEVELOPMENT_ROADMAP.md).

## Where the project is

Valtoryn is a research and engineering prototype for warehouse robot fleets: order and fleet software, a software simulator, ROS 2 packages and Gazebo/Nav2 checks. It targets real hardware, but everything so far runs in simulation. Nothing is validated on a physical robot or certified for safety.

A full audit in December 2026 and six research notes ([R09](docs/research/09-ros2-integration-contracts.md) to [R14](docs/research/14-operator-interface-and-web-security.md)) decided the order below: first what can mislead or move wrongly, then what connects to other systems, then what makes the fleet larger.

## Pick something to work on

You do not need a robot. Most of the open work needs only Python and a laptop.

| You know | Start with |
|---|---|
| Python, first contribution | [Missing sku returns 404](https://github.com/valtoryn/warehouse-robotics/issues/262) · [Fractional numbers accepted](https://github.com/valtoryn/warehouse-robotics/issues/263) · [Battery inputs](https://github.com/valtoryn/warehouse-robotics/issues/264) · [Empty token file](https://github.com/valtoryn/warehouse-robotics/issues/265) |
| Algorithms and graphs | [Paused robots get new orders](https://github.com/valtoryn/warehouse-robotics/issues/278) · [Slow step when orders wait](https://github.com/valtoryn/warehouse-robotics/issues/260) · [Find dead ends in a map](https://github.com/valtoryn/warehouse-robotics/issues/261) |
| MQTT, VDA 5050, fleet software | [Last will value](https://github.com/valtoryn/warehouse-robotics/issues/256) · [instantActions format](https://github.com/valtoryn/warehouse-robotics/issues/257) · [Errors in the state message](https://github.com/valtoryn/warehouse-robotics/issues/258) · [Test with NVIDIA Mission Dispatch](https://github.com/valtoryn/warehouse-robotics/issues/259) |
| CAN bus and motor drives | [Error reset](https://github.com/valtoryn/warehouse-robotics/issues/266) · [Bus-off and error frames](https://github.com/valtoryn/warehouse-robotics/issues/267) · [Quick stop](https://github.com/valtoryn/warehouse-robotics/issues/268) |
| ROS 2 and C++ | [Report real node states](https://github.com/valtoryn/warehouse-robotics/issues/281) · [Make the collision monitor react](https://github.com/valtoryn/warehouse-robotics/issues/282) · [Validate the loop rate](https://github.com/valtoryn/warehouse-robotics/issues/269) · [Try ROS 2 Lyrical](https://github.com/valtoryn/warehouse-robotics/issues/273) · [Path too close to a rack](https://github.com/valtoryn/warehouse-robotics/issues/236) |
| Web, React, three.js | [Map cut off in /wms](https://github.com/valtoryn/warehouse-robotics/issues/270) · [Sign-in for the 3D view](https://github.com/valtoryn/warehouse-robotics/issues/271) · [3D memory growth](https://github.com/valtoryn/warehouse-robotics/issues/272) |
| Writing and design decisions | [ADR for the MQTT broker](https://github.com/valtoryn/warehouse-robotics/issues/226) · [ADR for the C++ JSON parser](https://github.com/valtoryn/warehouse-robotics/issues/227) · [ADR for the HTTP server](https://github.com/valtoryn/warehouse-robotics/issues/228) |
| Drives, sensors, a test bench | [CAN bench](https://github.com/valtoryn/warehouse-robotics/issues/18) · [IMU](https://github.com/valtoryn/warehouse-robotics/issues/19) · [Safety channel](https://github.com/valtoryn/warehouse-robotics/issues/20) |

Everything else is under [good first issue](https://github.com/valtoryn/warehouse-robotics/labels/good%20first%20issue) and [help wanted](https://github.com/valtoryn/warehouse-robotics/labels/help%20wanted). Comment on an issue before you start. Reviewing a pull request or reproducing a bug helps as much as writing code.

## Milestones

| # | Milestone | What will be true when it is done | Who |
|---|---|---|---|
| 1 | [Commands and gates can be trusted](https://github.com/valtoryn/warehouse-robotics/milestone/1) | One component commands the wheels. Cancelled orders stay cancelled. A check that could not run does not report success. These three hold since 25 December 2026; [#278](https://github.com/valtoryn/warehouse-robotics/issues/278), [#281](https://github.com/valtoryn/warehouse-robotics/issues/281) and [#282](https://github.com/valtoryn/warehouse-robotics/issues/282) are left | Open to everyone |
| 2 | [Works with other fleet software](https://github.com/valtoryn/warehouse-robotics/milestone/2) | The VDA 5050 gateway follows version 3.0.1 and has been run with an independent fleet controller | Open to everyone |
| 3 | [Ten robots in simulation](https://github.com/valtoryn/warehouse-robotics/milestone/3) | The coordinator keeps up with a queue of orders, and more robots move at the same time | Open; the reservation change needs a design first |
| 4 | [One operator interface](https://github.com/valtoryn/warehouse-robotics/milestone/4) | One page instead of three, readable, usable at 320 pixels, with sign-in | Fixes are open; the merge is led by the maintainers |
| 5 | [Ready for the drive bench](https://github.com/valtoryn/warehouse-robotics/milestone/5) | Drive software handles bus-off, a lost master and a controlled stop on the virtual bus | Open to everyone |
| 6 | [First physical robot](https://github.com/valtoryn/warehouse-robotics/milestone/6) | Measured results from a real drive, a real IMU and then a vehicle | Needs hardware |

Milestone 1 comes first. Milestones 2 to 5 can run side by side. Milestone 6 needs 5 and an independent safety channel. There are no dates, because the project is run by volunteers.

After that: a second chassis type that is not differential drive, module interfaces for payloads and sensors, and a site pilot. The architecture must not rule these out today, but nobody is building them yet.

## Always welcome

Bug fixes, tests (the coverage floor is 65 % and the target 75 %), documentation corrections, and measurements that state the command, machine and commit.

## Please ask first

Open a [discussion](https://github.com/valtoryn/warehouse-robotics/discussions) before you write code for:

- a new planner, simulated subsystem, ROS package, web page or dependency that no milestone mentions;
- splitting `tools/fleet_ros_bridge.py`, merging the web pages, or condensing the research documents, because these touch many files at once;
- a change of language or runtime. [ADR-017](docs/architecture/ARCHITECTURE_DECISION_RECORDS.md) is a proposal, not a plan.

## Getting started

Read [CONTRIBUTING.md](CONTRIBUTING.md). If you use an AI coding tool, point it at [AGENTS.md](AGENTS.md). Questions go to [SUPPORT.md](SUPPORT.md). The remaining repository clean-up steps are in the [quality roadmap](docs/engineering/QUALITY_ROADMAP.md).
