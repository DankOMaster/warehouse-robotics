#!/usr/bin/env bash
# Offline Python checks: lint, type-check, documentation/config/model checks,
# generator and simulation smoke tests, coverage-gated unit tests, package
# build verification, and dependency license audit. No ROS, no Gazebo, no network.
#
# Run from anywhere:   bash .github/scripts/python-checks.sh
#
# Prerequisites (the same as CI): the pinned requirements and the editable
# installs, see CONTRIBUTING.md:
#   pip install -r requirements-ci.txt
#   pip install --no-deps -e ./src/valtoryn_facility -e ./src/valtoryn_drive \
#       -e ./src/valtoryn_lifecycle -e ./src/valtoryn_safety -e .
#
# Every check runs even if an earlier one fails, so a single run shows all the
# problems. The script exits non-zero if any check failed.
set -uo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/../.." || exit 2

out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT

failed=()

check() {
  local name="$1"
  shift
  echo "::group::${name}"
  echo "+ $*"
  if "$@"; then
    echo "ok: ${name}"
  else
    echo "::error title=Check failed::${name}"
    failed+=("$name")
  fi
  echo "::endgroup::"
}

# The validation pipeline pipes a generated log into the evaluator, so it needs
# its own function to keep `pipefail` semantics for both halves. It is invoked
# indirectly through `check`.
# shellcheck disable=SC2329
validation_pipeline() {
  local profile
  for profile in drift payload floor; do
    python tools/gen_validation_log.py --profile "$profile" --evidence E1 \
      | python tools/eval_run.py - --evidence E1 --out "$out/metrics_$profile.json" \
      || return 1
  done
}

# Run the unit test suite under coverage and enforce the threshold in pyproject.toml.
# shellcheck disable=SC2329
unit_tests_with_coverage() {
  export COVERAGE_FILE="$out/.coverage"
  python -m coverage run -m unittest discover -s tests -p "test_*.py" || return 1
  python -m coverage report || return 1
  if [ -n "${VALTORYN_COVERAGE_XML:-}" ]; then
    mkdir -p "$(dirname "$VALTORYN_COVERAGE_XML")"
    python -m coverage xml -o "$VALTORYN_COVERAGE_XML" || return 1
  fi
}

check "Lint (ruff, pyflakes rules)" ruff check .
check "Type check (mypy)" \
  mypy \
    src/valtoryn_facility/valtoryn_facility \
    src/valtoryn_drive/valtoryn_drive \
    src/valtoryn_lifecycle/valtoryn_lifecycle \
    src/valtoryn_safety/valtoryn_safety \
    tools
check "Documentation checks" python tools/check_docs.py
check "Robot config and manifest checks" python tools/check_config.py
check "F-dimension threshold registry" python tools/check_thresholds.py
check "E3 campaign manifest template" \
  python tools/e3_campaign.py config/e3/campaign-template.yaml --validate-only
check "E4 readiness record template" \
  python tools/site_pilot_readiness.py config/e4/site-pilot-template.yaml --validate-only
check "Single-lane stall acceptance scenario (unit, simulated)" \
  python tools/single_lane_stall.py --out "$out/single_lane_stall_report.json"
check "ROS interface and BT XML static checks" python tools/check_interfaces.py
check "Facility model checks" python tools/check_facility.py
check "Fleet coordination simulation" python tools/run_fleet_sim.py
check "Order API smoke test" python tools/serve_fleet_api.py --self-check --port 0 --quiet
check "Coordinator throughput benchmark (smoke)" \
  python tools/benchmark_fleet.py --quick --report "$out/benchmark_report.json"
check "URDF generation smoke test" \
  python tools/gen_urdf.py config/robots/ref-amr-diff-v1.yaml --backend mock --out "$out/ref-amr.urdf"
check "Launch/params generation smoke test" \
  python tools/gen_launch.py config/robots/ref-amr-diff-v1.yaml --out-dir "$out/gen"
check "Differential kinematics simulation test" \
  python tools/simulate_kinematics.py config/robots/ref-amr-diff-v1.yaml
check "Validation pipeline end-to-end (synthetic E1 logs)" validation_pipeline
check "Offline unit tests + coverage gate" unit_tests_with_coverage
check "Package wheel build verification" \
  python tools/build_packages.py --out-dir "$out/dist" --wheels-only
check "CycloneDX SBOM generation" \
  python tools/gen_sbom.py --dist-dir "$out/dist" --out "$out/sbom.cdx.json"
check "Dependency license audit" python tools/audit_deps.py
check "CiA 402 bench-harness self-test (simulated, E1)" \
  python tools/run_drive_bench_check.py --simulate --out "$out/drive_conformance.json"

echo
if [ "${#failed[@]}" -eq 0 ]; then
  echo "All Python checks passed."
  exit 0
fi

echo "${#failed[@]} check(s) failed:" >&2
printf '  - %s\n' "${failed[@]}" >&2
exit 1
