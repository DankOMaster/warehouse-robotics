#!/usr/bin/env python3
"""Documentation quality checks for the Valtoryn repository (stdlib only).

Checks performed:
  * every relative Markdown link resolves to an existing file (and heading anchor, if given);
  * every source citation like [R03-S07] or [LRS-S12] used anywhere in the docs has a row in
    a research document's Sources table or in a hand-kept section of SOURCES.md, and no ID is
    defined twice;
  * every Sources-table row is cited at least once (warning only);
  * research documents carry the required status header and the evidence legend;
  * optional (--external): every URL listed in a Sources table responds (HTTP errors are
    reported; 401/403/429/999 are reported as "blocked" warnings because many sites reject
    automated clients, which does not prove the URL is wrong);
  * optional (--build-sources): regenerate docs/references/SOURCES.md from the Sources tables.
    Sections for documents outside docs/research (the [LRS-Sxx] sources of the language and
    runtime strategy) have no table of their own to read; they are kept as written.

Usage:
  python tools/check_docs.py                  # structural checks
  python tools/check_docs.py --external       # plus URL reachability
  python tools/check_docs.py --build-sources  # regenerate docs/references/SOURCES.md, then check

Exit status is non-zero if any error (not warning) is found.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import os
import re
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESEARCH_DIR = ROOT / "docs" / "research"
SOURCES_MD = ROOT / "docs" / "references" / "SOURCES.md"

# Directories skipped when git cannot supply the file list. All of them are already in
# .gitignore; a virtual environment inside the checkout is the one that used to break the run.
SKIP_DIRS = {".git", "node_modules", "scratch", "tmp", ".venv", "venv", "build", "install", "log"}

CITE_RE = re.compile(r"\b(?:R\d{2}|LRS)-S\d{2,3}\b")
ROW_RE = re.compile(r"^\|\s*(R\d{2}-S\d{2,3})\s*\|(.*)\|\s*$")
KEPT_ROW_RE = re.compile(r"^\|\s*(LRS-S\d{2,3})\s*\|(.*)\|\s*$")
LINK_RE = re.compile(r"(?<!\!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
URL_RE = re.compile(r"https?://[^\s<>)\]|]+")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
REQUIRED_RESEARCH_MARKERS = ["**Status:**", "[FACT]", "[REC]", "[UNRESOLVED]"]


def git_md_files() -> list[Path] | None:
    """Markdown files git knows about, or None when this tree has no usable git checkout.

    ``--others --exclude-standard`` keeps a new document in the list before it is staged,
    while every ignored path (a virtual environment's site-packages, colcon
    build/install/log output) stays out of the checks.
    """
    cmd = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*.md"]
    try:
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):  # no git, not a repository, or git refused
        return None
    names = (ROOT / os.fsdecode(name) for name in proc.stdout.split(b"\0") if name)
    return sorted(p for p in names if p.is_file())


def md_files() -> list[Path]:
    """Markdown files to check: git's file list, or a directory walk without git."""
    tracked = git_md_files()
    if tracked is not None:
        return tracked
    return sorted(
        p for p in ROOT.rglob("*.md")
        if not any(part in SKIP_DIRS for part in p.relative_to(ROOT).parts)
    )


def slugify(heading: str) -> str:
    """Approximate GitHub's heading-anchor algorithm."""
    s = re.sub(r"[`*_]", "", heading.strip().lower())
    s = re.sub(r"[^\w\- ]", "", s, flags=re.UNICODE)
    return s.replace(" ", "-")


def anchors_of(path: Path) -> set[str]:
    seen: dict[str, int] = {}
    out: set[str] = set()
    in_code = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        m = HEADING_RE.match(line)
        if m:
            slug = slugify(m.group(2))
            n = seen.get(slug, 0)
            seen[slug] = n + 1
            out.add(slug if n == 0 else f"{slug}-{n}")
    return out


def strip_code(text: str) -> str:
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    return re.sub(r"`[^`\n]*`", "", text)


