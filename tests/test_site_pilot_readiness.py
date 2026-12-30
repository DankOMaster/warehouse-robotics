"""Tests for the E4 site-pilot readiness gate (issue #22, SP-G1).

The gate must refuse a pilot on incomplete evidence, invalid/stale/unsigned E3
reports, robot/variant mismatches, out-of-envelope site conditions or untested
combinations, or undefined hardware fault reactions, and must never claim the
safety case itself was verified.
"""

from __future__ import annotations

import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent

from valtoryn_tooling import site_pilot_eval as spe  # noqa: E402
from valtoryn_tooling import site_pilot_readiness as spr  # noqa: E402

TEMPLATE = ROOT / "config" / "e4" / "site-pilot-template.yaml"
FIXED_NOW = datetime(2026, 12, 26, 12, 0, 0, tzinfo=timezone.utc)


def _e3_report(
    status: str = "pass",
    tool: str = "e3_campaign",
    evidence: str = "E3",
    **overrides,
) -> dict:
    conditions = []
    passing = status == "pass"
    for floor in ("concrete", "epoxy"):
        for payload in (0.0, 25.0, 50.0):
            for speed in (0.3, 0.6):
                cid = f"{floor}-{int(payload)}kg-{speed}".replace(".", "p")
                conditions.append({
                    "id": cid,
                    "floor": floor,
                    "payload_kg": payload,
                    "speed_mps": speed,
                    "manoeuvre": "straight_10m",
                    "runs": 5,
                    "metrics": {
                        "position_rmse_m": {
                            "n": 5, "mean": 0.01, "stdev": 0.001,
                            "upper95": 0.012, "lower95": 0.008,
                        }
                    },
                    "thresholds": [{
                        "id": "T-F4-01",
                        "field": "position_rmse_m",
                        "status": "MEASURED" if passing else "PROPOSED",
                        "value": 0.05,
                        "comparator": "<=",
                        "tested": 0.012,
                        "verdict": "pass" if passing else "unmeasured",
                    }],
                })
    report = {
        "schema_version": "1.0.0",
        "tool": tool,
        "evidence": evidence,
        "status": status,
        "campaign_id": "pilot-unit-test-campaign",
        "robot": "valtoryn-ref-amr",
        "variant": "diff-v1",
        "generated_at": "2026-12-20T10:00:00Z",
        "signature": {"signed_by": "qa-lead", "value": "sig-abc123"},
        "ground_truth": {
            "method": "motion_capture",
            "reference": "mocap-rig-A calibration 2026-12",
            "uncertainty_m": 0.01,
            "clock_sync": "PTP",
        },
        "conditions": conditions,
        "domain": {
            "floors": ["concrete", "epoxy"],
            "payloads_kg": [0.0, 25.0, 50.0],
            "speeds_mps": [0.3, 0.6],
            "manoeuvres": ["straight_10m"],
            "min_aisle_width_m": 1.7,
        },
        "acceptance_criteria": {
            "rows_applied": len(conditions) if passing else 0,
            "rows_unmeasured": 0 if passing else len(conditions),
            "rows_breached": 0,
            "all_measured": passing,
            "all_pass": passing,
        },
        "fault_injection": [{
            "id": "FI-01",
            "fault": "CAN cable disconnect during motion",
            "expected_reaction": "drive stop within recorded time",
            "result": "pass" if passing else "not_run",
        }],
        "blockers": [] if passing else ["campaign incomplete"],
    }
    report.update(overrides)
    return report


def _write_resolved_matrix(tmp: Path) -> Path:
    path = tmp / "FAULT_REACTION_MATRIX.md"
    path.write_text(
        "# Fault-reaction matrix\n\n"
        "## 1. Software\n\n"
        "## 2. Hardware reactions\n\n"
        "| # | Fault / condition | Intended owner | Status |\n"
        "|---|---|---|---|\n"
        "| 12 | Emergency stop pressed | Safety controller | DEFINED (HW-01) |\n\n"
        "## 3. E4 enforcement\n",
        encoding="utf-8",
    )
    return path


