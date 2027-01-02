"""The draw.io release that skills/draw/scripts/render.py draws with: check it, or move to a newer one.

    python tools/pin_viewer.py                    # are the pins still true, and is there a newer release?
    python tools/pin_viewer.py --update           # move to the newest release
    python tools/pin_viewer.py --update 33.1.0    # move to this one

render.py draws every diagram with the viewer and the stencils of ONE draw.io
release (DRAWIO_VERSION) and refuses a download whose hash differs, so that
every machine draws the same pixels.

tools/viewer_pr.py does this once a month and opens the pull request.

--update writes the version and the hashes into render.py, and the icon names
the release adds into reference/aws4-shapes.json, because save() rejects a name
the registry does not have. A name is filed the way draw.io's own sidebar draws
it: line art under sub_resources, a service square in the category of its
palette. Then it lists what is left to look at (docs/versioning.md).

Nothing is written when the two sources of render.py disagree about a file, or
when a name of the registry would lose its picture: a generator that uses it
would draw an empty square.

Needs the browser render.py uses: draw.io packs its stencils, and its own code
unpacks them. Exit code 1 if a pin is stale or nothing could be written.
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import html
import http.client
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "draw" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import render  # noqa: E402
from lint import EMPTY  # noqa: E402

RENDER_PY = SCRIPTS / "render.py"
REGISTRY = ROOT / "skills" / "draw" / "reference" / "aws4-shapes.json"
NEWEST = "https://api.github.com/repos/jgraph/drawio/releases/latest"
SIDEBAR = "js/diagramly/sidebar/Sidebar-AWS4.js"
LINE_ART = "sub_resources"
PAUSES = (10, 60)           # seconds before a download is tried again

UNPACK = """<!DOCTYPE html><meta charset="utf-8"><body><pre id="out"></pre>
<script>window.onDrawioViewerLoad = function() {};</script>
<script src="%s"></script><script src="%s"></script>
<script>
function drawing(node) {
  var attrs = [], inside = [];
  for (var k in node.attrs || {}) attrs.push(k + "=" + node.attrs[k]);
  for (var c = node.firstChild; c; c = c.nextSibling) inside.push(drawing(c));
  return node.nodeName + "(" + attrs.sort().join(" ") + ")[" + inside.join() + "]";
}
var shapes = {}, file = mxStencilRegistry.loadStencil(STENCIL_PATH + "/aws4.xml");
for (var s = file.documentElement.firstChild; s; s = s.nextSibling)
  if (s.nodeName == "shape") shapes[s.attrs.name] = drawing(s);
document.getElementById("out").textContent = JSON.stringify(shapes);
</script>"""


class Problem(Exception):
    """Why nothing was written."""


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (awsdiagram pin_viewer.py)"})
    for pause in (*PAUSES, None):   # jsDelivr answers 403 for a moment when nobody asked for a release before
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except (OSError, http.client.HTTPException) as e:       # refused (URLError and HTTPError are both an OSError), or cut off
            if pause is None:
                raise Problem("could not fetch %s: %s" % (url, e)) from e
            time.sleep(pause)


def newest() -> str:
    try:
        return json.loads(get(NEWEST))["tag_name"].lstrip("v")
    except (ValueError, KeyError, TypeError) as e:
        raise Problem("%s did not name a release: %r" % (NEWEST, e)) from e


def newer(a: str, b: str) -> bool:
    """Is release a newer than b? 33.0.10 is newer than 33.0.9."""
    return [int(n) for n in re.findall(r"\d+", a)] > [int(n) for n in re.findall(r"\d+", b)]


def download(version: str, dest: Path) -> dict[str, str]:
    """The files of a release into `dest`; {path in the release: SHA-256}. Every source of render.py is asked, and all
    have to serve the same bytes."""
    hashes = {}
    for rel, local, _want in render.ASSETS:
        bodies = {base % version + rel: get(base % version + rel) for base in render.ASSET_BASES}
        digests = {url: hashlib.sha256(body).hexdigest() for url, body in bodies.items()}
        if len(set(digests.values())) != 1:
            raise Problem("%s: the sources DISAGREE\n%s"
                          % (rel, "\n".join("    %s  %s" % (d, url) for url, d in digests.items())))
        (dest / local).write_bytes(next(iter(bodies.values())))
        hashes[rel] = next(iter(digests.values()))
    return hashes


def pictures(viewer: Path, stencils: Path) -> dict[str, str]:
    """{name as a style writes it: its drawing} of every AWS icon in a release: 'Transit Gateway' is
    mxgraph.aws4.transit_gateway."""
    with tempfile.TemporaryDirectory(prefix="awsdiagram-unpack-", ignore_cleanup_errors=True) as tmp:
        page = Path(tmp) / "unpack.html"
        page.write_text(UNPACK % (viewer.resolve().as_uri(), stencils.resolve().as_uri()), encoding="utf-8")
        try:
            r = subprocess.run([render.find_chrome(), "--headless=new", "--disable-gpu", "--no-first-run",
                                "--user-data-dir=%s" % (Path(tmp) / "profile"), "--allow-file-access-from-files",
                                "--virtual-time-budget=20000", "--dump-dom", page.as_uri()],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        except subprocess.TimeoutExpired as e:
            raise Problem("the browser did not finish unpacking %s in %d s" % (stencils.name, e.timeout)) from e
    out = re.search(r'<pre id="out">(.+?)</pre>', r.stdout, re.S)
    if not out:
        raise Problem("draw.io's own code did not unpack %s: the release is older than v32, or draw.io packs its stencils in "
                      "another way now\n%s" % (stencils.name, r.stderr[-400:]))
    found = {name.lower().replace(" ", "_"): drawing for name, drawing in json.loads(html.unescape(out.group(1))).items()}
    odd = sorted(n for n in found if not re.fullmatch(r"[a-z0-9_]+", n))
    if odd:                         # the names end up in the registry, in a pull request and in a command to paste
        raise Problem("icon names with characters no icon name had so far: %r" % odd[:5])
    return found


def service_squares(version: str) -> dict[str, str]:
    """{name: palette} of the icons draw.io's sidebar draws as a service square; the rest is line art."""
    js = get(render.ASSET_BASES[-1] % version + SIDEBAR).decode("utf-8", "replace")
    squares: dict[str, str] = {}
    for palette, body in re.findall(r"Sidebar\.prototype\.addAWS4(\w+)Palette = function(.*?)"
                                    r"(?=Sidebar\.prototype\.addAWS4|\Z)", js, re.S):
        for name in re.findall(r"resIcon=' \+ gn \+ '\.(\w+);", body):
            squares.setdefault(name, palette)
    return squares


