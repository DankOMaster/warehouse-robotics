"""Fleet-level Hardware Abstraction Layer (HAL) and safe hardware readiness.

Provides a clean seam between the fleet coordinator and interchangeable
simulation or hardware-backed robot adapters without bypassing the safety
domain. All simulation readings are explicitly tagged ``simulated=True``, and
hardware execution is disabled by default unless explicitly opted in.

NOTE: Software-level safety validation and adapters are not certified
functional safety functions and do not replace independent hardware E-stop/STO.
"""
from __future__ import annotations

import enum
import math
import threading
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Sequence

from .connection_manager import ConnectionManager
from .hardware_driver import DriverBackend


class ExecutionMode(str, enum.Enum):
    """Explicit backend selector (SIMULATION is always the safe default)."""

    SIMULATION = "SIMULATION"
    HARDWARE_ADAPTER = "HARDWARE_ADAPTER"


class DriveKind(str, enum.Enum):
    DIFFERENTIAL = "DIFFERENTIAL"
    OMNIDIRECTIONAL = "OMNIDIRECTIONAL"
    AMR_GENERIC = "AMR_GENERIC"
    AGV_GENERIC = "AGV_GENERIC"


class SensorKind(str, enum.Enum):
    LIDAR = "LIDAR"
    DEPTH_CAMERA = "DEPTH_CAMERA"
    RGB_CAMERA = "RGB_CAMERA"
    ULTRASONIC = "ULTRASONIC"
    IMU = "IMU"
    WHEEL_ENCODER = "WHEEL_ENCODER"
    PROXIMITY = "PROXIMITY"
    BATTERY = "BATTERY"
    RFID = "RFID"
    BARCODE = "BARCODE"


class CommandStatus(str, enum.Enum):
    PENDING = "PENDING"
    VALIDATED = "VALIDATED"
    SENT = "SENT"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    COMPLETED = "COMPLETED"
    REJECTED_SAFETY = "REJECTED_SAFETY"
    TIMED_OUT = "TIMED_OUT"
    FAILED = "FAILED"


@dataclass(frozen=True)
class SensorReading:
    """Validated sensor measurement explicitly labeling simulated vs hardware origin."""

    sensor_id: str
    kind: SensorKind
    timestamp: float
    value: Any
    simulated: bool = True
    valid: bool = True
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["kind"] = self.kind.value
        return d


@dataclass
class SensorDescriptor:
    sensor_id: str
    kind: SensorKind
    max_age_s: float = 2.0
    required_for_motion: bool = False
    simulated: bool = True
    last_reading: SensorReading | None = None
    failure_count: int = 0

    def is_healthy(self, now: float) -> bool:
        r = self.last_reading
        if r is None or not r.valid:
            return False
        if self.max_age_s > 0.0 and (float(now) - r.timestamp) > self.max_age_s:
            return False
        return True

    def to_dict(self, now: float) -> dict[str, Any]:
        return {
            "sensor_id": self.sensor_id,
            "kind": self.kind.value,
            "simulated": self.simulated,
            "required_for_motion": self.required_for_motion,
            "healthy": self.is_healthy(now),
            "failure_count": self.failure_count,
            "last_reading": None if self.last_reading is None else self.last_reading.to_dict(),
        }


