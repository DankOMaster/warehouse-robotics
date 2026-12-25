# R10 — VDA 5050 3.0.1 Conformance of the Gateway

> **Status:** Research note dated 2026-12-24, checked against commit `4077d0b`. It measures the vehicle-side gateway
> (`vda_mqtt.py`) against the published specification and schemas. It is a gap list, not a conformance claim.
> **Workstream:** R10 · **Last verified:** 2026-12-24

**Evidence legend:** **[FACT]** cited source, cited file, or a result reproduced here · **[CALC]** calculated ·
**[EST]** estimate · **[REC]** Valtoryn recommendation · **[UNRESOLVED]** not established.

## 1. Scope and method

The specification text and JSON schemas on the `main` branch are at version 3.0.1 [R10-S01, R10-S02]. The repository
targets 3.0.0. Messages were built that validate against the official 3.0.1 schemas, passed to the gateway through a fake
MQTT client, and everything the gateway published was validated against the same schemas. No third-party fleet controller
was involved. Broader VDA 5050 background is in R07.

## 2. Findings

### 2.1 What already conforms

- [FACT] The topic layout matches section 4.2, and the `ONLINE` connection message and the state document validate against
  the 3.0.1 schemas [R10-S03, R10-S04].
- [FACT] Our vendored order and state schemas differ from 3.0.1 only in `$defs` naming, a `minimum` on `headerId` and one
  example value, so moving to 3.0.1 is small.

### 2.2 Defects reproduced with valid messages

| # | Valid input or event | Specification | What the gateway does |
|---|---|---|---|
| G1 | `instantActions` message with the `actions` array | Section 7.4 names the array `actions` [R10-S01, R10-S05] | Refuses it and asks for a key named `instantActions`. Pause, resume and cancel from a conforming controller never work |
| G2 | Lost connection (last will) | `CONNECTION_BROKEN` [R10-S03] | Publishes `CONNECTIONBROKEN`, which the schema rejects |
| G3 | Order whose base is released only to the second node | A robot may drive only the released base; the horizon is a preview [R10-S01] | Drives to the last node of the *horizon* and reports the order complete |
| G4 | Order update (same `orderId`, next `orderUpdateId`) | Updates extend the base from the last released node | Rejected as a reused idempotency key |
| G5 | Order with a `pick` action | Unsupported actions must be refused with `INVALID_ORDER_ACTION` | Accepted; the action is dropped and never appears in `actionStates` |
| G6 | Order with a single node | Valid under the schema [R10-S06] | Rejected: at least two nodes required |
| G7 | Second order while one is active | Refuse with `OTHER_ORDER_ACTIVE` | Queued silently |
| G8 | Any refused order or unknown cancel | Report in `state.errors` with a predefined type, for example `NO_ORDER_TO_CANCEL` | `errors` stays empty; the reason goes only to a local callback |

