#!/usr/bin/env python3
"""Tests for VDA 5050 instant actions and live TCP MQTT broker integration."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

import jsonschema

from tests.test_vda_mqtt import InboundOrderTest, make_gateway
from valtoryn_facility.api import API_PREFIX, OrderService, make_server
from valtoryn_facility.coordinator import FleetCoordinator, OrderState
from valtoryn_facility.exporters import to_vda5050_order
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.mqtt_broker import LocalMqttBroker
from valtoryn_facility.sim import LiveSimController
from valtoryn_facility.state_io import load_state, save_state
from valtoryn_facility.vda_mqtt import (
    VdaMqttGateway,
    instant_actions_topic,
    make_paho_client,
    order_topic,
    state_topic,
)
from valtoryn_tooling.run_fleet_sim import MOVE_CAPABILITIES, build_fleet

ROOT = Path(__file__).resolve().parent.parent
STATE_SCHEMA = json.loads(
    (ROOT / "schemas" / "vda5050" / "state.schema.json").read_text(encoding="utf-8")
)
try:
    HAS_PAHO = importlib.util.find_spec("paho.mqtt.client") is not None
except ModuleNotFoundError:
    HAS_PAHO = False


def _ia_doc(serial: str, actions: list[dict]) -> dict:
    return {
        "headerId": 1,
        "timestamp": "2026-12-15T05:00:00.000Z",
        "version": "3.0.0",
        "manufacturer": "valtoryn",
        "serialNumber": serial,
        "instantActions": actions,
    }


class InstantActionsTests(unittest.TestCase):
    def test_start_pause_stop_pause_and_cancel_order_and_schema(self) -> None:
        gateway, client, service = make_gateway()
        gateway.connect("broker", 1883)

        vda_order = InboundOrderTest()._order(orderId="vda-ia-1")
        client.inject(order_topic("valtoryn", "AMR-001"), vda_order)
        service.dispatch({})
        self.assertEqual(service.order("vda-ia-1")["state"], OrderState.IN_PROGRESS.value)

        # startPause keeps route reservations and marks paused=True in state
        client.inject(
            instant_actions_topic("valtoryn", "AMR-001"),
            _ia_doc("AMR-001", [{"actionId": "p1", "actionType": "startPause"}]),
        )
        self.assertTrue(service.robot("amr_01")["paused"])
        self.assertTrue(service.coordinator.node_owner)
        states = [
            json.loads(p)
            for t, p in client.published
            if t == state_topic("valtoryn", "AMR-001")
        ]
        self.assertTrue(states[-1]["paused"])
        self.assertFalse(states[-1]["driving"])
        self.assertEqual(states[-1]["instantActionStates"][-1]["actionStatus"], "FINISHED")
        jsonschema.validate(states[-1], STATE_SCHEMA)

        # stopPause resumes
        client.inject(
            instant_actions_topic("valtoryn", "AMR-001"),
            _ia_doc("AMR-001", [{"actionId": "p2", "actionType": "stopPause"}]),
        )
        self.assertFalse(service.robot("amr_01")["paused"])
        states = [
            json.loads(p)
            for t, p in client.published
            if t == state_topic("valtoryn", "AMR-001")
        ]
        self.assertFalse(states[-1]["paused"])
        self.assertTrue(states[-1]["driving"])

        # cancelOrder cancels active order and frees reservations
        client.inject(
            instant_actions_topic("valtoryn", "AMR-001"),
            _ia_doc("AMR-001", [{"actionId": "c1", "actionType": "cancelOrder"}]),
        )
        self.assertEqual(service.order("vda-ia-1")["state"], OrderState.CANCELLED.value)
        self.assertEqual(service.coordinator.node_owner, {})
        self.assertEqual(service.coordinator.edge_owner, {})
        self.assertTrue(service.robot("amr_01")["available"])

        # clearInstantActions clears recorded instantActionStates
        client.inject(
            instant_actions_topic("valtoryn", "AMR-001"),
            _ia_doc("AMR-001", [{"actionId": "clr", "actionType": "clearInstantActions"}]),
        )
        states = [
            json.loads(p)
            for t, p in client.published
            if t == state_topic("valtoryn", "AMR-001")
        ]
        self.assertEqual(states[-1]["instantActionStates"], [])

    def test_cancel_order_for_another_vehicle_fails_closed(self) -> None:
        gateway, client, service = make_gateway()
        errors: list[str] = []
        gateway._on_error = errors.append
        gateway.connect("broker", 1883)

        client.inject(
            order_topic("valtoryn", "AMR-001"),
            InboundOrderTest()._order(orderId="vda-amr1"),
        )
        service.dispatch({})
        client.inject(
            instant_actions_topic("valtoryn", "AMR-002"),
            _ia_doc(
                "AMR-002",
                [
                    {
                        "actionId": "c-wrong",
                        "actionType": "cancelOrder",
                        "actionParameters": [{"key": "orderId", "value": "vda-amr1"}],
                    }
                ],
            ),
        )
        self.assertEqual(service.order("vda-amr1")["state"], OrderState.IN_PROGRESS.value)
        self.assertTrue(any("belongs to" in e for e in errors), errors)
        states = [
            json.loads(p)
            for t, p in client.published
            if t == state_topic("valtoryn", "AMR-002")
        ]
        self.assertEqual(states[-1]["instantActionStates"][0]["actionStatus"], "FAILED")

    def test_pause_and_cancelled_persist_across_state_io_roundtrip(self) -> None:
        facility = load_facility()
        coord = FleetCoordinator(facility, build_fleet())
        service = OrderService(facility, coord, clock=lambda: 1.0)
        service.submit_order(
            {
                "order_id": "ord-c",
                "task_type": "move_pallet",
                "required_capabilities": list(MOVE_CAPABILITIES),
                "pickup_node": "pick_1",
                "dropoff_node": "drop_1",
            },
            "k-c",
        )
        service.dispatch({})
        service.pause_robot("amr_01", {})
        service.cancel_order("ord-c", {})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            save_state(coord, path)
            restored = load_state(facility, path)
        self.assertIn("amr_01", restored.paused)
        self.assertEqual(restored.order("ord-c").state, OrderState.CANCELLED)

    def test_http_pause_resume_and_cancel_endpoints(self) -> None:
        import urllib.request

        facility = load_facility()
        coord = FleetCoordinator(facility, build_fleet())
        service = OrderService(facility, coord, clock=lambda: 0.0)
        server = make_server(service, host="127.0.0.1", port=0, log=None)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        host, port = server.server_address[:2]
        base = f"http://{host}:{port}{API_PREFIX}"
        try:
            def post(path, body, hdrs=None):
                req = urllib.request.Request(
                    base + path,
                    data=json.dumps(body).encode(),
                    method="POST",
                    headers={"Content-Type": "application/json", **(hdrs or {})},
                )
                with urllib.request.urlopen(req, timeout=10) as r:
                    return r.status, json.loads(r.read())

            st, _ = post(
                "/orders",
                {
                    "order_id": "http-c1",
                    "task_type": "move_pallet",
                    "required_capabilities": list(MOVE_CAPABILITIES),
                    "pickup_node": "pick_1",
                    "dropoff_node": "drop_1",
                },
                {"Idempotency-Key": "k-http-c1"},
            )
            self.assertEqual(st, 201)
            post("/dispatch", {})
            st, r = post("/robots/amr_01/pause", {})
            self.assertEqual(st, 200)
            self.assertTrue(r["paused"])
            st, r = post("/robots/amr_01/resume", {})
            self.assertEqual(st, 200)
            self.assertFalse(r["paused"])
            st, o = post("/orders/http-c1/cancel", {})
            self.assertEqual(st, 200)
            self.assertEqual(o["state"], OrderState.CANCELLED.value)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


@unittest.skipUnless(HAS_PAHO, "paho-mqtt is not installed")
class LiveTcpBrokerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.broker = LocalMqttBroker("127.0.0.1", 0)
        self.broker.start()
        self.host, self.port = self.broker.address

    def tearDown(self) -> None:
        self.broker.stop()

    def _wait_until(self, predicate, timeout: float = 5.0) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate():
                return
            time.sleep(0.05)
        self.fail("timed out waiting for MQTT condition")

    def test_real_paho_tcp_order_pause_resume_cancel_and_lwt(self) -> None:
        facility = load_facility()
        coord = FleetCoordinator(facility, build_fleet())
        sim = LiveSimController(coord, dt=0.25, speed=2.0)
        service = OrderService(facility, coord, clock=sim.clock, sim_controller=sim)
        sim.attach_service(service)

        gateway = VdaMqttGateway(
            facility,
            service,
            {"amr_01": "AMR-001"},
            client_factory=lambda: make_paho_client(client_id="gw-amr1"),
            auto_dispatch=True,
        )

        received: list[tuple[str, dict]] = []
        recv_lock = threading.Lock()
        master = make_paho_client(client_id="test-master")
        master_connected = threading.Event()

        def on_connect(client, userdata, flags, rc, props=None):
            client.subscribe("vda5050/v3/valtoryn/AMR-001/#", qos=1)
            master_connected.set()

        def on_message(client, userdata, msg):
            with recv_lock:
                received.append((msg.topic, json.loads(msg.payload.decode("utf-8"))))

        master.on_connect = on_connect
        master.on_message = on_message
        master.connect(self.host, self.port)
        master.loop_start()
        self.assertTrue(master_connected.wait(timeout=5.0))

        gateway.connect(self.host, self.port)
        self._wait_until(
            lambda: any(
                t.endswith("/connection") and d.get("connectionState") == "ONLINE"
                for t, d in received
            )
        )

        # Publish a real VDA 5050 v3 order over TCP
        route = facility.shortest_path("pick_1", "drop_1")
        assert route is not None
        order_doc = to_vda5050_order(
            facility,
            "live-vda-1",
            route.node_ids,
            manufacturer="valtoryn",
            serial_number="AMR-001",
        )
        master.publish(order_topic("valtoryn", "AMR-001"), json.dumps(order_doc), qos=1)
        self._wait_until(
            lambda: coord.has_order("live-vda-1")
            and coord.order("live-vda-1").state is OrderState.IN_PROGRESS
        )

        # Pause over MQTT
        master.publish(
            instant_actions_topic("valtoryn", "AMR-001"),
            json.dumps(_ia_doc("AMR-001", [{"actionId": "p1", "actionType": "startPause"}])),
            qos=1,
        )
        self._wait_until(lambda: "amr_01" in coord.paused)
        sim.step_many(4)
        # Verify state message published with paused=True and valid schema
        self._wait_until(
            lambda: any(
                t.endswith("/state") and d.get("paused") is True for t, d in received
            )
        )
        paused_state = next(
            d for t, d in reversed(received) if t.endswith("/state") and d.get("paused")
        )
        jsonschema.validate(paused_state, STATE_SCHEMA)

        # Resume and cancel over MQTT
        master.publish(
            instant_actions_topic("valtoryn", "AMR-001"),
            json.dumps(
                _ia_doc(
                    "AMR-001",
                    [
                        {"actionId": "p2", "actionType": "stopPause"},
                        {"actionId": "c1", "actionType": "cancelOrder"},
                    ],
                )
            ),
            qos=1,
        )
        self._wait_until(
            lambda: "amr_01" not in coord.paused
            and coord.order("live-vda-1").state is OrderState.CANCELLED
        )

        # Clean close announces OFFLINE
        gateway.close()
        self._wait_until(
            lambda: any(
                t.endswith("/connection") and d.get("connectionState") == "OFFLINE"
                for t, d in received
            )
        )

        # Verify Last-Will CONNECTIONBROKEN when a client drops TCP abruptly
        drop_gw = VdaMqttGateway(
            facility,
            service,
            {"amr_02": "AMR-002"},
            client_factory=lambda: make_paho_client(client_id="gw-amr2"),
        )
        master.subscribe("vda5050/v3/valtoryn/AMR-002/connection", qos=1)
        drop_gw.connect(self.host, self.port)
        self._wait_until(
            lambda: any(
                t.endswith("/AMR-002/connection") and d.get("connectionState") == "ONLINE"
                for t, d in received
            )
        )
        # Force-close underlying paho socket without sending DISCONNECT
        sock = drop_gw._client.socket()
        if isinstance(sock, socket.socket):
            sock.close()
        drop_gw._client.loop_stop()
        self._wait_until(
            lambda: any(
                t.endswith("/AMR-002/connection")
                and d.get("connectionState") == "CONNECTIONBROKEN"
                for t, d in received
            )
        )

        master.loop_stop()
        master.disconnect()


@unittest.skipUnless(HAS_PAHO, "paho-mqtt is not installed")
class RunVdaBridgeToolTests(unittest.TestCase):
    """``tools/run_vda_bridge.py --local-broker`` end to end, as a user would run it."""

    def test_the_bridge_publishes_vehicle_state_over_its_own_broker_and_stops_cleanly(self) -> None:
        env = {**os.environ, "PYTHONUNBUFFERED": "1"}
        proc = subprocess.Popen(
            [sys.executable, str(ROOT / "tools" / "run_vda_bridge.py"), "--local-broker",
             "--broker-port", "0", "--sim", "--publish-interval", "0.2"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, cwd=ROOT,
        )
        lines: list[str] = []
        reader = threading.Thread(target=lambda: lines.extend(iter(proc.stdout.readline, "")), daemon=True)
        reader.start()
        master = None
        try:
            port = None
            deadline = time.monotonic() + 30
            while port is None and time.monotonic() < deadline:
                for line in list(lines):
                    match = re.search(r"local MQTT broker listening on [\d.]+:(\d+)", line)
                    if match:
                        port = int(match.group(1))
                time.sleep(0.1)
            self.assertIsNotNone(port, "the bridge never reported its broker port:\n" + "".join(lines))

            states: list[dict] = []
            lock = threading.Lock()
            master = make_paho_client(client_id="bridge-test-master")
            master.on_connect = lambda c, u, f, rc, props=None: c.subscribe("vda5050/v3/valtoryn/+/state", qos=1)

            def on_message(client, userdata, msg):
                with lock:
                    states.append(json.loads(msg.payload.decode("utf-8")))

            master.on_message = on_message
            master.connect("127.0.0.1", port)
            master.loop_start()

            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                with lock:
                    if len({s.get("serialNumber") for s in states}) >= 2:
                        break
                time.sleep(0.1)
            with lock:
                serials = {s.get("serialNumber") for s in states}
                sample = states[0] if states else {}
            self.assertGreaterEqual(len(serials), 2, "state from the fleet did not arrive:\n" + "".join(lines))
            jsonschema.validate(sample, STATE_SCHEMA)

            proc.send_signal(signal.SIGINT)
            self.assertEqual(proc.wait(timeout=20), 0, "".join(lines))
            reader.join(timeout=3)
            self.assertIn("shutting down VDA bridge", "".join(lines))
        finally:
            if master is not None:
                master.loop_stop()
                master.disconnect()
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            reader.join(timeout=3)
            proc.stdout.close()


if __name__ == "__main__":
    unittest.main()
