#!/usr/bin/env python3
"""Reproducible benchmark for digital-twin sync, SQLite replay, multi-warehouse
isolation summaries, and layout validation.

Writes machine-readable output to ``generated/twin_platform_benchmark.json``.
"""
from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path

from valtoryn_facility.coordinator import FleetCoordinator
from valtoryn_facility.dispatch import RobotState
from valtoryn_facility.facility_model import load_facility
from valtoryn_facility.layout_editor import validate_layout
from valtoryn_facility.order_service import OrderService
from valtoryn_facility.replay_sessions import SessionReplayStore
from valtoryn_facility.sim import LiveSimController
from valtoryn_facility.twin_core import DEFAULT_ROBOT_CAPS
from valtoryn_facility.twin_sync import TwinSyncEngine
from valtoryn_facility.warehouse_registry import WarehouseRegistry

ROOT = Path(__file__).resolve().parents[1]


def _pcts(samples_ms: list[float]) -> dict[str, float]:
    s = sorted(samples_ms)
    if not s:
        return {"p50_ms": 0.0, "p95_ms": 0.0, "p99_ms": 0.0, "mean_ms": 0.0}

    def pick(q: float) -> float:
        idx = min(len(s) - 1, max(0, int(round(q * len(s) + 0.5)) - 1))
        return round(s[idx], 4)

    return {
        "p50_ms": pick(0.50),
        "p95_ms": pick(0.95),
        "p99_ms": pick(0.99),
        "mean_ms": round(sum(s) / len(s), 4),
    }


def _make_service(map_path: Path, robot_count: int) -> OrderService:
    facility = load_facility(map_path)
    spawns = sorted(facility.nodes.values(), key=lambda n: (0 if n.node_type == "charging" else 1, n.id))
    robots = {
        f"amr_{i + 1:02d}": RobotState(
            robot_id=f"amr_{i + 1:02d}",
            at_node=spawns[i % len(spawns)].id,
            capabilities=dict(DEFAULT_ROBOT_CAPS),
            available=True,
            battery=0.9,
        )
        for i in range(robot_count)
    }
    coord = FleetCoordinator(facility, robots, avoid_occupied_nodes=False)
    sim = LiveSimController(coord, dt=0.25, speed=1.0, resolve_deadlocks=True)
    svc = OrderService(facility, coord, clock=sim.clock, sim_controller=sim)
    sim.attach_service(svc)
    return svc


def main() -> None:
    svc = _make_service(ROOT / "facilities" / "warehouse_ai2.yaml", robot_count=8)
    state_sample = svc.twin.v2_state()
    layout_sample = svc.facility.to_dict()

    # 1. Sync engine ingest latency & throughput
    sync = TwinSyncEngine("bench_wh")
    sync_lats: list[float] = []
    n_sync = 300
    t_start = time.perf_counter()
    for i in range(n_sync):
        st = dict(state_sample)
        st["sim"] = dict(state_sample["sim"], sim_time=float(i) * 0.25)
        t0 = time.perf_counter()
        sync.ingest_state(st, origin="simulated", wall_time=1000.0 + i * 0.25)
        sync_lats.append((time.perf_counter() - t0) * 1000.0)
    sync_total_s = max(1e-9, time.perf_counter() - t_start)

    # 2. SQLite replay record & read latency
    with tempfile.TemporaryDirectory() as tmp:
        store = SessionReplayStore(Path(tmp) / "bench_replay.sqlite3")
        try:
            ses = store.start_session("bench_wh", "Bench Session", seed=42)
            sid = ses["session_id"]
            write_lats: list[float] = []
            for i in range(120):
                st = dict(state_sample)
                st["sim"] = dict(state_sample["sim"], sim_time=float(i) * 0.5)
                t0 = time.perf_counter()
                store.record_frame(sid, "bench_wh", st)
                write_lats.append((time.perf_counter() - t0) * 1000.0)
            read_lats: list[float] = []
            for _ in range(40):
                t0 = time.perf_counter()
                store.get_frames(sid, "bench_wh", limit=120, offset=0)
                read_lats.append((time.perf_counter() - t0) * 1000.0)
            store.stop_session(sid, "bench_wh")
        finally:
            store.close()

    # 3. Multi-warehouse cross-comparison overhead (3 isolated sites)
    reg = WarehouseRegistry("site_primary", svc)
    reg.register_warehouse(warehouse_id="site_ref", facility_path="facilities/warehouse_ref.yaml", robot_count=4)
    reg.register_warehouse(warehouse_id="site_corridor", facility_path="facilities/single_lane_corridor.yaml", robot_count=2)
    cmp_lats: list[float] = []
    for _ in range(30):
        t0 = time.perf_counter()
        reg.cross_warehouse_report()
        cmp_lats.append((time.perf_counter() - t0) * 1000.0)

    # 4. Layout validation latency
    val_lats: list[float] = []
    for _ in range(200):
        t0 = time.perf_counter()
        res = validate_layout(layout_sample)
        val_lats.append((time.perf_counter() - t0) * 1000.0)
    assert res["valid"]

    report = {
        "evidence": "simulated_microbenchmark",
        "disclaimer": "Host-local Python microbenchmark on simulated snapshots; not physical hardware or production SLA measurements.",
        "sync_ingest": {
            "iterations": n_sync,
            "throughput_ops_per_s": round(n_sync / sync_total_s, 1),
            **_pcts(sync_lats),
        },
        "replay_sqlite_write": {
            "iterations": len(write_lats),
            **_pcts(write_lats),
        },
        "replay_sqlite_read_120_frames": {
            "iterations": len(read_lats),
            **_pcts(read_lats),
        },
        "cross_warehouse_compare_3_sites": {
            "iterations": len(cmp_lats),
            **_pcts(cmp_lats),
        },
        "layout_validation": {
            "iterations": len(val_lats),
            "nodes": res["summary"]["nodes"],
            "edges": res["summary"]["edges"],
            **_pcts(val_lats),
        },
    }

    out = ROOT / "generated" / "twin_platform_benchmark.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
