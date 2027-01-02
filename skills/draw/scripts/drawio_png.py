"""Make a .drawio.png - a PNG that draw.io can reopen and edit.

    python scripts/drawio_png.py diagram.drawio render.png out.drawio.png
    python scripts/drawio_png.py --verify out.drawio.png
    python scripts/drawio_png.py --extract out.drawio.png [diagram.drawio]

scripts/build.py calls this from the generator in one step; the three-argument
form is for a PNG produced some other way.

`render.png` is the PNG from scripts/render.py. draw.io stores the diagram in
a PNG `tEXt` chunk inserted before the first IDAT. From EditorUi.js:

    data = Editor.writeGraphModelToPng(data, 'tEXt', 'mxfile', encodeURIComponent(xml))

so the keyword is `mxfile` and the payload is the whole `<mxfile>...</mxfile>`
document, percent-encoded exactly the way JavaScript's encodeURIComponent does
it (alphanumerics and `-_.!~*'()` left alone, everything else escaped, `/`
included). `--verify` reads the chunk back the way draw.io does.

The PNG is embedded as it is, so the .drawio.png shows exactly what render.py
produced; `--trim` crops a uniform border off first, for screenshots taken some
other way. Opened in draw.io the file is re-rendered from the XML instead, so
a stencil newer than that draw.io build draws as an empty square there even
though the picture in the file is fine.
"""

from __future__ import annotations

import argparse
import struct
import sys
import zlib
from pathlib import Path
from urllib.parse import quote, unquote

PNG_SIG = b"\x89PNG\r\n\x1a\n"
# JavaScript encodeURIComponent leaves these unescaped on top of [A-Za-z0-9_.-~]
JS_SAFE = "!~*'()"
# Border kept around a trimmed screenshot, in px: enough that nothing touches
# the edge when the PNG is placed in a document.
TRIM_PAD = 16


def chunks(data: bytes):
    """Yield (type, payload, whole_chunk_bytes) for every chunk after the signature."""
    pos = len(PNG_SIG)
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype = data[pos + 4:pos + 8]
        end = pos + 12 + length
        yield ctype, data[pos + 8:pos + 8 + length], data[pos:end]
        pos = end


