#!/usr/bin/env python3
"""Guards for the GitHub Actions CI/CD and container setup.

The policy these tests protect: ``ci.yml`` gates pull requests and the default
branch and contains only deterministic checks; live Gazebo/Nav2 simulation is
timing dependent, so it lives in ``simulation.yml``, which runs on a schedule or
by hand and can never block a merge; ``release.yml`` handles tagged CD
packaging, container publishing, and GitHub Releases.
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
EXPECTED_WORKFLOWS = ["audit.yml", "ci.yml", "release.yml", "simulation.yml"]

# Anything that needs a running simulator must not appear in the gating workflow.
LIVE_SIMULATION_MARKERS = (
    "gazebo",
    "run_scenarios",
    "run_multi_robot_check",
    "run_3robot_gazebo_check",
    "ros-jazzy-navigation2",
    "ros-jazzy-ros-gz",
)

ACTION_SHA_REF = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
IMAGE_DIGEST_REF = re.compile(r"^[\w./:-]+@sha256:[0-9a-f]{64}$")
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
        self.assertEqual(
            sorted(p.name for p in WORKFLOWS.glob("*.yml")),
            EXPECTED_WORKFLOWS,
        )

    def test_every_job_has_a_timeout_and_read_only_default_permissions(self):
        for name in EXPECTED_WORKFLOWS:
            workflow = load(name)
            self.assertEqual(workflow["permissions"], {"contents": "read"}, name)
            for job_id, job in workflow["jobs"].items():
                with self.subTest(workflow=name, job=job_id):
                    self.assertIn("timeout-minutes", job)

    def test_every_action_is_pinned_to_a_commit_sha(self):
        for name in EXPECTED_WORKFLOWS:
            for step in every_step(load(name)):
                ref = step.get("uses")
                if ref:
                    with self.subTest(workflow=name, action=ref):
                        self.assertRegex(ref, ACTION_SHA_REF)

    def test_every_container_image_is_pinned_by_digest(self):
        for name in EXPECTED_WORKFLOWS:
            workflow = load(name)
            for job_id, job in workflow["jobs"].items():
                container = job.get("container")
                if isinstance(container, dict) and "image" in container:
                    with self.subTest(workflow=name, job=job_id):
                        self.assertRegex(container["image"], IMAGE_DIGEST_REF)
                elif isinstance(container, str):
                    with self.subTest(workflow=name, job=job_id):
                        self.assertRegex(container, IMAGE_DIGEST_REF)

    def test_repository_paths_used_by_the_workflows_exist(self):
        for name in EXPECTED_WORKFLOWS:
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

    def test_the_gate_makes_no_network_advisory_lookup(self):
        # pip-audit asks PyPI/OSV about advisories published after the commit was
        # made, so its verdict changes with no code change and needs the network.
        # It belongs in audit.yml (weekly) and release.yml, never in the PR gate.
        gate = yaml.safe_dump(load("ci.yml")).lower()
        script = (SCRIPTS / "python-checks.sh").read_text(encoding="utf-8")
        for text in (gate, script):
            for marker in ("--vulns", "pip-audit", "pip_audit"):
                with self.subTest(marker=marker):
                    self.assertNotIn(marker, text)

    def test_the_vulnerability_audit_runs_on_a_schedule_and_never_gates(self):
        workflow = load("audit.yml")
        self.assertEqual(triggers(workflow), {"schedule", "workflow_dispatch"})
        steps = "\n".join(str(s.get("run", "")) for s in every_step(workflow))
        self.assertIn("tools/audit_deps.py --vulns", " ".join(steps.split()))

    def test_release_triggers_only_on_tags_or_manual_dispatch(self):
        workflow = load("release.yml")
        on = workflow.get("on", workflow.get(True))
        self.assertEqual(set(on), {"push", "workflow_dispatch"})
        self.assertIn("tags", on["push"])
        self.assertNotIn("branches", on["push"])

    def test_the_result_job_requires_every_gating_job(self):
        jobs = load("ci.yml")["jobs"]
        others = sorted(job for job in jobs if job != "ci-result")
        self.assertEqual(sorted(jobs["ci-result"]["needs"]), others)
        # `always()` so it still reports (and fails) when a needed job failed.
        self.assertIn("always()", str(jobs["ci-result"]["if"]))


class ContainerFilesTests(unittest.TestCase):
    def test_dockerfiles_are_pinned_and_configured(self):
        for rel in ("Dockerfile", "Dockerfile.ros"):
            dockerfile = ROOT / rel
            self.assertTrue(dockerfile.is_file(), rel)
            text = dockerfile.read_text(encoding="utf-8")
            from_lines = [
                line.split()[1]
                for line in text.splitlines()
                if line.strip().upper().startswith("FROM ")
            ]
            self.assertTrue(from_lines, rel)
            for image in from_lines:
                with self.subTest(file=rel, image=image):
                    self.assertRegex(image, IMAGE_DIGEST_REF)

        api_text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("USER valtoryn", api_text)
        self.assertIn("HEALTHCHECK ", api_text)
        self.assertTrue((ROOT / ".dockerignore").is_file())

    def test_dependabot_monitors_actions_pip_and_docker(self):
        dep = yaml.safe_load((ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
        ecosystems = {entry["package-ecosystem"] for entry in dep["updates"]}
        self.assertEqual(ecosystems, {"github-actions", "pip", "docker"})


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

    def test_python_checks_runs_every_required_check(self):
        text = (SCRIPTS / "python-checks.sh").read_text(encoding="utf-8")
        for needle in (
            "ruff check .",
            "src/valtoryn_facility/valtoryn_facility",
            "tools/check_docs.py",
            "tools/check_config.py",
            "tools/check_thresholds.py",
            "tools/check_interfaces.py",
            "tools/check_facility.py",
            "tools/run_fleet_sim.py",
            "coverage run -m unittest discover -s tests",
            "coverage report",
            "tools/build_packages.py",
            "tools/gen_sbom.py",
            "tools/audit_deps.py",
            "tools/run_drive_bench_check.py",
        ):
            with self.subTest(check=needle):
                self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
