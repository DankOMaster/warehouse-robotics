"""Distributed multi-agent warehouse intelligence and collaborative coordination.

Provides a lightweight, deterministic, in-process multi-agent platform that
integrates cleanly with the existing ``FleetCoordinator``, zone definitions,
task allocation, energy management, and safety constraints without bypassing
whole-route reservations or e-stop rules:

  - ``AgentMessageBus``: versioned structured messages with deduplication,
    TTL expiry, simulated network partitions, retries, and acknowledgments.
  - ``MultiAgentPlatform``: agent registry, heartbeats, failure detection,
    recovery, and deterministic primary-coordinator failover.
  - ``ContractNetAllocator``: collaborative Contract Net Protocol (CFP -> BID
    -> AWARD/REJECT) with atomic single-owner task locking and reassignment.
  - ``ZoneCoordinator``: independent zone states, inter-zone transfers, and
    deterministic safety-first conflict resolution.
"""
from __future__ import annotations

import enum
import math
import threading
from collections import Counter, deque
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Mapping, Sequence


SCHEMA_VERSION = "1.0"


class AgentRole(str, enum.Enum):
    """Specialized agent roles in the distributed warehouse platform."""

    FLEET_COORDINATOR = "FLEET_COORDINATOR"
    ZONE = "ZONE"
    TASK_ALLOCATION = "TASK_ALLOCATION"
    INVENTORY = "INVENTORY"
    ORDER_FULFILLMENT = "ORDER_FULFILLMENT"
    ENERGY = "ENERGY"
    MAINTENANCE = "MAINTENANCE"
    ANALYTICS = "ANALYTICS"
    SAFETY = "SAFETY"
    OPTIMIZATION = "OPTIMIZATION"


class AgentHealth(str, enum.Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    OFFLINE = "OFFLINE"
    PARTITIONED = "PARTITIONED"


@dataclass(frozen=True)
class AgentMessage:
    """Versioned structured message exchanged between warehouse agents."""

    message_id: str
    sender: str
    recipient: str  # agent_id or "*" for broadcast
    msg_type: str
    timestamp: float
    payload: dict[str, Any] = field(default_factory=dict)
    ttl_s: float = 30.0
    schema_version: str = SCHEMA_VERSION
    requires_ack: bool = False

    def is_expired(self, now: float) -> bool:
        return self.ttl_s > 0.0 and (float(now) - self.timestamp) > self.ttl_s

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class AgentMessageBus:
    """Reliable in-process agent message bus with dedup, TTL, and partition simulation."""

    def __init__(self, *, max_history: int = 400, max_dedup: int = 2000) -> None:
        self._lock = threading.RLock()
        self._handlers: dict[str, list[Callable[[AgentMessage], None]]] = {}
        self._seen_order: deque[str] = deque(maxlen=max_dedup)
        self._seen_set: set[str] = set()
        self._max_dedup = max_dedup
        self._history: deque[dict[str, Any]] = deque(maxlen=max_history)
        self._acks: set[str] = set()
        self._partitioned: set[str] = set()
        self._retry_queue: deque[tuple[AgentMessage, str, int]] = deque(maxlen=200)
        self._stats: Counter[str] = Counter()

    def subscribe(self, agent_id: str, handler: Callable[[AgentMessage], None]) -> None:
        with self._lock:
            self._handlers.setdefault(agent_id, []).append(handler)

    def partition_agent(self, agent_id: str) -> None:
        with self._lock:
            self._partitioned.add(agent_id)

    def heal_partition(self, agent_id: str, *, now: float) -> int:
        """Heal a partitioned agent and flush non-expired queued retries targeting or sent by it."""
        with self._lock:
            self._partitioned.discard(agent_id)
            remaining: deque[tuple[AgentMessage, str, int]] = deque(maxlen=200)
            flushed = 0
            while self._retry_queue:
                msg, target_aid, attempts = self._retry_queue.popleft()
                if msg.is_expired(float(now)):
                    self._stats["expired_dropped"] += 1
                    continue
                if target_aid == agent_id or msg.sender == agent_id:
                    if target_aid in self._partitioned or msg.sender in self._partitioned:
                        remaining.append((msg, target_aid, attempts))
                    else:
                        flushed += self._deliver_unlocked(msg, target_ids=[target_aid], attempts=attempts)
                else:
                    remaining.append((msg, target_aid, attempts))
            self._retry_queue = remaining
            return flushed

    def acknowledge(self, message_id: str) -> None:
        with self._lock:
            self._acks.add(message_id)
            self._stats["acks"] += 1

    def _remember(self, message_id: str) -> bool:
        if message_id in self._seen_set:
            return False
        if len(self._seen_order) >= self._max_dedup:
            evicted = self._seen_order.popleft()
            self._seen_set.discard(evicted)
        self._seen_order.append(message_id)
        self._seen_set.add(message_id)
        return True

    def _deliver_unlocked(
        self,
        msg: AgentMessage,
        *,
        target_ids: list[str] | None = None,
        attempts: int = 0,
    ) -> int:
        if target_ids is not None:
            targets = target_ids
        elif msg.recipient == "*":
            targets = [aid for aid in sorted(self._handlers) if aid != msg.sender]
        else:
            targets = [msg.recipient]
        delivered = 0
        for aid in targets:
            if msg.sender in self._partitioned or aid in self._partitioned:
                if attempts < 3:
                    self._retry_queue.append((msg, aid, attempts + 1))
                    self._stats["retries_queued"] += 1
                continue
            for handler in self._handlers.get(aid, ()):
                try:
                    handler(msg)
                    delivered += 1
                except Exception:
                    self._stats["handler_errors"] += 1
                    if attempts < 3:
                        self._retry_queue.append((msg, aid, attempts + 1))
                        self._stats["retries_queued"] += 1
        self._stats["delivered"] += delivered
        return delivered

    def publish(self, msg: AgentMessage, *, now: float | None = None) -> dict[str, Any]:
        """Publish one message with deduplication, TTL expiry, and partition checks."""
        ref_t = msg.timestamp if now is None else float(now)
        with self._lock:
            self._stats["sent"] += 1
            if not self._remember(msg.message_id):
                self._stats["duplicates_dropped"] += 1
                return {"status": "DUPLICATE_DROPPED", "delivered": 0}
            if msg.is_expired(ref_t):
                self._stats["expired_dropped"] += 1
                return {"status": "EXPIRED_DROPPED", "delivered": 0}
            if msg.sender in self._partitioned:
                self._deliver_unlocked(msg)
                return {"status": "SENDER_PARTITIONED_QUEUED", "delivered": 0}
            delivered = self._deliver_unlocked(msg)
            self._history.appendleft(msg.to_dict())
            return {"status": "DELIVERED", "delivered": delivered}

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "schema_version": SCHEMA_VERSION,
                "stats": dict(self._stats),
                "partitioned_agents": sorted(self._partitioned),
                "retry_queue_depth": len(self._retry_queue),
                "recent_messages": list(self._history)[:25],
            }


