#!/usr/bin/env python3
"""Serve the WMS-facing order API skeleton over the reference facility.

Wraps `valtoryn_facility.api.OrderService` in its stdlib HTTP server, using the
same reference fleet and facility the coordination simulation uses. This is a
development/demonstration surface for the order contract (FR-F7): state lives in
memory unless ``--state-file`` is given, and the default bind is loopback.
Authentication is off unless ``--token``, ``--token-file`` or
``--credentials-file`` is given, and TLS is off unless ``--cert`` and ``--key``
are given together. It is not a production fleet-control service.

Order progress over HTTP follows the robot-gateway callbacks:

    POST /api/v1/orders                 submit (Idempotency-Key required)
    POST /api/v1/dispatch               dispatch whatever can start now
    POST /api/v1/robots/{id}/position   reached a node on the reserved route
    POST /api/v1/robots/{id}/completed  route finished
    POST /api/v1/orders/{id}/outcome    pick/drop confirmed, failed or ambiguous
    POST /api/v1/orders/{id}/verification   resolve an ambiguous outcome

Usage:
  python tools/serve_fleet_api.py
  python tools/serve_fleet_api.py --port 9000 --facility facilities/warehouse_ref.yaml
  python tools/serve_fleet_api.py --quiet
  python tools/serve_fleet_api.py --self-check --port 0  # serve, GET /health, exit
  python tools/serve_fleet_api.py --self-check --cert cert.pem --key key.pem  # over TLS

Then, for example:
  curl -s -X POST http://127.0.0.1:8080/api/v1/orders \
    -H 'Idempotency-Key: wms:3001:v1' -H 'Content-Type: application/json' \
    -d '{"order_id":"move-3001","task_type":"move_pallet",
         "required_capabilities":["navigation.autonomous","traffic.route_following"],
         "pickup_node":"pick_1","dropoff_node":"drop_1"}'
"""
from __future__ import annotations

import argparse
import json
import ssl
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

from valtoryn_facility.api import (  # noqa: E402
    API_PREFIX,
    FleetApiServer,
    OrderService,
    load_credentials_file,
    make_server,
    stderr_log,
)
from valtoryn_facility.auth_token import TokenError, resolve_token  # noqa: E402
from valtoryn_facility.coordinator import FleetCoordinator  # noqa: E402
from valtoryn_facility.facility_model import load_facility  # noqa: E402
from valtoryn_facility.sim import LiveSimController  # noqa: E402
from valtoryn_facility.state_io import load_state  # noqa: E402

