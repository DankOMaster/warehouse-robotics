#!/usr/bin/env python3
"""ROS 2 bridge between the Valtoryn fleet coordinator and Nav2 (Phase 4).

This node is the first real consumer/producer pair for the facility layer:

* loads ``facilities/warehouse_ref.yaml`` through ``facility_model`` and
  publishes it as ``valtoryn_interfaces/FacilityMap`` on ``/facility_map``
  (transient-local, latched for late subscribers);
* hosts a ``FleetCoordinator`` with the registered robot fleet and exposes
  ``/fleet/submit_order`` (SubmitOrder) and ``/fleet/order_status``
  (GetOrderStatus) services — the ROS transport for the order contract that
  ``OrderService`` already defines for HTTP;
* executes assigned routes by sending ``navigate_to_pose`` goals to each
  robot's namespaced Nav2 stack and reporting node arrivals back to the
  coordinator (``advance_to`` / ``complete_route`` / ``report_outcome``).

Honesty boundary: this is a *simulation* bridge. Battery drain is approximated
by route distance, outcomes are auto-confirmed on goal success (no real pick
verification exists yet), and comms-loss handling is not exercised. It makes
no claim about the HTTP order API, VDA 5050, or any physical robot.

Usage (inside the ROS environment, repo root as cwd):

  python3 tools/fleet_ros_bridge.py \
      --facility facilities/warehouse_ref.yaml \
      --robot amr_01:pick_1:/ \
      --robot amr_02:pick_2:/amr02
"""
from __future__ import annotations

import argparse
import hmac
import json
import math
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

import rclpy  # noqa: E402
from geometry_msgs.msg import Point32, PoseStamped, PoseWithCovarianceStamped  # noqa: E402
from nav2_msgs.action import NavigateToPose  # noqa: E402
from nav_msgs.msg import Odometry  # noqa: E402
from rclpy.action import ActionClient  # noqa: E402
from rclpy.executors import ExternalShutdownException  # noqa: E402
from rclpy.node import Node  # noqa: E402
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy  # noqa: E402
from std_msgs.msg import String  # noqa: E402

try:  # noqa: SIM105
    from rclpy.parameter import Parameter  # noqa: E402
except ImportError:  # offline stubbed tests without rclpy.parameter
    Parameter = None  # type: ignore[assignment]

try:
    from rosgraph_msgs.msg import Clock  # noqa: E402
except ImportError:  # offline stubbed tests without rosgraph_msgs
    Clock = None  # type: ignore[assignment]

from valtoryn_facility.auth_token import TokenError, resolve_token  # noqa: E402
from valtoryn_facility.coordinator import FleetCoordinator, OrderState  # noqa: E402
from valtoryn_facility.dispatch import Capability, OrderRequest, RobotState  # noqa: E402
from valtoryn_facility.exporters import vehicle_state  # noqa: E402
from valtoryn_facility.facility_model import load_facility  # noqa: E402
from valtoryn_facility.goal_tracker import ADVANCE, GIVE_UP, GoalTracker  # noqa: E402
from valtoryn_facility.occupancy import StallDetector  # noqa: E402

import valtoryn_interfaces.msg as iface_msgs  # noqa: E402
import valtoryn_interfaces.srv as iface_srvs  # noqa: E402

MOVE_CAPABILITIES = ("navigation.autonomous", "traffic.route_following")
GOAL_TIMEOUT = 60.0  # sim/wall seconds; corridor legs are ~10-30 s in sim
YIELD_RETRY_COOLDOWN = 15.0  # prevent immediate yield/give-up livelock


def _capabilities() -> dict[str, Capability]:
    return {
        name: Capability(
            name,
            "navigation" if name.startswith("navigation") else "traffic",
            verified=True,
            verification_ref="ci:generated/scenario_report.json (Phase 3 simulation)",
        )
        for name in MOVE_CAPABILITIES
    }