class SensorRegistry:
    """Tracks sensor registration, data validation, freshness, and failure counts."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.sensors: dict[str, SensorDescriptor] = {}

    def register(
        self,
        sensor_id: str,
        kind: SensorKind,
        *,
        max_age_s: float = 2.0,
        required_for_motion: bool = False,
        simulated: bool = True,
    ) -> SensorDescriptor:
        with self._lock:
            desc = SensorDescriptor(
                sensor_id=sensor_id,
                kind=kind,
                max_age_s=max(0.05, float(max_age_s)),
                required_for_motion=bool(required_for_motion),
                simulated=bool(simulated),
            )
            self.sensors[sensor_id] = desc
            return desc

    def _all_finite(self, value: Any) -> bool:
        if isinstance(value, bool) or value is None or isinstance(value, str):
            return True
        if isinstance(value, (int, float)):
            return math.isfinite(float(value))
        if isinstance(value, Mapping):
            return all(self._all_finite(v) for v in value.values())
        if isinstance(value, Sequence):
            return all(self._all_finite(v) for v in value)
        return True

    def ingest(self, reading: SensorReading) -> SensorReading:
        with self._lock:
            desc = self.sensors[reading.sensor_id]
            valid = reading.valid and math.isfinite(reading.timestamp) and self._all_finite(reading.value)
            error = reading.error if valid else (reading.error or "invalid_or_non_finite_sensor_value")
            checked = SensorReading(
                sensor_id=reading.sensor_id,
                kind=reading.kind,
                timestamp=reading.timestamp,
                value=reading.value,
                simulated=desc.simulated or reading.simulated,
                valid=valid,
                error=error,
            )
            desc.last_reading = checked
            if not valid:
                desc.failure_count += 1
            return checked

    def unhealthy_required(self, now: float) -> list[str]:
        with self._lock:
            return [
                sid for sid, d in sorted(self.sensors.items())
                if d.required_for_motion and not d.is_healthy(now)
            ]

    def snapshot(self, now: float) -> list[dict[str, Any]]:
        with self._lock:
            return [d.to_dict(now) for d in sorted(self.sensors.values(), key=lambda x: x.sensor_id)]


@dataclass(frozen=True)
class RobotCommand:
    """Validated command envelope issued from fleet software to an adapter."""

    command_id: str
    robot_id: str
    command_type: str  # MOVE | NAVIGATE | PAUSE | RESUME | STATUS | BATTERY | DIAGNOSTICS | SHUTDOWN | ESTOP
    timestamp: float
    payload: dict[str, Any] = field(default_factory=dict)
    timeout_s: float = 5.0
    schema_version: str = "1.0"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CommandResult:
    command_id: str
    robot_id: str
    status: CommandStatus
    detail: str = ""
    simulated: bool = True
    response: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status.value
        return d


@dataclass(frozen=True)
class SafetyLimits:
    """Software-side motion and battery envelope enforced before dispatch."""

    max_linear_mps: float = 1.5
    max_angular_rps: float = 2.0
    max_linear_accel_mps2: float | None = None
    max_angular_accel_rps2: float | None = None
    min_battery_soc: float = 0.10
    comm_timeout_s: float = 5.0


@dataclass(frozen=True)
class RobotHardwareConfig:
    """Declarative robot backend configuration (defaults to safe SIMULATION)."""

    robot_id: str
    mode: ExecutionMode = ExecutionMode.SIMULATION
    drive_kind: DriveKind = DriveKind.DIFFERENTIAL
    protocol: str = "in_process"  # in_process | ros2_dds | tcp_json | canopen | mqtt
    allow_unvalidated_hardware: bool = False
    limits: SafetyLimits = field(default_factory=SafetyLimits)

    def __post_init__(self) -> None:
        if self.mode == ExecutionMode.HARDWARE_ADAPTER and not self.allow_unvalidated_hardware:
            raise ValueError(
                f"robot {self.robot_id!r} requested HARDWARE_ADAPTER without allow_unvalidated_hardware=True"
            )
        if self.limits.max_linear_mps <= 0.0 or self.limits.max_angular_rps <= 0.0:
            raise ValueError("motion speed limits must be positive")


class HardwareSafetyValidator:
    """Fail-closed software command guard (never overrides hardware E-stop)."""

    def __init__(self, limits: SafetyLimits | None = None) -> None:
        self.limits = limits or SafetyLimits()

    def validate(
        self,
        cmd: RobotCommand,
        *,
        estop_active: bool,
        comm_healthy: bool,
        battery_soc: float | None,
        unhealthy_sensors: Sequence[str],
    ) -> tuple[bool, str]:
        # E-stop and diagnostics/status/shutdown commands are always permitted.
        if cmd.command_type in ("ESTOP", "STATUS", "BATTERY", "DIAGNOSTICS", "SHUTDOWN"):
            return True, "safe_control_or_read_command"
        if estop_active:
            return False, "estop_active"
        if not comm_healthy:
            return False, "communication_unhealthy"
        if unhealthy_sensors:
            return False, f"unhealthy_required_sensors={list(unhealthy_sensors)}"
        if cmd.command_type in ("MOVE", "NAVIGATE"):
            if battery_soc is None or not math.isfinite(battery_soc) or battery_soc < self.limits.min_battery_soc:
                return False, f"battery_below_limit({battery_soc}<{self.limits.min_battery_soc})"
        if cmd.command_type == "MOVE":
            lin = float(cmd.payload.get("linear_mps", 0.0))
            ang = float(cmd.payload.get("angular_rps", 0.0))
            if not math.isfinite(lin) or not math.isfinite(ang):
                return False, "non_finite_velocity_command"
            if abs(lin) > self.limits.max_linear_mps:
                return False, f"linear_speed_exceeded({lin}>{self.limits.max_linear_mps})"
            if abs(ang) > self.limits.max_angular_rps:
                return False, f"angular_speed_exceeded({ang}>{self.limits.max_angular_rps})"
            if "linear_accel_mps2" in cmd.payload and self.limits.max_linear_accel_mps2 is not None:
                lin_acc = float(cmd.payload["linear_accel_mps2"])
                if not math.isfinite(lin_acc) or abs(lin_acc) > self.limits.max_linear_accel_mps2:
                    return False, f"linear_accel_exceeded({lin_acc}>{self.limits.max_linear_accel_mps2})"
            if "angular_accel_rps2" in cmd.payload and self.limits.max_angular_accel_rps2 is not None:
                ang_acc = float(cmd.payload["angular_accel_rps2"])
                if not math.isfinite(ang_acc) or abs(ang_acc) > self.limits.max_angular_accel_rps2:
                    return False, f"angular_accel_exceeded({ang_acc}>{self.limits.max_angular_accel_rps2})"
        return True, "ok"


class RobotHardwareAdapter:
    """Common adapter interface implemented by simulation and hardware backends."""

    def __init__(
        self,
        config: RobotHardwareConfig,
        *,
        backend: DriverBackend | None = None,
        connection: ConnectionManager | None = None,
    ) -> None:
        self.config = config
        self.sensors = SensorRegistry()
        self.validator = HardwareSafetyValidator(config.limits)
        self.backend = backend
        self.connection = connection or (backend.connection if backend is not None else None)
        self.estop_active = False
        self.connected = True
        self.last_heartbeat = 0.0
        self.battery_soc: float | None = 0.85 if config.mode == ExecutionMode.SIMULATION else None
        self.pose: tuple[float, float, float] = (0.0, 0.0, 0.0)
        self.nav_state = "IDLE"
        self.faults: list[str] = []
        self.command_history: list[dict[str, Any]] = []
        self._simulated = (
            backend.is_simulated if backend is not None else config.mode == ExecutionMode.SIMULATION
        )

    @property
    def is_simulated(self) -> bool:
        return self._simulated

    def initialize(self, t: float = 0.0) -> None:
        if self.backend is not None:
            self.backend.connect()
            if self.connection is not None:
                self.connection.record_heartbeat(now=float(t))
            self.battery_soc = self.backend.read_battery_soc()
            estop = self.backend.read_estop_active()
            if estop is not None:
                self.estop_active = estop
        elif self.connection is not None:
            self.connection.begin_connect(now=t)
            self.connection.mark_connected(now=t)
        self.connected = True
        self.last_heartbeat = float(t)
        self.nav_state = "ESTOPPED" if self.estop_active else "IDLE"

    def record_heartbeat(self, t: float) -> None:
        ts = float(t)
        if not math.isfinite(ts):
            raise ValueError("heartbeat timestamp must be finite")
        self.last_heartbeat = ts
        if self.connection is not None:
            self.connection.record_heartbeat(now=ts)

    def set_estop(self, active: bool, t: float = 0.0) -> None:
        self.estop_active = bool(active)
        if active:
            self.nav_state = "ESTOPPED"
        elif self.nav_state == "ESTOPPED":
            self.nav_state = "IDLE"

    def clear_estop(
        self,
        *,
        operator_confirmed: bool = False,
        hardware_cleared: bool = False,
        t: float = 0.0,
    ) -> bool:
        """Clear E-stop only with explicit confirmation (and hardware check on real links)."""
        if not operator_confirmed:
            return False
        if not self._simulated and not hardware_cleared:
            return False
        self.set_estop(False, t)
        self.record_heartbeat(t)
        return True

    def startup_check(self, now: float) -> dict[str, Any]:
        """Validate readiness before enabling autonomous motion."""
        unhealthy = self.sensors.unhealthy_required(now)
        comm_ok = self.comm_healthy(now)
        issues: list[str] = []
        if not comm_ok:
            issues.append("communication_unhealthy")
        if self.estop_active:
            issues.append("estop_active")
        if self.nav_state in ("SHUTDOWN", "FAULTED", "SAFE_STOP"):
            issues.append(f"invalid_nav_state={self.nav_state}")
        if unhealthy:
            issues.append(f"unhealthy_required_sensors={unhealthy}")
        if self.battery_soc is None or not math.isfinite(self.battery_soc):
            issues.append("battery_telemetry_unavailable")
        elif self.battery_soc < self.config.limits.min_battery_soc:
            issues.append(f"battery_below_limit={self.battery_soc}")
        return {"robot_id": self.config.robot_id, "ready": not issues, "issues": issues}

    def controlled_shutdown(self, t: float = 0.0) -> None:
        if self.backend is not None:
            try:
                self.backend.disable()
            finally:
                self.backend.disconnect()
        elif self.connection is not None and self.connection.state.value not in ("DISCONNECTED", "SHUTDOWN"):
            self.connection.shutdown(now=t)
        self.connected = False
        self.nav_state = "SHUTDOWN"

    def comm_healthy(self, now: float) -> bool:
        if self.connection is not None:
            return self.connected and self.connection.is_healthy(now=now)
        return self.connected and (float(now) - self.last_heartbeat) <= self.config.limits.comm_timeout_s

    def execute_command(self, cmd: RobotCommand, *, now: float | None = None) -> CommandResult:
        ts = cmd.timestamp if now is None else float(now)
        if cmd.timeout_s > 0.0 and (ts - cmd.timestamp) > cmd.timeout_s:
            res = CommandResult(cmd.command_id, cmd.robot_id, CommandStatus.TIMED_OUT, "command expired", self._simulated)
            self._record(res)
            return res

        comm_ok = self.comm_healthy(ts)
        if not comm_ok and cmd.command_type in ("MOVE", "NAVIGATE"):
            self.nav_state = "SAFE_STOP"
        if cmd.command_type in ("MOVE", "NAVIGATE") and self.nav_state in ("SHUTDOWN", "FAULTED"):
            res = CommandResult(cmd.command_id, cmd.robot_id, CommandStatus.REJECTED_SAFETY, f"nav_state={self.nav_state}", self._simulated)
            self._record(res)
            return res

        allowed, reason = self.validator.validate(
            cmd,
            estop_active=self.estop_active,
            comm_healthy=comm_ok,
            battery_soc=self.battery_soc,
            unhealthy_sensors=self.sensors.unhealthy_required(ts),
        )
        if not allowed:
            res = CommandResult(cmd.command_id, cmd.robot_id, CommandStatus.REJECTED_SAFETY, reason, self._simulated)
            self._record(res)
            return res

        response = self._handle_validated(cmd, ts)
        status = CommandStatus.FAILED if response.get("failed") else CommandStatus.ACKNOWLEDGED
        res = CommandResult(cmd.command_id, cmd.robot_id, status, str(response.get("detail", "ok")), self._simulated, response)
        self._record(res)
        return res

    def _handle_validated(self, cmd: RobotCommand, t: float) -> dict[str, Any]:
        ctype = cmd.command_type
        if ctype == "ESTOP":
            self.set_estop(True, t)
            return {"estop_active": True, "detail": "emergency stop engaged"}
        if ctype == "SHUTDOWN":
            self.controlled_shutdown(t)
            return {"detail": "adapter shut down safely"}
        if ctype == "PAUSE":
            self.nav_state = "PAUSED"
            return {"nav_state": self.nav_state}
        if ctype == "RESUME":
            self.nav_state = "IDLE"
            return {"nav_state": self.nav_state}
        if ctype == "STATUS":
            return {"nav_state": self.nav_state, "pose": list(self.pose), "simulated": self._simulated}
        if ctype == "BATTERY":
            return {"battery_soc": self.battery_soc, "simulated": self._simulated}
        if ctype == "DIAGNOSTICS":
            return self.diagnostics(t)
        if ctype == "MOVE":
            if self.backend is not None and isinstance(cmd.payload.get("joint_commands"), Mapping):
                snap = self.backend.send_velocity_command(cmd.payload["joint_commands"])
                self.nav_state = "MOVING"
                return {"accepted": True, "drive_kind": self.config.drive_kind.value, "backend_state": snap}
            self.nav_state = "MOVING"
            return {"accepted": True, "drive_kind": self.config.drive_kind.value}
        if ctype == "NAVIGATE":
            goal = cmd.payload.get("goal_node")
            if not goal:
                return {"failed": True, "detail": "missing goal_node"}
            self.nav_state = "NAVIGATING"
            return {"accepted": True, "goal_node": str(goal)}
        return {"failed": True, "detail": f"unsupported command_type {ctype!r}"}

    def _record(self, res: CommandResult) -> None:
        self.command_history.append(res.to_dict())
        if len(self.command_history) > 100:
            del self.command_history[:-100]

    def diagnostics(self, now: float) -> dict[str, Any]:
        return {
            "robot_id": self.config.robot_id,
            "mode": self.config.mode.value,
            "drive_kind": self.config.drive_kind.value,
            "protocol": self.config.protocol,
            "simulated": self._simulated,
            "connected": self.connected,
            "comm_healthy": self.comm_healthy(now),
            "estop_active": self.estop_active,
            "nav_state": self.nav_state,
            "battery_soc": self.battery_soc,
            "faults": list(self.faults),
            "sensors": self.sensors.snapshot(now),
        }


class SimulationRobotAdapter(RobotHardwareAdapter):
    """Explicit simulation adapter implementing the full HAL contract."""

    def __init__(self, config: RobotHardwareConfig) -> None:
        super().__init__(config)
        self._simulated = True


class HardwareFleetBridge:
    """Registry managing interchangeable robot adapters and emergency stop fan-out."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.adapters: dict[str, RobotHardwareAdapter] = {}

    def register(self, config: RobotHardwareConfig, *, t: float = 0.0) -> RobotHardwareAdapter:
        with self._lock:
            adapter = SimulationRobotAdapter(config) if config.mode == ExecutionMode.SIMULATION else RobotHardwareAdapter(config)
            adapter.initialize(t)
            self.adapters[config.robot_id] = adapter
            return adapter

    def register_driver(
        self,
        config: RobotHardwareConfig,
        backend: DriverBackend,
        *,
        t: float = 0.0,
    ) -> RobotHardwareAdapter:
        """Register an adapter backed by an interchangeable DriverBackend."""
        with self._lock:
            adapter = RobotHardwareAdapter(config, backend=backend)
            adapter.initialize(t)
            self.adapters[config.robot_id] = adapter
            return adapter

    def readiness_check(self, now: float = 0.0) -> dict[str, Any]:
        with self._lock:
            checks = [
                a.startup_check(now)
                for a in sorted(self.adapters.values(), key=lambda x: x.config.robot_id)
            ]
            return {
                "ready": bool(checks) and all(c["ready"] for c in checks),
                "robots": checks,
            }

    def broadcast_estop(self, t: float = 0.0) -> list[dict[str, Any]]:
        with self._lock:
            out: list[dict[str, Any]] = []
            for rid, adapter in sorted(self.adapters.items()):
                res = adapter.execute_command(
                    RobotCommand(f"estop-{rid}-{t:.2f}", rid, "ESTOP", t), now=t
                )
                out.append(res.to_dict())
            return out

    def snapshot(self, now: float = 0.0) -> dict[str, Any]:
        with self._lock:
            items = [a.diagnostics(now) for a in sorted(self.adapters.values(), key=lambda x: x.config.robot_id)]
            return {
                "adapter_count": len(items),
                "simulated_count": sum(1 for i in items if i["simulated"]),
                "hardware_count": sum(1 for i in items if not i["simulated"]),
                "adapters": items,
            }
