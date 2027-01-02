"""Render a .drawio to PNG with headless Chrome - no browser MCP, no server.

    python scripts/render.py out.drawio.png                   # writes out.png next to it
    python scripts/render.py out.drawio.png -o shot.png
    python scripts/render.py out.drawio.png -o crop.png --crop 1300,420,1620,900 --zoom 3

The input is the .drawio.png that build.py ships (the diagram is inside it) or a
plain .drawio. build.py renders the whole diagram itself; this is for the crops.

About 5 s. Safe to run from several agents at once: every call gets its own
temp directory and its own Chrome profile.

How it works: build the same viewer page preview.py serves, open it from
file:// in headless Chrome sized to the page, screenshot at 2x, cut out exactly
the page. The viewer (viewer-static.min.js) and draw.io's stencils
(stencils.min.js) are downloaded once into a cache (~/.cache/awsdiagram,
override with AWSDIAGRAM_CACHE) and used from there, so renders work offline
and look the same run after run. Without a cache and without network the
script says so instead of handing back a white image.

Locating the page: the viewer fits the *content bounds* to the window, not the
page, so two filled rectangles are put behind the cells - a near-white ring
just outside the page and a white page. The ring is found again in the
screenshot, which gives the page origin and scale exactly; it never touches
content, so the output is the page and nothing else, and --crop can take
canvas coordinates.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from drawio_png import read_xml  # noqa: E402
from preview import build  # noqa: E402

# Where a Chrome-family browser usually lives. Override with AWSDIAGRAM_CHROME.
CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge",
]

# The viewer fits the content to the window width but never enlarges past 1:1
# (measured), so generous slack costs nothing but screenshot size. 34 px was
# too little: narrow pages came out at 0.99x.
WINDOW_PAD = 240
# The ring: a filled rectangle FRAME_GAP canvas px wide around the page, in a
# near-white the eye cannot tell from the background.
FRAME_RGB = (254, 254, 254)
FRAME_GAP = 2
# A ring edge is an unbroken run of at least this many exact-colour device
# pixels; no diagram content produces one.
FRAME_MIN_RUN = 100
# Headless Chrome stops waiting for scripts after this much virtual time (ms).
# Cached assets load instantly; a cold fetch of the 9 MB viewer + stencils
# over a slow link may need more - pass --time-budget.
TIME_BUDGET_MS = 10000
# Wall-clock limit for the Chrome process; virtual time can run faster or slower.
CHROME_TIMEOUT_S = 120

# The draw.io release the viewer and the AWS stencils come from, and what each
# file must hash to. Pinned so that every machine and every CI run draws the
# same pixels, and so that a tampered or truncated download is refused.
# `python tools/pin_viewer.py --update` moves all three to a newer draw.io
# (docs/versioning.md).
DRAWIO_VERSION = "33.0.9"
ASSET_BASES = (
    "https://cdn.jsdelivr.net/gh/jgraph/drawio@v%s/src/main/webapp/",
    "https://raw.githubusercontent.com/jgraph/drawio/v%s/src/main/webapp/",
)
# (path under the release's webapp/, file name in the cache, SHA-256). Since v32
# the stencils of every library come packed in one script, which hands them to
# the viewer; stencils/aws4.xml is gone from the releases.
ASSETS = (
    ("js/viewer-static.min.js", "viewer-static.min.js",
     "95adb0d2a349bcaae8faf160ee09e70c3caf8bb0e1df7f620c888545bb152e0d"),
    ("js/stencils.min.js", "stencils.min.js",
     "d36f8cd1c7e59f884446fa1d9f65b684b705b926e96210d4555b628c03c6b376"),
)


def find_chrome() -> str:
    override = os.environ.get("AWSDIAGRAM_CHROME")
    if override:
        if os.path.isfile(override) or shutil.which(override):
            return override
        print("WARNING: AWSDIAGRAM_CHROME=%r does not exist; falling back to the usual locations" % override)
    for c in CANDIDATES:
        if os.path.isfile(c):
            return c
        found = shutil.which(c)
        if found:
            return found
    raise SystemExit("No Chrome/Edge found. Set AWSDIAGRAM_CHROME to the browser executable. Tried: "
                     + ", ".join(CANDIDATES))


def cache_dir() -> Path:
    return Path(os.environ.get("AWSDIAGRAM_CACHE") or (Path.home() / ".cache" / "awsdiagram"))


def release_dir() -> Path:
    """The pinned release's own directory in the cache. Two versions of this skill can be in use at once - an open
    session after an update, CI building a branch and its base - and must not replace each other's files."""
    return cache_dir() / DRAWIO_VERSION