**Update, 25 December 2026:** G3 is closed by refusal. The gateway no longer accepts an order that is not fully released.
G6 is closed ([#358](https://github.com/valtoryn/warehouse-robotics/pull/358)): a single-node order is accepted when the robot is on that node. For G5, only a single-node order
with actions is refused so far.
A further gap, found the same day: the gateway plans its own route between the first and the last node instead of following the
order ([#363](https://github.com/valtoryn/warehouse-robotics/issues/363)).

G1 to G4 stop a third-party fleet controller from working with the gateway. G3 matters most: a fleet controller uses the
release boundary to keep robots apart, and the gateway ignores it.

### 2.3 Smaller gaps

- [FACT] In reported states, nodes and edges both use a plain index as `sequenceId`. The specification numbers nodes and
  edges in one shared sequence, so nodes are even and edges odd.
- [FACT] The `factsheet` topic is mandatory and retained [R10-S01, R10-S07]. We generate factsheets as files but do not
  publish them over MQTT, and `factsheetRequest` is not supported.
- [FACT] Order topics are subscribed with QoS 1; the specification assigns QoS 0 to them and QoS 1 only to `connection`.
- [FACT] One MQTT connection carries one will message [R10-S08], so the gateway sets it only when it serves exactly one
  robot. A gateway for several robots needs one connection per robot.
- [FACT] The specification requires a state message on relevant events and at least every 30 s. We publish every second, so
  the interval is met.

### 2.4 Why the tests did not notice

[FACT] The gateway tests, the Mosquitto check and the bridge's own demo client were written with the same
`instantActions` key as the gateway. Both sides agree with each other and disagree with the specification. Only a test
against the official schema, or a second implementation, can catch this.

### 2.5 A second implementation is available

- [FACT] NVIDIA's Isaac Mission Dispatch lists VDA 5050 3.0 support in its August 2026 update and ships a mission client
  simulator [R10-S09]. It sends orders and tracks state; it does not resolve traffic conflicts.
- [FACT] The ROS-Industrial `vda5050_core` library states support for version 2.0.0 [R10-S10], and `vda-5050-lib.js` lists
  1.1, 2.0 and 2.1 [R10-S11]. Neither can test a version 3 gateway as it stands.

## 3. Recommendations for Valtoryn

1. [REC] Vendor the 3.0.1 schemas for all five implemented topics and validate every message in the tests, in both
   directions. Take test inputs from the schema, not from our own encoder.
2. [REC] Fix G1 and G2 first; each is a few lines. Accept the old key for one release with a warning.
3. [REC] Reject what is not supported (G5, G7, partly released orders) with the specified error type until it is supported.
   A clear refusal is conforming; silent acceptance is not.
4. [REC] Model an order as `(robot, orderId, orderUpdateId)` and extend the route on update. This also resolves audit
   finding PY-07, where two robots with the same `orderId` collide.
5. [REC] Add an interoperability check against one independent controller and publish the result, including failures.

## 4. Limitations of this research

The published PDF takes precedence over the Markdown [R10-S02] and was not compared. Zones, corridors and map transfer are
out of scope because the gateway does not claim them. Mission Dispatch was not run.

## 5. Unresolved questions

1. Does Mission Dispatch accept our topics and state documents as they are?
2. Should the coordinator reserve only the released base, or refuse partial releases permanently?

## 6. Sources

| ID | Title | Organization / author | URL | Published / revision date | Accessed | What it supports |
|---|---|---|---|---|---|---|
| R10-S01 | VDA 5050, Interface for the Communication between Mobile Robots and a Fleet Control, v3.0.1 | VDA / VDMA / KIT-IFL | https://raw.githubusercontent.com/VDA5050/VDA5050/main/VDA5050_EN.md | v3.0.1 (date not shown) | 2026-12-24 | Topics, order and cancel rules, error types, factsheet |
| R10-S02 | VDA5050 repository README | VDA / VDMA / KIT-IFL | https://raw.githubusercontent.com/VDA5050/VDA5050/main/README.md | n/a (not stated) | 2026-12-24 | Current version; PDF and document precedence |
| R10-S03 | connection.schema | VDA / VDMA / KIT-IFL | https://raw.githubusercontent.com/VDA5050/VDA5050/main/json_schemas/connection.schema | v3.0.1 tree | 2026-12-24 | Allowed `connectionState` values |
| R10-S04 | state.schema | VDA / VDMA / KIT-IFL | https://raw.githubusercontent.com/VDA5050/VDA5050/main/json_schemas/state.schema | v3.0.1 tree | 2026-12-24 | State document validation |
| R10-S05 | instantActions.schema | VDA / VDMA / KIT-IFL | https://raw.githubusercontent.com/VDA5050/VDA5050/main/json_schemas/instantActions.schema | v3.0.1 tree | 2026-12-24 | `actions` array |
| R10-S06 | order.schema | VDA / VDMA / KIT-IFL | https://raw.githubusercontent.com/VDA5050/VDA5050/main/json_schemas/order.schema | v3.0.1 tree | 2026-12-24 | Order validation |
| R10-S07 | factsheet.schema | VDA / VDMA / KIT-IFL | https://raw.githubusercontent.com/VDA5050/VDA5050/main/json_schemas/factsheet.schema | v3.0.1 tree | 2026-12-24 | Factsheet message exists as an MQTT topic |
| R10-S08 | MQTT Version 3.1.1 | OASIS | https://docs.oasis-open.org/mqtt/mqtt/v3.1.1/os/mqtt-v3.1.1-os.html | 2014-10-29 | 2026-12-24 | Will message belongs to a network connection |
| R10-S09 | Isaac Mission Dispatch README | NVIDIA | https://raw.githubusercontent.com/nvidia-isaac/isaac_mission_dispatch/main/README.md | update table to 2026-09 | 2026-12-24 | Version 3.0 support, simulator, scope |
| R10-S10 | vda5050_core README | ROS-Industrial | https://raw.githubusercontent.com/ros-industrial/vda5050_core/main/README.md | n/a (not stated) | 2026-12-24 | Supported version 2.0.0 |
| R10-S11 | vda-5050-lib.js README | Siemens / coatyio | https://raw.githubusercontent.com/coatyio/vda-5050-lib.js/master/README.md | n/a (not stated) | 2026-12-24 | Supported versions 1.1 to 2.1 |

### Sources that could not be inspected (not cited)

- VDA 5050 release notes for 3.0.1: the releases page was not reachable from the research environment.
