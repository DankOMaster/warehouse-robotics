"""Driver backend contracts, DriveDaemon TCP adapter, and capability discovery.

Keeps fleet coordination decoupled from individual hardware vendors while
exposing interchangeable simulated and daemon-backed driver implementations.

Physical telemetry that is unavailable from the underlying driver (such as BMS
voltage/SoC or hardwired E-stop state when no safety-domain link exists) is
returned as ``None`` rather than fabricated.
"""
from __future__ import annotations

import importlib.util
import ipaddress
import json
import math
import socket
import time
from dataclasses import asdict, dataclass
from typing import Any, Mapping, Protocol, Sequence

from .connection_manager import ConnectionConfig, ConnectionManager


@dataclass(frozen=True)
class SupportedInterfaceSpec:
    """Catalog entry describing one standard robot hardware interface."""

    name: str
    ros_interface: str
    status: str
    driver_or_module: str
    notes: str


# Authoritative status map aligned with docs/engineering/IMPLEMENTATION_STATUS.md.
SUPPORTED_HARDWARE_INTERFACES: tuple[SupportedInterfaceSpec, ...] = (
    SupportedInterfaceSpec(
        "lidar_2d",
        "sensor_msgs/msg/LaserScan (/scan)",
        "gazebo_only",
        "gz_ros2_control + ros_gz_bridge (physical driver pending)",
        "No physical LiDAR driver validated; /scan_rear not wired into Nav2 costmap.",
    ),
    SupportedInterfaceSpec(
        "imu",
        "sensor_msgs/msg/Imu (/imu/data)",
        "not_implemented_physical",
        "gz-sim-imu-system world plugin only",
        "Allan-variance calibration script exists; physical IMU driver and EKF pending.",
    ),
    SupportedInterfaceSpec(
        "wheel_encoders",
        "ros2_control position/velocity state interfaces (TPDO1 0x6064/0x606C)",
        "implemented_virtual",
        "valtoryn_diff_drive + valtoryn_drive",
        "Verified only on mock loopback, Gazebo, and VirtualCanBus.",
    ),
    SupportedInterfaceSpec(
        "motor_controllers",
        "CiA 402 RPDO1/TPDO2/SDO/NMT via TCP drive daemon",
        "implemented_virtual",
        "valtoryn_drive (PhysicalCiA402Drive / SocketCanBus)",
        "Physical SocketCAN blocked behind --allow-unvalidated-physical-bus and real EDS.",
    ),
    SupportedInterfaceSpec(
        "battery_telemetry",
        "sensor_msgs/msg/BatteryState / SafetyStatus.battery_soc",
        "software_contract",
        "coordinator telemetry / charging_scheduler",
        "No physical BMS driver; DriveDaemon does not expose battery telemetry.",
    ),
    SupportedInterfaceSpec(
        "emergency_stop",
        "valtoryn_interfaces/msg/SafetyStatus (read-only)",
        "software_groundwork",
        "valtoryn_safety (SafetyMonitorNode / SafetyGateConsumerNode)",
        "Protective E-stop and STO must remain outside ROS in an independent safety domain.",
    ),
    SupportedInterfaceSpec(
        "odometry",
        "nav_msgs/msg/Odometry (/diff_drive_controller/odom)",
        "implemented_virtual",
        "diff_drive_controller/DiffDriveController",
        "Nominal wheel_separation_multiplier=1.0 [EST]; no robot_localization EKF yet.",
    ),
    SupportedInterfaceSpec(
        "camera",
        "sensor_msgs/msg/Image / sensor_msgs/msg/PointCloud2",
        "not_implemented_physical",
        "none",
        "URDF generator emits 2D gpu_lidar only; camera sensor generator/driver pending.",
    ),
    SupportedInterfaceSpec(
        "localization",
        "tf (map->odom->base_link), AMCL / SLAM Toolbox",
        "gazebo_only",
        "nav2_amcl / slam_toolbox",
        "Simulated in Gazebo Harmonic only; no physical localization benchmark recorded.",
    ),
)


@dataclass(frozen=True)
class HardwareCapabilities:
    """Discovered hardware/software capability summary for a robot configuration."""

    robot_id: str
    profile: str
    backend: str
    drive_kind: str
    simulated: bool
    physical_hardware_validated: bool
    supported_interfaces: tuple[str, ...]
    missing_interfaces: tuple[str, ...]
    dependencies: dict[str, bool]
    unvalidated_modules: tuple[str, ...] = ()
    joint_names: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class DriverBackend(Protocol):
    """Common driver contract implemented by simulation and real backends."""

    @property
    def is_simulated(self) -> bool: ...

    @property
    def connection(self) -> ConnectionManager: ...

    def connect(self) -> None: ...

    def disconnect(self) -> None: ...

    def enable(self) -> dict[str, Any]: ...

    def disable(self) -> dict[str, Any]: ...

    def send_velocity_command(self, commands: Mapping[str, float]) -> dict[str, Any]: ...

    def read_state(self) -> dict[str, Any]: ...

    def read_battery_soc(self) -> float | None: ...

    def read_estop_active(self) -> bool | None: ...


