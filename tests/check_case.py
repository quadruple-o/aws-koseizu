"""Structural assertions for a generated diagram, driven by evals.json.

    python tests/check_case.py <case-id> <diagram.drawio.png> [--dir <output dir>] [--evals <path>]
    python tests/check_case.py --list                      # case ids and their categories
    python tests/check_case.py --assert '<json list>' <diagram.drawio.png>   # ad-hoc assertions

Takes the .drawio.png build.py ships (the diagram is inside it) or a plain
.drawio, and reads the uncompressed XML (absolute geometry, every
cell a child of layer 1) and checks the `assertions` list of the named case.
One line per assertion, exit code 1 if any fails. Everything here is decidable
from the XML alone; what needs eyes is in tests/review-checklist.md.

Assertion vocabulary (each is a JSON object; keys not listed are ignored):

  {"lint": "clean", "asked": ["<check>", ...]}        lint.py reports no E and no W, and the diagram declares no
                                                      check as asked for (`d.asked()`) beyond the ones listed:
                                                      a W may be waived by the request, not by the agent
  {"count": "<stencil>", "form": "service|icon|group|any", "min": N, "max": M}
                                                      cells drawn with that aws4 stencil. "matches": only
                                                      those whose label matches; "times": true counts an icon
                                                      labelled ×5 as 5; "in": [{"of": "<group stencil or
                                                      stage>", "matches": "<regex>"}, ...] counts inside one box
                                                      of each kind, and the bounds hold for every combination:
                                                      the Pods of Deployment api on each node
  {"count_box": "az|multi_az|stage|tile|callout", "min": N, "max": M}
                                                      builder boxes with no group icon
  {"label_of": "<stencil>", "form": "...", "matches": "<regex>", "min": N, "max": M}
                                                      cells of that stencil (or builder boxes: "stage")
                                                      whose whole label matches, the zones included; without
                                                      min / max every one of them does (and there is one)
  {"crosses": "<group stencil or stage>", "matches": "<regex>", "of": "<group stencil>", "min": N}
                                                      every such box whose label matches crosses at least N of
                                                      the other boxes, neither lying inside the other: a
                                                      Deployment or an ECS service over the nodes it runs on
  {"inside": "<stencil>", "of": "<group stencil or az|stage|tile>"}
                                                      every glyph of that stencil lies inside
                                                      at least one such box ("of" may be a list)
  {"outside": "<stencil>", "of": "<group stencil or az|stage|tile>"}
                                                      no glyph of that stencil lies inside one
  {"outside_text": "<regex>", "of": "<group stencil or az|stage|tile>"}
  {"inside_text": "<regex>", "of": "<group stencil or az|stage|tile>"}
                                                      the same, picked by the FIRST label line of a service /
                                                      icon (its name, not its italic role): for something no
                                                      stencil names, such as a 「社内 API」 that has to stand
                                                      outside the AWS Cloud box. At least one icon must match
  {"edge": {"from": "<stencil>|*", "to": "<stencil>|*", "dashed": true|false,
            "label_matches": "<regex>", "undirected": true}, "min": N, "max": M}
                                                      edges between cells of those stencils, or of a
                                                      builder box (`"to": "stage"`: the one arrow
                                                      into the VPC-endpoint group). A frame is
                                                      named by its corner glyph (`"ecs_service"`,
                                                      `"eks"`); a multi_az box, for a request that
                                                      asks for one, stands for the one icon in it;
                                                      `undirected` matches either direction
                                                      an end may be a list: any of these stencils;
                                                      `from_matches` / `to_matches`: a regex on the label
                                                      of the icon or box at that end (which Deployment)
  {"labels_english": true}                            first label line of every service / resource
                                                      icon has no CJK (generic actors exempt)
  {"plain": true|false}                               the picture alone (no title, step panel or badge), which
                                                      is the default, or with all of them
  {"prose": "ja"|"en"}                                title and step texts are Japanese / English; on a plain
                                                      diagram the hand-over is judged instead
  {"steps": {"min": N, "max": M}}                     number of numbered steps in the panel (holds on a plain
                                                      diagram, which has none)
  {"no_branding": true}                               no AWS wordmark, copyright line or logo icon
  {"no_text_matching": "<regex>"}                     no cell text matches (account IDs, ARNs)
  {"text_matching": "<regex>", "min": N}              at least N cell texts match
  {"role_italic": "<stencil>", "min": N}              at least N cells of that stencil carry an
                                                      italic role sub-label
  {"files": ["*.py", "*.drawio.png", ...]}            each glob matches a file in --dir
  {"drawio_png": "verify"}                            <stem>.drawio.png exists beside the input
                                                      (or in --dir) and embeds the same XML
  {"page": {"min_w": .., "max_w": .., "min_h": .., "max_h": ..}}   canvas size bounds
  {"no_files": ["*.drawio", ...]}                     no file in --dir matches a glob, nor (with a run
                                                      context) any file the agent left in its working directory
  {"generator_matching": "<regex>", "min": N}         the generator beside the diagram (<stem>.py in --dir)
  {"no_generator_matching": "<regex>"}                has / has not a line matching: a `sys.path` line
                                                      that pins the plugin's path, say

What only a run knows (tools/run_evals.py writes it to context.json; pass it with
--context, or leave it where --dir or one of its parents holds it):

  {"answer_matching": "<regex>"}                      the answer the user got back matches
  {"no_answer_matching": "<regex>"}                   (DOTALL, so a pattern may span lines)
  {"handover_matching": "<regex>"}                    the same for the hand-over the skill's subagent
  {"no_handover_matching": "<regex>"}                 returned to the conversation, before it was retold
  {"shipped_at": "."}                                 directory of the diagram, relative to the directory
                                                      the agent was started in ("." = right there)

A case with `"expect": "no_diagram"` asks for something the skill must not draw
(nothing says what to draw or which file to revise). Give `-` as the diagram: only
the run-context assertions can hold, every other one fails.
"""
from __future__ import annotations

