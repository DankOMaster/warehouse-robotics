"""CAN error classes must not be interpreted as CANopen identifiers."""
from __future__ import annotations

import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from valtoryn_drive import canopen as co
from valtoryn_drive.daemon import DriveDaemon, JointSpec
from valtoryn_drive.virtual_bus import SocketCanBus, VirtualCanBus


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
        state = daemon.snapshot()
        self.assertIn("bus-off", state["control_fault"])
        self.assertFalse(state["enabled"])
        self.assertEqual(state["drives"]["wheel"]["target_velocity"], 0.0)
        with self.assertRaisesRegex(ValueError, "bus-off"):
            daemon._enable_all()

    def test_bus_off_during_enable_cannot_leave_daemon_enabled(self):
        bus = VirtualCanBus()
        daemon = self.daemon(bus)
        writes = []
        bus.subscribe(co.RPDO1_BASE + 2, writes.append)
        bus.subscribe(co.NMT_COB_ID, lambda frame: bus.inject_error(0x40))
        with self.assertRaisesRegex(ValueError, "bus-off"):
            daemon._enable_all()
        self.assertEqual(writes, [])
        self.assertFalse(daemon._enabled)
        self.assertIn("bus-off", daemon.snapshot()["control_fault"])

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

        msg.is_error_frame = True
        msg.arbitration_id = 0x40 | 0x80
        receive(msg)
        self.assertEqual(bus.state, "bus_off")
        self.assertEqual(len(wildcard), 1)