def categories_of(names: list[str], squares: dict[str, str], categories: dict) -> dict[str, str]:
    """{new name: category of the registry}. A service square goes where most of its palette already is."""
    filed = {n: k for k, v in categories.items() if k not in ("groups", LINE_ART) for n in v["shapes"]}
    out = {}
    for name in names:
        if name not in squares:
            out[name] = LINE_ART
            continue
        votes = Counter(filed[n] for n, palette in squares.items() if palette == squares[name] and n in filed)
        if not votes:
            raise Problem("%s is in draw.io's palette %s, which holds nothing the registry knows: add it to a category of "
                          "%s by hand and run this again" % (name, squares[name], REGISTRY.name))
        out[name] = votes.most_common(1)[0][0]
    return out


def repin(source: str, version: str, hashes: dict[str, str]) -> str:
    """render.py with another release pinned."""
    source, n = re.subn(r'(?m)^DRAWIO_VERSION = "[^"]+"$', 'DRAWIO_VERSION = "%s"' % version, source)
    for rel, digest in hashes.items():
        source, k = re.subn(r'(\("%s", "[^"]+",\s*")[0-9a-f]{64}"' % re.escape(rel), r'\g<1>%s"' % digest, source)
        n += k
    if n != 1 + len(hashes):
        raise Problem("render.py does not look the way this script rewrites it: DRAWIO_VERSION and ASSETS")
    return source


def update(version: str) -> tuple[dict[str, str], list[str]]:
    """Move to `version`. Returns ({new name: category}, names whose drawing changed)."""
    before = render.DRAWIO_VERSION
    pinned = render.assets()
    if pinned is None or pinned[0].parent != render.release_dir():
        raise Problem("draw.io %s, which render.py pins now, could not be fetched to compare with" % before)
    old = pictures(*pinned)
    with tempfile.TemporaryDirectory(prefix="awsdiagram-pin-") as tmp:
        hashes = download(version, Path(tmp))
        new = pictures(*(Path(tmp) / local for _rel, local, _want in render.ASSETS))

    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    known = {n for v in registry["categories"].values() for n in v["shapes"]}
    lost = sorted(n for n in known - set(EMPTY) if n in old and n not in new)
    if lost:
        raise Problem("these names would lose their picture: %s\nName the call to use instead in EMPTY (lint.py) and in "
                      "reference/icons.md, then run this again" % ", ".join(lost))
    added = categories_of(sorted(set(new) - known), service_squares(version), registry["categories"])
    for name, category in added.items():
        bisect.insort(registry["categories"][category]["shapes"], name)
    registry["generated_from"] = "draw.io v%s" % version

    texts = {RENDER_PY: repin(RENDER_PY.read_text(encoding="utf-8"), version, hashes),
             REGISTRY: json.dumps(registry, ensure_ascii=False, indent=2) + "\n"}
    for path, text in texts.items():                            # both are on disk before either is replaced
        path.with_name(path.name + ".new").write_text(text, encoding="utf-8", newline="\n")
    for path in texts:
        path.with_name(path.name + ".new").replace(path)
    redrawn = sorted(n for n in set(old) & set(new) if old[n] != new[n])
    print("render.py: draw.io %s -> %s" % (before, version))
    print("new names, now in %s: %s" % (REGISTRY.name, ", ".join("%s (%s)" % kv for kv in added.items()) or "none"))
    print("same name, new drawing: %s" % (", ".join(redrawn) or "none"))
    print("Left to do:")
    if added or redrawn:
        print("  - look at them: python skills/draw/scripts/probe.py %s -o probe.png\n"
              "    compare with the official package, and give those worth it a line in reference/icons.md" % " ".join([*added, *redrawn]))
    print("  - open a pull request: CI draws every example with both releases and shows what changed")
    return added, redrawn


def check() -> int:
    version = render.DRAWIO_VERSION
    with tempfile.TemporaryDirectory(prefix="awsdiagram-pin-") as tmp:
        hashes = download(version, Path(tmp))
    stale = [rel for rel, _local, want in render.ASSETS if hashes[rel] != want]
    print("render.py draws with draw.io %s: %s" % (version, "STALE PIN for " + ", ".join(stale) if stale else "the pins are true"))
    latest = newest()
    print("newest release: %s%s" % (latest, " - to move to it: python tools/pin_viewer.py --update"
                                    if newer(latest, version) else ""))
    return 1 if stale else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--update", nargs="?", const="newest", metavar="VERSION",
                    help="move render.py and the registry to this draw.io release (default: the newest)")
    ns = ap.parse_args(argv)
    try:
        if not ns.update:
            return check()
        update(newest() if ns.update == "newest" else ns.update.lstrip("v"))
    except Problem as e:
        print("Nothing written. %s" % e if ns.update else e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
