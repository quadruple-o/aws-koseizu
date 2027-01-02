"""Build a diagram from its generator: <name>.py -> <name>.drawio.png, and nothing else.

    python scripts/build.py orders-api.py                    # writes orders-api.drawio.png beside it
    python scripts/build.py orders-api.py -o out/api.drawio.png
    python scripts/build.py orders-api.py --lint-only        # generate and lint, skip Chrome
    python scripts/build.py --check                          # is this machine ready? Pillow, a browser, the viewer

One command for what used to be four: it runs the generator into a temporary
.drawio, lints it, renders it with headless Chrome and packs the XML back into
the PNG. The .drawio never reaches the working tree.

That is the point. A `.drawio.png` is a normal PNG *and* the whole diagram -
draw.io reopens it as an editable file, `render.py` and `lint.py` read it back,
and `drawio_png.py --extract` hands over the XML - so an extra `.drawio` beside
it is a second copy of the same thing that can silently go stale. Ship the
generator and the `.drawio.png`.

The generator runs with THIS skill's builder already imported, so it needs no
`sys.path` line of its own. A line that points at another copy of the builder
(a versioned plugin path from an older release) or at a directory that is
gone, and a copy of awsdiagram.py beside the generator, change nothing; a
NOTE names what to delete.

Exit code 1 if lint reports an E (nothing is rendered then) or the build fails.
A W does not stop the build; the last lines say what to do about it: fix it, or - when the request itself asks
for what the house style does not draw - declare it with d.asked() (awsdiagram.py), which turns it into an I.
"""

from __future__ import annotations

import argparse
import io
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from drawio_png import embed, extract  # noqa: E402
from lint import ASKABLE, ASKED_FOR, declared, lint  # noqa: E402


def out_path(generator: Path, out: str | None) -> Path:
    if out:
        p = Path(out)
        if not p.name.endswith(".drawio.png"):
            raise SystemExit("output must end in .drawio.png, got %s" % p.name)
        return p
    return generator.with_name(generator.stem + ".drawio.png")


# Runs the generator the way `python <generator> <out.drawio>` would - same
# argv, the generator's directory on sys.path (unless -P / PYTHONSAFEPATH is in
# effect, as `python` itself does), __name__ == "__main__" - except that this
# skill's awsdiagram and lint (which d.asked() reads) are imported first, from this directory and nowhere else.
# A copy of the builder beside the generator, or a sys.path line pointing at
# another copy (a versioned plugin cache path written by an older release) or
# at a directory that is gone, then cannot change what is built, and a NOTE
# says what to delete.
_RUN_GENERATOR = r"""
import os, runpy, sys
here, gen, out = sys.argv[1:4]
gen_dir = os.path.dirname(os.path.abspath(gen))
sys.path.insert(0, here)
import awsdiagram
if len(sys.path) > 1 and sys.path[1] == "":
    sys.path[1] = gen_dir          # where `python -c` put "", `python <gen>` puts its directory
import lint                        # after that line: lint puts its own directory on sys.path as well
real = lambda p: os.path.normcase(os.path.realpath(p))
mine = real(awsdiagram.__file__)
before = set(sys.path)
sys.argv = [gen, out]
name = os.path.basename(gen)


def note(msg):
    print(("NOTE: %s %s" % (name, msg)).encode("ascii", "replace").decode("ascii"))


try:
    runpy.run_path(gen, run_name="__main__")
finally:
    sibling = os.path.join(gen_dir, "awsdiagram.py")
    if os.path.isfile(sibling) and real(sibling) != mine:
        note("has a copy of awsdiagram.py beside it; it was built with this skill's builder (%s) "
             "instead. Delete the copy." % os.path.dirname(mine))
    for p in sys.path:
        if p in before or real(p or ".") == real(here):
            continue
        f = os.path.join(p or ".", "awsdiagram.py")
        if os.path.isfile(f) and real(f) != mine:
            note("puts %s on sys.path, a different copy of the builder; it was built with this skill's "
                 "builder (%s) instead. Delete that sys.path line." % (p, os.path.dirname(mine)))
        elif not os.path.isdir(p or "."):
            note("puts %s on sys.path, which does not exist (a plugin version that is gone?). "
                 "Delete that sys.path line." % p)
"""


def run_generator(generator: Path, drawio: Path) -> list[str]:
    """Returns the NOTE lines, for main() to print under the lint findings, where they are read."""
    r = subprocess.run([sys.executable, "-c", _RUN_GENERATOR, str(HERE), str(generator), str(drawio)],
                       capture_output=True, text=True, errors="replace")
    lines = (r.stdout or "").splitlines()
    notes = [x for x in lines if x.startswith("NOTE: ")] if r.returncode == 0 else []
    for text in ("\n".join(x for x in lines if x not in notes), r.stderr):
        if text and text.strip():
            print(text.rstrip())
    if r.returncode != 0:
        raise SystemExit("the generator failed (rc=%d)" % r.returncode)
    if not drawio.exists():
        raise SystemExit("%s ran but wrote no diagram - does it end with d.save()?" % generator.name)
    return notes


