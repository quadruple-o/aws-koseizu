"""Render a .drawio to PNG with headless Chrome - no browser MCP, no server.

    python scripts/render.py out.drawio.png                   # writes out.png next to it
    python scripts/render.py out.drawio.png -o shot.png
    python scripts/render.py out.drawio.png -o crop.png --crop 1300,420,1620,900 --zoom 3

The input is the .drawio.png that build.py ships (the diagram is inside it) or a
plain .drawio. build.py renders the whole diagram itself; this is for the crops.

About 5 s. Safe to run from several agents at once: every call gets its own
temp directory and its own Chrome profile. Needs nothing but Python and Chrome.

How it works: build the same viewer page preview.py serves, open it from
file:// in headless Chrome sized to the page, screenshot at 2x, cut off what is
right of the page and below it. The viewer (viewer-static.min.js) and draw.io's stencils
(stencils.min.js) are downloaded once into a cache (~/.cache/awsdiagram,
override with AWSDIAGRAM_CACHE) and used from there, so renders work offline
and look the same run after run. Without a cache and without network the
script says so instead of handing back a white image.

Locating the page: the viewer fits the *content bounds* to the window, not the
page, so two filled rectangles are put behind the cells - a near-white ring
just outside the page and a white page. A script in the page finds the ring and
moves the drawing until the page, or the corner of --crop, is at the window's
top left, and reports the scale. --crop is drawn again at the higher resolution,
not enlarged, in a window of its own size. What is too large for one window is
drawn in bands, one Chrome run each (MAX_PIXELS).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.request
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from drawio_png import PNG_SIG, chunk, chunks, read_xml  # noqa: E402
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

# The viewer fits the content to the width it is given but never enlarges past
# 1:1 (measured), so generous slack costs nothing. 34 px was too little: narrow
# pages came out at 0.99x.
WINDOW_PAD = 240
# What the window needs beyond the picture: --window-size includes a browser
# frame (Windows: 98 px of the height, 30 of the width, at any scale factor).
WINDOW_FRAME = 160
# Chrome never makes a window narrower than about 500 px, whatever it is asked.
WINDOW_MIN = 520
# The most device pixels one window may have. Chrome keeps what it has drawn in
# 512 MB, 134 million pixels; past that it leaves tiles white and says nothing.
MAX_PIXELS = 100_000_000
# The ring: a filled rectangle FRAME_GAP canvas px wide around the page, in a
# near-white the eye cannot tell from the background.
FRAME_RGB = (254, 254, 254)
FRAME_GAP = 2
# Runs in the page once the viewer has drawn: moves canvas point (x, y), or what
# is `skip` device pixels below it, to the window's top left, by whole device
# pixels, and leaves what render() has to know in an element that --dump-dom
# prints.
PLACE = """
window.addEventListener("load", function () {
  var said = {viewer: typeof GraphViewer !== "undefined"};
  var ring = Array.prototype.find.call(document.querySelectorAll("svg rect"), function (r) {
    return /^(%(hex)s|rgb\\(%(rgb)s\\))$/i.test(r.getAttribute("fill") || "");
  });
  if (ring) {
    var box = document.querySelector(".mxgraph"), dpr = window.devicePixelRatio, at = ring.getBoundingClientRect();
    said.scale = at.width / %(outer)d;
    var px = function (v, skip) { return -(Math.round(v * dpr) + skip) / dpr + "px"; };
    document.documentElement.style.overflow = "hidden";
    box.style.position = "relative";
    box.style.left = px(at.left + %(x)d * said.scale, 0);
    box.style.top = px(at.top + %(y)d * said.scale, %(skip)d);
    said.view = [window.innerWidth * dpr, window.innerHeight * dpr];
  }
  var out = document.createElement("pre");
  out.id = "awsdiagram";
  out.style.display = "none";
  out.textContent = JSON.stringify(said);
  document.body.appendChild(out);
});
"""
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


def cut(png: bytes, w: int, h: int) -> tuple[bytes, int]:
    """(the top left w x h px of a PNG as filtered rows, bytes per pixel). Every PNG filter looks only left and up, so
    what lies right of the cut and below it can be dropped without decoding a pixel."""
    header, data = b"", []
    for kind, payload, _whole in chunks(png):
        if kind == b"IHDR":
            header = payload
        elif kind == b"IDAT":
            data.append(payload)
    width, height, depth, colour, _, _, interlace = struct.unpack(">IIBBBBB", header)
    if depth != 8 or colour not in (2, 6) or interlace:
        raise SystemExit("Chrome wrote a PNG this script cannot cut (bit depth %d, colour type %d)" % (depth, colour))
    if w > width or h > height:
        raise SystemExit("the screenshot is %dx%d px, smaller than the %dx%d asked for" % (width, height, w, h))
    size = 3 if colour == 2 else 4                                  # bytes per pixel: RGB or RGBA
    raw, line = memoryview(zlib.decompress(b"".join(data))), 1 + width * size
    return b"".join(raw[y * line:y * line + 1 + w * size] for y in range(h)), size


def stack(w: int, h: int, bands) -> bytes:
    """One PNG, w x h px, of what cut() returned for the bands of a picture, top to bottom."""
    squeeze, data, first = zlib.compressobj(9), [], None
    for rows, size in bands:
        if first is None:
            first = size
        elif size != first:
            raise SystemExit("Chrome wrote one band as RGB and another as RGBA")
        else:
            # The first row was filtered with nothing above it; now it has the band before. Store it unfiltered.
            top = bytearray(rows[:1 + w * size])
            if top[0] in (1, 3, 4):                                 # Sub, Average, Paeth: with no row above, the left pixel
                half = top[0] == 3
                for i in range(1 + size, len(top)):
                    top[i] = (top[i] + (top[i - size] >> half)) & 255
            top[0] = 0
            data.append(squeeze.compress(top))
            rows = memoryview(rows)[len(top):]
        data.append(squeeze.compress(rows))
    data.append(squeeze.flush())
    return (PNG_SIG + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, {3: 2, 4: 6}[first], 0, 0, 0))
            + chunk(b"IDAT", b"".join(data)) + chunk(b"IEND", b""))


def screenshot(page: Path, work: Path, w: int, h: int, dsf: int, time_budget: int, offline: bool) -> tuple[bytes, dict]:
    """(PNG of a window that holds w x h CSS px, what PLACE said in the page)."""
    raw = work / "raw.png"
    raw.unlink(missing_ok=True)
    cmd = [
        find_chrome(), "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
        "--user-data-dir=%s" % (work / "profile"),
        "--force-device-scale-factor=%d" % dsf,
        "--window-size=%d,%d" % (w + WINDOW_FRAME, h + WINDOW_FRAME),
        "--virtual-time-budget=%d" % time_budget,
    ]
    if offline:
        cmd.append("--allow-file-access-from-files")   # the page loads the viewer and stencils from file://
    cmd += ["--dump-dom", "--screenshot=%s" % raw, page.as_uri()]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=CHROME_TIMEOUT_S)
    if r.returncode != 0 or not raw.exists():
        raise SystemExit("Chrome failed (rc=%s):\n%s" % (r.returncode, r.stderr[-800:]))
    said = re.findall(r'<pre id="awsdiagram"[^>]*>(.*?)</pre>', r.stdout, re.S)
    return raw.read_bytes(), json.loads(said[-1]) if said else {}


def render(src: Path, dsf: int = 2, time_budget: int = TIME_BUDGET_MS, local: tuple[Path, Path] | None = None,
           crop: tuple[int, int, int, int] | None = None) -> tuple[bytes, int, int, float]:
    """(PNG of exactly the page, its width and height in px, the scale it was drawn at). `local` is what assets()
    found; None renders online. `crop` is x0, y0, x1, y1 in canvas px: only that region."""
    xml = read_xml(src)
    w, h = canvas_size(xml)
    out_of_page = overflow(xml, w, h)
    if out_of_page:
        print("WARNING: outside the page, render will be scaled down: " + ", ".join(out_of_page[:6]))
    x0, y0, x1, y1 = crop or (0, 0, w, h)
    wide = max(x1 - x0 + WINDOW_FRAME, WINDOW_MIN)
    band = MAX_PIXELS // (wide * dsf * dsf) - WINDOW_FRAME          # the height of one window, in CSS px
    if band < 1:
        raise SystemExit("%d px wide at %dx is more than Chrome can draw: lower --zoom or take a narrower --crop" % (x1 - x0, dsf))
    viewer, stencils = local or (None, None)
    bands, done, ph = [], 0, 1
    work = Path(tempfile.mkdtemp(prefix="awsdiagram-render-"))
    try:
        framed = work / "framed.drawio"
        framed.write_text(with_frame(xml, w, h), encoding="utf-8")
        while done < ph:
            place = PLACE % {"hex": "#%02X%02X%02X" % FRAME_RGB, "rgb": "%d, *%d, *%d" % FRAME_RGB, "skip": done,
                             "outer": w + 2 * FRAME_GAP, "x": FRAME_GAP + x0, "y": FRAME_GAP + y0}
            page = build(framed, work, viewer_src=viewer, stencils_src=stencils, width=w + WINDOW_PAD, script=place)
            png, said = screenshot(page, work, x1 - x0, min(band, y1 - y0 - done // dsf), dsf, time_budget, bool(local))
            if not said.get("viewer"):
                raise SystemExit("The render is blank: the viewer script did not load within %d ms. No network "
                                 "and no cache? Check %s, or pass --time-budget 30000 on a slow link."
                                 % (time_budget, cache_dir()))
            if "scale" not in said:
                raise SystemExit("The viewer loaded but drew no page: %s"
                                 % (", ".join(out_of_page[:4]) or "check that lint.py reports no E for this diagram"))
            scale = 1.0 if abs(said["scale"] - 1) < 0.001 else said["scale"]
            pw, ph = round((x1 - x0) * scale * dsf), round((y1 - y0) * scale * dsf)
            rows = min(band * dsf, ph - done)
            if pw > said["view"][0] or rows > said["view"][1]:
                raise SystemExit("Chrome's window holds %dx%d px, the picture needs %dx%d" % (*said["view"], pw, rows))
            bands.append(cut(png, pw, rows))
            done += rows
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return stack(pw, ph, bands), pw, ph, scale


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("drawio", help="a .drawio.png or a .drawio")
    ap.add_argument("-o", "--out", help="output PNG (default: <drawio stem>.png beside the input)")
    ap.add_argument("--dsf", type=int, default=2, help="device scale factor (default 2)")
    ap.add_argument("--crop", help="x0,y0,x1,y1 in canvas coordinates; writes only that region")
    ap.add_argument("--zoom", type=int, default=3, help="magnification for --crop (default 3)")
    ap.add_argument("--quantize", action="store_true",
                    help="256-colour PNG, roughly 1/4 the size; fine for embedding, not for review (needs Pillow)")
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
    crop = None
    if ns.crop:
        try:
            x0, y0, x1, y1 = crop = tuple(int(v) for v in ns.crop.split(","))
        except ValueError:
            raise SystemExit("--crop wants x0,y0,x1,y1")
        if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
            raise SystemExit("--crop %s is outside the %dx%d canvas" % (ns.crop, w, h))
    elif ns.quantize:
        try:
            from PIL import Image
        except ImportError:
            raise SystemExit("--quantize needs Pillow: pip install pillow")
    local = assets(not ns.no_cache)
    png, pw, ph, scale = render(src, ns.dsf * (ns.zoom if crop else 1), ns.time_budget, local, crop)
    if crop:
        out.write_bytes(png)
        print("wrote %s  (canvas %s at x%d)" % (out, ns.crop, ns.zoom))
        return
    if ns.quantize:
        im = Image.open(io.BytesIO(png)).convert("RGB")
        im.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(out, optimize=True)
    else:
        out.write_bytes(png)
    stamp = "  draw.io v%s" % local[0].parent.name if local else ""
    print("wrote %s  %dx%d px  (canvas %dx%d, %dx)%s" % (out, pw, ph, w, h, ns.dsf, stamp))
    if scale != 1.0:
        print("WARNING: drawn at %.2fx, not 1:1 - something extends past the page (see the warning above)" % scale)


if __name__ == "__main__":
    main()