def another_release() -> tuple[Path, Path] | None:
    """The (viewer js, stencils js) of the draw.io release cached last, other than the pinned one."""
    names = [local for _rel, local, _want in ASSETS]
    found = [d for d in cache_dir().glob("*") if d != release_dir()
             and all((d / n).is_file() and (d / n).stat().st_size > 100000 for n in names)]
    return tuple(max(found, key=lambda d: d.stat().st_mtime) / n for n in names) if found else None


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(rel: str, dest: Path, want: str) -> str | None:
    """Download one pinned asset into the cache. Returns None on success, else
    why every source failed. The file replaces `dest` only once its hash matches."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name("%s.%d.part" % (dest.name, os.getpid()))   # per process: agents render concurrently
    why = []
    for base in ASSET_BASES:
        url = base % DRAWIO_VERSION + rel
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (awsdiagram render.py)"})
            with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f)
            got = sha256_of(tmp)
            if got != want:
                why.append("%s: SHA-256 %s..., expected %s..." % (url, got[:12], want[:12]))
                continue
            os.replace(tmp, dest)
            print("cached %s -> %s (%d KB, draw.io v%s)" % (url, dest, dest.stat().st_size // 1024, DRAWIO_VERSION))
            return None
        except Exception as e:  # noqa: BLE001 - try the next source
            why.append("%s: %s" % (url, e))
        finally:
            tmp.unlink(missing_ok=True)
    return "; ".join(why)


def assets(use_cache: bool = True) -> tuple[Path, Path] | None:
    """(viewer js, stencils js) from the cache, fetching the pinned draw.io
    release once; None means render online from viewer.diagrams.net, which
    serves whatever is current."""
    if not use_cache:
        return None
    root = release_dir()
    for rel, local, want in ASSETS:
        dest = root / local
        if dest.exists() and sha256_of(dest) == want:
            continue
        why = fetch(rel, dest, want)
        if why is None:
            continue
        other = another_release()
        if other:
            # Another release still draws; it just is not the pinned one.
            print("WARNING: could not fetch draw.io v%s %s (%s); rendering with the cached v%s"
                  % (DRAWIO_VERSION, rel, why, other[0].parent.name))
            return other
        print("WARNING: could not cache draw.io v%s %s (%s); rendering online with whatever "
              "viewer.diagrams.net serves today" % (DRAWIO_VERSION, rel, why))
        return None
    return root / ASSETS[0][1], root / ASSETS[1][1]


def canvas_size(xml: str) -> tuple[int, int]:
    m = re.search(r'pageWidth="(\d+)"\s+pageHeight="(\d+)"', xml)
    if not m:
        raise SystemExit("pageWidth/pageHeight not found in the .drawio - was it written by awsdiagram.py?")
    return int(m.group(1)), int(m.group(2))


def overflow(xml: str, w: int, h: int) -> list[str]:
    """Cells and waypoints that leave the page. They enlarge the content
    bounds, so the viewer scales the page down and the output is no longer 1:1."""
    bad = []
    for cid, x, y, cw, ch in re.findall(
            r'<mxCell id="([^"]+)"[^>]*vertex="1"[^>]*>\s*<mxGeometry x="(-?\d+)" y="(-?\d+)" '
            r'width="(\d+)" height="(\d+)"', xml):
        x, y, cw, ch = int(x), int(y), int(cw), int(ch)
        if x < 0 or y < 0 or x + cw > w or y + ch > h:
            bad.append("%s (%d,%d %dx%d)" % (cid, x, y, cw, ch))
    for cid, body in re.findall(r'<mxCell id="([^"]+)"[^>]*edge="1"[^>]*>(.*?)</mxCell>', xml, re.S):
        for px, py in re.findall(r'<mxPoint x="(-?\d+)" y="(-?\d+)"', body):
            if not (0 <= int(px) <= w and 0 <= int(py) <= h):
                bad.append("%s waypoint (%s,%s)" % (cid, px, py))
    return bad


def with_frame(xml: str, w: int, h: int) -> str:
    """Put the locating ring and a white page behind the cells."""
    cells = (
        '        <mxCell id="__ring" value="" style="rounded=0;fillColor=#%02X%02X%02X;strokeColor=none;'
        'pointerEvents=0;" vertex="1" parent="1"><mxGeometry x="%d" y="%d" width="%d" height="%d" '
        'as="geometry" /></mxCell>\n' % (FRAME_RGB + (-FRAME_GAP, -FRAME_GAP, w + 2 * FRAME_GAP, h + 2 * FRAME_GAP))
        + '        <mxCell id="__page" value="" style="rounded=0;fillColor=#FFFFFF;strokeColor=none;'
        'pointerEvents=0;" vertex="1" parent="1"><mxGeometry x="0" y="0" width="%d" height="%d" '
        'as="geometry" /></mxCell>\n' % (w, h)
    )
    anchor = '<mxCell id="1" parent="0" />\n'
    if anchor not in xml:
        raise SystemExit("could not find the root layer cell in the .drawio")
    return xml.replace(anchor, anchor + cells, 1)


def find_frame(im, w: int, h: int, dsf: int, out_of_page: list[str], time_budget: int = TIME_BUDGET_MS):
    """Locate the ring: returns (origin_x, origin_y, scale) in device px."""
    px = im.load()
    W, H = im.size

    def longest_run(coords) -> int:
        best = run = 0
        for p in coords:
            run = run + 1 if p == FRAME_RGB else 0
            best = max(best, run)
        return best

    def row_run(y):
        return longest_run(px[x, y] for x in range(W))

    def col_run(x):
        return longest_run(px[x, y] for y in range(H))

    # Scanning inwards from each side meets the ring before anything else.
    top = next((y for y in range(H) if row_run(y) >= FRAME_MIN_RUN), None)
    bottom = next((y for y in range(H - 1, -1, -1) if row_run(y) >= FRAME_MIN_RUN), None)
    left = next((x for x in range(W) if col_run(x) >= FRAME_MIN_RUN), None)
    right = next((x for x in range(W - 1, -1, -1) if col_run(x) >= FRAME_MIN_RUN), None)
    if None in (top, bottom, left, right):
        from PIL import Image, ImageChops
        if ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).getbbox() is None:
            raise SystemExit("The render is blank: the viewer script did not load within %d ms. No network "
                             "and no cache? Check %s, or pass --time-budget 30000 on a slow link."
                             % (time_budget, cache_dir()))
        raise SystemExit("The render has content but the page outline was not found - something sits far "
                         "outside the page and the viewer shrank it: %s"
                         % (", ".join(out_of_page[:4]) or "check edge waypoints and very long labels"))
    outer = w + 2 * FRAME_GAP
    scale = (right - left + 1) / float(dsf) / outer
    if abs(scale - 1) < 0.01:
        scale = 1.0     # the fit is capped at 1:1, so anything this close is 1
    inset = FRAME_GAP * dsf * scale
    return left + inset, top + inset, scale


def render(src: Path, dsf: int = 2, time_budget: int = TIME_BUDGET_MS, local: tuple[Path, Path] | None = None):
    """Return (PIL image of exactly the page, scale it was drawn at). `local` is
    what assets() found; None renders online."""
    from PIL import Image

    xml = read_xml(src)
    w, h = canvas_size(xml)
    out_of_page = overflow(xml, w, h)
    if out_of_page:
        print("WARNING: outside the page, render will be scaled down: " + ", ".join(out_of_page[:6]))
    work = Path(tempfile.mkdtemp(prefix="awsdiagram-render-"))
    try:
        framed = work / "framed.drawio"
        framed.write_text(with_frame(xml, w, h), encoding="utf-8")
        if local:
            page = build(framed, work, viewer_src=local[0], stencils_src=local[1])
        else:
            page = build(framed, work)
        raw = work / "raw.png"
        cmd = [
            find_chrome(), "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
            "--user-data-dir=%s" % (work / "profile"),
            "--force-device-scale-factor=%d" % dsf,
            "--window-size=%d,%d" % (w + WINDOW_PAD, h + WINDOW_PAD),
            "--virtual-time-budget=%d" % time_budget,
        ]
        if local:
            cmd.append("--allow-file-access-from-files")   # the page loads the viewer and stencils from file://
        cmd += ["--screenshot=%s" % raw, page.as_uri()]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=CHROME_TIMEOUT_S)
        if r.returncode != 0 or not raw.exists():
            raise SystemExit("Chrome failed (rc=%s):\n%s" % (r.returncode, r.stderr[-800:]))
        im = Image.open(raw).convert("RGB")
        im.load()
    finally:
        shutil.rmtree(work, ignore_errors=True)
    ox, oy, scale = find_frame(im, w, h, dsf, out_of_page, time_budget)
    canvas = im.crop((round(ox), round(oy), round(ox + w * dsf * scale), round(oy + h * dsf * scale)))
    return canvas, scale


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("drawio", help="a .drawio.png or a .drawio")
    ap.add_argument("-o", "--out", help="output PNG (default: <drawio stem>.png beside the input)")
    ap.add_argument("--dsf", type=int, default=2, help="device scale factor (default 2)")
    ap.add_argument("--crop", help="x0,y0,x1,y1 in canvas coordinates; writes only that region")
    ap.add_argument("--zoom", type=int, default=3, help="magnification for --crop (default 3)")
    ap.add_argument("--quantize", action="store_true",
                    help="256-colour PNG, roughly 1/4 the size; fine for embedding, not for review")
    ap.add_argument("--time-budget", type=int, default=TIME_BUDGET_MS,
                    help="virtual ms Chrome waits for the viewer to draw (default %d)" % TIME_BUDGET_MS)
    ap.add_argument("--no-cache", action="store_true", help="load the viewer from viewer.diagrams.net instead of the cache")
    ns = ap.parse_args()

    src = Path(ns.drawio).resolve()
    if not src.exists():
        raise SystemExit("not found: %s" % src)
    stem = src.name[:-len(".drawio.png")] if src.name.endswith(".drawio.png") else src.stem
    out = Path(ns.out) if ns.out else src.with_name(stem + ".png")
    if out.suffix.lower() != ".png":
        raise SystemExit("output must be a .png, got %s" % out.name)
    if out.resolve() == src:
        raise SystemExit("that would overwrite the input %s - pass -o" % src.name)
    if out.name.endswith(".drawio.png"):
        raise SystemExit("%s would be a .drawio.png with no diagram inside it; scripts/build.py "
                         "makes those. Render to a plain .png." % out.name)
    out.parent.mkdir(parents=True, exist_ok=True)

    w, h = canvas_size(read_xml(src))
    local = assets(not ns.no_cache)
    im, scale = render(src, ns.dsf, ns.time_budget, local)
    k = ns.dsf * scale

    if ns.crop:
        try:
            x0, y0, x1, y1 = (int(v) for v in ns.crop.split(","))
        except ValueError:
            raise SystemExit("--crop wants x0,y0,x1,y1")
        if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
            raise SystemExit("--crop %s is outside the %dx%d canvas" % (ns.crop, w, h))
        c = im.crop((round(x0 * k), round(y0 * k), round(x1 * k), round(y1 * k)))
        c = c.resize((c.width * ns.zoom, c.height * ns.zoom))
        c.save(out)
        print("wrote %s  (canvas %s at x%d)" % (out, ns.crop, ns.zoom))
        return

    if ns.quantize:
        from PIL import Image
        im = im.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    im.save(out, optimize=True)
    stamp = "  draw.io v%s" % local[0].parent.name if local else ""
    print("wrote %s  %dx%d px  (canvas %dx%d, %dx)%s" % (out, im.width, im.height, w, h, ns.dsf, stamp))
    if scale != 1.0:
        print("WARNING: drawn at %.2fx, not 1:1 - something extends past the page (see the warning above)" % scale)


if __name__ == "__main__":
    main()
