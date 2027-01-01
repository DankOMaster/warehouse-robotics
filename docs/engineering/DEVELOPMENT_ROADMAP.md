# Development roadmap

> **Status:** Active. Written new on 27 December 2026. It replaces the milestones 1 to 6, the earlier phases 0 to 7 and the [quality roadmap](../archive/QUALITY_ROADMAP.md).
> A plan is not evidence. What works is in the [implementation status](IMPLEMENTATION_STATUS.md).

This document describes each step of the [roadmap](../../ROADMAP.md): what is done, and how we know that it is finished. The project is in phase 1.

## How to read it

- A step has a number such as 1.3: phase 1, step 3. Steps of one phase can be done in any order unless the text says otherwise.
- **Done when** needs a test, a CI run or a recorded measurement. An opinion is not enough.
- All targets are proposals `[REC]`. A target changes only with a reason in the issue and in this document.
- FR and NFR numbers refer to the [product requirements](../architecture/PRODUCT_REQUIREMENTS.md). E3 and E4 are levels of evidence from the [validation strategy](VALIDATION_STRATEGY.md): measured on a vehicle, and measured at a site.
- Phase numbers are used in the roadmap, in issues and in documents that link here. They are not used in code, because a plan changes more often than code.

### How a phase ends

1. Every step is done, or is moved to a later phase with a written reason.
2. The implementation status and the changelog are checked against the code.
3. The maintainers record the review in the tracking issue of the phase and decide on a tagged release.

## Phase 0: Foundation

**Goal:** Find out what is needed, decide the architecture, and build a first version of every software part. **State:** done. The repository contains one software stack from order to simulated wheel. This is a first version: its known defects are the work of phase 1.

| Step | Result |
|---|---|
| 0.1 Research and requirements | Research notes R01 to R08, product requirements and a source register. |
| 0.2 Architecture and decisions | System architecture, modularity specification and the first decision records, including ROS 2 Jazzy on Ubuntu 24.04. |
| 0.3 Robot described by configuration | One file per robot. Robot model, launch files and parameters are generated from it. Three differential-drive variants exist. |
| 0.4 ROS 2 workspace | Interfaces, drive plugin, lifecycle supervision, behavior-tree nodes and bring-up. They build in CI. |
| 0.5 One robot in Gazebo | Navigation with Nav2, a simulated LiDAR and a set of test scenarios. |
| 0.6 Facility and fleet software | Facility map, dispatch, whole-route reservations, deadlock handling and charging, with a fast software simulator. |
| 0.7 Orders and connections | HTTP order API with sign-in and scopes, and a prototype VDA 5050 gateway over MQTT. |
| 0.8 Operator pages | Control room, warehouse page and 3D fleet view. |
| 0.9 Drive software on a virtual bus | CiA 402 messages, a drive daemon and a C++ client, tested only against virtual drives. |
| 0.10 Project base | CI, release workflow, license checks, contributor rules, and two audits with research notes R09 to R14 that decided the next phases. |

"Done" means implemented and exercised in software or simulation. It does not mean validated on hardware.

## Phase 1: Software that can be trusted

**Goal:** Correct what exists before the project grows. A command does what it says, wrong input is refused, and a check that could not run fails.