from valtoryn_tooling.run_fleet_sim import build_fleet  # noqa: E402

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="bind address (default loopback)")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--facility", type=Path, default=None, help="facility document to serve")
    parser.add_argument(
        "--state-file",
        type=Path,
        default=None,
        help="persist coordinator state to this JSON file and reload it on start",
    )
    parser.add_argument("--quiet", action="store_true", help="do not log each request")
    parser.add_argument(
        "--token",
        default=None,
        help="DEPRECATED: bearer token on the command line leaks via the "
        "process list — use VALTORYN_API_TOKEN or --token-file instead",
    )
    parser.add_argument(
        "--token-file",
        type=Path,
        default=None,
        help="file containing the bearer token (first line, whitespace-trimmed)",
    )
    parser.add_argument(
        "--credentials-file",
        type=Path,
        default=None,
        help="JSON file of named credentials and scopes "
        '({"credentials": [{"name", "token", "scopes"}]}); replaces --token',
    )
    parser.add_argument("--cert", type=Path, default=None, help="TLS certificate file")
    parser.add_argument("--key", type=Path, default=None, help="TLS private key file")
    parser.add_argument(
        "--rate-limit",
        type=float,
        default=None,
        help="max requests/second per client (token bucket); omit to disable",
    )
    parser.add_argument(
        "--rate-limit-file",
        type=Path,
        default=None,
        help="persist rate-limit buckets to this JSON file (requires --rate-limit)",
    )
    parser.add_argument(
        "--audit-log",
        type=Path,
        default=None,
        help="append a JSON line per request to this file",
    )
    parser.add_argument(
        "--server-clock-only",
        action="store_true",
        help="reject client-supplied 'time' fields; use the service clock "
        "(recommended whenever clients are not fully trusted)",
    )
    parser.add_argument(
        "--allow-unchecksummed-state",
        action="store_true",
        help="one-time migration: accept a --state-file written before state "
        "checksums existed (it is re-written with a checksum on the next save)",
    )
    parser.add_argument(
        "--max-terminal-orders",
        type=int,
        default=None,
        help="retention: keep at most this many finished orders (and their "
        "idempotency keys); default keeps everything",
    )
    parser.add_argument(
        "--self-check",
        action="store_true",
        help="serve briefly, request /health over loopback, then exit",
    )
    parser.add_argument(
        "--sim",
        action="store_true",
        help="run a background FleetSimulator loop so dispatched orders execute in real time",
    )
    parser.add_argument(
        "--sim-speed",
        type=float,
        default=1.0,
        help="simulation speed multiplier when --sim is enabled (0.25..10.0, default 1.0)",
    )
    parser.add_argument(
        "--robots",
        type=int,
        default=None,
        help="number of robots in the initial fleet (1..30; defaults to 6 on warehouse-ai-2, 3 on dual-charger, else 2)",
    )
    parser.add_argument(
        "--avoid-occupied",
        action="store_true",
        help="treat idle robots' current nodes as blocked when routing (auto-enabled for 3-robot fleets)",
    )
    parser.add_argument(
        "--history-db",
        type=Path,
        default=None,
        help="optional SQLite database path for historical shift replay & CSV/JSON export (default: in-memory)",
    )
    args = parser.parse_args(argv)

    try:
        token, token_warnings = resolve_token(args.token, args.token_file)
    except TokenError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    for warning in token_warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    credentials = None
    if args.credentials_file is not None:
        if token is not None:
            print(
                "ERROR: use either --credentials-file or a single bearer token, not both",
                file=sys.stderr,
            )
            return 1
        try:
            credentials = load_credentials_file(args.credentials_file)
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
    if (args.cert is None) != (args.key is None):
        print("ERROR: --cert and --key must be given together", file=sys.stderr)
        return 1

    facility = load_facility(args.facility)
    if args.state_file is not None and args.state_file.exists():
        coordinator = load_state(
            facility,
            args.state_file,
            allow_unchecksummed=args.allow_unchecksummed_state,
        )
        print(f"restored coordinator state from {args.state_file}")
    else:
        fleet = build_fleet()
        num_robots = args.robots
        if num_robots is None:
            if facility.name == "warehouse-ai-2":
                num_robots = 6
            else:
                num_robots = (
                    3 if len(facility.assets_of_type("charging_station")) > 1 else 2
                )
        if not 1 <= num_robots <= 30:
            print("ERROR: --robots must be between 1 and 30", file=sys.stderr)
            return 1
        avoid_occupied = args.avoid_occupied or num_robots >= 3
        if num_robots >= 3:
            from valtoryn_facility.coordinator import RobotState

            if "amr_03" not in fleet and num_robots == 3:
                start_node = (
                    "charge_east"
                    if "charge_east" in facility.nodes
                    else ("east_c" if "east_c" in facility.nodes else next(iter(facility.nodes)))
                )
                fleet["amr_03"] = RobotState(
                    robot_id="amr_03",
                    at_node=start_node,
                    capabilities=dict(fleet["amr_02"].capabilities),
                    battery=0.92,
                )
            elif num_robots > 3:
                caps = dict(fleet["amr_01"].capabilities)
                spawn_nodes = sorted(
                    facility.nodes.values(),
                    key=lambda n: (
                        0 if n.node_type == "charging" else (1 if n.node_type == "junction" else 2),
                        n.id,
                    ),
                )
                fleet = {
                    f"amr_{i + 1:02d}": RobotState(
                        robot_id=f"amr_{i + 1:02d}",
                        at_node=spawn_nodes[i % len(spawn_nodes)].id,
                        capabilities=dict(caps),
                        battery=round(0.75 + 0.25 * ((i % 5) / 4.0), 2),
                    )
                    for i in range(num_robots)
                }
        coordinator = FleetCoordinator(
            facility, fleet, avoid_occupied_nodes=avoid_occupied
        )
    sim_controller = None
    if args.sim:
        if not 0.25 <= args.sim_speed <= 10.0:
            print("ERROR: --sim-speed must be between 0.25 and 10.0", file=sys.stderr)
            return 1
        sim_controller = LiveSimController(
            coordinator, speed=args.sim_speed, resolve_deadlocks=True
        )
    service = OrderService(
        facility,
        coordinator,
        clock=sim_controller.clock if sim_controller else None,
        state_path=str(args.state_file) if args.state_file else None,
        allow_client_time=not args.server_clock_only,
        max_terminal_orders=args.max_terminal_orders,
        sim_controller=sim_controller,
        history_db=args.history_db,
    )
    if sim_controller is not None:
        sim_controller.attach_service(service)

    try:
        server = make_server(
            service,
            host=args.host,
            port=args.port,
            log=None if args.quiet else stderr_log,
            auth_token=token,
            certfile=str(args.cert) if args.cert else None,
            keyfile=str(args.key) if args.key else None,
            rate_limit=args.rate_limit,
            rate_limit_path=args.rate_limit_file,
            audit_log_path=args.audit_log,
            credentials=credentials,
        )
    except OSError as exc:
        print(f"ERROR: cannot bind {args.host}:{args.port}: {exc}", file=sys.stderr)
        return 1

    if args.self_check:
        return _self_check(server, cert=args.cert, configured_host=args.host)

    host, port = server.server_address[:2]
    print(f"facility : {facility.name} (map version {facility.facility_map_version})")
    print(f"robots   : {', '.join(sorted(coordinator.robots))}")
    scheme = "https" if args.cert else "http"
    print(f"listening: {scheme}://{host}:{port}{API_PREFIX}")
    print(f"dashboard: {scheme}://{host}:{port}/")
    print(f"3d twin  : {scheme}://{host}:{port}/twin")
    print(f"wms      : {scheme}://{host}:{port}/wms")
    if sim_controller is not None:
        print(f"sim      : enabled (speed={args.sim_speed}x, dt={sim_controller.simulator.dt}s)")
    if credentials:
        described = ", ".join(
            f"{c.name} ({' '.join(sorted(c.scopes))})" for c in credentials
        )
        print(f"auth     : credentials {described} (except /health)")
    elif token:
        print("auth     : bearer token required (except /health)")
    else:
        print("auth     : off (--token, --token-file or --credentials-file turn it on)")
    if args.cert:
        print(f"tls      : {args.cert} / {args.key}")
    else:
        print("tls      : off (--cert and --key turn it on)")
    print("endpoints: /health /facility /facility/map /dashboard/state /audit")
    print("           /orders /orders/{id} /orders/{id}/outcome")
    print("           /orders/{id}/verification /dispatch /robots /robots/{id}")
    print("           /robots/{id}/position /robots/{id}/completed")
    print("           /robots/{id}/connectivity /robots/{id}/telemetry")
    print("           /robots/{id}/hold/clear /snapshot /sim/control")
    if args.state_file:
        print(f"state    : persisted to {args.state_file}")
    else:
        print("state    : in-memory only (--state-file persists it)")
    if args.history_db:
        print(f"history  : {args.history_db}")
    print("this is a development surface, not a service contract")
    if sim_controller is not None:
        sim_controller.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nshutting down")
    finally:
        if sim_controller is not None:
            sim_controller.stop()
        server.server_close()
    return 0


