#!/usr/bin/env python3
"""Tests for the E3 report schema/validator, campaign runner checks, and
site-pilot envelope gate (issues #21, #22, #23).

All fixtures are synthetic test data for the arithmetic and refusal paths.
They are never evidence.
"""

from __future__ import annotations

import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import yaml

from valtoryn_tooling import e3_campaign, e3_report, site_pilot_eval

ROOT = Path(__file__).resolve().parent.parent
REPORT_TEMPLATE = ROOT / "config" / "e3" / "report-template.json"
CAMPAIGN_TEMPLATE = ROOT / "config" / "e3" / "campaign-template.yaml"


def _pass_report() -> dict:
    return {
        "schema_version": "1.0.0",
        "tool": "e3_campaign",
        "campaign_id": "unit-test-campaign",
        "robot": "valtoryn-ref-amr",
        "variant": "diff-v1",
        "evidence": "E3",
        "evidence_note": "unit test fixture",
        "ground_truth": {
            "method": "total_station",
            "reference": "traverse TS-01 calibration 2026-12",
            "uncertainty_m": 0.005,
            "clock_sync": "PTP",
        },
        "conditions": [
            {
                "id": f"{floor}-0kg-straight",
                "floor": floor,
                "payload_kg": 0.0,
                "speed_mps": 0.6,
                "manoeuvre": "straight_10m",
                "runs": 5,
                "metrics": {
                    "position_rmse_m": {
                        "n": 5, "mean": 0.01, "stdev": 0.001,
                        "upper95": 0.012, "lower95": 0.008,
                    }
                },
                "thresholds": [{
                    "id": "T-F4-01", "field": "position_rmse_m",
                    "status": "MEASURED", "value": 0.05, "comparator": "<=",
                    "tested": 0.012, "verdict": "pass",
                }],
            }
            for floor in ("concrete", "epoxy")
        ],
        "domain": {
            "floors": ["concrete", "epoxy"],
            "payloads_kg": [0.0],
            "speeds_mps": [0.6],
            "manoeuvres": ["straight_10m"],
        },
        "acceptance_criteria": {
            "rows_applied": 2, "rows_unmeasured": 0, "rows_breached": 0,
            "all_measured": True, "all_pass": True,
        },
        "fault_injection": [{
            "id": "FI-01",
            "fault": "CAN cable disconnect during motion",
            "expected_reaction": "drive stop within recorded time",
            "result": "pass",
        }],
        "blockers": [],
        "status": "pass",
    }


def _missions(source: str, duration: float = 100.0, **extra) -> list[dict]:
    return [
        {"task_id": f"task-{i}", "source": source, "duration_s": duration + i,
         "success": True, **extra}
        for i in range(3)
    ]


