"""tools/gallery.py: every picture on docs/gallery.md has the form its request asks for.

    python -m pytest tests/test_gallery.py -q

Runs the tool's own loop with the browser left out: build.py is replaced by the generator it would run, under the
environment the tool gave it, so what is judged is the diagram that would have been rendered.
"""
from __future__ import annotations

import subprocess
import sys

import pytest
from PIL import Image

from test_plugin import EVALS, EXAMPLES, ROOT, SKILL

import check_case  # noqa: E402  (test_plugin put tests/ on sys.path)

sys.path.insert(0, str(ROOT / "tools"))
import gallery  # noqa: E402

CASES = {e["example"]: e for e in EVALS["evals"] if e.get("example")}


def _asks(query: str) -> bool:
    """Read from the request itself, not from the `plain` assertion the tool goes by."""
    return "タイトル" in query and "説明パネル" in query


@pytest.mark.parametrize("callers", ["0", "1"])
def test_each_picture_has_the_form_its_request_asks_for(callers, tmp_path, monkeypatch):
    # Whatever the caller has set (test_plugin sets 0 for this whole process) must not decide for the tool.
    monkeypatch.setenv("AWSDIAGRAM_PLAIN", callers)
    built, stored, real_run = {}, {}, subprocess.run

    def build(cmd, **kw):
        work = gallery.Path(cmd[-1])
        drawio = work.with_suffix(".drawio")
        r = real_run([sys.executable, str(SKILL / "examples" / work.name), str(drawio)], **kw)
        assert r.returncode == 0, r.stdout + r.stderr
        built[work.name] = {want: check_case.check({"plain": want}, *check_case.load(drawio), drawio, None)[0]
                            for want in (True, False)}
        Image.new("RGB", (5000, 10), "white").save(work.with_name(work.stem + ".drawio.png"))
        return r

    monkeypatch.setattr(gallery.subprocess, "run", build)
    monkeypatch.setattr(gallery, "ROOT", tmp_path)
    monkeypatch.setattr(gallery, "OUT", tmp_path)
    for case, png in gallery.examples():
        with Image.open(png) as im:
            stored[case["example"]] = im.width

    asked = {name: _asks(CASES[name]["query"]) for name in (p.name for p in EXAMPLES)}
    assert set(asked.values()) == {True, False}, "the examples no longer cover both forms"
    assert built == {name: {True: not steps, False: steps} for name, steps in asked.items()}
    # the panel's text is only readable at the canvas's own size, half the render
    assert stored == {name: 2500 if steps else gallery.WIDTH for name, steps in asked.items()}


def test_the_palette_keeps_the_icon_colours_apart(tmp_path):
    """The orange of compute and the red of security are small areas in a picture full of other shades."""
    colours = [(0xED, 0x71, 0x00), (0xDD, 0x34, 0x4C), (0x8C, 0x4F, 0xFF), (0xC9, 0x25, 0xD1)]
    im = Image.new("RGB", (2048, 1024), "white")
    # pale, like the fills and the soft edges of text: a strong shade beside an icon colour would share its entry
    shades = Image.merge("RGB", [Image.linear_gradient("L").rotate(r).resize((2048, 512)) for r in (0, 90, 180)])
    im.paste(Image.blend(shades, Image.new("RGB", shades.size, "white"), 0.7), (0, 0))
    for i, c in enumerate(colours):
        im.paste(c, (100 * i, 700, 100 * i + 40, 740))
    im.save(tmp_path / "render.png")
    gallery.shrink(tmp_path / "render.png", tmp_path / "small.png", steps=True)
    with Image.open(tmp_path / "small.png") as small:
        got = [small.convert("RGB").getpixel((50 * i + 10, 360)) for i in range(len(colours))]
    assert all(max(abs(a - b) for a, b in zip(g, c)) <= 8 for g, c in zip(got, colours)), got
