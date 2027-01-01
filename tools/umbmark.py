#!/usr/bin/env python3
"""UMBmark-style systematic odometry calibration for commissioning.

Estimates the systematic odometry error parameters of a drive train from
recorded runs, following the UMBmark error model:

  corrected_forward  = Kx * encoder_forward
  corrected_lateral  = Ky * encoder_lateral
  corrected_dtheta   = A  * encoder_dtheta

Encoder increments are expressed in the robot frame at each step
(forward along heading, lateral perpendicular). The corrected
increments are integrated to a final pose which is compared with the
measured (tape/protractor) final pose of each run. Parameters are fit
by Gauss-Newton least squares over all runs.

Observability
-------------
Only the final pose of a run is measured, so a factor can be found only
if it changes that pose. Before the fit, the tool estimates the error
that a measuring error of POSITION_ERROR_M would cause in each factor,
from the driven path. If that is more than MAX_FACTOR_ERROR, the
runs do not determine the factor: it is reported as null, with
``kx_observable`` or ``a_observable`` false, and the other factors are
fitted with it held at the ideal value 1.0. The check is repeated at the
fitted factors, because a path can be open in the encoder data and closed
in reality. It then allows RECHECK_MARGIN times the limit, so the error of
a reported factor can be a little above the limit.

- Kx (forward scale) needs a run that ends away from its start, such as
  a straight run of 2 m. A closed path, such as the UMBmark square, ends
  at its start for every Kx, and turning on the spot does not move.
- A (angular scale) needs turning: about 3 rad on the spot, or a square.
  A straight run says nothing about it.
- A straight run together with a turning run or a square determines both.
- Kx and A can also change the final poses in the same way. Then only the
  worse one is dropped. The other one is correct only as far as the
  dropped factor really is 1.0, so add a run that separates them. The
  tool prints a note if this matters (COUPLING_LIMIT).
- Ky (lateral scale) is only observable when lateral encoder increments
  are non-zero (omnidirectional/steered platforms). For a pure
  differential drive all lateral increments are ~0, so Ky is fixed at
  1.0 and reported as unobservable, matching UMBmark practice where the
  lateral parameter degenerates for Ackermann/diff geometry. The limit
  above is not applied to Ky; read its estimated error, ``ky_error``.
  Fitting Ky as well can raise the errors of Kx and A.

``kx_error``, ``ky_error`` and ``a_error`` are these estimated errors
(1 sigma, 0.01 = 1 %), and ``error_limit`` is the limit. An error is null
if the final poses do not depend on the factor, or if Ky is not fitted.
``coupling`` says how much the reported one of Kx and A changes per unit
of error in the dropped one. It is null if both or neither are reported.

Input format (JSON)::

  {"runs": [
    {"name": "cw_1",
     "initial_pose": {"x": 0.0, "y": 0.0, "theta": 0.0},
     "steps": [{"fwd": 0.5, "lat": 0.0, "dtheta": 0.0}, ...],
     "actual_final": {"x": .., "y": .., "theta": ..}}, ...]}

``steps`` are encoder-measured increments per control tick (metres,
metres, radians). ``actual_final`` is the hand-measured final pose.
A plain list of runs, without the ``runs`` key, is accepted too.

A run without steps, a run without movement and a value that is not a
finite number are refused, because the fit would return the ideal
factors (1.0) or NaN for them.

Evidence label: commissioning tool — consumes E2 component data
(encoder logs + surveyed endpoints); outputs [CALC] parameters for the
registry. Not a substitute for the documented UMBmark field procedure
(path selection, measurement protocol) in VALIDATION_STRATEGY.md.

Usage:
  python tools/umbmark.py runs.json --out calibration.json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

# Encoder increments up to this size (metres or radians) count as no movement.
MIN_INCREMENT = 1e-9

# [EST] These four values are engineering estimates, not measured on a robot.
# Assumed error (1 sigma) of a measured final position, per axis, in metres.
POSITION_ERROR_M = 0.005
# A factor with a larger estimated error than this is not determined (0.01 = 1 %).
MAX_FACTOR_ERROR = 0.01
# The check after the fit allows this multiple of the limit, so that measuring
# noise does not decide about a path that is just below it.
RECHECK_MARGIN = 2.0
# A note is printed if an error in the dropped factor changes the reported one by
# more than this part of it (0.1: an error of 1 % changes it by more than 0.1 %).
COUPLING_LIMIT = 0.1

# Heading errors are weighted by this lever arm, so that they are commensurate
# with position errors in metres. POSITION_ERROR_M is then about 1 degree.
HEADING_LEVER_M = 0.3

# Columns of the numeric Jacobian smaller than this are rounding noise.
JACOBIAN_NOISE = 1e-6

# The factors in the order of the parameter list.
FACTORS = ("kx", "ky", "a")
KX, KY, A = range(3)


def wrap_angle(a: float) -> float:
    return math.atan2(math.sin(a), math.cos(a))


def integrate(steps: list[dict], init: dict, kx: float, ky: float, a: float) -> dict:
    """Integrate corrected encoder increments to a final pose."""
    x, y, th = init["x"], init["y"], init["theta"]
    for s in steps:
        fwd = kx * s["fwd"]
        lat = ky * s.get("lat", 0.0)
        dth = a * s["dtheta"]
        # increment in world frame: rotate robot-frame (fwd, lat) by theta
        c, sn = math.cos(th), math.sin(th)
        x += c * fwd - sn * lat
        y += sn * fwd + c * lat
        th += dth
    return {"x": x, "y": y, "theta": wrap_angle(th)}


def residuals(params: list[float], runs: list[dict]) -> list[float]:
    res = []
    for run in runs:
        pred = integrate(run["steps"], run["initial_pose"], *params)
        act = run["actual_final"]
        res.append(pred["x"] - act["x"])
        res.append(pred["y"] - act["y"])
        res.append(HEADING_LEVER_M * wrap_angle(pred["theta"] - act["theta"]))
    return res


def jacobian(params: list[float], runs: list[dict], free: list[int]) -> list[list[float]]:
    """Change of all residuals with each free factor, one list per factor.

    It depends on the steps and the factors, not on the measured final poses.
    """
    eps = 1e-6
    columns = []
    for j in free:
        low, high = list(params), list(params)
        low[j] -= eps
        high[j] += eps
        column = []
        for run in runs:
            p0 = integrate(run["steps"], run["initial_pose"], *low)
            p1 = integrate(run["steps"], run["initial_pose"], *high)
            column.append((p1["x"] - p0["x"]) / (2 * eps))
            column.append((p1["y"] - p0["y"]) / (2 * eps))
            turn = wrap_angle(p1["theta"] - p0["theta"])
            column.append(HEADING_LEVER_M * turn / (2 * eps))
        columns.append(column)
    return columns


def _dot(u: list[float], v: list[float]) -> float:
    return sum(a * b for a, b in zip(u, v))


def _remove_span(column: list[float], others: list[list[float]]) -> list[float]:
    """Return the part of a column that the other columns cannot imitate."""

    def remove(vector: list[float], basis: list[list[float]]) -> list[float]:
        for unit in basis:
            along = _dot(vector, unit)
            vector = [v - along * e for v, e in zip(vector, unit)]
        return vector

    basis: list[list[float]] = []
    for other in others:
        rest = remove(other, basis)
        size = math.sqrt(_dot(rest, rest))
        if size > JACOBIAN_NOISE:
            basis.append([v / size for v in rest])
    return remove(column, basis)


def factor_error(column: list[float], others: list[list[float]]) -> float:
    """Standard error of a factor that is fitted together with the others.

    It is infinite if the other columns can imitate the whole column.
    """
    rest = _remove_span(column, others)
    size = math.sqrt(_dot(rest, rest))
    return POSITION_ERROR_M / size if size > JACOBIAN_NOISE else math.inf


def drop_undetermined(
    params: list[float], runs: list[dict], free: list[int], errors: list[float], limit: float
) -> list[int]:
    """Return the free factors that the runs determine, and update the errors.

    While Kx or A is above the limit, the worse of the two is dropped and
    the errors of the others are estimated again without it.
    """
    free = list(free)
    columns = dict(zip(free, jacobian(params, runs, free)))
    while True:
        for j in free:
            errors[j] = factor_error(columns[j], [columns[k] for k in free if k != j])
        too_large = [j for j in free if j != KY and not errors[j] <= limit]
        if not too_large:
            return free
        # Two factors with the same effect both have an infinite error; the
        # worse one is then the one with the larger error on its own.
        worst = max(too_large, key=lambda j: (errors[j], factor_error(columns[j], [])))
        free.remove(worst)


def fit(runs: list[dict], free: list[int], iters: int) -> list[float]:
    """Gauss-Newton fit of the free factors; the others stay at the ideal 1.0."""
    p = [1.0] * len(FACTORS)
    lam = 1e-3
    for _ in range(iters if free else 0):
        # normal equations J^T J dp = -J^T r  (J stored param-major)
        J = jacobian(p, runs, free)
        r = residuals(p, runs)
        JtJ = [[_dot(u, v) for v in J] for u in J]
        for i in range(len(free)):
            JtJ[i][i] += lam
        dp = solve_linear(JtJ, [-_dot(u, r) for u in J])
        if dp is None:
            break
        cand = list(p)
        for j, step in zip(free, dp):
            cand[j] += step
        r_cand = residuals(cand, runs)
        if _dot(r_cand, r_cand) < _dot(r, r):
            p = cand
            lam = max(lam * 0.5, 1e-9)
        else:
            lam *= 4
            if lam > 1e3:
                break
    return p


def dropped_coupling(params: list[float], runs: list[dict], free: list[int]) -> float | None:
    """Change of the reported one of Kx and A per unit of error in the dropped one.

    None if both or neither are reported.
    """
    if (KX in free) == (A in free):
        return None
    kept, dropped = (KX, A) if KX in free else (A, KX)
    others = [j for j in free if j != kept]
    kept_column, dropped_column, *rest = jacobian(params, runs, [kept, dropped, *others])
    own = _remove_span(kept_column, rest)
    return _dot(own, dropped_column) / _dot(own, own)


def solve(runs: list[dict], estimate_ky: bool, iters: int = 50) -> dict:
    """Fit the factors that the runs determine, minimising pose residuals."""
    errors = [math.inf] * len(FACTORS)
    free = [KX, KY, A] if estimate_ky else [KX, A]
    # Rounding must not decide about a path that is exactly at the limit.
    limit = MAX_FACTOR_ERROR * (1 + 1e-6)
    free = drop_undetermined([1.0] * len(FACTORS), runs, free, errors, limit)
    while True:
        p = fit(runs, free, iters)
        # A path can be open at the ideal factors and closed at the fitted ones.
        still_free = drop_undetermined(p, runs, free, errors, RECHECK_MARGIN * limit)
        if still_free == free:
            break
        free = still_free
    result: dict = {}
    for j, name in enumerate(FACTORS):
        result[name] = p[j] if j in free else None
        result[f"{name}_observable"] = j in free
        result[f"{name}_error"] = None if math.isinf(errors[j]) else errors[j]
    result["error_limit"] = MAX_FACTOR_ERROR
    result["coupling"] = dropped_coupling(p, runs, free)
    r = residuals(p, runs)
    result["rms_residual_m"] = math.sqrt(_dot(r, r) / max(len(r), 1))
    result["runs_used"] = len(runs)
    return result


def notes(result: dict) -> list[str]:
    """One line for the user per factor that is not determined or depends on a dropped one.

    Ky is left out: it is not expected on a differential drive.
    """
    lines = []
    for name, advice in (
        ("kx", "add a straight run, for example 2 m"),
        ("a", "add a turning run, for example 3 rad on the spot"),
    ):
        if result[f"{name}_observable"]:
            continue
        error = result[f"{name}_error"]
        if error is None:
            reason = "the final poses do not depend on it separately, so its error has no bound"
        else:
            reason = f"estimated error {100 * error:.3g} %"
        limit = f"limit {100 * MAX_FACTOR_ERROR:g} %"
        lines.append(f"{name} is not determined by these runs ({reason}, {limit}); {advice}")
    coupling = result["coupling"]
    if coupling is not None and abs(coupling) > COUPLING_LIMIT:
        kept, dropped = ("kx", "a") if result["kx_observable"] else ("a", "kx")
        lines.append(
            f"{kept} is only correct if {dropped} is 1.0 (an error of 1 % in {dropped} "
            f"changes {kept} by about {abs(coupling):.2g} %); adding that run separates them"
        )
    return lines


def solve_linear(A: list[list[float]], b: list[float]) -> list[float] | None:
    """Gaussian elimination with partial pivoting; None if singular."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        if abs(M[piv][col]) < 1e-12:
            return None
        M[col], M[piv] = M[piv], M[col]
        for r in range(col + 1, n):
            f = M[r][col] / M[col][col]
            for c in range(col, n + 1):
                M[r][c] -= f * M[col][c]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (M[i][n] - sum(M[i][j] * x[j] for j in range(i + 1, n))) / M[i][i]
    return x