def report(drawio: Path) -> tuple[int, list[str]]:
    """Print the lint findings the way lint.py does. Returns the number of E and the check of every W."""
    fs = lint(drawio)
    rank = {"E": 0, "W": 1, "I": 2}
    fs.sort(key=lambda f: (rank[f[0]], f[1]))
    counts = [sum(1 for f in fs if f[0] == level) for level in "EWI"]
    print("== lint: %d findings (E=%d W=%d I=%d)" % (len(fs), *counts))
    for level, check, msg in fs:
        print("  %s %-24s %s" % (level, check, msg))
    if not counts[0]:
        used = {check for level, check, msg in fs if msg.startswith(ASKED_FOR)}
        for check in sorted(declared(drawio) - used):
            print('NOTE: d.asked("%s", ..) matches nothing in this drawing. Delete that line, or it hides the next '
                  'slip of that kind.' % check)
    return counts[0], [check for level, check, _ in fs if level == "W"]


HAND_OVER_FIRST = "図を描きました。 ／ 図を直しました。"
HAND_OVER_LAST = ("この図を直すときは、aws-koseizu:draw スキルをもう一度呼び、この `.drawio.png` のパスと直したい点を"
                  "渡してください（生成スクリプトを直接編集しない）。")


def hand_over_language(xml: str) -> None:
    """The last lines of a clean build, because they are the last thing read before the hand-over is written.
    With a W left they come just above NOT CLEAN: after three rebuilds such a diagram is handed over too.

    SKILL.md asks for the hand-over in the language of the request. After an hour of English tool output and
    English reference files, about one run in twelve answered a Japanese request in English all the same. The
    diagram's own prose is Japanese exactly when the request was (step 2), so the build can say which it is.
    The reminder alone was not enough for a short revision (one run in 31 still answered in English and left
    out the closing line), so the build also prints the hand-over's first and last sentence to write around.
    Those two lines are Japanese: stdout is switched to UTF-8 for them, whatever the console's code page is.
    """
    if re.search("[\u3040-\u30ff\u4e00-\u9fff]", xml):
        print("HAND-OVER LANGUAGE: the prose of this diagram is Japanese, so the request was Japanese. Write the "
              "WHOLE hand-over in JAPANESE, from its first sentence to its last line (SKILL.md step 7).")
        print("Its FIRST sentence and its LAST line are these two, copied as they are (a revision says "
              "\"naoshimashita\" in the first: the second form below):")
        try:
            sys.stdout.flush()
            sys.stdout.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
        print("    " + HAND_OVER_FIRST)
        print("    " + HAND_OVER_LAST)
    else:
        print("HAND-OVER LANGUAGE: write the hand-over in the language the REQUEST was written in, which is not "
              "necessarily this diagram's (SKILL.md step 7).")


def hand_over_notes(generator: Path) -> None:
    """Print back the generator's `# HAND-OVER:` comment block, the lines the page does not show and the
    hand-over must carry (the members of each group of an overview, what was left out). They are written
    into the generator when the inventory is read, an hour before the hand-over is; this puts them in front
    of the writer again, and a later revision of the diagram still has them."""
    try:
        lines = generator.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    block: list[str] = []
    inside = comment = False
    for line in lines:
        text = line.strip()
        if re.match(r"#?\s*HAND-OVER:", text):         # a comment block, or the same lines in the docstring
            inside, comment = True, text.startswith("#")
            text = text.split("HAND-OVER:", 1)[1]
        elif inside and (not text.startswith("#") if comment else not text or text.startswith(('"""', "'''"))):
            break
        closing = inside and not comment and text.rstrip().endswith(('"""', "'''"))
        text = text.rstrip()[:-3] if closing else text
        if inside and text.lstrip("# ").strip():
            block.append("    " + text.lstrip("#").strip())
        if closing:
            break
    if block:
        print("HAND-OVER NOTES from the generator's '# HAND-OVER:' block. The hand-over is YOUR FINAL ANSWER: whoever "
              "called you sees that text and nothing else. COPY every line below into that answer, all the names in it "
              "(names unchanged, the rest in the language of the request); \"the names are in the generator\" is not enough:")
        for b in block:
            print(b.encode("ascii", "backslashreplace").decode("ascii"))