@dataclass
class AgentDescriptor:
    """Registered agent metadata, role, zone, and live health status."""

    agent_id: str
    role: AgentRole
    zone_id: str = ""
    priority: int = 0
    health: AgentHealth = AgentHealth.HEALTHY
    last_heartbeat: float = 0.0
    restarts: int = 0
    responsibilities: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["role"] = self.role.value
        d["health"] = self.health.value
        d["responsibilities"] = list(self.responsibilities)
        return d


@dataclass(frozen=True)
class TaskBid:
    """One agent's bid in a Contract Net Protocol task auction."""

    agent_id: str
    task_id: str
    estimated_cost: float
    battery_soc: float = 1.0
    zone_id: str = ""
    priority_bonus: float = 0.0

    def sort_key(self) -> tuple[float, float, str]:
        return (
            round(self.estimated_cost - self.priority_bonus, 6),
            -round(self.battery_soc, 4),
            self.agent_id,
        )


class ContractNetAllocator:
    """Collaborative Contract Net Protocol allocator with atomic single ownership."""

    def __init__(self, bus: AgentMessageBus) -> None:
        self.bus = bus
        self._lock = threading.RLock()
        self.task_owners: dict[str, str] = {}
        self.task_zones: dict[str, str] = {}
        self.allocations: list[dict[str, Any]] = []
        self._seq = 0

    def allocate(
        self,
        task_id: str,
        *,
        zone_id: str,
        bids: Sequence[TaskBid],
        healthy_agents: set[str],
        t: float,
        announcer: str = "coordinator",
    ) -> dict[str, Any]:
        """Run one deterministic CFP -> BID -> AWARD/REJECT round."""
        with self._lock:
            existing = self.task_owners.get(task_id)
            if existing is not None:
                return {"task_id": task_id, "awarded_to": existing, "status": "ALREADY_ASSIGNED"}

            self._seq += 1
            self.bus.publish(
                AgentMessage(
                    message_id=f"cfp-{task_id}-{self._seq}",
                    sender=announcer,
                    recipient="*",
                    msg_type="CFP",
                    timestamp=t,
                    payload={"task_id": task_id, "zone_id": zone_id},
                ),
                now=t,
            )
            eligible = [
                b for b in bids
                if b.agent_id in healthy_agents and math.isfinite(b.estimated_cost)
            ]
            if not eligible:
                return {"task_id": task_id, "awarded_to": None, "status": "NO_ELIGIBLE_BIDS"}

            eligible.sort(key=lambda b: b.sort_key())
            winner = eligible[0]
            self.task_owners[task_id] = winner.agent_id
            self.task_zones[task_id] = zone_id

            self.bus.publish(
                AgentMessage(
                    message_id=f"award-{task_id}-{self._seq}",
                    sender=announcer,
                    recipient=winner.agent_id,
                    msg_type="AWARD",
                    timestamp=t,
                    payload={"task_id": task_id, "cost": winner.estimated_cost, "zone_id": zone_id},
                    requires_ack=True,
                ),
                now=t,
            )
            for loser in eligible[1:]:
                self.bus.publish(
                    AgentMessage(
                        message_id=f"rej-{task_id}-{loser.agent_id}-{self._seq}",
                        sender=announcer,
                        recipient=loser.agent_id,
                        msg_type="REJECT",
                        timestamp=t,
                        payload={"task_id": task_id},
                    ),
                    now=t,
                )
            record = {
                "t": round(t, 2),
                "task_id": task_id,
                "zone_id": zone_id,
                "awarded_to": winner.agent_id,
                "cost": round(winner.estimated_cost, 3),
                "bids_considered": len(eligible),
            }
            self.allocations.append(record)
            if len(self.allocations) > 200:
                del self.allocations[:-200]
            return {**record, "status": "AWARDED"}

    def release_task(self, task_id: str) -> str | None:
        with self._lock:
            self.task_zones.pop(task_id, None)
            return self.task_owners.pop(task_id, None)

    def release_agent_tasks(self, agent_id: str) -> list[str]:
        """Release all tasks owned by a failed agent so they can be re-auctioned."""
        with self._lock:
            freed = [tid for tid, owner in self.task_owners.items() if owner == agent_id]
            for tid in freed:
                self.task_owners.pop(tid, None)
                self.task_zones.pop(tid, None)
            return freed


