# Roadmap

The plan of the project from the first version to a pilot in a real warehouse. It has ten phases, 0 to 9, and each phase has ten steps. **The project is in phase 1.**

This page is the overview. The [development roadmap](docs/engineering/DEVELOPMENT_ROADMAP.md) describes every step and says when it is done. What works today is in the [implementation status](docs/engineering/IMPLEMENTATION_STATUS.md).

## Where the project is

Valtoryn is a research and engineering prototype for warehouse robot fleets: order and fleet software, a software simulator, ROS 2 packages and Gazebo/Nav2 checks. It targets real hardware, but everything so far runs in simulation. Nothing is validated on a physical robot or certified for safety.

A first version of every software part exists, which was phase 0. Phase 1 makes that software correct before the project grows.

## The phases

| Phase | Result | Starts | State |
|---|---|---|---|
| [0. Foundation](#phase-0-foundation) | A first working version of every software part exists |  | Done |
| [1. Software that can be trusted](#phase-1-software-that-can-be-trusted) | What exists is correct, refuses wrong input and never reports a success it did not check | Now | **Current** |
| [2. Works with other systems](#phase-2-works-with-other-systems) | Other fleet controllers and warehouse systems can use the software through open standards | After steps 1.2 to 1.4. The corrections with an open issue can start now | Planned |
| [3. Many robots in simulation](#phase-3-many-robots-in-simulation) | Ten and more robots work at the same time without blocking each other | After step 1.2 | Planned |
| [4. One operator interface](#phase-4-one-operator-interface) | One page to run the warehouse, on a large screen or a phone | After step 1.7. The plan (4.1) can start now | Planned |
| [5. Autonomy in physics simulation](#phase-5-autonomy-in-physics-simulation) | Robots navigate, dock and handle faults in Gazebo, measured over many runs | After step 1.1 | Planned |
| [6. Drives, sensors and electronics on the bench](#phase-6-drives-sensors-and-electronics-on-the-bench) | The drive software is ready for faults, then proven with real parts on a table | Steps 6.1 to 6.6 can start now and need no hardware. Steps 6.7 to 6.10 need parts | Planned |
| [7. First physical robot](#phase-7-first-physical-robot) | One differential-drive robot drives in a closed test area and is measured | After phase 5 and phase 6 | Planned |
| [8. Modular platform](#phase-8-modular-platform) | Other chassis, sensors and load modules work without changing the core software | Steps 8.1 to 8.8 after phase 5, in simulation. Step 8.10 after phase 7 | Planned |
| [9. Pilot site and version 1.0](#phase-9-pilot-site-and-version-10) | A supervised pilot in a real warehouse, and a release that people can rely on | After phases 2, 3, 4 and 7 | Planned |

Phase 1 comes first. Phases 2 to 5 can run side by side. Phases 7 and 9 need money, hardware and qualified people from outside, so they may take long or change. There are no dates, because the project is run by volunteers.

An open issue of a later phase can be taken now if it has the label `help wanted`. Steps without an issue are not planned in detail yet.

## Pick something to work on

You do not need a robot. Most of the open work needs only Python and a laptop.

| You know | Start with |
|---|---|
| Python, first contribution | [Unknown scenario name](https://github.com/valtoryn/warehouse-robotics/issues/477) · [One robot limit](https://github.com/valtoryn/warehouse-robotics/issues/316) · [Type checks for six modules](https://github.com/valtoryn/warehouse-robotics/issues/307) · [Very long numbers in a request](https://github.com/valtoryn/warehouse-robotics/issues/564) · [Unknown names in a what-if run](https://github.com/valtoryn/warehouse-robotics/issues/504) · [Missing confirmations in a recovery](https://github.com/valtoryn/warehouse-robotics/issues/569) · [Weight limits of order batches](https://github.com/valtoryn/warehouse-robotics/issues/578) · [One stopped robot breaks a page](https://github.com/valtoryn/warehouse-robotics/issues/616) · [Failed orders in the SLA](https://github.com/valtoryn/warehouse-robotics/issues/619) |
| Python, tests and tools | [Pilot gate and an unreadable table](https://github.com/valtoryn/warehouse-robotics/issues/394) · [Test the MQTT broker](https://github.com/valtoryn/warehouse-robotics/issues/413) · [Test priority yields](https://github.com/valtoryn/warehouse-robotics/issues/414) · [v2 API route tests](https://github.com/valtoryn/warehouse-robotics/issues/297) · [Errors for a broken config file](https://github.com/valtoryn/warehouse-robotics/issues/399) · [Wrong numbers in benchmark tools](https://github.com/valtoryn/warehouse-robotics/issues/476) · [Test the VDA 5050 bridge](https://github.com/valtoryn/warehouse-robotics/issues/479) · [Windows and macOS](https://github.com/valtoryn/warehouse-robotics/issues/306) |
| Algorithms and graphs | [Slow step when orders wait](https://github.com/valtoryn/warehouse-robotics/issues/260) · [Outliers in short lists](https://github.com/valtoryn/warehouse-robotics/issues/581) · [Saving of order batches](https://github.com/valtoryn/warehouse-robotics/issues/412) · [Find dead ends in a map](https://github.com/valtoryn/warehouse-robotics/issues/261) · [Orders wait when robots are busy](https://github.com/valtoryn/warehouse-robotics/issues/330) · [Moving reservation](https://github.com/valtoryn/warehouse-robotics/issues/331) · [Averages in the forecast data](https://github.com/valtoryn/warehouse-robotics/issues/627) |
| MQTT, VDA 5050, fleet software | [Last will value](https://github.com/valtoryn/warehouse-robotics/issues/256) · [instantActions format](https://github.com/valtoryn/warehouse-robotics/issues/257) · [Message schemas](https://github.com/valtoryn/warehouse-robotics/issues/322) · [Unsupported actions](https://github.com/valtoryn/warehouse-robotics/issues/323) · [Test with NVIDIA Mission Dispatch](https://github.com/valtoryn/warehouse-robotics/issues/259) |
| CAN bus and motor drives | [Faults on the virtual bus](https://github.com/valtoryn/warehouse-robotics/issues/335) · [Master heartbeat](https://github.com/valtoryn/warehouse-robotics/issues/334) · [Controlled stop](https://github.com/valtoryn/warehouse-robotics/issues/268) · [Retries of a connection](https://github.com/valtoryn/warehouse-robotics/issues/613) |
| ROS 2 and C++ | [Report real node states](https://github.com/valtoryn/warehouse-robotics/issues/281) · [Make the collision monitor react](https://github.com/valtoryn/warehouse-robotics/issues/282) · [Deadlock scenario start](https://github.com/valtoryn/warehouse-robotics/issues/342) · [Try ROS 2 Lyrical](https://github.com/valtoryn/warehouse-robotics/issues/273) · [Path too close to a rack](https://github.com/valtoryn/warehouse-robotics/issues/236) |
| Web, React, three.js | [Map cut off in /wms](https://github.com/valtoryn/warehouse-robotics/issues/270) · [Sign-in for the 3D view](https://github.com/valtoryn/warehouse-robotics/issues/271) · [Errors in panels](https://github.com/valtoryn/warehouse-robotics/issues/314) · [Text size and labels](https://github.com/valtoryn/warehouse-robotics/issues/318) · [Narrow screens](https://github.com/valtoryn/warehouse-robotics/issues/317) · [Replenish message](https://github.com/valtoryn/warehouse-robotics/issues/411) · [Reduced motion](https://github.com/valtoryn/warehouse-robotics/issues/483) |
| Bash, Docker, CI | [Development container](https://github.com/valtoryn/warehouse-robotics/issues/481) · [Dependabot for the web page](https://github.com/valtoryn/warehouse-robotics/issues/482) · [Production profile](https://github.com/valtoryn/warehouse-robotics/issues/522) |
| Writing and design decisions | [ADR for the MQTT broker](https://github.com/valtoryn/warehouse-robotics/issues/226) · [ADR for the C++ JSON parser](https://github.com/valtoryn/warehouse-robotics/issues/227) · [ADR for the HTTP server](https://github.com/valtoryn/warehouse-robotics/issues/228) · [Differential-drive assumptions](https://github.com/valtoryn/warehouse-robotics/issues/346) |
| Drives, sensors, a test bench | [CAN bench](https://github.com/valtoryn/warehouse-robotics/issues/18) · [IMU](https://github.com/valtoryn/warehouse-robotics/issues/19) · [Safety channel](https://github.com/valtoryn/warehouse-robotics/issues/20) |

Everything else is under [good first issue](https://github.com/valtoryn/warehouse-robotics/labels/good%20first%20issue) and [help wanted](https://github.com/valtoryn/warehouse-robotics/labels/help%20wanted). Labels also show the part of the project: [api](https://github.com/valtoryn/warehouse-robotics/labels/area%3A%20api), [fleet](https://github.com/valtoryn/warehouse-robotics/labels/area%3A%20fleet), [vda5050](https://github.com/valtoryn/warehouse-robotics/labels/area%3A%20vda5050), [web](https://github.com/valtoryn/warehouse-robotics/labels/area%3A%20web), [drive](https://github.com/valtoryn/warehouse-robotics/labels/area%3A%20drive), [simulation](https://github.com/valtoryn/warehouse-robotics/labels/area%3A%20simulation), [tools](https://github.com/valtoryn/warehouse-robotics/labels/area%3A%20tools) and [hardware](https://github.com/valtoryn/warehouse-robotics/labels/area%3A%20hardware). Each phase has a [milestone](https://github.com/valtoryn/warehouse-robotics/milestones) with its issues, and a tracking issue for questions about the phase.

Comment on an issue before you start. Reviewing a pull request or reproducing a bug helps as much as writing code. If you find a problem that has no issue yet, [report it](CONTRIBUTING.md#report-a-problem).

## Phase 0: Foundation

Find out what is needed, decide the architecture, and build a first version of every software part.

1. **Research and requirements.** Research notes R01 to R08, product requirements and a source register.
2. **Architecture and decisions.** System architecture, modularity specification and the first decision records, including ROS 2 Jazzy on Ubuntu 24.04.
3. **Robot described by configuration.** One file per robot. Robot model, launch files and parameters are generated from it. Three differential-drive variants exist.
4. **ROS 2 workspace.** Interfaces, drive plugin, lifecycle supervision, behavior-tree nodes and bring-up. They build in CI.
5. **One robot in Gazebo.** Navigation with Nav2, a simulated LiDAR and a set of test scenarios.
6. **Facility and fleet software.** Facility map, dispatch, whole-route reservations, deadlock handling and charging, with a fast software simulator.
7. **Orders and connections.** HTTP order API with sign-in and scopes, and a prototype VDA 5050 gateway over MQTT.
8. **Operator pages.** Control room, warehouse page and 3D fleet view.
9. **Drive software on a virtual bus.** CiA 402 messages, a drive daemon and a C++ client, tested only against virtual drives.
10. **Project base.** CI, release workflow, license checks, contributor rules, and two audits with research notes R09 to R14 that decided the next phases.

The repository contains one software stack from order to simulated wheel. This is a first version: its known defects are the work of phase 1.

## Phase 1: Software that can be trusted

Correct what exists before the project grows. A command does what it says, wrong input is refused, and a check that could not run fails. [Details](docs/engineering/DEVELOPMENT_ROADMAP.md#phase-1-software-that-can-be-trusted) · [Issues](https://github.com/valtoryn/warehouse-robotics/milestone/1) · [Tracking issue](https://github.com/valtoryn/warehouse-robotics/issues/428)

The most serious audit findings are fixed: one component commands the wheels in simulation, cancelled orders stay cancelled, and most checks fail when evidence is missing.

| Step | What it is about | Open issues |
|---|---|---|
| 1.1 | Motion commands and safety checks in simulation | [#281](https://github.com/valtoryn/warehouse-robotics/issues/281), [#282](https://github.com/valtoryn/warehouse-robotics/issues/282), [#85](https://github.com/valtoryn/warehouse-robotics/issues/85), [#586](https://github.com/valtoryn/warehouse-robotics/issues/586), [#609](https://github.com/valtoryn/warehouse-robotics/issues/609), [#610](https://github.com/valtoryn/warehouse-robotics/issues/610), [#611](https://github.com/valtoryn/warehouse-robotics/issues/611), [#612](https://github.com/valtoryn/warehouse-robotics/issues/612) |
| 1.2 | Orders, stock and robot state | [#316](https://github.com/valtoryn/warehouse-robotics/issues/316), [#406](https://github.com/valtoryn/warehouse-robotics/issues/406), [#408](https://github.com/valtoryn/warehouse-robotics/issues/408), [#443](https://github.com/valtoryn/warehouse-robotics/issues/443), [#35](https://github.com/valtoryn/warehouse-robotics/issues/35), [#471](https://github.com/valtoryn/warehouse-robotics/issues/471), [#472](https://github.com/valtoryn/warehouse-robotics/issues/472), [#475](https://github.com/valtoryn/warehouse-robotics/issues/475), [#504](https://github.com/valtoryn/warehouse-robotics/issues/504), [#505](https://github.com/valtoryn/warehouse-robotics/issues/505), [#507](https://github.com/valtoryn/warehouse-robotics/issues/507), [#514](https://github.com/valtoryn/warehouse-robotics/issues/514), [#517](https://github.com/valtoryn/warehouse-robotics/issues/517), [#521](https://github.com/valtoryn/warehouse-robotics/issues/521), [#567](https://github.com/valtoryn/warehouse-robotics/issues/567), [#568](https://github.com/valtoryn/warehouse-robotics/issues/568), [#572](https://github.com/valtoryn/warehouse-robotics/issues/572), [#573](https://github.com/valtoryn/warehouse-robotics/issues/573), [#574](https://github.com/valtoryn/warehouse-robotics/issues/574), [#575](https://github.com/valtoryn/warehouse-robotics/issues/575), [#577](https://github.com/valtoryn/warehouse-robotics/issues/577), [#578](https://github.com/valtoryn/warehouse-robotics/issues/578), [#579](https://github.com/valtoryn/warehouse-robotics/issues/579), [#580](https://github.com/valtoryn/warehouse-robotics/issues/580), [#581](https://github.com/valtoryn/warehouse-robotics/issues/581), [#582](https://github.com/valtoryn/warehouse-robotics/issues/582), [#583](https://github.com/valtoryn/warehouse-robotics/issues/583), [#584](https://github.com/valtoryn/warehouse-robotics/issues/584), [#588](https://github.com/valtoryn/warehouse-robotics/issues/588), [#618](https://github.com/valtoryn/warehouse-robotics/issues/618), [#619](https://github.com/valtoryn/warehouse-robotics/issues/619), [#620](https://github.com/valtoryn/warehouse-robotics/issues/620), [#621](https://github.com/valtoryn/warehouse-robotics/issues/621), [#622](https://github.com/valtoryn/warehouse-robotics/issues/622), [#623](https://github.com/valtoryn/warehouse-robotics/issues/623), [#624](https://github.com/valtoryn/warehouse-robotics/issues/624), [#626](https://github.com/valtoryn/warehouse-robotics/issues/626), [#627](https://github.com/valtoryn/warehouse-robotics/issues/627), [#628](https://github.com/valtoryn/warehouse-robotics/issues/628) |
| 1.3 | API input | [#352](https://github.com/valtoryn/warehouse-robotics/issues/352), [#296](https://github.com/valtoryn/warehouse-robotics/issues/296), [#297](https://github.com/valtoryn/warehouse-robotics/issues/297), [#564](https://github.com/valtoryn/warehouse-robotics/issues/564), [#403](https://github.com/valtoryn/warehouse-robotics/issues/403), [#404](https://github.com/valtoryn/warehouse-robotics/issues/404), [#43](https://github.com/valtoryn/warehouse-robotics/issues/43), [#474](https://github.com/valtoryn/warehouse-robotics/issues/474), [#569](https://github.com/valtoryn/warehouse-robotics/issues/569), [#570](https://github.com/valtoryn/warehouse-robotics/issues/570), [#571](https://github.com/valtoryn/warehouse-robotics/issues/571), [#576](https://github.com/valtoryn/warehouse-robotics/issues/576), [#616](https://github.com/valtoryn/warehouse-robotics/issues/616), [#617](https://github.com/valtoryn/warehouse-robotics/issues/617), [#625](https://github.com/valtoryn/warehouse-robotics/issues/625) |
| 1.4 | API server operation | [#51](https://github.com/valtoryn/warehouse-robotics/issues/51), [#522](https://github.com/valtoryn/warehouse-robotics/issues/522) |
| 1.5 | Checks and evidence tools | [#246](https://github.com/valtoryn/warehouse-robotics/issues/246), [#301](https://github.com/valtoryn/warehouse-robotics/issues/301), [#394](https://github.com/valtoryn/warehouse-robotics/issues/394), [#395](https://github.com/valtoryn/warehouse-robotics/issues/395), [#396](https://github.com/valtoryn/warehouse-robotics/issues/396), [#399](https://github.com/valtoryn/warehouse-robotics/issues/399), [#400](https://github.com/valtoryn/warehouse-robotics/issues/400), [#401](https://github.com/valtoryn/warehouse-robotics/issues/401), [#476](https://github.com/valtoryn/warehouse-robotics/issues/476), [#477](https://github.com/valtoryn/warehouse-robotics/issues/477), [#478](https://github.com/valtoryn/warehouse-robotics/issues/478), [#508](https://github.com/valtoryn/warehouse-robotics/issues/508), [#518](https://github.com/valtoryn/warehouse-robotics/issues/518), [#524](https://github.com/valtoryn/warehouse-robotics/issues/524), [#585](https://github.com/valtoryn/warehouse-robotics/issues/585), [#615](https://github.com/valtoryn/warehouse-robotics/issues/615) |
| 1.6 | Facility maps and simulation files | [#229](https://github.com/valtoryn/warehouse-robotics/issues/229), [#236](https://github.com/valtoryn/warehouse-robotics/issues/236) |
| 1.7 | Corrections to the web pages | [#270](https://github.com/valtoryn/warehouse-robotics/issues/270), [#271](https://github.com/valtoryn/warehouse-robotics/issues/271), [#272](https://github.com/valtoryn/warehouse-robotics/issues/272), [#312](https://github.com/valtoryn/warehouse-robotics/issues/312), [#313](https://github.com/valtoryn/warehouse-robotics/issues/313), [#314](https://github.com/valtoryn/warehouse-robotics/issues/314), [#315](https://github.com/valtoryn/warehouse-robotics/issues/315), [#411](https://github.com/valtoryn/warehouse-robotics/issues/411), [#483](https://github.com/valtoryn/warehouse-robotics/issues/483), [#629](https://github.com/valtoryn/warehouse-robotics/issues/629) |
| 1.8 | Types and module size | [#353](https://github.com/valtoryn/warehouse-robotics/issues/353), [#307](https://github.com/valtoryn/warehouse-robotics/issues/307), [#308](https://github.com/valtoryn/warehouse-robotics/issues/308), [#309](https://github.com/valtoryn/warehouse-robotics/issues/309), [#310](https://github.com/valtoryn/warehouse-robotics/issues/310), [#311](https://github.com/valtoryn/warehouse-robotics/issues/311) |
| 1.9 | Tests and CI | [#225](https://github.com/valtoryn/warehouse-robotics/issues/225), [#274](https://github.com/valtoryn/warehouse-robotics/issues/274), [#304](https://github.com/valtoryn/warehouse-robotics/issues/304), [#305](https://github.com/valtoryn/warehouse-robotics/issues/305), [#306](https://github.com/valtoryn/warehouse-robotics/issues/306), [#413](https://github.com/valtoryn/warehouse-robotics/issues/413), [#414](https://github.com/valtoryn/warehouse-robotics/issues/414), [#479](https://github.com/valtoryn/warehouse-robotics/issues/479), [#480](https://github.com/valtoryn/warehouse-robotics/issues/480), [#481](https://github.com/valtoryn/warehouse-robotics/issues/481), [#482](https://github.com/valtoryn/warehouse-robotics/issues/482) |
| 1.10 | Documents, measurements and review | [#226](https://github.com/valtoryn/warehouse-robotics/issues/226), [#227](https://github.com/valtoryn/warehouse-robotics/issues/227), [#228](https://github.com/valtoryn/warehouse-robotics/issues/228), [#231](https://github.com/valtoryn/warehouse-robotics/issues/231), [#232](https://github.com/valtoryn/warehouse-robotics/issues/232), [#303](https://github.com/valtoryn/warehouse-robotics/issues/303), [#527](https://github.com/valtoryn/warehouse-robotics/issues/527) |

**Finished when:** The software can be used as the base for every later phase, and its size, speed and test coverage are measured.

No new planner, page, ROS package or simulated subsystem is added in this phase.

## Phase 2: Works with other systems

Another fleet controller or warehouse system can use Valtoryn without knowing its code. [Details](docs/engineering/DEVELOPMENT_ROADMAP.md#phase-2-works-with-other-systems) · [Issues](https://github.com/valtoryn/warehouse-robotics/milestone/2) · [Tracking issue](https://github.com/valtoryn/warehouse-robotics/issues/347)

| Step | What it is about | Needs |
|---|---|---|
| 2.1 | Valid messages | Python |
| 2.2 | Correct answers to orders | Python |
| 2.3 | Follow the ordered route | Python |
| 2.4 | Order updates and the released part | Python |
| 2.5 | Connection and identity | Python |
| 2.6 | Secure connections | Python |
| 2.7 | Description of the HTTP API | Python |
| 2.8 | Test with an independent controller | Python |
| 2.9 | Facility formats | Python |
| 2.10 | Connection to a warehouse system | Python, outside partner |

**Finished when:** A dated report shows an independent controller sending, updating and cancelling orders, including what failed.

## Phase 3: Many robots in simulation

More robots do more work. The coordinator stays fast, uses the free lanes and recovers from failures. [Details](docs/engineering/DEVELOPMENT_ROADMAP.md#phase-3-many-robots-in-simulation) · [Issues](https://github.com/valtoryn/warehouse-robotics/milestone/3) · [Tracking issue](https://github.com/valtoryn/warehouse-robotics/issues/348)

| Step | What it is about | Needs |
|---|---|---|
| 3.1 | Fast simulation step | Python |
| 3.2 | Queue, priorities and batches | Python |
| 3.3 | Reserved and occupied space | Python |
| 3.4 | Map analysis | Python |
| 3.5 | Design of a moving reservation | Python, design |
| 3.6 | Moving reservation | Python |
| 3.7 | Comparison of the two rules | Python |
| 3.8 | Storage that does not grow | Python |
| 3.9 | Recovery | Python |
| 3.10 | Ten-robot acceptance run | Python |

**Finished when:** Ten robots finish a day of mixed orders in the software simulator, with more orders at the same time than today and no collision or deadlock.

## Phase 4: One operator interface

An operator can see what happens, act on it and trust what the page shows. One page replaces three. [Details](docs/engineering/DEVELOPMENT_ROADMAP.md#phase-4-one-operator-interface) · [Issues](https://github.com/valtoryn/warehouse-robotics/milestone/4) · [Tracking issue](https://github.com/valtoryn/warehouse-robotics/issues/350)

| Step | What it is about | Needs |
|---|---|---|
| 4.1 | Plan for one page | Web, design |
| 4.2 | Browser tests | Web |
| 4.3 | Sign-in, roles and headers | Web |
| 4.4 | Map and fleet in one view | Web |
| 4.5 | Orders and stock | Web |
| 4.6 | Alerts, faults and maintenance | Web, Python |
| 4.7 | History and replay | Web |
| 4.8 | Readable and usable by keyboard | Web |
| 4.9 | Small screens | Web |
| 4.10 | Retire the old pages | Web, people to test |

**Finished when:** One page at `/` covers the tasks of all three, and people who did not build it can use it.

## Phase 5: Autonomy in physics simulation

The behavior of the whole robot is tested in physics simulation, including what goes wrong, before any hardware is bought or moved. [Details](docs/engineering/DEVELOPMENT_ROADMAP.md#phase-5-autonomy-in-physics-simulation) · [Issues](https://github.com/valtoryn/warehouse-robotics/milestone/5) · [Tracking issue](https://github.com/valtoryn/warehouse-robotics/issues/351)

| Step | What it is about | Needs |
|---|---|---|
| 5.1 | Frames and files for several robots | ROS 2 |
| 5.2 | Motion gate for several robots | ROS 2 |
| 5.3 | Scenarios for several robots | ROS 2 |
| 5.4 | Docking | ROS 2 |
| 5.5 | Localization that recovers | ROS 2 |
| 5.6 | Loads | ROS 2 |
| 5.7 | Faults on purpose | ROS 2, Python |
| 5.8 | Results that can be compared | ROS 2, Python |
| 5.9 | Recording and diagnosis | ROS 2 |
| 5.10 | More robot configurations and ROS versions | ROS 2 |

**Finished when:** A mission with driving, docking and load transfer passes many repeated runs, with and without faults, on more than one robot configuration.

Passing in simulation is never a proof of safety or of physical performance.

## Phase 6: Drives, sensors and electronics on the bench

First make the drive software correct on the virtual bus. Then connect real drives, sensors and the robot computer on a bench, where nothing can drive away. [Details](docs/engineering/DEVELOPMENT_ROADMAP.md#phase-6-drives-sensors-and-electronics-on-the-bench) · [Issues](https://github.com/valtoryn/warehouse-robotics/milestone/6) · [Tracking issue](https://github.com/valtoryn/warehouse-robotics/issues/349)

| Step | What it is about | Needs |
|---|---|---|
| 6.1 | Bus errors | Python |
| 6.2 | Faults on the virtual bus | Python |
| 6.3 | Lost master | Python |
| 6.4 | Controlled stop | Python |
| 6.5 | Reliable client and daemon | C++, Python |
| 6.6 | Choice of the drive master | C++, ROS 2 |
| 6.7 | Parts, limits and wiring plan | Hardware knowledge |
| 6.8 | One real drive | Hardware |
| 6.9 | Real IMU and LiDAR | Hardware |
| 6.10 | Robot computer in the loop | Hardware, ROS 2 |

**Finished when:** Recorded measurements of one real drive, one IMU, one LiDAR and the robot computer, made with the software in this repository.

The physical CAN path stays blocked by default until step 6.8 is recorded.

## Phase 7: First physical robot

Build the first reference robot, with a safety system that does not depend on ROS, and measure what it really does. [Details](docs/engineering/DEVELOPMENT_ROADMAP.md#phase-7-first-physical-robot) · [Issues](https://github.com/valtoryn/warehouse-robotics/milestone/7) · [Tracking issue](https://github.com/valtoryn/warehouse-robotics/issues/429)

| Step | What it is about | Needs |
|---|---|---|
| 7.1 | Risk assessment and safety concept | Safety expert |
| 7.2 | Independent safety system | Hardware, safety expert |
| 7.3 | Mechanical and electrical build | Hardware |
| 7.4 | Battery and charging | Hardware |
| 7.5 | First movement | Hardware |
| 7.6 | Calibration | Hardware, Python |
| 7.7 | Navigation in the test area | Hardware, ROS 2 |
| 7.8 | Vehicle measurements (E3) | Hardware |
| 7.9 | Limits from data and a better simulation | Python, hardware data |
| 7.10 | Docking and load transfer | Hardware |

**Finished when:** A measured robot in a closed area without people, with results that show where the simulation was right and wrong.

No operation near people. Measuring a robot is not a safety certification.

## Phase 8: Modular platform

Show that the platform is modular: a different robot is a configuration and a module, not a copy of the software. [Details](docs/engineering/DEVELOPMENT_ROADMAP.md#phase-8-modular-platform) · [Issues](https://github.com/valtoryn/warehouse-robotics/milestone/8) · [Tracking issue](https://github.com/valtoryn/warehouse-robotics/issues/430)

| Step | What it is about | Needs |
|---|---|---|
| 8.1 | Find the hidden assumptions | Python, C++ |
| 8.2 | Interface for the kind of drive | C++, ROS 2 |
| 8.3 | Second kind of drive in simulation | ROS 2 |
| 8.4 | Interface for load modules | ROS 2, mechanics |
| 8.5 | Interface for sensors | ROS 2 |
| 8.6 | Identity and compatibility at start | Python, ROS 2 |
| 8.7 | Changes that affect safety | Python |
| 8.8 | Mixed fleets | Python |
| 8.9 | Guide and review for outside modules | Everyone |
| 8.10 | Second physical robot | Hardware |

**Finished when:** A robot with another kind of drive and a second load module run with the same core software, first in simulation and then as a real robot.

Modules that affect motion or safety are changed only when the robot is switched off.

## Phase 9: Pilot site and version 1.0

Use the system in one real warehouse under agreed conditions, learn from it, and publish a version with stable interfaces. [Details](docs/engineering/DEVELOPMENT_ROADMAP.md#phase-9-pilot-site-and-version-10) · [Issues](https://github.com/valtoryn/warehouse-robotics/milestone/9) · [Tracking issue](https://github.com/valtoryn/warehouse-robotics/issues/431)

| Step | What it is about | Needs |
|---|---|---|
| 9.1 | Site and agreement | Site partner |
| 9.2 | Safety case | Safety expert |
| 9.3 | Installation and updates | Python, operations |
| 9.4 | Availability and backup | Python |
| 9.5 | Security review | Security knowledge |
| 9.6 | Daily operation | Site partner |
| 9.7 | Pilot (E4) | Site partner, hardware |
| 9.8 | Several robots and sites | Site partner, hardware |
| 9.9 | Stable interfaces | Python |
| 9.10 | Version 1.0 | Maintainers |

**Finished when:** A published report of the pilot, and version 1.0 with a clear list of what it supports and what it does not.

No statement about certification without the report of a qualified outside party.

## Research tools

Many steps depend on information from outside: standards, papers, data sheets and security advisories. We plan to use [Exa](https://exa.ai), a web search service with an API, to find these sources and to notice when they change.

| Exa product | What we want to use it for | Steps |
|---|---|---|
| [Search](https://exa.ai/docs/search/quickstart) | Find papers, standards, data sheets and advisories | 2.1, 3.5, 6.7, 7.1, 9.5 |
| [Contents](https://exa.ai/docs/contents/quickstart) | Get the text of web pages and PDF data sheets, to compare parts | 6.7 |
| [Monitors](https://exa.ai/docs/monitors/url-monitors) | Notice when a page that we cite changes, for example a new version of VDA 5050 | 1.10, 2.1, 9.5 |
| [Snapshot](https://exa.ai/docs/search/snapshot) | See what a cited page said on an earlier date | 1.10 |
| [MCP server](https://exa.ai/docs/get-started/exa-mcp) | Search from an AI coding tool, for contributors who want to | All |

This is a plan; no tool in the repository uses Exa yet. It stays optional: you need no account to contribute, and the robot and fleet software will never depend on it. A search result is not a source until a person has read the page. The reasons and limits are in [ADR-018](docs/architecture/ARCHITECTURE_DECISION_RECORDS.md#adr-018--exa-for-finding-and-watching-sources).

## Always welcome

Bug fixes, tests (the coverage floor is 65 % and the target 75 %), reports of wrong documentation, and measurements that state the command, machine and commit.

## Please ask first

Open a [discussion](https://github.com/valtoryn/warehouse-robotics/discussions) before you write code for:

- a new planner, simulated subsystem, ROS package, web page or dependency that no step or issue names;
- a step that has no issue yet;
- splitting `tools/fleet_ros_bridge.py`, merging the web pages, or condensing the research documents, because these touch many files at once;
- a change of language or runtime. [ADR-017](docs/architecture/ARCHITECTURE_DECISION_RECORDS.md) is a proposal, not a plan.

## Getting started

Read [CONTRIBUTING.md](CONTRIBUTING.md). If you use an AI coding tool, point it at [AGENTS.md](AGENTS.md). Questions go to [SUPPORT.md](SUPPORT.md).