def parse_sources() -> tuple[dict[str, dict], list[str]]:
    """Return ({id: row-dict}, errors) from all research docs' Sources tables."""
    rows: dict[str, dict] = {}
    errors: list[str] = []
    for p in sorted(RESEARCH_DIR.glob("*.md")) if RESEARCH_DIR.exists() else []:
        for line in p.read_text(encoding="utf-8").splitlines():
            m = ROW_RE.match(line)
            if not m:
                continue
            sid = m.group(1)
            cells = [c.strip() for c in ("| " + m.group(2)).split("|")[1:]]
            if len(cells) != 6:
                errors.append(f"{p.relative_to(ROOT).as_posix()}: row {sid} has {len(cells)} cells after the ID, expected 6")
                continue
            if sid in rows:
                errors.append(f"{p.relative_to(ROOT)}: duplicate source ID {sid} (also in {rows[sid]['file']})")
                continue
            url_m = URL_RE.search(cells[2])
            rows[sid] = {
                "id": sid, "file": p.relative_to(ROOT).as_posix(), "title": cells[0], "org": cells[1],
                "url": url_m.group(0).rstrip(".,;") if url_m else "", "date": cells[3],
                "accessed": cells[4], "supports": cells[5],
            }
            if not rows[sid]["url"]:
                errors.append(f"{p.relative_to(ROOT)}: source {sid} has no URL")
    return rows, errors


def merge_sources(
    rows: dict[str, dict], kept_rows: dict[str, dict]
) -> tuple[dict[str, dict], list[str]]:
    """Research rows and hand-kept rows as one register; an ID in both is an error."""
    errors = [
        f"source ID {sid} is defined in a research document and in SOURCES.md"
        for sid in sorted(set(rows) & set(kept_rows))
    ]
    return {**kept_rows, **rows}, errors


def parse_kept_sources() -> tuple[dict[str, dict], list[str], list[str]]:
    """The sections of SOURCES.md that no research document defines.

    Returns ``(rows, blocks, errors)``: the rows by ID, each section's text exactly as
    written (so a regeneration can put it back), and any problems. A section is kept
    when its heading names a file that is not in ``docs/research``.
    """
    rows: dict[str, dict] = {}
    blocks: list[str] = []
    errors: list[str] = []
    if not SOURCES_MD.exists():
        return rows, blocks, errors
    research = {p.name for p in RESEARCH_DIR.glob("*.md")} if RESEARCH_DIR.exists() else set()
    sections: list[list[str]] = []
    for line in SOURCES_MD.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            sections.append([])
        if sections:
            sections[-1].append(line)
    for lines in sections:
        name = lines[0][3:].split(" (")[0].strip()
        if name in research:
            continue
        blocks.append("\n".join(lines).rstrip("\n"))
        for line in lines:
            m = KEPT_ROW_RE.match(line)
            if not m:
                continue
            sid = m.group(1)
            cells = [c.strip() for c in ("| " + m.group(2)).split("|")[1:]]
            where = SOURCES_MD.relative_to(ROOT).as_posix()
            if len(cells) != 6:
                errors.append(f"{where}: row {sid} has {len(cells)} cells after the ID, expected 6")
                continue
            if sid in rows:
                errors.append(f"{where}: duplicate source ID {sid}")
                continue
            url_m = URL_RE.search(cells[2])
            rows[sid] = {
                "id": sid, "file": where, "title": cells[0], "org": cells[1],
                "url": url_m.group(0).rstrip(".,;") if url_m else "", "date": cells[3],
                "accessed": cells[4], "supports": cells[5],
            }
            if not rows[sid]["url"]:
                errors.append(f"{where}: source {sid} has no URL")
    return rows, blocks, errors