import argparse
import fnmatch
import html
import itertools
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SKILL = ROOT / "skills" / "draw"
sys.path.insert(0, str(SKILL / "scripts"))
from awsdiagram import MULTI_AZ_DASH  # noqa: E402
from drawio_png import read_xml  # noqa: E402
sys.stdout.reconfigure(errors="replace")

EVALS = SKILL / "evals" / "evals.json"

_CJK = re.compile(r"[぀-ヿ㐀-䶿一-鿿！-｠]")
_TAG = re.compile(r"<[^>]+>")
# The wordmark, the copyright line and the disclaimers that stand in for them: kept where lint.py
# reports them as W `aws-publication` and `branding` (reference/style.md -> "Branding").
from lint import AWS_PUBLICATION, BRANDING as _BRANDING, declared as _asked  # noqa: E402
# Generic actors: their label is a role in the prose language by design (icons.md).
_ACTORS = {"user", "users", "illustration_user", "illustration_users", "client", "mobile_client",
           "office_building", "traditional_server",
           "internet", "internet_alt1", "internet_alt2", "corporate_data_center", "server",
           "servers", "generic_database", "disk", "tape_storage", "documents", "document",
           "source_code", "git_repository", "sdk", "toolkit", "camera", "chat", "email",
           "forums", "globe", "magnifying_glass", "programming_language", "question", "saml_token",
           "ssl_padlock", "tape_storage", "cd", "email_2", "folder", "folders", "gear", "shield",
           "shield_2", "toolkit", "git_repository", "sdk", "office_building", "database",
           "generic_application", "multimedia", "mobile_client", "external_sdk", "external_toolkit",
           "on_premises", "on_premises_2", "browser_client", "external_sdk_2", "sample_code", "script"}


# ------------------------------------------------------------------ model
class Cell:
    __slots__ = ("id", "kind", "stencil", "value", "box", "style", "src", "tgt", "dashed", "parent")

    def __init__(self, **kw):
        for k in self.__slots__:
            setattr(self, k, kw.get(k))

    def inside(self, other: "Cell", margin: float = 0.5) -> bool:
        if not self.box or not other.box:
            return False
        ax0, ay0, ax1, ay1 = self.box
        bx0, by0, bx1, by1 = other.box
        return ax0 >= bx0 - margin and ay0 >= by0 - margin and ax1 <= bx1 + margin and ay1 <= by1 + margin


def _style(s: str) -> dict:
    out = {}
    for part in s.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k] = v
    return out


def _plain(value: str) -> str:
    """Cell value with HTML tags removed and entities decoded."""
    return html.unescape(_TAG.sub(" ", html.unescape(value or "")))


def _first_line(value: str) -> str:
    v = html.unescape(value or "")
    v = re.split(r"<div|<br", v, maxsplit=1)[0]
    return html.unescape(_TAG.sub("", v)).strip()