def facility_to_msg(facility, stamp) -> "iface_msgs.FacilityMap":
    msg = iface_msgs.FacilityMap()
    msg.header.stamp = stamp
    msg.header.frame_id = facility.frame
    msg.facility_map_version = str(facility.facility_map_version)
    for n in facility.nodes.values():
        node = iface_msgs.FacilityNode()
        node.id = n.id
        node.node_type = n.node_type
        node.pose.x = n.pose.x
        node.pose.y = n.pose.y
        node.pose.theta = n.pose.theta
        node.parent_map_frame = facility.frame
        msg.nodes.append(node)
    for e in facility.edges.values():
        edge = iface_msgs.FacilityEdge()
        edge.id = e.id
        edge.start_node = e.start_node
        edge.end_node = e.end_node
        edge.max_velocity = e.max_velocity if e.max_velocity is not None else 0.0
        edge.bidirectional = e.bidirectional
        edge.edge_type = e.edge_type
        msg.edges.append(edge)
    for z in facility.zones.values():
        zone = iface_msgs.FacilityZone()
        zone.id = z.id
        zone.zone_type = z.zone_type
        zone.speed_limit = z.speed_limit if z.speed_limit is not None else 0.0
        zone.active = z.active
        for px, py in z.polygon:
            zone.polygon.append(Point32(x=px, y=py))
        msg.zones.append(zone)
    for a in facility.assets.values():
        asset = iface_msgs.FacilityAsset()
        asset.id = a.id
        asset.asset_type = a.asset_type
        asset.asset_version = a.asset_version
        asset.pose.x = a.pose.x
        asset.pose.y = a.pose.y
        asset.pose.theta = a.pose.theta
        asset.parent_node = a.parent_node
        asset.available = a.available
        msg.assets.append(asset)
    return msg


