"""The pictures docs/gallery.md shows, made from the plugin's own output.

    python tools/gallery.py                                         # the shipped examples -> docs/gallery/

Nothing here is drawn by hand: an example's picture is its generator built
with scripts/build.py. Pictures are stored reduced, as plain PNGs without the
diagram inside, to keep the bytes down: the plugin is installed by cloning this
repository.

docs/gallery.md is written from skills/draw/evals/evals.json: each example
with the request that it answers, in the form the request asks for. The
examples ship as the picture alone (`plain=True`); where the case asserts
`"plain": false`, the picture is built with the title, the numbered badges and
the step panel. Run this before a release that changes how
the examples look (docs/versioning.md).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "draw"
OUT = ROOT / "docs" / "gallery"
PAGE = ROOT / "docs" / "gallery.md"
WIDTH = 1800                             # px; the renders are twice the canvas, about 4000 wide


def asks_for_steps(case: dict) -> bool:
    """Does the request ask for the title, the badges and the step panel? The case's `plain` assertion says so."""
    return any(a.get("plain") is False for a in case["assertions"])


def build_env(case: dict) -> dict[str, str]:
    """The builder's override of the example's own plain=True, set both ways so that the caller's never decides."""
    return dict(os.environ, AWSDIAGRAM_PLAIN="0" if asks_for_steps(case) else "1")


def shrink(src: Path, dest: Path, steps: bool = False) -> None:
    """WIDTH for the picture alone. With the step panel exactly half the render, which is the canvas at 1:1: the
    panel's 16 px text would be 10 px high at WIDTH. A palette then keeps the larger file at the size of the others.
    Octree, because Pillow's default (median cut) merged the orange of compute and the red of security into one."""
    with Image.open(src) as im:
        im = im.convert("RGB")
        if steps:
            im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
            im = im.quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        elif im.width > WIDTH:
            im = im.resize((WIDTH, round(im.height * WIDTH / im.width)), Image.LANCZOS)
        im.save(dest, optimize=True)


def examples() -> list[tuple[dict, Path]]:
    cases = {e["example"]: e for e in json.loads((SKILL / "evals" / "evals.json").read_text(encoding="utf-8"))["evals"]
             if e.get("example")}
    done = []
    with tempfile.TemporaryDirectory(prefix="awsdiagram-gallery-") as tmp:
        for gen in sorted((SKILL / "examples").glob("*.py")):
            case = cases[gen.name]
            work = Path(tmp) / gen.name
            shutil.copy(gen, work)
            r = subprocess.run([sys.executable, str(SKILL / "scripts" / "build.py"), str(work)], capture_output=True,
                               text=True, encoding="utf-8", errors="replace", cwd=SKILL / "examples",
                               env=build_env(case))
            png = work.with_name(gen.stem + ".drawio.png")
            if r.returncode != 0 or not png.exists():
                raise SystemExit("could not build %s:\n%s" % (gen.name, (r.stdout + r.stderr)[-600:]))
            dest = OUT / (gen.stem + ".png")
            shrink(png, dest, asks_for_steps(case))
            done.append((case, dest))
            print("wrote", dest.relative_to(ROOT).as_posix())
    return done


def page(done: list[tuple[dict, Path]]) -> None:
    lines = ["# 作例", "",
             "同梱の例（`skills/draw/examples/`）の図です。それぞれ、上の依頼文に対する答えとして描いたもので、",
             "生成スクリプトから `python tools/gallery.py` で作り直しています。画像は縮めてあります。",
             "編集できる `.drawio.png` は、例のスクリプトを `skills/draw/scripts/build.py` に渡すと得られます。",
             "スクリプトの既定は図だけ（`plain=True`）なので、タイトルと説明パネルも付けるときは `plain=False` に変えてから渡します。", "",
             "2 リージョンの EC サイトを 1 枚に作り込んだ例は [showcase/global_commerce.drawio.png](showcase/global_commerce.drawio.png)",
             "（生成スクリプトは [showcase/global_commerce.py](showcase/global_commerce.py)）にあります。", ""]
    for case, png in done:
        lines += ["## %s" % case["category"], "", "> " + case["query"], "",
                  "![%s](gallery/%s)" % (case["category"], png.name), "",
                  "生成スクリプト: [`%s`](../skills/draw/examples/%s)" % (case["example"], case["example"]), ""]
    PAGE.write_bytes("\n".join(lines).encode("utf-8"))
    print("wrote", PAGE.relative_to(ROOT).as_posix())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ns = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    page(examples())
    return 0


if __name__ == "__main__":
    sys.exit(main())
