#!/usr/bin/env python3
"""Minimal reservation/queue fleet coordinator baseline (FR-F4, ADR-008).

Coordination model implemented here:

* **Queueing.** Orders arrive, are dispatched by capability matching, and only
  start when their whole route can be reserved.
* **Reservation.** A robot reserves every node and every lane of its route
  atomically: all-or-nothing. It then releases each node/lane as it advances.
  Because a robot never holds reservations while waiting for more, the baseline
  cannot deadlock; the cost is reduced concurrency on shared aisles. This is
  the documented "minimal baseline", not the full negotiation/RMF behaviour.
* **Order lifecycle.** PENDING -> IN_PROGRESS -> COMPLETED, with REJECTED for
  default-deny/invalid orders, FAILED for a confirmed failed execution, and
  NEEDS_VERIFICATION for an ambiguous pick/drop outcome (FR-F6). Verification
  is never guessed: an ambiguous outcome parks the order until an operator
  resolves it.
* **Idempotency.** Re-submitting a request with the same idempotency key
  returns the existing order and never creates a duplicate (FR-F6).
* **Comms loss.** The whole route is released to the robot at assignment, so a
  robot that loses connectivity finishes its released base and reports on
  reconnect (FR-F3 store-and-forward). The order is only marked COMPLETED
  after that reconciliation, and it records that comms were lost.


**Module layout (roadmap step 4.2).** This module is the stable import point. The code now lives in
``coordinator_models`` (orders, holds, progress records), ``coordinator_core`` (state and accessors),
``coordinator_orders``, ``coordinator_execution``, ``coordinator_charging``, ``coordinator_traffic``,
``coordinator_deadlocks`` and ``fleet_analytics``; ``FleetCoordinator`` below is the core with the
other six mixed in. Patch a name in the module that uses it, not here.
"""
from __future__ import annotations

from .coordinator_charging import ChargingMixin
from .coordinator_core import FleetCoordinatorBase
from .coordinator_deadlocks import DeadlockMixin
from .coordinator_execution import ExecutionMixin
from .coordinator_health import HealthMixin
from .coordinator_models import (  # noqa: F401
    MAX_DELAY_REASON,
    TERMINAL_STATES,
    ChargeTask,
    IdempotencyConflict,
    Order,
    OrderState,
    ProgressReport,
    RobotHold,
    _finite_non_negative,
    _request_differences,
)
from .coordinator_orders import OrderFlowMixin
from .coordinator_reassignment import ReassignmentMixin
from .coordinator_recovery import RecoveryMixin
from .coordinator_traffic import TrafficMixin
from .dispatch import RobotState  # noqa: F401  (imported from here by other modules)
from .fleet_analytics import AnalyticsMixin
from .health_engine import HealthPolicyConfig  # noqa: F401
from .health_scoring import HealthStatus  # noqa: F401
from .reassignment_scoring import ReassignmentWeights  # noqa: F401
from .robot_lifecycle import (  # noqa: F401
    InvalidLifecycleTransition,
    ReassignmentEvent,
    RobotLifecycleState,
)

__all__ = [
    "ChargeTask",
    "FleetCoordinator",
    "HealthPolicyConfig",
    "HealthStatus",
    "IdempotencyConflict",
    "InvalidLifecycleTransition",
    "MAX_DELAY_REASON",
    "Order",
    "OrderState",
    "ProgressReport",
    "ReassignmentEvent",
    "ReassignmentWeights",
    "RobotHold",
    "RobotLifecycleState",
    "RobotState",
    "TERMINAL_STATES",
]


class FleetCoordinator(
    ReassignmentMixin,
    RecoveryMixin,
    HealthMixin,
    ExecutionMixin,
    OrderFlowMixin,
    DeadlockMixin,
    TrafficMixin,
    ChargingMixin,
    AnalyticsMixin,
    FleetCoordinatorBase,
):
    """Reservation/queue baseline over one facility model and a robot set."""
