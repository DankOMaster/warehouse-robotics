#!/usr/bin/env python3
"""One graph search serves every route in the facility layer (roadmap step 3.2).

``FacilityMap.shortest_path`` and ``pathfinding.find_path`` used to be two separate
Dijkstra implementations. Both now call ``FacilityMap.search_route``; these tests keep
them equal and pin what the shared search does.
"""
from __future__ import annotations

import math
import random
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent

from valtoryn_facility.facility_model import FacilityMap, RouteSearch, load_facility  # noqa: E402
from valtoryn_facility.pathfinding import find_path  # noqa: E402

FACILITIES = sorted((ROOT / "facilities").glob("*.yaml"))


def sample_pairs(facility, seed, count=120):
    rng = random.Random(seed)
    nodes = sorted(facility.nodes)
    return [(rng.choice(nodes), rng.choice(nodes)) for _ in range(count)]


class EquivalenceTests(unittest.TestCase):
    def test_find_path_dijkstra_returns_exactly_what_shortest_path_returns(self):
        self.assertGreaterEqual(len(FACILITIES), 4)
        for path in FACILITIES:
            facility = load_facility(path)
            rng = random.Random(path.name)
            blocked_nodes = tuple(rng.sample(sorted(facility.nodes), 2))
            blocked_edges = tuple(rng.sample(sorted(facility.edges), 3))
            for a, b in sample_pairs(facility, path.name):
                with self.subTest(facility=path.name, start=a, goal=b):
                    route = facility.shortest_path(
                        a, b, blocked_nodes=blocked_nodes, blocked_edges=blocked_edges
                    )
                    result = find_path(
                        facility, a, b, algorithm="dijkstra",
                        blocked_nodes=blocked_nodes, blocked_edges=blocked_edges,
                    )
                    if route is None:
                        self.assertIsNone(result.route)
                    else:
                        self.assertEqual(result.route, route)

    def test_astar_finds_a_route_as_fast_as_dijkstra(self):
        for path in FACILITIES:
            facility = load_facility(path)
            for a, b in sample_pairs(facility, "astar" + path.name, 60):
                with self.subTest(facility=path.name, start=a, goal=b):
                    plain = facility.shortest_path(a, b)
                    fast = find_path(facility, a, b, algorithm="astar").route
                    self.assertEqual(plain is None, fast is None)
                    if plain is not None:
                        self.assertAlmostEqual(fast.duration, plain.duration, places=9)


class SearchRouteTests(unittest.TestCase):
    def setUp(self):
        self.corridor = load_facility(ROOT / "facilities" / "single_lane_corridor.yaml")
        self.ref = load_facility(ROOT / "facilities" / "warehouse_ref.yaml")

    def test_returns_a_route_search(self):
        found = self.corridor.search_route("bay_west", "bay_east")
        self.assertIsInstance(found, RouteSearch)
        self.assertEqual(found.route.node_ids[0], "bay_west")
        self.assertEqual(found.route.node_ids[-1], "bay_east")
        self.assertGreater(found.nodes_expanded, 0)
        self.assertEqual(found.penalty, 0.0)

    def test_a_blocked_end_gives_no_route_and_no_expansion(self):
        found = self.corridor.search_route("bay_west", "bay_east", blocked_nodes=["bay_east"])
        self.assertIsNone(found.route)
        self.assertEqual(found.nodes_expanded, 0)

    def test_an_unreachable_goal_still_reports_the_work_done(self):
        found = self.corridor.search_route("bay_west", "bay_east", blocked_nodes=["lane_mid"])
        self.assertIsNone(found.route)
        self.assertGreater(found.nodes_expanded, 0)

    def test_an_unknown_node_is_a_key_error(self):
        with self.assertRaises(KeyError):
            self.corridor.search_route("nowhere", "bay_east")

    def test_start_equal_to_goal_is_a_one_node_route(self):
        found = self.corridor.search_route("lane_e", "lane_e")
        self.assertEqual(found.route.node_ids, ("lane_e",))
        self.assertEqual(found.route.edge_ids, ())
        self.assertEqual(found.route.duration, 0.0)

    def test_an_edge_with_no_positive_speed_is_never_used(self):
        edge = self.corridor.edges["e_lanew_lanemid"]
        real = FacilityMap.effective_speed

        def speed(self_, e):
            return 0.0 if e.id == edge.id else real(self_, e)

        with mock.patch.object(FacilityMap, "effective_speed", speed):
            self.assertIsNone(self.corridor.search_route("bay_west", "bay_east").route)
            self.assertIsNone(find_path(self.corridor, "bay_west", "bay_east").route)

    def test_a_penalty_steers_the_route_but_is_not_in_its_duration(self):
        """Penalize the first lane of a route that has an alternative."""
        for a, b in sample_pairs(self.ref, "penalty", 200):
            base = self.ref.search_route(a, b)
            if base.route is None or len(base.route.edge_ids) < 3:
                continue
            first = base.route.edge_ids[0]
            steered = self.ref.search_route(
                a, b, edge_penalty=lambda edge, nxt, first=first: 1000.0 if edge.id == first else 0.0
            )
            if steered.route is not None and first not in steered.route.edge_ids:
                travel = sum(
                    self.ref.edge_length(self.ref.edges[e]) / self.ref.effective_speed(self.ref.edges[e])
                    for e in steered.route.edge_ids
                )
                self.assertAlmostEqual(steered.route.duration, travel, places=9)
                self.assertEqual(steered.penalty, 0.0)  # it avoided the penalized lane
                forced = self.ref.search_route(a, b, edge_penalty=lambda edge, nxt: 7.0)
                self.assertAlmostEqual(forced.penalty, 7.0 * len(forced.route.edge_ids))
                self.assertTrue(math.isclose(forced.route.duration, base.route.duration, rel_tol=1e-9))
                return
        self.fail("no pair with an alternative route was found; the test data changed")


if __name__ == "__main__":
    unittest.main()
