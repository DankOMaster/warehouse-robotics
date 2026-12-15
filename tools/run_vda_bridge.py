#!/usr/bin/env python3
"""Interactive VDA 5050 v3 / MQTT telemetry bridge over a real MQTT broker.

Connects :class:`valtoryn_facility.vda_mqtt.VdaMqttGateway` to a real MQTT
broker (such as Mosquitto, or the embedded pure-stdlib :class:`LocalMqttBroker`
with ``--local-broker``), runs the coordinator/simulator, publishes live VDA
5050 ``vehicleState`` telemetry, and optionally serves the HTTP fleet dashboard
plus an interactive master CLI for sending VDA orders and instant actions
(``startPause``, ``stopPause``, ``cancelOrder``, ``clearInstantActions``,
``stateRequest``).

Usage:
  # Connect to an external Mosquitto broker on 127.0.0.1:1883 with live sim + dashboard:
  python tools/run_vda_bridge.py --sim --http-port 8080 --interactive

  # Self-contained local demo using the built-in stdlib MQTT 3.1.1 broker:
  python tools/run_vda_bridge.py --local-broker --sim --http-port 8080 --interactive
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from valtoryn_facility.api import OrderService, make_server
from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.exporters import to_vda5050_order
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.mqtt_broker import LocalMqttBroker
from valtoryn_facility.sim import LiveSimController
from valtoryn_facility.state_io import load_state
from valtoryn_facility.vda_mqtt import (
    VDA_VERSION,
    VdaMqttGateway,
    instant_actions_topic,
    make_paho_client,
    order_topic,
)
from valtoryn_tooling.run_fleet_sim import build_fleet

DEFAULT_ROBOT_SERIALS = {"amr_01": "AMR-001", "amr_02": "AMR-002"}


def _iso_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def build_instant_actions_doc(
    manufacturer: str,
    serial_number: str,
    actions: list[dict[str, object]],
    header_id: int = 0,
) -> dict[str, object]:
    """Build a VDA 5050 v3 ``instantActions`` envelope."""
    return {
        "headerId": int(header_id),
        "timestamp": _iso_now(),
        "version": VDA_VERSION,
        "manufacturer": manufacturer,
        "serialNumber": serial_number,
        "instantActions": actions,
    }


def _interactive_loop(
    service: OrderService,
    gateway: VdaMqttGateway,
    broker_host: str,
    broker_port: int,
    manufacturer: str,
    robot_serials: dict[str, str],
    username: str | None = None,
    password: str | None = None,
    tls: dict[str, object] | None = None,
) -> None:
    master = make_paho_client(client_id=f"valtoryn-master-{uuid.uuid4().hex[:6]}")
    if username is not None:
        master.username_pw_set(username, password or "")
    if tls is not None:
        master.tls_set(**tls)
    master.connect(broker_host, broker_port)
    master.loop_start()
    seq = 0

    def next_seq() -> int:
        nonlocal seq
        seq += 1
        return seq

    print(
        "\nInteractive VDA 5050 Master REPL ready.\n"
        "Commands:\n"
        "  order <robot_id> <pickup> <dropoff> [order_id]\n"
        "  pause <robot_id>\n"
        "  resume <robot_id>\n"
        "  cancel <robot_id> [order_id]\n"
        "  clear <robot_id>\n"
        "  state <robot_id>\n"
        "  status\n"
        "  quit\n",
        flush=True,
    )

    try:
        while True:
            try:
                raw = input("vda> ").strip()
            except EOFError:
                break
            if not raw:
                continue
            parts = raw.split()
            cmd = parts[0].lower()
            if cmd in ("quit", "exit"):
                break
            if cmd == "status":
                for r in service.robots():
                    print(
                        f"  {r['robot_id']}: node={r['at_node']} avail={r['available']} "
                        f"paused={r['paused']} bat={r['battery']:.0%} held={bool(r['hold'])}"
                    )
                for o in service.orders():
                    print(
                        f"  {o['order_id']}: {o['state']} ({o['pickup_node']}->{o['dropoff_node']}) "
                        f"robot={o['robot_id'] or '-'}"
                    )
                continue

            if cmd == "order" and len(parts) >= 4:
                rid, pickup, dropoff = parts[1], parts[2], parts[3]
                sn = robot_serials.get(rid)
                if not sn:
                    print(f"unknown robot {rid!r}; expected {sorted(robot_serials)}")
                    continue
                route = service.facility.shortest_path(pickup, dropoff)
                if route is None:
                    print(f"no path between {pickup!r} and {dropoff!r}")
                    continue
                oid = parts[4] if len(parts) > 4 else f"vda-{next_seq():04d}"
                doc = to_vda5050_order(
                    service.facility,
                    oid,
                    route.node_ids,
                    header_id=next_seq(),
                    timestamp=_iso_now(),
                    manufacturer=manufacturer,
                    serial_number=sn,
                )
                master.publish(order_topic(manufacturer, sn), json.dumps(doc), qos=1)
                print(f"published VDA order {oid} -> {order_topic(manufacturer, sn)}")
                continue

            if cmd in ("pause", "resume", "cancel", "clear", "state") and len(parts) >= 2:
                rid = parts[1]
                sn = robot_serials.get(rid)
                if not sn:
                    print(f"unknown robot {rid!r}; expected {sorted(robot_serials)}")
                    continue
                n = next_seq()
                aid = f"ia-{n:04d}"
                if cmd == "pause":
                    action: dict[str, object] = {
                        "actionId": aid,
                        "actionType": "startPause",
                        "blockingType": "HARD",
                    }
                elif cmd == "resume":
                    action = {
                        "actionId": aid,
                        "actionType": "stopPause",
                        "blockingType": "HARD",
                    }
                elif cmd == "cancel":
                    action = {
                        "actionId": aid,
                        "actionType": "cancelOrder",
                        "blockingType": "HARD",
                    }
                    if len(parts) > 2:
                        action["actionParameters"] = [{"key": "orderId", "value": parts[2]}]
                elif cmd == "clear":
                    action = {
                        "actionId": aid,
                        "actionType": "clearInstantActions",
                        "blockingType": "NONE",
                    }
                else:
                    action = {
                        "actionId": aid,
                        "actionType": "stateRequest",
                        "blockingType": "NONE",
                    }
                doc = build_instant_actions_doc(manufacturer, sn, [action], header_id=n)
                topic = instant_actions_topic(manufacturer, sn)
                master.publish(topic, json.dumps(doc), qos=1)
                print(f"published {action['actionType']} ({aid}) -> {topic}")
                continue

            print("unknown or incomplete command")
    finally:
        master.loop_stop()
        master.disconnect()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--broker-host", default="127.0.0.1")
    parser.add_argument("--broker-port", type=int, default=1883)
    parser.add_argument(
        "--local-broker",
        action="store_true",
        help="start an embedded stdlib MQTT 3.1.1 TCP broker on --broker-host:--broker-port",
    )
    parser.add_argument("--username", default=None)
    parser.add_argument("--password", default=None)
    parser.add_argument("--tls-ca", type=Path, default=None, help="CA cert for MQTT TLS")
    parser.add_argument("--manufacturer", default="valtoryn")
    parser.add_argument("--facility", type=Path, default=None)
    parser.add_argument("--state-file", type=Path, default=None)
    parser.add_argument("--publish-interval", type=float, default=1.0)
    parser.add_argument("--sim", action="store_true", help="run LiveSimController")
    parser.add_argument("--http-port", type=int, default=None, help="optional dashboard HTTP port")
    parser.add_argument("--interactive", action="store_true", help="start interactive master REPL")
    args = parser.parse_args(argv)

    facility = load_facility(args.facility)
    if args.state_file is not None and args.state_file.exists():
        coordinator = load_state(facility, args.state_file)
    else:
        coordinator = FleetCoordinator(facility, build_fleet())

    sim_controller = LiveSimController(coordinator) if args.sim else None
    service = OrderService(
        facility,
        coordinator,
        clock=sim_controller.clock if sim_controller else None,
        state_path=str(args.state_file) if args.state_file else None,
        sim_controller=sim_controller,
    )
    if sim_controller is not None:
        sim_controller.attach_service(service)

    local_broker: LocalMqttBroker | None = None
    broker_host, broker_port = args.broker_host, args.broker_port
    if args.local_broker:
        local_broker = LocalMqttBroker(broker_host, broker_port)
        local_broker.start()
        broker_host, broker_port = local_broker.address
        print(f"local MQTT broker listening on {broker_host}:{broker_port}")

    robot_serials = {
        rid: DEFAULT_ROBOT_SERIALS.get(rid, rid.upper())
        for rid in sorted(coordinator.robots)
    }
    gateway = VdaMqttGateway(
        facility,
        service,
        robot_serials,
        manufacturer=args.manufacturer,
        client_factory=lambda: make_paho_client(client_id=f"valtoryn-gw-{uuid.uuid4().hex[:6]}"),
        on_error=lambda msg: print(f"[VDA-MQTT] {msg}", file=sys.stderr, flush=True),
        auto_dispatch=True,
    )
    tls_cfg = {"ca_certs": str(args.tls_ca)} if args.tls_ca else None
    gateway.connect(
        broker_host,
        broker_port,
        username=args.username,
        password=args.password,
        tls=tls_cfg,
    )
    print(f"VDA 5050 MQTT gateway connected to {broker_host}:{broker_port} ({robot_serials})")

    http_server = None
    http_thread = None
    if args.http_port is not None:
        http_server = make_server(service, host="127.0.0.1", port=args.http_port, log=None)
        http_thread = threading.Thread(target=http_server.serve_forever, daemon=True)
        http_thread.start()
        h, p = http_server.server_address[:2]
        print(f"fleet dashboard listening on http://{h}:{p}/")

    if sim_controller is not None:
        sim_controller.start()

    stop_pub = threading.Event()

    def _publisher() -> None:
        while not stop_pub.is_set():
            try:
                gateway.publish_all_states(sim_controller=sim_controller)
            except Exception as exc:
                print(f"[VDA-MQTT] state publish error: {exc}", file=sys.stderr)
            stop_pub.wait(max(0.1, args.publish_interval))

    pub_thread = threading.Thread(target=_publisher, daemon=True)
    pub_thread.start()

    try:
        if args.interactive:
            _interactive_loop(
                service,
                gateway,
                broker_host,
                broker_port,
                args.manufacturer,
                robot_serials,
                username=args.username,
                password=args.password,
                tls=tls_cfg,
            )
        else:
            while True:
                time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nshutting down VDA bridge")
    finally:
        stop_pub.set()
        pub_thread.join(timeout=2.0)
        if sim_controller is not None:
            sim_controller.stop()
        if http_server is not None:
            http_server.shutdown()
            http_server.server_close()
        if http_thread is not None:
            http_thread.join(timeout=2.0)
        gateway.close()
        if local_broker is not None:
            local_broker.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
