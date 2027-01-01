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
check "Hardware profile, drive config, and deploy template checks" \
  python tools/check_hardware_profile.py
check "Parameter registry validation" \
  python tools/check_params.py config/parameters/ref-amr-diff-v1.yaml
check "F-dimension threshold registry" python tools/check_thresholds.py
check "E3 campaign manifest template" \
  python tools/e3_campaign.py config/e3/campaign-template.yaml --validate-only
check "E4 readiness record template" \
  python tools/site_pilot_readiness.py config/e4/site-pilot-template.yaml --validate-only
check "Fleet SLO definitions schema" \
  python tools/check_slo.py config/slos/fleet-slos.yaml --validate-only
check "Safety L0-L4 mapping, hazard log, and fail-closed stubs" \
  python tools/check_safety_track.py --validate-only
check "Field-ops templates, regression catalog, and schemas" \
  python tools/check_field_ops.py --validate-only
check "Release hygiene and v1.0 evidence gate definitions" \
  python tools/check_release_readiness.py --validate-only
check "Ecosystem certification conformance and fail-closed stubs" \
  python tools/check_ecosystem_cert.py --validate-only
check "Multi-site configuration schema and isolation" \
  python tools/gen_multi_site.py config/sites/multi-site-demo.yaml --validate-only
check "Fleet-scale, contention, charging, and degraded checks (E1 sim)" \
  python tools/run_fleet_scale_check.py --fleet-sizes 6,12 --out "$out/fleet_scale_report.json"
check "Single-lane stall acceptance scenario (unit, simulated)" \
  python tools/single_lane_stall.py --out "$out/single_lane_stall_report.json"
check "ROS interface and BT XML static checks" python tools/check_interfaces.py
check "Facility model checks" python tools/check_facility.py
check "Fleet coordination simulation" python tools/run_fleet_sim.py
check "Enterprise SLA, incident detection, and recovery smoke check" \
  python tools/run_ops_check.py --out "$out/ops_check_report.json"
check "Predictive warehouse intelligence smoke check (E1 sim)" \
  python tools/run_predictive_check.py --out "$out/predictive_check_report.json"
check "Order API smoke test" python tools/serve_fleet_api.py --self-check --port 0 --quiet
check "Coordinator throughput benchmark (smoke)" \
  python tools/benchmark_fleet.py --quick --report "$out/benchmark_report.json"
check "Task reassignment benchmark (smoke, E1 sim)" \
  python tools/benchmark_reassignment.py --quick --report "$out/reassignment_benchmark.json"
check "Traffic recovery benchmark (smoke, E1 sim)" \
  python tools/benchmark_traffic.py --quick --report "$out/traffic_benchmark.json"
check "Predictive fleet health benchmark (smoke, E1 sim)" \
  python tools/benchmark_health.py --samples 60 --orders 8 --output "$out/health_benchmark.json"
check "Battery and charging scenario (E1 sim)" \
  python tools/benchmark_charging.py --output "$out/charging_benchmark.json"
check "Phase 6 energy management benchmark (smoke, E1 sim)" \
  python tools/benchmark_energy.py --quick \
    --out-json "$out/energy_benchmark.json" \
    --out-csv "$out/energy_benchmark.csv" \
    --out-md "$out/energy_benchmark.md"
check "Order orchestration benchmark (smoke, E1 sim)" \
  python tools/benchmark_orchestration.py --quick \
    --out-json "$out/orchestration_benchmark.json" \
    --out-csv "$out/orchestration_benchmark.csv" \
    --out-md "$out/orchestration_benchmark.md"
check "Inventory replenishment benchmark (smoke, E1 sim)" \
  python tools/benchmark_inventory.py --quick \
    --out-json "$out/inventory_benchmark.json" \
    --out-csv "$out/inventory_benchmark.csv" \
    --out-md "$out/inventory_benchmark.md"
check "Autonomous self-optimization benchmark (smoke, E1 sim)" \
  python tools/benchmark_self_optimization.py --quick \
    --out-json "$out/self_opt_benchmark.json" \
    --out-csv "$out/self_opt_benchmark.csv" \
    --out-md "$out/self_opt_benchmark.md"
check "Multi-agent coordination benchmark (smoke, E1 sim)" \
  python tools/benchmark_multi_agent.py --quick \
    --out-json "$out/multi_agent_benchmark.json" \
    --out-csv "$out/multi_agent_benchmark.csv" \
    --out-md "$out/multi_agent_benchmark.md"
check "Fleet intelligence benchmark (smoke, E1 sim)" \
  python tools/benchmark_intelligence.py --quick \
    --report "$out/intelligence_benchmark.json" \
    --csv "$out/intelligence_benchmark.csv" \
    --markdown "$out/intelligence_benchmark.md" \
    --chart "$out/intelligence_benchmark.svg"
check "Cloud-native deployment manifest validation" \
  python tools/validate_deploy.py
check "Simulated HAL hardware-in-the-loop check" \
  python tools/run_hal_hil_check.py --out "$out/hal_hil_report.json"
check "Tiered HIL suite (offline + virtual drive daemon)" \
  python tools/run_hil_suite.py --tier offline,virtual_drive --out "$out/hil_suite_report.json"
check "URDF generation smoke test" \
  python tools/gen_urdf.py config/robots/ref-amr-diff-v1.yaml --backend mock --out "$out/ref-amr.urdf"
check "Launch/params generation smoke test" \
  python tools/gen_launch.py config/robots/ref-amr-diff-v1.yaml --out-dir "$out/gen"
check "Differential kinematics simulation test" \
  python tools/simulate_kinematics.py config/robots/ref-amr-diff-v1.yaml
check "Differential kinematics simulation test (Config C heavy deck)" \
  python tools/simulate_kinematics.py config/robots/ref-amr-diff-v3-heavy-deck.yaml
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