def _parse_tcp_url(url: str) -> tuple[str, int]:
    text = url.strip()
    if text.startswith("tcp://"):
        text = text[len("tcp://") :]
    if not text:
        raise ValueError(f"invalid drive daemon URL: {url!r}")
    if text.startswith("["):
        close = text.find("]")
        if close <= 1:
            raise ValueError(f"invalid IPv6 drive daemon URL: {url!r}")
        host = text[1:close]
        ipaddress.IPv6Address(host)
        rest = text[close + 1 :]
        if not rest:
            return host, 7700
        if not rest.startswith(":"):
            raise ValueError(f"invalid IPv6 drive daemon URL: {url!r}")
        port_str = rest[1:]
    elif ":" in text:
        host, port_str = text.rsplit(":", 1)
    else:
        return text, 7700
    if not host:
        raise ValueError(f"invalid drive daemon URL host: {url!r}")
    port = int(port_str)
    if not 1 <= port <= 65535:
        raise ValueError(f"drive daemon port out of range: {port}")
    return host, port


def _validate_velocity_map(commands: Mapping[str, float]) -> dict[str, float]:
    cleaned: dict[str, float] = {}
    for joint, raw in commands.items():
        if not isinstance(joint, str) or not joint:
            raise ValueError("joint name must be a non-empty string")
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            raise ValueError(f"velocity for {joint!r} must be a finite number")
        val = float(raw)
        if not math.isfinite(val):
            raise ValueError(f"velocity for {joint!r} must be finite")
        cleaned[joint] = val
    return cleaned