def not_clean(warnings: list[str]) -> None:
    """The last word of a build that has W left: lint printed them above the render's own output, where they
    are easy to scroll past. It names the one other way out than fixing them: the user's own words."""
    if not warnings:
        return
    print("NOT CLEAN: lint reported %d W (listed above). Fix each one in the generator and rebuild." % len(warnings))
    style = sorted(set(warnings) & ASKABLE)
    if style:
        print("Only if the REQUEST itself asks for what a W complains about, or a diagram you revise had it before your "
              "change, keep the drawing and put this before d.save(), with the user's words (in a revision: that the "
              "existing diagram has it):")
        for check in style:
            print('    d.asked("%s", "<the words of the request>")' % check)


def check_env() -> int:
    """What a build needs, one line each; returns the number of things missing.
    Run it before writing a generator, so a missing Pillow or browser is found
    in seconds rather than at the first render."""
    missing = 0

    def line(ok: bool, what: str, detail: str) -> None:
        nonlocal missing
        missing += 0 if ok else 1
        print(("%-4s %-8s %s" % ("ok" if ok else "FAIL", what, detail)).encode("ascii", "replace").decode("ascii"))

    v = sys.version_info
    line(v >= (3, 11), "python", "%d.%d.%d%s" % (v[0], v[1], v[2], "" if v >= (3, 11) else " - 3.11 or newer is needed"))
    try:
        import PIL
        line(True, "pillow", PIL.__version__)
    except ImportError:
        line(False, "pillow", 'not installed: pip install -r "%s"' % (HERE / "requirements.txt"))
    import render
    try:
        line(True, "browser", render.find_chrome())
    except SystemExit as e:
        line(False, "browser", str(e))
    root = render.release_dir()
    cached = all((root / local).exists() and render.sha256_of(root / local) == want
                 for _rel, local, want in render.ASSETS)
    if cached:
        line(True, "viewer", "draw.io v%s cached in %s" % (render.DRAWIO_VERSION, root))
    else:
        # not a failure: the first render fetches it, and needs network for that
        print(("note viewer   draw.io v%s is not in %s yet; the first render downloads it (9 MB, needs network)"
               % (render.DRAWIO_VERSION, root)).encode("ascii", "replace").decode("ascii"))
    print("ready" if not missing else "NOT READY: %d missing" % missing)
    return missing


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("generator", nargs="?", help="the Python generator; it ends with d.save()")
    ap.add_argument("--check", action="store_true",
                    help="report whether Python, Pillow, a browser and the viewer cache are in place, and exit")
    ap.add_argument("-o", "--out", help="output .drawio.png (default: <generator stem>.drawio.png beside it)")
    ap.add_argument("--lint-only", action="store_true", help="generate and lint, without rendering")
    ap.add_argument("--dsf", type=int, default=2, help="device scale factor (default 2)")
    ap.add_argument("--no-cache", action="store_true", help="load the viewer from viewer.diagrams.net")
    ap.add_argument("--time-budget", type=int, help="virtual ms Chrome waits for the viewer to draw")
    ns = ap.parse_args()

    if ns.check:
        raise SystemExit(1 if check_env() else 0)
    if not ns.generator:
        ap.error("a generator script is required (or --check)")
    generator = Path(ns.generator).resolve()
    if not generator.exists():
        raise SystemExit("not found: %s" % generator)
    out = out_path(generator, ns.out)

    stale = out.exists()
    work = Path(tempfile.mkdtemp(prefix="awsdiagram-build-"))
    try:
        drawio = work / (generator.stem + ".drawio")
        notes = run_generator(generator, drawio)
        errors, warnings = report(drawio)
        for line in notes:
            print(line)
        if errors:
            raise SystemExit("lint reported an E: fix the generator before rendering")
        if ns.lint_only:
            not_clean(warnings)
            return
        from render import assets, canvas_size, render, TIME_BUDGET_MS
        xml = drawio.read_text(encoding="utf-8")
        w, h = canvas_size(xml)
        im, scale = render(drawio, ns.dsf, ns.time_budget or TIME_BUDGET_MS, assets(not ns.no_cache))
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(embed(buf.getvalue(), xml))
        back = extract(out.read_bytes())
        if back is None or back.strip() != xml.strip():
            raise SystemExit("the diagram did not survive the round-trip into %s" % out.name)
        print("wrote %s  %dx%d px  (canvas %dx%d, %sx)  diagram embedded, %d chars"
              % (out, im.width, im.height, w, h,
                 ("%g" % (ns.dsf * scale)).rstrip("."), len(xml)))
        hand_over_notes(generator)
        hand_over_language(xml)
        not_clean(warnings)
    except SystemExit:
        # A failed build leaves the previous artifact in place - which is right,
        # it is still a diagram - but say so, or it reads as the new one.
        if stale:
            print("note: %s is the PREVIOUS build; this one did not finish" % out.name)
        raise
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