def _record(tmp: Path, e3: dict | None = None, **overrides) -> dict:
    e3_path = tmp / "e3_campaign.json"
    e3_path.write_text(json.dumps(e3 if e3 is not None else _e3_report()), encoding="utf-8")
    record = {
        "schema_version": "1.0.0",
        "pilot_id": "pilot-unit-test",
        "site": "warehouse-A",
        "robot": "valtoryn-ref-amr",
        "variant": "diff-v1",
        "phase5_closure": "phase5-closure-2026-12",
        "e3_report": str(e3_path),
        "site_agreement": "agreement-2026-12",
        "safety_case": "iso-3691-4-case-ref",
        "site_survey": "survey-2026-12",
        "logging_plan": "both logs JSONL per SITE_PILOT section 3",
        "domain": {
            "floors": ["concrete", "epoxy"],
            "max_payload_kg": 50,
            "max_speed_mps": 0.6,
            "min_aisle_width_m": 1.8,
        },
        "task_mix": [
            {"class": "pick_drop", "missions": 4, "repeats": 5},
            {"class": "aisle_transit", "missions": 3, "repeats": 5},
            {"class": "cross_aisle", "missions": 3, "repeats": 5},
        ],
    }
    record.update(overrides)
    return record


def _checks(report: dict, cid: str) -> dict:
    return next(c for c in report["checks"] if c["id"] == cid)