class DriveDaemonTcpDriver:
    """TCP JSON-lines driver talking to ``valtoryn_drive.daemon.DriveDaemon``.

    Works interchangeably against ``VirtualCanBus`` (HIL/simulation) and
    ``SocketCanBus`` (physical bench, gated by the daemon's own flags).
    Does not fabricate battery or E-stop readings because the drive daemon
    does not expose those channels.
    """

    def __init__(
        self,
        url: str = "tcp://127.0.0.1:7700",
        *,
        name: str = "drive_daemon",
        simulated: bool = True,
        allow_unvalidated_hardware: bool = False,
        connection_config: ConnectionConfig | None = None,
    ) -> None:
        if not simulated and not allow_unvalidated_hardware:
            raise ValueError(
                "DriveDaemonTcpDriver with simulated=False requires "
                "allow_unvalidated_hardware=True (physical CAN path is unvalidated)"
            )
        self.url = url
        self._host, self._port = _parse_tcp_url(url)
        self._simulated = bool(simulated)
        self.connection = ConnectionManager(
            name,
            connection_config or ConnectionConfig(connect_timeout_s=1.0, comm_timeout_s=1.0),
        )
        self._sock: socket.socket | None = None

    @property
    def is_simulated(self) -> bool:
        return self._simulated

    def connect(self) -> None:
        self.connection.begin_connect()
        try:
            sock = socket.create_connection(
                (self._host, self._port), timeout=self.connection.config.connect_timeout_s
            )
            sock.settimeout(self.connection.config.comm_timeout_s)
        except OSError as exc:
            self.connection.record_failure(f"connect_failed: {exc}")
            raise
        self._sock = sock
        self.connection.mark_connected()

    def disconnect(self) -> None:
        sock = self._sock
        self._sock = None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
        if self.connection.state.value not in ("DISCONNECTED", "SHUTDOWN"):
            self.connection.shutdown()

    def _exchange(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        if self._sock is None:
            self.connection.record_failure("not_connected")
            raise RuntimeError("DriveDaemonTcpDriver is not connected")
        raw = json.dumps(payload, allow_nan=False).encode("utf-8") + b"\n"
        try:
            self._sock.sendall(raw)
            buf = b""
            while b"\n" not in buf:
                chunk = self._sock.recv(65536)
                if not chunk:
                    raise OSError("drive daemon closed connection")
                buf += chunk
                if len(buf) > 1 << 20:
                    raise ValueError("drive daemon reply exceeded 1 MiB")
            line = buf.split(b"\n", 1)[0]
            reply = json.loads(line.decode("utf-8"))
        except (OSError, ValueError) as exc:
            self.connection.record_failure(f"exchange_failed: {exc}")
            raise RuntimeError(f"drive daemon communication error: {exc}") from exc
        if not isinstance(reply, dict):
            self.connection.record_failure("non_object_reply")
            raise RuntimeError("drive daemon returned non-object JSON")
        if reply.get("type") == "error":
            msg = str(reply.get("error", "unknown daemon error"))
            self.connection.mark_degraded(f"daemon_error: {msg}")
            raise RuntimeError(f"drive daemon rejected request: {msg}")
        self.connection.record_heartbeat()
        return reply

    def heartbeat(self) -> dict[str, Any]:
        return self._exchange({"type": "heartbeat"})

    def enable(self) -> dict[str, Any]:
        return self._exchange({"type": "enable"})

    def disable(self) -> dict[str, Any]:
        return self._exchange({"type": "disable"})

    def send_velocity_command(self, commands: Mapping[str, float]) -> dict[str, Any]:
        cleaned = _validate_velocity_map(commands)
        return self._exchange({"type": "command", "commands": cleaned})

    def read_state(self) -> dict[str, Any]:
        return self._exchange({"type": "state"})

    def inject_virtual_fault(self, joint: str, code: int = 0x7500) -> dict[str, Any]:
        """Request fault injection (the daemon rejects this on non-virtual buses)."""
        return self._exchange({"type": "fault", "joint": joint, "code": int(code)})

    def read_battery_soc(self) -> float | None:
        return None  # DriveDaemon does not own BMS telemetry; never fabricate.

    def read_estop_active(self) -> bool | None:
        return None  # Independent safety domain is outside DriveDaemon.


class SimulatedDriverBackend:
    """In-process simulated driver backend implementing the full DriverBackend contract."""

    def __init__(
        self,
        joint_names: Sequence[str] = ("wheel_left_joint", "wheel_right_joint"),
        *,
        name: str = "sim_driver",
        max_velocity: float = 16.0,
        battery_soc: float = 0.85,
        connection_config: ConnectionConfig | None = None,
    ) -> None:
        self._joints = tuple(joint_names)
        self._max_velocity = float(max_velocity)
        self._battery_soc: float | None = float(battery_soc)
        self._estop_active = False
        self._enabled = False
        self._targets: dict[str, float] = {j: 0.0 for j in self._joints}
        self._velocities: dict[str, float] = {j: 0.0 for j in self._joints}
        self._positions: dict[str, float] = {j: 0.0 for j in self._joints}
        self._faults: dict[str, bool] = {j: False for j in self._joints}
        self.connection = ConnectionManager(name, connection_config or ConnectionConfig())

    @property
    def is_simulated(self) -> bool:
        return True

    def connect(self) -> None:
        self.connection.begin_connect()
        self.connection.mark_connected()

    def disconnect(self) -> None:
        self._enabled = False
        for j in self._joints:
            self._targets[j] = 0.0
            self._velocities[j] = 0.0
        if self.connection.state.value not in ("DISCONNECTED", "SHUTDOWN"):
            self.connection.shutdown()

    def set_estop(self, active: bool) -> None:
        self._estop_active = bool(active)
        if active:
            self._enabled = False
            for j in self._joints:
                self._targets[j] = 0.0
                self._velocities[j] = 0.0

    def set_battery_soc(self, soc: float | None) -> None:
        if soc is not None and (not math.isfinite(soc) or not 0.0 <= soc <= 1.0):
            raise ValueError("battery_soc must be in [0.0, 1.0] or None")
        self._battery_soc = soc

    def enable(self) -> dict[str, Any]:
        if self._estop_active:
            raise RuntimeError("cannot enable simulated drive while estop is active")
        self._enabled = True
        self.connection.record_heartbeat()
        return self.read_state()

    def disable(self) -> dict[str, Any]:
        self._enabled = False
        for j in self._joints:
            self._targets[j] = 0.0
            self._velocities[j] = 0.0
        self.connection.record_heartbeat()
        return self.read_state()

    def send_velocity_command(self, commands: Mapping[str, float]) -> dict[str, Any]:
        cleaned = _validate_velocity_map(commands)
        for joint, val in cleaned.items():
            if joint not in self._targets:
                raise ValueError(f"unknown joint {joint!r}")
            clamped = max(-self._max_velocity, min(self._max_velocity, val))
            self._targets[joint] = clamped if self._enabled and not self._estop_active else 0.0
            if self._enabled and not self._estop_active and not self._faults[joint]:
                self._velocities[joint] = self._targets[joint]
                self._positions[joint] += self._velocities[joint] * 0.05
        self.connection.record_heartbeat()
        return self.read_state()

    def read_state(self) -> dict[str, Any]:
        self.connection.record_heartbeat()
        return {
            "type": "state",
            "t": time.monotonic(),
            "enabled": self._enabled,
            "simulated": True,
            "bus_state": "ok",
            "control_fault": None,
            "drives": {
                j: {
                    "position": self._positions[j],
                    "velocity": self._velocities[j],
                    "target_velocity": self._targets[j],
                    "state": "fault" if self._faults[j] else ("operation_enabled" if self._enabled else "switch_on_disabled"),
                    "fault": self._faults[j],
                    "heartbeat_ok": True,
                }
                for j in self._joints
            },
        }

    def read_battery_soc(self) -> float | None:
        return self._battery_soc

    def read_estop_active(self) -> bool | None:
        return self._estop_active


def _module_available(pkg: str) -> bool:
    """Return True if ``pkg`` has a valid import spec (ignores spec-less stubs)."""
    try:
        return importlib.util.find_spec(pkg) is not None
    except (ValueError, ModuleNotFoundError):
        return False


def probe_runtime_dependencies() -> dict[str, bool]:
    """Check optional runtime packages without importing them."""
    return {
        pkg: _module_available(pkg)
        for pkg in ("yaml", "jsonschema", "can", "paho", "rclpy")
    }


def discover_robot_capabilities(
    robot_config: Mapping[str, Any],
    drive_config: Mapping[str, Any] | None = None,
) -> HardwareCapabilities:
    """Discover declared capabilities, missing interfaces, and runtime deps."""
    robot = robot_config.get("robot", {})
    target = robot_config.get("target", {})
    modules = robot_config.get("modules", [])

    robot_id = str(robot.get("id", "unknown"))
    profile = str(target.get("profile", "simulation"))
    backend = str(target.get("backend", "physical" if profile == "hardware" else "mock"))
    simulated = profile == "simulation" or backend in ("mock", "gazebo")

    drive_kind = "unknown"
    supported: list[str] = []
    unvalidated: list[str] = []
    for mod in modules:
        mtype = str(mod.get("type", ""))
        if mod.get("unvalidated"):
            unvalidated.append(str(mod.get("instance", mtype)))
        if "chassis.differential" in mtype:
            drive_kind = "differential"
            supported.extend(["wheel_encoders", "motor_controllers", "odometry"])
        elif "sensor.lidar" in mtype and "lidar_2d" not in supported:
            supported.append("lidar_2d")
        elif "sensor.imu" in mtype and "imu" not in supported:
            supported.append("imu")
        elif "sensor.camera" in mtype and "camera" not in supported:
            supported.append("camera")

    if "battery" in robot_config:
        supported.append("battery_telemetry")
    if "navigation" in robot_config:
        supported.append("localization")
    hardware_cfg = robot_config.get("hardware", {})
    if isinstance(hardware_cfg, Mapping) and hardware_cfg.get("estop_topic"):
        supported.append("emergency_stop")

    all_names = [spec.name for spec in SUPPORTED_HARDWARE_INTERFACES]
    supported_dedup = tuple(n for n in all_names if n in set(supported))
    missing = tuple(n for n in all_names if n not in set(supported_dedup))

    joint_names: list[str] = []
    notes: list[str] = []
    if drive_config and isinstance(drive_config.get("drives"), list):
        for entry in drive_config["drives"]:
            if isinstance(entry, Mapping) and entry.get("name"):
                joint_names.append(str(entry["name"]))
                if entry.get("model") == "unconfigured":
                    notes.append(f"drive {entry['name']} has placeholder model 'unconfigured'")

    deps = probe_runtime_dependencies()
    if backend == "physical" and not deps.get("can", False):
        notes.append("optional python-can package is not installed for SocketCAN access")
    if not deps.get("rclpy", False):
        notes.append("ROS 2 rclpy is not available in this Python environment")

    return HardwareCapabilities(
        robot_id=robot_id,
        profile=profile,
        backend=backend,
        drive_kind=drive_kind,
        simulated=simulated,
        physical_hardware_validated=False,
        supported_interfaces=supported_dedup,
        missing_interfaces=missing,
        dependencies=deps,
        unvalidated_modules=tuple(unvalidated),
        joint_names=tuple(joint_names),
        notes=tuple(notes),
    )


def interface_catalog() -> list[dict[str, str]]:
    """Return a JSON-serializable view of supported hardware interfaces."""
    return [asdict(spec) for spec in SUPPORTED_HARDWARE_INTERFACES]