class ZoneCoordinator:
    """Tracks independent warehouse zones, transfers, and safety-first conflict resolution."""

    def __init__(self, bus: AgentMessageBus) -> None:
        self.bus = bus
        self._lock = threading.RLock()
        self.zones: dict[str, dict[str, Any]] = {}
        self.conflicts_resolved: list[dict[str, Any]] = []

    def register_zone(self, zone_id: str, *, capacity: int = 4) -> None:
        with self._lock:
            self.zones[zone_id] = {
                "zone_id": zone_id,
                "capacity": max(1, int(capacity)),
                "active_tasks": set(),
                "congestion": 0.0,
            }

    def update_congestion(self, zone_id: str, level: float) -> None:
        with self._lock:
            if zone_id in self.zones:
                self.zones[zone_id]["congestion"] = max(0.0, min(100.0, float(level)))

    def transfer_task(
        self,
        task_id: str,
        from_zone: str,
        to_zone: str,
        t: float,
    ) -> dict[str, Any]:
        """Move a task between zones while respecting target zone capacity."""
        with self._lock:
            if from_zone not in self.zones or to_zone not in self.zones:
                raise KeyError(f"unknown zone in transfer {from_zone!r} -> {to_zone!r}")
            dst = self.zones[to_zone]
            if len(dst["active_tasks"]) >= dst["capacity"]:
                return {"transferred": False, "reason": f"zone {to_zone!r} at capacity"}
            self.zones[from_zone]["active_tasks"].discard(task_id)
            dst["active_tasks"].add(task_id)
            self.bus.publish(
                AgentMessage(
                    message_id=f"xfer-{task_id}-{from_zone}-{to_zone}-{t:.2f}",
                    sender=f"zone:{from_zone}",
                    recipient=f"zone:{to_zone}",
                    msg_type="ZONE_TRANSFER",
                    timestamp=t,
                    payload={"task_id": task_id, "from_zone": from_zone, "to_zone": to_zone},
                ),
                now=t,
            )
            return {"transferred": True, "task_id": task_id, "from_zone": from_zone, "to_zone": to_zone}

    def resolve_conflict(
        self,
        resource_id: str,
        claims: Sequence[Mapping[str, Any]],
        t: float,
    ) -> dict[str, Any]:
        """Deterministically arbitrate competing claims (safety always wins)."""
        if not claims:
            raise ValueError("claims must not be empty")
        ranked = sorted(
            claims,
            key=lambda c: (
                0 if c.get("safety_critical") else 1,
                0 if c.get("battery_critical") else 1,
                -int(c.get("priority", 0)),
                float(c.get("requested_at", 0.0)),
                str(c.get("agent_id", "")),
            ),
        )
        winner = ranked[0]
        record = {
            "t": round(t, 2),
            "resource_id": resource_id,
            "winner": str(winner["agent_id"]),
            "safety_override": bool(winner.get("safety_critical")),
            "contenders": [str(c["agent_id"]) for c in ranked],
        }
        with self._lock:
            self.conflicts_resolved.append(record)
            if len(self.conflicts_resolved) > 100:
                del self.conflicts_resolved[:-100]
        return record

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "zones": {
                    zid: {
                        "zone_id": zid,
                        "capacity": z["capacity"],
                        "active_tasks": sorted(z["active_tasks"]),
                        "active_count": len(z["active_tasks"]),
                        "congestion": round(z["congestion"], 1),
                    }
                    for zid, z in sorted(self.zones.items())
                },
                "conflicts_resolved": len(self.conflicts_resolved),
                "recent_conflicts": list(self.conflicts_resolved[-15:]),
            }


