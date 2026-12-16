#!/usr/bin/env python3
"""Integration smoke check for VdaMqttGateway against an external MQTT broker (e.g. Mosquitto)."""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from pathlib import Path

from typing import Any

import jsonschema

from valtoryn_facility.api import OrderService
from valtoryn_facility.coordinator import FleetCoordinator, OrderState
from valtoryn_facility.exporters import to_vda5050_order
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.vda_mqtt import (
    VdaMqttGateway,
    instant_actions_topic,
    make_paho_client,
    order_topic,
)
from valtoryn_tooling.run_fleet_sim import build_fleet

ROOT = Path(__file__).resolve().parent.parent
STATE_SCHEMA = json.loads(
    (ROOT / "schemas" / "vda5050" / "state.schema.json").read_text(encoding="utf-8")
)


def _wait_until(predicate, timeout: float = 8.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return False


def run_smoke(host: str, port: int, timeout: float = 10.0) -> int:
    facility = load_facility()
    coord = FleetCoordinator(facility, build_fleet())
    service = OrderService(facility, coord)

    received: list[tuple[str, dict]] = []
    lock = threading.Lock()
    master: Any = make_paho_client(client_id="ci-mosquitto-master")
    master_ready = threading.Event()

    def on_connect(client, userdata, flags, rc, props=None):
        client.subscribe("vda5050/v3/valtoryn/AMR-001/#", qos=1)
        master_ready.set()

    def on_message(client, userdata, msg):
        with lock:
            received.append((msg.topic, json.loads(msg.payload.decode("utf-8"))))

    master.on_connect = on_connect
    master.on_message = on_message
    master.connect(host, port)
    master.loop_start()
    if not master_ready.wait(timeout=timeout):
        master.loop_stop()
        print("ERROR: master client failed to connect to broker", file=sys.stderr)
        return 1

    gateway = VdaMqttGateway(
        facility,
        service,
        {"amr_01": "AMR-001"},
        client_factory=lambda: make_paho_client(client_id="ci-mosquitto-gw"),
        auto_dispatch=True,
    )
    gateway.connect(host, port)

    try:
        if not _wait_until(
            lambda: any(
                t.endswith("/connection") and d.get("connectionState") == "ONLINE"
                for t, d in received
            ),
            timeout=timeout,
        ):
            print("ERROR: did not observe ONLINE connection message", file=sys.stderr)
            return 1

        route = facility.shortest_path("pick_1", "drop_1")
        if route is None:
            print("ERROR: no reference route pick_1 -> drop_1", file=sys.stderr)
            return 1
        order_doc = to_vda5050_order(
            facility,
            "mosquitto-smoke-1",
            route.node_ids,
            manufacturer="valtoryn",
            serial_number="AMR-001",
        )
        master.publish(order_topic("valtoryn", "AMR-001"), json.dumps(order_doc), qos=1)
        if not _wait_until(
            lambda: coord.has_order("mosquitto-smoke-1")
            and coord.order("mosquitto-smoke-1").state is OrderState.IN_PROGRESS,
            timeout=timeout,
        ):
            print("ERROR: order did not enter IN_PROGRESS over Mosquitto", file=sys.stderr)
            return 1

        # Trigger stateRequest and cancelOrder instant actions, validate published VDA state.
        ia_payload = {
            "headerId": 1,
            "timestamp": "2026-12-16T00:00:00.000Z",
            "version": "3.0.0",
            "manufacturer": "valtoryn",
            "serialNumber": "AMR-001",
            "instantActions": [
                {"actionId": "ia-1", "actionType": "stateRequest"},
                {"actionId": "ia-2", "actionType": "cancelOrder"},
            ],
        }
        master.publish(
            instant_actions_topic("valtoryn", "AMR-001"),
            json.dumps(ia_payload),
            qos=1,
        )
        if not _wait_until(
            lambda: coord.order("mosquitto-smoke-1").state is OrderState.CANCELLED,
            timeout=timeout,
        ):
            print("ERROR: cancelOrder did not cancel order over Mosquitto", file=sys.stderr)
            return 1

        if not _wait_until(
            lambda: any(t.endswith("/state") for t, _ in received),
            timeout=timeout,
        ):
            print("ERROR: no VDA 5050 state message observed", file=sys.stderr)
            return 1

        last_state = next(d for t, d in reversed(received) if t.endswith("/state"))
        jsonschema.validate(last_state, STATE_SCHEMA)
    finally:
        gateway.close()
        _wait_until(
            lambda: any(
                t.endswith("/connection") and d.get("connectionState") == "OFFLINE"
                for t, d in received
            ),
            timeout=3.0,
        )
        master.loop_stop()
        master.disconnect()

    print(f"Mosquitto VDA 5050 smoke check passed ({len(received)} MQTT messages observed).")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=1883)
    parser.add_argument("--timeout", type=float, default=10.0)
    args = parser.parse_args(argv)
    return run_smoke(args.host, args.port, timeout=args.timeout)


if __name__ == "__main__":
    sys.exit(main())
