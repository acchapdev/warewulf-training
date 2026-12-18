"""One-time migration: split the original module .md files into per-session pages.

Kept in the repo for reference; the docs/ tree is the source of truth after migration.
"""
import re, sys, pathlib

SRC = pathlib.Path(sys.argv[1])
OUT = pathlib.Path(sys.argv[2])

MODULES = [
    ("01-mac-lab.md", "01-mac-lab", "Mac lab"),
    ("02-install-first-boot.md", "02-install", "Install & first boot"),
    ("03-nodes-profiles-images.md", "03-nodes-images", "Nodes, profiles & images"),
    ("04-overlays.md", "04-overlays", "Overlays"),
    ("05-troubleshooting.md", "05-troubleshooting", "Troubleshooting boot"),
    ("06-pc-lab.md", "06-pc-lab", "Physical x86_64 lab"),
    ("07-day2-and-sol.md", "07-day2-sol", "Day-2 ops & taking over Sol"),
]
LAB = {**{n: "Mac lab" for n in range(1, 17)}, **{n: "PC lab" for n in range(17, 21)},
       21: "Either lab", 22: "Either lab", 23: "Sol (read-only)", 24: "Either lab"}

SESSION_RE = re.compile(r"^## Session (\d+) — (.+?)(?: \(~(\d+) min[^)]*\))?\s*$")
H3_RE = re.compile(r"^### (?:(\d+)\.(\d+) )?(.+)$")
DONE_RE = re.compile(r"^\*\*Done when:\*\* (.+)$")
nav = []

for fname, slug, mtitle in MODULES:
    lines = (SRC / fname).read_text().splitlines()
    mdir = OUT / "modules" / slug
    mdir.mkdir(parents=True, exist_ok=True)
    intro, tail, sessions, cur = [], [], [], None
    for ln in lines:
        m = SESSION_RE.match(ln)
        if m:
            cur = {"n": int(m[1]), "title": m[2].strip(), "min": int(m[3] or 45), "body": []}
            sessions.append(cur)
            continue
        if cur is None:
            intro.append(ln)
        elif ln.startswith("## ") or ln.startswith("### Notes"):
            cur = "TAIL"
            tail.append(ln)
        elif cur == "TAIL":
            tail.append(ln)
        else:
            cur["body"].append(ln)

    # module index
    first = intro[0] if intro and intro[0].startswith("# ") else None
    body = intro[1:] if first else intro
    idx = [f"# {mtitle}", ""] + [l for l in body] + [""]
    idx += ["## Sessions", ""]
    for s in sessions:
        idx.append(f"- [Session {s['n']} — {s['title']}](s{s['n']:02d}.md) · ~{s['min']} min")
    idx += ["", '<div class="ww-module" data-module="%s"></div>' % slug, ""]
    if tail:
        idx += ["---", ""] + [l.replace("### ", "## ", 1) if l.startswith("### ") else l for l in tail]
    (mdir / "index.md").write_text("\n".join(idx).rstrip() + "\n")

    navm = [f'{{ "Overview" = "modules/{slug}/index.md" }}']
    for s in sessions:
        sid = f"s{s['n']:02d}"
        out, letter = [], iter("abcdefghij")
        done = None
        for ln in s["body"]:
            h = H3_RE.match(ln)
            d = DONE_RE.match(ln)
            if h:
                key = h[2] if h[1] else next(letter)
                text = (f"{h[1]}.{h[2]} " if h[1] else "") + h[3]
                out.append(f"### {text} {{#{sid}-{key}}}")
            elif d:
                done = d[1]
            else:
                out.append(ln)
        while out and out[-1].strip() in ("", "---"):
            out.pop()
        while out and out[0].strip() in ("", "---"):
            out.pop(0)
        page = [
            "---",
            f'title: "S{s["n"]:02d} · {s["title"]}"',
            f"session: {sid}",
            f"module: {slug}",
            f"minutes: {s['min']}",
            f'lab: "{LAB[s["n"]]}"',
            "---",
            "",
            f"# Session {s['n']} — {s['title']}",
            "",
            f'<p class="ww-meta">~{s["min"]} min · {LAB[s["n"]]} · <a href="../">{mtitle}</a></p>',
            "",
        ] + out + [""]
        if done:
            page += ['!!! success "Done when"', "", f"    {done}", ""]
        page += [f'<div class="ww-session" data-session="{sid}"></div>', ""]
        (mdir / f"{sid}.md").write_text("\n".join(page))
        navm.append(f'{{ "S{s["n"]:02d} · {s["title"]}" = "modules/{slug}/{sid}.md" }}')
    nav.append((f"{slug[:2]} · {mtitle}", navm))

with open(OUT / "_nav.toml.txt", "w") as f:
    for t, items in nav:
        f.write(f'  {{ "{t}" = [\n' + "".join(f"    {i},\n" for i in items) + "  ] },\n")
print("ok")