def load(path: Path) -> tuple[list[Cell], tuple[float, float]]:
    root = ET.fromstring(read_xml(path))
    model = root.find(".//mxGraphModel")
    if model is None:
        raise SystemExit("%s: no mxGraphModel (compressed or not a draw.io file)" % path)
    page = (float(model.get("pageWidth", 0)), float(model.get("pageHeight", 0)))
    cells: list[Cell] = []
    for c in root.iter("mxCell"):
        cid = c.get("id")
        if cid in ("0", "1"):
            continue
        st = _style(c.get("style", "") or "")
        g = c.find("mxGeometry")
        if c.get("edge") == "1":
            cells.append(Cell(id=cid, kind="edge", src=c.get("source"), tgt=c.get("target"),
                              dashed=st.get("dashed") == "1", style=st, value=""))
            continue
        if g is not None and g.get("relative") == "1":
            cells.append(Cell(id=cid, kind="edgelabel", parent=c.get("parent"), value=c.get("value", ""), style=st))
            continue
        box = None
        if g is not None:
            x, y = float(g.get("x", 0)), float(g.get("y", 0))
            box = (x, y, x + float(g.get("width", 0)), y + float(g.get("height", 0)))
        shape = st.get("shape", "")
        kind, stencil = "other", None
        if shape == "mxgraph.aws4.resourceIcon":
            kind, stencil = "service", st.get("resIcon", "").replace("mxgraph.aws4.", "")
        elif shape == "mxgraph.aws4.group":
            kind, stencil = "group", st.get("grIcon", "").replace("mxgraph.aws4.", "")
        elif shape.startswith("mxgraph.aws4."):
            kind, stencil = "icon", shape.replace("mxgraph.aws4.", "")
        elif shape == "ellipse" or st.get("ellipse") is not None or (c.get("style", "") or "").startswith("ellipse"):
            kind = "badge"
        elif (c.get("style", "") or "").startswith("text;"):
            kind = "text"
        elif st.get("container") == "0" and st.get("whiteSpace") == "wrap":
            # builder boxes without a group icon: az / stage / tile
            stroke, fill, align = st.get("strokeColor", ""), st.get("fillColor", "none"), st.get("align", "")
            if st.get("rounded") == "1":
                kind = "callout"          # the rounded annotation box, not a boundary
            elif fill not in ("none", "", None) and "light-dark" in stroke:
                kind = "tile"
            elif stroke == "#7D8998" and align == "center":
                kind = "multi_az" if st.get("dashPattern") == MULTI_AZ_DASH else "stage"
            elif stroke == "#00A4A6" and align == "center":
                kind = "az"
            else:
                kind = "box"
        cells.append(Cell(id=cid, kind=kind, stencil=stencil, value=c.get("value", "") or "", box=box, style=st))
    return cells, page


# ------------------------------------------------------------------ helpers
def _match_stencil(cell: Cell, name: str, form: str = "any") -> bool:
    if cell.kind not in ("service", "icon", "group"):
        return False
    if form != "any" and cell.kind != form:
        return False
    return name == "*" or cell.stencil == name


def _match_end(cell: Cell, name: str, cells: list[Cell] = (), box: bool = False) -> bool:
    """One end of an edge: a stencil (an icon's, or the corner glyph of a frame),
    or a builder box named by its kind. A redundancy box (multi_az, drawn when
    the request asks for one) holds exactly one icon and says only that it runs
    in every zone, so an edge that ends on the box ends on that icon too."""
    if isinstance(name, list):
        return any(_match_end(cell, n, cells, box) for n in name)
    if cell.kind in _BOX_KINDS:
        if name in ("*", cell.kind):
            return True
        if cell.kind == "multi_az":
            held = [c for c in cells if c.kind in ("service", "icon") and c.inside(cell)]
            return len(held) == 1 and _match_stencil(held[0], name)
        if box and cell.kind == "stage":
            # `box`: one line to a stage box stands for each icon in it (the endpoint group, a box of the
            # things associated with a distribution)
            return any(c.kind in ("service", "icon") and c.inside(cell) and _match_stencil(c, name) for c in cells)
        return False
    return _match_stencil(cell, name)


def _ends_match(spec: dict, src: Cell, tgt: Cell) -> bool:
    return all(re.search(spec[k], _plain(c.value)) for k, c in (("from_matches", src), ("to_matches", tgt)) if k in spec)


