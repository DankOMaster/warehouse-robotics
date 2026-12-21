#!/usr/bin/env python3
"""Build and verify Python wheel/sdist distributions for all workspace packages."""
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PACKAGE_DIRS = (
    Path("."),
    Path("src/valtoryn_facility"),
    Path("src/valtoryn_drive"),
    Path("src/valtoryn_lifecycle"),
    Path("src/valtoryn_safety"),
)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_facility_data(wheel_name: str, names: list[str], read_text) -> None:
    """The facility wheel must carry the dashboards and the built 3D twin.

    ``package_data`` is easy to leave behind when static files are added: the files
    work from a source checkout, then 404 from an installed wheel or container image.
    ``read_text(name)`` returns a file's text from the archive."""
    required = (
        "valtoryn_facility/dashboard/index.html",
        "valtoryn_facility/digital_twin/index.html",
    )
    for needed in required:
        if needed not in names:
            raise ValueError(f"Wheel {wheel_name} is missing {needed}")
    index = read_text("valtoryn_facility/digital_twin/index.html")
    referenced = re.findall(r"/twin/(assets/[\w.-]+)", index)
    if not referenced:
        raise ValueError(f"Wheel {wheel_name}: digital_twin/index.html references no assets")
    for asset in referenced:
        if f"valtoryn_facility/digital_twin/{asset}" not in names:
            raise ValueError(f"Wheel {wheel_name} is missing digital_twin/{asset}")


def verify_wheel(wheel_path: Path) -> None:
    with zipfile.ZipFile(wheel_path, "r") as zf:
        names = zf.namelist()
        if wheel_path.name.startswith("valtoryn_facility-"):
            verify_facility_data(
                wheel_path.name, names, lambda n: zf.read(n).decode("utf-8")
            )
    if not any(name.endswith(".dist-info/METADATA") for name in names):
        raise ValueError(f"Wheel {wheel_path.name} is missing .dist-info/METADATA")
    if not any(name.endswith(".dist-info/WHEEL") for name in names):
        raise ValueError(f"Wheel {wheel_path.name} is missing .dist-info/WHEEL")
    if not any(name.endswith(".py") for name in names):
        raise ValueError(f"Wheel {wheel_path.name} contains no Python modules")


def build_all(out_dir: Path, wheels_only: bool = False) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    for rel in PACKAGE_DIRS:
        pkg_dir = (ROOT / rel).resolve()
        cmd = [
            sys.executable,
            "-m",
            "build",
            "--no-isolation",
            "--outdir",
            str(out_dir),
        ]
        if wheels_only:
            cmd.append("--wheel")
        cmd.append(str(pkg_dir))
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            if proc.stdout:
                print(proc.stdout, file=sys.stderr)
            if proc.stderr:
                print(proc.stderr, file=sys.stderr)
            raise RuntimeError(f"Package build failed for {rel}: exit {proc.returncode}")

    artifacts = sorted(
        p for p in out_dir.iterdir() if p.is_file() and p.suffix in (".whl", ".gz")
    )
    for artifact in artifacts:
        if artifact.suffix == ".whl":
            verify_wheel(artifact)

    checksums = [f"{_sha256(p)}  {p.name}" for p in artifacts]
    (out_dir / "SHA256SUMS.txt").write_text(
        "\n".join(checksums) + ("\n" if checksums else ""),
        encoding="utf-8",
    )
    return artifacts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=ROOT / "dist",
        help="output directory for built wheels, sdists, and SHA256SUMS.txt",
    )
    parser.add_argument(
        "--wheels-only",
        action="store_true",
        help="build wheels only (skip sdist tarballs)",
    )
    args = parser.parse_args(argv)

    artifacts = build_all(args.out_dir.resolve(), wheels_only=args.wheels_only)
    print(f"Built and verified {len(artifacts)} artifact(s) in {args.out_dir}:")
    for art in artifacts:
        print(f"  - {art.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