# The web pages the server must serve from wherever it runs, in a checkout and in the
# container image. ``/wms`` reads a file outside the Python package, so a layout that
# leaves it out would otherwise only show up when someone opens the page.
SELF_CHECK_PAGES = ("/", "/wms", "/twin")


def _self_check_host(configured: str | None, bound: str) -> str:
    """The name the check connects to, chosen so a certificate can match it.

    A wildcard bind is not a name any certificate can carry, so the loopback of the same
    address family is used. Any other bind keeps the host the operator configured, which is
    the name a certificate is issued for; using the resolved address instead would reject a
    perfectly valid certificate.
    """
    wildcard = ("", "0.0.0.0", "::")
    if (configured or "") in wildcard or bound in wildcard:
        return "::1" if ":" in (configured or bound) else "127.0.0.1"
    return configured or bound


def _self_check(
    server: FleetApiServer,
    cert: Path | None = None,
    configured_host: str | None = None,
) -> int:
    """Serve on loopback, request /health and each dashboard page, report real codes.

    With ``cert`` the requests go over TLS and the certificate is verified with hostname
    checking on, so the check proves the server presents a certificate a client would accept.
    The given file is trusted *in addition to* the system roots: a self-signed certificate
    works, and so does a CA-issued one, without either turning verification off.
    """
    ok = True
    context = None
    if cert:
        # Built before the server thread starts: an unreadable or unusable certificate must
        # not leave a thread and a listening socket behind.
        try:
            context = ssl.create_default_context()
            context.load_verify_locations(cafile=str(cert))
        except (OSError, ssl.SSLError) as exc:
            print(f"self-check: cannot use {cert} as a trust anchor: {exc}")
            return 1
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        bound_host, port = server.server_address[:2]
        host = _self_check_host(configured_host, str(bound_host))
        host_part = f"[{host}]" if ":" in host else host
        scheme = "https" if cert else "http"
        base = f"{scheme}://{host_part}:{port}"
        try:
            with urllib.request.urlopen(
                f"{base}{API_PREFIX}/health", timeout=10, context=context
            ) as response:
                payload = json.loads(response.read())
                status = response.status
            print(f"self-check: GET {API_PREFIX}/health -> {status} ({payload.get('status')})")
            ok = status == 200 and payload.get("status") == "ok"
        except urllib.error.HTTPError as exc:
            print(f"self-check: GET {API_PREFIX}/health -> {exc.code}")
            ok = False
        except (urllib.error.URLError, ssl.SSLError, OSError) as exc:
            print(f"self-check: GET {API_PREFIX}/health failed: {exc}")
            return 1
        for page in SELF_CHECK_PAGES:
            try:
                with urllib.request.urlopen(
                    f"{base}{page}", timeout=10, context=context
                ) as response:
                    page_status = response.status
                    html = response.headers.get("Content-Type", "").startswith("text/html")
                    body = response.read(64).lstrip().lower()
            except urllib.error.HTTPError as exc:
                page_status, html, body = exc.code, False, b""
            except (urllib.error.URLError, ssl.SSLError, OSError):
                page_status, html, body = 0, False, b""
            page_ok = page_status == 200 and html and body.startswith(b"<!doctype html")
            print(f"self-check: GET {page} -> {page_status} ({'html' if page_ok else 'NOT a page'})")
            ok = ok and page_ok
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
