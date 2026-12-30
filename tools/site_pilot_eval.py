#!/usr/bin/env python3
"""E4 site-pilot evaluation (VALIDATION_STRATEGY section 4, evidence ladder E0-E4).

Compares mission-level KPIs recorded at a customer site against the same
task mix replayed in simulation (R05 F19/F20). Computes no site results of its
own — it summarizes already-recorded logs offline.

When any site record carries ``floor``, ``payload_kg``, or ``speed_mps``,
envelope checking is triggered: every site mission must carry all three
dimensions, ``--e3-report`` must supply a valid passing E3 report (matching
optional ``--robot`` / ``--variant``), and each mission's ``(floor, payload_kg,
speed_mps)`` tuple must fall inside a validated E3 condition. Legacy logs with
none of those fields report ``envelope.status == "not_exercised"``.

Exit status: 0 valid E4 claim, 2 refused.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

from valtoryn_tooling import e3_report as e3_report_lib
from valtoryn_tooling._common import iter_jsonl_objects

EVIDENCE_LEVELS = ("E0", "E1", "E2", "E3", "E4")
ENVELOPE_FIELDS = ("floor", "payload_kg", "speed_mps")
SITE_SOURCES = {"site", "physical"}
SIM_SOURCES = {"sim", "simulated", "simulation"}
REQUIRED_FIELDS = ("task_id", "source", "duration_s", "success")
OPTIONAL_NUMERIC_FIELDS = (
    "wait_s",
    "deadlocks",
    "deviation_m",
    "interventions",
    "downtime_s",
    "fault_recovery_s",
    "payload_kg",
    "speed_mps",
)
KPI_DEFINITIONS = {
    "throughput_missions_per_hr": "successful missions per hour of total logged duration",
    "cycle_time_s": "wall-clock mission duration (mirrors duration_s)",
    "deviation_m": "observed path or pose deviation from planned route (m)",
    "interventions": "human intervention count per mission",
    "availability": "(total_duration_s - total_downtime_s) / total_duration_s, clamped to [0, 1]",
    "fault_recovery_s": "elapsed time from fault onset to resumed operation (s)",
    "success": "mission completion success rate (0..1)",
    "wait_s": "lane or reservation wait time per mission (s)",
    "deadlocks": "deadlock events observed per mission",
}


def load_jsonl(path: str) -> list[dict]:
    records = []
    for i, record in iter_jsonl_objects(path):
        missing = [k for k in REQUIRED_FIELDS if k not in record]
        if missing:
            raise SystemExit(f"line {i}: missing field(s): {', '.join(missing)}")
        if not isinstance(record["task_id"], str) or not record["task_id"]:
            raise SystemExit(f"line {i}: task_id must be a non-empty string")
        if isinstance(record["duration_s"], bool):
            raise SystemExit(f"line {i}: duration_s must be a number, not boolean")
        try:
            record["duration_s"] = float(record["duration_s"])
        except (TypeError, ValueError):
            raise SystemExit(f"line {i}: duration_s must be a number")
        if not math.isfinite(record["duration_s"]) or record["duration_s"] < 0:
            raise SystemExit(f"line {i}: duration_s must be finite and non-negative")
        if not isinstance(record["success"], bool):
            raise SystemExit(f"line {i}: success must be true or false")
        if "run" in record:
            run = record["run"]
            if not isinstance(run, int) or isinstance(run, bool) or run < 0:
                raise SystemExit(f"line {i}: run must be a non-negative integer")
        for key in OPTIONAL_NUMERIC_FIELDS:
            if key in record:
                if isinstance(record[key], bool):
                    raise SystemExit(f"line {i}: {key} must be a number, not boolean")
                try:
                    record[key] = float(record[key])
                except (TypeError, ValueError):
                    raise SystemExit(f"line {i}: {key} must be a number")
                if not math.isfinite(record[key]) or record[key] < 0:
                    raise SystemExit(f"line {i}: {key} must be finite and non-negative")
        if "floor" in record and (not isinstance(record["floor"], str) or not record["floor"].strip()):
            raise SystemExit(f"line {i}: floor must be a non-empty string")
        records.append(record)
    return records


def _stats(values: list[float]) -> dict:
    if not values:
        return {"n": 0, "mean": None, "stdev": None, "ci95": None}
    mean = statistics.fmean(values)
    if len(values) < 2:
        return {"n": len(values), "mean": mean, "stdev": None, "ci95": None}
    sd = statistics.stdev(values)
    return {"n": len(values), "mean": mean, "stdev": sd, "ci95": 1.96 * sd / math.sqrt(len(values))}


def _interval(stat: dict) -> list[float] | None:
    if stat["mean"] is None:
        return None
    half = stat["ci95"] or 0.0
    return [stat["mean"] - half, stat["mean"] + half]


def _overlaps(a: list[float] | None, b: list[float] | None) -> bool | None:
    if a is None or b is None:
        return None
    return max(a[0], b[0]) <= min(a[1], b[1])


def _kpi_values(records: list[dict]) -> dict[str, list[float]]:
    values: dict[str, list[float]] = {
        "success": [1.0 if r["success"] else 0.0 for r in records],
        "duration_s": [r["duration_s"] for r in records],
    }
    for key in ("wait_s", "deadlocks", "deviation_m", "interventions", "fault_recovery_s"):
        collected = [r[key] for r in records if key in r]
        if collected:
            values[key] = collected
    return values


def _summary_kpis(records: list[dict]) -> dict[str, float | None]:
    total_duration = sum(r["duration_s"] for r in records)
    n_success = sum(1 for r in records if r["success"])
    throughput = (3600.0 * n_success / total_duration) if total_duration > 0 else None
    cycle_time = statistics.fmean(r["duration_s"] for r in records) if records else None
    downtime_records = [r["downtime_s"] for r in records if "downtime_s" in r]
    if downtime_records and total_duration > 0:
        avail = (total_duration - sum(downtime_records)) / total_duration
        availability: float | None = max(0.0, min(1.0, avail))
    else:
        availability = None
    return {
        "throughput_missions_per_hr": round(throughput, 6) if throughput is not None else None,
        "cycle_time_s": round(cycle_time, 6) if cycle_time is not None else None,
        "availability": round(availability, 6) if availability is not None else None,
    }


def _statistical_flags(
    site: list[dict],
    sim: list[dict],
    comparisons: dict[str, dict],
    paired: dict,
    min_samples: int = 5,
    min_paired_groups: int = 3,
) -> list[dict]:
    flags: list[dict] = []
    if len(site) < min_samples or len(sim) < min_samples:
        flags.append({
            "type": "statistically_weak",
            "metric": "sample_size",
            "detail": (
                f"site n={len(site)}, sim n={len(sim)}; "
                f"E4-T5 recommends at least {min_samples} observations per side"
            ),
        })
    paired_groups = int(paired.get("paired_groups", 0))
    if paired_groups < min_paired_groups:
        flags.append({
            "type": "statistically_weak",
            "metric": "paired_groups",
            "detail": f"only {paired_groups} paired task group(s); recommend at least {min_paired_groups}",
        })
    for name, comp in comparisons.items():
        for side in ("site", "sim"):
            stat = comp.get(side) or {}
            mean = stat.get("mean")
            ci95 = stat.get("ci95")
            if mean is not None and ci95 is not None and abs(mean) > 0 and ci95 / abs(mean) > 0.25:
                flags.append({
                    "type": "statistically_weak",
                    "metric": f"{name}.{side}",
                    "detail": f"wide 95% interval half-width ({ci95:.3f} > 25% of mean {mean:.3f})",
                })
    return flags


def _key(record: dict) -> tuple[str, str, int]:
    return (record["task_id"], str(record.get("robot", "")), int(record.get("run", 0)))


def _group_key(record: dict) -> tuple[str, str]:
    return (record["task_id"], str(record.get("robot", "")))


def _group_mean(records: list[dict], field: str) -> float | None:
    values = [r[field] for r in records if field in r]
    return statistics.fmean(values) if values else None


def _paired(site: list[dict], sim: list[dict]) -> dict:
    site_groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    sim_groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for record in site:
        site_groups[_group_key(record)].append(record)
    for record in sim:
        sim_groups[_group_key(record)].append(record)
    shared = sorted(set(site_groups) & set(sim_groups))

    def spread(groups: dict[tuple[str, str], list[dict]]) -> dict:
        counts = [len(groups[k]) for k in shared]
        return {"min": min(counts), "max": max(counts)} if counts else {}

    out: dict[str, dict | int] = {
        "paired_groups": len(shared),
        "repeats_per_group": {"site": spread(site_groups), "sim": spread(sim_groups)},
    }
    for field in ("duration_s", "wait_s", "deviation_m", "interventions", "fault_recovery_s"):
        deltas = []
        for key in shared:
            site_mean = _group_mean(site_groups[key], field)
            sim_mean = _group_mean(sim_groups[key], field)
            if site_mean is not None and sim_mean is not None:
                deltas.append((key, site_mean - sim_mean))
        if not deltas:
            continue
        stat = _stats([d for _, d in deltas])
        interval = _interval(stat)
        spans_zero = None if stat["ci95"] is None else bool(interval and interval[0] <= 0.0 <= interval[1])
        out[f"{field}_delta"] = {
            **stat,
            "ci95_interval": interval,
            "spans_zero": spans_zero,
            "per_group": {f"{k[0]}/{k[1]}": round(d, 6) for k, d in deltas},
        }
    return out


def _condition_tuples(e3_report: dict) -> list[tuple[str, float, float]]:
    tuples: list[tuple[str, float, float]] = []
    for cond in e3_report.get("conditions") or []:
        if not isinstance(cond, dict):
            continue
        p = cond.get("payload_kg")
        s = cond.get("speed_mps")
        if (
            isinstance(p, (int, float)) and not isinstance(p, bool) and math.isfinite(p)
            and isinstance(s, (int, float)) and not isinstance(s, bool) and math.isfinite(s)
        ):
            tuples.append((str(cond.get("floor")), float(p), float(s)))
    return tuples


def _envelope_check(
    site: list[dict],
    e3_report: dict | None,
    expected_robot: str | None = None,
    expected_variant: str | None = None,
) -> tuple[list[str], dict]:
    """Check site missions against validated E3 condition tuples."""
    problems: list[str] = []
    summary: dict = {
        "status": "not_exercised",
        "checked_missions": 0,
        "e3_domain": None,
        "violations": [],
        "note": "site records carry no floor/payload/speed, so the envelope is not exercised",
    }
    if not any(any(k in r for k in ENVELOPE_FIELDS) for r in site):
        return problems, summary

    if e3_report is None:
        problems.append(
            "site log records floor/payload/speed but no E3 report was supplied; pass "
            "--e3-report so the log is checked against the E3-validated envelope"
        )
        summary["status"] = "missing_e3_report"
        summary["note"] = "cannot verify the envelope without the E3 report"
        return problems, summary

    errors = e3_report_lib.validate_report(e3_report)
    if errors:
        detail = "; ".join(errors[:3])
        if len(errors) > 3:
            detail += f" (+{len(errors) - 3} more)"
        problems.append(f"E3 report is invalid: {detail}")
        summary["status"] = "invalid_e3_report"
        summary["note"] = "the supplied E3 report is not valid evidence"
        return problems, summary

    if e3_report.get("status") != "pass":
        problems.append(
            f"E3 report status is {e3_report.get('status')!r}; an E4 pilot needs a passing E3 envelope"
        )
        summary["status"] = "e3_not_pass"
        summary["note"] = "the supplied E3 report is not a pass"
        return problems, summary

    if expected_robot and e3_report.get("robot") != expected_robot:
        problems.append(f"E3 report robot {e3_report.get('robot')!r} != expected {expected_robot!r}")
        summary["status"] = "variant_mismatch"
        summary["note"] = "E3 report robot does not match the evaluated pilot robot"
        return problems, summary
    if expected_variant and e3_report.get("variant") != expected_variant:
        problems.append(f"E3 report variant {e3_report.get('variant')!r} != expected {expected_variant!r}")
        summary["status"] = "variant_mismatch"
        summary["note"] = "E3 report variant does not match the evaluated pilot variant"
        return problems, summary

    domain = e3_report.get("domain") or {}
    summary["e3_domain"] = {
        "floors": list(domain.get("floors") or []),
        "payloads_kg": list(domain.get("payloads_kg") or []),
        "speeds_mps": list(domain.get("speeds_mps") or []),
    }
    tuples = _condition_tuples(e3_report)
    violations: list[str] = []
    for record in site:
        key = f"task {record.get('task_id')!r}"
        missing_dims = [k for k in ENVELOPE_FIELDS if k not in record]
        if missing_dims:
            violations.append(
                f"{key}: missing envelope field(s) {', '.join(missing_dims)} while envelope checking is active"
            )
            continue
        floor = str(record["floor"])
        payload = float(record["payload_kg"])
        speed = float(record["speed_mps"])
        covered = any(
            cf == floor and payload <= cp + 1e-9 and speed <= cs + 1e-9
            for cf, cp, cs in tuples
        )
        if not covered:
            violations.append(
                f"{key}: (floor={floor!r}, payload_kg={payload:g}, speed_mps={speed:g}) "
                "is outside every E3-validated condition"
            )
    summary["checked_missions"] = len(site)
    summary["violations"] = violations
    summary["status"] = "out_of_envelope" if violations else "in_envelope"
    summary["note"] = (
        "site missions are outside the E3-validated envelope"
        if violations
        else "every site mission is inside a validated E3 condition"
    )
    problems.extend(violations)
    return problems, summary


def check_claim(
    site: list[dict],
    sim: list[dict],
    evidence: str,
    safety_case: str | None,
    e3_report: dict | None = None,
    expected_robot: str | None = None,
    expected_variant: str | None = None,
) -> list[str]:
    """Return the reasons an E4 site claim may not be made (empty = allowed)."""
    problems: list[str] = []
    if evidence != "E4":
        problems.append(f"evidence level {evidence} cannot support a site claim; pass --evidence E4")
    if not safety_case:
        problems.append(
            "--safety-case is required: deployment claims need the ISO 3691-4 safety-case workstream output"
        )
    if not site:
        problems.append("site log is empty")
    if not sim:
        problems.append("simulation log is empty")

    for records, allowed, slot in ((site, SITE_SOURCES, "site"), (sim, SIM_SOURCES, "simulation")):
        for r in records:
            if str(r["source"]).lower() not in allowed:
                problems.append(
                    f"{slot} log record {r['task_id']!r} is labelled {r['source']!r}, "
                    f"expected one of {sorted(allowed)}"
                )
            bad = [
                key
                for key in ("duration_s", *OPTIONAL_NUMERIC_FIELDS)
                if isinstance(r.get(key), (int, float))
                and not isinstance(r.get(key), bool)
                and not math.isfinite(r[key])
            ]
            if bad:
                problems.append(
                    f"{slot} log record {r['task_id']!r} has non-finite field(s): {', '.join(bad)}"
                )
            for key in ("payload_kg", "speed_mps"):
                if key in r and (isinstance(r[key], bool) or not isinstance(r[key], (int, float)) or r[key] < 0):
                    problems.append(f"{slot} log record {r['task_id']!r} has invalid {key}")
            if "floor" in r and (not isinstance(r["floor"], str) or not r["floor"].strip()):
                problems.append(f"{slot} log record {r['task_id']!r} has an invalid floor label")

    duplicates = []
    for records in (site, sim):
        counts: dict[tuple[str, str, int], int] = defaultdict(int)
        for r in records:
            counts[_key(r)] += 1
        duplicates.extend(k for k, count in counts.items() if count > 1)
    if duplicates:
        problems.append(f"duplicate mission keys in a log: {sorted(duplicates)!r}")

    env_problems, _ = _envelope_check(site, e3_report, expected_robot, expected_variant)
    problems.extend(env_problems)
    return problems


def evaluate(
    site: list[dict],
    sim: list[dict],
    evidence: str = "E4",
    safety_case: str | None = None,
    e3_report: dict | None = None,
    *,
    expected_robot: str | None = None,
    expected_variant: str | None = None,
) -> dict:
    problems = check_claim(
        site, sim, evidence, safety_case,
        e3_report=e3_report,
        expected_robot=expected_robot,
        expected_variant=expected_variant,
    )
    _, envelope = _envelope_check(site, e3_report, expected_robot, expected_variant)
    report: dict = {
        "tool": "site_pilot_eval",
        "evidence": evidence,
        "safety_case": safety_case,
        "claim_allowed": not problems,
        "claim_blockers": problems,
        "envelope": envelope,
        "evidence_note": (
            "E4 requires site data. Simulation runs, including Gazebo fleet "
            "checks, are not site evidence and are never relabelled here "
            "(VALIDATION_STRATEGY section 3)."
        ),
        "missions": {"site": len(site), "sim": len(sim)},
    }
    if problems:
        return report

    site_kpis = _kpi_values(site)
    sim_kpis = _kpi_values(sim)
    comparisons: dict[str, dict] = {}
    for name in sorted(set(site_kpis) & set(sim_kpis)):
        site_stat = _stats(site_kpis[name])
        sim_stat = _stats(sim_kpis[name])
        site_interval = _interval(site_stat)
        sim_interval = _interval(sim_stat)
        comparable = site_stat["ci95"] is not None and sim_stat["ci95"] is not None
        comparisons[name] = {
            "site": {**site_stat, "ci95_interval": site_interval},
            "sim": {**sim_stat, "ci95_interval": sim_interval},
            "intervals_overlap": _overlaps(site_interval, sim_interval) if comparable else None,
        }

    paired = _paired(site, sim)
    flags = _statistical_flags(site, sim, comparisons, paired)
    report["kpi_definitions"] = KPI_DEFINITIONS
    report["summary_kpis"] = {"site": _summary_kpis(site), "sim": _summary_kpis(sim)}
    report["kpis"] = comparisons
    report["paired"] = paired
    report["flags"] = flags

    reasons: list[str] = []
    overlaps = {name: c["intervals_overlap"] for name, c in comparisons.items()}
    undetermined = [name for name, ok in overlaps.items() if ok is None]
    for name, ok in overlaps.items():
        if ok is False:
            reasons.append(f"{name} intervals do not overlap")
    for name, delta in paired.items():
        if not isinstance(delta, dict) or "spans_zero" not in delta:
            continue
        if delta["spans_zero"] is False:
            reasons.append(
                f"paired {name} excludes zero (mean {delta['mean']:+.3f}, "
                f"95% interval {delta['ci95_interval']})"
            )
        elif delta["spans_zero"] is None:
            undetermined.append(name)

    if reasons:
        verdict = "divergent"
    elif not comparisons or all(ok is None for ok in overlaps.values()) or undetermined:
        verdict = "insufficient_data"
        reasons = [
            f"{name}: needs at least two repeats per side to compare"
            for name in (undetermined or list(overlaps))
        ]
    else:
        verdict = "match"
    report["verdict"] = verdict
    report["verdict_reasons"] = reasons
    report["verdict_note"] = (
        "Verdict combines interval overlap with paired per-task differences; "
        "it is descriptive only — thresholds are set from measured data "
        "(VALIDATION_STRATEGY open item VS-1), not by this tool."
    )
    report["safety_note"] = (
        "This report is not a safety validation or production approval. "
        "Protective functions follow the independent L0-L4 ladder."
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site_log", help="site mission log (JSONL), or '-' for stdin")
    parser.add_argument("--sim", required=True, help="simulation mission log (JSONL)")
    parser.add_argument("--evidence", required=True, choices=EVIDENCE_LEVELS, help="evidence level label")
    parser.add_argument("--safety-case", help="ISO 3691-4 safety-case reference authorising the pilot")
    parser.add_argument("--e3-report", type=Path, help="E3 campaign report JSON for envelope verification")
    parser.add_argument("--robot", help="expected robot id matching the E3 report")
    parser.add_argument("--variant", help="expected robot variant matching the E3 report")
    parser.add_argument("--out", type=Path, help="write JSON report here (default stdout)")
    args = parser.parse_args(argv)

    e3_document = None
    if args.e3_report is not None:
        if not args.e3_report.exists():
            raise SystemExit(f"E3 report not found: {args.e3_report}")
        try:
            e3_document = json.loads(args.e3_report.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise SystemExit(f"E3 report is not valid JSON: {exc}")
        if not isinstance(e3_document, dict):
            raise SystemExit("E3 report must be a JSON object")

    report = evaluate(
        load_jsonl(args.site_log),
        load_jsonl(args.sim),
        evidence=args.evidence,
        safety_case=args.safety_case,
        e3_report=e3_document,
        expected_robot=args.robot,
        expected_variant=args.variant,
    )
    text = json.dumps(report, indent=2, allow_nan=False)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    return 0 if report["claim_allowed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