_BOX_KINDS = ("az", "multi_az", "stage", "tile", "callout")


def _containers(cells: list[Cell], of) -> list[Cell]:
    names = [of] if isinstance(of, str) else list(of)
    out = []
    for c in cells:
        if c.kind in ("az", "multi_az", "stage", "tile") and c.kind in names:
            out.append(c)
        elif c.kind == "group" and c.stencil in names:
            out.append(c)
    return out


def _stem(drawio: Path) -> str:
    name = drawio.name
    for suffix in (".drawio.png", ".drawio"):
        if name.endswith(suffix):
            return name[:-len(suffix)]
    return name


def _generator(drawio: Path, out_dir: Path | None) -> Path | None:
    """<stem>.py beside the diagram or in --dir; failing that, the only .py there."""
    for d in [drawio.parent] + ([out_dir] if out_dir is not None else []):
        if (d / (_stem(drawio) + ".py")).is_file():
            return d / (_stem(drawio) + ".py")
    for d in [out_dir, drawio.parent]:
        only = sorted(d.glob("*.py")) if d is not None else []
        if len(only) == 1:
            return only[0]
    return None


def _bounds(n, lo_key="min", hi_key="max", default_min=1):
    lo = n.get(lo_key, default_min)
    hi = n.get(hi_key)
    return lo, hi


def _in_bounds(v, lo, hi) -> bool:
    return v >= lo and (hi is None or v <= hi)


# ------------------------------------------------------------------ checks
RUN_CONTEXT = ("answer_matching", "no_answer_matching", "handover_matching", "no_handover_matching", "shipped_at")
CONTEXT_NAME = "context.json"


def find_context(start: Path | None) -> Path | None:
    """context.json in `start` or one of its parents (a revision ships into tests/out/revise/ below the
    case directory, so the file is not always beside the diagram)."""
    if start is None:
        return None
    here = start.resolve()
    for d in [here, *here.parents][:6]:
        if (d / CONTEXT_NAME).is_file():
            return d / CONTEXT_NAME
    return None


def _is_plain(cells: list) -> bool:
    """The builder's plain=True: no title, no step panel, no badge."""
    return not any((c.id in ("title", "panel")) or c.kind == "badge" or re.fullmatch(r"pt\d+", c.id or "")
                   for c in cells)


def _check_context(a: dict, ctx: dict | None) -> tuple[bool, str]:
    key = next(k for k in RUN_CONTEXT if k in a)
    if ctx is None:
        return False, "%s: needs the run context (--context, written by tools/run_evals.py)" % key
    if key == "shipped_at":
        shipped = ctx.get("shipped")
        if not shipped:
            return False, "shipped_at %s: the run shipped no diagram" % a[key]
        where = Path(shipped).parent.as_posix()
        return where == Path(a[key]).as_posix(), "shipped_at %s (the diagram is in %s)" % (a[key], where)
    field = "answer" if "answer" in key else "handover"
    text = ctx.get(field) or ""
    if field == "handover" and not text:
        return False, "%s /%s/: the run recorded no hand-over (the skill was not called)" % (key, a[key])
    hit = re.search(a[key], text, re.S) is not None
    want = not key.startswith("no_")
    return hit == want, "%s /%s/" % (key, a[key])


