#!/usr/bin/env python3
"""Guards for the GitHub Actions setup.

The policy these tests protect: ``ci.yml`` gates pull requests and the default
branch and contains only deterministic checks; live Gazebo/Nav2 simulation is
timing dependent, so it lives in ``simulation.yml``, which runs on a schedule or
by hand and can never block a merge.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
SCRIPTS = ROOT / ".github" / "scripts"

# Anything that needs a running simulator must not appear in the gating workflow.
LIVE_SIMULATION_MARKERS = (
    "gazebo",
    "run_scenarios",
    "run_multi_robot_check",
    "run_3robot_gazebo_check",
    "ros-jazzy-navigation2",
    "ros-jazzy-ros-gz",
)

ACTION_REF = re.compile(r"^[\w.-]+/[\w./-]+@(v\d+(\.\d+){0,2}|[0-9a-f]{40})$")
REPO_PATH = re.compile(r"(?:tools|config|\.github/scripts)/[\w./-]+\.(?:py|sh|yaml)")


def load(name: str) -> dict:
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


def triggers(workflow: dict) -> set[str]:
    # PyYAML (YAML 1.1) reads the bare key `on` as the boolean True.
    on = workflow.get("on", workflow.get(True))
    return set(on) if isinstance(on, dict) else {on}


def every_step(workflow: dict):
    for job in workflow["jobs"].values():
        yield from job.get("steps", [])


class WorkflowFilesTests(unittest.TestCase):
    def test_the_expected_workflows_exist_and_the_old_one_is_gone(self):
        self.assertEqual(sorted(p.name for p in WORKFLOWS.glob("*.yml")), ["ci.yml", "simulation.yml"])

    def test_every_job_has_a_timeout_and_read_only_permissions(self):
        for name in ("ci.yml", "simulation.yml"):
            workflow = load(name)
            self.assertEqual(workflow["permissions"], {"contents": "read"}, name)
            for job_id, job in workflow["jobs"].items():
                with self.subTest(workflow=name, job=job_id):
                    self.assertIn("timeout-minutes", job)

    def test_every_action_is_pinned_to_a_version(self):
        for name in ("ci.yml", "simulation.yml"):
            for step in every_step(load(name)):
                ref = step.get("uses")
                if ref:
                    with self.subTest(workflow=name, action=ref):
                        self.assertRegex(ref, ACTION_REF)

    def test_repository_paths_used_by_the_workflows_exist(self):
        for name in ("ci.yml", "simulation.yml"):
            workflow = load(name)
            texts = [str(step.get("run", "")) for step in every_step(workflow)]
            matrix = workflow["jobs"].get("simulation", {}).get("strategy", {}).get("matrix", {})
            texts += [str(leg.get("run", "")) for leg in matrix.get("include", [])]
            for path in sorted({m for t in texts for m in REPO_PATH.findall(t)}):
                with self.subTest(workflow=name, path=path):
                    self.assertTrue((ROOT / path).is_file(), f"{name} runs missing file {path}")


class GatePolicyTests(unittest.TestCase):
    def test_ci_gates_pull_requests_and_the_default_branch(self):
        self.assertTrue({"pull_request", "push"} <= triggers(load("ci.yml")))

    def test_ci_contains_no_live_simulation(self):
        # Parsed content only: the explanatory comments may name Gazebo.
        text = yaml.safe_dump(load("ci.yml")).lower()
        for marker in LIVE_SIMULATION_MARKERS:
            with self.subTest(marker=marker):
                self.assertNotIn(marker, text)

    def test_simulation_can_never_block_a_merge(self):
        self.assertEqual(triggers(load("simulation.yml")), {"schedule", "workflow_dispatch"})

    def test_simulation_legs_are_independent_and_uniquely_named(self):
        strategy = load("simulation.yml")["jobs"]["simulation"]["strategy"]
        self.assertIs(strategy["fail-fast"], False)
        legs = strategy["matrix"]["include"]
        self.assertEqual(len(legs), 4)
        self.assertEqual(len({leg["artifact"] for leg in legs}), len(legs))
        self.assertEqual(len({leg["name"] for leg in legs}), len(legs))

    def test_the_result_job_requires_every_gating_job(self):
        jobs = load("ci.yml")["jobs"]
        others = sorted(job for job in jobs if job != "ci-result")
        self.assertEqual(sorted(jobs["ci-result"]["needs"]), others)
        # `always()` so it still reports (and fails) when a needed job failed.
        self.assertIn("always()", str(jobs["ci-result"]["if"]))


class ScriptTests(unittest.TestCase):
    def test_both_scripts_exist(self):
        self.assertTrue((SCRIPTS / "python-checks.sh").is_file())
        self.assertTrue((SCRIPTS / "install-ros-deps.sh").is_file())

    @unittest.skipIf(shutil.which("bash") is None, "bash is not available")
    def test_ros_installer_rejects_an_unknown_profile_before_touching_apt(self):
        for args in ([], ["nonsense"]):
            with self.subTest(args=args):
                result = subprocess.run(
                    ["bash", str(SCRIPTS / "install-ros-deps.sh"), *args],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn("usage", result.stderr)

    def test_python_checks_runs_every_check_the_old_workflow_ran(self):
        text = (SCRIPTS / "python-checks.sh").read_text(encoding="utf-8")
        for needle in (
            "ruff check .",
            "tools/check_docs.py",
            "tools/check_config.py",
            "tools/check_thresholds.py",
            "tools/check_interfaces.py",
            "tools/check_facility.py",
            "tools/run_fleet_sim.py",
            "unittest discover -s tests",
            "tools/run_drive_bench_check.py",
        ):
            with self.subTest(check=needle):
                self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
