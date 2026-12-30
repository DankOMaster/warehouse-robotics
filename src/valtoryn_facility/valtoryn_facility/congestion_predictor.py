#!/usr/bin/env python3
"""Deterministic congestion monitoring and short-horizon forecasting engine.

Monitors live robot positions, speeds, routes, and wait events; maintains an
EWMA historical baseline per zone/edge; projects short-horizon inflow from
reserved active routes; assigns severity levels (LOW, MEDIUM, HIGH, CRITICAL);
tracks cumulative congestion duration; and proposes alternative routes when
predicted severity reaches HIGH or CRITICAL.

Transparency: Uses deterministic statistical EWMA + route-inflow projection
rather than a trained neural network (insufficient real-world telemetry exists).
"""
from __future__ import annotations

import threading
from collections import Counter, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .facility_model import FacilityMap
from .pathfinding import aisle_label_for_node, find_path

DEFAULT_CONFIG_PATH = (
    Path(__file__).resolve().parents[3] / "config" / "intelligence" / "fleet-intelligence.yaml"
)


@dataclass(frozen=True)
class PredictorConfig:
    horizon_steps: int = 4
    lookahead_seconds: float = 25.0
    ewma_alpha: float = 0.35
    history_window: int = 60
    medium_threshold: float = 25.0
    high_threshold: float = 50.0
    critical_threshold: float = 75.0
    density_per_robot: float = 18.0
    route_inflow_per_robot: float = 14.0
    wait_event_factor: float = 6.0
    history_factor: float = 0.45


