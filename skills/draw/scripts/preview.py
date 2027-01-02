"""Serve a diagram as a viewer page so it can be opened in a real browser.

    python preview.py path/to/diagram.drawio.png --port 8770  # run in the background, then open the URL
    python preview.py path/to/diagram.drawio.png --build-only # just write the page

This is the interactive route; scripts/render.py is the default and needs no
browser MCP. See reference/known-issues.md "Interactive preview (Playwright)".

Why a page of our own - three obvious approaches do NOT work:

  * app.diagrams.net/#create=... and viewer.diagrams.net/#R... embed the whole
    diagram in the URL fragment. Anything past a few kB comes back as
    "invalid distance too far back" (a truncated deflate stream).
  * viewer.diagrams.net/?url=... is fetched by draw.io's own proxy, so it can
    never reach a server on localhost.
  * Playwright refuses file:// URLs.

So: a tiny page that inlines the XML in a data-mxgraph attribute and loads
viewer-static.min.js and the stencils (stencils.min.js), served over
http://127.0.0.1. Both scripts come from viewer.diagrams.net unless build() is
given local copies (render.py keeps them in a cache).
"""

from __future__ import annotations

import argparse
import http.server
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from drawio_png import read_xml  # noqa: E402

# Viewer options: nav/resize let the diagram fit the container; the empty
# toolbar keeps the viewer from drawing one (it still reserves 26 px on top).
VIEWER_CONFIG = {"highlight": "#0000ff", "nav": True, "resize": True, "toolbar": ""}

# The viewer draws as soon as it is loaded unless onDrawioViewerLoad says
# otherwise; it has to wait for the stencils, which the second script hands it.
ONLINE = "https://viewer.diagrams.net/js/"
PAGE = (
    '<!DOCTYPE html><html><head><meta charset="utf-8">'
    "<style>html,body{margin:0;background:#fff}</style>"
    "<script>window.onDrawioViewerLoad=function(){};</script></head><body>"
    '<div class="mxgraph" style="%s;border:0;" data-mxgraph="%s"></div>'
    '<script src="%s"></script><script src="%s"></script>'
    "<script>GraphViewer.processElements();</script>%s"
    "</body></html>"
)


def build(drawio_path: Path, out_dir: Path, viewer_src: Path | None = None,
          stencils_src: Path | None = None, width: int | None = None, script: str = "") -> Path:
    """Write out_dir/preview.html for the diagram. With `viewer_src` and
    `stencils_src` the page loads the viewer and the stencils from those
    local files (needs --allow-file-access-from-files in Chrome). `width` lays
    the diagram out in that many px instead of the window's width; `script`
    runs after the viewer has drawn. render.py uses both."""
    import html as html_mod

    xml = read_xml(drawio_path)
    cfg = dict(VIEWER_CONFIG, xml=xml)
    attr = html_mod.escape(json.dumps(cfg), quote=True)
    scripts = (ONLINE + "viewer-static.min.js", ONLINE + "stencils.min.js")
    if viewer_src and stencils_src:
        scripts = (Path(viewer_src).resolve().as_uri(), Path(stencils_src).resolve().as_uri())
    out_dir.mkdir(parents=True, exist_ok=True)
    page = out_dir / "preview.html"
    box = "width:%dpx" % width if width else "max-width:100%"
    page.write_text(PAGE % (box, attr, *scripts, "<script>%s</script>" % script if script else ""), encoding="utf-8")
    return page


def serve(directory: Path, port: int, src: Path) -> None:
    """Rebuild the page on every request, so regenerating the .drawio and simply
    reloading the browser shows the new version. Building once at startup is an
    easy way to 'verify' a stale render."""

    class Handler(http.server.SimpleHTTPRequestHandler):
        def end_headers(self):
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def do_GET(self):
            if self.path.startswith("/preview.html"):
                try:
                    build(src, directory)
                except (OSError, ValueError) as e:
                    self.send_error(500, "cannot rebuild the preview: %s" % e)
                    return
            return super().do_GET()

        def log_message(self, *args):
            pass

    os.chdir(directory)
    http.server.HTTPServer(("127.0.0.1", port), Handler).serve_forever()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("drawio", help="a .drawio.png or a .drawio")
    ap.add_argument("--port", type=int, default=8766, help="port to listen on (pick one nobody else uses)")
    ap.add_argument("--build-only", action="store_true", help="write the page and exit without serving")
    args = ap.parse_args()

    src = Path(args.drawio).resolve()
    if not src.exists():
        raise SystemExit("not found: %s" % src)
    try:
        read_xml(src)
    except ValueError as e:
        raise SystemExit(str(e)) from None
    # keyed on the port so two concurrent previews cannot overwrite each other
    out_dir = Path(tempfile.gettempdir()) / ("awsdiagram-preview-%d" % args.port)
    page = build(src, out_dir)
    url = "http://127.0.0.1:%d/preview.html" % args.port
    # flush: when run in the background the URL must reach the log before serve_forever() blocks
    print("preview page: %s" % page, flush=True)
    print("open: %s" % url, flush=True)
    if args.build_only:
        return
    try:
        serve(out_dir, args.port, src)
    except OSError as e:
        raise SystemExit("cannot listen on port %d (%s) - pick another with --port" % (args.port, e))


if __name__ == "__main__":
    main()
