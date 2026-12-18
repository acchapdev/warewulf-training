#!/usr/bin/env python3
"""Validate the tutorial content and write manifest.json.

The manifest lists every module, session and trackable step. The progress
API uses it to reject unknown IDs, and the dashboard uses it for totals.

Usage: build_manifest.py <docs_dir> <output_json>
Exits non-zero if the content breaks a rule (so a bad edit fails the build).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

FRONT_RE = re.compile(r"\A---\n(.*?)\n---\n", re.S)
STEP_RE = re.compile(r"^### (.+?) \{#(s\d\d-[a-z0-9]+)\}\s*$", re.M)
H1_RE = re.compile(r"^# (.+)$", re.M)
SESSION_DIV_RE = re.compile(r'<div class="ww-session" data-session="(s\d\d)"></div>')
REQUIRED = ("session", "module", "minutes", "lab", "title")


def front_matter(text: str) -> dict[str, str]:
    m = FRONT_RE.match(text)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip().strip('"')
    return out


def strip_md(s: str) -> str:
    return re.sub(r"[`*_]", "", s).strip()


def main(docs: Path, out: Path) -> int:
    errors: list[str] = []
    modules = []
    seen_steps: set[str] = set()
    seen_sessions: set[str] = set()

    for mdir in sorted((docs / "modules").iterdir()):
        if not mdir.is_dir():
            continue
        index = mdir / "index.md"
        if not index.exists():
            errors.append(f"{mdir}: missing index.md")
            continue
        h1 = H1_RE.search(index.read_text())
        module = {
            "slug": mdir.name,
            "title": h1.group(1) if h1 else mdir.name,
            "url": f"modules/{mdir.name}/",
            "sessions": [],
        }
        for page in sorted(mdir.glob("s[0-9][0-9].md")):
            text = page.read_text()
            fm = front_matter(text)
            for key in REQUIRED:
                if key not in fm:
                    errors.append(f"{page}: front matter missing '{key}'")
            sid = fm.get("session", page.stem)
            if sid != page.stem:
                errors.append(f"{page}: session '{sid}' does not match file name")
            if sid in seen_sessions:
                errors.append(f"{page}: duplicate session id {sid}")
            seen_sessions.add(sid)
            if fm.get("module") != mdir.name:
                errors.append(f"{page}: module '{fm.get('module')}' != folder '{mdir.name}'")
            divs = SESSION_DIV_RE.findall(text)
            if divs != [sid]:
                errors.append(f"{page}: needs exactly one ww-session div for {sid} (found {divs})")
            steps = []
            for title, step_id in STEP_RE.findall(text):
                if not step_id.startswith(sid + "-"):
                    errors.append(f"{page}: step {step_id} does not belong to {sid}")
                if step_id in seen_steps:
                    errors.append(f"{page}: duplicate step id {step_id}")
                seen_steps.add(step_id)
                steps.append({"id": step_id, "title": strip_md(title)})
            if not steps:
                errors.append(f"{page}: no trackable steps (### Heading {{#{sid}-1}})")
            # untagged h3s inside a session are probably a forgotten ID
            for line in re.findall(r"^### .+$", text, re.M):
                if "{#" not in line:
                    errors.append(f"{page}: step heading without ID: {line}")
            h1s = H1_RE.search(text[FRONT_RE.match(text).end():] if FRONT_RE.match(text) else text)
            module["sessions"].append({
                "id": sid,
                "title": strip_md(h1s.group(1)) if h1s else fm.get("title", sid),
                "url": f"modules/{mdir.name}/{sid}/",
                "minutes": int(fm.get("minutes", 45)),
                "lab": fm.get("lab", ""),
                "steps": steps,
            })
        modules.append(module)

    if errors:
        print("Content validation failed:", file=sys.stderr)
        for e in errors:
            print("  - " + e, file=sys.stderr)
        return 1

    manifest = {
        "version": 1,
        "modules": modules,
        "totals": {
            "sessions": len(seen_sessions),
            "steps": len(seen_steps),
        },
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, indent=2))
    print(f"manifest: {len(modules)} modules, {len(seen_sessions)} sessions, {len(seen_steps)} steps -> {out}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