def load_intelligence_yaml(path: Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    """Load optional YAML config cleanly; fall back to empty dict if unavailable."""
    if not path.is_file():
        return {}
    try:
        import yaml  # type: ignore[import-untyped]

        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def load_predictor_config(path: Path = DEFAULT_CONFIG_PATH) -> PredictorConfig:
    raw = load_intelligence_yaml(path).get("congestion_predictor") or {}
    sev = raw.get("severity_thresholds") or {}
    w = raw.get("weights") or {}
    return PredictorConfig(
        horizon_steps=max(1, int(raw.get("horizon_steps", 4))),
        lookahead_seconds=max(5.0, float(raw.get("lookahead_seconds", 25.0))),
        ewma_alpha=min(0.95, max(0.05, float(raw.get("ewma_alpha", 0.35)))),
        history_window=max(10, int(raw.get("history_window", 60))),
        medium_threshold=float(sev.get("medium", 25.0)),
        high_threshold=float(sev.get("high", 50.0)),
        critical_threshold=float(sev.get("critical", 75.0)),
        density_per_robot=float(w.get("density_per_robot", 18.0)),
        route_inflow_per_robot=float(w.get("route_inflow_per_robot", 14.0)),
        wait_event_factor=float(w.get("wait_event_factor", 6.0)),
        history_factor=float(w.get("history_factor", 0.45)),
    )


def classify_severity(score: float, cfg: PredictorConfig) -> str:
    if score >= cfg.critical_threshold:
        return "CRITICAL"
    if score >= cfg.high_threshold:
        return "HIGH"
    if score >= cfg.medium_threshold:
        return "MEDIUM"
    return "LOW"


@dataclass
class ZoneMetrics:
    zone: str
    current_score: float = 0.0
    predicted_score: float = 0.0
    ewma_score: float = 0.0
    severity: str = "LOW"
    robots_present: int = 0
    avg_speed_mps: float = 0.0
    incoming_robots: int = 0
    wait_events_delta: int = 0
    congestion_duration_s: float = 0.0
    history: deque[float] = field(default_factory=lambda: deque(maxlen=60))

    def to_dict(self) -> dict[str, Any]:
        return {
            "zone": self.zone,
            "current_score": round(self.current_score, 1),
            "predicted_score": round(self.predicted_score, 1),
            "ewma_score": round(self.ewma_score, 1),
            "severity": self.severity,
            "robots_present": self.robots_present,
            "avg_speed_mps": round(self.avg_speed_mps, 2),
            "incoming_robots": self.incoming_robots,
            "wait_events_delta": self.wait_events_delta,
            "congestion_duration_s": round(self.congestion_duration_s, 2),
        }


class CongestionPredictor:
    """Thread-safe congestion detector and short-horizon EWMA predictor."""

    def __init__(
        self,
        facility: FacilityMap,
        config: PredictorConfig | None = None,
    ) -> None:
        self.facility = facility
        self.config = config or load_predictor_config()
        self._lock = threading.RLock()
        self._zones: dict[str, ZoneMetrics] = {}
        self._edge_ewma: dict[str, float] = {}
        self._edge_predicted: dict[str, float] = {}
        self._prev_waits: Counter[str] = Counter()
        self._last_sample_t = 0.0
        self._sample_count = 0
        self._total_high_critical_s = 0.0
        self._init_zones()

    def _init_zones(self) -> None:
        for z in sorted({aisle_label_for_node(nid) for nid in self.facility.nodes}):
            self._zones[z] = ZoneMetrics(zone=z, history=deque(maxlen=self.config.history_window))

    def update(
        self,
        sim_time: float,
        *,
        robot_nodes: dict[str, str],
        robot_speeds: dict[str, float],
        routes: dict[str, tuple[str, ...]],
        route_edges: dict[str, tuple[str, ...]],
        route_index: dict[str, int],
        aisle_waits: dict[str, int],
        blocked_nodes: set[str] | None = None,
        blocked_edges: set[str] | None = None,
    ) -> dict[str, Any]:
        """Update zone/edge congestion forecasts from live fleet state."""
        cfg = self.config
        with self._lock:
            dt = max(0.0, sim_time - self._last_sample_t) if self._sample_count > 0 else 0.0
            self._last_sample_t = sim_time
            self._sample_count += 1

            # 1. Instantaneous zone density & speed.
            present: Counter[str] = Counter()
            speed_sums: dict[str, float] = {}
            for rid, nid in robot_nodes.items():
                if not nid:
                    continue
                z = aisle_label_for_node(nid)
                present[z] += 1
                speed_sums[z] = speed_sums.get(z, 0.0) + max(0.0, float(robot_speeds.get(rid, 0.0)))

            # 2. Short-horizon route inflow per zone and per edge.
            inflow_zone: Counter[str] = Counter()
            inflow_edge: Counter[str] = Counter()
            for rid, route in routes.items():
                idx = route_index.get(rid, 0)
                seen_zones: set[str] = set()
                for offset in range(1, cfg.horizon_steps + 1):
                    if idx + offset < len(route):
                        z = aisle_label_for_node(route[idx + offset])
                        if z not in seen_zones:
                            seen_zones.add(z)
                            inflow_zone[z] += 1
                edges = route_edges.get(rid, ())
                for offset in range(cfg.horizon_steps):
                    if idx + offset < len(edges):
                        inflow_edge[edges[idx + offset]] += 1

            # 3. Update EWMA and severity per zone.
            high_active = False
            for z, zm in self._zones.items():
                cnt = present[z]
                inc = inflow_zone[z]
                avg_spd = (speed_sums.get(z, 0.0) / cnt) if cnt else 0.0
                prev_w = self._prev_waits.get(z, 0)
                cur_w = int(aisle_waits.get(z, 0))
                wait_delta = max(0, cur_w - prev_w)
                self._prev_waits[z] = cur_w

                slowdown_bonus = 8.0 if (cnt >= 2 and avg_spd < 0.35) else 0.0
                current_raw = (
                    cnt * cfg.density_per_robot
                    + wait_delta * cfg.wait_event_factor
                    + slowdown_bonus
                )
                current = min(100.0, current_raw)
                zm.ewma_score = (
                    current
                    if self._sample_count == 1
                    else cfg.ewma_alpha * current + (1.0 - cfg.ewma_alpha) * zm.ewma_score
                )
                predicted = min(
                    100.0,
                    max(
                        current,
                        (1.0 - cfg.history_factor) * current
                        + cfg.history_factor * zm.ewma_score
                        + inc * cfg.route_inflow_per_robot,
                    ),
                )
                zm.current_score = current
                zm.predicted_score = predicted
                zm.severity = classify_severity(predicted, cfg)
                zm.robots_present = cnt
                zm.avg_speed_mps = avg_spd
                zm.incoming_robots = inc
                zm.wait_events_delta = wait_delta
                zm.history.append(round(predicted, 1))
                if zm.severity in ("HIGH", "CRITICAL"):
                    zm.congestion_duration_s += dt
                    high_active = True

            if high_active:
                self._total_high_critical_s += dt

            # 4. Per-edge EWMA forecast (inflow contention + zone congestion pressure).
            for eid, edge in self.facility.edges.items():
                z_u = aisle_label_for_node(edge.start_node)
                z_v = aisle_label_for_node(edge.end_node)
                z_press = max(
                    self._zones[z_u].predicted_score if z_u in self._zones else 0.0,
                    self._zones[z_v].predicted_score if z_v in self._zones else 0.0,
                )
                zone_edge_pen = max(0.0, (z_press - cfg.medium_threshold) / 25.0)
                raw_e = float(max(0, inflow_edge.get(eid, 0) - 1)) * 1.5 + zone_edge_pen
                prev_e = self._edge_ewma.get(eid, 0.0)
                ewma_e = cfg.ewma_alpha * raw_e + (1.0 - cfg.ewma_alpha) * prev_e
                self._edge_ewma[eid] = ewma_e
                self._edge_predicted[eid] = round(min(10.0, max(raw_e, 0.6 * raw_e + 0.4 * ewma_e)), 3)

            return self.snapshot(
                blocked_nodes=blocked_nodes or set(),
                blocked_edges=blocked_edges or set(),
                include_routes=False,
            )

    def predicted_edge_penalties(self) -> dict[str, float]:
        with self._lock:
            return {eid: val for eid, val in self._edge_predicted.items() if val > 0.05}

    def predicted_zone_scores(self) -> dict[str, float]:
        with self._lock:
            return {z: zm.predicted_score for z, zm in self._zones.items()}

    def suggest_alternative_routes(
        self,
        *,
        blocked_nodes: set[str] | None = None,
        blocked_edges: set[str] | None = None,
        limit: int = 3,
    ) -> list[dict[str, Any]]:
        """Suggest congestion-avoiding routes across corridors predicted HIGH/CRITICAL."""
        with self._lock:
            hot = sorted(
                (zm for zm in self._zones.values() if zm.severity in ("HIGH", "CRITICAL")),
                key=lambda z: z.predicted_score,
                reverse=True,
            )
            if not hot:
                return []
            penalties = dict(self._edge_predicted)
            bn = blocked_nodes or set()
            be = blocked_edges or set()
            picks = [a.parent_node for a in self.facility.assets_of_type("pick_station") if a.parent_node in self.facility.nodes]
            drops = [a.parent_node for a in self.facility.assets_of_type("drop_station") if a.parent_node in self.facility.nodes]
            if not picks or not drops:
                nodes = sorted(self.facility.nodes)
                picks, drops = nodes[:1], nodes[-1:]

            suggestions: list[dict[str, Any]] = []
            for zm in hot[:limit]:
                start = next((p for p in picks if aisle_label_for_node(p) == zm.zone), picks[0])
                goal = drops[0]
                base = find_path(self.facility, start, goal, algorithm="astar", blocked_nodes=bn, blocked_edges=be)
                alt = find_path(
                    self.facility,
                    start,
                    goal,
                    algorithm="congestion_astar",
                    blocked_nodes=bn,
                    blocked_edges=be,
                    edge_congestion=penalties,
                    congestion_weight=2.5,
                )
                if base.route and alt.route:
                    suggestions.append(
                        {
                            "zone": zm.zone,
                            "severity": zm.severity,
                            "predicted_score": round(zm.predicted_score, 1),
                            "start": start,
                            "goal": goal,
                            "baseline_nodes": list(base.route.node_ids),
                            "suggested_nodes": list(alt.route.node_ids),
                            "rerouted": base.route.node_ids != alt.route.node_ids,
                            "baseline_time_s": round(base.route.duration, 2),
                            "suggested_time_s": round(alt.route.duration, 2),
                        }
                    )
            return suggestions

    def snapshot(
        self,
        *,
        blocked_nodes: set[str] | None = None,
        blocked_edges: set[str] | None = None,
        include_routes: bool = True,
    ) -> dict[str, Any]:
        with self._lock:
            zones = sorted(
                (zm.to_dict() for zm in self._zones.values()),
                key=lambda d: (-d["predicted_score"], d["zone"]),
            )
            severity_counts = Counter(z["severity"] for z in zones)
            return {
                "model": "deterministic_ewma_route_inflow",
                "note": "Statistical EWMA + reserved-route inflow projection (not an ML-trained model).",
                "lookahead_seconds": self.config.lookahead_seconds,
                "samples": self._sample_count,
                "total_high_congestion_s": round(self._total_high_critical_s, 2),
                "severity_counts": {
                    "LOW": severity_counts["LOW"],
                    "MEDIUM": severity_counts["MEDIUM"],
                    "HIGH": severity_counts["HIGH"],
                    "CRITICAL": severity_counts["CRITICAL"],
                },
                "zones": zones,
                "hot_edges": [
                    {"edge_id": eid, "score": score}
                    for eid, score in sorted(self._edge_predicted.items(), key=lambda x: -x[1])[:12]
                    if score > 0.05
                ],
                "alternative_routes": (
                    self.suggest_alternative_routes(
                        blocked_nodes=blocked_nodes, blocked_edges=blocked_edges
                    )
                    if include_routes
                    else []
                ),
            }

    def reset(self) -> None:
        with self._lock:
            self._edge_ewma.clear()
            self._edge_predicted.clear()
            self._prev_waits.clear()
            self._last_sample_t = 0.0
            self._sample_count = 0
            self._total_high_critical_s = 0.0
            self._init_zones()