**Tracking issue:** [Phase 1](https://github.com/valtoryn/warehouse-robotics/issues/428)

**Starts:** Now.

**What exists today:** The most serious audit findings are fixed: one component commands the wheels in simulation, cancelled orders stay cancelled, and most checks fail when evidence is missing.

**Result:** The software can be used as the base for every later phase, and its size, speed and test coverage are measured.

| Step | Work | Done when | Needs | Issues |
|---|---|---|---|---|
| **1.1 Motion commands and safety checks in simulation** | The collision monitor's stop zone gets a real action, and the lifecycle supervisor reports the real state of each node. The hardware adapter sends a stop to its driver. One publisher per drive command is done. | A scenario shows the effect of the stop zone before and after. A stopped node is shown as stopped. | ROS 2 | [#281](https://github.com/valtoryn/warehouse-robotics/issues/281), [#282](https://github.com/valtoryn/warehouse-robotics/issues/282), [#85](https://github.com/valtoryn/warehouse-robotics/issues/85), [#586](https://github.com/valtoryn/warehouse-robotics/issues/586), [#609](https://github.com/valtoryn/warehouse-robotics/issues/609), [#610](https://github.com/valtoryn/warehouse-robotics/issues/610), [#611](https://github.com/valtoryn/warehouse-robotics/issues/611), [#612](https://github.com/valtoryn/warehouse-robotics/issues/612) |
| **1.2 Orders, stock and robot state** | Close customer orders correctly, record a short pick as short, refuse a second item with the same SKU, and use one robot limit. Correct the recovery, charging, replenishment, optimization, coordination, reservation, allocation, operations and forecast modules before the fleet uses them. The simulation must not stop without a message. Cancelling, yielding, pausing and maintenance are done. | Every order ends in a final state, and stock changes only by what was moved. Each case has a regression test. | Python | [#316](https://github.com/valtoryn/warehouse-robotics/issues/316), [#406](https://github.com/valtoryn/warehouse-robotics/issues/406), [#408](https://github.com/valtoryn/warehouse-robotics/issues/408), [#443](https://github.com/valtoryn/warehouse-robotics/issues/443), [#35](https://github.com/valtoryn/warehouse-robotics/issues/35), [#471](https://github.com/valtoryn/warehouse-robotics/issues/471), [#472](https://github.com/valtoryn/warehouse-robotics/issues/472), [#475](https://github.com/valtoryn/warehouse-robotics/issues/475), [#504](https://github.com/valtoryn/warehouse-robotics/issues/504), [#505](https://github.com/valtoryn/warehouse-robotics/issues/505), [#507](https://github.com/valtoryn/warehouse-robotics/issues/507), [#514](https://github.com/valtoryn/warehouse-robotics/issues/514), [#517](https://github.com/valtoryn/warehouse-robotics/issues/517), [#521](https://github.com/valtoryn/warehouse-robotics/issues/521), [#567](https://github.com/valtoryn/warehouse-robotics/issues/567), [#568](https://github.com/valtoryn/warehouse-robotics/issues/568), [#572](https://github.com/valtoryn/warehouse-robotics/issues/572), [#573](https://github.com/valtoryn/warehouse-robotics/issues/573), [#574](https://github.com/valtoryn/warehouse-robotics/issues/574), [#575](https://github.com/valtoryn/warehouse-robotics/issues/575), [#577](https://github.com/valtoryn/warehouse-robotics/issues/577), [#578](https://github.com/valtoryn/warehouse-robotics/issues/578), [#579](https://github.com/valtoryn/warehouse-robotics/issues/579), [#580](https://github.com/valtoryn/warehouse-robotics/issues/580), [#581](https://github.com/valtoryn/warehouse-robotics/issues/581), [#582](https://github.com/valtoryn/warehouse-robotics/issues/582), [#583](https://github.com/valtoryn/warehouse-robotics/issues/583), [#584](https://github.com/valtoryn/warehouse-robotics/issues/584), [#588](https://github.com/valtoryn/warehouse-robotics/issues/588), [#618](https://github.com/valtoryn/warehouse-robotics/issues/618), [#619](https://github.com/valtoryn/warehouse-robotics/issues/619), [#620](https://github.com/valtoryn/warehouse-robotics/issues/620), [#621](https://github.com/valtoryn/warehouse-robotics/issues/621), [#622](https://github.com/valtoryn/warehouse-robotics/issues/622), [#623](https://github.com/valtoryn/warehouse-robotics/issues/623), [#624](https://github.com/valtoryn/warehouse-robotics/issues/624), [#626](https://github.com/valtoryn/warehouse-robotics/issues/626), [#627](https://github.com/valtoryn/warehouse-robotics/issues/627), [#628](https://github.com/valtoryn/warehouse-robotics/issues/628) |
| **1.3 API input** | Every route refuses a wrong type, an unknown id and an impossible number with the name of the field. Integers, switches, obstacles, priorities and stock limits are partly done. | No route answers 500 to a malformed body, and each v2 route has a request test. | Python | [#352](https://github.com/valtoryn/warehouse-robotics/issues/352), [#296](https://github.com/valtoryn/warehouse-robotics/issues/296), [#297](https://github.com/valtoryn/warehouse-robotics/issues/297), [#564](https://github.com/valtoryn/warehouse-robotics/issues/564), [#403](https://github.com/valtoryn/warehouse-robotics/issues/403), [#404](https://github.com/valtoryn/warehouse-robotics/issues/404), [#43](https://github.com/valtoryn/warehouse-robotics/issues/43), [#474](https://github.com/valtoryn/warehouse-robotics/issues/474), [#569](https://github.com/valtoryn/warehouse-robotics/issues/569), [#570](https://github.com/valtoryn/warehouse-robotics/issues/570), [#571](https://github.com/valtoryn/warehouse-robotics/issues/571), [#576](https://github.com/valtoryn/warehouse-robotics/issues/576), [#616](https://github.com/valtoryn/warehouse-robotics/issues/616), [#617](https://github.com/valtoryn/warehouse-robotics/issues/617), [#625](https://github.com/valtoryn/warehouse-robotics/issues/625) |
| **1.4 API server operation** | The self-check works with TLS, two servers do not overwrite each other's files, and rate-limit data does not grow without end. The deployment files start what they describe. | A test for each case, and a long run with a stable memory size. | Python | [#51](https://github.com/valtoryn/warehouse-robotics/issues/51), [#522](https://github.com/valtoryn/warehouse-robotics/issues/522) |
| **1.5 Checks and evidence tools** | The gates for a pilot and for production fail when a file is empty, missing or unreadable. All tools explain themselves and give one clear error. Benchmarks report only what they measured. | No tool reports a pass for an empty input, and a report from our own campaign tool can pass the pilot gate. | Python | [#246](https://github.com/valtoryn/warehouse-robotics/issues/246), [#301](https://github.com/valtoryn/warehouse-robotics/issues/301), [#394](https://github.com/valtoryn/warehouse-robotics/issues/394), [#395](https://github.com/valtoryn/warehouse-robotics/issues/395), [#396](https://github.com/valtoryn/warehouse-robotics/issues/396), [#399](https://github.com/valtoryn/warehouse-robotics/issues/399), [#400](https://github.com/valtoryn/warehouse-robotics/issues/400), [#401](https://github.com/valtoryn/warehouse-robotics/issues/401), [#476](https://github.com/valtoryn/warehouse-robotics/issues/476), [#477](https://github.com/valtoryn/warehouse-robotics/issues/477), [#478](https://github.com/valtoryn/warehouse-robotics/issues/478), [#508](https://github.com/valtoryn/warehouse-robotics/issues/508), [#518](https://github.com/valtoryn/warehouse-robotics/issues/518), [#524](https://github.com/valtoryn/warehouse-robotics/issues/524), [#585](https://github.com/valtoryn/warehouse-robotics/issues/585), [#615](https://github.com/valtoryn/warehouse-robotics/issues/615) |
| **1.6 Facility maps and simulation files** | Refuse impossible values in a map, keep one copy of the worlds, correct the path that runs too close to a rack, and give clear errors for missing files. | The map check refuses every case in the issue, and only one copy of each world exists. | Python, ROS 2 | [#229](https://github.com/valtoryn/warehouse-robotics/issues/229), [#236](https://github.com/valtoryn/warehouse-robotics/issues/236) |
| **1.7 Corrections to the web pages** | Replay restarts and shows only recorded data, errors are shown, the 3D view can sign in and frees its memory, and the whole map is visible. | Each defect is checked in a browser, and the 3D view keeps a stable memory size. | Web | [#270](https://github.com/valtoryn/warehouse-robotics/issues/270), [#271](https://github.com/valtoryn/warehouse-robotics/issues/271), [#272](https://github.com/valtoryn/warehouse-robotics/issues/272), [#312](https://github.com/valtoryn/warehouse-robotics/issues/312), [#313](https://github.com/valtoryn/warehouse-robotics/issues/313), [#314](https://github.com/valtoryn/warehouse-robotics/issues/314), [#315](https://github.com/valtoryn/warehouse-robotics/issues/315), [#411](https://github.com/valtoryn/warehouse-robotics/issues/411), [#483](https://github.com/valtoryn/warehouse-robotics/issues/483), [#629](https://github.com/valtoryn/warehouse-robotics/issues/629) |
| **1.8 Types and module size** | Type checks for every module, checks for functions without annotations, and no file or function that is too large. The API, coordinator and simulation engine are already split. | No module is on the ignore list, and no Python file has more than 600 lines `[REC]`. | Python | [#353](https://github.com/valtoryn/warehouse-robotics/issues/353), [#307](https://github.com/valtoryn/warehouse-robotics/issues/307), [#308](https://github.com/valtoryn/warehouse-robotics/issues/308), [#309](https://github.com/valtoryn/warehouse-robotics/issues/309), [#310](https://github.com/valtoryn/warehouse-robotics/issues/310), [#311](https://github.com/valtoryn/warehouse-robotics/issues/311) |
| **1.9 Tests and CI** | Tests for code that has none, a check that the web bundle matches its source, tests on Windows and macOS, and the promised Python version. | Coverage is at least 75 % `[REC]` (the floor today is 65 %), and CI tests every Python version that is promised. | Python | [#225](https://github.com/valtoryn/warehouse-robotics/issues/225), [#274](https://github.com/valtoryn/warehouse-robotics/issues/274), [#304](https://github.com/valtoryn/warehouse-robotics/issues/304), [#305](https://github.com/valtoryn/warehouse-robotics/issues/305), [#306](https://github.com/valtoryn/warehouse-robotics/issues/306), [#413](https://github.com/valtoryn/warehouse-robotics/issues/413), [#414](https://github.com/valtoryn/warehouse-robotics/issues/414), [#479](https://github.com/valtoryn/warehouse-robotics/issues/479), [#480](https://github.com/valtoryn/warehouse-robotics/issues/480), [#481](https://github.com/valtoryn/warehouse-robotics/issues/481), [#482](https://github.com/valtoryn/warehouse-robotics/issues/482) |
| **1.10 Documents, measurements and review** | Missing decision records, shorter research notes, no repeated warnings, and recorded measurements of speed, memory and coverage. A first trial of the [research tools](#research-tools) on the cited sources. The review at the end checks every step of this phase. | Measurements name the machine, command and commit. The status document agrees with the code. The review is recorded. | Writing, Python | [#226](https://github.com/valtoryn/warehouse-robotics/issues/226), [#227](https://github.com/valtoryn/warehouse-robotics/issues/227), [#228](https://github.com/valtoryn/warehouse-robotics/issues/228), [#231](https://github.com/valtoryn/warehouse-robotics/issues/231), [#232](https://github.com/valtoryn/warehouse-robotics/issues/232), [#303](https://github.com/valtoryn/warehouse-robotics/issues/303), [#527](https://github.com/valtoryn/warehouse-robotics/issues/527) |

**Limit:** No new planner, page, ROS package or simulated subsystem is added in this phase.

## Phase 2: Works with other systems

**Goal:** Another fleet controller or warehouse system can use Valtoryn without knowing its code.

**Tracking issue:** [Phase 2](https://github.com/valtoryn/warehouse-robotics/issues/347)

**Starts:** After steps 1.2 to 1.4. The corrections with an open issue can start now.

**What exists today:** A VDA 5050 gateway exists and refuses orders it cannot follow. It has only been used with our own tools. Exports for RMF and LIF exist, but no other tool has read them.

**Result:** A dated report shows an independent controller sending, updating and cancelling orders, including what failed.

| Step | Work | Done when | Needs | Issues |
|---|---|---|---|---|
| **2.1 Valid messages** | Every VDA 5050 message is checked against the 3.0.1 schemas in both directions, with correct counters and numbering. | CI validates each message type against a stored copy of the official schemas. | Python | [#322](https://github.com/valtoryn/warehouse-robotics/issues/322), [#326](https://github.com/valtoryn/warehouse-robotics/issues/326), [#257](https://github.com/valtoryn/warehouse-robotics/issues/257), [#61](https://github.com/valtoryn/warehouse-robotics/issues/61) |
| **2.2 Correct answers to orders** | Orders that cannot be done are refused with the specified error: unknown actions, a second order, wrong data. | Each refusal appears in the `errors` of the state message, with a test. | Python | [#258](https://github.com/valtoryn/warehouse-robotics/issues/258), [#323](https://github.com/valtoryn/warehouse-robotics/issues/323), [#324](https://github.com/valtoryn/warehouse-robotics/issues/324), [#57](https://github.com/valtoryn/warehouse-robotics/issues/57) |
| **2.3 Follow the ordered route** | The robot drives the nodes and edges in the order. Today the gateway plans its own way. | A test with a detour shows that the robot takes the ordered route and reports each node. | Python | [#363](https://github.com/valtoryn/warehouse-robotics/issues/363) |
| **2.4 Order updates and the released part** | An order can be extended, and the robot stops at the end of the released part. | An update extends the route. The robot never enters a node that is not released. | Python | [#329](https://github.com/valtoryn/warehouse-robotics/issues/329) |
| **2.5 Connection and identity** | A lost connection is reported for each robot, and each robot publishes its factsheet. | Cutting the connection of one robot changes only the state of that robot. | Python | [#256](https://github.com/valtoryn/warehouse-robotics/issues/256), [#327](https://github.com/valtoryn/warehouse-robotics/issues/327), [#328](https://github.com/valtoryn/warehouse-robotics/issues/328) |
| **2.6 Secure connections** | A documented setup with TLS and a certificate per client for MQTT, and rules for replacing keys (NFR-4). | A test broker refuses a client without a valid certificate, and the steps are described. | Python | none yet |
| **2.7 Description of the HTTP API** | The routes, fields, errors and scopes are in an OpenAPI file, and a version rule says what may change. | A test compares the file with the routes and their answers. | Python | [#298](https://github.com/valtoryn/warehouse-robotics/issues/298) |
| **2.8 Test with an independent controller** | Run a controller from another project, for example NVIDIA Isaac Mission Dispatch, against the gateway. | A dated report with versions, commands and every failure. | Python | [#259](https://github.com/valtoryn/warehouse-robotics/issues/259) |
| **2.9 Facility formats** | Exported maps are opened with the RMF and LIF tools, and maps from outside can be read (FR-F1). | A map survives export and import, and the differences are listed. | Python | none yet |
| **2.10 Connection to a warehouse system** | An example connector for one real or open-source warehouse system: orders in, results and stock out (FR-F7). | A test day of orders runs through the connector, with repeated and late messages. | Python, outside partner | none yet |

## Phase 3: Many robots in simulation

**Goal:** More robots do more work. The coordinator stays fast, uses the free lanes and recovers from failures.

**Tracking issue:** [Phase 3](https://github.com/valtoryn/warehouse-robotics/issues/348)

**Starts:** After step 1.2.

**What exists today:** A route is reserved as a whole, so few robots move at the same time. Runs with 6 and 12 robots finish, but slower than the target ([R11](../research/11-fleet-coordination-limits.md)).

**Result:** Ten robots finish a day of mixed orders in the software simulator, with more orders at the same time than today and no collision or deadlock.

| Step | Work | Done when | Needs | Issues |
|---|---|---|---|---|
| **3.1 Fast simulation step** | The time for one step does not grow with the number of waiting orders. | The median step is below 125 ms with 40 waiting orders and ten robots on a stated machine `[REC]`. | Python | [#260](https://github.com/valtoryn/warehouse-robotics/issues/260) |
| **3.2 Queue, priorities and batches** | Orders wait when every robot is busy. Priorities are fair, and orders are combined using real distances. | A queue limit and its rule are decided and tested. An old order cannot wait for ever. | Python | [#330](https://github.com/valtoryn/warehouse-robotics/issues/330), [#412](https://github.com/valtoryn/warehouse-robotics/issues/412) |
| **3.3 Reserved and occupied space** | Record where robots really are next to what they have reserved. | A run report shows the difference, and a robot that stands outside its reservation is reported. | Python | [#111](https://github.com/valtoryn/warehouse-robotics/issues/111), [#112](https://github.com/valtoryn/warehouse-robotics/issues/112) |
| **3.4 Map analysis** | Find dead ends and single points of failure in a map before robots use it. | `tools/check_facility.py` lists them for the maps in the repository. | Python | [#261](https://github.com/valtoryn/warehouse-robotics/issues/261) |
| **3.5 Design of a moving reservation** | Decide how a robot reserves only the next part of its route, and why this cannot deadlock. | A decision record with a worked example and an argument for safety and progress. | Python, design | [#331](https://github.com/valtoryn/warehouse-robotics/issues/331) |
| **3.6 Moving reservation** | Build it behind an option. Whole-route reservation stays the default. | All present tests pass with both rules. | Python | [#332](https://github.com/valtoryn/warehouse-robotics/issues/332) |
| **3.7 Comparison of the two rules** | The same maps, orders and random seeds with both rules. | A report shows orders per hour, waiting time and violations. The default changes only if the new rule is better and has no violation. | Python | [#333](https://github.com/valtoryn/warehouse-robotics/issues/333) |
| **3.8 Storage that does not grow** | Old orders and events move to an archive, and a change does not rewrite the whole state file. | A run with 10,000 orders has a stable step time and a bounded state file `[REC]`. | Python | [#41](https://github.com/valtoryn/warehouse-robotics/issues/41) |
| **3.9 Recovery** | A lost robot, a restart of the server and a robot in maintenance are handled without manual repair. | After a restart in the middle of a run, no order is lost or done twice, and every pause has a reason. | Python | none yet |
| **3.10 Ten-robot acceptance run** | A long run with mixed orders, charging, obstacles, stops and lost robots, based on the acceptance scenarios. | The run passes on at least two maps with several seeds, and runs in a scheduled workflow. | Python | [#116](https://github.com/valtoryn/warehouse-robotics/issues/116) |

## Phase 4: One operator interface

**Goal:** An operator can see what happens, act on it and trust what the page shows. One page replaces three.

**Tracking issue:** [Phase 4](https://github.com/valtoryn/warehouse-robotics/issues/350)

**Starts:** After step 1.7. The plan (4.1) can start now.

**What exists today:** Three pages repeat each other: `/`, `/wms` and `/twin`. Limits for text, contrast and width are in [R14](../research/14-operator-interface-and-web-security.md).

**Result:** One page at `/` covers the tasks of all three, and people who did not build it can use it.

| Step | Work | Done when | Needs | Issues |
|---|---|---|---|---|
| **4.1 Plan for one page** | List every task of the three pages, and decide which stays, where it goes and which technology is used. | The plan is agreed in the issue and recorded in ADR-017. | Web, design | [#321](https://github.com/valtoryn/warehouse-robotics/issues/321) |
| **4.2 Browser tests** | Tests that open the pages, sign in, place an order and stop a robot. | They run in CI on every pull request that changes a page. | Web | [#320](https://github.com/valtoryn/warehouse-robotics/issues/320) |
| **4.3 Sign-in, roles and headers** | One sign-in for all parts, buttons that match the rights of the user, and security headers. | A viewer cannot send a command, and the headers are tested. | Web | [#319](https://github.com/valtoryn/warehouse-robotics/issues/319) |
| **4.4 Map and fleet in one view** | Map, robots, routes and stops in one view, in 2D and 3D. | Every robot action of the old pages is available, with the same tests. | Web | none yet |
| **4.5 Orders and stock** | Orders, customer orders, inventory and refused requests with their reason. | An order can be placed, followed and cancelled without another page. | Web | none yet |
| **4.6 Alerts, faults and maintenance** | One list of what needs attention, sorted by urgency, with who confirmed it and when. | A lost robot, a stop and a low battery appear within two seconds `[REC]`. | Web, Python | none yet |
| **4.7 History and replay** | Go back in time, and see orders, positions and events of that moment. | Replay shows only recorded data and is clearly marked. | Web | none yet |
| **4.8 Readable and usable by keyboard** | Text of at least 12 px, contrast of at least 4.5:1, labels for a screen reader, and all actions by keyboard. | An automatic accessibility check reports no error on any view. | Web | [#318](https://github.com/valtoryn/warehouse-robotics/issues/318) |
| **4.9 Small screens** | All tasks work at a width of 320 px. | The browser tests run at 320, 768 and 1440 px without sideways scrolling. | Web | [#317](https://github.com/valtoryn/warehouse-robotics/issues/317) |
| **4.10 Retire the old pages** | The new page replaces the old ones after people outside the project have tried it. | At least three people `[REC]` finish a list of tasks without help. `/wms` and `/twin` lead to the new page. | Web, people to test | none yet |

## Phase 5: Autonomy in physics simulation

**Goal:** The behavior of the whole robot is tested in physics simulation, including what goes wrong, before any hardware is bought or moved.

**Tracking issue:** [Phase 5](https://github.com/valtoryn/warehouse-robotics/issues/351)

**Starts:** After step 1.1.

**What exists today:** One to three robots drive in Gazebo with Nav2 in a weekly workflow. Docking and load handling refuse to run. Only the first robot configuration has been simulated.

**Result:** A mission with driving, docking and load transfer passes many repeated runs, with and without faults, on more than one robot configuration.

| Step | Work | Done when | Needs | Issues |
|---|---|---|---|---|
| **5.1 Frames and files for several robots** | One rule for names and frames, and controller files that are generated for every robot. | Two and three robots start from the same generator without files written by hand. | ROS 2 | [#339](https://github.com/valtoryn/warehouse-robotics/issues/339), [#343](https://github.com/valtoryn/warehouse-robotics/issues/343) |
| **5.2 Motion gate for several robots** | Each robot obeys only its own safety state. | Blocking one robot stops that robot in Gazebo while the others drive on. | ROS 2 | [#341](https://github.com/valtoryn/warehouse-robotics/issues/341) |
| **5.3 Scenarios for several robots** | Scenarios start where their description says and cover meeting, crossing and queueing. | The three-robot check passes ten runs in a row `[REC]`. | ROS 2 | [#342](https://github.com/valtoryn/warehouse-robotics/issues/342) |
| **5.4 Docking** | Drive to a charger, dock and leave again. A missed dock is noticed. | Docking works in at least 95 % of 40 runs `[REC]`, and a failed run ends in a safe state. | ROS 2 | [#340](https://github.com/valtoryn/warehouse-robotics/issues/340) |
| **5.5 Localization that recovers** | The robot notices when its position is wrong and finds it again or stops. The source of the position can be exchanged (FR-A2). | A robot that is moved by hand in the simulation recovers or stops in every run. | ROS 2 | none yet |
| **5.6 Loads** | The type, mass and size of a load change the speed, footprint and safety zones (FR-A3), and a pick is confirmed by a sensor in simulation. | A robot with a load keeps a larger distance and a lower speed, and a failed pick is reported. | ROS 2 | none yet |
| **5.7 Faults on purpose** | Lose a sensor, the network, a drive or battery power during a mission (FR-S4). | Each fault in the [fault table](FAULT_REACTION_MATRIX.md) that software can cause has a scenario with the expected reaction. | ROS 2, Python | none yet |
| **5.8 Results that can be compared** | Repeated runs with recorded seeds and limits decide whether a change is better (FR-S3). | The workflow reports the success rate with its uncertainty and fails when it falls below a limit. | ROS 2, Python | none yet |
| **5.9 Recording and diagnosis** | Every run is recorded, and a fault saves the minutes before it (FR-D1, FR-D2). | A failed run can be replayed from the workflow's files without starting it again. | ROS 2 | none yet |
| **5.10 More robot configurations and ROS versions** | Run the configurations with two LiDARs and with the heavy deck, and try the next ROS release. | Each configuration passes the single-robot scenarios. A report says what breaks on ROS 2 Lyrical. | ROS 2 | [#273](https://github.com/valtoryn/warehouse-robotics/issues/273) |

**Limit:** Passing in simulation is never a proof of safety or of physical performance.

## Phase 6: Drives, sensors and electronics on the bench

**Goal:** First make the drive software correct on the virtual bus. Then connect real drives, sensors and the robot computer on a bench, where nothing can drive away.

**Tracking issue:** [Phase 6](https://github.com/valtoryn/warehouse-robotics/issues/349)

**Starts:** Steps 6.1 to 6.6 can start now and need no hardware. Steps 6.7 to 6.10 need parts.

**What exists today:** Software for CiA 402 drives, a CAN transport and a bench test tool exist. They have only been used with virtual drives. The drive description is a placeholder.

**Result:** Recorded measurements of one real drive, one IMU, one LiDAR and the robot computer, made with the software in this repository.

| Step | Work | Done when | Needs | Issues |
|---|---|---|---|---|
| **6.1 Bus errors** | Bus-off is noticed, error frames are not read as drive messages, and an error reset is not a fault. | Each case is a test on the virtual bus. Done in [#491](https://github.com/valtoryn/warehouse-robotics/pull/491) and [#438](https://github.com/valtoryn/warehouse-robotics/pull/438). | Python | None open |
| **6.2 Faults on the virtual bus** | The virtual bus can lose, delay and damage messages, and a virtual drive can stop answering. | The fault tests use it, and every fault has an expected reaction. | Python | [#335](https://github.com/valtoryn/warehouse-robotics/issues/335) |
| **6.3 Lost master** | The drive stops when the software that commands it stops. | Killing the daemon stops a virtual drive within the configured time. | Python | [#334](https://github.com/valtoryn/warehouse-robotics/issues/334) |
| **6.4 Controlled stop** | Wait for standstill before the drive voltage is removed. | Tested with a drive that slows down and with one that does not answer. | Python | [#268](https://github.com/valtoryn/warehouse-robotics/issues/268) |
| **6.5 Reliable client and daemon** | No waiting in the control loop, clear errors for wrong addresses, and state and fault that belong together. | The control loop keeps its time while the daemon is slow or gone. | C++, Python | [#336](https://github.com/valtoryn/warehouse-robotics/issues/336), [#68](https://github.com/valtoryn/warehouse-robotics/issues/68), [#69](https://github.com/valtoryn/warehouse-robotics/issues/69), [#613](https://github.com/valtoryn/warehouse-robotics/issues/613), [#614](https://github.com/valtoryn/warehouse-robotics/issues/614) |
| **6.6 Choice of the drive master** | Compare our own master with `ros2_canopen` using the same fault tests. | A decision record with the results of both. | C++, ROS 2 | [#338](https://github.com/valtoryn/warehouse-robotics/issues/338) |
| **6.7 Parts, limits and wiring plan** | Choose the drive, motor, battery, sensors and computer, with a budget for power, heat and bus load. The search for data sheets can use the [research tools](#research-tools). | Each part has a data sheet that was read, and the drive's real description file replaces the placeholder. | Hardware knowledge | [#89](https://github.com/valtoryn/warehouse-robotics/issues/89), [#98](https://github.com/valtoryn/warehouse-robotics/issues/98), [#100](https://github.com/valtoryn/warehouse-robotics/issues/100) |
| **6.8 One real drive** | Run the [bench steps](DRIVE_BENCH_BRINGUP_RUNBOOK.md) with a power supply, a real drive and a stop button. | A recorded run: start, speed, stop, lost bus, lost master, with the hardware named. | Hardware | [#18](https://github.com/valtoryn/warehouse-robotics/issues/18) |
| **6.9 Real IMU and LiDAR** | Drivers, mounting, time stamps and noise measurements. | Noise values from a recorded run replace the estimates in the configuration. | Hardware | [#19](https://github.com/valtoryn/warehouse-robotics/issues/19) |
| **6.10 Robot computer in the loop** | The software runs on the chosen computer against real drives and simulated surroundings (FR-S5). | The control loop meets its time limit for one hour, measured on that computer `[REC]`. | Hardware, ROS 2 | none yet |

**Limit:** The physical CAN path stays blocked by default until step 6.8 is recorded.

## Phase 7: First physical robot

**Goal:** Build the first reference robot, with a safety system that does not depend on ROS, and measure what it really does.

**Tracking issue:** [Phase 7](https://github.com/valtoryn/warehouse-robotics/issues/429)

**Starts:** After phase 5 and phase 6.

**What exists today:** Plans, templates and checking tools exist. No robot has been built, and no safety function exists.

**Result:** A measured robot in a closed area without people, with results that show where the simulation was right and wrong.

| Step | Work | Done when | Needs | Issues |
|---|---|---|---|---|
| **7.1 Risk assessment and safety concept** | Hazards, limits of use and needed protective functions, made with a qualified person. The preliminary hazard log is the starting point. | The assessment is reviewed by a qualified person who is not the author. | Safety expert | none yet |
| **7.2 Independent safety system** | Emergency stop, protective scanner, safe torque off and brake in certified hardware outside ROS. The software only reads its state. | Each function is tested on the bench with the software switched off. | Hardware, safety expert | [#20](https://github.com/valtoryn/warehouse-robotics/issues/20) |
| **7.3 Mechanical and electrical build** | Frame, wheels, wiring, fuses and mounting, with drawings and a parts list. | Another person can build the robot from the documents. | Hardware | none yet |
| **7.4 Battery and charging** | Battery with its management system, charger and interlock. | Charging and low battery are tested, and the certificates of the battery are recorded. | Hardware | none yet |
| **7.5 First movement** | Wheels lifted, then slow driving under supervision, following a written checklist. | Every point of the checklist is recorded, including what failed. | Hardware | [#97](https://github.com/valtoryn/warehouse-robotics/issues/97) |
| **7.6 Calibration** | Wheel odometry, IMU and sensor positions, measured with the tools in this repository. | The calibration is repeated and gives the same values within a stated tolerance. | Hardware, Python | none yet |
| **7.7 Navigation in the test area** | Mapping, localization and missions with the same software as in the simulation (FR-S1). | A set of missions runs without manual help. Only the hardware layer differs from the simulation. | Hardware, ROS 2 | none yet |
| **7.8 Vehicle measurements (E3)** | Position, speed, stopping distance, loads and floors, measured with an independent instrument. | At least five runs for each condition, and a report that passes the pilot gate honestly. | Hardware | [#21](https://github.com/valtoryn/warehouse-robotics/issues/21) |
| **7.9 Limits from data and a better simulation** | Measured values replace proposed limits, and the simulation is corrected with them. | Every limit names its measurement, and the difference between simulation and robot is published. | Python, hardware data | none yet |
| **7.10 Docking and load transfer** | A real charging contact and one simple load mechanism with a sensor that confirms the load. | The nodes that refuse to run today are replaced only for this mechanism, with recorded tests. | Hardware | none yet |

**Limit:** No operation near people. Measuring a robot is not a safety certification.

## Phase 8: Modular platform

**Goal:** Show that the platform is modular: a different robot is a configuration and a module, not a copy of the software.

**Tracking issue:** [Phase 8](https://github.com/valtoryn/warehouse-robotics/issues/430)

**Starts:** Steps 8.1 to 8.8 after phase 5, in simulation. Step 8.10 after phase 7.

**What exists today:** Three configurations share one software, but all have a differential drive. Module descriptions and a compatibility check exist.

**Result:** A robot with another kind of drive and a second load module run with the same core software, first in simulation and then as a real robot.

| Step | Work | Done when | Needs | Issues |
|---|---|---|---|---|
| **8.1 Find the hidden assumptions** | List every place that assumes two driven wheels, one LiDAR or one shape. | The list names each file and how it will change. | Python, C++ | [#346](https://github.com/valtoryn/warehouse-robotics/issues/346) |
| **8.2 Interface for the kind of drive** | Planning, control and simulation ask the chassis module what it can do (FR-M2). | The differential drive uses the interface, and all present tests pass unchanged. | C++, ROS 2 | none yet |
| **8.3 Second kind of drive in simulation** | A robot that can move sideways, or one that steers, as the first real test of the interface. | It passes the navigation scenarios without a change in the planner or fleet code. | ROS 2 | none yet |
| **8.4 Interface for load modules** | Mechanical, electrical and software contract for a lift, a conveyor or a tray. | Two simulated modules can be exchanged by changing the configuration. | ROS 2, mechanics | none yet |
| **8.5 Interface for sensors** | Cameras, 3D LiDARs and a second scanner can be added by configuration. | Navigation uses a new sensor without a code change. | ROS 2 | none yet |
| **8.6 Identity and compatibility at start** | The robot compares the modules it finds with its configuration and does not move when they differ (FR-M5, FR-D4). | A wrong, missing or outdated module blocks motion in a test. | Python, ROS 2 | none yet |
| **8.7 Changes that affect safety** | A change to a safety-relevant value is blocked until a person records a new check (FR-D3). | Changing such a value fails a gate until the record exists. | Python | none yet |
| **8.8 Mixed fleets** | Different robots share a facility and get the work that fits them. | A run with three kinds of robots respects size, load and speed of each. | Python | none yet |
| **8.9 Guide and review for outside modules** | A template, tests and a guide for people who build a module, and a review by someone who is not the author. | A person outside the project builds a module with the guide, and the review is published. | Everyone | none yet |
| **8.10 Second physical robot** | Build one of the variants with a different drive or load module. | It repeats the measurements of step 7.8 with the same core software. | Hardware | none yet |

**Limit:** Modules that affect motion or safety are changed only when the robot is switched off.

## Phase 9: Pilot site and version 1.0

**Goal:** Use the system in one real warehouse under agreed conditions, learn from it, and publish a version with stable interfaces.

**Tracking issue:** [Phase 9](https://github.com/valtoryn/warehouse-robotics/issues/431)

**Starts:** After phases 2, 3, 4 and 7.

**What exists today:** A pilot protocol, checklists, service targets and release criteria exist as documents and checking tools. There is no site and no release yet.

**Result:** A published report of the pilot, and version 1.0 with a clear list of what it supports and what it does not.

| Step | Work | Done when | Needs | Issues |
|---|---|---|---|---|
| **9.1 Site and agreement** | Choose a site, measure floor, light, network and traffic, and agree on limits and responsibilities. | A signed agreement and a site record that the readiness check accepts. | Site partner | none yet |
| **9.2 Safety case** | A qualified outside party assesses the robot, the site and the way of working. | The assessment is finished and linked. Open points block the pilot. | Safety expert | none yet |
| **9.3 Installation and updates** | Install, update and go back to the last version, for server and robots. | An update and a rollback are done on a test system without losing orders. | Python, operations | none yet |
| **9.4 Availability and backup** | Database, backup, restore and a second server, after a decision record. | The server is stopped in the middle of work, and orders continue within the agreed time. | Python | none yet |
| **9.5 Security review** | Threats, keys, updates and access, checked by someone who did not write the code. | All serious findings are fixed, and the report is published after the fixes. | Security knowledge | none yet |
| **9.6 Daily operation** | Training, daily checks, incident reports and repeated calibration. | The people on site run a full day from the runbook during a rehearsal. | Site partner | none yet |
| **9.7 Pilot (E4)** | Supervised operation with a stop rule, compared with the simulation. | The planned hours are finished or stopped by the rule, and the report contains all incidents. | Site partner, hardware | [#22](https://github.com/valtoryn/warehouse-robotics/issues/22) |
| **9.8 Several robots and sites** | More than one robot in the pilot, then a second site with separate data. | Two sites run without sharing keys, robots or orders. | Site partner, hardware | none yet |
| **9.9 Stable interfaces** | Rules for changes to the API, messages, configuration and modules. | A test finds a breaking change before it is merged, and old files can be converted. | Python | none yet |
| **9.10 Version 1.0** | Release according to the [release criteria](V1_RELEASE_CRITERIA.md), with support times and known limits. | Every statement in the release notes links to its evidence. | Maintainers | none yet |

**Limit:** No statement about certification without the report of a qualified outside party.

## Work that never ends

- Supported platforms are reviewed twice a year. Jazzy, Gazebo Harmonic and Ubuntu 24.04 are supported until May 2029 ([R13](../research/13-platform-support-and-eu-dates.md)).
- Security updates, dependency updates and defects are handled at any time, in every phase.
- After each merge the maintainers update the changelog and the documents.

## Groundwork for later phases

Some documents and checking tools for phases 7 to 9 exist already: the E3 campaign and site pilot tools, service targets, the hazard log, the field operations runbook, multi-site configuration, the ecosystem program and the release criteria. They describe and check rules. They do not mean that a later phase has started, and most of their gates are closed until real data exists.

The [gap register](RESIDUAL_GAP_REGISTER.md) lists what is missing. Its entries belong to these steps:

| Gap | Step |
|---|---|
| GAP-01 | 6.8 |
| GAP-02 | 6.9 |
| GAP-03 | 7.2 |
| GAP-04 | 7.8 |
| GAP-05 | 9.7 |
| GAP-06 | 7.9 |
| GAP-07 | 2.8 |
| GAP-08 | 2.1 to 2.5 |
| GAP-09 | 3.1, 3.2 |
| GAP-10 | 3.5 to 3.7 |
| GAP-11 | 1.1 |
| GAP-12 | 1.1 |
| GAP-13 | 6.1 to 6.6 |
| GAP-14 | 5.10 |
| GAP-15 | 8.1 to 8.4 |
| GAP-16 | 1.3, 1.7, 2.7, 4.1 to 4.10 |
| GAP-17 | 2.9, 2.10 |
| GAP-18 | 9.3, 9.4, 9.5, 9.8 |
| GAP-19 | 7.1, 9.2 |
| GAP-20 | 7.4 |
| GAP-21 | 5.4, 7.10 |
| GAP-22 | 8.9 |

## Old numbers

Older pull requests, decision records, audits and log entries use earlier plans. This table translates them.

| Old name | Now |
|---|---|
| Phases 0 to 4 before 27 December 2026 (research, platform decisions, skeleton, single-robot simulation, fleet software) | Phase 0; what was left is in phases 1 to 5 |
| Phase 5, first physical robot | Phases 6 and 7 |
| Phase 6, physical validation and second variant | Steps 7.8, 7.9 and 9.7; the second configuration is part of phase 0 |
| Phase 7, modularity expansion | Phase 8 |
| Milestone 1, commands and gates | Phase 1 |
| Milestone 2, other fleet software | Phase 2 |
| Milestone 3, ten robots | Phase 3 |
| Milestone 4, one operator interface | Phase 4; corrections of the present pages are step 1.7 |
| Milestone 5, drive bench | Phase 6 |
| Milestone 6, first physical robot | Phases 6, 7 and 9 |
| Quality roadmap, steps 2.3, 2.4 and 3.4 | Step 1.10 |
| Quality roadmap, step 4.4 | Step 1.8 |
| Quality roadmap, phase 5 | Phase 4 and step 1.7 |
| Quality roadmap, step 6.2 | Step 1.6 |
| Quality roadmap, steps 6.3 and 6.4 | Step 1.9 |
| Quality roadmap, phase 7 | Step 1.10; the browser measurement is repeated in phase 4 |
| Pull requests #391 to #423 with "phase 5" to "phase 9" in the branch name | Groundwork for phases 7 to 9 |

## Research tools

Planned, not in use yet: [Exa](https://exa.ai) finds sources and reports when a cited page changes. [ADR-018](../architecture/ARCHITECTURE_DECISION_RECORDS.md#adr-018--exa-for-finding-and-watching-sources) has the reasons, the limits and the open questions. The [overview](../../ROADMAP.md#research-tools) lists the products.

| Order | Work | Done when | Step |
|---|---|---|---|
| 1 | Try Search and Contents by hand on known questions: the current VDA 5050 version, and data sheets of CiA 402 drives. | The answers are compared with the sources we already have, including what was missed. | 1.10, 6.7 |
| 2 | A tool in `tools/` that takes the addresses in the [source register](../references/SOURCES.md) and lists the pages that changed since they were read. | It runs without a new package, says clearly when no key is set, and never edits a document. | 1.10 |
| 3 | Watch a short list of pages: VDA 5050, ROS 2 support dates, EU rules and advisories for our dependencies. | A change leads to a person reading the page, and then to an issue. | 2.1, 7.1, 9.5 |
| 4 | Compare parts for the bench from their data sheets. | Every value in the comparison was checked in the data sheet by a person. | 6.7 |

No step waits for this. If the service is not available, the work is done by hand, as today.

## What the project will not do

- Claim physical validation, safety certification or readiness for production without traceable evidence.
- Implement a safety-rated stop in ROS.
- Treat simulation, mock hardware or software in the loop as a replacement for physical tests.
- Change motion or safety modules while the robot runs.
- Suggest that hardware is supported before its compatibility and safety evidence has been reviewed.