class FleetBridge(Node):
    def __init__(
        self,
        facility_path: str,
        robots: list[tuple[str, str, str]],
        state_out: str | None = None,
        metrics_out: str | None = None,
        use_sim_time: bool = True,
        min_separation_threshold: float = 0.55,
    ) -> None:
        self._use_sim_time = bool(use_sim_time)
        if Parameter is not None:
            try:
                super().__init__(
                    "fleet_bridge",
                    parameter_overrides=[
                        Parameter("use_sim_time", Parameter.Type.BOOL, self._use_sim_time)
                    ],
                )
            except TypeError:
                super().__init__("fleet_bridge")
        else:
            super().__init__("fleet_bridge")
        self._state_out = Path(state_out) if state_out else None
        self._metrics_out = Path(metrics_out) if metrics_out else None
        self._min_separation_threshold = float(min_separation_threshold)
        self.facility = load_facility(facility_path)
        caps = _capabilities()
        norm_robots: list[tuple[str, str, str, float | None]] = [
            (r[0], r[1], r[2], float(r[3]) if len(r) > 3 and r[3] is not None else None)
            for r in robots
        ]
        self.coordinator = FleetCoordinator(
            self.facility,
            {
                rid: RobotState(
                    robot_id=rid,
                    capabilities=dict(caps),
                    at_node=at_node,
                    battery=0.95,
                )
                for rid, at_node, _ns, _yaw in norm_robots
            },
            avoid_occupied_nodes=True,
        )
        # robot_id -> execution state for the goal currently in flight
        self._robots = {
            rid: {
                "ns": ns,
                # goal lifecycle (generation-tagged events, timeout, retries)
                "tracker": GoalTracker(timeout=GOAL_TIMEOUT),
            }
            for rid, _at, ns, _yaw in norm_robots
        }
        # NOTE: must not be named ``_clients`` — that attribute is rclpy's
        # internal list of service Client objects on Node.
        self._goal_clients = {
            rid: ActionClient(
                self, NavigateToPose, f"{ns.rstrip('/')}/navigate_to_pose"
            )
            for rid, _at, ns, _yaw in norm_robots
        }
        self._t0 = time.monotonic()
        self._last_tick = self._t0
        self._sim_clock_s: float | None = None
        self._sim_t0: float | None = None
        self._clock_msgs = 0
        self._stalls = StallDetector()
        self._state_headers: dict[str, int] = {}
        self._deadlock_actions: list[dict] = []
        self._spawn_pose: dict[str, tuple[float, float, float]] = {}
        self._map_pose: dict[str, tuple[float, float, float]] = {}
        for rid, at_node, _ns, yaw_override in norm_robots:
            if at_node in self.facility.nodes:
                np = self.facility.nodes[at_node].pose
                syaw = np.theta if yaw_override is None else float(yaw_override)
                self._spawn_pose[rid] = (np.x, np.y, syaw)
                self._map_pose[rid] = (np.x, np.y, syaw)
        self._amcl_pose: dict[str, tuple[float, float, float]] = {}
        self._min_separation_m: float | None = None
        self._min_separation_pair: tuple[str, str] | None = None
        self._separation_samples = 0
        self._collision_detected = False

        if Clock is not None:
            self.create_subscription(
                Clock,
                "/clock",
                self._clock_cb,
                QoSProfile(depth=10, reliability=ReliabilityPolicy.BEST_EFFORT),
            )

        latched = QoSProfile(
            depth=1,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        )
        self._map_pub = self.create_publisher(
            iface_msgs.FacilityMap, "/facility_map", latched
        )
        self.create_timer(1.0, self._publish_map)
        self._publish_map()

        # Telemetry: odom -> battery drain; amcl/odom -> map pose separation;
        # vehicleState JSON -> /fleet/<id>/state
        self._odom_prev: dict[str, tuple[float, float] | None] = {
            rid: None for rid, _at, _ns, _yaw in norm_robots
        }
        self._odom_pose: dict[str, tuple[float, float, float]] = {}
        self._state_pubs = {}
        for rid, _at, ns, _yaw in norm_robots:
            prefix = ns.rstrip("/")
            odom_topic = f"{prefix}/diff_drive_controller/odom"
            # BEST_EFFORT subscriber is compatible with both reliable and
            # best-effort odom publishers.
            self.create_subscription(
                Odometry,
                odom_topic,
                lambda msg, r=rid: self._odom_cb(r, msg),
                QoSProfile(depth=10, reliability=ReliabilityPolicy.BEST_EFFORT),
            )
            amcl_topic = f"{prefix}/amcl_pose" if prefix else "/amcl_pose"
            self.create_subscription(
                PoseWithCovarianceStamped,
                amcl_topic,
                lambda msg, r=rid: self._amcl_cb(r, msg),
                latched,
            )
            # Latched like the facility map: a late-joining subscriber (e.g.
            # a VDA master or ros2 topic echo) gets the latest state at once.
            self._state_pubs[rid] = self.create_publisher(
                String, f"/fleet/{rid}/state", latched
            )
        self.create_timer(1.0, self._publish_states)

        self.create_service(
            iface_srvs.SubmitOrder, "/fleet/submit_order", self._submit_order
        )
        self.create_service(
            iface_srvs.GetOrderStatus,
            "/fleet/order_status",
            self._order_status,
        )
        self.create_timer(0.5, self._tick)
        self.get_logger().info(
            f"fleet_bridge up: {len(robots)} robots, "
            f"{len(self.facility.nodes)} nodes, "
            f"map v{self.facility.facility_map_version}"
        )

    # ---- facility map -------------------------------------------------
    def _publish_map(self) -> None:
        stamp = self.get_clock().now().to_msg()
        self._map_pub.publish(facility_to_msg(self.facility, stamp))

    # ---- order services ----------------------------------------------
    def _clock_cb(self, msg) -> None:
        clk = getattr(msg, "clock", None)
        if clk is None:
            return
        sim_s = float(clk.sec) + float(clk.nanosec) * 1e-9
        if getattr(self, "_sim_t0", None) is None:
            self._sim_t0 = sim_s
            # Never leave pre-/clock monotonic timestamps poisoning sim-time timers.
            self._last_tick = sim_s
            for st in getattr(self, "_robots", {}).values():
                tr = st.get("tracker")
                if tr is not None:
                    if tr.retry_after > sim_s + 60.0:
                        tr.retry_after = 0.0
                    if tr.current is not None and tr.current.started_at > sim_s + 60.0:
                        tr.current.started_at = sim_s
        self._sim_clock_s = sim_s
        self._clock_msgs = getattr(self, "_clock_msgs", 0) + 1

    def _clock_now(self) -> float:
        if getattr(self, "_use_sim_time", False) and getattr(self, "_sim_clock_s", None) is not None:
            return float(self._sim_clock_s)
        return time.monotonic()

    def _now(self) -> float:
        if getattr(self, "_use_sim_time", False):
            if (
                getattr(self, "_sim_clock_s", None) is not None
                and getattr(self, "_sim_t0", None) is not None
            ):
                return max(0.0, float(self._sim_clock_s) - float(self._sim_t0))
            return 0.0
        return time.monotonic() - self._t0

    def _check_auth(self, request) -> bool:
        token = getattr(self, "_auth_token", None)
        if token is None:
            return True
        return hmac.compare_digest(
            getattr(request, "auth_token", "") or "", token
        )

    def _submit_order(self, request, response):
        if not self._check_auth(request):
            response.accepted = False
            response.state = "UNAUTHORIZED"
            response.detail = "invalid or missing auth_token"
            return response
        try:
            order_request = OrderRequest(
                order_id=request.order_id,
                idempotency_key=request.idempotency_key,
                task_type=request.task_type,
                required_capabilities=tuple(request.required_capabilities),
                pickup_node=request.pickup_node,
                dropoff_node=request.dropoff_node,
                require_verified=request.require_verified,
                priority=request.priority,
            )
            order = self.coordinator.submit(order_request, t=self._now())
            self.coordinator.assign_pending(t=self._now())
            response.accepted = True
            response.state = order.state.value
            response.detail = order.rejection_detail or order.queue_detail
        except Exception as exc:  # invalid request shape etc.
            response.accepted = False
            response.state = ""
            response.detail = str(exc)
        return response

    def _order_status(self, request, response):
        if not self._check_auth(request):
            response.found = False
            response.state = "UNAUTHORIZED"
            response.detail = "invalid or missing auth_token"
            return response
        if not self.coordinator.has_order(request.order_id):
            response.found = False
            return response
        order = self.coordinator.order(request.order_id)
        response.found = True
        response.state = order.state.value
        response.robot_id = order.robot_id or ""
        response.detail = order.rejection_detail or order.queue_detail
        response.route_nodes = list(order.route_nodes)
        return response

    # ---- telemetry ----------------------------------------------------
    def _odom_cb(self, robot_id: str, msg: Odometry) -> None:
        p = msg.pose.pose.position
        prev = self._odom_prev.get(robot_id)
        if prev is not None:
            dist = math.hypot(p.x - prev[0], p.y - prev[1])
            if 0.0 < dist < 1.0:  # guard against teleports/spawn jumps
                self.coordinator.consume_distance(robot_id, dist)
        self._odom_prev[robot_id] = (p.x, p.y)
        q = msg.pose.pose.orientation
        yaw = math.atan2(
            2.0 * (q.w * q.z + q.x * q.y),
            1.0 - 2.0 * (q.y * q.y + q.z * q.z),
        )
        self._odom_pose[robot_id] = (p.x, p.y, yaw)
        if hasattr(self, "_amcl_pose") and robot_id not in self._amcl_pose:
            spawn = getattr(self, "_spawn_pose", {}).get(robot_id)
            if spawn is not None:
                sx, sy, stheta = spawn
                gx = sx + p.x * math.cos(stheta) - p.y * math.sin(stheta)
                gy = sy + p.x * math.sin(stheta) + p.y * math.cos(stheta)
                self._map_pose[robot_id] = (gx, gy, stheta + yaw)
        self._update_separation()

    def _amcl_cb(self, robot_id: str, msg) -> None:
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation
        yaw = math.atan2(
            2.0 * (q.w * q.z + q.x * q.y),
            1.0 - 2.0 * (q.y * q.y + q.z * q.z),
        )
        self._amcl_pose[robot_id] = (p.x, p.y, yaw)
        self._map_pose[robot_id] = (p.x, p.y, yaw)
        self._update_separation()

    def _update_separation(self) -> None:
        poses = getattr(self, "_map_pose", {})
        if len(poses) < 2:
            return
        ids = sorted(poses)
        for i, a in enumerate(ids):
            xa, ya, _ = poses[a]
            for b in ids[i + 1 :]:
                xb, yb, _ = poses[b]
                dist = math.hypot(xa - xb, ya - yb)
                self._separation_samples += 1
                if self._min_separation_m is None or dist < self._min_separation_m:
                    self._min_separation_m = round(dist, 4)
                    self._min_separation_pair = (a, b)
                if dist < self._min_separation_threshold:
                    self._collision_detected = True

    def _next_state_header(self, robot_id: str) -> int:
        """headerId increases by one per vehicleState message per robot."""
        value = self._state_headers.get(robot_id, 0)
        self._state_headers[robot_id] = value + 1
        return value

    def _publish_states(self) -> None:
        """Emit a VDA 5050 v3 vehicleState JSON per robot (master-facing)."""
        try:
            self._publish_states_inner()
        except Exception as exc:
            self.get_logger().error(f"vehicleState publish failed: {exc}")

    def _publish_states_inner(self) -> None:
        docs = {}
        for robot_id, state in self._robots.items():
            order = self.coordinator.active_order(robot_id)
            charge = self.coordinator.charge_tasks.get(robot_id)
            robot = self.coordinator.robots[robot_id]
            if order is not None:
                route_nodes = order.route_nodes
                route_edges = order.route_edges
                idx = self.coordinator.route_index.get(robot_id, 0)
                order_id = order.order_id
                # The coordinator reserves the WHOLE route atomically and releases
                # it to the robot at assignment (store-and-forward), so every
                # node of the active route is released in the reported state.
                released = len(route_nodes)
            elif charge is not None:
                route_nodes = charge.node_ids
                route_edges = self.coordinator.route_edges.get(robot_id, ())
                idx = self.coordinator.route_index.get(robot_id, 0)
                order_id = ""
                released = len(route_nodes)
            else:
                route_nodes = ()
                route_edges = ()
                idx = 0
                order_id = ""
                released = 0
            last_node = route_nodes[idx] if route_nodes else ""
            last_seq = idx if route_nodes else 0
            doc = vehicle_state(
                self.facility,
                robot_id=robot_id,
                order_id=order_id,
                order_update_id=0,
                node_states=[
                    (nid, seq, seq < released) for seq, nid in enumerate(route_nodes)
                ],
                edge_states=[
                    (eid, seq, seq + 1 < released)
                    for seq, eid in enumerate(route_edges)
                ],
                last_node_id=last_node,
                last_node_sequence_id=last_seq,
                position=self._odom_pose.get(robot_id),
                battery=robot.battery,
                driving=state["tracker"].busy,
                charging=charge is not None and charge.docked,
                header_id=self._next_state_header(robot_id),
                timestamp=datetime.now(timezone.utc).strftime(
                    "%Y-%m-%dT%H:%M:%S.%f"
                )[:-3] + "Z",
                serial_number=robot_id,
            )
            pub = self._state_pubs[robot_id]
            pub.publish(String(data=json.dumps(doc)))
            docs[robot_id] = doc
        if self._state_out is not None and docs:
            # Mirror the latest vehicleState docs to disk so CI/tests can
            # verify telemetry without depending on DDS discovery timing.
            try:
                self._state_out.parent.mkdir(parents=True, exist_ok=True)
                tmp = self._state_out.with_suffix(".tmp")
                tmp.write_text(json.dumps(docs), encoding="utf-8")
                tmp.replace(self._state_out)
            except OSError as exc:
                self.get_logger().warn(f"state dump failed: {exc}")
        metrics_out = getattr(self, "_metrics_out", None)
        if metrics_out is not None:
            try:
                metrics_out.parent.mkdir(parents=True, exist_ok=True)
                actions = list(getattr(self, "_deadlock_actions", ()))
                yield_count = sum(
                    1
                    for a in actions
                    if a.get("action") in ("yield_to_siding", "break_cycle_yield")
                )
                payload = {
                    "use_sim_time": bool(getattr(self, "_use_sim_time", False)),
                    "clock_msgs": int(getattr(self, "_clock_msgs", 0)),
                    "sim_time_s": round(self._now(), 3),
                    "min_separation_m": getattr(self, "_min_separation_m", None),
                    "min_separation_threshold_m": float(
                        getattr(self, "_min_separation_threshold", 0.55)
                    ),
                    "min_separation_pair": list(
                        getattr(self, "_min_separation_pair", None) or ()
                    ),
                    "separation_samples": int(getattr(self, "_separation_samples", 0)),
                    "collision_detected": bool(
                        getattr(self, "_collision_detected", False)
                    ),
                    "yield_count": yield_count,
                    "deadlock_actions": actions,
                    "coordinator_events": list(getattr(self.coordinator, "events", ())),
                }
                tmp_m = metrics_out.with_suffix(".tmp")
                tmp_m.write_text(json.dumps(payload, indent=2), encoding="utf-8")
                tmp_m.replace(metrics_out)
            except OSError as exc:
                self.get_logger().warn(f"metrics dump failed: {exc}")

    # ---- execution ----------------------------------------------------
    def _tick(self) -> None:
        now = self._clock_now()
        dt = max(0.0, now - self._last_tick)
        self._last_tick = now
        t = self._now()
        self.coordinator.tick(dt, t=t)
        for act in self.coordinator.resolve_deadlocks(t=t):
            self._deadlock_actions.append({"t": round(t, 3), **act})
            self.get_logger().info(f"deadlock_resolution: {act}")
        self._update_separation()
        for event in self._stalls.check(self.coordinator, t):
            self.coordinator.record_event(t, f"{event.kind} {event.robot_id}: {event.detail}")
            self.get_logger().warn(f"{event.kind} {event.robot_id}: {event.detail}")
        for robot_id in self._robots:
            if self.coordinator.active_order(robot_id) is None:
                self.coordinator.maybe_send_to_charge(robot_id, t=t)
        for robot_id, state in self._robots.items():
            if robot_id in self.coordinator.offline or robot_id in self.coordinator.paused:
                if robot_id in self.coordinator.paused and state["tracker"].busy:
                    self._cancel_goal(robot_id, "robot paused")
                continue
            order = self.coordinator.active_order(robot_id)
            if (
                order is not None
                or robot_id in self.coordinator.charge_tasks
                or robot_id in self.coordinator.yield_tasks
            ):
                self._drive_route(robot_id, state)
            elif state["tracker"].busy:
                # The order/charge task ended or was aborted elsewhere while a
                # goal was still in flight: stop that goal.
                self._cancel_goal(robot_id, "no active order or charge task")

    def _cancel_goal(self, robot_id: str, reason: str) -> None:
        """Abandon the in-flight goal (late events are ignored) and cancel it."""
        goal = self._robots[robot_id]["tracker"].abandon()
        if goal is None:
            return
        self.get_logger().warn(
            f"{robot_id}: cancelling goal -> {goal.target} ({reason})"
        )
        if goal.handle is not None:
            try:
                goal.handle.cancel_goal_async()
            except Exception as exc:  # noqa: BLE001
                self.get_logger().error(f"{robot_id}: goal cancel failed: {exc}")

    def _drive_route(self, robot_id: str, state: dict) -> None:
        tracker: GoalTracker = state["tracker"]
        route = self.coordinator.routes.get(robot_id)
        if route is None:
            self._cancel_goal(robot_id, "route released")
            return
        index = self.coordinator.route_index[robot_id]
        order = self.coordinator.active_order(robot_id)
        order_id = order.order_id if order is not None else None
        expected = route[index + 1] if index + 1 < len(route) else None
        goal = tracker.current
        if goal is not None and (goal.order_id != order_id or goal.target != expected):
            # The route moved on (or the order changed) under the goal.
            self._cancel_goal(robot_id, "goal no longer matches the route")
        now = self._clock_now()
        expired = tracker.expire(now)
        if expired is not None:
            if expired.goal.handle is not None:
                try:
                    expired.goal.handle.cancel_goal_async()
                except Exception as exc:  # noqa: BLE001
                    self.get_logger().error(f"{robot_id}: goal cancel failed: {exc}")
            self._handle_resolution(robot_id, expired)
            return
        if index >= len(route) - 1:
            # Last node reached: finish order or leave the docked charger be.
            if order is not None:
                self.coordinator.complete_route(robot_id, t=self._now())
                self.get_logger().info(
                    f"{order.order_id} route complete on {robot_id}"
                )
            return
        if tracker.busy or not tracker.can_send(now):
            return  # goal in flight, or backing off after a failed one
        client = self._goal_clients[robot_id]
        if not client.server_is_ready():  # non-blocking: never stall the executor
            self.get_logger().warn(
                f"{robot_id}: action server not ready", throttle_duration_sec=5.0
            )
            return
        target_node = route[index + 1]
        node = self.facility.nodes[target_node]
        nav_goal = NavigateToPose.Goal()
        nav_goal.pose.header.frame_id = self.facility.frame
        nav_goal.pose.header.stamp = self.get_clock().now().to_msg()
        nav_goal.pose.pose.position.x = node.pose.x
        nav_goal.pose.pose.position.y = node.pose.y
        nav_goal.pose.pose.orientation.z = math.sin(node.pose.theta / 2.0)
        nav_goal.pose.pose.orientation.w = math.cos(node.pose.theta / 2.0)
        leg = tracker.begin(target_node, order_id, now)
        client.send_goal_async(nav_goal).add_done_callback(
            lambda fut, rid=robot_id, gen=leg.generation: self._goal_done(rid, gen, fut)
        )
        self.get_logger().info(f"{robot_id}: goal -> {target_node}")

    def _goal_done(self, robot_id: str, generation: int, future) -> None:
        """The action server answered the goal request (accepted or not)."""
        tracker: GoalTracker = self._robots[robot_id]["tracker"]
        now = self._clock_now()
        try:
            handle = future.result()
        except Exception as exc:  # noqa: BLE001
            self._handle_resolution(
                robot_id,
                tracker.send_failed(generation, now, f"{type(exc).__name__}: {exc}"),
            )
            return
        if not getattr(handle, "accepted", False):
            self._handle_resolution(robot_id, tracker.rejected(generation, now))
            return
        if not tracker.attach_handle(generation, handle):
            # The goal was abandoned while the request was in flight: cancel
            # the orphan so Nav2 does not keep driving it.
            try:
                handle.cancel_goal_async()
            except Exception as exc:  # noqa: BLE001
                self.get_logger().error(f"{robot_id}: orphan goal cancel failed: {exc}")
            return
        try:
            handle.get_result_async().add_done_callback(
                lambda rf, rid=robot_id, gen=generation: self._goal_result(rid, gen, rf)
            )
        except Exception as exc:  # noqa: BLE001
            self._handle_resolution(
                robot_id,
                tracker.result_failed(generation, now, f"{type(exc).__name__}: {exc}"),
            )

    def _goal_result(self, robot_id: str, generation: int, future) -> None:
        tracker: GoalTracker = self._robots[robot_id]["tracker"]
        now = self._clock_now()
        try:
            status = future.result().status
        except Exception as exc:  # noqa: BLE001
            resolution = tracker.result_failed(
                generation, now, f"{type(exc).__name__}: {exc}"
            )
        else:
            resolution = tracker.result(generation, status, now)
        self._handle_resolution(robot_id, resolution)

    def _handle_resolution(self, robot_id: str, resolution) -> None:
        """Act on a goal outcome. ``None`` means a stale event: ignore it."""
        if resolution is None:
            return
        goal = resolution.goal
        order = self.coordinator.active_order(robot_id)
        order_id = order.order_id if order is not None else None
        if resolution.kind == ADVANCE:
            if goal.order_id != order_id:
                self.get_logger().warn(
                    f"{robot_id}: ignoring arrival at {goal.target}; its order "
                    "is no longer active"
                )
                return
            try:
                self.coordinator.advance_to(robot_id, goal.target, t=self._now())
            except Exception as exc:  # noqa: BLE001
                self.get_logger().error(f"{robot_id}: advance_to failed: {exc}")
                return
            self.get_logger().info(f"{robot_id}: reached {goal.target}")
            return
        failures = self._robots[robot_id]["tracker"].failures
        self.get_logger().warn(
            f"{robot_id}: goal to {goal.target} failed ({resolution.reason}); "
            f"{'giving up' if resolution.kind == GIVE_UP else f'retry, failure {failures}'}"
        )
        if resolution.kind == GIVE_UP and order is None and robot_id in self.coordinator.charge_tasks:
            # A charge route that cannot be driven: hold the robot where it
            # is (corridor stays reserved) instead of retrying forever.
            self.coordinator.abort_charge(robot_id, t=self._now(), reason=resolution.reason)
            return
        if resolution.kind == GIVE_UP and order is None and robot_id in self.coordinator.yield_tasks:
            # Do not retry a stuck siding yield forever; release the yield with
            # a cooldown so waiters resume without instantly re-triggering a livelock.
            self.get_logger().error(
                f"{robot_id}: siding yield gave up ({resolution.reason}); "
                f"releasing yield with {YIELD_RETRY_COOLDOWN:g}s cooldown"
            )
            self.coordinator._finish_yield(
                robot_id, t=self._now(), cooldown_s=YIELD_RETRY_COOLDOWN
            )
            return
        if resolution.kind == GIVE_UP and order is not None and goal.order_id == order_id:
            try:
                self.coordinator.report_outcome(order.order_id, False, t=self._now())
            except Exception as exc:  # noqa: BLE001
                self.get_logger().error(f"outcome report failed: {exc}")


