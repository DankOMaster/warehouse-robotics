#!/usr/bin/env python3
"""Unit and integration tests for distributed multi-agent warehouse coordination."""
from __future__ import annotations

import unittest

from valtoryn_facility.multi_agent import (
    AgentHealth,
    AgentMessage,
    AgentMessageBus,
    AgentRole,
    MultiAgentPlatform,
    TaskBid,
)


class MultiAgentCoordinationTests(unittest.TestCase):
    def test_message_bus_dedup_ttl_and_partition_recovery(self) -> None:
        bus = AgentMessageBus()
        received: list[str] = []
        bus.subscribe("a2", lambda m: received.append(m.message_id))

        m1 = AgentMessage("m1", "a1", "a2", "STATUS", timestamp=10.0, ttl_s=20.0)
        self.assertEqual(bus.publish(m1, now=10.0)["status"], "DELIVERED")
        # Duplicate dropped.
        self.assertEqual(bus.publish(m1, now=10.0)["status"], "DUPLICATE_DROPPED")
        # Expired dropped.
        m_old = AgentMessage("m_old", "a1", "a2", "STATUS", timestamp=0.0, ttl_s=5.0)
        self.assertEqual(bus.publish(m_old, now=20.0)["status"], "EXPIRED_DROPPED")
        self.assertEqual(received, ["m1"])

        # Partition queues retry until healed.
        bus.partition_agent("a2")
        m_part = AgentMessage("m_part", "a1", "a2", "STATUS", timestamp=25.0, ttl_s=60.0)
        bus.publish(m_part, now=25.0)
        self.assertNotIn("m_part", received)
        flushed = bus.heal_partition("a2")
        self.assertEqual(flushed, 1)
        self.assertIn("m_part", received)

    def test_contract_net_single_ownership_and_failure_release(self) -> None:
        plat = MultiAgentPlatform(heartbeat_timeout_s=10.0)
        plat.register_agent("z1", AgentRole.ZONE, zone_id="zone_a", t=0.0)
        plat.register_agent("z2", AgentRole.ZONE, zone_id="zone_b", t=0.0)
        bids = [
            TaskBid("z1", "t1", estimated_cost=12.0, battery_soc=0.80, zone_id="zone_a"),
            TaskBid("z2", "t1", estimated_cost=8.0, battery_soc=0.70, zone_id="zone_b"),
        ]
        res = plat.allocator.allocate("t1", zone_id="zone_a", bids=bids, healthy_agents=plat.healthy_agent_ids(), t=1.0)
        self.assertEqual(res["awarded_to"], "z2")
        # Duplicate attempt returns existing owner instead of double-assigning.
        dup = plat.allocator.allocate("t1", zone_id="zone_a", bids=bids, healthy_agents=plat.healthy_agent_ids(), t=2.0)
        self.assertEqual(dup["status"], "ALREADY_ASSIGNED")
        self.assertEqual(dup["awarded_to"], "z2")

        # z1 heartbeats, z2 misses heartbeat -> z2 fails and task t1 is released.
        plat.heartbeat("z1", 20.0)
        fail = plat.detect_failures(20.0)
        self.assertEqual(fail["failed_agents"], ["z2"])
        self.assertEqual(fail["released_tasks"], {"z2": ["t1"]})
        self.assertEqual(plat.agents["z2"].health, AgentHealth.OFFLINE)

    def test_coordinator_failover_and_restart(self) -> None:
        plat = MultiAgentPlatform(heartbeat_timeout_s=10.0)
        plat.register_agent("c_primary", AgentRole.FLEET_COORDINATOR, priority=10, t=0.0)
        plat.register_agent("c_standby", AgentRole.FLEET_COORDINATOR, priority=5, t=0.0)
        plat.heartbeat("c_standby", 15.0)
        fail = plat.detect_failures(15.0)
        self.assertEqual(fail["coordinator_failover_to"], "c_standby")
        self.assertEqual(plat.primary_coordinator_id, "c_standby")

        # Primary restarts.
        plat.heartbeat("c_primary", 16.0)
        self.assertEqual(plat.agents["c_primary"].health, AgentHealth.HEALTHY)
        self.assertEqual(plat.agents["c_primary"].restarts, 1)

    def test_zone_transfer_capacity_and_safety_conflict_resolution(self) -> None:
        plat = MultiAgentPlatform()
        plat.zone_coordinator.register_zone("zone_a", capacity=2)
        plat.zone_coordinator.register_zone("zone_b", capacity=1)
        plat.zone_coordinator.zones["zone_a"]["active_tasks"].add("t1")
        self.assertTrue(plat.zone_coordinator.transfer_task("t1", "zone_a", "zone_b", 1.0)["transferred"])
        # zone_b is now full -> second transfer blocked.
        plat.zone_coordinator.zones["zone_a"]["active_tasks"].add("t2")
        self.assertFalse(plat.zone_coordinator.transfer_task("t2", "zone_a", "zone_b", 2.0)["transferred"])

        # Safety claim always beats higher task priority.
        resolved = plat.zone_coordinator.resolve_conflict(
            "res_1",
            [
                {"agent_id": "high_prio", "priority": 10, "requested_at": 0.0},
                {"agent_id": "safety", "priority": 0, "safety_critical": True, "requested_at": 5.0},
            ],
            t=6.0,
        )
        self.assertEqual(resolved["winner"], "safety")
        self.assertTrue(resolved["safety_override"])
        self.assertIn("zones", plat.snapshot())


if __name__ == "__main__":
    unittest.main()
