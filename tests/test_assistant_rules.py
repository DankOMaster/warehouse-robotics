#!/usr/bin/env python3
"""The assistant answers through an ordered table of small rules (roadmap step 4.3).

``handle`` used to be one 256-line function. Each rule is now its own method, tried in the order
of ``WarehouseAssistant._RULES``; the first one that returns a reply wins. The order is the
contract (several rules can match one prompt), so it is pinned here, together with cases that
need it, the fall-through for a scenario name that matches nothing, and size limits.
"""
from __future__ import annotations

import ast
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_warehouse_ai2 import _build_stack
from valtoryn_facility import assistant as assistant_module
from valtoryn_facility.assistant import WarehouseAssistant

ORDER = [
    "_emergency_stop", "_sim_controls", "_assign_nearest", "_low_battery", "_idle_robots", "_create_task",
    "_optimize_routes", "_completed_tasks", "_congestion", "_replenish", "_inventory", "_scenario", "_add_robot",
]
MAX_HANDLE_LINES = 50
MAX_RULE_LINES = 40


class RuleTableTests(unittest.TestCase):
    def test_the_rules_run_in_this_order(self):
        self.assertEqual([r.__name__ for r in WarehouseAssistant._RULES], ORDER)

    def test_every_rule_method_is_in_the_table(self):
        rules = {r.__name__ for r in WarehouseAssistant._RULES}
        defined = {n for n, f in vars(WarehouseAssistant).items() if callable(f) and n in rules}
        self.assertEqual(defined, set(ORDER))


class BehaviourTests(unittest.TestCase):
    def setUp(self):
        _, self.service, self.sim, self.twin = _build_stack(4)
        self.ask = self.twin.assistant.handle

    def intent(self, prompt: str) -> str:
        return self.ask(prompt)["intent"]

    def test_an_empty_prompt_is_refused_before_the_state_is_read(self):
        reply = self.ask("   ")
        self.assertFalse(reply["ok"])
        self.assertEqual(reply["intent"], "empty")

    def test_the_first_matching_rule_wins(self):
        # "emergency stop" (rule 1) beats "pause" (rule 2); "pause" beats "idle" (rule 5)
        self.assertEqual(self.intent("pause everything after an emergency stop"), "trigger_estop")
        self.assertEqual(self.intent("pause and show idle robots"), "sim_pause")
        # "low battery" (rule 4) beats "idle" (rule 5); "assign nearest" (rule 3) beats "battery" (rule 4)
        self.assertEqual(self.intent("idle robots with low battery"), "query_low_battery")
        self.assertEqual(self.intent("assign the nearest robot with low battery"), "assign_nearest_robot")

    def test_releasing_the_estop_is_a_branch_of_the_estop_rule(self):
        self.ask("emergency stop")
        self.assertEqual(self.intent("release the emergency stop"), "release_estop")

    def test_a_scenario_name_that_matches_nothing_falls_through_to_the_later_rules(self):
        self.assertEqual(self.intent("scenario nonsense"), "help")
        self.assertEqual(self.intent("scenario nonsense add robot"), "add_robot")
        self.assertEqual(self.intent("run the high demand scenario"), "run_scenario")

    def test_unrelated_prompts_get_the_honest_help_text(self):
        reply = self.ask("what is the weather")
        self.assertEqual(reply["intent"], "help")
        self.assertIn("Local rule-based assistant", reply["message"])
        self.assertEqual(reply["data"]["fleet_size"], 4)

    def test_both_task_rules_read_the_drop_node_the_same_way(self):
        self.assertEqual(self.service.facility.nodes.keys() >= {"drop_2", "drop_3"}, True)
        for text, drop in (("dock 2", "drop_2"), ("drop_3", "drop_3"), ("somewhere", None)):
            default = self.twin.assistant._drop_node("somewhere")
            self.assertEqual(self.twin.assistant._drop_node(text), drop or default)
        order = self.ask("create a task from shelf a to dock 3")["data"]["order"]
        self.assertEqual(order["dropoff_node"], "drop_3")

    def test_mode_always_reports_local_rule_parser_regardless_of_api_keys(self):
        clean_env = {
            k: v for k, v in os.environ.items() if k not in ("OPENAI_API_KEY", "GEMINI_API_KEY")
        }
        with patch.dict(os.environ, clean_env, clear=True):
            self.assertEqual(self.twin.assistant.mode, "local_rule_parser")
            self.assertEqual(self.ask("   ")["mode"], "local_rule_parser")

        for env_override in (
            {"OPENAI_API_KEY": "test-openai-key"},
            {"GEMINI_API_KEY": "test-gemini-key"},
            {"OPENAI_API_KEY": "test-openai-key", "GEMINI_API_KEY": "test-gemini-key"},
        ):
            with self.subTest(env=sorted(env_override)):
                with patch.dict(os.environ, env_override, clear=False):
                    self.assertEqual(self.twin.assistant.mode, "local_rule_parser")
                    self.assertEqual(self.ask("   ")["mode"], "local_rule_parser")


class SizeTests(unittest.TestCase):
    def test_handle_and_every_rule_stay_small(self):
        tree = ast.parse(Path(assistant_module.__file__).read_text(encoding="utf-8"))
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "WarehouseAssistant")
        sizes = {m.name: m.end_lineno - m.lineno + 1 for m in cls.body if isinstance(m, ast.FunctionDef)}
        self.assertLessEqual(sizes["handle"], MAX_HANDLE_LINES)
        for name in ORDER:
            self.assertLessEqual(sizes[name], MAX_RULE_LINES, name)


if __name__ == "__main__":
    unittest.main()