class RecordValidationTest(unittest.TestCase):
    def test_template_is_structurally_valid(self):
        self.assertEqual(spr.validate_record(spr.load_record(TEMPLATE)), [])

    def test_duplicate_floors_are_rejected(self):
        record = copy.deepcopy(spr.load_record(TEMPLATE))
        record["domain"]["floors"] = ["concrete", "concrete"]
        self.assertTrue(any("duplicates" in e for e in spr._semantic_errors(record)))

    def test_duplicate_task_classes_are_rejected(self):
        record = copy.deepcopy(spr.load_record(TEMPLATE))
        record["task_mix"][1]["class"] = record["task_mix"][0]["class"]
        self.assertTrue(any("duplicate task classes" in e for e in spr._semantic_errors(record)))

    def test_validate_only_cli(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = spr.main([str(TEMPLATE), "--validate-only"])
        self.assertEqual(code, 0, buf.getvalue())
        self.assertIn("valid readiness record", buf.getvalue())


class ReadinessTest(unittest.TestCase):
    def test_complete_record_on_a_passing_e3_is_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            report, code, lines = spr.evaluate(
                _record(t),
                as_of=FIXED_NOW,
                fault_matrix_path=_write_resolved_matrix(t),
            )
            self.assertEqual(code, 0, lines)
            self.assertEqual(report["status"], "ready")
            self.assertEqual(report["decision"], "READY")
            self.assertEqual(report["blocked_checks"], [])
            self.assertEqual(report["reasons"], [])
            self.assertTrue(all(c["status"] == "pass" for c in report["checks"]), report["checks"])
            self.assertEqual(report["warnings"], [])
            self.assertFalse(report["safety_boundary"]["safety_certified"])
            self.assertFalse(report["safety_boundary"]["production_ready"])

    def test_real_repo_fault_matrix_blocks_readiness(self):
        with tempfile.TemporaryDirectory() as tmp:
            report, code, lines = spr.evaluate(_record(Path(tmp)), as_of=FIXED_NOW)
            self.assertEqual(code, 2)
            self.assertEqual(report["decision"], "BLOCKED")
            self.assertEqual(_checks(report, "FRM-1")["status"], "blocked")
            self.assertIn("FRM-1", report["blocked_checks"])
            self.assertTrue(any("FRM-1" in line for line in lines))

    def test_template_is_blocked_by_placeholders(self):
        report, code, lines = spr.evaluate(spr.load_record(TEMPLATE), as_of=FIXED_NOW)
        self.assertEqual(code, 2)
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["decision"], "BLOCKED")
        self.assertTrue(any("placeholder" in line for line in lines), lines)
        self.assertFalse(any(c["id"] == "SP-2a" for c in report["checks"]),
                         "a placeholder E3 path must not be opened")

    def test_unmeasured_e3_campaign_blocks_the_pilot(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            report, code, lines = spr.evaluate(
                _record(t, e3=_e3_report(status="thresholds_unmeasured")),
                as_of=FIXED_NOW,
                fault_matrix_path=_write_resolved_matrix(t),
            )
            self.assertEqual(code, 2)
            self.assertEqual(_checks(report, "SP-2a")["status"], "blocked")
            self.assertTrue(any("SP-2a" in line for line in lines), lines)

    def test_invalid_e3_report_blocks_the_pilot(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            e3 = _e3_report()
            del e3["ground_truth"]
            report, code, _ = spr.evaluate(
                _record(t, e3=e3), as_of=FIXED_NOW, fault_matrix_path=_write_resolved_matrix(t)
            )
            self.assertEqual(code, 2)
            self.assertEqual(_checks(report, "SP-2b")["status"], "blocked")
            self.assertIn("ground_truth", _checks(report, "SP-2b")["detail"])

    def test_tampered_e3_domain_blocks_the_pilot(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            e3 = _e3_report()
            e3["domain"]["floors"].append("expansion_joint")
            report, code, _ = spr.evaluate(
                _record(t, e3=e3), as_of=FIXED_NOW, fault_matrix_path=_write_resolved_matrix(t)
            )
            self.assertEqual(code, 2)
            self.assertEqual(_checks(report, "SP-2b")["status"], "blocked")

    def test_pass_report_with_unmeasured_threshold_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            e3 = _e3_report()
            e3["conditions"][0]["thresholds"][0]["status"] = "PROPOSED"
            e3["conditions"][0]["thresholds"][0]["verdict"] = "unmeasured"
            report, code, _ = spr.evaluate(
                _record(t, e3=e3), as_of=FIXED_NOW, fault_matrix_path=_write_resolved_matrix(t)
            )
            self.assertEqual(code, 2)
            self.assertEqual(_checks(report, "SP-2b")["status"], "blocked")

    def test_pass_report_without_fault_injection_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            e3 = _e3_report()
            e3["fault_injection"] = []
            report, code, _ = spr.evaluate(
                _record(t, e3=e3), as_of=FIXED_NOW, fault_matrix_path=_write_resolved_matrix(t)
            )
            self.assertEqual(code, 2)
            self.assertEqual(_checks(report, "SP-2b")["status"], "blocked")

    def test_variant_mismatch_blocks_readiness(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            report, code, _ = spr.evaluate(
                _record(t, variant="diff-v2-dual-lidar"),
                as_of=FIXED_NOW,
                fault_matrix_path=_write_resolved_matrix(t),
            )
            self.assertEqual(code, 2)
            self.assertEqual(_checks(report, "SP-2e")["status"], "blocked")

    def test_untested_floor_payload_combo_blocks_readiness(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            e3 = _e3_report()
            # Keep epoxy only at 0 kg, concrete up to 50 kg: max domain covers 50 kg
            # globally, but (epoxy, 50 kg, 0.6 m/s) was never tested.
            e3["conditions"] = [
                c for c in e3["conditions"]
                if not (c["floor"] == "epoxy" and c["payload_kg"] > 0)
            ]
            report, code, _ = spr.evaluate(
                _record(t, e3=e3),
                as_of=FIXED_NOW,
                fault_matrix_path=_write_resolved_matrix(t),
            )
            self.assertEqual(code, 2)
            self.assertEqual(_checks(report, "DOM-5")["status"], "blocked")
            self.assertIn("epoxy", _checks(report, "DOM-5")["detail"])

    def test_synthetic_e3_report_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            report, code, _ = spr.evaluate(
                _record(t, e3=_e3_report(synthetic=True)),
                as_of=FIXED_NOW,
                fault_matrix_path=_write_resolved_matrix(t),
            )
            self.assertEqual(code, 2)
            self.assertEqual(_checks(report, "DOM-0")["status"], "blocked")
            self.assertEqual(_checks(report, "SP-2b")["status"], "blocked")

    def test_stale_and_missing_timestamp_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            matrix = _write_resolved_matrix(t)
            stale = _e3_report(generated_at="2025-01-01T00:00:00Z")
            report, code, _ = spr.evaluate(_record(t, e3=stale), as_of=FIXED_NOW, fault_matrix_path=matrix)
            self.assertEqual(code, 2)
            self.assertEqual(_checks(report, "SP-2c")["status"], "blocked")
            self.assertIn("stale", _checks(report, "SP-2c")["detail"])

            missing = _e3_report()
            del missing["generated_at"]
            report, code, _ = spr.evaluate(_record(t, e3=missing), as_of=FIXED_NOW, fault_matrix_path=matrix)
            self.assertEqual(code, 2)
            self.assertEqual(_checks(report, "SP-2c")["status"], "blocked")

    def test_unsigned_or_placeholder_signature_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            matrix = _write_resolved_matrix(t)
            unsigned = _e3_report()
            del unsigned["signature"]
            report, code, _ = spr.evaluate(_record(t, e3=unsigned), as_of=FIXED_NOW, fault_matrix_path=matrix)
            self.assertEqual(code, 2)
            self.assertEqual(_checks(report, "SP-2d")["status"], "blocked")

            placeholder = _e3_report(signature="TBD")
            report, code, _ = spr.evaluate(_record(t, e3=placeholder), as_of=FIXED_NOW, fault_matrix_path=matrix)
            self.assertEqual(code, 2)
            self.assertEqual(_checks(report, "SP-2d")["status"], "blocked")

    def test_string_signature_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            report, code, lines = spr.evaluate(
                _record(t, e3=_e3_report(signature="gpg:abc123def456")),
                as_of=FIXED_NOW,
                fault_matrix_path=_write_resolved_matrix(t),
            )
            self.assertEqual(code, 0, lines)
            self.assertEqual(_checks(report, "SP-2d")["status"], "pass")

    def test_missing_e3_report_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            record = _record(Path(tmp))
            Path(record["e3_report"]).unlink()
            report, code, _ = spr.evaluate(record, as_of=FIXED_NOW)
            self.assertEqual(code, 2)
            self.assertEqual(_checks(report, "DOM-0")["status"], "blocked")

    def test_wrong_report_type_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            matrix = _write_resolved_matrix(t)
            for kwargs in ({"tool": "eval_run"}, {"evidence": "E1"}):
                report, code, _ = spr.evaluate(
                    _record(t, e3=_e3_report(**kwargs)),
                    as_of=FIXED_NOW,
                    fault_matrix_path=matrix,
                )
                self.assertEqual(code, 2, kwargs)
                self.assertEqual(_checks(report, "DOM-0")["status"], "blocked", kwargs)

    def test_floor_payload_speed_aisle_checks_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            matrix = _write_resolved_matrix(t)

            r_floor = _record(t)
            r_floor["domain"]["floors"] = ["concrete", "expansion_joint"]
            rep, code, _ = spr.evaluate(r_floor, as_of=FIXED_NOW, fault_matrix_path=matrix)
            self.assertEqual(code, 2)
            self.assertIn("expansion_joint", _checks(rep, "DOM-1")["detail"])

            r_pay = _record(t)
            r_pay["domain"]["max_payload_kg"] = 75
            rep, code, _ = spr.evaluate(r_pay, as_of=FIXED_NOW, fault_matrix_path=matrix)
            self.assertEqual(code, 2)
            self.assertEqual(_checks(rep, "DOM-2")["status"], "blocked")

            r_spd = _record(t)
            r_spd["domain"]["max_speed_mps"] = 1.0
            rep, code, _ = spr.evaluate(r_spd, as_of=FIXED_NOW, fault_matrix_path=matrix)
            self.assertEqual(code, 2)
            self.assertEqual(_checks(rep, "DOM-3")["status"], "blocked")

            r_aisle = _record(t)
            r_aisle["domain"]["min_aisle_width_m"] = 1.4
            rep, code, _ = spr.evaluate(r_aisle, as_of=FIXED_NOW, fault_matrix_path=matrix)
            self.assertEqual(code, 2)
            self.assertEqual(_checks(rep, "DOM-4")["status"], "blocked")

    def test_incomplete_site_survey_checklist_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            record = _record(
                t,
                site_survey_checklist={
                    "floor_condition": True,
                    "aisle_widths_measured": True,
                    "obstacles_mapped": False,
                    "charging_zones_verified": True,
                    "network_coverage_logged": True,
                },
            )
            report, code, _ = spr.evaluate(
                record, as_of=FIXED_NOW, fault_matrix_path=_write_resolved_matrix(t)
            )
            self.assertEqual(code, 2)
            self.assertEqual(_checks(report, "SP-5c")["status"], "blocked")

    def test_small_task_mix_is_a_warning_not_a_blocker(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            record = _record(t)
            record["task_mix"] = [{"class": "pick_drop", "missions": 2, "repeats": 3}]
            report, code, _ = spr.evaluate(
                record, as_of=FIXED_NOW, fault_matrix_path=_write_resolved_matrix(t)
            )
            self.assertEqual(code, 0)
            self.assertEqual(report["status"], "ready")
            self.assertEqual(len(report["warnings"]), 3)

    def test_e3_report_without_domain_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            e3 = _e3_report()
            e3["domain"] = {}
            report, code, _ = spr.evaluate(
                _record(t, e3=e3), as_of=FIXED_NOW, fault_matrix_path=_write_resolved_matrix(t)
            )
            self.assertEqual(code, 2)
            self.assertEqual(_checks(report, "DOM-2")["status"], "blocked")
            self.assertEqual(_checks(report, "DOM-3")["status"], "blocked")

    def test_report_is_deterministic_and_strict_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            matrix = _write_resolved_matrix(t)
            record = _record(t)
            first, _, _ = spr.evaluate(record, as_of=FIXED_NOW, fault_matrix_path=matrix)
            second, _, _ = spr.evaluate(record, as_of=FIXED_NOW, fault_matrix_path=matrix)
            self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))
            json.dumps(first, allow_nan=False)

    def test_cli_blocked_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            record = _record(Path(tmp), e3=_e3_report(status="thresholds_unmeasured"))
            path = Path(tmp) / "record.yaml"
            path.write_text(yaml.safe_dump(record), encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = spr.main([str(path)])
            self.assertEqual(code, 2, buf.getvalue())
            self.assertIn("status: blocked", buf.getvalue())

    def test_note_never_claims_safety_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            report, _, _ = spr.evaluate(
                _record(t), as_of=FIXED_NOW, fault_matrix_path=_write_resolved_matrix(t)
            )
            self.assertIn("cannot verify", report["note"])


class SitePilotEvalExtendedTest(unittest.TestCase):
    def _mission(self, source: str, task_id: str, run: int, duration_s: float, **extra) -> dict:
        rec = {
            "task_id": task_id,
            "robot": "amr01",
            "run": run,
            "source": source,
            "duration_s": duration_s,
            "success": True,
            "deviation_m": 0.03,
            "interventions": 0,
            "downtime_s": 5.0,
            "fault_recovery_s": 12.0,
            "floor": "concrete",
            "payload_kg": 25.0,
            "speed_mps": 0.5,
        }
        rec.update(extra)
        return rec

    def test_extended_kpis_and_summary_metrics(self):
        site = [self._mission("site", f"t{i}", r, 100.0) for i in range(3) for r in range(2)]
        sim = [self._mission("sim", f"t{i}", r, 100.0, downtime_s=0.0) for i in range(3) for r in range(2)]
        report = spe.evaluate(
            site, sim, evidence="E4", safety_case="SC-001", e3_report=_e3_report()
        )
        self.assertTrue(report["claim_allowed"], report["claim_blockers"])
        self.assertAlmostEqual(report["summary_kpis"]["site"]["throughput_missions_per_hr"], 36.0)
        self.assertAlmostEqual(report["summary_kpis"]["site"]["availability"], 0.95)
        self.assertAlmostEqual(report["summary_kpis"]["sim"]["availability"], 1.0)
        for kpi in ("deviation_m", "interventions", "fault_recovery_s"):
            self.assertIn(kpi, report["kpis"])
        self.assertEqual(report["envelope"]["status"], "in_envelope")
        self.assertEqual(report["flags"], [])


if __name__ == "__main__":
    unittest.main()