def check(a: dict, cells: list[Cell], page, drawio: Path | None, out_dir: Path | None,
          ctx: dict | None = None) -> tuple[bool, str]:
    by_id = {c.id: c for c in cells}

    if any(k in a for k in RUN_CONTEXT):
        return _check_context(a, ctx)
    if "no_files" in a:
        if out_dir is None and ctx is None:
            return False, "no_files: pass --dir with the directory the run shipped into"
        names = ({p.name for p in out_dir.iterdir()} if out_dir is not None else set()) \
            | {Path(f).name for f in (ctx or {}).get("cwd_files", [])}
        found = sorted(n for n in names if any(fnmatch.fnmatch(n, g) for g in a["no_files"]))
        return not found, "no_files %s" % a["no_files"] + ("" if not found else ": found " + ", ".join(found[:6]))

    if drawio is None:
        return False, "no diagram to check %s against" % json.dumps(a, ensure_ascii=False)

    if "generator_matching" in a or "no_generator_matching" in a:
        want = "generator_matching" in a
        pattern = a["generator_matching" if want else "no_generator_matching"]
        word = "generator_matching" if want else "no_generator_matching"
        gen = _generator(drawio, out_dir)
        if gen is None:
            return False, "%s /%s/: no generator beside %s" % (word, pattern, drawio.name)
        rx = re.compile(pattern)
        hits = [ln.strip() for ln in gen.read_text(encoding="utf-8", errors="replace").splitlines() if rx.search(ln)]
        if want:
            lo, hi = _bounds(a)
            return _in_bounds(len(hits), lo, hi), "%s /%s/ = %d line(s) in %s (min %s)" % (word, pattern, len(hits), gen.name, lo)
        return not hits, "%s /%s/ in %s" % (word, pattern, gen.name) + ("" if not hits else ": " + hits[0][:120])

    if "lint" in a:
        import lint as lintmod  # from skills/draw/scripts
        fs = lintmod.lint(drawio)
        e = sum(1 for f in fs if f[0] == "E")
        w = sum(1 for f in fs if f[0] == "W")
        i = sum(1 for f in fs if f[0] == "I")
        detail = "; ".join("%s %s %s" % f for f in fs if f[0] in "EW")[:400]
        silenced = sorted(_asked(drawio) - set(a.get("asked", [])))
        if silenced:
            detail = "; ".join(filter(None, [detail, "declared as asked for, but the request does not: "
                                             + ", ".join(silenced)]))
        ok = e == 0 and w == 0 and not silenced
        return ok, "lint clean (E=%d W=%d I=%d)%s" % (e, w, i, "" if ok else ": " + detail)

    if "count" in a:
        form = a.get("form", "any")
        rx = re.compile(a.get("matches", ""), re.S)
        found = [c for c in cells if _match_stencil(c, a["count"], form) and rx.search(_plain(c.value))]

        def total(some) -> int:
            times = [re.search(r"×\s*(\d+)", _plain(c.value)) if a.get("times") else None for c in some]
            return sum(int(t.group(1)) if t else 1 for t in times)
        lo, hi = _bounds(a)
        want = "(min %s%s)" % (lo, "" if hi is None else ", max %s" % hi)
        what = "count %s (%s)%s" % (a["count"], form, " /%s/" % a["matches"] if "matches" in a else "")
        if "in" not in a:
            n = total(found)
            return _in_bounds(n, lo, hi), "%s = %d %s" % (what, n, want)
        kinds = [[b for b in _containers(cells, k["of"]) if re.search(k.get("matches", ""), _plain(b.value), re.S)]
                 for k in a["in"]]
        what += " in " + " and ".join("%s /%s/" % (k["of"], k.get("matches", "")) for k in a["in"])
        if not all(kinds):
            return False, what + ": no such box"
        ns = [total(c for c in found if all(c.inside(b) for b in boxes)) for boxes in itertools.product(*kinds)]
        return all(_in_bounds(n, lo, hi) for n in ns), "%s = %s %s" % (what, ", ".join(map(str, ns)), want)

    if "label_of" in a:
        rx = re.compile(a["matches"], re.S)
        subjects = [c for c in cells if _match_stencil(c, a["label_of"], a.get("form", "any"))
                    or c.kind in _BOX_KINDS and c.kind == a["label_of"]]
        bad = [c.id for c in subjects if not rx.search(_plain(c.value))]
        what = "label_of %s /%s/" % (a["label_of"], a["matches"])
        if "min" in a or "max" in a:
            lo, hi = _bounds(a)
            n = len(subjects) - len(bad)
            return _in_bounds(n, lo, hi), "%s = %d (min %s%s)" % (what, n, lo, "" if hi is None else ", max %s" % hi)
        if not subjects:
            return False, what + ": no cell uses that stencil"
        return not bad, what + (" (%d)" % len(subjects) if not bad else ": not on " + ", ".join(bad))

    if "count_box" in a:
        n = sum(1 for c in cells if c.kind == a["count_box"])
        lo, hi = _bounds(a)
        return _in_bounds(n, lo, hi), "count_box %s = %d (min %s%s)" % (
            a["count_box"], n, lo, "" if hi is None else ", max %s" % hi)

    if "crosses" in a:
        rx = re.compile(a.get("matches", ""))
        subjects = [c for c in _containers(cells, a["crosses"]) if rx.search(_plain(c.value))]
        others = _containers(cells, a["of"])

        def crossed(c: Cell) -> int:
            x0, y0, x1, y1 = c.box
            return sum(1 for o in others if o is not c and min(x1, o.box[2]) > max(x0, o.box[0])
                       and min(y1, o.box[3]) > max(y0, o.box[1]) and not c.inside(o) and not o.inside(c))
        what = "crosses %s%s of %s" % (a["crosses"], " /%s/" % rx.pattern if rx.pattern else "", a["of"])
        if not subjects:
            return False, "%s: no such box" % what
        few = ["%s (%d)" % (c.id, crossed(c)) for c in subjects if crossed(c) < a.get("min", 1)]
        return not few, "%s: %s" % (what, "%s cross(es) fewer than %d" % (", ".join(few), a.get("min", 1)) if few
                                    else "%d box%s, each over at least %d" % (len(subjects), "" if len(subjects) == 1
                                                                             else "es", a.get("min", 1)))

    if "inside" in a or "outside" in a:
        want_inside = "inside" in a
        name = a["inside" if want_inside else "outside"]
        form = a.get("form", "any")
        subjects = [c for c in cells if _match_stencil(c, name, form)]
        boxes = _containers(cells, a["of"])
        if not subjects:
            return False, "%s %s of %s: no cell uses that stencil" % ("inside" if want_inside else "outside", name, a["of"])
        bad = []
        for s in subjects:
            hit = any(s.inside(b) for b in boxes)
            if hit != want_inside:
                bad.append(s.id)
        word = "inside" if want_inside else "outside"
        if bad:
            return False, "%s %s of %s: %s %s" % (word, name, a["of"], ", ".join(bad),
                                                  "lie(s) outside" if want_inside else "lie(s) inside")
        return True, "%s %s of %s (%d cell%s)" % (word, name, a["of"], len(subjects), "" if len(subjects) == 1 else "s")

    if "inside_text" in a or "outside_text" in a:
        want_inside = "inside_text" in a
        rx = re.compile(a["inside_text" if want_inside else "outside_text"])
        subjects = [c for c in cells if c.kind in ("service", "icon") and rx.search(_first_line(c.value))]
        word = "inside" if want_inside else "outside"
        if not subjects:
            return False, "%s_text /%s/ of %s: no icon has such a label" % (word, rx.pattern, a["of"])
        boxes = _containers(cells, a["of"])
        bad = [s.id for s in subjects if any(s.inside(b) for b in boxes) != want_inside]
        if bad:
            return False, "%s_text /%s/ of %s: %s lie(s) %s" % (word, rx.pattern, a["of"], ", ".join(bad),
                                                               "outside" if want_inside else "inside")
        return True, "%s_text /%s/ of %s (%d icon%s)" % (word, rx.pattern, a["of"], len(subjects),
                                                        "" if len(subjects) == 1 else "s")

    if "edge" in a:
        spec = a["edge"]
        labels = {}
        for c in cells:
            if c.kind == "edgelabel":
                labels.setdefault(c.parent, []).append(_plain(c.value))
        n = 0
        for c in cells:
            if c.kind != "edge":
                continue
            s, t = by_id.get(c.src), by_id.get(c.tgt)
            if s is None or t is None:
                continue
            box = bool(spec.get("box"))
            ok_fwd = (_match_end(s, spec.get("from", "*"), cells, box)
                      and _match_end(t, spec.get("to", "*"), cells, box) and _ends_match(spec, s, t))
            # `undirected`: which end the arrowhead is on is a judgement call for
            # some relations (an image PULL may be drawn either way), so the
            # assertion is about the line existing, not about its direction.
            ok_rev = (spec.get("undirected")
                      and _match_end(t, spec.get("from", "*"), cells, box)
                      and _match_end(s, spec.get("to", "*"), cells, box) and _ends_match(spec, t, s))
            if not (ok_fwd or ok_rev):
                continue
            if "dashed" in spec and bool(spec["dashed"]) != bool(c.dashed):
                continue
            if "label_matches" in spec:
                if not any(re.search(spec["label_matches"], l) for l in labels.get(c.id, [])):
                    continue
            n += 1
        lo, hi = _bounds(a)
        ends = ["%s%s" % (spec.get(k, "*"), " /%s/" % spec[k + "_matches"] if k + "_matches" in spec else "")
                for k in ("from", "to")]
        desc = "%s %s %s%s%s" % (ends[0], "--" if spec.get("undirected") else "->", ends[1],
                                 "" if "dashed" not in spec else (" dashed" if spec["dashed"] else " solid"),
                                 "" if "label_matches" not in spec else " /%s/" % spec["label_matches"])
        return _in_bounds(n, lo, hi), "edge %s = %d (min %s%s)" % (desc, n, lo, "" if hi is None else ", max %s" % hi)

    if "labels_english" in a:
        bad = []
        for c in cells:
            if c.kind not in ("service", "icon") or c.stencil in _ACTORS or c.stencil.startswith("illustration_"):
                continue
            if (c.stencil or "").startswith(("iot_thing_", "sensor")):
                continue   # devices and sensors are actors too (icons.md): labelled in the prose language
            if c.kind == "icon" and "232F3E" in str((c.style or {}).get("fillColor", "")).upper():
                continue   # line art in C.DARK is a generic thing, not an AWS resource (a factory, a device)
            first = _first_line(c.value)
            if _CJK.search(first):
                bad.append("%s=%r" % (c.id, first[:24]))
        return not bad, "labels_english" + ("" if not bad else ": " + ", ".join(bad[:6]))

    if "plain" in a:
        want = bool(a["plain"])
        return _is_plain(cells) == want, "plain %s (the picture alone: no title, step panel or badges)" % want

    if "prose" in a:
        title = by_id.get("title")
        steps = [c for c in cells if c.kind == "text" and re.fullmatch(r"pt\d+", c.id or "")]
        texts = ([title] if title else []) + steps
        if not texts and _is_plain(cells):
            # nothing to read on the page: the explanation went to the hand-over, when there was a run
            # The hand-over is in the language of the REQUEST, which for an English diagram may be Japanese
            # (「英語で描いて」): only a Japanese diagram says which language its hand-over has.
            told = (ctx or {}).get("handover") or ""
            if not told or a["prose"] != "ja":
                return True, "prose %s: plain diagram, no prose on the page" % a["prose"]
            return bool(_CJK.search(told)), "prose ja: plain diagram, judged on the hand-over"
        if not texts:
            return False, "prose %s: no title or steps found" % a["prose"]
        if a["prose"] == "ja":
            bad = [c.id for c in texts if not _CJK.search(_plain(c.value))]
            return not bad, "prose ja" + ("" if not bad else ": no Japanese in " + ", ".join(bad))
        extra = [c for c in cells if c.kind == "text" and c.id in ("subtitle", "pnote", "footer")]
        bad = [c.id for c in texts + extra if _CJK.search(_plain(c.value))]
        return not bad, "prose en" + ("" if not bad else ": Japanese found in " + ", ".join(bad))

    if "steps" in a:
        n = sum(1 for c in cells if c.kind == "text" and re.fullmatch(r"pt\d+", c.id or ""))
        if not n and _is_plain(cells):
            return True, "steps: plain diagram, no step panel"
        lo, hi = _bounds(a["steps"])
        return _in_bounds(n, lo, hi), "steps = %d (min %s%s)" % (n, lo, "" if hi is None else ", max %s" % hi)

    if "no_branding" in a:
        bad = []
        for c in cells:
            txt = _plain(c.value)
            claim = AWS_PUBLICATION.search(txt)
            if claim:
                bad.append("%s contains %r" % (c.id, claim.group(0)))
            for b in _BRANDING:
                if b.lower() in txt.lower():
                    bad.append("%s contains %r" % (c.id, b))
            if c.kind == "group" and c.stencil == "group_aws_cloud_alt":
                bad.append("%s uses group_aws_cloud_alt (the logo form)" % c.id)
        return not bad, "no_branding" + ("" if not bad else ": " + "; ".join(bad[:4]))

    if "no_text_matching" in a:
        rx = re.compile(a["no_text_matching"])
        bad = [c.id for c in cells if rx.search(_plain(c.value))]
        return not bad, "no_text_matching /%s/" % a["no_text_matching"] + ("" if not bad else ": " + ", ".join(bad[:6]))

    if "text_matching" in a:
        rx = re.compile(a["text_matching"])
        n = sum(1 for c in cells if rx.search(_plain(c.value)))
        if _is_plain(cells):
            # what the step panel would have said is in the hand-over: a paragraph there counts as a cell does
            n += sum(1 for para in ((ctx or {}).get("handover") or "").splitlines() if rx.search(para))
        lo, hi = _bounds(a)
        return _in_bounds(n, lo, hi), "text_matching /%s/ = %d (min %s)" % (a["text_matching"], n, lo)

    if "role_italic" in a:
        n = sum(1 for c in cells if _match_stencil(c, a["role_italic"]) and "<i>" in html.unescape(c.value or ""))
        lo, hi = _bounds(a)
        return _in_bounds(n, lo, hi), "role_italic %s = %d (min %s)" % (a["role_italic"], n, lo)

    if "files" in a:
        if out_dir is None:
            return False, "files: pass --dir with the directory the run shipped into"
        missing = [g for g in a["files"] if not any(fnmatch.fnmatch(p.name, g) for p in out_dir.iterdir())]
        return not missing, "files %s" % a["files"] + ("" if not missing else ": missing " + ", ".join(missing))

    if "drawio_png" in a:
        import drawio_png as dp
        stem = _stem(drawio)
        cands = [drawio.with_name(stem + ".drawio.png")]
        if out_dir is not None:
            cands.append(out_dir / (stem + ".drawio.png"))
        for p in cands:
            if p.exists():
                try:
                    xml = dp.extract(p.read_bytes())
                except Exception as e:  # noqa: BLE001
                    return False, "drawio_png %s: %s" % (p.name, e)
                same = xml.strip() == read_xml(drawio).strip()
                return same, "drawio_png %s embeds %s XML" % (p.name, "the same" if same else "DIFFERENT")
        return False, "drawio_png: %s.drawio.png not found" % stem

    if "page" in a:
        p = a["page"]
        w, h = page
        ok = (w >= p.get("min_w", 0) and h >= p.get("min_h", 0)
              and w <= p.get("max_w", 1e9) and h <= p.get("max_h", 1e9))
        return ok, "page %dx%d within %s" % (w, h, p)

    return False, "unknown assertion %s" % json.dumps(a, ensure_ascii=False)


