#!/usr/bin/env python3
"""Wait-for cycle detection has one implementation (roadmap step 3.2).

The coordinator and the twin engine used to carry separate copies. Both now call
``pathfinding.detect_deadlock_cycles``. The coordinator acts on the order of its
findings, so the order is pinned here as well as the set of cycles.
"""
from __future__ import annotations

import itertools
import random
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

from valtoryn_facility import coordinator_deadlocks, pathfinding  # noqa: E402
from valtoryn_facility.pathfinding import detect_deadlock_cycles  # noqa: E402


def brute_force(wait_for):
    """Every simple cycle by trying all robot orderings: slow, but obviously right."""
    robots = sorted(set(wait_for) | {b for outs in wait_for.values() for b in outs})
    found = set()
    for size in range(2, len(robots) + 1):
        for combo in itertools.permutations(robots, size):
            if combo[0] != min(combo):
                continue
            ring = combo + (combo[0],)
            if all(b in wait_for.get(a, ()) for a, b in zip(ring, ring[1:])):
                found.add(combo)
    return found


class CycleSetTests(unittest.TestCase):
    def test_a_three_robot_cycle(self):
        wf = {"amr_01": {"amr_02"}, "amr_02": {"amr_03"}, "amr_03": {"amr_01"}}
        self.assertEqual(detect_deadlock_cycles(wf), [["amr_01", "amr_02", "amr_03"]])

    def test_a_chain_and_a_self_wait_are_not_cycles(self):
        self.assertEqual(detect_deadlock_cycles({"a": {"b"}, "b": {"c"}}), [])
        self.assertEqual(detect_deadlock_cycles({"a": {"a"}}), [])
        self.assertEqual(detect_deadlock_cycles({}), [])

    def test_the_same_cycle_is_reported_once_starting_at_its_smallest_robot(self):
        cycles = detect_deadlock_cycles({"b": {"a"}, "a": {"b"}})
        self.assertEqual(cycles, [["a", "b"]])

    def test_matches_a_brute_force_search_on_random_graphs(self):
        rng = random.Random("cycles")
        with_cycle = 0
        for _ in range(400):
            names = [f"r{i}" for i in range(rng.randint(2, 6))]
            wf = {}
            for a in names:
                outs = {b for b in names if b != a and rng.random() < rng.choice([0.2, 0.4, 0.6])}
                if outs:
                    wf[a] = outs
            got = detect_deadlock_cycles(wf)
            expected = brute_force(wf)
            with_cycle += bool(expected)
            self.assertEqual({tuple(c) for c in got}, expected, wf)
            self.assertEqual(len(got), len(expected), "a cycle was reported twice")
        self.assertGreater(with_cycle, 100, "the random graphs stopped producing cycles")


class CycleOrderTests(unittest.TestCase):
    WAIT_FOR = {
        "r0": {"r2", "r4", "r5"}, "r1": {"r3", "r5"}, "r2": {"r0", "r1"},
        "r3": {"r1"}, "r4": {"r0", "r1", "r2", "r3", "r5"}, "r5": {"r1", "r2"},
    }
    # Produced by the loop that used to sit inside FleetCoordinator.detect_deadlocks
    # (start robots in sorted order, explicit stack, largest neighbour first). It is
    # pinned as a literal so a change of order, which would change which cycle the
    # coordinator resolves first, is a deliberate decision.
    EXPECTED = [
        ["r0", "r5", "r2"], ["r0", "r4"], ["r0", "r4", "r5", "r2"],
        ["r0", "r4", "r3", "r1", "r5", "r2"], ["r0", "r4", "r2"],
        ["r0", "r4", "r1", "r5", "r2"], ["r0", "r2"], ["r1", "r5"],
        ["r1", "r5", "r2"], ["r1", "r3"],
    ]

    def test_order_is_the_one_the_coordinator_always_used(self):
        self.assertEqual(detect_deadlock_cycles(self.WAIT_FOR), self.EXPECTED)


class SingleImplementationTests(unittest.TestCase):
    def test_the_coordinator_uses_the_shared_function(self):
        self.assertIs(coordinator_deadlocks.detect_deadlock_cycles, pathfinding.detect_deadlock_cycles)

    def test_the_coordinator_does_not_carry_its_own_cycle_search(self):
        source = Path(coordinator_deadlocks.__file__).read_text(encoding="utf-8")
        self.assertNotIn("seen_cycles", source)
        self.assertEqual(source.count("detect_deadlock_cycles("), 1)


if __name__ == "__main__":
    unittest.main()