def _check_finite(value: object, where: str, field: str) -> None:
    """Refuse a field that is not a finite number (bools, blanks, strings, NaN/Inf)."""
    if not isinstance(value, bool) and isinstance(value, (int, float)):
        try:
            if math.isfinite(value):
                return
        except OverflowError:  # JSON integers can be too large for a float
            pass
    raise ValueError(f"{where}: '{field}' must be a finite number")


def _check_fields(obj: object, where: str, required: tuple[str, ...]) -> dict:
    """Return obj if it is an object whose required fields are finite numbers."""
    if not isinstance(obj, dict):
        raise ValueError(f"{where}: expected an object, got {type(obj).__name__}")
    for key in required:
        if key not in obj:
            raise ValueError(f"{where}: missing '{key}'")
        _check_finite(obj[key], where, key)
    return obj


def _check_run(run: object, index: int) -> None:
    """Refuse a run that cannot support a calibration, naming the run."""
    where = f"run {index}"
    if not isinstance(run, dict):
        raise ValueError(f"{where}: expected an object, got {type(run).__name__}")
    if "name" in run:
        where += f" ({run['name']!r})"
    for key in ("steps", "actual_final", "initial_pose"):
        if key not in run:
            raise ValueError(f"{where}: missing '{key}'")
    for key in ("initial_pose", "actual_final"):
        _check_fields(run[key], f"{where} {key}", ("x", "y", "theta"))

    steps = run["steps"]
    if not isinstance(steps, list) or not steps:
        raise ValueError(f"{where}: 'steps' must be a non-empty list")
    moved = False
    for i, raw in enumerate(steps):
        step = _check_fields(raw, f"{where} step {i}", ("fwd", "dtheta"))
        lat = step.get("lat", 0.0)
        _check_finite(lat, f"{where} step {i}", "lat")
        moved = moved or any(abs(v) > MIN_INCREMENT for v in (step["fwd"], lat, step["dtheta"]))
    if not moved:
        raise ValueError(f"{where}: the steps contain no movement")


