"""Print the SHA-256 pins for a draw.io release, for skills/draw/scripts/render.py.

    python tools/pin_viewer.py            # the release render.py pins now: are the pins still true?
    python tools/pin_viewer.py 31.5.0     # hashes to paste into render.py for another release

render.py draws every diagram with the viewer and the AWS stencils of ONE
draw.io release (DRAWIO_VERSION) and refuses a download whose hash differs, so
that every machine draws the same pixels. Moving to a newer release is a
deliberate change: run this, paste the two hashes and the version into
render.py, rebuild the examples and look at them (docs/versioning.md).

Each file is fetched from both sources render.py uses; the two must agree.
Also lists stencil names the release has that reference/aws4-shapes.json does
not, since save() rejects a name the registry does not know.
Exit code 1 if the sources disagree or, with no argument, a pin is stale.
"""
from __future__ import annotations

import hashlib
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "draw" / "scripts"))

import render  # noqa: E402
from awsdiagram import Diagram  # noqa: E402


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (awsdiagram pin_viewer.py)"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def stencil_names(xml: bytes) -> set[str]:
    """Names as a style writes them: 'Transit Gateway' is mxgraph.aws4.transit_gateway."""
    return {n.lower().replace(" ", "_")
            for n in re.findall(r'<shape[^>]*\bname="([^"]+)"', xml.decode("utf-8", "replace"))}


def main() -> int:
    version = sys.argv[1].lstrip("v") if len(sys.argv) > 1 else render.DRAWIO_VERSION
    checking = len(sys.argv) == 1
    bad = False
    print("draw.io v%s" % version)
    for rel, _local, pinned in render.ASSETS:
        digests = {}
        body = b""
        for base in render.ASSET_BASES:
            body = get(base % version + rel)
            digests[base % version + rel] = hashlib.sha256(body).hexdigest()
        if len(set(digests.values())) != 1:
            bad = True
            print("  %s: the sources DISAGREE" % rel)
            for url, d in digests.items():
                print("    %s  %s" % (d, url))
            continue
        digest = next(iter(digests.values()))
        note = ""
        if checking:
            note = "  ok" if digest == pinned else "  STALE PIN (render.py has %s...)" % pinned[:12]
            bad = bad or digest != pinned
        print("  %-26s %s%s" % (rel, digest, note))
        if rel.endswith("aws4.xml"):
            new = sorted(stencil_names(body) - Diagram.registry())
            if new:
                print("  %d stencil names not in reference/aws4-shapes.json: %s" % (len(new), ", ".join(new)))
            else:
                print("  every stencil name is in reference/aws4-shapes.json")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