def chunk(ctype: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", zlib.crc32(ctype + payload) & 0xFFFFFFFF)


def _text_chunk(keyword: str, text: str) -> bytes:
    return chunk(b"tEXt", keyword.encode("latin-1") + b"\x00" + text.encode("latin-1"))


def embed(png: bytes, xml: str) -> bytes:
    """Return `png` with the diagram XML added as a tEXt/mxfile chunk."""
    if not png.startswith(PNG_SIG):
        raise ValueError("not a PNG")
    out = bytearray(PNG_SIG)
    inserted = False
    for ctype, _payload, whole in chunks(png):
        if ctype == b"tEXt" and _payload.split(b"\x00", 1)[0] == b"mxfile":
            continue  # replace any existing copy
        if ctype == b"IDAT" and not inserted:
            out += _text_chunk("mxfile", quote(xml, safe=JS_SAFE))
            inserted = True
        out += whole
    if not inserted:
        raise ValueError("no IDAT chunk found")
    return bytes(out)


def read_xml(path) -> str:
    """The diagram XML of a `.drawio.png` or a plain `.drawio`.

    A `.drawio.png` carries the whole document in a tEXt chunk, so it is the
    only file a finished diagram needs: lint.py, render.py, preview.py and
    tests/check_case.py all read their input through here, and nothing has to
    keep a `.drawio` on disk beside it. Raises ValueError on a PNG that has no
    diagram in it (one that was not built by build.py or drawio_png.py)."""
    p = Path(path)
    data = p.read_bytes()
    if not data.startswith(PNG_SIG):
        return data.decode("utf-8")
    xml = extract(data)
    if xml is None:
        raise ValueError("%s is a PNG with no diagram embedded in it; it did not come from "
                         "build.py or drawio_png.py" % p.name)
    return xml


def extract(png: bytes) -> str | None:
    """Read the diagram XML back out, the way draw.io does."""
    if not png.startswith(PNG_SIG):
        return None
    for ctype, payload, _whole in chunks(png):
        if ctype == b"tEXt":
            keyword, _, text = payload.partition(b"\x00")
            if keyword == b"mxfile":
                return unquote(text.decode("latin-1"))
    return None


def trim(png_path: Path) -> bytes:
    """Crop the uniform border off a screenshot. Returns the original bytes
    when Pillow is unavailable (and says so) or the image is a single colour."""
    try:
        from PIL import Image, ImageChops
    except ImportError:
        print("Pillow is not installed: keeping the image untrimmed (pip install pillow)")
        return png_path.read_bytes()
    im = Image.open(png_path).convert("RGB")
    bg = Image.new("RGB", im.size, im.getpixel((0, 0)))
    bbox = ImageChops.difference(im, bg).getbbox()
    if bbox is None:
        return png_path.read_bytes()
    left, top, right, bottom = bbox
    box = (max(0, left - TRIM_PAD), max(0, top - TRIM_PAD),
           min(im.width, right + TRIM_PAD), min(im.height, bottom + TRIM_PAD))
    if box == (0, 0, im.width, im.height):
        return png_path.read_bytes()   # nothing to trim: keep the bytes as they are
    import io
    buf = io.BytesIO()
    im.crop(box).save(buf, format="PNG")
    return buf.getvalue()


def _check_pair(xml: str, shot: Path) -> None:
    """Refuse a PNG that is not a render of this .drawio's canvas.

    The classic mistake is embedding an earlier iteration's screenshot under
    the final XML: the file then opens fine in draw.io but shows the stale
    picture. render.py output is the canvas at an integer scale, so anything
    else is the wrong file."""
    import re
    m = re.search(r'pageWidth="(\d+)"\s+pageHeight="(\d+)"', xml)
    if not m:
        print("note: no pageWidth in the .drawio; skipping the size check")
        return
    w, h = int(m.group(1)), int(m.group(2))
    png = shot.read_bytes()
    if not png.startswith(PNG_SIG):
        raise SystemExit("%s is not a PNG" % shot.name)
    pw, ph = struct.unpack(">II", next(chunks(png))[1][:8])
    for k in (1, 2, 3, 4):
        if abs(pw - w * k) <= 4 and abs(ph - h * k) <= 4:
            return
    raise SystemExit(
        "%s is %dx%d but the .drawio canvas is %dx%d - not the same diagram at any whole "
        "scale. Pass the render.py output for THIS .drawio (an earlier iteration's "
        "screenshot is the usual culprit); re-render if unsure." % (shot.name, pw, ph, w, h))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("args", nargs="+",
                    help="<diagram.drawio> <render.png> <out.drawio.png>, or with --verify: <file.drawio.png>")
    ap.add_argument("--verify", action="store_true", help="read the embedded diagram back and report it")
    ap.add_argument("--extract", action="store_true",
                    help="write the embedded diagram to <file.drawio>, or to stdout with no second argument")
    ap.add_argument("--trim", action="store_true",
                    help="crop a uniform border off the PNG first (for screenshots; render.py output needs none; needs Pillow)")
    ns = ap.parse_args()

    if ns.verify:
        p = Path(ns.args[0])
        if not p.exists():
            raise SystemExit("not found: %s" % p)
        xml = extract(p.read_bytes())
        if xml is None:
            print("NO diagram embedded in %s" % p.name)
            sys.exit(1)
        print("embedded diagram: %d chars, starts %r" % (len(xml), xml[:40]))
        print("OK" if xml.lstrip().startswith("<mxfile") else "WARNING: not an mxfile")
        return

    if ns.extract:
        p = Path(ns.args[0])
        if not p.exists():
            raise SystemExit("not found: %s" % p)
        try:
            xml = read_xml(p)
        except ValueError as e:
            raise SystemExit(str(e)) from None
        if len(ns.args) > 1:
            dest = Path(ns.args[1])
            dest.write_text(xml, encoding="utf-8", newline="\n")
            print("wrote %s (%d chars)" % (dest, len(xml)))
        else:
            sys.stdout.write(xml)
        return

    if len(ns.args) != 3:
        ap.error("need: <diagram.drawio> <render.png> <out.drawio.png>")
    drawio, shot, out = (Path(a) for a in ns.args)
    for p in (drawio, shot):
        if not p.exists():
            raise SystemExit("not found: %s" % p)
    xml = drawio.read_text(encoding="utf-8")
    _check_pair(xml, shot)
    png = trim(shot) if ns.trim else shot.read_bytes()
    result = embed(png, xml)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(result)
    back = extract(result)
    ok = back is not None and back.strip() == xml.strip()
    print("wrote %s (%d bytes), round-trip %s" % (out, len(result), "OK" if ok else "FAILED"))
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