def load_runs(path: Path) -> list[dict]:
    """Load runs from {"runs": [...]} or a plain list, refusing unusable ones."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    runs = doc.get("runs") if isinstance(doc, dict) else doc
    if not isinstance(runs, list) or not runs:
        raise ValueError("input must contain a non-empty 'runs' list")
    for i, run in enumerate(runs):
        _check_run(run, i)
    return runs


def calibrate(path: Path) -> dict:
    runs = load_runs(path)
    has_lat = any(
        abs(s.get("lat", 0.0)) > MIN_INCREMENT for r in runs for s in r["steps"]
    )
    return solve(runs, estimate_ky=has_lat)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="UMBmark-style odometry calibration")
    ap.add_argument("input", type=Path, help="runs JSON file")
    ap.add_argument("--out", type=Path, help="write calibration JSON here")
    args = ap.parse_args(argv)
    try:
        result = calibrate(args.input)
        result["tool"] = "umbmark"
        result["input"] = str(args.input)
        # finite but huge inputs can still overflow in the fit
        text = json.dumps(result, indent=2, allow_nan=False)
    except (OSError, ValueError, OverflowError) as exc:
        raise SystemExit(f"error: {exc}") from exc
    for note in notes(result):
        print(note, file=sys.stderr)
    if args.out:
        args.out.write_text(text + "\n")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