class MultiAgentPlatform:
    """Central registry, health monitor, and failover manager for warehouse agents."""

    def __init__(self, *, heartbeat_timeout_s: float = 15.0) -> None:
        self._lock = threading.RLock()
        self.heartbeat_timeout_s = float(heartbeat_timeout_s)
        self.bus = AgentMessageBus()
        self.allocator = ContractNetAllocator(self.bus)
        self.zone_coordinator = ZoneCoordinator(self.bus)
        self.agents: dict[str, AgentDescriptor] = {}
        self.primary_coordinator_id: str | None = None
        self.failover_events: list[dict[str, Any]] = []

    def register_agent(
        self,
        agent_id: str,
        role: AgentRole,
        *,
        zone_id: str = "",
        priority: int = 0,
        t: float = 0.0,
        responsibilities: Sequence[str] = (),
    ) -> AgentDescriptor:
        with self._lock:
            desc = AgentDescriptor(
                agent_id=agent_id,
                role=role,
                zone_id=zone_id,
                priority=int(priority),
                health=AgentHealth.HEALTHY,
                last_heartbeat=float(t),
                responsibilities=tuple(responsibilities),
            )
            self.agents[agent_id] = desc
            if role == AgentRole.FLEET_COORDINATOR and self.primary_coordinator_id is None:
                self.primary_coordinator_id = agent_id
            return desc

    def heartbeat(self, agent_id: str, t: float) -> None:
        with self._lock:
            agent = self.agents[agent_id]
            agent.last_heartbeat = float(t)
            if agent.health == AgentHealth.OFFLINE:
                agent.restarts += 1
                agent.health = AgentHealth.HEALTHY
            if agent.role == AgentRole.FLEET_COORDINATOR and self.primary_coordinator_id is None:
                self.primary_coordinator_id = agent_id

    def detect_failures(self, now: float) -> dict[str, Any]:
        """Mark stale agents OFFLINE, release their tasks, and fail over coordinator."""
        failed: list[str] = []
        released_tasks: dict[str, list[str]] = {}
        failover_to: str | None = None
        with self._lock:
            for aid, agent in sorted(self.agents.items()):
                if agent.health == AgentHealth.OFFLINE:
                    continue
                if (float(now) - agent.last_heartbeat) > self.heartbeat_timeout_s:
                    agent.health = AgentHealth.OFFLINE
                    failed.append(aid)
                    freed = self.allocator.release_agent_tasks(aid)
                    if freed:
                        released_tasks[aid] = freed
            if self.primary_coordinator_id in failed:
                standbys = [
                    a for a in self.agents.values()
                    if a.role == AgentRole.FLEET_COORDINATOR and a.health == AgentHealth.HEALTHY
                ]
                standbys.sort(key=lambda a: (-a.priority, a.agent_id))
                old = self.primary_coordinator_id
                if standbys:
                    self.primary_coordinator_id = standbys[0].agent_id
                    failover_to = standbys[0].agent_id
                else:
                    self.primary_coordinator_id = None
                self.failover_events.append(
                    {"t": round(now, 2), "from": old, "to": failover_to}
                )
        return {
            "failed_agents": failed,
            "released_tasks": released_tasks,
            "coordinator_failover_to": failover_to,
        }

    def healthy_agent_ids(self) -> set[str]:
        with self._lock:
            return {
                aid for aid, a in self.agents.items()
                if a.health == AgentHealth.HEALTHY and aid not in self.bus._partitioned
            }

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            total = len(self.agents)
            healthy = len(self.healthy_agent_ids())
            return {
                "primary_coordinator_id": self.primary_coordinator_id,
                "agent_availability_pct": round((healthy / total * 100.0), 1) if total > 0 else 0.0,
                "agents": [a.to_dict() for a in sorted(self.agents.values(), key=lambda x: x.agent_id)],
                "task_owners": dict(sorted(self.allocator.task_owners.items())),
                "failover_events": list(self.failover_events[-10:]),
                "zones": self.zone_coordinator.snapshot(),
                "bus": self.bus.snapshot(),
            }
