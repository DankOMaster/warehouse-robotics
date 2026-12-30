#!/usr/bin/env python3
"""Offline validator for cloud-native deployment manifests and environment profiles.

Checks ``docker-compose.yml``, ``deploy/k8s/fleet-api.yaml``, and
``deployment_config.evaluate_deployment`` profiles without requiring a Docker
daemon or live Kubernetes cluster.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import yaml

from valtoryn_facility.deployment_config import evaluate_deployment

REPO = Path(__file__).resolve().parents[1]


def validate_all(repo: Path = REPO) -> dict[str, Any]:
    errors: list[str] = []

    compose_path = repo / "docker-compose.yml"
    if not compose_path.is_file():
        errors.append("missing docker-compose.yml")
    else:
        compose = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
        services = (compose or {}).get("services") or {}
        if "fleet-api" not in services:
            errors.append("docker-compose.yml missing 'fleet-api' service")
        else:
            api = services["fleet-api"]
            if "healthcheck" not in api:
                errors.append("docker-compose.yml fleet-api missing healthcheck")
            if "no-new-privileges:true" not in (api.get("security_opt") or []):
                errors.append("docker-compose.yml fleet-api missing no-new-privileges:true")
            if "VALTORYN_API_TOKEN" in str(api.get("environment", {})):
                raw = str((api.get("environment") or {}).get("VALTORYN_API_TOKEN", ""))
                if raw and not raw.startswith("${"):
                    errors.append("docker-compose.yml contains hardcoded VALTORYN_API_TOKEN")

    k8s_path = repo / "deploy" / "k8s" / "fleet-api.yaml"
    if not k8s_path.is_file():
        errors.append("missing deploy/k8s/fleet-api.yaml")
    else:
        docs = [d for d in yaml.safe_load_all(k8s_path.read_text(encoding="utf-8")) if isinstance(d, dict)]
        kinds = {d.get("kind") for d in docs}
        for req in ("Namespace", "ConfigMap", "Deployment", "Service"):
            if req not in kinds:
                errors.append(f"deploy/k8s/fleet-api.yaml missing {req}")
        if "HorizontalPodAutoscaler" in kinds:
            errors.append("deploy/k8s/fleet-api.yaml must not define HorizontalPodAutoscaler (single-instance stateful server)")
        for doc in docs:
            if doc.get("kind") == "Deployment":
                dep_spec = doc.get("spec") or {}
                replicas = dep_spec.get("replicas")
                if isinstance(replicas, bool) or not isinstance(replicas, int) or replicas != 1:
                    errors.append(f"K8s Deployment replicas must be 1, got {replicas!r}")
                strategy_type = (dep_spec.get("strategy") or {}).get("type")
                if strategy_type != "Recreate":
                    errors.append(f"K8s Deployment strategy.type must be Recreate, got {strategy_type!r}")
                pod_spec = (dep_spec.get("template") or {}).get("spec") or {}
                if not (pod_spec.get("securityContext") or {}).get("runAsNonRoot"):
                    errors.append("K8s Deployment missing runAsNonRoot: true")
                containers = pod_spec.get("containers") or []
                for c in containers:
                    sc = c.get("securityContext") or {}
                    if not sc.get("readOnlyRootFilesystem"):
                        errors.append(f"K8s container {c.get('name')} missing readOnlyRootFilesystem")
                    if "livenessProbe" not in c or "readinessProbe" not in c:
                        errors.append(f"K8s container {c.get('name')} missing liveness/readiness probes")
                    if "resources" not in c:
                        errors.append(f"K8s container {c.get('name')} missing resource limits")

    # Verify fail-closed prod validation without auth fails safely.
    prod_bad = evaluate_deployment({"VALTORYN_PROFILE": "prod", "VALTORYN_HOST": "0.0.0.0"})
    if prod_bad["valid"]:
        errors.append("prod profile without auth unexpectedly passed validation")
    sim_ok = evaluate_deployment({"VALTORYN_PROFILE": "sim", "VALTORYN_PORT": "8080"})
    if not sim_ok["valid"]:
        errors.append(f"sim profile unexpectedly failed: {sim_ok['issues']}")

    return {"valid": not errors, "errors": errors, "disclaimer": "Offline manifest validation only; no live cluster tested."}


def main() -> int:
    result = validate_all()
    print(json.dumps(result, indent=2))
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
