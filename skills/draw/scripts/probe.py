"""Look up aws4 stencil names and see what they render as, before using them.

    python scripts/probe.py --grep gateway              # names containing "gateway"
    python scripts/probe.py transit_gateway customer_gateway rds_multi_az -o probe.png

The sheet shows every name three ways - line art (`icon()`), filled square
(`service()`) and as a group icon (`group(gricon=)`) - so the choice between
them is made by looking, not by guessing from the name. Names that are not in
the registry are reported with the closest real names instead of a blank sheet,
and a name that lint.py turns down - earlier artwork, or no picture at all -
comes with the one to use.

Two names for the same idea are common (`ecs_service` vs `ecs`) and several
real names render as something else (see reference/icons.md), so probe
anything you have not used before.
"""

from __future__ import annotations

import argparse
import difflib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from awsdiagram import C, Diagram, SHAPES_JSON  # noqa: E402
from lint import EMPTY, SUPERSEDED  # noqa: E402

# Sheet geometry: three glyphs per name in one column, 72 px glyphs so the
# wordmark-style icons show whether they are legible at diagram size (64 px).
COL_W, ROW_H, GLYPH = 260, 120, 72
COLS = 5


def kinds() -> dict[str, set[str]]:
    """Stencil name -> which forms it ships in: service (a domain category),
    resource (sub_resources) or group (groups). A name can be more than one."""
    if not SHAPES_JSON.exists():
        raise SystemExit("stencil registry missing: %s" % SHAPES_JSON)
    data = json.loads(SHAPES_JSON.read_text(encoding="utf-8"))
    out: dict[str, set[str]] = {}
    for cat, value in data.get("categories", {}).items():
        kind = {"sub_resources": "resource", "groups": "group"}.get(cat, "service")
        shapes = value.get("shapes", []) if isinstance(value, dict) else value
        for n in shapes:
            out.setdefault(n, set()).add(kind)
    return out


def registry() -> set[str]:
    return set(kinds())


def note(name: str) -> str:
    """What to use instead of a name that lint.py reports; empty for a good one."""
    if name in EMPTY:
        return "no picture, an empty square: use %s" % EMPTY[name]
    return "earlier artwork: use %s" % SUPERSEDED[name] if name in SUPERSEDED else ""


def sheet(names: list[str], out: Path) -> None:
    rows = (len(names) + COLS - 1) // COLS
    d = Diagram(width=40 + COLS * COL_W, height=60 + rows * (3 * ROW_H + 40))
    for i, name in enumerate(names):
        x = 40 + (i % COLS) * COL_W
        y = 40 + (i // COLS) * (3 * ROW_H + 40)
        colour = C.NETWORK
        d.text("h%d" % i, "<b>%s</b>" % name, x, y, COL_W - 20, 24, fs=13)
        d.icon("i%d" % i, name, "icon()", x + 20, y + 30, colour, size=GLYPH)
        d.service("s%d" % i, name, "service()", x + 20, y + 30 + ROW_H, colour, size=GLYPH)
        d.group("g%d" % i, "group(gricon=)", x + 10, y + 30 + 2 * ROW_H, COL_W - 60, 80,
                colour, gricon=name, fs=12, sl=30)
    d.save(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("names", nargs="*", help="stencil names to draw (without the mxgraph.aws4. prefix)")
    ap.add_argument("--grep", metavar="TEXT", help="list registry names containing TEXT and exit")
    ap.add_argument("-o", "--out", help="output PNG (default: probe.png in the temp dir)")
    ns = ap.parse_args()

    by_kind = kinds()
    names = set(by_kind)
    if ns.grep:
        hits = sorted(n for n in names if ns.grep.lower() in n.lower())
        if not hits:
            print("no stencil name contains %r" % ns.grep)
        for n in hits:
            # service -> service(), resource -> icon(), group -> group(gricon=)
            print(("%-48s [%s]  %s" % (n, "+".join(sorted(by_kind[n])), note(n))).rstrip())
        return
    if not ns.names:
        ap.error("give stencil names, or --grep TEXT")

    unknown = [n for n in ns.names if n not in names]
    for n in unknown:
        close = difflib.get_close_matches(n, names, n=5, cutoff=0.5)
        print("unknown stencil %r; closest: %s" % (n, ", ".join(close) or "(nothing similar)"))
    for n in ns.names:
        if note(n):
            print("%s: %s" % (n, note(n)))
    known = [n for n in ns.names if n in names]
    if not known:
        sys.exit(1)

    out = Path(ns.out) if ns.out else Path(tempfile.gettempdir()) / "probe.png"
    # The sheet's .drawio is scaffolding: it lives in a temp directory and goes
    # away with it, so probing leaves nothing but the PNG you asked for.
    work = Path(tempfile.mkdtemp(prefix="awsdiagram-probe-"))
    try:
        drawio = work / "probe.drawio"
        sheet(known, drawio)
        subprocess.run([sys.executable, str(HERE / "render.py"), str(drawio), "-o", str(out)], check=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("probe sheet: %s  (%d names%s)" % (out, len(known), ", %d unknown" % len(unknown) if unknown else ""))
    if unknown:
        sys.exit(1)


if __name__ == "__main__":
    main()