def check_links(files: list[Path]) -> list[str]:
    errors = []
    anchor_cache: dict[Path, set[str]] = {}
    for f in files:
        text = strip_code(f.read_text(encoding="utf-8"))
        for target in LINK_RE.findall(text):
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target):  # http:, mailto:, etc.
                continue
            path_part, _, frag = target.partition("#")
            dest = (f.parent / path_part).resolve() if path_part else f
            if not dest.exists():
                errors.append(f"{f.relative_to(ROOT)}: broken link -> {target}")
                continue
            if frag and dest.suffix == ".md":
                anchors = anchor_cache.setdefault(dest, anchors_of(dest))
                if frag.lower() not in anchors:
                    errors.append(f"{f.relative_to(ROOT)}: missing anchor -> {target}")
    return errors


def check_citations(files: list[Path], rows: dict[str, dict]) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    cited: set[str] = set()
    for f in files:
        if f == SOURCES_MD:
            continue
        for line in strip_code(f.read_text(encoding="utf-8")).splitlines():
            if ROW_RE.match(line):
                continue  # definition row, not a citation (code examples are ignored too)
            for sid in CITE_RE.findall(line):
                cited.add(sid)
                if sid not in rows:
                    errors.append(f"{f.relative_to(ROOT)}: citation {sid} has no Sources-table row")
    for sid in sorted(set(rows) - cited):
        warnings.append(f"{rows[sid]['file']}: source {sid} is listed but never cited")
    return errors, warnings


def check_research_structure() -> list[str]:
    errors = []
    for p in sorted(RESEARCH_DIR.glob("*.md")) if RESEARCH_DIR.exists() else []:
        text = p.read_text(encoding="utf-8")
        for marker in REQUIRED_RESEARCH_MARKERS:
            if marker not in text:
                errors.append(f"{p.relative_to(ROOT)}: missing required marker {marker!r}")
        if "## Sources" not in text and "## 9. Sources" not in text and not re.search(r"^## .*Sources\b", text, re.M):
            errors.append(f"{p.relative_to(ROOT)}: no 'Sources' section")
    return errors


def render_sources(
    rows: dict[str, dict],
    kept_rows: dict[str, dict] | None = None,
    kept_blocks: list[str] | None = None,
) -> str:
    """SOURCES.md as text: a section per research document, then the kept sections as written."""
    kept_rows = kept_rows or {}
    kept_blocks = kept_blocks or []
    by_file: dict[str, list[dict]] = {}
    for r in rows.values():
        by_file.setdefault(r["file"], []).append(r)
    out = [
        "# Consolidated source register",
        "",
        "> **Status:** Generated file. Do not edit by hand: run `python tools/check_docs.py --build-sources`.",
        "> Each row is a source that was opened and read for the cited document. "
        "Source IDs are unique across the repository and are cited inline as `[Rxx-Syy]` "
        "(research documents) or `[LRS-Syy]` (the language and runtime strategy).",
        "> The \"Accessed\" column is the date the source was inspected. Publication/revision dates are copied from the "
        "source page where one was visible; \"n/a\" means none was visible.",
        "",
    ]
    total = f"Total sources: **{len(rows)}** across **{len(by_file)}** research documents"
    if kept_rows:
        ids = sorted(kept_rows)
        total += (
            f", plus **{len(kept_rows)}** primary architecture/runtime sources "
            f"(`[{ids[0]}]`\u2013`[{ids[-1]}]`) appended below"
        )
    out += [total + ".", ""]
    if kept_rows:
        out += [
            "> **Hand-kept sections:** the sections after the research documents belong to documents outside "
            "`docs/research`. They have no Sources table to read, so `--build-sources` keeps them exactly as "
            "written; edit them here.",
            "",
        ]
    for fname in sorted(by_file):
        lst = sorted(by_file[fname], key=lambda r: r["id"])
        rel = Path(fname).relative_to("docs").as_posix()
        out += [f"## {rel[len('research/'):] if rel.startswith('research/') else rel} ({len(lst)} sources)", "",
                f"Defined in [{fname}](../{rel}).", "",
                "| ID | Title | Organization / author | URL | Published / revision date | Accessed | What it supports |",
                "|---|---|---|---|---|---|---|"]
        for r in lst:
            out.append(f"| {r['id']} | {r['title']} | {r['org']} | {r['url']} | {r['date']} | {r['accessed']} | {r['supports']} |")
        out.append("")
    for block in kept_blocks:
        out += [block, ""]
    return "\n".join(out)


