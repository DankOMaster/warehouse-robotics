"""CAN error classes must not be interpreted as CANopen identifiers."""
from __future__ import annotations

import threading
import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock, PropertyMock, patch

from valtoryn_drive import canopen as co
from valtoryn_drive.daemon import DriveDaemon, JointSpec
from valtoryn_drive.virtual_bus import SocketCanBus, VirtualCanBus
from valtoryn_drive.virtual_drive import DriveConfig, VirtualCiA402Drive


class BusErrorTests(unittest.TestCase):
    def daemon(self, bus, *, master=False):
        daemon = DriveDaemon(
            bus=bus,
            master=master,
            joints=[JointSpec(name="wheel", node_id=2)],
        )
        self.addCleanup(daemon.stop)
        return daemon

    def test_error_class_matching_node_two_emcy_is_not_a_drive_fault(self):
        bus = VirtualCanBus()
        daemon = self.daemon(bus, master=True)
        received = []
        bus.subscribe_all(received.append)
        self.assertEqual(bus.state, "ok")
        bus.inject_error(0x82)
        self.assertEqual(daemon.snapshot()["bus_state"], "error")
        self.assertIsNone(daemon.snapshot()["control_fault"])
        self.assertFalse(daemon.snapshot()["drives"]["wheel"]["fault"])
        self.assertEqual(received, [])

        bus.send(co.CanFrame(0x82, b"\x34\x12" + bytes(6)))
        self.assertEqual(len(received), 1)
        self.assertTrue(daemon.snapshot()["drives"]["wheel"]["fault"])
        self.assertEqual(daemon.snapshot()["drives"]["wheel"]["error_code"], 0x1234)

    def test_bus_off_latches_even_if_another_error_arrives_before_the_tick(self):
        bus = VirtualCanBus()
        daemon = self.daemon(bus)
        daemon._enable_all()
        daemon.apply_command({"wheel": 1.0})
        stopped = threading.Event()

        def observe(frame):
            if frame.data == co.encode_rpdo1(co.CW_QUICK_STOP, 0):
                stopped.set()

        bus.subscribe(co.RPDO1_BASE + 2, observe)
        bus.inject_error(0x40)
        bus.inject_error(0x82)
        self.assertEqual(bus.state, "bus_off")
        self.assertFalse(daemon.snapshot()["enabled"])
        with self.assertRaisesRegex(ValueError, "bus-off"):
            daemon._enable_all()
        with self.assertRaisesRegex(ValueError, "bus-off"):
            daemon.apply_command({"wheel": 1.0})
        daemon.start_control_loop()
        self.assertTrue(stopped.wait(2))
        # A healthy sample must not clear the stored control fault.
        with patch.object(VirtualCanBus, "state", new_callable=PropertyMock, return_value="ok"):
            state = daemon.snapshot()
            self.assertEqual(state["bus_state"], "ok")
            with self.assertRaisesRegex(ValueError, "bus-off"):
                daemon.apply_command({"wheel": 1.0})
        self.assertIn("bus-off", state["control_fault"])
        self.assertFalse(state["enabled"])
        self.assertEqual(state["drives"]["wheel"]["target_velocity"], 0.0)
        with self.assertRaisesRegex(ValueError, "bus-off"):
            daemon._enable_all()

    def test_bus_off_during_enable_cannot_leave_daemon_enabled(self):
        bus = VirtualCanBus()
        daemon = self.daemon(bus)
        writes = []
        network = []
        bus.subscribe(co.RPDO1_BASE + 2, writes.append)
        bus.subscribe(co.NMT_COB_ID, lambda frame: network.append(frame.data[0]))
        bus.subscribe(co.NMT_COB_ID, lambda frame: bus.inject_error(0x40))
        with self.assertRaisesRegex(ValueError, "bus-off"):
            daemon._enable_all()
        self.assertEqual(writes, [])
        self.assertEqual(network, [co.NMT_START, co.NMT_STOP])
        self.assertFalse(daemon._enabled)
        self.assertIn("bus-off", daemon.snapshot()["control_fault"])

    def test_master_stops_if_bus_off_interrupts_the_drive_start(self):
        bus = VirtualCanBus()
        slave = VirtualCiA402Drive(bus, DriveConfig(node_id=2, name="wheel"))
        daemon = self.daemon(bus, master=True)
        starts = 0
        words = []

        def interrupt(frame):
            nonlocal starts
            if frame.data[0] == co.NMT_START:
                starts += 1
                if starts == 2:  # the master has passed the daemon's outer check
                    bus.inject_error(0x40)
                    daemon._latch_control_fault(RuntimeError("CAN bus-off"))

        bus.subscribe(co.NMT_COB_ID, interrupt)
        bus.subscribe(co.RPDO1_BASE + 2, lambda f: words.append(int.from_bytes(f.data[:2], "little")))
        with self.assertRaisesRegex(ValueError, "bus-off"):
            daemon._enable_all()
        self.assertEqual(starts, 2)
        self.assertIn(co.CW_QUICK_STOP, words)
        self.assertEqual(words[-1], co.CW_DISABLE_VOLTAGE)
        self.assertNotIn(co.CW_SHUTDOWN, words)
        self.assertFalse(daemon.snapshot()["drives"]["wheel"]["enabled"])
        self.assertNotEqual(slave.state, co.CiA402State.OPERATION_ENABLED)

    def test_fault_during_the_last_enable_write_ends_with_a_stop(self):
        bus = VirtualCanBus()
        daemon = self.daemon(bus)

        def interrupt(frame):
            if frame.arbitration_id == co.RPDO1_BASE + 2 and frame.data == co.encode_rpdo1(
                co.CW_ENABLE_OPERATION, 0
            ):
                # Wildcard callbacks run before the simulated slave receives this frame.
                daemon._latch_control_fault(RuntimeError("tick failed"))

        bus.subscribe_all(interrupt)
        with self.assertRaisesRegex(ValueError, "tick failed"):
            daemon._enable_all()
        state = daemon.snapshot()
        self.assertFalse(state["enabled"])
        self.assertNotEqual(state["drives"]["wheel"]["state"], "operation_enabled")
        self.assertFalse(daemon._joints["wheel"]._nmt_operational)

    def test_waiting_command_cannot_restore_a_target_after_the_fault(self):
        bus = VirtualCanBus()
        daemon = self.daemon(bus)
        daemon._enable_all()
        daemon.apply_command({"wheel": 1.0})
        lock = daemon._lock

        @contextmanager
        def fault_first():
            # Let the control loop win the lock after the command's initial check.
            with patch.object(daemon, "_lock", lock):
                bus.inject_error(0x40)
                daemon._latch_control_fault(RuntimeError("CAN bus-off"))
            with lock:
                yield

        with patch.object(daemon, "_lock", fault_first()):
            reply = daemon._handle(b'{"type":"command","commands":{"wheel":2.0}}')
        self.assertEqual(reply["type"], "error")
        self.assertIn("bus-off", reply["error"])
        self.assertEqual(daemon.snapshot()["drives"]["wheel"]["target_velocity"], 0.0)
        self.assertFalse(daemon._motion_commanded)

    def test_snapshot_uses_one_bus_state_for_the_whole_reply(self):
        daemon = self.daemon(VirtualCanBus())
        daemon._enable_all()
        with patch.object(VirtualCanBus, "state", new_callable=PropertyMock) as state:
            state.side_effect = ["ok", "bus_off"]
            before = daemon.snapshot()
            self.assertEqual(before["bus_state"], "ok")
            self.assertTrue(before["enabled"])
            self.assertIsNone(before["control_fault"])
            after = daemon.snapshot()
            self.assertEqual(after["bus_state"], "bus_off")
            self.assertFalse(after["enabled"])
            self.assertIn("bus-off", after["control_fault"])

    def test_first_socketcan_frame_can_reach_the_last_drive(self):
        can = Mock()

        def start(_bus, callbacks):
            callbacks[0](SimpleNamespace(
                arbitration_id=co.EMCY_BASE + 3, data=b"\x34\x12" + bytes(6),
                is_extended_id=False, is_error_frame=False,
            ))
            return Mock()

        can.Notifier.side_effect = start
        with patch.dict("sys.modules", {"can": can}):
            bus = SocketCanBus("fake")
            daemon = DriveDaemon(
                bus=bus, joints=[JointSpec("left", 2), JointSpec("right", 3)],
                allow_physical_bus=True, allow_placeholder_eds=True,
            )
            self.addCleanup(daemon.stop)
            can.Notifier.assert_called_once()
            drives = daemon.snapshot()["drives"]
            self.assertEqual(drives["right"]["error_code"], 0x1234)
            self.assertFalse(drives["left"]["fault"])

    def test_socketcan_checks_the_error_flag_before_dispatch(self):
        can = Mock()
        with patch.dict("sys.modules", {"can": can}):
            bus = SocketCanBus("fake")
            self.addCleanup(bus.close)
            directed, wildcard = [], []
            bus.subscribe(0x82, directed.append)
            can.Notifier.assert_called_once()
            bus.subscribe_all(wildcard.append)
            can.Notifier.assert_called_once()
            receive = can.Notifier.call_args.args[1][0]

        msg = SimpleNamespace(
            arbitration_id=0x82, data=bytes(8), is_extended_id=False, is_error_frame=True
        )
        receive(msg)
        self.assertEqual(bus.state, "error")
        self.assertEqual((directed, wildcard), ([], []))
        msg.is_error_frame = False
        receive(msg)
        self.assertEqual(len(directed), 1)
        self.assertEqual(wildcard, directed)

        # An extended ID can be larger than 11 bits or match a real EMCY.
        # Neither one, nor a longer payload, may disrupt subsequent error handling.
        for arb_id, extended, length in ((0x1800, True, 8), (0x82, True, 8), (0x82, False, 12)):
            receive(SimpleNamespace(
                arbitration_id=arb_id, data=bytes(length), is_extended_id=extended, is_error_frame=False
            ))
        self.assertEqual(len(directed), 1)
        self.assertEqual(wildcard, directed)

        msg.is_error_frame = True
        msg.arbitration_id = 0x40 | 0x80
        receive(msg)
        self.assertEqual(bus.state, "bus_off")
        self.assertEqual(len(wildcard), 1)
