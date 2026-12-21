#!/usr/bin/env python3
"""Generate a CycloneDX 1.5 JSON SBOM for installed Python dependencies and artifacts."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.metadata as importlib_metadata
import json
import sys
import uuid
from pathlib import Path

from valtoryn_tooling.audit_deps import _is_license_allowed, _meta_str, _normalize_license

ROOT = Path(__file__).resolve().parent.parent


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_sbom(dist_dir: Path | None = None, timestamp: str | None = None) -> dict:
    ts = timestamp or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    components: list[dict] = []
    seen: set[str] = set()

    for dist in sorted(
        importlib_metadata.distributions(),
        key=lambda d: _meta_str(d.metadata, "Name").lower(),
    ):
        name = _meta_str(dist.metadata, "Name")
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        lic = _normalize_license(dist)
        purl = f"pkg:pypi/{name.lower().replace('_', '-')}@{dist.version}"
        comp: dict = {
            "type": "library",
            "bom-ref": purl,
            "name": name,
            "version": dist.version,
            "purl": purl,
        }
        if lic and lic != "UNKNOWN":
            key = "id" if _is_license_allowed(lic) and " " not in lic else "name"
            comp["licenses"] = [{"license": {key: lic}}]
        components.append(comp)

    if dist_dir is not None and dist_dir.is_dir():
        for artifact in sorted(
            p for p in dist_dir.iterdir() if p.is_file() and p.suffix in (".whl", ".gz")
        ):
            components.append(
                {
                    "type": "application",
                    "bom-ref": f"artifact:{artifact.name}",
                    "name": artifact.name,
                    "version": "0.1.0",
                    "hashes": [{"alg": "SHA-256", "content": _sha256(artifact)}],
                }
            )

    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "version": 1,
        "metadata": {
            "timestamp": ts,
            "component": {
                "type": "application",
                "name": "valtoryn-warehouse-robotics",
                "version": "0.1.0",
                "licenses": [{"license": {"id": "AGPL-3.0-only"}}],
            },
        },
        "components": components,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dist-dir",
        type=Path,
        default=None,
        help="optional directory of built wheels/sdists to include with SHA-256 hashes",
    )
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="output CycloneDX JSON file path",
    )
    args = parser.parse_args(argv)

    sbom = build_sbom(dist_dir=args.dist_dir)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(sbom, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote CycloneDX {sbom['specVersion']} SBOM ({len(sbom['components'])} components) to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