def run(case_id: str | None, assertions: list[dict], drawio: Path | None, out_dir: Path | None,
        ctx: dict | None = None) -> int:
    cells, page = load(drawio) if drawio is not None else ([], (0.0, 0.0))
    print("== %s: %s" % (case_id or "ad-hoc", drawio if drawio is not None else "(no diagram)"))
    passed = 0
    for a in assertions:
        try:
            ok, msg = check(a, cells, page, drawio, out_dir, ctx)
        except Exception as e:  # noqa: BLE001 - one broken assertion must not hide the rest
            ok, msg = False, "%s raised %s: %s" % (json.dumps(a, ensure_ascii=False), type(e).__name__, e)
        passed += ok
        print("  %s %s" % ("ok  " if ok else "FAIL", msg))
    print("== %d/%d passed" % (passed, len(assertions)))
    return 0 if passed == len(assertions) else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("case", nargs="?", help="case id from evals.json")
    ap.add_argument("drawio", nargs="?", type=Path, help="a .drawio.png or a .drawio")
    ap.add_argument("--dir", type=Path, help="directory the run shipped into (for files / drawio_png)")
    ap.add_argument("--evals", type=Path, default=EVALS)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--assert", dest="adhoc", help="JSON list of assertions instead of a case id")
    ap.add_argument("--context", type=Path, help="context.json of the run (default: the one in --dir or a parent of it)")
    ns = ap.parse_args(argv)

    data = json.loads(ns.evals.read_text(encoding="utf-8"))
    cases = {e["id"]: e for e in data["evals"]}
    if ns.list:
        for cid, e in cases.items():
            print("%-24s %-34s %s" % (cid, e.get("category", ""), e.get("example", "")))
        return 0
    if ns.adhoc:
        if ns.drawio is None and ns.case:
            ns.drawio, ns.case = Path(ns.case), None
        return run(None, json.loads(ns.adhoc), _diagram(ns.drawio), ns.dir, _context(ns))
    if not ns.case or ns.drawio is None:
        ap.error("need <case-id> <diagram.drawio.png>")
    if ns.case not in cases:
        ap.error("unknown case %r; --list shows the ids" % ns.case)
    return run(ns.case, cases[ns.case].get("assertions", []), _diagram(ns.drawio), ns.dir, _context(ns))


def _diagram(path: Path | None) -> Path | None:
    return None if path is None or str(path) == "-" else path


def _context(ns) -> dict | None:
    start = ns.dir if ns.dir is not None else (_diagram(ns.drawio).parent if _diagram(ns.drawio) else None)
    path = ns.context or find_context(start)
    return json.loads(path.read_text(encoding="utf-8")) if path else None


if __name__ == "__main__":
    sys.exit(main())