class E3ReportValidatorTests(unittest.TestCase):
    def test_valid_pass_report_is_accepted(self):
        self.assertEqual(e3_report.validate_report(_pass_report()), [])

    def test_template_is_rejected(self):
        template = json.loads(REPORT_TEMPLATE.read_text(encoding="utf-8"))
        errors = e3_report.validate_report(template)
        self.assertTrue(errors)
        self.assertTrue(any("placeholder" in e for e in errors), errors)
        self.assertTrue(any("blocker" in e for e in errors), errors)

    def test_missing_required_fields_rejected(self):
        for field in ("tool", "evidence", "status", "campaign_id", "ground_truth",
                      "conditions", "domain", "acceptance_criteria", "fault_injection"):
            with self.subTest(field=field):
                report = _pass_report()
                del report[field]
                self.assertTrue(e3_report.validate_report(report))

    def test_placeholder_words_rejected(self):
        for bad in ("<replace>", "TBD", "todo: fill", "unknown", "placeholder"):
            with self.subTest(bad=bad):
                report = _pass_report()
                report["ground_truth"]["reference"] = bad
                errors = e3_report.validate_report(report)
                self.assertTrue(any("ground_truth.reference" in e for e in errors), errors)

    def test_missing_uncertainty_or_clock_sync_rejected(self):
        for field in ("uncertainty_m", "clock_sync"):
            with self.subTest(field=field):
                report = _pass_report()
                del report["ground_truth"][field]
                errors = e3_report.validate_report(report)
                self.assertTrue(any(field in e for e in errors), errors)

    def test_breaching_threshold_marked_pass_is_rejected(self):
        report = _pass_report()
        report["conditions"][0]["metrics"]["position_rmse_m"]["upper95"] = 0.08
        report["conditions"][0]["thresholds"][0]["tested"] = 0.08
        errors = e3_report.validate_report(report)
        self.assertTrue(any("breaches" in e for e in errors), errors)

    def test_under_sampled_metric_is_rejected(self):
        report = _pass_report()
        report["conditions"][0]["metrics"]["position_rmse_m"]["n"] = 3
        errors = e3_report.validate_report(report)
        self.assertTrue(any("n=3" in e for e in errors), errors)

    def test_malformed_domain_returns_errors_without_crashing(self):
        report = _pass_report()
        report["domain"]["payloads_kg"] = ["heavy"]
        report["domain"]["speeds_mps"] = "fast"
        errors = e3_report.validate_report(report)
        self.assertTrue(any("payloads_kg" in e for e in errors), errors)
        self.assertTrue(any("speeds_mps" in e for e in errors), errors)

    def test_hand_edited_domain_is_rejected(self):
        report = _pass_report()
        report["domain"]["floors"].append("expansion_joint")
        errors = e3_report.validate_report(report)
        self.assertTrue(any("does not match the measured conditions" in e for e in errors), errors)

    def test_pass_with_unmeasured_threshold_is_rejected(self):
        report = _pass_report()
        row = report["conditions"][0]["thresholds"][0]
        row["status"] = "PROPOSED"
        row["verdict"] = "unmeasured"
        errors = e3_report.validate_report(report)
        self.assertTrue(any("not MEASURED" in e or "verdict" in e for e in errors), errors)

    def test_pass_with_too_few_repeats_is_rejected(self):
        report = _pass_report()
        report["conditions"][0]["runs"] = 2
        errors = e3_report.validate_report(report)
        self.assertTrue(any("repeat" in e for e in errors), errors)

    def test_pass_without_fault_injection_is_rejected(self):
        report = _pass_report()
        report["fault_injection"] = []
        errors = e3_report.validate_report(report)
        self.assertTrue(any("fault-injection" in e for e in errors), errors)

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            valid = Path(tmp) / "report.json"
            valid.write_text(json.dumps(_pass_report()), encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(e3_report.main([str(valid)]), 0)
            self.assertIn("valid E3 report", buf.getvalue())

            invalid = Path(tmp) / "invalid.json"
            invalid.write_text(json.dumps({"tool": "e3_campaign"}), encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(e3_report.main([str(invalid)]), 1)


class E3CampaignReportTests(unittest.TestCase):
    def test_campaign_report_preserves_fault_injection_and_acceptance(self):
        manifest = copy.deepcopy(e3_campaign.load_manifest(CAMPAIGN_TEMPLATE))
        manifest["fault_injection"] = [{
            "id": "FI-01", "fault": "cable pull",
            "expected_reaction": "controlled stop", "result": "not_run",
        }]
        report, code, _ = e3_campaign.evaluate(manifest)
        self.assertEqual(code, 2)
        self.assertEqual(report["schema_version"], "1.0.0")
        self.assertEqual(report["fault_injection"], manifest["fault_injection"])
        self.assertEqual(report["acceptance_criteria"]["all_pass"], False)
        self.assertEqual(report["acceptance_criteria"]["rows_applied"], 0)
        json.dumps(report, allow_nan=False)

    def test_campaign_refuses_min_runs_below_floor_and_speed_inflation(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            runs = []
            for r in range(3):
                log = t / f"r{r}.jsonl"
                samples = [
                    {"t": 0.1 * i, "gt_x": 0.0, "gt_y": 0.0, "est_x": 0.01, "est_y": 0.0,
                     "cmd_vx": 0.2, "act_vx": 0.2, "floor": "concrete", "payload_kg": 0.0}
                    for i in range(5)
                ]
                log.write_text("\n".join(json.dumps(s) for s in samples) + "\n", encoding="utf-8")
                runs.append({"path": str(log), "run": r})
            manifest = {
                "schema_version": "1.0.0",
                "campaign_id": "speed-test",
                "robot": "valtoryn-ref-amr",
                "variant": "diff-v1",
                "ground_truth": {"method": "motion_capture", "reference": "rig-A"},
                "fault_injection": [{
                    "id": "FI-01", "fault": "stop", "expected_reaction": "halt", "result": "pass",
                }],
                "conditions": [{
                    "id": "c-0", "floor": "concrete", "payload_kg": 0.0,
                    "speed_mps": 1.0, "manoeuvre": "straight_10m", "runs": runs,
                }],
            }
            thresholds = t / "thr.yaml"
            thresholds.write_text(yaml.safe_dump({
                "schema_version": "1.0.0",
                "rows": [{
                    "id": "T-1", "dimension": "F4", "metric": "rmse",
                    "metric_field": "position_rmse_m", "tool": "tools/eval_run.py",
                    "unit": "m", "comparator": "<=", "value": 0.05,
                    "status": "MEASURED", "evidence": "E3", "source": "test",
                    "measured_from": "log.jsonl",
                }],
            }), encoding="utf-8")
            report, code, lines = e3_campaign.evaluate(manifest, min_runs=3, thresholds_path=thresholds)
            self.assertEqual(code, 2)
            self.assertNotEqual(report["status"], "pass")
            self.assertTrue(any("cmd_vx" in line for line in lines), lines)

            # Fix cmd_vx to reach speed_mps, but keep min_runs=3: must still refuse pass!
            for run in runs:
                log = Path(run["path"])
                updated = [
                    dict(json.loads(line), cmd_vx=1.0, act_vx=1.0)
                    for line in log.read_text(encoding="utf-8").splitlines() if line
                ]
                log.write_text("\n".join(json.dumps(s) for s in updated) + "\n", encoding="utf-8")
            report2, code2, lines2 = e3_campaign.evaluate(manifest, min_runs=3, thresholds_path=thresholds)
            self.assertEqual(code2, 2)
            self.assertEqual(report2["status"], "incomplete")
            self.assertTrue(any("min-runs" in line for line in lines2), lines2)


class SitePilotEnvelopeTests(unittest.TestCase):
    def test_no_domain_fields_ignores_unused_e3_report(self):
        bad = {"tool": "e3_campaign", "status": "incomplete"}
        report = site_pilot_eval.evaluate(
            _missions("site"), _missions("sim"), evidence="E4", safety_case="SC-001", e3_report=bad
        )
        self.assertTrue(report["claim_allowed"], report["claim_blockers"])
        self.assertEqual(report["envelope"]["status"], "not_exercised")

    def test_domain_fields_without_e3_report_are_refused(self):
        site = _missions("site", floor="concrete", payload_kg=0.0, speed_mps=0.6)
        report = site_pilot_eval.evaluate(
            site, _missions("sim"), evidence="E4", safety_case="SC-001"
        )
        self.assertFalse(report["claim_allowed"])
        self.assertEqual(report["envelope"]["status"], "missing_e3_report")

    def test_incomplete_mission_envelope_dimensions_refused(self):
        site = _missions("site", floor="concrete", payload_kg=0.0, speed_mps=0.6)
        del site[1]["speed_mps"]
        report = site_pilot_eval.evaluate(
            site, _missions("sim"), evidence="E4", safety_case="SC-001", e3_report=_pass_report()
        )
        self.assertFalse(report["claim_allowed"])
        self.assertEqual(report["envelope"]["status"], "out_of_envelope")

    def test_untested_combination_refused(self):
        e3 = _pass_report()
        e3["conditions"].append({
            "id": "concrete-50kg-0p3",
            "floor": "concrete", "payload_kg": 50.0, "speed_mps": 0.3,
            "manoeuvre": "straight_10m", "runs": 5,
            "metrics": {"position_rmse_m": {"n": 5, "mean": 0.01, "stdev": 0.001, "upper95": 0.012, "lower95": 0.008}},
            "thresholds": [{"id": "T-F4-01", "field": "position_rmse_m", "status": "MEASURED", "value": 0.05, "comparator": "<=", "tested": 0.012, "verdict": "pass"}],
        })
        e3["domain"]["payloads_kg"] = [0.0, 50.0]
        e3["domain"]["speeds_mps"] = [0.3, 0.6]
        e3["acceptance_criteria"]["rows_applied"] = 3
        site = _missions("site", floor="concrete", payload_kg=50.0, speed_mps=0.6)
        report = site_pilot_eval.evaluate(
            site, _missions("sim"), evidence="E4", safety_case="SC-001", e3_report=e3
        )
        self.assertFalse(report["claim_allowed"])
        self.assertEqual(report["envelope"]["status"], "out_of_envelope")

    def test_variant_mismatch_refused(self):
        site = _missions("site", floor="concrete", payload_kg=0.0, speed_mps=0.6)
        report = site_pilot_eval.evaluate(
            site, _missions("sim"), evidence="E4", safety_case="SC-001",
            e3_report=_pass_report(), expected_variant="diff-v2-dual-lidar",
        )
        self.assertFalse(report["claim_allowed"])
        self.assertEqual(report["envelope"]["status"], "variant_mismatch")

    def test_loader_rejects_boolean_and_bad_envelope_fields(self):
        for row in (
            {"payload_kg": True},
            {"speed_mps": False},
            {"duration_s": True},
            {"floor": ""},
            {"payload_kg": -1.0},
            {"speed_mps": "fast"},
        ):
            with self.subTest(row=row):
                with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as f:
                    base = {"task_id": "t", "source": "site", "duration_s": 1.0, "success": True}
                    base.update(row)
                    f.write(json.dumps(base) + "\n")
                with self.assertRaises(SystemExit):
                    site_pilot_eval.load_jsonl(f.name)

    def test_cli_enforces_envelope_and_reports_out_of_envelope(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "site.jsonl"
            sim = Path(tmp) / "sim.jsonl"
            e3 = Path(tmp) / "e3.json"
            out = Path(tmp) / "report.json"
            site.write_text("\n".join(json.dumps(r) for r in _missions(
                "site", floor="expansion_joint", payload_kg=0.0, speed_mps=0.6
            )) + "\n", encoding="utf-8")
            sim.write_text("\n".join(json.dumps(r) for r in _missions("sim")) + "\n", encoding="utf-8")
            e3.write_text(json.dumps(_pass_report()), encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                code = site_pilot_eval.main([
                    str(site), "--sim", str(sim), "--evidence", "E4",
                    "--safety-case", "SC-001", "--e3-report", str(e3), "--out", str(out),
                ])
            self.assertEqual(code, 2)
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(payload["envelope"]["status"], "out_of_envelope")


if __name__ == "__main__":
    unittest.main()