def parse_robot(spec: str) -> tuple[str, str, str, float | None]:
    parts = spec.split(":")
    if len(parts) not in (3, 4):
        raise argparse.ArgumentTypeError(
            "robot spec must be id:at_node:action_namespace[:spawn_yaw], "
            "e.g. amr_02:pick_2:/amr02:1.570796"
        )
    yaw = float(parts[3]) if len(parts) == 4 and parts[3] != "" else None
    return parts[0], parts[1], parts[2], yaw


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--facility",
        default=str(ROOT / "facilities" / "warehouse_ref.yaml"),
    )
    parser.add_argument(
        "--robot",
        action="append",
        type=parse_robot,
        required=True,
        help="robot spec id:at_node:action_namespace (repeatable)",
    )
    parser.add_argument(
        "--state-out",
        default=None,
        help="optional path to mirror latest vehicleState JSON docs to",
    )
    parser.add_argument(
        "--metrics-out",
        default=None,
        help="optional path to mirror separation, /clock, and deadlock metrics JSON to",
    )
    parser.add_argument(
        "--use-sim-time",
        dest="use_sim_time",
        action="store_true",
        default=True,
        help="synchronize bridge clock to Gazebo /clock (default: true)",
    )
    parser.add_argument(
        "--no-sim-time",
        dest="use_sim_time",
        action="store_false",
        help="use wall monotonic clock instead of /clock",
    )
    parser.add_argument(
        "--min-separation",
        type=float,
        default=0.55,
        help="minimum base-link Euclidean separation safety threshold in meters",
    )
    parser.add_argument(
        "--auth-token",
        default=None,
        help="DEPRECATED (visible in the process list): prefer the "
        "VALTORYN_API_TOKEN environment variable or --auth-token-file. "
        "Requires this shared secret in order service requests.",
    )
    parser.add_argument(
        "--auth-token-file",
        type=Path,
        default=None,
        help="read the shared secret from the first line of this file",
    )
    args = parser.parse_args()
    try:
        auth_token, token_warnings = resolve_token(
            args.auth_token, args.auth_token_file
        )
    except TokenError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    for warning in token_warnings:
        print(f"WARNING: {warning}", file=sys.stderr)

    rclpy.init()
    node = FleetBridge(
        args.facility,
        args.robot,
        state_out=args.state_out,
        metrics_out=args.metrics_out,
        use_sim_time=args.use_sim_time,
        min_separation_threshold=args.min_separation,
    )
    node._auth_token = auth_token

    def _handle_sigterm(_signum, _frame) -> None:
        # Raising KeyboardInterrupt lets rclpy.spin unwind without calling
        # rclpy.shutdown() from inside a C/Python signal handler.
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, _handle_sigterm)
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except Exception as exc:
        # Shutdown races (e.g. wait-set init on a torn-down context) are
        # benign here; the process is exiting anyway.
        print(f"fleet_bridge exiting: {exc}", file=sys.stderr)
    finally:
        try:
            node._publish_states_inner()
        except Exception:
            pass
        node.destroy_node()
        if rclpy.ok():
            try:
                rclpy.shutdown()
            except Exception:
                pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
