"""Virtual CAN bus for HIL and unit testing.

Delivers :class:`CanFrame` objects between registered nodes in-process.
Optionally records every frame for assertions. ``VirtualCanBus`` has the
same send/subscribe surface as ``SocketCanBus`` so the drive daemon and
drives cannot tell which transport they are on.
"""
from __future__ import annotations

import time
from contextlib import AbstractContextManager, contextmanager, nullcontext
from typing import Callable, Iterator, Literal

from .canopen import CanFrame

RxCallback = Callable[[CanFrame], None]
BusState = Literal["ok", "error", "bus_off"]
# Error classes are a bit mask (Linux include/uapi/linux/can/error.h).
CAN_ERR_BUSOFF = 0x40


class _BusErrors:
    """Keep the worst error seen since opening the bus, across control ticks."""

    def __init__(self) -> None:
        self._state: BusState = "ok"

    @property
    def state(self) -> BusState:
        return self._state

    def _handle_error(self, error_mask: int) -> None:
        if error_mask & CAN_ERR_BUSOFF:
            self._state = "bus_off"
        elif self._state == "ok":
            self._state = "error"


class VirtualCanBus(_BusErrors):
    """In-process CAN bus with deterministic, synchronous delivery."""

    def __init__(self, name: str = "virtual0", log: bool = False) -> None:
        super().__init__()
        self.name = name
        self._subscribers: dict[int, list[RxCallback]] = {}
        self._wildcard: list[RxCallback] = []
        self.frames: list[CanFrame] = [] if log else []
        self._log_enabled = log
        self._closed = False

    @property
    def closed(self) -> bool:
        return self._closed

    def subscribe(self, arbitration_id: int, callback: RxCallback) -> None:
        """Register ``callback`` for frames with exactly ``arbitration_id``."""
        self._subscribers.setdefault(arbitration_id, []).append(callback)

    def subscribe_all(self, callback: RxCallback) -> None:
        """Register ``callback`` for every frame on the bus."""
        self._wildcard.append(callback)

    def inject_error(self, error_mask: int) -> None:
        """Inject SocketCAN error classes without delivering a CANopen frame."""
        if self._closed:
            raise RuntimeError("bus is closed")
        self._handle_error(error_mask)

    def send(self, frame: CanFrame) -> None:
        if self._closed:
            raise RuntimeError("bus is closed")
        stamped = CanFrame(
            arbitration_id=frame.arbitration_id,
            data=frame.data,
            timestamp=frame.timestamp or time.monotonic(),
            extended_id=frame.extended_id,
        )
        if self._log_enabled:
            self.frames.append(stamped)
        for cb in self._wildcard:
            cb(stamped)
        for cb in self._subscribers.get(stamped.arbitration_id, []):
            cb(stamped)

    def close(self) -> None:
        self._closed = True
        self._subscribers.clear()
        self._wildcard.clear()


class SocketCanBus(_BusErrors):
    """SocketCAN transport backed by python-can (unvalidated on hardware).

    Opens a python-can SocketCAN bus, supports per-COB-ID and wildcard
    subscription and dispatches received frames from a notifier thread; the
    master-side ``PhysicalCiA402Drive`` consumes it. Offline tests exercise
    dispatch with a fake notifier. No physical run has been recorded.
    Requires python-can and a configured interface.
    """

    def __init__(self, channel: str, bitrate: int = 500_000) -> None:
        super().__init__()
        try:
            import can  # type: ignore
        except ImportError as exc:  # pragma: no cover - depends on host
            raise RuntimeError(
                "python-can is required for the socketcan bus; "
                "install it (pip install python-can) or use --bus virtual"
            ) from exc
        self._can = can.Bus(
            interface="socketcan", channel=channel, bitrate=bitrate
        )
        self.name = f"socketcan:{channel}"
        self._notifier = None
        self._registering = False
        self._closed = False
        self._subscribers: dict[int, list[RxCallback]] = {}
        self._wildcard: list[RxCallback] = []

    @property
    def closed(self) -> bool:
        return self._closed

    def subscribe(self, arbitration_id: int, callback: RxCallback) -> None:
        """Register ``callback`` for frames with exactly ``arbitration_id``."""
        self._subscribers.setdefault(arbitration_id, []).append(callback)
        self._ensure_notifier()

    def subscribe_all(self, callback: RxCallback) -> None:
        """Register ``callback`` for every frame; starts the rx notifier once."""
        self._wildcard.append(callback)
        self._ensure_notifier()

    @contextmanager
    def defer_notifier(self) -> Iterator[None]:
        """Install all initial subscriptions before the first frame is dispatched."""
        outer = self._registering
        self._registering = True
        try:
            yield
        finally:
            self._registering = outer
        if self._subscribers or self._wildcard:
            self._ensure_notifier()

    def _ensure_notifier(self) -> None:
        if self._notifier is not None or self._registering:
            return
        import can  # type: ignore

        self._notifier = can.Notifier(self._can, [self._dispatch])

    def _dispatch(self, msg) -> None:
        # On error frames the identifier holds error classes. For example,
        # 0x82 would otherwise look like an emergency from CANopen node 2.
        if msg.is_error_frame:
            self._handle_error(msg.arbitration_id)
            return
        # An extended ID can alias a standard identifier. Out-of-range
        # identifiers and long payloads would raise and stop the notifier.
        if msg.is_extended_id or not 0 <= msg.arbitration_id <= 0x7FF or len(msg.data) > 8:
            return
        frame = self._to_frame(msg)
        for callback in list(self._wildcard):
            callback(frame)
        for callback in list(self._subscribers.get(frame.arbitration_id, [])):
            callback(frame)

    @staticmethod
    def _to_frame(msg) -> CanFrame:
        return CanFrame(
            arbitration_id=msg.arbitration_id,
            data=bytes(msg.data),
            timestamp=time.monotonic(),
            extended_id=msg.is_extended_id,
        )

    def send(self, frame: CanFrame) -> None:
        import can  # type: ignore

        msg = can.Message(
            arbitration_id=frame.arbitration_id,
            data=frame.data,
            is_extended_id=frame.extended_id,
            timestamp=frame.timestamp,
        )
        self._can.send(msg)

    def close(self) -> None:
        self._closed = True
        if self._notifier is not None:
            self._notifier.stop()
        self._can.shutdown()


def initial_subscriptions(bus: object) -> AbstractContextManager[None]:
    """Delay SocketCAN startup across all drives. Synchronous buses need no setup."""
    return bus.defer_notifier() if isinstance(bus, SocketCanBus) else nullcontext()


def open_bus(
    spec: str, bitrate: int = 500_000
) -> VirtualCanBus | SocketCanBus:
    """Open a bus from a spec string: ``virtual[:name]`` or ``socketcan:IFACE``."""
    if spec == "virtual" or spec.startswith("virtual:"):
        name = spec.split(":", 1)[1] if ":" in spec else "virtual0"
        return VirtualCanBus(name=name, log=True)
    if spec.startswith("socketcan:"):
        return SocketCanBus(spec.split(":", 1)[1], bitrate=bitrate)
    raise ValueError(f"unknown bus spec '{spec}' (expected virtual or socketcan:IFACE)")