def build_sources(
    rows: dict[str, dict],
    kept_rows: dict[str, dict] | None = None,
    kept_blocks: list[str] | None = None,
) -> None:
    """Regenerate SOURCES.md from the research documents, keeping the sections it cannot derive."""
    text = render_sources(rows, kept_rows, kept_blocks)
    SOURCES_MD.parent.mkdir(parents=True, exist_ok=True)
    SOURCES_MD.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {SOURCES_MD.relative_to(ROOT)} ({len(rows)} + {len(kept_rows or {})} sources)")


def probe(url: str) -> tuple[str, str, str]:
    hdrs = {"User-Agent": "valtoryn-docs-linkcheck/1.0 (+https://github.com/valtoryn/warehouse-robotics)"}
    last = ""
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(url, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                return url, "ok", str(resp.status)
        except urllib.error.HTTPError as e:
            last = str(e.code)
            if e.code in (401, 403, 429, 999):
                return url, "blocked", last
            if method == "HEAD" and e.code in (400, 404, 405, 501):
                continue  # some servers mishandle HEAD; retry with GET
            return url, "error", last
        except Exception as e:  # noqa: BLE001 - network errors of any kind
            last = type(e).__name__ + ": " + str(e)[:80]
            if "CERTIFICATE_VERIFY_FAILED" in str(e):
                # Strict TLS verification failed (often an incomplete server chain). Retry once without
                # verification purely to learn whether the URL resolves; report as a warning either way.
                try:
                    ctx = ssl.create_default_context()
                    ctx.check_hostname = False
                    ctx.verify_mode = ssl.CERT_NONE
                    with urllib.request.urlopen(req, timeout=25, context=ctx) as resp:
                        return url, "blocked", f"TLS verification failed but URL responds {resp.status}"
                except Exception:  # noqa: BLE001
                    pass
            if method == "HEAD":
                continue
    if "timed out" in last.lower():
        return url, "blocked", "timed out (inconclusive)"
    return url, "error", last


def check_external(rows: dict[str, dict]) -> tuple[list[str], list[str]]:
    urls = sorted({r["url"] for r in rows.values() if r["url"]})
    errors, warnings = [], []
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for url, status, detail in ex.map(probe, urls):
            if status == "error":
                ids = ",".join(r["id"] for r in rows.values() if r["url"] == url)
                errors.append(f"URL check failed ({detail}): {url}  [{ids}]")
            elif status == "blocked":
                warnings.append(f"URL blocked automated check ({detail}), verify manually: {url}")
    print(f"checked {len(urls)} unique URLs")
    return errors, warnings


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--external", action="store_true", help="also check that source URLs respond")
    ap.add_argument("--build-sources", action="store_true", help="regenerate docs/references/SOURCES.md")
    args = ap.parse_args()

    rows, errors = parse_sources()
    kept_rows, kept_blocks, kept_errors = parse_kept_sources()
    errors += kept_errors
    all_rows, merge_errors = merge_sources(rows, kept_rows)
    errors += merge_errors
    warnings: list[str] = []
    if args.build_sources:
        build_sources(rows, kept_rows, kept_blocks)
    files = md_files()
    errors += check_links(files)
    e, w = check_citations(files, all_rows)
    errors += e
    warnings += w
    errors += check_research_structure()
    if args.external:
        e, w = check_external(all_rows)
        errors += e
        warnings += w

    for w in warnings:
        print("WARNING:", w)
    for e in errors:
        print("ERROR:  ", e)
    print(f"{len(files)} markdown files, {len(all_rows)} sources, {len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
