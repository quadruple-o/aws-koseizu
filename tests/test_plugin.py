"""Automated layer of the plugin's test policy (tests/README.md).

    python -m pytest tests -v                        # builder, lint, drawio_png, check_case, every example
    AWSDIAGRAM_TEST_RENDER=1 python -m pytest tests  # also build every example into a .drawio.png

Rendering needs Chrome or Edge and, the first time, network for the draw.io
viewer; it is off by default so the fast checks run anywhere.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "draw"
SCRIPTS = SKILL / "scripts"
EXAMPLES = sorted((SKILL / "examples").glob("*.py"))
EVALS = json.loads((SKILL / "evals" / "evals.json").read_text(encoding="utf-8"))
OUT = ROOT / "tests" / "out"
RENDER = os.environ.get("AWSDIAGRAM_TEST_RENDER") == "1"
# The shipped examples are plain (no title, panel or badges), as a request gets them by default. The tests below
# judge the whole picture, so they build the examples with everything drawn; test_example_plain builds them as
# they ship.
os.environ["AWSDIAGRAM_PLAIN"] = "0"

sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "tests"))

import awsdiagram  # noqa: E402
import drawio_png  # noqa: E402
import lint as lintmod  # noqa: E402
import check_case  # noqa: E402
from awsdiagram import C, ContainerGrid, Diagram  # noqa: E402


def _py(*args, cwd=None, timeout=300, as_shipped=False) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    if as_shipped:
        env["AWSDIAGRAM_PLAIN"] = ""      # the example's own plain=True decides
    if Path(args[0]).parent == SCRIPTS:
        env["PYTHONPATH"] = str(ROOT / "tests" / "fixtures" / "no-pillow")
    return subprocess.run([sys.executable, *map(str, args)], cwd=cwd, env=env,
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def _findings(path: Path, level: str | None = None, check: str | None = None):
    fs = lintmod.lint(path)
    return [f for f in fs if (level is None or f[0] == level) and (check is None or f[1] == check)]


def _tiny(tmp_path: Path, name="tiny", first=("lambda", "AWS Lambda<div><i>関数</i></div>", C.COMPUTE, "service")) -> Path:
    """A small valid diagram: Cloud > Region > two services and one edge.

    Laid out to layout.md "Margins": the Region hugs the two labels and the
    badge (30-50 px), the Cloud hugs the Region (40-50 px), the page ends 60 px
    under the Cloud and the panel starts 60 px right of it."""
    d = Diagram(width=1300, height=560, panel_x=960, panel_w=340)
    d.title("テスト図", "小さな図。")
    d.group("cloud", "AWS Cloud", 40, 190, 860, 310, C.LINE, gricon="group_aws_cloud")
    d.group("region", "Region ap-northeast-1", 100, 240, 760, 220, C.REGION, gricon="group_region", dashed=1, dash="3 1")
    getattr(d, first[3])("a", first[0], first[1], 200, 330, first[2])
    d.service("b", "dynamodb", "Amazon DynamoDB", 730, 330, C.DATABASE)
    d.edge("e1", "a", "b", (1, 0.5), (0, 0.5))
    d.badge_near("b1", "1", "a", "nw")
    d.steps(["<b>AWS Lambda</b> が <b>Amazon DynamoDB</b> に書き込む。"])
    out = tmp_path / (name + ".drawio")
    d.save(out)
    return out


# ------------------------------------------------------------------ builder
def test_builder_rejects_unknown_stencil(tmp_path):
    d = Diagram(width=400, height=300)
    d.service("x", "group_public_subnet_does_not_exist", "X", 10, 10, C.COMPUTE)
    with pytest.raises(SystemExit, match="Unknown aws4 stencils"):
        d.save(tmp_path / "x.drawio")


def test_builder_rejects_duplicate_id():
    d = Diagram(width=400, height=300)
    d.service("x", "lambda", "X", 10, 10, C.COMPUTE)
    with pytest.raises(ValueError, match="duplicate"):
        d.service("x", "lambda", "X", 100, 10, C.COMPUTE)


def test_edge_needs_both_vertices_placed():
    d = Diagram(width=400, height=300)
    d.service("x", "lambda", "X", 10, 10, C.COMPUTE)
    with pytest.raises(KeyError, match="no vertex"):
        d.edge("e", "x", "y", (1, 0.5), (0, 0.5))


def test_subnet_draws_the_label_it_is_given_and_refuses_an_unknown_tier():
    """A CIDR in the label is the user's to ask for: lint asks, the builder draws."""
    d = Diagram(width=600, height=400)
    d.subnet("s1", 20, 20, 300, 200, "public", label="Public subnet<div>10.0.1.0/24</div>", az="1a")
    with pytest.raises(ValueError, match="tier must be"):
        d.subnet("s2", 20, 20, 300, 200, "dmz")


@pytest.mark.parametrize("az, icon, subnet", [
    ("1a, 1c", "(2AZ)", "(1a, 1c)"), ("1a, 1c, 1d", "(3AZ)", "(1a, 1c, 1d)"), ("1a", "(1a)", "(1a)"),
    ("1aのみ", "(1aのみ)", "(1aのみ)"), ("1a のみ", "(1aのみ)", "(1aのみ)"), ("1a only", "(1a only)", "(1a only)"),
    ("2AZ", "(2AZ)", "(2AZ)"), ("2 AZ", "(2AZ)", "(2AZ)"), ("(2AZ)", "(2AZ)", "(2AZ)"),
    ("ap-northeast-1a, ap-northeast-1c", "(2AZ)", "(1a, 1c)")])
def test_a_subnet_names_its_zones_and_an_icon_counts_them(az, icon, subnet):
    """layout.md "Zone labels". The generator always writes the names; nothing is left for the model to count."""
    assert awsdiagram.zone_text(az) == icon and awsdiagram.zone_text(az, names=True) == subnet


def test_where_the_zones_stand_in_a_label(tmp_path):
    d = Diagram(width=1500, height=700)
    d.subnet("sn", 20, 20, 1400, 600, "app", az="1a, 1c, 1d")
    d.subnet("pub", 20, 640, 1400, 40, "public", label="Public subnet<div>10.0.0.0/24, 10.0.1.0/24</div>", az="1a, 1c")
    node = dict(gricon="group_ec2_instance_contents")
    d.group("vm", "EC2 instance", 60, 100, 300, 200, C.COMPUTE, az="1a, 1c", **node)
    d.group("node", "Node 1<div>m7i.large</div>", 60, 320, 300, 200, C.COMPUTE, az="1a", **node)
    d.frame("db", "Aurora<div>DB cluster</div>", 400, 100, 300, 200, C.DATABASE, gricon="aurora", az="1a, 1c")
    d.service("w", "aurora", "Amazon Aurora<div><i>ライター</i></div>", 500, 180, C.DATABASE, az="1a")
    d.service("cache", "elasticache", "Amazon ElastiCache", 800, 180, C.DATABASE, az="1a, 1c")
    d.icon("nat", "nat_gateway", "NAT gateway", 1000, 180, C.NETWORK, az="1a, 1c")
    d.icon("t", "ecs_task", "Task", 1200, 180, C.COMPUTE, az="1aのみ")
    out = tmp_path / "zones.drawio"
    d.save(out)
    cells, page = check_case.load(out)
    lines = {c.id: [t for t in re.split(r"</?(?:div|span|i)[^>]*>", c.value) if t] for c in cells if c.box}
    # a box: behind the name, on the name's own line
    assert lines["sn"] == ["Private subnet (1a, 1c, 1d)"]
    assert lines["pub"] == ["Public subnet (1a, 1c)", "10.0.0.0/24, 10.0.1.0/24"]
    assert lines["vm"] == ["EC2 instance (2AZ)"] and lines["node"] == ["Node 1 (1a)", "m7i.large"]
    assert lines["db"] == ["Aurora", "DB cluster (2AZ)"]
    # an icon: behind a short name, else the last line
    assert lines["nat"] == ["NAT gateway (2AZ)"] and lines["t"] == ["Task (1aのみ)"]
    assert lines["w"] == ["Amazon Aurora", "ライター", "(1a)"] and lines["cache"] == ["Amazon ElastiCache", "(2AZ)"]
    ok = lambda a: check_case.check(a, cells, page, out, tmp_path)[0]  # noqa: E731
    assert ok({"label_of": "aurora", "form": "service", "matches": r"\(1a\)"})
    assert not ok({"label_of": "aurora", "matches": r"\(1a\)"})                       # the frame says (2AZ)
    assert ok({"label_of": "aurora", "matches": r"\(1a\)", "min": 1, "max": 1})
    assert not ok({"label_of": "rds", "matches": "1a"})                               # nothing drawn: not a pass


def test_asked_takes_a_question_of_style_and_the_users_words(tmp_path):
    """d.asked() is how a request beats a default: its W becomes an I. A defect cannot be asked for."""
    d = Diagram(width=600, height=400)
    with pytest.raises(ValueError, match="not a question of style"):
        d.asked("edge-crosses-label", "線が重なってもよい")
    with pytest.raises(ValueError, match="quote the words"):
        d.asked("subnet-cidr", " ")
    for check in lintmod.ASKABLE:
        assert '"%s"' % check in (SCRIPTS / "lint.py").read_text(encoding="utf-8").split("ASKABLE = ")[1].split("}", 1)[1], \
            "ASKABLE names %s, which no rule reports" % check

    def build(name, *asked):
        d = Diagram(width=900, height=500)
        d.group("vpc", "VPC", 40, 40, 700, 300, C.VPC, gricon="group_vpc2")
        d.subnet("sn", 80, 100, 620, 200, "app", label="Private subnet<div>10.0.1.0/24</div>", az="1a, 1c")
        for check in asked:
            d.asked(check, "サブネットに CIDR も書いて（社外秘の理由）")
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return out
    plain, wished = build("not-asked"), build("asked", "subnet-cidr")
    assert lintmod.declared(wished) == {"subnet-cidr"} and not lintmod.declared(plain)
    assert _findings(plain, "W", "subnet-cidr") and not _findings(wished, "W", "subnet-cidr")
    assert "asked for by the user" in _findings(wished, "I", "subnet-cidr")[0][2]
    assert "社外秘" not in wished.read_text(encoding="utf-8")          # the words stay in the generator
    # check_case lets a case say which checks its request asks for; any other one is a waived W
    cells, page = check_case.load(wished)
    msg = check_case.check({"lint": "clean"}, cells, page, wished, None)[1]
    assert "declared as asked for, but the request does not: subnet-cidr" in msg
    msg = check_case.check({"lint": "clean", "asked": ["subnet-cidr"]}, cells, page, wished, None)[1]
    assert "declared as asked for" not in msg


def test_every_W_can_be_asked_for_or_is_about_things_in_each_others_way():
    """SKILL.md step 5 and layout.md say which W a request cannot ask for: things that touch, overlap or do not
    fit their place, and a page passed off as an AWS publication. A new W has to be put on one side or the other."""
    reported = set(re.findall(r'add\("W", "([a-z-]+)"', (SCRIPTS / "lint.py").read_text(encoding="utf-8")))
    not_askable = {"structure", "aws-publication", "overlap", "edge-crosses-label", "edge-crosses-icon",
                   "edge-through-label-face", "edge-overlap", "edge-jog", "edge-parallel-close", "badge-near-edge",
                   "badge-near-label", "box-over-border", "label-crosses-border", "label-out-of-page", "label-too-close",
                   "text-overflow", "panel-intrusion", "stencil-empty"}
    assert not lintmod.ASKABLE & not_askable
    assert reported - lintmod.ASKABLE <= not_askable, reported - lintmod.ASKABLE - not_askable


def test_the_request_can_have_a_panel_without_numbers_in_the_drawing(tmp_path):
    """A wish about how it looks that used to be refused: asked() raised, and the only way to a clean build was to
    draw the badges the user did not want."""
    body = """from awsdiagram import C, Diagram
d = Diagram(width=1200, height=400, panel_x=900, plain=False)
d.service("fn", "lambda", "AWS Lambda", 100, 220, C.COMPUTE)
d.service("db", "dynamodb", "Amazon DynamoDB", 400, 220, C.DATABASE)
d.edge("e", "fn", "db", (1, 0.5), (0, 0.5))
d.steps(["<b>AWS Lambda</b> が呼ばれる。", "<b>Amazon DynamoDB</b> に書く。"], y0=36, spacing=150)
%s
d.save()
"""
    def build(name, wish=""):
        gen = tmp_path / (name + ".py")
        gen.write_text(body % wish, encoding="utf-8")
        r = _py(SCRIPTS / "build.py", gen, "--lint-only")
        assert r.returncode == 0, r.stdout + r.stderr
        return r.stdout
    out = build("numbers")
    assert "W step-without-badge" in out and '    d.asked("step-without-badge", "<the words of the request>")' in out
    out = build("no-numbers", 'd.asked("step-without-badge", "図の中に番号は要りません")')
    assert "W step-without-badge" not in out and "I step-without-badge" in out and "NOTE:" not in out


def test_est_lines_counts_a_div_as_a_line_break():
    """`Name<div><i>role</i></div>` is two lines in draw.io, and the overflow
    warnings and callout() heights depend on counting it so."""
    assert awsdiagram.est_lines("Amazon ECS<div><i>サービス</i></div>", 600, 16) == 2
    assert awsdiagram.est_lines("<div>A</div><div>B</div>", 600, 16) == 2
    assert awsdiagram.est_lines("A<br>B", 600, 16) == 2
    assert awsdiagram.est_lines("one line", 600, 16) == 1


def test_save_writes_uncompressed_drawio(tmp_path):
    out = _tiny(tmp_path)
    xml = out.read_text(encoding="utf-8")
    assert xml.startswith("<mxfile") and "<mxGraphModel" in xml and 'id="0"' in xml
    assert "background=" not in xml.split("<root>")[0]
    assert _findings(out, "E") == []


# ------------------------------------------------------------------ lint: structure
@pytest.mark.parametrize("mutate, check", [
    (lambda s: "", "structure"),                                                        # empty file
    (lambda s: s[: len(s) // 2], "structure"),                                          # truncated XML
    (lambda s: re.search(r"<mxGraphModel.*</mxGraphModel>", s, re.S).group(0), "structure"),  # no <mxfile>
    (lambda s: '<mxfile><diagram name="p" id="d">7VjbcpswEP0aP9bDxeDLo2</diagram></mxfile>', "structure"),  # compressed
    (lambda s: s.replace('<mxCell id="1" parent="0" />', "", 1), "structure"),           # no layer 1
    (lambda s: re.sub(r'(<mxCell id="b"[^>]*>)\s*<mxGeometry[^>]*/>', r"\1", s, count=1), "structure"),  # vertex w/o geometry
    (lambda s: re.sub(r'(<mxCell id="b"[^>]*) parent="1"', r'\1 parent="region"', s, count=1), "structure"),  # nested vertex
    (lambda s: s.replace('source="a"', 'source="nope"', 1), "dangling-edge"),
    (lambda s: s.replace('resIcon=mxgraph.aws4.dynamodb', 'resIcon=mxgraph.aws4.dynamo_db_x', 1), "unknown-stencil"),
])
def test_lint_reports_structural_errors(tmp_path, mutate, check):
    src = _tiny(tmp_path).read_text(encoding="utf-8")
    bad = tmp_path / "bad.drawio"
    bad.write_text(mutate(src), encoding="utf-8")
    assert _findings(bad, "E", check), "expected an E %s finding" % check


def test_lint_warns_on_background_and_small_font(tmp_path):
    src = _tiny(tmp_path).read_text(encoding="utf-8")
    bad = tmp_path / "bad.drawio"
    bad.write_text(src.replace("pageWidth", 'background="#ffffff" pageWidth', 1)
                   .replace('fontSize=16;fontStyle=0;aspect=fixed;shape=mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.dynamodb',
                            'fontSize=8;fontStyle=0;aspect=fixed;shape=mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.dynamodb', 1),
                   encoding="utf-8")
    assert _findings(bad, "W", "structure")
    assert _findings(bad, "W", "small-font")


def test_lint_exit_code(tmp_path):
    good = _tiny(tmp_path)
    assert _py(SCRIPTS / "lint.py", good).returncode == 0
    bad = tmp_path / "bad.drawio"
    bad.write_text("<nope/>", encoding="utf-8")
    assert _py(SCRIPTS / "lint.py", bad).returncode == 1


# ------------------------------------------------------------------ lint: geometry
def test_lint_flags_overlap_and_offpage(tmp_path):
    d = Diagram(width=600, height=400)
    d.service("a", "lambda", "AWS Lambda", 100, 100, C.COMPUTE)
    d.service("b", "dynamodb", "Amazon DynamoDB", 110, 100, C.DATABASE)   # on top of a
    d.service("c", "s3", "Amazon S3", 590, 100, C.STORAGE)                # off the page
    out = tmp_path / "geo.drawio"
    d.save(out)
    assert _findings(out, "W", "overlap")
    assert _findings(out, "E", "out-of-page")


def test_lint_flags_edge_through_label(tmp_path):
    d = Diagram(width=800, height=400)
    d.service("a", "lambda", "AWS Lambda", 100, 100, C.COMPUTE)
    d.service("m", "sqs", "Amazon SQS", 300, 100, C.APP_INT)              # label under m ...
    d.service("b", "dynamodb", "Amazon DynamoDB", 500, 100, C.DATABASE)
    d.edge("e", "a", "b", (0.5, 1), (0.5, 1), points=[(124, 170), (524, 170)])  # ... is crossed by this run
    out = tmp_path / "edge.drawio"
    d.save(out)
    assert _findings(out, "W", "edge-crosses-label")


def test_clean_diagram_has_no_E_or_W(tmp_path):
    out = _tiny(tmp_path)
    assert not _findings(out, "E") and not _findings(out, "W")


def test_lint_flags_an_off_centre_arrowhead_and_an_edge_through_a_label_face(tmp_path):
    d = Diagram(width=800, height=400)
    d.service("a", "lambda", "AWS Lambda", 100, 100, C.COMPUTE)
    d.service("b", "dynamodb", "Amazon DynamoDB", 500, 100, C.DATABASE)
    d.edge("e1", "a", "b", (1, 0.5), (0, 0.25))                                   # a quarter down the face
    d.edge("e2", "a", "b", (0.5, 1), (0.5, 1), points=[(124, 250), (524, 250)])   # out through a's label
    out = tmp_path / "faces.drawio"
    d.save(out)
    assert [f for f in _findings(out, "W", "arrowhead-off-centre") if f[2].startswith("e1:")]
    assert [f for f in _findings(out, "W", "edge-through-label-face") if f[2].startswith("e2:")]


def test_lint_flags_a_label_across_a_border_and_text_overflow(tmp_path):
    d = Diagram(width=800, height=500)
    d.group("acct", "Production account", 100, 100, 400, 300, C.ACCOUNT, gricon="group_account")
    # the glyph is inside the box, its long label runs out through the right border
    d.service("s", "cloudwatch_2", "Amazon CloudWatch Synthetics", 440, 200, C.APP_INT)
    d.text("t", "長い文章が続く。" * 12, 560, 60, 200, 20, fs=16)                     # many lines in a 20 px box
    out = tmp_path / "border.drawio"
    d.save(out)
    assert [f for f in _findings(out, "W", "label-crosses-border") if f[2].startswith("s ")]
    assert _findings(out, "W", "text-overflow")


def test_lint_flags_a_badge_touching_a_label(tmp_path):
    d = Diagram(width=600, height=400)
    d.service("a", "lambda", "AWS Lambda", 200, 100, C.COMPUTE)
    d.badge("b1", "1", 206, 175)                    # ~6 px under the label: reads as touching
    out = tmp_path / "badge.drawio"
    d.save(out)
    assert _findings(out, "W", "badge-near-label")


def test_lint_reports_twin_icons_and_a_shared_exit_as_information(tmp_path):
    """Lint cannot tell a per-zone pair or a bus from a mistake, so it asks (I), not tells (W)."""
    d = Diagram(width=900, height=520)
    d.icon("n1", "nat_gateway", "NAT gateway", 100, 100, C.NETWORK)
    d.icon("n2", "nat_gateway", "NAT gateway", 500, 100, C.NETWORK)
    d.service("src", "lambda", "AWS Lambda", 100, 300, C.COMPUTE)
    d.service("t1", "sqs", "Amazon SQS", 500, 250, C.APP_INT)
    d.service("t2", "sns", "Amazon SNS", 500, 380, C.APP_INT)
    d.edge("e1", "src", "t1", (1, 0.5), (0, 0.5), points=[(300, 324), (300, 274)])
    d.edge("e2", "src", "t2", (1, 0.5), (0, 0.5), points=[(300, 324), (300, 404)])
    out = tmp_path / "twins.drawio"
    d.save(out)
    assert _findings(out, "I", "zone-twins")
    assert _findings(out, "I", "edge-shared-exit")
    assert not _findings(out, "W", "zone-twins") and not _findings(out, "W", "edge-shared-exit")


# ------------------------------------------------------------------ drawio_png
def test_drawio_png_roundtrip(tmp_path):
    from PIL import Image
    src = _tiny(tmp_path)
    png = tmp_path / "r.png"
    Image.new("RGB", (64, 48), (255, 255, 255)).save(png)
    xml = src.read_text(encoding="utf-8")
    out = drawio_png.embed(png.read_bytes(), xml)
    assert drawio_png.extract(out) == xml
    (tmp_path / "r.drawio.png").write_bytes(out)
    assert _py(SCRIPTS / "drawio_png.py", "--verify", tmp_path / "r.drawio.png").returncode == 0


def test_lint_and_check_case_read_a_drawio_png(tmp_path):
    """The .drawio.png is the only artifact, so everything downstream reads it."""
    from PIL import Image
    src = _tiny(tmp_path)
    shot = tmp_path / "r.png"
    Image.new("RGB", (64, 48), (255, 255, 255)).save(shot)
    xml = src.read_text(encoding="utf-8")
    packed = tmp_path / "r.drawio.png"
    packed.write_bytes(drawio_png.embed(shot.read_bytes(), xml))
    assert drawio_png.read_xml(packed) == xml
    assert [f for f in lintmod.lint(packed) if f[0] in "EW"] == []
    cells, page = check_case.load(packed)
    assert check_case.check({"count": "lambda", "min": 1}, cells, page, packed, tmp_path)[0]


def test_drawio_png_extract_writes_the_xml_back(tmp_path):
    from PIL import Image
    src = _tiny(tmp_path)
    shot = tmp_path / "r.png"
    Image.new("RGB", (64, 48), (255, 255, 255)).save(shot)
    xml = src.read_text(encoding="utf-8")
    packed = tmp_path / "r.drawio.png"
    packed.write_bytes(drawio_png.embed(shot.read_bytes(), xml))
    back = tmp_path / "back.drawio"
    r = _py(SCRIPTS / "drawio_png.py", "--extract", packed, back)
    assert r.returncode == 0, r.stdout + r.stderr
    assert back.read_text(encoding="utf-8") == xml


def test_read_xml_rejects_a_png_without_a_diagram(tmp_path):
    from PIL import Image
    shot = tmp_path / "plain.png"
    Image.new("RGB", (8, 8), (255, 255, 255)).save(shot)
    with pytest.raises(ValueError):
        drawio_png.read_xml(shot)


# ------------------------------------------------------------------ house rules
def test_multi_az_box_is_told_apart_from_a_stage_box(tmp_path):
    d = Diagram(width=600, height=400)
    d.stage("st", "取り込み", 20, 20, 200, 120)
    d.multi_az("mz", 260, 20, 200, 120)
    out = tmp_path / "boxes.drawio"
    d.save(out)
    cells, _ = check_case.load(out)
    kinds = {c.id: c.kind for c in cells}
    assert kinds["st"] == "stage" and kinds["mz"] == "multi_az"


def test_lint_subnet_rules(tmp_path):
    """layout.md "Subnet tiers": one filled box per tier for the whole VPC, with its zones."""
    d = Diagram(width=1400, height=900)
    d.group("vpc", "VPC<div>10.0.0.0/16</div>", 40, 40, 1300, 800, C.VPC, gricon="group_vpc2")
    # a CIDR in the label, no fill and no zones
    d.group("sn-cidr", "Public subnet<div>10.0.1.0/24</div>", 140, 200, 1080, 150, C.PUBLIC_SUBNET,
            gricon="group_security_group")
    # one tier as a box per zone, side by side
    d.subnet("sn-a", 140, 400, 420, 150, "app", az="1a")
    d.subnet("sn-c", 800, 400, 420, 150, "app", az="1c")
    out = tmp_path / "subnets.drawio"
    d.save(out)
    assert [f for f in _findings(out, "W", "subnet-cidr") if f[2].startswith("sn-cidr:")]
    assert [f for f in _findings(out, "W", "subnet-unfilled") if f[2].startswith("sn-cidr:")]
    assert [f[2].split()[0] for f in _findings(out, "W", "zone-missing")] == ["sn-cidr"]
    assert _findings(out, "W", "subnet-tier") and not _findings(out, "W", "subnet-per-az")
    # the same two boxes inside zone frames
    d.az("az-a", "Availability Zone<div>ap-northeast-1a</div>", 100, 120, 500, 680)
    d.az("az-c", "Availability Zone<div>ap-northeast-1c</div>", 760, 120, 500, 680)
    out = tmp_path / "framed.drawio"
    d.save(out)
    assert {f[2].split(":")[0] for f in _findings(out, "W", "subnet-per-az")} == {"sn-a", "sn-c"}
    assert {f[2].split()[0] for f in _findings(out, "W", "az-frame")} == {"az-a", "az-c"}


@pytest.mark.parametrize("name, boxes, hit", [
    # what the house style draws: two private tiers, one label, the same zones, one above the other
    ("two-tiers", [("app", 100, 400, 820, "1a, 1c"), ("data", 320, 400, 820, "1a, 1c")], False),
    ("one-zone", [("app", 100, 400, 820, "1a"), ("data", 320, 400, 820, "1a")], False),
    ("counted", [("app", 100, 400, 820, "2AZ"), ("data", 320, 400, 820, "2AZ")], False),
    # one tier drawn as a box per zone: stacked, side by side, and with labels that hide it
    ("stacked", [("app", 100, 400, 820, "1a"), ("app", 320, 400, 820, "1c")], True),
    ("beside", [("app", 100, 80, 400, "1a"), ("app", 100, 500, 400, "1c")], True),
    ("beside-same-zones", [("app", 100, 80, 400, "1a, 1c"), ("data", 100, 500, 400, "1a, 1c")], True),
    ("two-public", [("public", 100, 400, 820, "1a, 1c"), ("public", 320, 400, 820, "1a, 1c")], True)])
def test_lint_tells_two_tiers_from_one_tier_drawn_twice(name, boxes, hit, tmp_path):
    d = Diagram(width=1400, height=700)
    d.group("vpc", "VPC", 40, 40, 1300, 600, C.VPC, gricon="group_vpc2")
    for i, (tier, y, x, w, az) in enumerate(boxes):
        d.subnet("sn-%d" % i, x, y, w, 200, tier, az=az)
    out = tmp_path / (name + ".drawio")
    d.save(out)
    assert bool(_findings(out, "W", "subnet-tier")) is hit, _findings(out, None, None)


def _tier(icons, az="1a, 1c"):
    """A VPC with one application tier, and `icons(d)` in it."""
    d = Diagram(width=1000, height=600)
    d.group("vpc", "VPC", 40, 40, 900, 500, C.VPC, gricon="group_vpc2")
    d.subnet("sn", 80, 100, 820, 400, "app", az=az)
    icons(d)
    return d


def test_lint_asks_every_icon_in_a_tier_for_its_zones(tmp_path):
    def icons(d):
        d.service("cache", "elasticache", "Amazon ElastiCache", 700, 220, C.DATABASE)              # says none
        d.service("db", "rds", "Amazon RDS", 550, 220, C.DATABASE, az="1a のみ")
        d.service("mq", "mq", "Amazon MQ", 550, 360, C.APP_INT, az="2 AZ")                          # names unknown
        d.group("node", "EC2 instance", 120, 180, 300, 200, C.COMPUTE, gricon="group_ec2_instance_contents", az="1a, 1c")
        d.icon("pod", "container_1", "Pod", 240, 250, C.COMPUTE)                                    # the node says them
    out = tmp_path / "zones.drawio"
    _tier(icons).save(out)
    assert [f[2].split()[0] for f in _findings(out, "W", "zone-missing")] == ["cache"]


def test_lint_wants_one_icon_per_role(tmp_path):
    def twice(d):
        d.icon("n1", "nat_gateway", "NAT gateway", 200, 250, C.NETWORK, az="1a")
        d.icon("n2", "nat_gateway", "NAT gateway", 600, 250, C.NETWORK, az="1c")
    out = tmp_path / "twins.drawio"
    _tier(twice).save(out)
    hits = _findings(out, "W", "zone-twins")
    assert len(hits) == 1 and "n1 and n2" in hits[0][2]

    def roles(d):
        d.service("w", "aurora", "Amazon Aurora<div><i>ライター</i></div>", 200, 250, C.DATABASE, az="1a")
        d.service("r", "aurora", "Amazon Aurora<div><i>リーダー</i></div>", 600, 250, C.DATABASE, az="1c")
    out = tmp_path / "roles.drawio"
    _tier(roles).save(out)
    assert not _findings(out, None, "zone-twins")


def test_lint_wants_the_levels_of_ecs_and_eks(tmp_path):
    """layout.md "ECS and EKS": cluster > service > task, on EC2 the service across the instance box, cluster > Node > Pod."""
    def found(name, icons):
        out = tmp_path / (name + ".drawio")
        _tier(icons).save(out)
        return [f[2].split(":")[0] for f in _findings(out, "W", "container-levels")]
    ecs = dict(gricon="ecs")
    svc = dict(gricon="ecs_service")
    ec2 = dict(gricon="group_ec2_instance_contents", az="1a, 1c")
    assert found("one-icon", lambda d: d.service("s", "ecs", "Amazon ECS", 400, 250, C.COMPUTE, az="1a, 1c")) == ["s"]
    assert found("bare-task", lambda d: d.icon("t", "ecs_task", "Task", 400, 250, C.COMPUTE, az="1a, 1c")) == ["t"]

    def fargate(d):
        d.frame("cl", "Amazon ECS<div>cluster</div>", 200, 150, 400, 300, C.COMPUTE, **ecs)
        d.frame("sv", "Amazon ECS<div>service</div>", 240, 210, 320, 200, C.COMPUTE, **svc)
        d.icon("t", "ecs_task", "Task<div><i>AWS Fargate</i></div>", 376, 280, C.COMPUTE, az="1a, 1c")

    def on_ec2(d, sv=(410, 200, 180, 240), task_y=284, with_task=True):
        """The service crosses the instance box and the task stands where they cross."""
        d.frame("cl", "Amazon ECS<div>cluster</div>", 160, 140, 480, 330, C.COMPUTE, **ecs)
        d.group("vm", "EC2 instance", 190, 260, 420, 120, C.COMPUTE, **ec2)
        d.frame("sv", "ECS service", *sv, C.COMPUTE, **svc)
        if with_task:
            d.icon("t", "ecs_task", "Task", 476, task_y, C.COMPUTE)

    def eks(node):
        def draw(d):
            d.frame("cl", "Amazon EKS<div>cluster</div>", 200, 150, 400, 300, C.COMPUTE, gricon="eks")
            if node:
                d.group("node", "Managed node (Amazon EC2)", 240, 210, 320, 200, C.COMPUTE, **ec2)
            d.icon("p", "container_1", "Pod", 376, 280, C.COMPUTE, az=None if node else "1a, 1c")
        return draw

    def eks_fargate(d):
        d.frame("cl", "Amazon EKS<div>cluster</div>", 200, 150, 400, 300, C.COMPUTE, gricon="eks")
        d.icon("p", "container_1", "Pod<div><i>AWS Fargate</i></div>", 376, 280, C.COMPUTE, az="1a, 1c")
    assert found("fargate", fargate) == found("on-ec2", on_ec2) == found("eks", eks(True)) == found("eks-fargate", eks_fargate) == []
    assert found("eks-no-node", eks(False)) == ["cl"]
    # the crossing form with a level missing
    assert found("task-on-no-instance", lambda d: on_ec2(d, task_y=386)) == ["t ('Task') stands on no EC2 instance"]
    assert found("service-without-task", lambda d: on_ec2(d, with_task=False)) == ["sv"]
    assert [h.split(" stands")[0] for h in found("service-in-one-instance", lambda d: on_ec2(d, sv=(410, 265, 180, 110)))] == ["sv"]


def _grid_page(grid, tmp_path, name="grid", extra=None):
    """The grid in one tier of a VPC, sized as layout.md says."""
    d = Diagram(width=grid.right + 200, height=grid.bottom + 200)
    d.group("vpc", "VPC", grid.x - 70, grid.y - 120, grid.right + 70 - (grid.x - 70), grid.bottom + 60 - (grid.y - 120), C.VPC,
            gricon="group_vpc2")
    d.subnet("sn", grid.x - 40, grid.y - 60, grid.right + 40 - (grid.x - 40), grid.bottom + 30 - (grid.y - 60), "app", az="1a, 1c")
    grid.draw(d)
    if extra:
        extra(d)
    out = tmp_path / (name + ".drawio")
    d.save(out)
    return out


def _eks_grid(**kw):
    g = ContainerGrid("eks", 140, 160)
    g.node_group()
    g.node("Node 1", "1a", "m7i.large")
    g.node("Node 2", "1c", "m7i.large")
    g.column("frontend", 1)
    g.column("api", kw.get("api", 2))
    g.column("worker", [1, 0])
    return g


def _fargate_grid():
    g = ContainerGrid("ecs", 140, 160)
    g.zone("1a")
    g.zone("1c")
    g.column("web", 2)
    g.column("api", 1, containers=["app", "log router"])
    return g


def _ec2_grid():
    g = ContainerGrid("ecs", 140, 160)
    g.node("EC2 instance", "1a, 1c")
    g.column("web")
    g.column("batch")
    return g


def _two_groups():
    g = ContainerGrid("eks", 140, 160)
    for name, zones in (("general", ("1a", "1c")), ("gpu", ("1a",))):
        g.node_group(name)
        for i, z in enumerate(zones, 1):
            g.node("%s %d" % ("GPU node" if name == "gpu" else "Node", i), z)
        g.column(name + "-a", 1)
        g.column(name + "-b", 5)
    return g


@pytest.mark.parametrize("make", [_eks_grid, _fargate_grid, _ec2_grid, _two_groups], ids=lambda f: f.__name__.strip("_"))
def test_a_container_grid_is_clean_and_holds_together(make, tmp_path):
    """layout.md "ECS and EKS in detail": the columns cross the rows, a Pod or task stands where they cross."""
    out = _grid_page(make(), tmp_path)
    assert not [f for f in lintmod.lint(out) if f[0] in "EW" and f[1] != "page-margin"], lintmod.lint(out)
    cells, _ = check_case.load(out)
    rows = [c for c in cells if c.stencil == "group_ec2_instance_contents"]
    cols = [c for c in cells if c.id.startswith(("dep-", "svc-"))]
    units = [c for c in cells if re.match(r"(pod|task)-[\w-]+-\d+-\d+$", c.id)]
    for u in units:
        assert sum(u.inside(c) for c in cols) == 1 and (not rows or sum(u.inside(r) for r in rows) == 1), u.id
    assert not any(c.inside(r) or r.inside(c) for c in cols for r in rows)


def test_a_container_grid_counts_what_it_is_told(tmp_path):
    ids = lambda g, name: {c.id: check_case._plain(c.value).split() for c in  # noqa: E731
                           check_case.load(_grid_page(g, tmp_path, name))[0] if c.box}
    eks = ids(_eks_grid(), "eks")
    assert [i for i in eks if i.startswith("pod-api")] == ["pod-api-1-1", "pod-api-1-2", "pod-api-2-1", "pod-api-2-2"]
    assert [i for i in eks if i.startswith("pod-worker")] == ["pod-worker-1-1"]               # 0: the crossing stays empty
    assert eks["node-1"] == ["Node", "1", "(1a)", "m7i.large"] and "node-group" in eks
    # up to three one by one, from four on one icon with the number
    assert len([i for i in ids(_eks_grid(api=3), "three") if i.startswith("pod-api")]) == 6
    four = ids(_eks_grid(api=[4, 1]), "four")
    assert four["pod-api-1-1"] == ["Pod", "×4"] and four["pod-api-2-1"] == ["Pod"] and "pod-api-1-2" not in four
    fargate = ids(_fargate_grid(), "fargate")
    assert fargate["task-web-2-1"] == ["Task", "(1c)"] and fargate["task-api-1-1-c2"] == ["log", "router"]
    assert fargate["cluster"] == ["Amazon", "ECS", "cluster", "AWS", "Fargate"]
    groups = ids(_two_groups(), "groups")
    assert groups["node-group-gpu"] == ["Node", "group", "gpu"] and groups["node-3"] == ["GPU", "node", "1", "(1a)"]


def _uneven(general: str, gpu: str, daemon=False) -> ContainerGrid:
    """Two node groups with one node in each zone named: "acd" is 1a, 1c, 1d."""
    g = ContainerGrid("eks", 140, 160)
    for name, zones, cols in (("general", general, ("web", "api")), ("gpu", gpu, ("inference",))):
        g.node_group(name)
        for i, z in enumerate(zones, 1):
            g.node("Node %d" % i, "1" + z)
        for c in cols:
            g.column(c)
        if daemon:
            g.column("log", kind="DaemonSet")
    return g


@pytest.mark.parametrize("general, gpu", [("a", "acd"), ("acd", "a"), ("ac", "c"), ("c", "ac"), ("a", "c")])
def test_columns_of_node_groups_with_different_numbers_of_nodes_are_equally_tall(general, gpu, tmp_path):
    """An arrow from one group to the next is one straight line, and needs no call of its own."""
    g = _uneven(general, gpu)
    assert g.cy("web") == g.cy("api") == g.cy("inference")
    out = _grid_page(g, tmp_path)
    assert not [f for f in lintmod.lint(out) if f[0] in "EW" and f[1] != "page-margin"], lintmod.lint(out)
    cells = {c.id: c for c in check_case.load(out)[0]}
    cols = [cells["dep-" + n].box for n in ("web", "api", "inference")]
    assert len({(b[1], b[3]) for b in cols}) == 1
    tops: dict[str, set] = {}
    for c in cells.values():
        if c.stencil == "group_ec2_instance_contents":
            tops.setdefault(re.search(r"\((1.)\)", check_case._plain(c.value)).group(1), set()).add(c.box[1])
    assert all(len(t) == 1 for t in tops.values())                     # the rows of a zone are level
    assert [min(tops[z]) for z in sorted(tops)] == sorted(min(t) for t in tops.values())


def test_a_name_in_two_node_groups_and_two_grids_on_a_page(tmp_path):
    g = _uneven("ac", "ac", daemon=True)
    cells = {c.id for c in check_case.load(_grid_page(g, tmp_path))[0]}
    # what stands once keeps the id it always had
    assert {"cluster", "node-1", "dep-web", "dep-inference", "dep-general-log", "dep-gpu-log", "pod-web-1-1",
            "pod-gpu-log-2-1"} <= cells and "dep-log" not in cells
    assert g.cx("general/log") < g.cx("inference") < g.cx("gpu/log") and g.cx("gpu/inference") == g.cx("inference")
    for call in (lambda: g.cx("log"), lambda: g.cy("log"), lambda: g.drop(0, "log"), lambda: g.above("log"),
                 lambda: g.below("log"), lambda: g.down("log", 0, 0), lambda: g.over("web", "log")):
        with pytest.raises(ValueError, match='say which one: "general/log" or "gpu/log"'):
            call()
    with pytest.raises(KeyError):
        g.cx("nothing")

    def two(prefix):
        d = Diagram(width=2400, height=900)
        for x, pre in ((100, ""), (1200, prefix)):
            grid = ContainerGrid("ecs", x, 160, prefix=pre)
            grid.zone("1a, 1c")
            grid.column("web")
            grid.draw(d)
        return set(re.findall(r'<mxCell id="([^"]+)"', d.to_xml()))
    assert {"cluster", "svc-web", "task-web-1-1", "osaka-cluster", "osaka-svc-web", "osaka-task-web-1-1"} <= two("osaka")
    with pytest.raises(ValueError, match="give this one a prefix"):
        two("")


def test_a_container_grid_refuses_names_it_cannot_tell_apart():
    g = ContainerGrid("eks", 0, 0)
    g.node_group("general")
    with pytest.raises(ValueError, match="need a name each"):
        g.node("Node 1", "1a")
        g.column("web")
        g.node_group("general")
    with pytest.raises(ValueError, match="is there already in this node group"):
        g.column("web")
    clash = ContainerGrid("ecs", 0, 0)
    clash.zone("1a")
    clash.column("web api")
    clash.column("web-api")
    with pytest.raises(ValueError, match="change one name"):
        clash.draw(Diagram(width=900, height=600))


@pytest.mark.parametrize("args, kw, says", [
    ((2,), {}, r'the name comes first, column\("web", 2\)'),
    (([2, 1],), {}, r'the name comes first, column\("web", \[2, 1\]\)'),
    (("api",), {"containers": "app"}, r'containers=\["app", "log router"\]'),
    (("api",), {"containers": ["app", 2]}, r'containers=\["app", "log router"\]'),
    (("api", -1), {}, "0 or more: 2, or one number per row"),
    (("api", [1, -1]), {}, "0 or more: 2, or one number per row"),
    (("api", "2"), {}, "0 or more: 2, or one number per row"),
    (("api", 1.5), {}, "0 or more: 2, or one number per row"),
])
def test_column_refuses_a_wrong_call_and_says_the_right_one(args, kw, says):
    g = ContainerGrid("ecs", 0, 0)
    g.zone("1a")
    with pytest.raises(ValueError, match=says):
        g.column(*args, **kw)


def test_a_zone_without_a_task_of_one_service_is_no_loose_box(tmp_path):
    def grid(*each):
        g = ContainerGrid("ecs", 140, 160)
        g.zone("1a")
        g.zone("1c")
        for i, n in enumerate(each):
            g.column("s%d" % i, n, containers=["app", "log router"] if i == 0 else None)
        return g
    for each in ((1, [1, 0]), (1, [0, 1]), ([1, 0], [0, 1])):
        out = _grid_page(grid(*each), tmp_path)
        assert not [f for f in lintmod.lint(out) if f[0] in "EW" and f[1] != "page-margin"], (each, lintmod.lint(out))
    # a zone in which nothing runs is not a row: there the grid says what to write
    with pytest.raises(ValueError, match=r"leave that zone\(\) out"):
        grid([1, 0], [1, 0]).right

    def by_hand(name, *bottoms):
        """Two services 300 px high, each with one task whose top is given."""
        d = Diagram(width=1000, height=700)
        d.frame("cluster", "Amazon ECS<div>cluster</div>", 120, 160, 540, 400, C.COMPUTE, gricon="ecs")
        for i, y in enumerate(bottoms):
            d.frame("svc-%d" % i, "ECS service", 160 + 240 * i, 230, 200, 300, C.COMPUTE, gricon="ecs_service")
            d.icon("task-%d" % i, "ecs_task", "Task", 236 + 240 * i, y, C.COMPUTE)
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return sorted(f[2].split(":")[0] for f in _findings(out, "W", "loose-box"))
    assert by_hand("one", 310, 420) == []
    assert by_hand("both", 310, 310) == ["svc-0", "svc-1"]              # nothing needs the height: still loose


def test_the_cases_count_the_pods_of_each_deployment(tmp_path):
    """A picture with the right total and the numbers on the wrong Deployment, or unevenly over the nodes, fails."""
    def verdicts(cid, make, *each):
        g = make()
        for col, n in zip((c for grp in g._groups for c in grp["cols"]), each):
            col["each"] = n
        out = _grid_page(g, tmp_path, cid)
        cells, page = check_case.load(out)
        case = next(e for e in EVALS["evals"] if e["id"] == cid)
        counts = [a for a in case["assertions"] if "in" in a]
        assert len(counts) >= 2, cid
        return [check_case.check(a, cells, page, out, None)[0] for a in counts]

    def grid(kind, rows, cols, group=None):
        def make():
            g = ContainerGrid(kind, 140, 160)
            if group is not None:
                g.node_group(group)
            for i, z in enumerate(rows, 1):
                g.node("Node %d" % i, z) if kind == "eks" or len(rows) == 3 else g.zone(z)
            for c in cols:
                g.column(c)
            return g
        return make
    eks = grid("eks", ("1a", "1c"), ("frontend", "api", "worker"), "")
    assert all(verdicts("eks-nodes-and-pods", eks, 1, 2, 1))
    assert not all(verdicts("eks-nodes-and-pods", eks, 2, 1, 1))                 # 4 and 2 instead of 2 and 4
    assert not all(verdicts("eks-nodes-and-pods", eks, 1, [3, 1], 1))            # not even over the nodes
    ec2 = grid("ecs", ("1a", "1c", "1d"), ("web", "api"))
    assert all(verdicts("ecs-ec2-instances", ec2, 2, 1)) and not all(verdicts("ecs-ec2-instances", ec2, 1, 2))
    fargate = grid("ecs", ("1a", "1c"), ("web", "api", "worker"))
    assert all(verdicts("ecs-fargate-services", fargate, 2, 1, 1))
    assert not all(verdicts("ecs-fargate-services", fargate, 1, 1, 2))
    assert not all(verdicts("ecs-fargate-services", fargate, [3, 1], 1, 1))


def test_count_in_a_box_counts_an_icon_with_a_number(tmp_path):
    out = _grid_page(_eks_grid(api=[4, 1]), tmp_path)
    cells, page = check_case.load(out)

    def ok(**kw):
        return check_case.check({"count": "container_1", **kw}, cells, page, out, None)[0]
    api, node = {"of": "stage", "matches": "api"}, {"of": "group_ec2_instance_contents"}
    assert ok(**{"in": [api], "min": 2, "max": 2}) and ok(**{"in": [api], "times": True, "min": 5, "max": 5})
    assert not ok(**{"in": [api, node], "times": True, "min": 4, "max": 4})       # 4 on one node, 1 on the other
    assert ok(**{"in": [api, node], "times": True, "min": 1, "max": 4})
    assert not ok(**{"in": [{"of": "stage", "matches": "nobody"}], "min": 0})     # no such box is no pass
    assert ok(matches="×4", min=1, max=1) and not ok(matches="×5", min=1)


@pytest.mark.parametrize("cid, right", [("eks-nodes-and-pods", "Private subnet (1a, 1c)"),
                                        ("ecs-fargate-services", "Private subnet (1a, 1c)"),
                                        ("ecs-ec2-instances", "Private subnet (1a, 1c, 1d)")])
def test_the_cases_want_no_tier_name_on_a_subnet(cid, right, tmp_path):
    case = next(e for e in EVALS["evals"] if e["id"] == cid)
    labels = [a for a in case["assertions"] if a.get("label_of") == "group_security_group"]

    def ok(name, label):
        d = Diagram(width=1000, height=900)
        d.subnet("public", 100, 100, 600, 160, "public", label.replace("Private", "Public"))
        for i, tier in enumerate(("app", "data")):
            d.subnet(tier, 100, 300 + 200 * i, 600, 160, tier, label)
        out = tmp_path / (name + ".drawio")
        d.save(out)
        cells, page = check_case.load(out)
        return all(check_case.check(a, cells, page, out, None)[0] for a in labels)
    assert ok("right", right)
    assert not ok("tier", right.replace(" (", " (application) (")) and not ok("div", right.replace(" (", "<div>data</div> ("))


def test_a_deployment_is_no_part_of_one_node_and_a_pod_has_its_deployment(tmp_path):
    def found(name, box, pods, also=None):
        d = Diagram(width=1000, height=700)
        d.group("vpc", "VPC", 40, 40, 900, 620, C.VPC, gricon="group_vpc2")
        d.subnet("sn", 80, 100, 820, 520, "app", az="1a, 1c")
        d.frame("cluster", "Amazon EKS<div>cluster</div>", 120, 160, 740, 420, C.COMPUTE, gricon="eks")
        d.group("node", "Node", 160, 300, 660, 160, C.COMPUTE, gricon="group_ec2_instance_contents", az="1a, 1c")
        if box:
            d.stage("dep", "Deployment<div><i>api</i></div>", *box)
        if also:
            d.stage("other", also, 660, 220, 140, 320)
        for i, x in enumerate(pods):
            d.icon("pod-%d" % i, "container_1", "Pod", x, 340, C.COMPUTE)
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return [f[2] for f in _findings(out, "W", "container-levels")]
    over = (460, 220, 180, 320)
    assert not found("right", over, (526,))
    assert not found("no-deployments", None, (526, 700))                 # Pods alone: the request named none
    inside = found("inside", (460, 310, 180, 140), (526,))
    assert len(inside) == 1 and "not part of one node" in inside[0]
    assert not found("other-kind", over, (526, 700), also="CronJob<div><i>report</i></div>")
    outside = found("outside", over, (526, 700))
    assert len(outside) == 1 and outside[0].startswith("pod-1 ") and "belongs to no Deployment" in outside[0]


def test_a_picture_of_version_1_keeps_its_tier_names():
    """A private tier without az= and label= is a call of version 1 and keeps its name, whatever else is in the picture."""
    def labels(frames=False, new=None, **kw):
        d = Diagram(width=1000, height=900)
        for i, tier in enumerate(("public", "app", "data")):
            d.subnet(tier, 100, 100 + 200 * i, 600, 160, tier, **kw)
        if new:
            d.subnet("new", 100, 700, 600, 100, "app", az=new)
        if frames:
            d.az("az-a", "Availability Zone<div>ap-northeast-1a</div>", 140, 40, 250, 700)
        cells = {c.get("id"): c.get("value") for c in ET.fromstring(d.to_xml()).iter("mxCell")}
        return [cells.get(t) for t in ("public", "app", "data", "new")]
    old = ["Public subnet", "Private subnet<div>application</div>", "Private subnet<div>data</div>"]
    assert labels(frames=True) == labels() == old + [None]
    # a revision that adds a subnet in the current way leaves the old ones alone, with frames and without
    assert labels(frames=True, new="1a, 1c") == labels(new="1a, 1c") == old + ["Private subnet (1a, 1c)"]
    assert labels(az="1a, 1c")[:3] == ["Public subnet (1a, 1c)"] + ["Private subnet (1a, 1c)"] * 2
    assert labels(frames=True, label="Private subnet")[1:3] == ["Private subnet"] * 2


def test_the_build_says_when_a_subnet_gets_the_name_of_its_tier(tmp_path):
    """"application" and "data" are not the current style: a new diagram must not get them unnoticed. The NOTE stands under
    the lint findings and stops nothing."""
    def notes(name, args, asked='d.asked("zone-missing", "AZ は書かないで")'):
        gen = tmp_path / (name + ".py")
        gen.write_text("from awsdiagram import C, Diagram\n"
                       "d = Diagram(width=760, height=500)\n"
                       'd.group("vpc", "VPC", 40, 40, 680, 420, C.VPC, gricon="group_vpc2")\n'
                       'd.subnet("sn-app", 70, 100, 620, 140, "app"%s)\n'
                       'd.subnet("sn-data", 70, 280, 620, 140, "data"%s)\n'
                       'd.service("fn", "lambda", "AWS Lambda", 356, 150, C.COMPUTE)\n'
                       'd.service("db", "aurora", "Amazon Aurora", 356, 330, C.DATABASE)\n'
                       'd.edge("e", "fn", "db", (1, 0.5), (1, 0.5), points=[(520, 174), (520, 354)])\n'
                       '%s\nd.save()\n' % (args, args, asked), encoding="utf-8")
        r = _py(SCRIPTS / "build.py", gen, "--lint-only")
        assert r.returncode == 0, r.stdout + r.stderr
        found = [x for x in r.stdout.splitlines() if x.startswith("NOTE:")]
        assert not found or r.stdout.index("== lint") < r.stdout.index("NOTE:")
        return found, r.stdout
    (note,), out = notes("bare", "")
    assert note.startswith("NOTE: sn-app, sn-data: ") and 'NEW diagram: write label="Private subnet"' in note
    assert "REVISION" in note and "leave them" in note
    # the wish "no zones in the labels", as layout.md says: no name, no NOTE, and the declared check matches
    found, out = notes("no-zones", ', label="Private subnet"')
    assert not found and "zone-missing" in out and "  W zone-missing" not in out
    assert not notes("current", ', az="1a, 1c"', asked="")[0]


def test_lint_finds_a_border_through_the_icon_in_a_boxs_corner(tmp_path):
    """Zone frames that start inside the tiers run through every padlock."""
    def found(name, x, y, h):
        d = Diagram(width=1100, height=900)
        d.group("vpc", "VPC", 40, 40, 1000, 800, C.VPC, gricon="group_vpc2")
        for i, tier in enumerate(("public", "app")):
            d.subnet(tier, 160, 200 + 300 * i, 780, 260, tier, None if tier == "public" else "Private subnet")
        d.az("az-a", "Availability Zone<div>ap-northeast-1a</div>", x, y, 360, h)
        d.asked("az-frame", "AZ の枠も描いて")
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return [f[2] for f in _findings(out, "W", "label-crosses-border") if "corner icon" in f[2]]
    assert not found("recipe", 100, 130, 660)                           # above the tiers and outside them
    inside = found("inside", 180, 234, 510)
    assert len(inside) == 2 and "border of az-a runs through the corner icon of public" in "".join(inside)
    assert not found("touching", 200, 130, 660)                          # along the icon's right edge, not over it


def test_the_fixture_of_version_1_builds_with_the_note(tmp_path):
    gen = tmp_path / "orders.py"
    gen.write_text((ROOT / "tests" / "fixtures" / "version-1" / "orders.py").read_text(encoding="utf-8"), encoding="utf-8")
    r = _py(SCRIPTS / "build.py", gen, "--lint-only")
    assert r.returncode == 0 and len(re.findall(r"^NOTE: .*the label says the tier", r.stdout, re.M)) == 1, r.stdout


def test_a_diagram_of_version_2_keeps_its_pink_api_gateway(tmp_path):
    """API Gateway became purple in version 3. A generator of version 2 still builds, and a revision that is about
    something else declares the colour and leaves it (SKILL.md "Revising an existing diagram?")."""
    gen = tmp_path / "orders-api.py"
    body = ("from awsdiagram import C, Diagram\n"
            "d = Diagram(width=900, height=400, plain=True)\n"
            "d.group('cloud', 'AWS Cloud', 40, 40, 820, 320, C.LINE, gricon='group_aws_cloud')\n"
            "d.service('api', 'api_gateway', 'Amazon API Gateway', 180, 180, C.APP_INT)\n"
            "d.service('fn', 'lambda', 'AWS Lambda', 640, 180, C.COMPUTE)\n"
            "d.edge('e', 'api', 'fn', (1, 0.5), (0, 0.5))\n%sd.save()\n")
    gen.write_text(body % "", encoding="utf-8")
    r = _py(SCRIPTS / "build.py", gen, "--lint-only")
    assert r.returncode == 0 and re.search(r"W service-colour +api: api_gateway is drawn in #E7157B", r.stdout), r.stdout
    gen.write_text(body % "d.asked('service-colour', '既存の図のまま')\n", encoding="utf-8")
    r = _py(SCRIPTS / "build.py", gen, "--lint-only")
    assert r.returncode == 0 and "W service-colour" not in r.stdout and "I service-colour" in r.stdout, r.stdout


def test_a_container_grid_one_row_and_the_side_exit():
    """Names without numbers are one row for all the zones; an icon beside such a low cluster may stand under it."""
    g = ContainerGrid("ecs", 140, 160)
    g.zone("1a, 1c")
    g.column("web")
    g.column("api")
    x, y = g.side(g.bottom + 40)
    assert x == 1 and round(g.y + y * (g.bottom - g.y)) == g.bottom - 20
    assert round(g.y + g.side(g.y + 90)[1] * (g.bottom - g.y)) == g.y + 90
    assert g.side(0)[1] > 0


def test_a_container_grid_places_the_database_inside_the_tier():
    """A DB cluster frame under the first or the last column would stick out of the tier; below() and down() say where
    it stands and how the arrow gets there."""
    g = _fargate_grid()
    left = g.x - 40                                                   # the tier's left border
    assert g.below("api", 440) == g.cx("api") and g.down("api", g.cx("api"), 900) == []
    x = g.below("web", 700)
    assert x == left + 30 + 350 > g.cx("web")
    assert g.down("web", x, 900) == [(g.cx("web"), 900), (x, 900)]


def test_lint_finds_a_label_that_nearly_touches_an_icon_or_a_border(tmp_path):
    def found(name, icon_y, h=240, x=276, beside=None):
        d = Diagram(width=800, height=500)
        d.stage("grp", "VPC エンドポイント経由", 200, 100, 200, h)
        d.service("s3", "s3", "Amazon S3", x, icon_y, C.STORAGE)
        if beside:                                                      # under the label, the icon's own
            d.service("ecr", "ecr", "Amazon ECR", x, beside, C.COMPUTE)
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return [f[2] for f in _findings(out, "W", "label-too-close")]
    assert not found("as-in-layout-md", 180)
    top = found("under-the-name", 130)
    assert len(top) == 1 and re.match(r"the label of grp is \d+ px from the icon of s3 \(want 12\)", top[0])
    bottom = found("on-the-bottom-border", 180, h=152)
    assert len(bottom) == 1 and re.match(r"the label of s3 is \d px from the border of grp \(want 6\)", bottom[0])
    # an icon's own label may stand 6 px from the next icon: version 1 drew the internet gateway and the ALB like that
    label_end = 180 + 48 + 2 + 20
    assert not found("next-icon", 180, beside=label_end + 9)
    assert len(found("next-icon-too-close", 180, beside=label_end + 2)) == 1


def test_lint_finds_a_box_that_starts_under_the_name_of_the_box_around_it(tmp_path):
    def found(name, top):
        d = Diagram(width=900, height=560)
        d.subnet("sn", 100, 60, 600, 440, "app", az="1a, 1c")
        d.frame("cluster", "Amazon ECS<div>cluster</div>", 140, 60 + top, 400, 300, C.COMPUTE, gricon="ecs")
        d.icon("task", "ecs_task", "Task", 316, 260, C.COMPUTE, az="1a, 1c")
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return [f[2] for f in _findings(out, "W", "label-too-close")]
    assert not found("as-in-layout-md", 50)
    near = found("too-high", 30)
    assert len(near) == 1 and re.match(r"the label of sn is \d px from the border of cluster \(want 10\)", near[0])


def test_lint_says_how_several_arrows_share_a_face(tmp_path):
    """L2 tfstate-large-other-shape: three sources of one Lambda entered its right face at 0.2, 0.5 and 0.8. "Move the
    TAIL" did not help there, and the agent shipped the drawing with its warnings."""
    def found(name, entries):
        d = Diagram(width=900, height=620)
        d.service("fn", "lambda", "AWS Lambda", 200, 280, C.COMPUTE, label_pos="left")
        for i, ((shape, label), at) in enumerate(zip((("eventbridge", "Amazon EventBridge"), ("sqs", "Amazon SQS"), ("sns", "Amazon SNS")), entries)):
            y = 120 + 160 * i
            d.service("s%d" % i, shape, label, 560, y, C.APP_INT)
            d.edge("e%d" % i, "s%d" % i, "fn", (0, 0.5), at, points=[(420, y + 24), (420, 280 + 48 * at[1])] if y != 280 else None)
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return [f[2] for f in _findings(out, "W") if f[1] not in ("page-margin",)]
    apart = found("apart", [(1, 0.2), (1, 0.5), (1, 0.8)])
    assert len(apart) == 2 and all("3 arrows come in on that face: end them all at (1, 0.5) and let them share" in h for h in apart), apart
    assert found("together", [(1, 0.5)] * 3) == []                      # and followed, the advice leaves no warning
    two = found("two", [(1, 0.2), (1, 0.5)])
    assert len(two) == 1 and "2 arrows come in on that face" in two[0]
    d = Diagram(width=900, height=620)                                  # the same on a top face
    d.service("fn", "lambda", "AWS Lambda", 400, 380, C.COMPUTE)
    for i, x in enumerate((200, 600)):
        d.service("s%d" % i, "sqs", "Amazon SQS", x, 100, C.APP_INT, label_pos="top")
        d.edge("e%d" % i, "s%d" % i, "fn", (0.5, 1), (0.2 + 0.6 * i, 0), points=[(x + 24, 300), (400 + 48 * (0.2 + 0.6 * i), 300)])
    d.save(tmp_path / "top.drawio")
    top = [f[2] for f in _findings(tmp_path / "top.drawio", "W", "arrowhead-off-centre")]
    assert len(top) == 2 and all("2 arrows come in on that face: end them all at (0.5, 0) " in h for h in top)
    alone = found("alone", [(1, 0.2)])
    assert len(alone) == 1 and "move the TAIL" in alone[0]


def test_lint_finds_two_labels_that_read_as_one(tmp_path):
    """L2 tfstate-large-other-shape: the name of S3 under its icon, the name of DynamoDB above the next one, and no
    white between them - a label of four lines, and nothing overlapped."""
    def found(name, build):
        d = Diagram(width=900, height=700)
        build(d)
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return [f[2] for f in _findings(out, "W", "label-too-close") if "read as one" in f[2]]

    def column(gap, pos="top", x=300):
        def build(d):
            d.service("s3", "s3", "Amazon S3<div><i>バケット ×4</i></div>", 300, 100, C.STORAGE)
            end = 100 + 48 + 2 + 2 * 16 * 1.2
            top = 2 + 2 * 16 * 1.2 if pos == "top" else 0
            d.service("ddb", "dynamodb", "Amazon DynamoDB<div><i>テーブル ×7</i></div>", x, end + gap + top, C.DATABASE, label_pos=pos)
        return build
    near = found("touching", column(0))
    assert len(near) == 1 and re.match(r"the label of s3 is 0 px above the label of ddb \(want 12\)", near[0])
    assert len(found("a-line-apart", column(8))) == 1 and not found("far-enough", column(13))
    assert not found("under-the-icon", column(13, pos="bottom")) and not found("beside", column(0, x=480))

    def in_a_box(y, inside=True):
        def build(d):
            d.group("region", "ap-northeast-1", 100, 100, 500, 400, C.REGION, gricon="group_region", dashed=1)
            d.service("pipe", "codepipeline", "AWS<div>CodePipeline</div>", 130 if inside else 620, y, C.DEV_TOOLS, label_pos="top")
        return build
    under_the_name = found("under-the-name-of-the-box", in_a_box(170))
    assert len(under_the_name) == 1 and "the label of region is" in under_the_name[0]
    assert not found("lower-in-the-box", in_a_box(190)) and not found("outside-the-box", in_a_box(170, inside=False))

    def nested(d):                                  # between the names of two boxes runs the border of the inner one
        d.group("vpc", "VPC", 100, 100, 600, 400, C.VPC, gricon="group_vpc2")
        d.subnet("sn", 130, 134, 500, 300, "app", az="1a, 1c")
    assert not found("nested-boxes", nested)

    def edge_label(d):
        d.group("region", "ap-northeast-1", 100, 100, 600, 400, C.REGION, gricon="group_region", dashed=1)
        d.service("a", "lambda", "AWS Lambda", 20, 140, C.COMPUTE)
        d.service("b", "sqs", "Amazon SQS", 500, 140, C.APP_INT)
        d.edge("e", "a", "b", (1, 0.5), (0, 0.5), label="スタンダード", label_dx=-60, label_dy=-20)
    assert len(found("edge-label-under-the-name", edge_label)) == 1


def test_lint_finds_a_waypoint_that_misses_the_axis_of_its_end(tmp_path):
    """L2 tfstate-serverless-single: the lane came in 8 px beside the face centre, the arrowhead lay sideways."""
    def found(name, x, y=500):
        d = Diagram(width=900, height=700)
        d.service("fn", "lambda", "AWS Lambda", 600, 476, C.COMPUTE)
        d.service("db", "dynamodb", "Amazon DynamoDB", 200, 200, C.DATABASE, label_pos="right")
        d.edge("e", "fn", "db", (0, 0.5), (0.5, 1), points=[(x, y)])
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return [f[2] for f in _findings(out, "W", "edge-jog")]
    assert not found("on-the-axis", 224)
    at_head = found("beside-the-head", 232)
    assert len(at_head) == 1 and "e enters db with a step of 8 px" in at_head[0]
    at_tail = found("beside-the-tail", 224, y=506)
    assert len(at_tail) == 1 and "e leaves fn with a step of 6 px" in at_tail[0]
    assert not found("a-turn-of-its-own", 260)


def test_lint_wants_the_plain_elasticache_icon_when_there_is_one_engine(tmp_path):
    def found(name, *stencils):
        d = Diagram(width=900, height=400)
        for i, n in enumerate(stencils):
            (d.service if n == "elasticache" else d.icon)("c%d" % i, n, "Amazon ElastiCache<div><i>Valkey</i></div>",
                                                          100 + 200 * i, 150, C.DATABASE)
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return _findings(out, "W", "engine-icon")
    assert not found("plain", "elasticache")
    assert not found("told-apart", "elasticache_for_valkey", "elasticache_for_redis")
    assert len(found("one-engine", "elasticache_for_valkey")) == 1
    assert len(found("one-engine-twice", "elasticache_for_valkey", "elasticache_for_valkey")) == 1
    # "MySQL" or "Amazon Aurora" written into the icon is no icon, however many engines there are
    assert len(found("wordmark", "rds_mysql_instance")) == 1
    assert len(found("wordmarks", "rds_mysql_instance", "aurora_instance")) == 2
    assert not found("rds-roles", "db_instance", "db_instance_standby")


def test_lint_finds_an_edge_from_outside_the_vpc_to_the_box_of_its_endpoints(tmp_path):
    def found(name, tgt, label="VPC エンドポイント経由", x=1000):
        d = Diagram(width=1300, height=600)
        d.group("vpc", "VPC", 40, 40, 500, 500, C.VPC, gricon="group_vpc2")
        d.subnet("sn", 100, 120, 380, 300, "app", az="1a, 1c")
        d.service("ec2", "ec2", "Amazon EC2", 266, 230, C.COMPUTE, az="1a, 1c")
        d.stage("grp", label, 640, 150, 220, 210)
        d.service("ddb", "dynamodb", "Amazon DynamoDB", 726, 230, C.DATABASE)
        d.service("fn", "lambda", "AWS Lambda", x, 230, C.COMPUTE)
        d.edge("in", "ec2", "grp", (1, 0.5), (0, 0.5))
        d.edge("out", "fn", tgt, (0, 0.5), (1, 0.5))
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return [f[2] for f in _findings(out, "W", "endpoint-from-outside")]
    to_box = found("to-the-box", "grp")
    assert len(to_box) == 1 and "out joins grp, the box of VPC endpoints, to fn" in to_box[0]
    assert not found("to-the-icon", "ddb")
    assert not found("another-box", "grp", label="リージョナルサービス")


def test_lint_finds_the_line_art_of_a_part_under_the_name_of_the_product(tmp_path):
    def found(name, stencil, label):
        d = Diagram(width=600, height=400)
        d.icon("x", stencil, label, 200, 150, C.COMPUTE)
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return _findings(out, "W", "service-as-resource")
    assert len(found("logs", "cloudwatch_logs", "Amazon CloudWatch Logs<div><i>ログ</i></div>")) == 1
    assert len(found("canary", "cloudwatch_synthetics", "Amazon CloudWatch Synthetics")) == 1
    assert not found("a-queue", "queue", "orders-dlq")                      # a part, named as the part
    assert not found("no-square", "eventbridge_scheduler", "Amazon EventBridge Scheduler")


def test_lint_finds_a_node_without_a_pod(tmp_path):
    def found(name, pod):
        d = Diagram(width=900, height=600)
        d.subnet("sn", 100, 60, 600, 460, "app", az="1a, 1c")
        d.frame("cluster", "Amazon EKS<div>cluster</div>", 140, 120, 400, 340, C.COMPUTE, gricon="eks")
        d.group("node", "Managed node<div>Amazon EC2</div>", 180, 190, 300, 200, C.COMPUTE,
                gricon="group_ec2_instance_contents", az="1a, 1c")
        if pod:
            d.icon("pod", "container_1", "Pod", 306, 270, C.COMPUTE)
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return [f[2] for f in _findings(out, "W", "container-levels")]
    assert not found("with-a-pod", True)
    empty = found("empty", False)
    assert len(empty) == 1 and "the Node box node is empty" in empty[0]


def test_lint_says_how_far_to_move_the_borders_of_tiers_that_are_too_wide(tmp_path):
    d = Diagram(width=1400, height=700)
    d.group("vpc", "VPC", 40, 40, 1060, 600, C.VPC, gricon="group_vpc2")
    for i, (tier, label) in enumerate((("app", None), ("data", "Isolated subnet"))):
        d.subnet("sn-" + tier, 100, 120 + 250 * i, 960, 220, tier, az="1a, 1c", **({"label": label} if label else {}))
        d.service("ic-" + tier, "ec2", "Amazon EC2", 556, 200 + 250 * i, C.COMPUTE, az="1a, 1c")
    out = tmp_path / "wide.drawio"
    d.save(out)
    hits = [f[2] for f in _findings(out, "W", "loose-box") if "every subnet tier" in f[2]]
    assert len(hits) == 2 and all(h.startswith("sn-app, sn-data:") for h in hits)      # "Isolated subnet" is a tier too
    assert all(re.search(r"border of all of them \d{3} px inwards", h) for h in hits)


def _wide_tiers(out: Path, left=0, right=0, spine=400, width=710, frame=True, second=None, badge_dy=None, attachment=False, vpcs=1):
    """Two tiers in a VPC with one line down through them, drawn after moving their borders inwards by `left` and
    `right` px. Returns what lint asks for: ({side: px}, the other W findings, the messages)."""
    d = Diagram(width=1500, height=780 * vpcs)
    for n in range(vpcs):
        k, y, x, w = ("", "-2")[n], 780 * n, 100 + left, width - left - right
        d.group("vpc" + k, "VPC", x - 60 - (120 if attachment else 0), y + 60, w + 90 + (120 if attachment else 0), 660, C.VPC, gricon="group_vpc2")
        d.subnet("sn-pub" + k, x, y + 120, w, 180, "public", az="1a, 1c")
        d.subnet("sn-app" + k, x, y + 340, second or w, 340, "app", az="1a, 1c")
        d.service("alb" + k, "elastic_load_balancing", "ALB", spine - 24, y + 120 + (badge_dy or 55), C.NETWORK, az="1a, 1c", label_pos="right")
        d.icon("svc" + k, "ecs_service", "Amazon ECS<div>service</div>", spine - 24, y + 500, C.COMPUTE, az="1a, 1c")
        if frame:
            d.frame("cluster" + k, "Amazon ECS<div>cluster</div>", spine - 160, y + 420, 320, 200, C.COMPUTE, gricon="ecs")
        if badge_dy:
            d.badge_near("b1" + k, "1", "alb" + k, "nw")
        else:
            d.edge("e" + k, "alb" + k, ("cluster" if frame else "svc") + k, (0.5, 1), (0.5, 0))
    if attachment:
        d.icon("tgw", "transit_gateway_attachment", "attachment", 0, 480, C.NETWORK, az="1a, 1c")
    d.save(out)
    found = [f for f in _findings(out, "W") if f[1] not in ("page-margin", "icon-unwired")]
    ask = {}
    for f in found:
        m = re.search(r"^([\w, -]+): every subnet tier .* move the (left|right) border of all of them (\d+) px inwards", f[2])
        if m:
            ask.setdefault(m.group(2), {})[m.group(1)] = int(m.group(3))
    return ask, [f for f in found if "every subnet tier" not in f[2]], [f[2] for f in found if "every subnet tier" in f[2]]


@pytest.mark.parametrize("kw, left, right", [
    (dict(), 55, 55),                                       # L2 tfstate-large-other-shape: down to the 600 px of the grid
    (dict(width=900), 58, 242),                             # the left one stops where the names would meet the line
    (dict(width=1000, spine=420, frame=False), 78, 322),    # ... although the things in the tiers stand further in
    (dict(width=900, spine=345, frame=False), None, 300),   # the line stands right beside the names: they need the room
    (dict(badge_dy=67), None, None),                        # a badge just under the name: near enough to count
], ids=["grid", "names", "part-way", "held", "badge"])
def test_the_advice_for_tiers_that_are_too_wide_can_be_followed(tmp_path, kw, left, right):
    """"80 px inwards" once put the line from the ALB on the names of the tiers, and the agent gave the drawing up and
    shipped it with its warnings. Followed to the letter, the advice leaves none and raises none."""
    ask, before, _ = _wide_tiers(tmp_path / "a.drawio", **kw)
    assert ask and all(set(v) == {"sn-pub, sn-app"} for v in ask.values())
    got = {side: v["sn-pub, sn-app"] for side, v in ask.items()}
    if right:
        assert got == {k: v for k, v in (("left", left), ("right", right)) if v}
    ask, after, _ = _wide_tiers(tmp_path / "b.drawio", **kw, **got)
    assert ask == {} and {f[1] for f in after} <= {f[1] for f in before}, (ask, after)
    assert kw.get("width", 710) - sum(got.values()) >= 600


def test_the_advice_for_tiers_names_every_tier_it_moves(tmp_path):
    # a tier that has the least width already holds the line it stands on: only the other border of the wide one is loose
    ask, _, _ = _wide_tiers(tmp_path / "mixed.drawio", width=900, second=610)
    assert "left" not in ask and set(ask["right"]) == {"sn-pub"}
    ask, _, _ = _wide_tiers(tmp_path / "narrow.drawio", width=900, second=480)      # and one below it gives nothing away
    assert ask == {"right": {"sn-pub": 300}}
    # two VPCs: each has its own line, also where the borders happen to be in line
    ask, _, text = _wide_tiers(tmp_path / "two.drawio", vpcs=2)
    assert set(ask["right"]) == {"sn-pub, sn-app", "sn-pub-2, sn-app-2"}
    # the VPC's border goes with them, unless something else stands in its way
    assert all("and the VPC's with them" in m for m in text)
    _, _, text = _wide_tiers(tmp_path / "attachment.drawio", attachment=True)
    by_side = {side: [m for m in text if "its %s border" % side in m] for side in ("left", "right")}
    assert by_side["left"] and not any("the VPC's" in m for m in by_side["left"]) and all("the VPC's" in m for m in by_side["right"])


def test_lint_finds_a_box_that_sticks_out_of_its_tier(tmp_path):
    def found(name, x, w=440, gricon="aurora"):
        d = Diagram(width=1200, height=560)
        d.group("vpc", "VPC", 40, 40, 1120, 480, C.VPC, gricon="group_vpc2")
        d.subnet("sn-a", 100, 120, 480, 340, "data", az="1a")
        d.subnet("sn-c", 620, 120, 480, 340, "data", az="1c")
        d.frame("db-cluster", "Aurora DB cluster", x, 200, w, 225, C.DATABASE, gricon=gricon)
        d.service("db", "aurora", "Amazon Aurora", x + w // 2 - 24, 280, C.DATABASE, az="1a")
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return [f[2] for f in _findings(out, "W", "box-over-border")]
    assert not found("inside", 120)
    over = found("over", 146)                                           # 6 px past the right border
    assert len(over) == 1 and "db-cluster sticks out 6 px over the border of sn-a" in over[0]
    assert not found("spans-both", 130, w=940)                          # a frame over one subnet per zone, as asked


def test_lint_finds_a_tier_on_the_border_of_its_vpc(tmp_path):
    def found(name, vpc_w):
        d = Diagram(width=900, height=500)
        d.group("vpc", "VPC", 40, 40, vpc_w, 400, C.VPC, gricon="group_vpc2")
        d.subnet("sn", 100, 120, 600, 280, "app", az="1a, 1c")
        d.service("fn", "lambda", "AWS Lambda", 376, 220, C.COMPUTE, az="1a, 1c")
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return [f[2] for f in _findings(out, "W", "box-over-border")]
    assert not found("as-in-layout-md", 690)
    on = found("on-the-border", 660)
    assert len(on) == 1 and "the right side of sn is on the border of vpc (0 px)" in on[0]
    d = Diagram(width=900, height=520)                          # a callout is an annotation, no boundary
    d.group("cloud", "AWS Cloud", 40, 40, 800, 420, C.LINE, gricon="group_aws_cloud")
    d.callout("note", "破線はレプリケーションを表す。", 44, 340, 200)
    out = tmp_path / "callout.drawio"
    d.save(out)
    assert not _findings(out, "W", "box-over-border")


def test_lint_says_what_to_do_about_a_name_that_crosses_a_border(tmp_path):
    """The two lines and the 70 px are for an internet gateway; any other icon gets the general advice."""
    def found(name, method, stencil, label, x):
        d = Diagram(width=1000, height=520)
        d.group("vpc", "VPC", 100, 40, 700, 440, C.VPC, gricon="group_vpc2")
        d.subnet("sn", 160, 120, 600, 300, "public", az="1a, 1c")
        getattr(d, method)("x", stencil, label, x, 220, C.NETWORK)
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return [f[2] for f in _findings(out, "W", "label-crosses-border") if f[2].startswith("x ")]
    gateway = found("gateway", "icon", "internet_gateway", "internet gateway", 776)
    assert len(gateway) == 1 and "internet<div>gateway</div>" in gateway[0]
    other = found("other", "service", "ec2", "Amazon EC2 Auto Scaling group", 170)
    assert other and "internet" not in other[0] and "two lines with <div>" in other[0]


def test_lint_wants_the_service_as_the_column_and_the_instance_as_the_row(tmp_path):
    def found(name, svc, node, task):
        d = Diagram(width=1000, height=700)
        d.group("vpc", "VPC", 40, 40, 900, 620, C.VPC, gricon="group_vpc2")
        d.subnet("sn", 80, 100, 820, 520, "app", az="1a, 1c")
        d.frame("cluster", "Amazon ECS<div>cluster</div>", 120, 160, 740, 420, C.COMPUTE, gricon="ecs")
        d.group("node", "EC2 instance", *node, C.COMPUTE, gricon="group_ec2_instance_contents", az="1a, 1c")
        d.frame("svc", "ECS service", *svc, C.COMPUTE, gricon="ecs_service")
        d.icon("task", "ecs_task", "Task", *task, C.COMPUTE)
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return [f[2] for f in _findings(out, "W", "container-levels")]
    assert not found("column", (460, 220, 180, 320), (160, 300, 660, 120), (526, 324))
    for name, svc in (("band", (300, 330, 400, 90)), ("half-way", (460, 220, 180, 160))):
        wrong = found(name, svc, (400, 300, 200, 220) if name == "band" else (160, 300, 660, 120), (476, 332))
        assert any("cross the wrong way" in w and "ecs_on_ec2.py" in w for w in wrong), (name, wrong)


def test_a_column_without_a_name_says_only_what_it_is(tmp_path):
    """The request names no service: nothing invents one, and nothing in the generator has to."""
    def grid(kind, *names):
        g = ContainerGrid(kind, 540, 630)
        g.node("EC2 instance", "1a, 1c")
        for n in names:
            g.column(n) if n else g.column()
        return g
    for kind, cid, label in (("ecs", "svc", "Amazon ECS<div>service</div>"), ("eks", "dep", "Deployment")):
        d = Diagram(width=1500, height=1100)
        g = grid(kind, "")
        g.draw(d)
        cells = {c.get("id"): c for c in ET.fromstring(d.to_xml()).iter("mxCell")}
        assert cells[cid].get("value") == label
        assert not any(i and (i.endswith("-") or "--" in i) for i in cells)
        x = g.above()
        assert g.drop(x) == ([] if x == g.cx() else [(x, 600), (g.cx(), 600)]) and g.below() == g.below("", 440)
    named = grid("ecs", "orders")
    assert named.cx() == named.cx("orders") and named.cy() == named.cy("orders")     # the only column needs no name
    with pytest.raises(KeyError):
        grid("ecs", "web", "api").cx()
    with pytest.raises(ValueError, match="without a name"):
        grid("ecs", "", "")


def test_lint_wants_the_internet_gateway_on_the_border_of_its_vpc(tmp_path):
    n = iter(range(99))

    def found(x, y, to=None, vpcs=((300, 240, 500, 300),), gricon="group_vpc2", asked=False, size=48):
        d = Diagram(width=1700, height=900)
        for i, box in enumerate(vpcs):
            d.group("vpc%d" % i, "VPC", *box, C.VPC, gricon=gricon)
        d.service("alb", "elastic_load_balancing", "ALB", 500, 366, C.NETWORK)
        d.service("r53", "route_53", "Amazon Route 53", 60, 366, C.NETWORK)
        d.icon("igw", "internet_gateway", "internet<div>gateway</div>", x, y, C.NETWORK, size=size)
        if to:
            d.edge("e", "igw", to, (1, 0.5), (0, 0.5))
        if asked:
            d.asked("gateway-off-border", "internet gateway は VPC の外に描いてください")
        out = tmp_path / ("igw%d.drawio" % next(n))
        d.save(out)
        return [f[2] for f in _findings(out, "W", "gateway-off-border")]
    # beside the border, with an edge into the VPC, or inside the VPC: the message says where it goes
    assert "36 px" in found(240, 366, "alb")[0] and "x=276" in found(240, 366, "alb")[0]
    assert "x=276" in found(320, 366)[0]
    assert "y=216" in found(500, 180, "alb")[0]
    # the nearest point of the outline, not of the lines through its sides: left of the VPC the row stays, however
    # near the VPC's top it is, and following the message ends it
    for x, y, vpc in ((126, 326, (300, 240, 500, 300)), (126, 262, (300, 240, 500, 300)), (900, 500, (300, 240, 500, 300)),
                      (330, 120, (300, 240, 500, 300)), (200, 100, (300, 240, 500, 300)), (330, 366, (300, 240, 500, 300))):
        says = found(x, y, "alb", vpcs=(vpc,))
        assert len(says) == 1, (x, y, says)
        to = {k: int(v) for k, v in re.findall(r"\b([xy])=(-?\d+)", says[0])}
        assert not found(to.get("x", x), to.get("y", y), "alb", vpcs=(vpc,)), (x, y, says)
    assert "ON the border, x=276;" in found(126, 326, "alb")[0]
    assert "x=276, y=216 or further along that side" in found(200, 100, "alb")[0]
    # any side of the VPC, any size of the icon, an edge or none
    for x, y in ((276, 366), (776, 366), (500, 216), (500, 516)):
        assert not found(x, y, "alb") and not found(x, y)
    assert not found(268, 358, "alb", size=64) and not found(276, 366, "alb", gricon="group_vpc")
    # on the border of its own VPC with an edge into another one
    two = ((300, 240, 500, 300), (900, 240, 500, 300))
    assert not found(876, 366, "alb", vpcs=two)
    # nothing tells which VPC it belongs to, or there is no VPC box: silent
    assert not found(100, 700) and not found(200, 366, "r53") and not found(200, 366, "alb", vpcs=())
    assert not found(240, 366, "alb", asked=True)


def test_lint_finds_a_zone_on_an_icon_that_is_in_none(tmp_path):
    """L2 hub-spoke-three-vpcs wrote "internet gateway (2AZ)"; the gateway belongs to the whole VPC."""
    def found(name, shape, label, x, az=None, vpc=True, asked=False, draw="icon"):
        d = Diagram(width=1000, height=700)
        if vpc:
            d.group("vpc", "VPC", 200, 100, 500, 500, C.VPC, gricon="group_vpc2")
            d.subnet("sn", 300, 180, 360, 300, "public", az="1a, 1c")
        getattr(d, draw)("x", shape, label, x, 300, C.NETWORK if draw == "icon" else C.STORAGE, az=az)
        if asked:
            d.asked("zone-outside-vpc", "internet gateway にも AZ を書いて")
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return [f[2] for f in _findings(out, "W", "zone-outside-vpc")]
    igw = ("internet_gateway", "internet<div>gateway</div>", 176)
    hit = found("igw", *igw, az="1a, 1c")
    assert len(hit) == 1 and "x ('internet gateway (2AZ)') stands on the border of a VPC" in hit[0] and "take its az= out" in hit[0]
    assert not found("igw-plain", *igw) and not found("igw-asked", *igw, az="2AZ", asked=True)
    assert "stands outside the VPC" in found("s3", "s3", "Amazon S3", 800, az="3AZ", draw="service")[0]
    assert found("one-zone", "s3", "Amazon S3", 800, az="1aのみ", draw="service")
    assert found("by-hand", "s3", "Amazon S3<div>ap-northeast-1a</div>", 800, draw="service")
    # in the VPC, in a tier or in the band before it, a zone is right
    assert not found("nat", "nat_gateway", "NAT gateway", 450, az="1a, 1c")
    assert not found("attachment", "transit_gateway_attachment", "Transit Gateway<div>attachment</div>", 220, az="1a, 1c")
    # two Regions, the second drawn without its VPC: nothing says that the replica stands outside one
    d = Diagram(width=1700, height=700)
    for i, x in enumerate((40, 860)):
        d.group("region%d" % i, "ap-northeast-%d" % (1 + 2 * i), x, 40, 780, 600, C.REGION, gricon="group_region", dashed=1)
        d.service("db%d" % i, "aurora", "Amazon Aurora", x + 350, 320, C.DATABASE, az="1a, 1c")
    d.group("vpc", "VPC", 100, 120, 660, 480, C.VPC, gricon="group_vpc2")
    d.service("s3", "s3", "Amazon S3", 52, 480, C.STORAGE, az="3AZ")             # in the Region whose VPC is drawn
    d.save(tmp_path / "two-regions.drawio")
    assert [f[2].split(" ")[0] for f in _findings(tmp_path / "two-regions.drawio", "W", "zone-outside-vpc")] == ["s3"]
    # a page that draws no VPC tells nothing, and a number with a letter is no zone
    assert not found("no-vpc", "instance2", "Amazon EC2", 450, az="1a", vpc=False)
    for i, text in enumerate(("Amazon S3<div><i>動画 (4k)</i></div>", "Amazon S3<div>(2x)</div>", "Amazon S3<div>(3 AZ 冗長)</div>")):
        assert bool(found("text%d" % i, "s3", text, 800, draw="service")) == ("AZ" in text), text


def test_a_container_grid_refuses_what_it_cannot_draw():
    with pytest.raises(ValueError, match="zone.. instead of node"):
        ContainerGrid("fargate", 0, 0)
    g = ContainerGrid("eks", 0, 0)
    with pytest.raises(ValueError, match="at least one"):
        g.right
    g.node("Node 1", "1a")
    with pytest.raises(ValueError, match="not both"):
        g.zone("1c")
    with pytest.raises(ValueError, match="comes before"):
        g.node_group()
    g.column("api", [1, 2])
    with pytest.raises(ValueError, match="2 numbers for 1 rows"):
        g.right
    with pytest.raises(KeyError, match="no column 'web'"):
        g._groups[0]["cols"][0]["each"] = 1
        g.cx("web")


def test_lint_still_finds_one_role_drawn_twice_in_a_cluster(tmp_path):
    """Several Pods or tasks are right where the zone is named; in a box for all the zones they are one role twice."""
    def grid(rows, each):
        g = ContainerGrid("ecs", 140, 160)
        for r in rows:
            g.node("EC2 instance", r)
        g.column("web", each)
        g.column("batch")
        return g
    assert not _findings(_grid_page(grid(["1a", "1c"], 2), tmp_path, "rows"), None, "zone-twins")
    hits = _findings(_grid_page(grid(["1a, 1c"], 2), tmp_path, "one-row"), "W", "zone-twins")
    assert len(hits) == 1 and "task-web-1-1 and task-web-1-2" in hits[0][2]

    def nat(d):
        d.icon("n1", "nat_gateway", "NAT gateway", 160, 112, C.NETWORK, az="1a")
        d.icon("n2", "nat_gateway", "NAT gateway", 400, 112, C.NETWORK, az="1c")
    assert _findings(_grid_page(_eks_grid(), tmp_path, "nat", nat), "W", "zone-twins")


def test_lint_counts_a_rows_name_as_contents(tmp_path):
    """A node's name stands left of its Pods; air beside it, or under a name on top, is still a loose box."""
    def row(x, y=180, w=600):
        def draw(d):
            d.group("node", "Node 1<div>m7i.large</div>", 120, 180, w, 120, C.COMPUTE, gricon="group_ec2_instance_contents", az="1a")
            d.icon("p", "container_1", "Pod", x, y + 24, C.COMPUTE)
            d.icon("q", "container_1", "Pod", 120 + w - 90, y + 24, C.COMPUTE)
        return draw

    def left(name, icons):
        out = tmp_path / (name + ".drawio")
        _tier(icons).save(out)
        return [f for f in _findings(out, "W", "loose-box") if "node" in f[2] and "left" in f[2]]
    assert not left("row", row(320))
    assert left("gap", row(480))
    assert left("under", row(320, y=205))


def test_lint_flags_a_load_balancer_outside_the_public_tier(tmp_path):
    d = Diagram(width=1200, height=800)
    d.group("vpc", "VPC", 40, 40, 1100, 700, C.VPC, gricon="group_vpc2")
    d.subnet("sn-pub", 100, 120, 900, 200, "public")
    d.service("alb", "elastic_load_balancing", "ALB", 500, 500, C.NETWORK)        # under the tier, not in it
    out = tmp_path / "lb-out.drawio"
    d.save(out)
    assert _findings(out, "W", "lb-outside-subnet")
    # internet-facing, but in the private tier
    d2 = Diagram(width=1200, height=800)
    d2.group("vpc", "VPC", 40, 40, 1100, 700, C.VPC, gricon="group_vpc2")
    d2.subnet("sn-pub", 100, 120, 900, 200, "public")
    d2.subnet("sn-app", 100, 360, 900, 260, "app")
    d2.service("alb", "elastic_load_balancing", "ALB<div><i>インターネット向け</i></div>", 500, 470, C.NETWORK)
    out2 = tmp_path / "lb-private.drawio"
    d2.save(out2)
    assert [f for f in _findings(out2, "W", "lb-outside-subnet") if "private subnet" in f[2]]


def test_lint_flags_a_frame_that_restates_its_one_icon(tmp_path):
    d = Diagram(width=800, height=600)
    d.frame("f", "Aurora DB cluster", 100, 100, 400, 300, C.DATABASE, gricon="aurora")
    d.service("s", "aurora", "Amazon Aurora", 260, 220, C.DATABASE)
    out = tmp_path / "restates.drawio"
    d.save(out)
    assert _findings(out, "W", "frame-restates-icon")
    # an ECS service around its one task is a level of its own, and so is an Auto Scaling group around an instance
    d2 = Diagram(width=1200, height=600)
    d2.frame("sv", "Amazon ECS<div>service</div>", 100, 100, 400, 300, C.COMPUTE, gricon="ecs_service")
    d2.icon("t", "ecs_task", "Task", 260, 220, C.COMPUTE)
    d2.frame("asg", "Auto Scaling group", 600, 100, 400, 300, C.ASG, gricon="group_auto_scaling_group")
    d2.icon("i", "instance2", "Amazon EC2", 760, 220, C.COMPUTE)
    out2 = tmp_path / "levels.drawio"
    d2.save(out2)
    assert not _findings(out2, "W", "frame-restates-icon")


def test_lint_leaves_a_callout_out_of_the_subnet_rules(tmp_path):
    """A callout's text names subnets and CIDRs; it is not a subnet box."""
    d = Diagram(width=900, height=600)
    d.group("vpc", "VPC<div>10.0.0.0/16</div>", 40, 40, 800, 500, C.VPC, gricon="group_vpc2")
    d.callout("co", "private subnet 10.0.10.0/24 からは NAT 経由で出る。", 100, 100, 340)
    out = tmp_path / "callout.drawio"
    d.save(out)
    # the VPC here is deliberately oversized for a callout alone; the slack rule is another test's
    assert [f for f in lintmod.lint(out) if f[0] in "EW" and f[1] not in ("loose-box", "page-margin")] == []


def _endpoint_picture(tmp_path, grouped: bool):
    """ECS in a VPC reaching S3, ECR and Bedrock to its right: an arrow each, or one box and one arrow."""
    d = Diagram(width=1000, height=640)
    d.group("vpc", "VPC<div>10.0.0.0/16</div>", 40, 40, 500, 560, C.VPC, gricon="group_vpc2")
    d.service("ecs", "ecs", "Amazon ECS", 240, 296, C.COMPUTE)
    if grouped:
        d.stage("grp", "VPC エンドポイント経由", 640, 190, 240, 260)
        for cid, shape, label, y, color in (("s3", "s3", "Amazon S3", 200, C.STORAGE),
                                           ("ecr", "ecr", "Amazon ECR", 270, C.COMPUTE),
                                           ("br", "bedrock", "Amazon Bedrock", 340, C.AIML)):
            d.service(cid, shape, label, 736, y, color)
        d.edge("e1", "ecs", "grp", (1, 0.5), (0, 0.5))
    else:
        for cid, shape, label, y, color in (("s3", "s3", "Amazon S3", 200, C.STORAGE),
                                           ("ecr", "ecr", "Amazon ECR", 296, C.COMPUTE),
                                           ("br", "bedrock", "Amazon Bedrock", 392, C.AIML)):
            d.service(cid, shape, label, 700, y, color)
            d.edge("e-" + cid, "ecs", cid, (1, 0.5), (0, 0.5), points=[(600, 320), (600, y + 24)])
    out = tmp_path / ("grouped.drawio" if grouped else "fan.drawio")
    d.save(out)
    return out


def test_lint_flags_an_arrow_per_regional_service_and_not_one_group_with_one_arrow(tmp_path):
    """Three edges from one icon in a VPC to icons outside it, to its right: group them (layout.md)."""
    fan = _endpoint_picture(tmp_path, grouped=False)
    hits = _findings(fan, "W", "endpoint-fan-out")
    assert hits and "ecs" in hits[0][2] and "s3" in hits[0][2]
    assert not _findings(_endpoint_picture(tmp_path, grouped=True), "W", "endpoint-fan-out")


def test_lint_leaves_two_edges_out_of_a_vpc_alone(tmp_path):
    """Two services outside the VPC is not yet the old fan: only three or more is reported."""
    d = Diagram(width=1000, height=500)
    d.group("vpc", "VPC<div>10.0.0.0/16</div>", 40, 40, 500, 420, C.VPC, gricon="group_vpc2")
    d.service("ecs", "ecs", "Amazon ECS", 240, 220, C.COMPUTE)
    d.service("a", "s3", "Amazon S3", 700, 150, C.STORAGE)
    d.service("b", "ecr", "Amazon ECR", 700, 300, C.COMPUTE)
    d.edge("e1", "ecs", "a", (1, 0.5), (0, 0.5), points=[(600, 244), (600, 174)])
    d.edge("e2", "ecs", "b", (1, 0.5), (0, 0.5), points=[(600, 244), (600, 324)])
    out = tmp_path / "two.drawio"
    d.save(out)
    assert not _findings(out, "W", "endpoint-fan-out")


def test_label_to_the_right_leaves_the_bottom_face_for_one_straight_drop(tmp_path):
    """The load balancer's picture: label_pos="right", one vertical edge, no edge-through-label-face."""
    d = Diagram(width=800, height=600)
    d.service("alb", "elastic_load_balancing", "ALB", 300, 100, C.NETWORK, label_pos="right")
    d.service("ecs", "ecs", "Amazon ECS", 300, 320, C.COMPUTE)
    d.edge("e1", "alb", "ecs", (0.5, 1), (0.5, 0))
    out = tmp_path / "drop.drawio"
    d.save(out)
    assert not _findings(out, "W", "edge-through-label-face")
    # the same edge with the name under the glyph runs through its own label
    d2 = Diagram(width=800, height=600)
    d2.service("alb", "elastic_load_balancing", "ALB", 300, 100, C.NETWORK)
    d2.service("ecs", "ecs", "Amazon ECS", 300, 320, C.COMPUTE)
    d2.edge("e1", "alb", "ecs", (0.5, 1), (0.5, 0))
    out2 = tmp_path / "drop-under.drawio"
    d2.save(out2)
    assert _findings(out2, "W", "edge-through-label-face")


def test_multi_az_example_draws_one_group_one_arrow_and_a_straight_drop(tmp_path):
    """The reference picture keeps both house rules, not only the evals case that says so."""
    drawio = tmp_path / "maz.drawio"
    r = _py(SKILL / "examples" / "multi_az_alb_ecs_aurora.py", drawio, cwd=tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    cells, page = check_case.load(drawio)
    by_id = {c.id: c for c in cells}
    edges = [c for c in cells if c.kind == "edge"]
    # check_case can name a builder box as one end of an edge
    ok = lambda a: check_case.check(a, cells, page, drawio, tmp_path)[0]  # noqa: E731
    assert ok({"edge": {"from": "ecs_service", "to": "stage"}, "min": 1, "max": 1})
    assert ok({"edge": {"from": "ecs_service", "to": "s3"}, "min": 0, "max": 0})
    to_group = [e for e in edges if by_id[e.tgt].kind == "stage"]
    assert len(to_group) == 1 and to_group[0].style.get("exitX") == "1" and to_group[0].style.get("exitY") == "0.5"
    assert to_group[0].style.get("entryX") == "0" and to_group[0].style.get("entryY") == "0.5"
    assert not [c for c in cells if c.kind == "callout"]
    drop = [e for e in edges if by_id[e.src].stencil == "elastic_load_balancing" and by_id[e.tgt].stencil == "ecs_service"]
    assert len(drop) == 1
    assert (drop[0].style.get("exitX"), drop[0].style.get("exitY")) == ("0.5", "1")
    assert (drop[0].style.get("entryX"), drop[0].style.get("entryY")) == ("0.5", "0")
    assert by_id[drop[0].src].style.get("labelPosition") == "right"
    assert "<Array" not in drawio.read_text(encoding="utf-8").split('id="%s"' % drop[0].id)[1].split("</mxCell>")[0]


def test_asked_takes_an_icon_per_zone_only_from_words_about_the_drawing():
    """L2 revise-existing: 「各 AZ のアプリ用サブネットに追加」 was declared as a wish for two icons."""
    for words in ("各 AZ のアプリ用サブネットに ElastiCache (Valkey) を追加", "AZ ごとに置く", "one in each AZ",
                  "リーダー 2 台を、AZ ごとに 1 台ずつ", "各 AZ に分けて配置する", "AZ ごとに並べる",
                  "one NAT gateway per AZ, separately", "リーダーを各 AZ に追加して、結果を表示したい"):
        with pytest.raises(ValueError, match="not how it is drawn"):
            Diagram(width=600, height=400).asked("zone-twins", words)
    for words in ("NAT gateway を AZ ごとに描いて", "2 つ描いて", "アイコンは AZ ごとに", "AZ ごとに分けて表示して",
                  "draw one icon per AZ", "show both NAT gateways"):
        Diagram(width=600, height=400).asked("zone-twins", words)


def test_lint_leaves_twin_icons_outside_a_vpc_to_the_reader(tmp_path):
    """Two Lambda functions with one label, or a gateway in two accounts, may be right: I, not W."""
    d = Diagram(width=900, height=600)
    d.group("acct", "Production account", 40, 40, 800, 500, C.ACCOUNT, gricon="group_account", dashed=1)
    d.icon("n1", "customer_gateway", "Customer gateway", 200, 300, C.NETWORK)
    d.icon("n2", "customer_gateway", "Customer gateway", 600, 300, C.NETWORK)
    out = tmp_path / "acct.drawio"
    d.save(out)
    assert not _findings(out, "W", "zone-twins") and _findings(out, "I", "zone-twins")


def test_lint_flags_two_icons_in_a_redundancy_box(tmp_path):
    d = Diagram(width=900, height=600)
    d.multi_az("mz", 100, 100, 600, 300)
    d.service("a", "ecs", "Amazon ECS", 200, 250, C.COMPUTE)
    d.service("b", "rds", "Amazon RDS", 500, 250, C.DATABASE)   # different icons, still two
    out = tmp_path / "two.drawio"
    d.save(out)
    assert _findings(out, "W", "multi-az-many-icons")


def _pair(tmp_path, name, first, second=("dynamodb", "Amazon DynamoDB", C.DATABASE), form="service"):
    """Two wired icons; `first` is (stencil, label, colour) drawn with `form`."""
    d = Diagram(width=800, height=400)
    draw = d.service if form == "service" else d.icon
    draw("a", first[0], first[1], 100, 100, first[2])
    d.service("b", second[0], second[1], 500, 100, second[2])
    d.edge("e1", "a", "b", (1, 0.5), (0, 0.5))
    out = tmp_path / (name + ".drawio")
    d.save(out)
    return out


def test_lint_names_the_current_stencil_for_a_superseded_one(tmp_path):
    """The agent that drew QuickSight with `quicksight` and ACM with `certificate_manager`
    got no warning, because both names are real. Every row of icons.md's superseded
    table is one W naming its replacement."""
    for old, new in lintmod.SUPERSEDED.items():
        gric = old.startswith("group_")
        d = Diagram(width=800, height=400)
        if gric:
            d.group("g", "Virtual private cloud", 100, 100, 300, 200, C.VPC, gricon=old)
        else:
            d.service("a", old, "Amazon X", 100, 100, C.SECURITY)
            d.service("b", "dynamodb", "Amazon DynamoDB", 500, 100, C.DATABASE)
            d.edge("e1", "a", "b", (1, 0.5), (0, 0.5))
        out = tmp_path / (old + ".drawio")
        d.save(out)
        hits = _findings(out, "W", "stencil-superseded")
        assert hits and new in hits[0][2] and old in hits[0][2], (old, hits)
    for current in set(lintmod.SUPERSEDED.values()):
        assert current not in lintmod.SUPERSEDED
    # the rows icons.md lists, and nothing it does not
    assert {"quicksight", "certificate_manager", "certificate_manager_2", "cloudwatch", "group_vpc"}         == set(lintmod.SUPERSEDED)
    icons_md = (SKILL / "reference" / "icons.md").read_text(encoding="utf-8")
    for old, new in lintmod.SUPERSEDED.items():
        assert "`%s`" % old in icons_md and "`%s`" % new in icons_md, (old, new)
    ok = _tiny(tmp_path, "current", ("quick_suite", "Amazon Quick<div><i>可視化</i></div>", C.SECURITY, "service"))
    assert not _findings(ok, "E") and not _findings(ok, "W")


def test_lint_names_the_call_for_a_stencil_without_a_picture(tmp_path):
    """The registry keeps `iam`, `kms`, `iam_role` ... for old generators, and each is an empty square in the render."""
    registry = Diagram.registry()
    resource_only = lintmod.load_resource_only()
    icons_md = (SKILL / "reference" / "icons.md").read_text(encoding="utf-8")
    for old, call in lintmod.EMPTY.items():
        form, new = re.fullmatch(r'(service|icon)\("(\w+)"\)', call).groups()
        assert {old, new} <= registry and new not in lintmod.EMPTY and new not in lintmod.SUPERSEDED, (old, new)
        assert form == "icon" or new not in resource_only, "%s is line art: icon()" % new
        assert "`%s`" % old in icons_md and re.search(r'[`"]%s[`"]' % new, icons_md), (old, new)
    for form in ("service", "icon"):
        d = Diagram(width=4200, height=300)
        for i, old in enumerate(lintmod.EMPTY):
            getattr(d, form)("x%d" % i, old, "X", 60 + 250 * i, 100, C.SECURITY)
        out = tmp_path / (form + ".drawio")
        d.save(out)                                             # still builds: the names stay in the registry
        hits = [f[2] for f in _findings(out, "W", "stencil-empty")]
        assert len(hits) == len(lintmod.EMPTY) and not _findings(out, "E")
        assert all(any(old in h and "use " + call in h for h in hits) for old, call in lintmod.EMPTY.items())
    ok = _tiny(tmp_path, "role", ("role", "IAM role<div><i>実行ロール</i></div>", C.SECURITY, "icon"))
    assert not _findings(ok, "W", "stencil-empty")


def test_probe_says_what_to_use_instead(tmp_path):
    r = _py(SCRIPTS / "probe.py", "--grep", "iam")
    line = next(x for x in r.stdout.splitlines() if x.startswith("iam_role "))
    assert "no picture" in line and 'icon("role")' in line, r.stdout
    r = _py(SCRIPTS / "probe.py", "--grep", "certificate_manager")
    notes = {x.split()[0]: x for x in r.stdout.splitlines()}
    assert "use certificate_manager_3" in notes["certificate_manager"]
    assert notes["certificate_manager_3"].endswith("]")


def test_lint_finds_a_service_in_a_colour_that_is_not_its_own(tmp_path):
    """L2 revise-existing added AWS WAF in the purple of the CloudFront beside it, and the build was clean."""
    def found(name, shape, colour, asked=False, draw="service"):
        d = Diagram(width=600, height=400)
        getattr(d, draw)("x", shape, "X", 200, 150, colour)
        if asked:
            d.asked("service-colour", "アイコンはすべて灰色で")
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return [f[2] for f in _findings(out, "W", "service-colour")]
    hit = found("waf-purple", "waf", C.NETWORK)
    assert len(hit) == 1 and "waf is drawn in #8C4FFF" in hit[0] and "C.SECURITY (#DD344C)" in hit[0]
    assert not found("waf-red", "waf", C.SECURITY)
    assert "C.DATABASE / C.DEV_TOOLS (#C925D1)" in found("build-orange", "codebuild", C.COMPUTE)[0]
    assert found("navy", "s3", C.DARK)                                      # a theme-aware pair counts by its first value
    assert not found("grey-as-asked", "s3", C.GRAY, asked=True)
    # the draw.io sidebar and version 2 of this skill had API Gateway in pink and DMS in teal; the package has neither
    assert "C.NETWORK (#8C4FFF)" in found("api-pink", "api_gateway", C.APP_INT)[0] and not found("api-purple", "api_gateway", C.NETWORK)
    assert "C.DATABASE / C.DEV_TOOLS (#C925D1)" in found("dms-teal", "database_migration_service", C.AIML)[0]
    assert not found("dms-purple", "database_migration_service", C.DATABASE)
    # AWS itself files Compute Optimizer under Compute and under Management Tools: either colour
    assert not found("co-orange", "compute_optimizer", C.COMPUTE) and not found("co-pink", "compute_optimizer", C.APP_INT)
    # the earlier name of a service is judged by the name that replaces it: the other W asks for quick_suite, in red
    assert not found("old-name", "quicksight", C.SECURITY) and "C.SECURITY" in found("old-name-2", "quicksight", C.NETWORK)[0]
    # no official square to compare with: a part of a service, and a name of a category the package does not have
    assert not found("line-art", "waf_rule", C.NETWORK, draw="icon") and not found("retired", "robomaker", C.STORAGE)


def test_the_registry_holds_the_official_colours():
    """`categories.*.fillColor` used to be the palette of the draw.io sidebar, wrong for ten categories, and one
    category was written twice - a reader sees the second."""
    def once(pairs):
        keys = [k for k, _ in pairs]
        assert len(keys) == len(set(keys)), [k for k in keys if keys.count(k) > 1]
        return dict(pairs)
    text = (SKILL / "reference" / "aws4-shapes.json").read_text(encoding="utf-8")
    cats = json.loads(text, object_pairs_hook=once)["categories"]
    values = {getattr(C, k) for k in lintmod.SERVICE_COLOURS}
    for name, v in cats.items():
        assert v["fillColor"] in values or v["fillColor"] is None or name in ("groups", "sub_resources"), (name, v["fillColor"])
    colours = lintmod.load_service_colours()
    # the table of icons.md, by stencil name
    for constant, names in {
        "COMPUTE": "ec2 lambda fargate elastic_beanstalk batch ecs eks ecr elemental_medialive",
        "DATABASE": "rds aurora dynamodb elasticache documentdb_with_mongodb_compatibility neptune memorydb_for_redis "
                    "database_migration_service",
        "STORAGE": "s3 elastic_block_store elastic_file_system fsx backup cost_explorer snowball",
        "NETWORK": "vpc elastic_load_balancing route_53 cloudfront transit_gateway direct_connect site_to_site_vpn client_vpn "
                   "vpc_privatelink global_accelerator api_gateway kinesis_data_streams kinesis_data_firehose glue athena lake_formation "
                   "elasticsearch_service managed_streaming_for_kafka emr redshift sagemaker_2",
        "AIML": "bedrock bedrock_agentcore sagemaker comprehend rekognition_2 textract transcribe polly lex datasync "
                "transfer_family workspaces",
        "SECURITY": "identity_and_access_management key_management_service cognito waf shield certificate_manager_3 "
                    "secrets_manager directory_service guardduty amplify quick_suite simple_email_service connect",
        "APP_INT": "eventbridge sqs sns step_functions appflow mq cloudwatch_2 systems_manager cloudtrail config "
                   "cloudformation organizations",
        "DEV_TOOLS": "codepipeline codebuild codedeploy codecommit codeartifact xray",
        "IOT": "iot_core greengrass iot_sitewise",
    }.items():
        for n in names.split():
            assert getattr(C, constant) in colours[n], (constant, n, colours.get(n))


def test_lint_flags_a_line_art_name_drawn_as_a_service_tile(tmp_path):
    """cloudfront_functions exists only as a resource icon; d.service() paints it on a
    filled square, a form AWS never ships. d.icon() is right, and a name the registry
    lists in both forms (certificate_manager_3 has a service entry) is left alone."""
    wrong = _pair(tmp_path, "tile", ("cloudfront_functions", "CloudFront Function", C.NETWORK))
    hits = _findings(wrong, "W", "resource-as-service")
    assert hits and "cloudfront_functions" in hits[0][2] and "d.icon()" in hits[0][2]
    right = _tiny(tmp_path, "lineart", ("cloudfront_functions", "CloudFront Function<div><i>書き換え</i></div>", C.NETWORK, "icon"))
    assert not _findings(right, "E") and not _findings(right, "W")
    both = _tiny(tmp_path, "both", ("certificate_manager_3", "AWS Certificate Manager<div><i>証明書</i></div>", C.SECURITY, "service"))
    assert not _findings(both, "E") and not _findings(both, "W")


def test_lint_lists_an_icon_no_edge_touches_but_not_a_nat_gateway(tmp_path):
    d = Diagram(width=1000, height=500)
    d.service("a", "lambda", "AWS Lambda", 100, 100, C.COMPUTE)
    d.service("b", "dynamodb", "Amazon DynamoDB", 500, 100, C.DATABASE)
    d.edge("e1", "a", "b", (1, 0.5), (0, 0.5))
    d.service("cache", "elasticache", "Amazon ElastiCache", 100, 300, C.DATABASE)    # the request relates it to Lambda
    d.icon("nat", "nat_gateway", "NAT gateway", 500, 300, C.NETWORK)                 # placed, not wired
    d.stage("st", "VPC エンドポイント経由", 700, 60, 200, 200)
    d.service("ecr", "ecr", "Amazon ECR", 776, 100, C.COMPUTE)                       # wired through its box
    d.edge("e2", "b", "st", (1, 0.5), (0, 0.5))
    out = tmp_path / "unwired.drawio"
    d.save(out)
    hits = _findings(out, "I", "icon-unwired")
    assert [h[2].split()[0] for h in hits] == ["cache"], hits
    assert not _findings(out, "W", "icon-unwired") and not _findings(out, "E")
    assert not _findings(_tiny(tmp_path), None, "icon-unwired")


def test_check_case_reads_an_edge_into_a_redundancy_box_as_an_edge_into_its_icon(tmp_path):
    """A request may still ask for the multi_az() box; an arrow that ends on it reaches the
    one icon it holds. A box holding two icons stands for neither."""
    d = Diagram(width=900, height=500)
    d.service("pipe", "codepipeline", "AWS CodePipeline", 100, 300, C.APP_INT)
    d.multi_az("mz", 400, 200, 340, 200, label_bottom=True)
    d.service("svc", "ecs", "Amazon ECS", 546, 250, C.COMPUTE)
    d.edge("e1", "pipe", "mz", (1, 0.5), (0, 0.5))
    out = tmp_path / "box.drawio"
    d.save(out)
    cells, page = check_case.load(out)
    ok = lambda spec: check_case.check({"edge": spec, "min": 1}, cells, page, out, None)[0]  # noqa: E731
    assert ok({"from": "codepipeline", "to": "ecs"})
    assert ok({"from": "codepipeline", "to": "multi_az"})
    assert not ok({"from": "codepipeline", "to": "dynamodb"})
    assert not ok({"from": "ecs", "to": "codepipeline"})
    assert ok({"from": "ecs", "to": "codepipeline", "undirected": True})
    assert not _findings(out, "W", "arrowhead-off-centre")                      # the box's face centre
    d.service("db", "rds", "Amazon RDS", 640, 250, C.DATABASE)                  # a second icon in the box
    out2 = tmp_path / "box2.drawio"
    d.save(out2)
    cells, page = check_case.load(out2)
    assert not ok({"from": "codepipeline", "to": "ecs"})


def test_az_label_bottom_moves_the_label_to_the_bottom_border(tmp_path):
    d = Diagram(width=900, height=600)
    d.az("az", "Availability Zone<div>ap-northeast-1c</div>", 100, 100, 400, 300, label_bottom=True)
    out = tmp_path / "az.drawio"
    d.save(out)
    xml = out.read_text(encoding="utf-8")
    assert "verticalAlign=bottom" in xml


def test_lint_flags_slack_around_the_drawing_and_inside_a_box(tmp_path):
    """layout.md "Margins": the page hugs the drawing, a boundary hugs its contents."""
    d = Diagram(width=1600, height=900, panel_x=1200, panel_w=400)
    d.title("テスト図", "余白の多い図。")
    d.group("cloud", "AWS Cloud", 40, 190, 1000, 600, C.LINE, gricon="group_aws_cloud")   # 110 px of page under it, 160 before the panel
    d.service("a", "lambda", "AWS Lambda", 400, 400, C.COMPUTE)                            # 300 px from the Cloud's left border
    out = tmp_path / "slack.drawio"
    d.save(out)
    assert _findings(out, "W", "page-margin")
    assert _findings(out, "W", "loose-box")
    tight = _tiny(tmp_path)
    assert not _findings(tight, "W", "page-margin") and not _findings(tight, "W", "loose-box")


def test_lint_slack_rule_spares_the_grid_boxes(tmp_path):
    """The tiers share one width, set by the widest of them, so a tier with less in it is not measured
    sideways; and a box may be as wide as its own label needs."""
    d = Diagram(width=1240, height=780)
    d.title("テスト図")
    d.subnet("sn-pub", 40, 190, 1160, 215, "public", az="1a, 1c")
    d.service("alb", "elastic_load_balancing", "ALB", 596, 260, C.NETWORK, az="1a, 1c")
    d.subnet("sn-app", 40, 470, 1160, 280, "app", az="1a, 1c")
    d.service("a", "rds", "Amazon RDS<div><i>プライマリ</i></div>", 120, 580, C.DATABASE, az="1a")
    d.service("b", "rds", "Amazon RDS<div><i>スタンバイ</i></div>", 1072, 580, C.DATABASE, az="1c")
    d.edge("e", "a", "b", (1, 0.5), (0, 0.5), dashed=1)
    out = tmp_path / "grid.drawio"
    d.save(out)
    assert not _findings(out, "W", "loose-box"), _findings(out, "W", "loose-box")
    assert not _findings(out, "W", "page-margin")


def test_lint_allows_one_tier_width_across_vpcs(tmp_path):
    """layout.md "Hub and several VPCs": the stacked VPCs have the grid's tier width, so a tier with one icon in
    it has air at the sides. Wider than that is still loose."""
    def build(w):
        d = Diagram(width=w + 300, height=900)
        for n, tier, y in (("a", "app", 40), ("b", "private", 460)):
            d.group("vpc-" + n, "VPC", 40, y, w + 60, 380, C.VPC, gricon="group_vpc2")
            d.subnet("sn-" + n, 70, y + 60, w, 290, tier, az="1a, 1c")
            d.service("db-" + n, "rds", "Amazon RDS", 70 + w // 2 - 24, y + 150, C.DATABASE, az="1a のみ")
        out = tmp_path / ("w%d.drawio" % w)
        d.save(out)
        return [f[2] for f in _findings(out, "W", "loose-box") if re.search(r"(left|right) border", f[2])]
    assert build(600) == []
    assert build(900)


@pytest.mark.parametrize("zones", ["1aのみ", "1a のみ", "1aと1c", "1a と 1c", "ap-northeast-1aのみ", "3 AZ構成", "2 つの AZ"])
def test_lint_reads_zones_written_without_a_space(tmp_path, zones):
    """In Python a Japanese character is a word character, so \\b does not end `1a` in 1aのみ."""
    d = Diagram(width=900, height=500)
    d.group("vpc", "VPC", 40, 40, 700, 300, C.VPC, gricon="group_vpc2")
    d.subnet("sn", 80, 100, 620, 200, "data", az=zones)
    d.service("db", "rds", "Amazon RDS", 360, 160, C.DATABASE, az=zones)
    out = tmp_path / "zones.drawio"
    d.save(out)
    assert not _findings(out, "W", "zone-missing")
    assert lintmod.ZONE_LIST.sub("", zones).strip() in ("", "構成")
    for not_a_zone in ("m5a.large", "t3a", "10.0.1.0/24", "ap-northeast-1", "v1a"):
        assert not lintmod.ZONE.search(not_a_zone), not_a_zone


def test_lint_reads_a_tier_that_sticks_out_of_its_vpc(tmp_path):
    """A half-finished layout: lint has to say what is wrong, not stop with a traceback."""
    d = Diagram(width=900, height=600)
    d.group("vpc", "VPC", 40, 40, 500, 500, C.VPC, gricon="group_vpc2")
    d.subnet("sn", 100, 120, 700, 300, "app", az="1a, 1c")                        # 260 px past the VPC's border
    d.service("db", "rds", "Amazon RDS", 430, 240, C.DATABASE, az="1a のみ")
    out = tmp_path / "out-of-vpc.drawio"
    d.save(out)
    assert [f for f in _findings(out, "W", "loose-box") if "sn" in f[2]]


def test_render_refuses_to_write_a_drawio_png(tmp_path):
    src = _tiny(tmp_path)
    r = _py(SCRIPTS / "render.py", src, "-o", tmp_path / "trap.drawio.png")
    assert r.returncode != 0 and "no diagram inside it" in (r.stdout + r.stderr)


# ------------------------------------------------------------------ build.py (no rendering)
_GENERATOR = '''import sys
{path_line}
from awsdiagram import C, Diagram
d = Diagram(width=600, height=300)
d.service("a", "lambda", "AWS Lambda", {x}, 100, C.COMPUTE)
{save}
'''


def _generator(tmp_path: Path, name: str, path_line="", x=100, save="d.save(sys.argv[1])") -> Path:
    gen = tmp_path / (name + ".py")
    gen.write_text(_GENERATOR.format(path_line=path_line, x=x, save=save), encoding="utf-8")
    return gen


def test_build_needs_no_sys_path_line_and_ends_with_the_lint_verdict(tmp_path):
    """SKILL.md step 4: a generator imports the builder without a path of its own."""
    r = _py(SCRIPTS / "build.py", _generator(tmp_path, "plain"), "--lint-only")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "== lint" in r.stdout and "NOTE:" not in r.stdout
    # the page is far bigger than one icon, so lint has W to report, and says so last
    tail = r.stdout.split("NOT CLEAN")
    assert len(tail) == 2, r.stdout
    assert 'd.asked("page-margin"' in tail[1]                      # a question of style: the line to add, if asked for


def test_build_takes_a_W_the_request_asks_for(tmp_path):
    """SKILL.md "The request wins": the generator says what was asked for, and the build is clean."""
    save = 'd.asked("page-margin", "A4 横の比率で、余白は広めに")\nd.save(sys.argv[1])'
    r = _py(SCRIPTS / "build.py", _generator(tmp_path, "wide", save=save), "--lint-only")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "NOT CLEAN" not in r.stdout and "asked for by the user" in r.stdout and "NOTE:" not in r.stdout
    # a declaration that no longer matches anything would hide the next slip of that kind: name it
    stale = save.replace("d.save", 'd.asked("subnet-cidr", "CIDR も書いて")\nd.save')
    r = _py(SCRIPTS / "build.py", _generator(tmp_path, "stale", save=stale), "--lint-only")
    notes = [x for x in r.stdout.splitlines() if x.startswith("NOTE:")]
    assert len(notes) == 1 and 'd.asked("subnet-cidr", ..) matches nothing' in notes[0]
    # what is not a question of style stops right there
    save = 'd.asked("overlap", "重なってもよい")\nd.save(sys.argv[1])'
    r = _py(SCRIPTS / "build.py", _generator(tmp_path, "overlap", save=save), "--lint-only")
    assert r.returncode != 0 and "not a question of style" in r.stdout + r.stderr


def test_a_generator_run_on_its_own_leaves_no_drawio_behind(tmp_path):
    """`python <name>.py` used to write <name>.drawio into the working
    directory through a default path copied from the examples, and nothing removed it.
    d.save() writes only where build.py points it; alone, it names the command."""
    for example in EXAMPLES:
        text = example.read_text(encoding="utf-8")
        assert text.rstrip().splitlines()[-1].startswith("d.save()"), example.name
        assert not re.search(r'["\'][\w-]+\.drawio["\']', text), "%s names a .drawio to write" % example.name
    gen = _generator(tmp_path, "alone", path_line="sys.path.insert(0, %r)" % str(SCRIPTS), save="d.save()")
    r = _py(gen, cwd=tmp_path)
    assert r.returncode != 0 and "build.py" in r.stderr and "alone.py" in r.stderr
    assert sorted(p.name for p in tmp_path.iterdir()) == ["alone.py"]
    r = _py(SCRIPTS / "build.py", gen, "--lint-only", cwd=tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    assert not list(tmp_path.glob("*.drawio"))


def test_build_says_nothing_extra_about_a_clean_example():
    """A shipped example has no W and its sys.path line points at this very
    builder, so neither NOT CLEAN nor a NOTE appears."""
    r = _py(SCRIPTS / "build.py", SKILL / "examples" / "serverless_api.py", "--lint-only")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "NOT CLEAN" not in r.stdout and "NOTE:" not in r.stdout


_STALE_BUILDER = 'raise ImportError("a stale copy of the builder was imported")\n'


def test_build_uses_its_own_builder_over_a_versioned_path(tmp_path):
    """An older generator points sys.path at another copy of the builder (a
    plugin cache directory of an earlier release); build.py still builds with
    its own and names the line to delete."""
    old = tmp_path / "old-release"
    old.mkdir()
    (old / "awsdiagram.py").write_text(_STALE_BUILDER, encoding="utf-8")
    gen = _generator(tmp_path, "pinned", path_line="sys.path.insert(0, %r)" % str(old))
    r = _py(SCRIPTS / "build.py", gen, "--lint-only")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "NOTE:" in r.stdout and "old-release" in r.stdout
    # d.asked() reads lint.py: that one, too, is this skill's and not the old release's
    (old / "lint.py").write_text("", encoding="utf-8")
    save = 'd.asked("page-margin", "余白は広めに")\nd.save(sys.argv[1])'
    gen = _generator(tmp_path, "pinned-asked", path_line="sys.path.insert(0, %r)" % str(old), save=save)
    r = _py(SCRIPTS / "build.py", gen, "--lint-only")
    assert r.returncode == 0 and "asked for by the user" in r.stdout, r.stdout + r.stderr
    # ... and the generator still finds a module of its own beside it
    (tmp_path / "my_numbers.py").write_text("X = 100\n", encoding="utf-8")
    r = _py(SCRIPTS / "build.py", _generator(tmp_path, "beside", path_line="import my_numbers"), "--lint-only")
    assert r.returncode == 0, r.stdout + r.stderr


def test_build_ignores_a_copy_of_the_builder_beside_the_generator(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    (work / "awsdiagram.py").write_text(_STALE_BUILDER, encoding="utf-8")
    r = _py(SCRIPTS / "build.py", _generator(work, "beside"), "--lint-only")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "NOTE:" in r.stdout and "beside it" in r.stdout


def test_build_names_a_sys_path_line_to_a_version_that_is_gone(tmp_path):
    gone = tmp_path / "plugins" / "cache" / "aws-koseizu" / "1.0.0" / "skills" / "draw" / "scripts"
    gen = _generator(tmp_path, "gone", path_line="sys.path.insert(0, %r)" % str(gone))
    r = _py(SCRIPTS / "build.py", gen, "--lint-only")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "NOTE:" in r.stdout and "does not exist" in r.stdout


def test_build_keeps_the_generator_directory_on_sys_path(tmp_path):
    """`python <generator>` lets it import a helper module beside it; so does build.py."""
    (tmp_path / "helper.py").write_text("X = 100\n", encoding="utf-8")
    gen = _generator(tmp_path, "uses-helper", path_line="from helper import X")
    r = _py(SCRIPTS / "build.py", gen, "--lint-only")
    assert r.returncode == 0, r.stdout + r.stderr


def test_build_stops_on_an_E_and_on_a_generator_that_writes_nothing(tmp_path):
    off_page = _generator(tmp_path, "offpage", x=590)        # the glyph runs off the 600 px page: E out-of-page
    r = _py(SCRIPTS / "build.py", off_page)
    assert r.returncode != 0 and "lint reported an E" in r.stdout + r.stderr
    assert not (tmp_path / "offpage.drawio.png").exists()
    silent = _generator(tmp_path, "silent", save="pass")
    r = _py(SCRIPTS / "build.py", silent, "--lint-only")
    assert r.returncode != 0 and "wrote no diagram" in r.stdout + r.stderr


# ------------------------------------------------------------------ check_case itself
def test_check_case_vocabulary(tmp_path):
    src = _tiny(tmp_path)
    cells, page = check_case.load(src)
    ok = lambda a: check_case.check(a, cells, page, src, tmp_path)[0]  # noqa: E731
    assert ok({"lint": "clean"})
    assert ok({"count": "lambda", "min": 1, "max": 1})
    assert not ok({"count": "lambda", "min": 2})
    assert ok({"count": "group_region", "form": "group", "min": 1})
    assert ok({"inside": "lambda", "of": "group_region"})
    assert ok({"inside": "lambda", "of": ["group_vpc", "group_region"]})
    # by label text: the main (first) label line, for something no stencil names
    assert ok({"inside_text": "AWS Lambda", "of": "group_region"})
    assert not ok({"outside_text": "AWS Lambda", "of": "group_region"})
    assert not ok({"inside_text": "no such label", "of": "group_region"})   # nothing matches: not a pass
    assert not ok({"outside": "lambda", "of": "group_aws_cloud"})
    assert ok({"edge": {"from": "lambda", "to": "dynamodb", "dashed": False}, "min": 1})
    assert not ok({"edge": {"from": "lambda", "to": "dynamodb", "dashed": True}, "min": 1})
    assert not ok({"edge": {"from": "dynamodb", "to": "lambda"}, "min": 1})
    assert ok({"edge": {"from": "dynamodb", "to": "lambda", "undirected": True}, "min": 1})
    assert ok({"labels_english": True})
    assert ok({"prose": "ja"})
    assert not ok({"prose": "en"})
    assert ok({"steps": {"min": 1, "max": 1}})
    assert ok({"no_branding": True})
    assert ok({"no_text_matching": r"\b\d{12}\b"})
    assert ok({"text_matching": "DynamoDB", "min": 1})
    assert ok({"role_italic": "lambda", "min": 1})
    assert ok({"files": ["*.drawio"]})
    assert not ok({"files": ["*.drawio.png"]})
    assert ok({"page": {"min_w": 1000, "max_w": 1300}})


def test_check_case_catches_japanese_in_service_label(tmp_path):
    d = Diagram(width=600, height=400)
    d.service("a", "ecs", "Amazon ECS サービス", 100, 100, C.COMPUTE)
    out = tmp_path / "ja.drawio"
    d.save(out)
    cells, page = check_case.load(out)
    assert not check_case.check({"labels_english": True}, cells, page, out, None)[0]


def test_check_case_catches_branding(tmp_path):
    d = Diagram(width=600, height=400)
    d.group("c", "AWS Cloud", 20, 20, 500, 300, C.LINE, gricon="group_aws_cloud_alt")
    d.footer("AWS Reference Architecture")
    out = tmp_path / "brand.drawio"
    d.save(out)
    cells, page = check_case.load(out)
    ok, msg = check_case.check({"no_branding": True}, cells, page, out, None)
    assert not ok and "group_aws_cloud_alt" in msg and "Reference Architecture" in msg
    # lint reports the same two things, so a branded diagram is NOT CLEAN before any case judges it
    assert "group_aws_cloud_alt" in _findings(out, "W", "branding")[0][2]
    assert "Reference Architecture" in _findings(out, "W", "aws-publication")[0][2]


def test_the_logo_can_be_asked_for_and_the_marks_of_an_aws_publication_cannot(tmp_path):
    """reference/style.md "Branding": the request gets the logo and its own copyright line; the wordmark, the review
    line and Amazon's copyright notice stay out whoever asks."""
    d = Diagram(width=600, height=400)
    with pytest.raises(ValueError, match="not a question of style"):
        d.asked("aws-publication", "AWS の著作権表示も入れて")

    def build(name, footer):
        d = Diagram(width=600, height=400)
        d.group("c", "AWS Cloud", 20, 20, 500, 300, C.LINE, gricon="group_aws_cloud_alt")
        d.footer(footer)
        d.asked("branding", "AWS のロゴと著作権表示を入れて")
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return out
    out = build("own", "© 2026 Example Inc. All rights reserved.")
    assert not _findings(out, "W", "branding") and not _findings(out, "W", "aws-publication")
    assert len(_findings(out, "I", "branding")) >= 2
    # a disclaimer or a trademark line names the company and says the opposite: the request can have it
    for i, text in enumerate(["Not an official AWS publication. AWS is a trademark of Amazon Web Services, Inc.",
                              "「AWS」は Amazon Web Services, Inc. またはその関連会社の商標です。"]):
        out = build("disclaimer%d" % i, text)
        assert not _findings(out, "W", "aws-publication") and not _findings(out, "W", "branding"), text
        assert len(_findings(out, "I", "branding")) >= 2, text
    for i, text in enumerate(["© 2026, Amazon Web Services, Inc. or its affiliates. All rights reserved.",
                              "Amazon Web Services, Inc. or its affiliates. All rights reserved.",
                              "© 2026 Amazonの資料", "AWS Reference Architecture", "AWS リファレンスアーキテクチャ",
                              "AWS リファレンスアーキテクチャ: EC サイト",
                              "Reviewed for technical accuracy December 1, 2026"]):
        assert _findings(build("aws%d" % i, text), "W", "aws-publication"), text
    for i, text in enumerate(["AWS リファレンスアーキテクチャに沿った構成", "参考: AWS リファレンスアーキテクチャ"]):
        assert not _findings(build("sentence%d" % i, text), "W", "aws-publication"), text


def test_lint_flags_a_disclaimer_an_account_id_and_an_arn(tmp_path):
    """What used to be prose in SKILL.md: no disclaimer under the drawing, no real identifiers."""
    def build(name, account_label, note):
        d = Diagram(width=900, height=500)
        d.group("acct", account_label, 40, 40, 820, 380, C.ACCOUNT, gricon="group_account")
        d.service("ecs", "ecs", "Amazon ECS", 400, 200, C.COMPUTE)
        d.text("t", note, 40, 440, 800, 28)
        out = tmp_path / (name + ".drawio")
        d.save(out)
        return out
    out = build("ids", "Production account 123456789012", "role: arn:aws:iam::role/deploy")
    assert {f[2].split(":")[0] for f in _findings(out, "W", "account-id")} == {"acct", "t"}
    assert _findings(build("disc", "Production account", "この図は AWS の公式発行物ではありません。"), "W", "branding")
    out = build("ok", "Production account", "10.0.0.0/16、2026-11-27、12 個のタスク")
    assert not _findings(out, "W", "account-id") and not _findings(out, "W", "branding")


def test_lint_flags_a_hand_made_stage_box(tmp_path):
    """Seen in L2 (iot-streaming-stages): the fourth stage box drawn with group() and a
    left-aligned label, so that an edge could enter through the top centre."""
    def build(by_hand: bool):
        d = Diagram(width=900, height=500)
        if by_hand:
            d.group("viz", "可視化", 300, 100, 300, 260, C.STAGE, dashed=1, dash="3 3", align="left")
        else:
            d.stage("viz", "可視化", 300, 100, 300, 260)
        d.multi_az("mz", 80, 100, 160, 260)                      # grey and dashed too, label centred
        d.service("qs", "quick_suite", "Amazon QuickSight", 410, 200, C.NETWORK)
        out = tmp_path / ("stage-%s.drawio" % by_hand)
        d.save(out)
        return out
    assert [f[2].split(":")[0] for f in _findings(build(True), "W", "stage-form")] == ["viz"]
    assert not _findings(build(False), None, "stage-form")


def test_lint_flags_an_agentcore_icon_inside_a_tile(tmp_path):
    """An AgentCore capability is a plain icon: a tile() around it is W agentcore-in-tile; a tile
    around anything else, and an AgentCore icon with no box, are not."""
    def build(name, icon, boxed):
        d = Diagram(width=900, height=400)
        if boxed:
            d.tile("tl", "実行環境", 300, 100, 200, 180)
        d.service("ac", icon, "AgentCore Runtime", 376, 160, C.AIML)
        out = tmp_path / ("tile-%s.drawio" % name)
        d.save(out)
        return out
    assert [f[2].split(":")[0] for f in _findings(build("hit", "bedrock_agentcore", True), "W", "agentcore-in-tile")] == ["tl"]
    assert not _findings(build("plain", "bedrock_agentcore", False), None, "agentcore-in-tile")
    assert not _findings(build("other", "bedrock", True), None, "agentcore-in-tile")


def test_lint_flags_what_is_not_on_aws_inside_the_aws_cloud(tmp_path):
    """A Corporate data center box or an on-premises server glyph never sits inside AWS Cloud."""
    def build(inside: bool):
        d = Diagram(width=1200, height=500)
        d.group("cloud", "AWS Cloud", 40, 40, 700, 420, C.LINE, gricon="group_aws_cloud")
        d.service("fn", "lambda", "AWS Lambda", 200, 220, C.COMPUTE)
        x = 420 if inside else 820
        d.group("dc", "Corporate data center", x, 120, 260, 240, C.ONPREM, gricon="group_corporate_data_center")
        d.icon("api", "traditional_server", "社内 API", x + 106, 220, C.DARK)
        d.edge("e1", "fn", "api", (1, 0.5), (0, 0.5))
        out = tmp_path / ("onprem-%s.drawio" % inside)
        d.save(out)
        return out
    assert {f[2].split()[0] for f in _findings(build(True), "W", "onprem-in-cloud")} == {"dc", "api"}
    assert not _findings(build(False), "W", "onprem-in-cloud")


# ------------------------------------------------------------------ release metadata
def test_versions_agree_across_manifests_and_changelog():
    """plugin.json, marketplace.json and the newest CHANGELOG section name the
    same semantic version (docs/versioning.md). release.yml runs the same check
    against the tag before it publishes a GitHub Release."""
    sys.path.insert(0, str(ROOT / "tools"))
    import release_notes
    body = release_notes.check()
    assert body.strip(), "the newest CHANGELOG section is empty"
    v = release_notes.versions()
    assert v["plugin.json"] == v["marketplace.json"]
    with pytest.raises(SystemExit, match="does not match"):
        release_notes.check("v999.0.0")


def _three_icons(tmp_path, wire, name="edges"):
    """Cloud > Region > a, b on one row and c, d on a row below; `wire(d)` adds the edges."""
    d = Diagram(width=1500, height=760, panel_x=1160, panel_w=340)
    d.title("テスト図", "小さな図。")
    d.group("cloud", "AWS Cloud", 40, 190, 1060, 510, C.LINE, gricon="group_aws_cloud")
    d.group("region", "Region ap-northeast-1", 100, 240, 960, 420, C.REGION, gricon="group_region",
            dashed=1, dash="3 1")
    d.service("a", "lambda", "AWS Lambda", 200, 330, C.COMPUTE)
    d.service("b", "sqs", "Amazon SQS", 900, 330, C.APP_INT)
    d.service("c", "lambda", "AWS Lambda", 200, 530, C.COMPUTE)
    d.service("d", "dynamodb", "Amazon DynamoDB", 900, 530, C.DATABASE)
    wire(d)
    d.steps(["手順。"])
    out = tmp_path / (name + ".drawio")
    d.save(out)
    return out


def test_lint_reports_edges_drawn_on_top_of_each_other(tmp_path):
    def wire(d):
        d.edge("e1", "a", "b", (1, 0.5), (0, 0.5))
        # c -> d is routed up onto the a -> b row: 400 px of two unrelated lines as one
        d.edge("e2", "c", "d", (1, 0.5), (0, 0.5), points=[(300, 354), (800, 354)])
    hits = _findings(_three_icons(tmp_path, wire), "W", "edge-overlap")
    assert len(hits) == 1 and "e1 and e2" in hits[0][2]


def test_lint_allows_a_shared_trunk_from_one_source(tmp_path):
    def wire(d):
        d.edge("e1", "a", "b", (1, 0.5), (0, 0.5))
        d.edge("e2", "a", "d", (1, 0.5), (0, 0.5), points=[(600, 354), (600, 554)])
    out = _three_icons(tmp_path, wire)
    assert not _findings(out, "W", "edge-overlap")
    assert _findings(out, "I", "edge-shared-exit")


def test_lint_grades_parallel_edges_by_their_gap(tmp_path):
    def wire(gap):
        def f(d):
            d.edge("e1", "a", "b", (1, 0.5), (0, 0.5))
            d.edge("e2", "c", "d", (1, 0.5), (0, 0.5), points=[(300, 354 + gap), (800, 354 + gap)])
        return f
    for gap, level in ((5, "W"), (12, "I"), (30, None)):
        out = _three_icons(tmp_path, wire(gap), "gap%d" % gap)
        got = _findings(out, check="edge-parallel-close")
        assert [f[0] for f in got] == ([level] if level else []), (gap, got)


def test_icon_on_a_border_masks_the_line_behind_it(tmp_path):
    """An internet gateway sits ON the VPC border: the border must stop at the
    glyph and at the label, not run through them. An icon inside the box, or
    outside every box, is left alone."""
    d = Diagram(width=1300, height=560, panel_x=960, panel_w=340)
    d.group("vpc", "VPC", 300, 240, 500, 220, C.VPC, gricon="group_vpc2")
    d.icon("igw", "internet_gateway", "internet<div>gateway</div>", 276, 330, C.NETWORK)
    d.icon("nat", "nat_gateway", "NAT gateway", 500, 330, C.NETWORK)
    d.service("r53", "route_53", "Amazon Route 53", 100, 330, C.NETWORK)
    xml = d.to_xml()

    def style(cid):
        return re.search(r'<mxCell id="%s" [^>]*style="([^"]*)"' % cid, xml).group(1)
    assert "labelBackgroundColor=default" in style("igw")
    assert 'id="igw-disc"' in xml and xml.index('id="igw-disc"') < xml.index('id="igw"')
    for cid in ("nat", "r53"):
        assert "labelBackgroundColor" not in style(cid) and 'id="%s-disc"' % cid not in xml
    out = tmp_path / "igw.drawio"
    d.save(out)
    note = [f for f in lintmod.lint(out) if f[1] == "label-crosses-border"]
    assert len(note) == 1 and note[0][0] == "I" and "masked" in note[0][2]


def test_icon_on_a_border_is_left_alone_where_a_mask_would_show(tmp_path):
    """The mask is the page colour: on a tinted subnet it would be a white
    patch. And it can only cover a border that is already drawn - lint says so
    when the generator drew the icon first."""
    d = Diagram(width=1300, height=560, panel_x=960, panel_w=340)
    d.group("vpc", "VPC", 200, 200, 700, 300, C.VPC, gricon="group_vpc2")
    d.subnet("pub", 300, 260, 500, 200, "public")
    d.icon("nat", "nat_gateway", "NAT gateway", 276, 330, C.NETWORK)       # on the tinted subnet's border
    d.service("alb", "elastic_load_balancing", "ALB", 876, 330, C.NETWORK)  # a service square on the VPC border
    xml = d.to_xml()
    assert 'id="nat-disc"' not in xml and "labelBackgroundColor=default" not in re.search(
        r'<mxCell id="nat" [^>]*style="([^"]*)"', xml).group(1)
    assert "labelBackgroundColor=default" in re.search(r'<mxCell id="alb" [^>]*style="([^"]*)"', xml).group(1)
    assert 'id="alb-disc"' not in xml, "a filled square needs no disc"

    late = Diagram(width=1300, height=560, panel_x=960, panel_w=340)
    late.icon("igw", "internet_gateway", "internet<div>gateway</div>", 276, 330, C.NETWORK)
    late.group("vpc", "VPC", 300, 240, 500, 220, C.VPC, gricon="group_vpc2")
    out = tmp_path / "late.drawio"
    late.save(out)
    note = [f for f in lintmod.lint(out) if f[1] == "label-crosses-border"]
    assert len(note) == 1 and "AFTER" in note[0][2]


def test_lint_reports_a_two_headed_edge_that_shares_its_line(tmp_path):
    def found(*heads, own_lane=False):
        def wire(d):
            d.edge("e1", "a", "b", (1, 0.5), (0, 0.5), arrows=heads[0])
            way = {"points": [(924, 554)]} if own_lane else {"points": [(600, 554), (600, 354)]}
            d.edge("e2", "c", "b", (1, 0.5), (0.5, 1) if own_lane else (0, 0.5), arrows=heads[1], **way)
        return [f[2] for f in _findings(_three_icons(tmp_path, wire), "W", "edge-overlap")]
    hits = found("both", "end")
    assert len(hits) == 1 and hits[0].startswith("e1 has a head at both ends")
    assert found("end", "both")[0].startswith("e2 has a head at both ends")
    assert not found("end", "end") and not found("both", "both") and not found("both", "end", own_lane=True)


def test_lint_does_not_report_a_fan_in_that_shares_its_way_in(tmp_path):
    def wire(d):
        d.edge("e1", "a", "b", (1, 0.5), (0, 0.5))
        d.edge("e2", "c", "b", (1, 0.5), (0, 0.5), points=[(600, 554), (600, 354)])
    assert not _findings(_three_icons(tmp_path, wire), "W", "edge-overlap")


def test_endpoint_fan_out_ignores_targets_that_are_not_regional_services(tmp_path):
    """Three edges out of a VPC to its right are only the old arrow-per-service
    picture when they end on service squares in no boundary of their own -
    not on people in a data-center box."""
    d = Diagram(width=1700, height=700, panel_x=1340, panel_w=360)
    d.title("テスト図", "小さな図。")
    d.group("cloud", "AWS Cloud", 40, 190, 800, 450, C.LINE, gricon="group_aws_cloud")
    d.group("vpc", "VPC", 100, 260, 400, 340, C.VPC, gricon="group_vpc2")
    d.service("app", "ecs", "Amazon ECS", 276, 400, C.COMPUTE)
    d.group("dc", "Corporate data center", 900, 190, 380, 450, C.ONPREM, gricon="group_corporate_data_center")
    for i, y in enumerate((270, 400, 530)):
        d.icon("u%d" % i, "users", "利用者", 1100, y, C.LINE)
        d.edge("e%d" % i, "app", "u%d" % i, (1, 0.25 + 0.25 * i), (0, 0.5))
    d.steps(["手順。"])
    out = tmp_path / "onprem.drawio"
    d.save(out)
    assert not _findings(out, check="endpoint-fan-out")


def test_the_description_fits_the_skill_listing():
    """Claude Code cuts `description` at 1,536 characters in the listing Claude reads to decide whether to call the
    skill (https://code.claude.com/docs/en/skills), and the last sentences hold rules the conversation has to see."""
    front = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
    description = json.loads(re.search(r"(?m)^description: (\".*\")$", front).group(1))
    assert len(description) <= 1536, len(description)


def test_the_skill_needs_nothing_from_pypi():
    """A user installs Python and a browser, nothing with pip. Pillow is for two options nobody needs for a diagram."""
    import ast
    optional = {("render.py", "PIL"), ("drawio_png.py", "PIL")}          # --quantize, --trim
    own = {p.stem for p in SCRIPTS.glob("*.py")}
    for script in SCRIPTS.glob("*.py"):
        for node in ast.walk(ast.parse(script.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module] if isinstance(node, ast.ImportFrom) else []
            for top in {n.split(".")[0] for n in names}:
                assert top in sys.stdlib_module_names or top in own or (script.name, top) in optional, (script.name, top)
    for doc in (SKILL / "SKILL.md", ROOT / "README.md"):
        assert not re.search(r"pillow|pip install", doc.read_text(encoding="utf-8"), re.I), doc.name


@pytest.mark.parametrize("mode", ["RGB", "RGBA"])
def test_cut_drops_pixels_without_decoding_them(tmp_path, mode):
    """Chrome's screenshot is cut to the page byte by byte; every PNG filter has to survive that."""
    import io
    import random
    import struct
    import zlib
    import render
    from PIL import Image
    w, h, size = 40, 15, len(mode)
    pixels = [bytes(random.Random(y).randrange(256) for _ in range(w * size)) for y in range(h)]

    def filtered(kind, line, above):
        out = bytearray([kind])
        for i, v in enumerate(line):
            left, up, corner = (line[i - size], above[i], above[i - size]) if i >= size else (0, above[i], 0)
            near = min((left, up, corner), key=lambda c: abs(left + up - corner - c))        # Paeth; ties in this order
            out.append((v - (0, left, up, (left + up) // 2, near)[kind]) & 255)
        return bytes(out)
    rows = b"".join(filtered(y % 5, pixels[y], pixels[y - 1] if y else bytes(w * size)) for y in range(h))
    png = (drawio_png.PNG_SIG + drawio_png.chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, {3: 2, 4: 6}[size], 0, 0, 0))
           + drawio_png.chunk(b"IDAT", zlib.compress(rows)) + drawio_png.chunk(b"IEND", b""))
    whole = Image.open(io.BytesIO(png))
    assert whole.tobytes() == b"".join(pixels)
    got = Image.open(io.BytesIO(render.stack(23, 11, [render.cut(png, 23, 11)])))
    assert got.mode == mode and got.tobytes() == whole.crop((0, 0, 23, 11)).tobytes()
    # a large picture comes in bands: the first row of each, whatever its filter, has lost the row it stood under
    for kind in range(5):
        line = pixels[kind]
        band = (bytes([2]) + line if kind == 2 else filtered(kind, line, bytes(w * size))) + filtered(4, pixels[9], line)
        got = Image.open(io.BytesIO(render.stack(w, h + 2, [render.cut(png, w, h), (band, size)])))
        assert got.tobytes() == b"".join(pixels) + line + pixels[9], "filter %d" % kind
    with pytest.raises(SystemExit, match="smaller than"):
        render.cut(png, w + 1, h)


@pytest.mark.skipif(not RENDER, reason="needs Chrome or Edge (AWSDIAGRAM_TEST_RENDER=1)")
def test_render_puts_the_page_or_the_crop_at_the_top_left(tmp_path):
    from PIL import Image, ImageChops, ImageStat
    src = _tiny(tmp_path)
    box = (180, 300, 420, 420)
    for name, args in (("page", ()), ("crop", ("--crop", "%d,%d,%d,%d" % box, "--zoom", "3"))):
        r = _py(SCRIPTS / "render.py", src, "-o", tmp_path / (name + ".png"), *args)
        assert r.returncode == 0 and "WARNING" not in r.stdout, r.stdout + r.stderr
    page, crop = (Image.open(tmp_path / (n + ".png")).convert("RGB") for n in ("page", "crop"))
    assert page.size == (2600, 1120) and crop.size == (240 * 6, 120 * 6)
    # the ring just outside the page is not in the picture, so the page starts and ends where it should
    edges = [page.crop(b) for b in ((0, 0, 2600, 1), (0, 1119, 2600, 1120), (0, 0, 1, 1120), (2599, 0, 2600, 1120))]
    assert not [e for e in edges if (254, 254, 254) in [colour for _n, colour in e.getcolors(2600)]]
    want = page.crop(tuple(2 * v for v in box))
    off = lambda a: sum(ImageStat.Stat(ImageChops.difference(a, crop.resize(want.size, Image.BOX))).mean)  # noqa: E731
    assert off(want) < 6 and off(ImageChops.offset(want, 2, 0)) > 2 * off(want), "the crop is not where the page has it"


@pytest.mark.skipif(not RENDER, reason="needs Chrome or Edge (AWSDIAGRAM_TEST_RENDER=1)")
def test_render_draws_in_bands_what_is_too_large_for_one_window(tmp_path, monkeypatch):
    """Past 134 million pixels Chrome leaves parts of a screenshot white and says nothing."""
    import io
    import render
    from PIL import Image, ImageChops
    assert render.MAX_PIXELS <= 0.8 * 512 * 1024 * 1024 / 4
    src, runs, real = _tiny(tmp_path), [], render.screenshot

    def screenshot(*a):
        png, said = real(*a)
        runs.append(said["view"][0] * said["view"][1])      # the window Chrome made, not the one it was asked for
        return png, said
    monkeypatch.setattr(render, "screenshot", screenshot)
    whole = render.render(src, local=render.assets())
    assert len(runs) == 1
    monkeypatch.setattr(render, "MAX_PIXELS", 2_000_000)
    banded = render.render(src, local=render.assets())
    assert len(runs) == 1 + 4 and banded[1:] == whole[1:]
    assert max(runs[1:]) <= 2_000_000
    a, b = (Image.open(io.BytesIO(r[0])).convert("RGB") for r in (whole, banded))
    far = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 40 else 0).histogram()[255]
    assert far < 0.0005 * a.width * a.height, "%d pixels differ" % far        # antialiasing where raster tiles meet
    with pytest.raises(SystemExit, match="more than Chrome can draw"):
        render.render(src, 40, local=render.assets())
    runs.clear()                                            # a narrow crop: Chrome makes the window wider than asked for
    monkeypatch.setattr(render, "MAX_PIXELS", 4_000_000)
    assert render.render(src, 4, local=render.assets(), crop=(200, 0, 240, 560))[1:3] == (160, 2240)
    assert len(runs) == 2 and max(runs) <= 4_000_000


@pytest.mark.skipif(not RENDER, reason="needs Chrome or Edge (AWSDIAGRAM_TEST_RENDER=1)")
def test_render_says_when_the_viewer_did_not_load(tmp_path):
    import render
    broken = tmp_path / "broken.js"
    broken.write_text("// not the viewer", encoding="utf-8")
    with pytest.raises(SystemExit, match="viewer script did not load"):
        render.render(_tiny(tmp_path), local=(broken, broken))


# ------------------------------------------------------------------ the pinned draw.io release
def test_render_refuses_a_download_with_the_wrong_hash(tmp_path, monkeypatch):
    import io
    import render
    monkeypatch.setattr(render.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"not the viewer"))
    rel, local, want = render.ASSETS[0]
    why = render.fetch(rel, tmp_path / local, want)
    assert why and "SHA-256" in why and all(base % render.DRAWIO_VERSION in why for base in render.ASSET_BASES)
    assert list(tmp_path.iterdir()) == [], "a rejected download must leave nothing in the cache"
    monkeypatch.setenv("AWSDIAGRAM_CACHE", str(tmp_path))
    assert render.assets() is None, "no cache and no good download means render online, not from a bad file"


def test_render_falls_back_to_another_cached_release(tmp_path, monkeypatch, capsys):
    """Each draw.io release has a directory of its own, so an update of the skill does not take the files away from a
    session that still runs the version before. Without network the release cached last still draws."""
    import render

    def offline(*a, **k):
        raise OSError("no network")
    monkeypatch.setattr(render.urllib.request, "urlopen", offline)
    monkeypatch.setenv("AWSDIAGRAM_CACHE", str(tmp_path))
    names = [local for _rel, local, _want in render.ASSETS]
    assert render.release_dir() == tmp_path / render.DRAWIO_VERSION
    (tmp_path / names[0]).write_bytes(b"version 2 kept its viewer here " * 10000)
    assert render.assets() is None
    for release, age in (("30.0.0", 1000), ("31.0.0", 2000)):
        (tmp_path / release).mkdir()
        for n in names:
            (tmp_path / release / n).write_bytes(b"an older release " * 10000)
        os.utime(tmp_path / release, (age, age))
    capsys.readouterr()
    assert render.assets() == tuple(tmp_path / "31.0.0" / n for n in names)
    assert "rendering with the cached v31.0.0" in capsys.readouterr().out
    (tmp_path / render.DRAWIO_VERSION / names[0]).write_bytes(b"cut off while it was written " * 10000)
    assert render.assets() == tuple(tmp_path / "31.0.0" / n for n in names)      # never a pinned file with another hash
    for release in ("30.0.0", "31.0.0"):
        (tmp_path / release / names[1]).write_bytes(b"404: Not Found")           # a stub is not a release: render online
    assert render.assets() is None


def test_the_page_draws_once_the_stencils_are_there(tmp_path):
    """The viewer starts on its own as soon as it is loaded; the AWS icons come with the second script."""
    import preview
    src = _tiny(tmp_path)
    local = dict(viewer_src=tmp_path / "viewer.js", stencils_src=tmp_path / "stencils.js")
    for given, where in (({}, preview.ONLINE), (local, tmp_path.as_uri())):
        page = preview.build(src, tmp_path / "page", **given).read_text(encoding="utf-8")
        scripts = re.findall(r'<script src="([^"]+)">', page)
        assert len(scripts) == 2 and all(s.startswith(where) for s in scripts) and "stencils" in scripts[1]
        order = ["window.onDrawioViewerLoad=function(){}", scripts[0], scripts[1], "GraphViewer.processElements()"]
        assert [page.index(x) for x in order] == sorted(page.index(x) for x in order)


def _pin_viewer(tmp_path=None, monkeypatch=None, new=None, serve=None, sidebar=""):
    """tools/pin_viewer.py; with `tmp_path` on copies of render.py and the registry, and without network or browser:
    `new` are the pictures of the newest release, 99.1.0."""
    sys.path.insert(0, str(ROOT / "tools"))
    import pin_viewer as pv
    if tmp_path is None:
        return pv
    for name in ("RENDER_PY", "REGISTRY"):
        copy = tmp_path / getattr(pv, name).name
        copy.write_bytes(getattr(pv, name).read_bytes())
        monkeypatch.setattr(pv, name, copy)
    pinned = tuple(pv.render.release_dir() / local for _rel, local, _want in pv.render.ASSETS)
    monkeypatch.setattr(pv.render, "assets", lambda: pinned)
    monkeypatch.setattr(pv, "pictures", lambda viewer, stencils: OLD_PICTURES if viewer == pinned[0] else new)
    monkeypatch.setattr(pv, "get", lambda url: b'{"tag_name": "v99.1.0"}' if url == pv.NEWEST else sidebar.encode()
                        if url.endswith(pv.SIDEBAR) else serve(url) if serve else url.rsplit("/", 1)[1].encode())
    return pv


OLD_PICTURES = {"s3": "a bucket", "backup": "a clock", "waf": "a flame", "bucket": "a bucket in outline"}


def test_pin_viewer_moves_to_the_newest_release_in_one_command(tmp_path, monkeypatch, capsys):
    import hashlib
    sidebar = ("Sidebar.prototype.addAWS4StoragePalette = function() { n2 + 'resourceIcon;resIcon=' + gn + '.s3;', "
               "n2 + 'resourceIcon;resIcon=' + gn + '.backup;', n2 + 'resourceIcon;resIcon=' + gn + '.s3_moon;', n + 's3_moon_rock;' }\n"
               "Sidebar.prototype.addAWS4SecurityPalette = function() { n2 + 'resourceIcon;resIcon=' + gn + '.waf;' }\n")
    pv = _pin_viewer(tmp_path, monkeypatch, dict(OLD_PICTURES, backup="another clock", s3_moon="new", s3_moon_rock="new"), sidebar=sidebar)
    before, registry = pv.RENDER_PY.read_text(encoding="utf-8"), json.loads(pv.REGISTRY.read_text(encoding="utf-8"))
    assert pv.main(["--update"]) == 0
    said = capsys.readouterr().out
    assert "same name, new drawing: backup" in said and "s3_moon (storage), s3_moon_rock (sub_resources)" in said
    after = pv.RENDER_PY.read_text(encoding="utf-8")
    changed = [y for x, y in zip(before.splitlines(), after.splitlines(), strict=True) if x != y]
    assert len(changed) == 3 and 'DRAWIO_VERSION = "99.1.0"' in changed                  # the version and the two hashes
    assert all(hashlib.sha256(local.encode()).hexdigest() in after for _rel, local, _want in pv.render.ASSETS)
    got = json.loads(pv.REGISTRY.read_text(encoding="utf-8"))
    for category, name in (("storage", "s3_moon"), ("sub_resources", "s3_moon_rock")):
        shapes = got["categories"][category]["shapes"]
        assert shapes == sorted(shapes)
        shapes.remove(name)                                                              # and nothing else was touched
    assert sorted(f.name for f in tmp_path.iterdir()) == ["aws4-shapes.json", "render.py"]
    assert got.pop("generated_from") == "draw.io v99.1.0" and registry.pop("generated_from") and got == registry


@pytest.mark.parametrize("case, why", [("lost", "would lose their picture: waf"), ("disagree", "the sources DISAGREE"),
                                       ("palette", "holds nothing the registry knows")])
def test_pin_viewer_writes_nothing_when_something_is_wrong(tmp_path, monkeypatch, capsys, case, why):
    new = dict(OLD_PICTURES, s3_moon="new")
    if case == "lost":
        del new["waf"]
    sidebar = "Sidebar.prototype.addAWS4LunarPalette = function() { n2 + 'resourceIcon;resIcon=' + gn + '.s3_moon;' }"
    pv = _pin_viewer(tmp_path, monkeypatch, new, serve=(lambda url: url.encode()) if case == "disagree" else None, sidebar=sidebar)
    files = {f: f.read_bytes() for f in (pv.RENDER_PY, pv.REGISTRY)}
    assert pv.main(["--update"]) == 1
    said = capsys.readouterr().out
    assert said.startswith("Nothing written.") and why in said, said
    assert all(f.read_bytes() == was for f, was in files.items())


def test_pin_viewer_names_the_file_it_could_not_fetch(monkeypatch, capsys):
    pv = _pin_viewer()

    def offline(*a, **k):
        raise OSError("no network")
    monkeypatch.setattr(pv.urllib.request, "urlopen", offline)
    monkeypatch.setattr(pv.time, "sleep", lambda s: None)
    assert pv.main([]) == 1 and pv.main(["--update"]) == 1
    said = capsys.readouterr().out.splitlines()
    assert said[0].startswith("could not fetch https://cdn.jsdelivr.net/") and said[1].startswith("Nothing written. could not fetch")


def test_pin_viewer_says_when_a_pin_is_stale_and_when_draw_io_moved_on(tmp_path, monkeypatch, capsys):
    import hashlib
    pv = _pin_viewer(tmp_path, monkeypatch)
    assert pv.main([]) == 1 and "STALE PIN for js/viewer-static.min.js, js/stencils.min.js" in capsys.readouterr().out
    monkeypatch.setattr(pv.render, "ASSETS", tuple((rel, local, hashlib.sha256(local.encode()).hexdigest()) for rel, local, _ in pv.render.ASSETS))
    assert pv.main([]) == 0
    said = capsys.readouterr().out
    assert "the pins are true" in said and "newest release: 99.1.0 - to move to it: python tools/pin_viewer.py --update" in said
    assert pv.newer("33.0.10", "33.0.9") and not pv.newer("33.0.9", "33.0.9") and not pv.newer("32.9.9", "33.0.0")
    monkeypatch.setattr(pv.render, "DRAWIO_VERSION", "99.2.0")                           # an early release, pinned by hand
    assert pv.main([]) == 0 and "--update" not in capsys.readouterr().out


def _viewer_pr(tmp_path, monkeypatch, newest="99.1.0", waiting="[]"):
    """tools/viewer_pr.py on a small repository with an origin of its own. git is real; gh, draw.io and the browser are
    not. Returns (the module, what gh was asked, git on the origin)."""
    sys.path.insert(0, str(ROOT / "tools"))
    import viewer_pr as vp
    work, origin, asked, real = tmp_path / "work", tmp_path / "origin.git", [], vp.run

    def git(*args, at=origin):
        who = ("-c", "user.name=t", "-c", "user.email=t@example.invalid")
        r = subprocess.run(["git", *who, *args], cwd=at, capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, r.stderr
        return r.stdout.strip()
    (work / ".changelog").mkdir(parents=True)
    origin.mkdir()
    git("init", "-q", "--bare", "-b", "main")
    git("init", "-q", "-b", "main", at=work)
    for name in ("render.py", "aws4-shapes.json", "other.txt"):
        (work / name).write_text("before\n", encoding="utf-8")
    git("add", "-A", at=work)
    git("commit", "-q", "-m", "start", at=work)
    git("remote", "add", "origin", str(origin), at=work)
    git("push", "-q", "origin", "main", at=work)

    def run(*cmd):
        if cmd[0] != "gh":
            return real(*cmd)
        asked.append(cmd)
        if cmd[2] == "create":
            asked.append(git("log", "-1", "--format=%B", cmd[cmd.index("--head") + 1]))      # what the event would show
        return {"list": waiting, "create": "https://github.com/o/r/pull/41"}[cmd[2]]

    def update(version):
        for name in ("render.py", "aws4-shapes.json"):
            (work / name).write_text(version + "\n", encoding="utf-8", newline="\n")
        return {"s3_moon": "storage"}, ["backup"]
    for where, name, value in ((vp, "run", run), (vp, "ROOT", work), (vp.changelog, "DIR", work / ".changelog"),
                               (vp.pin_viewer, "RENDER_PY", work / "render.py"), (vp.pin_viewer, "update", update),
                               (vp.pin_viewer, "REGISTRY", work / "aws4-shapes.json"), (vp.pin_viewer, "newest", lambda: newest)):
        monkeypatch.setattr(where, name, value)
    return vp, asked, git


def test_viewer_pr_opens_one_pull_request_with_its_changelog_file(tmp_path, monkeypatch, capsys):
    fork = '[{"url": "https://github.com/o/r/pull/7", "isCrossRepository": true}]'
    vp, asked, git = _viewer_pr(tmp_path, monkeypatch, waiting=fork)
    moved = tmp_path / "moved.json"
    assert vp.main(["update", str(moved)]) == 0
    assert not asked and git("branch", "--format=%(refname:short)") == "main"                # this step has no token
    (tmp_path / "work" / "other.txt").write_text("not part of the update", encoding="utf-8")
    assert vp.main(["publish", str(moved)]) == 0 and "opened https://github.com/o/r/pull/41" in capsys.readouterr().out
    _list, create, pushed_first = asked
    assert create[create.index("--base") + 1] == "main" and "[skip ci]" in pushed_first
    text = create[create.index("--body") + 1]
    assert "Approve workflows to run" in text and "probe.py s3_moon backup" in text
    # what is on GitHub in the end: one commit of the bot, with everything in it and without [skip ci]
    assert git("log", "--format=%an|%B", "main..drawio-update") == "github-actions[bot]|描画に使う draw.io を 99.1.0 に上げる"
    assert git("diff", "--name-only", "main", "drawio-update").split() == [".changelog/41.txt", "aws4-shapes.json", "render.py"]
    assert git("show", "drawio-update:render.py") == git("show", "drawio-update:aws4-shapes.json") == "99.1.0"
    entries = vp.changelog.parse(git("show", "drawio-update:.changelog/41.txt"), "41.txt")
    assert [kind for kind, _ in entries] == ["feature", "enhancement"]
    assert "s3_moon" in entries[0][1] and "99.1.0" in entries[1][1]


@pytest.mark.parametrize("newest, waiting, code, said", [
    (None, "[]", 0, "the newest release is"),
    ("99.1.0", '[{"url": "https://github.com/o/r/pull/40", "isCrossRepository": false}]', 0, "::warning::"),
    ("99.1.0-rc; rm", "[]", 1, "::error::")])
def test_viewer_pr_leaves_everything_alone_when_there_is_nothing_to_do(tmp_path, monkeypatch, capsys, newest, waiting, code, said):
    import render
    vp, asked, git = _viewer_pr(tmp_path, monkeypatch, newest or render.DRAWIO_VERSION, waiting)
    moved = tmp_path / "moved.json"
    assert vp.main(["update", str(moved)]) == code and vp.main(["publish", str(moved)]) == 0
    assert said in capsys.readouterr().out
    assert not [cmd for cmd in asked if cmd[2] != "list"] and git("branch", "--format=%(refname:short)") == "main"


def test_pin_viewer_tries_a_download_again(monkeypatch):
    import http.client
    import io
    cut_off = http.client.IncompleteRead(b"the")
    pv, answers, waited = _pin_viewer(), [OSError("403"), cut_off, io.BytesIO(b"the file")], []

    def urlopen(*a, **k):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(pv.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(pv.time, "sleep", waited.append)
    assert pv.get("https://example.invalid/x") == b"the file" and waited == list(pv.PAUSES)
    answers[:] = [cut_off] * 3
    with pytest.raises(pv.Problem, match="could not fetch"):
        pv.get("https://example.invalid/x")


def test_pin_viewer_refuses_a_name_that_is_not_one(tmp_path, monkeypatch):
    """The names go into the registry, a pull request and a command to paste."""
    pv = _pin_viewer()
    monkeypatch.setattr(pv.render, "find_chrome", lambda: "chrome")
    page = '<pre id="out">{"Fine Name": "a", "x;echo owned;#": "b"}</pre>'
    monkeypatch.setattr(pv.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, page, ""))
    with pytest.raises(pv.Problem, match="echo_owned"):
        pv.pictures(tmp_path / "viewer.js", tmp_path / "stencils.js")


@pytest.mark.skipif(not RENDER, reason="needs the viewer cache (AWSDIAGRAM_TEST_RENDER=1)")
def test_pinned_stencils_are_all_in_the_registry():
    """save() only admits names from reference/aws4-shapes.json, so the registry
    must know every stencil the pinned draw.io release draws."""
    import render
    local = render.assets()
    assert local, "the pinned draw.io release could not be cached"
    names = set(_pin_viewer().pictures(*local))
    assert not names - Diagram.registry()
    # and lint knows every name that has no picture behind it; the last three are parts of a style, not icons
    assert Diagram.registry() - names - {"group", "resourceIcon", "productIcon"} == set(lintmod.EMPTY)


def test_build_check_reports_the_environment():
    r = _py(SCRIPTS / "build.py", "--check")
    assert "python" in r.stdout and "browser" in r.stdout and "pillow" not in r.stdout.lower(), r.stdout + r.stderr
    assert r.stdout.strip().splitlines()[-1].startswith("ready" if r.returncode == 0 else "NOT READY")
    r = _py(SCRIPTS / "build.py")
    assert r.returncode == 2 and "--check" in r.stderr


# ------------------------------------------------------------------ examples: the shipped generators
CASES_BY_EXAMPLE = {e["example"]: e for e in EVALS["evals"] if e.get("example")}


def test_every_example_has_a_case():
    missing = [p.name for p in EXAMPLES if p.name not in CASES_BY_EXAMPLE]
    assert not missing, "examples without an evals.json case: %s" % missing
    ghosts = [n for n in CASES_BY_EXAMPLE if not (SKILL / "examples" / n).exists()]
    assert not ghosts, "evals.json names examples that do not exist: %s" % ghosts


def test_every_case_uses_known_assertions():
    known = {"lint", "count", "count_box", "label_of", "crosses", "inside", "outside", "inside_text", "outside_text",
             "edge", "labels_english", "prose", "plain",
             "steps", "no_branding", "no_text_matching", "text_matching", "role_italic", "files",
             "drawio_png", "page", "no_files", "generator_matching", "no_generator_matching",
             *check_case.RUN_CONTEXT}
    for e in EVALS["evals"]:
        for a in e.get("assertions", []):
            assert set(a.get("asked", [])) <= lintmod.ASKABLE, "%s: %s" % (e["id"], a)
            assert known & set(a), "%s: unknown assertion %s" % (e["id"], a)


def test_no_case_ends_an_edge_on_the_ecs_cluster_where_it_draws_the_service():
    """Edges attach to the ECS SERVICE frame (layout.md "ECS and EKS"). `ecs` is the cluster frame's glyph, so an
    assertion that names it finds no edge: min fails on a right drawing, max 0 passes on a wrong one. The overview
    of a large environment has no service frame; there the edges end on the cluster. A picture in the earlier style,
    which a revision keeps, has ECS as one service icon."""
    for case in EVALS["evals"]:
        one_icon = any(a.get("count") == "ecs" and a.get("form") == "service" and a.get("min", 1) for a in case["assertions"])
        if case["id"].startswith("tfstate-large") or one_icon:
            continue
        for c in case["assertions"]:
            ends = (c["edge"].get("from"), c["edge"].get("to")) if "edge" in c else ()
            assert "ecs" not in ends, "%s: %r" % (case["id"], c)


def test_every_case_is_well_formed():
    """What tools/run_evals.py and tools/pr_renders.py rely on, checked without running an agent."""
    ids = [e["id"] for e in EVALS["evals"]]
    assert len(ids) == len(set(ids)), "duplicate case ids"
    readme = (ROOT / "tests" / "README.md").read_text(encoding="utf-8")
    for e in EVALS["evals"]:
        cid = e["id"]
        assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", cid), cid          # a directory name and a table cell
        assert e.get("query", "").strip() and e.get("category") and e.get("assertions"), cid
        assert e.get("expected_behavior") and e.get("human_review"), cid
        assert "| `%s` |" % cid in readme, "%s is missing from the scenario table in tests/README.md" % cid
        assert e.get("expect") in (None, "no_diagram"), cid
        for a in e["assertions"]:                                        # every regex compiles
            for key in ("text_matching", "no_text_matching", "inside_text", "outside_text", "generator_matching",
                        "no_generator_matching", "matches", "answer_matching", "no_answer_matching", "handover_matching",
                        "no_handover_matching"):
                if key in a:
                    re.compile(a[key])
            for key in ("label_matches", "from_matches", "to_matches"):
                if key in a.get("edge", {}):
                    re.compile(a["edge"][key])
            for box in a.get("in", []):
                assert "count" in a and set(box) <= {"of", "matches"} and box["of"], "%s: %s" % (cid, a)
                re.compile(box.get("matches", ""))
            if "max" in a:
                assert a.get("min", 1) <= a["max"], "%s: %s can never hold" % (cid, a)
        for example, dest in (e.get("setup") or {}).get("build", {}).items():
            source = (ROOT / "tests" / "fixtures" if "/" in example else SKILL / "examples") / example
            assert source.is_file(), "%s: setup names a missing generator %s" % (cid, example)
            assert dest.endswith(".py") and not Path(dest).is_absolute() and ".." not in Path(dest).parts, cid
            # the request has to name the diagram the setup builds, or the agent has nothing to revise
            assert dest[:-3] + ".drawio.png" in e["query"], "%s: the query does not name %s" % (cid, dest)
        for fixture, dest in (e.get("setup") or {}).get("copy", {}).items():
            assert (ROOT / "tests" / "fixtures" / fixture).exists(), "%s: setup names a missing fixture %s" % (cid, fixture)
            assert not Path(dest).is_absolute() and ".." not in Path(dest).parts, cid
        if e.get("expect") == "no_diagram":
            # nothing is drawn, so only what the run itself recorded can be asserted
            for a in e["assertions"]:
                assert set(a) & ({"no_files"} | set(check_case.RUN_CONTEXT)), "%s: %s needs a diagram" % (cid, a)
            assert not e.get("example") and not (e.get("setup") or {}).get("build"), cid
    assert "代表的な依頼文 %d 本" % len(ids) in readme, "tests/README.md states another number of scenarios"


def test_the_readme_showcase_builds_clean(tmp_path):
    """docs/showcase/global_commerce.py is the gallery's large picture: it stays buildable and lint-clean."""
    gen = ROOT / "docs" / "showcase" / "global_commerce.py"
    drawio = tmp_path / "showcase.drawio"
    code = "import sys; sys.path.insert(0, r'%s'); sys.argv = [r'%s', r'%s']; import runpy; runpy.run_path(r'%s', run_name='__main__')" % (
        SCRIPTS, gen, drawio, gen)
    r = _py("-c", code, as_shipped=True)
    assert r.returncode == 0 and "WARNING" not in r.stdout + r.stderr, r.stdout + r.stderr
    bad = [f for f in lintmod.lint(drawio) if f[0] in "EW"]
    assert not bad, "\n".join("  %s %s %s" % f for f in bad)
    assert (gen.parent / "global_commerce.drawio.png").exists() and "showcase/global_commerce.drawio.png" in (
        ROOT / "docs" / "gallery.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda p: p.stem)
def test_example_plain(example: Path, tmp_path: Path):
    """As it ships: the picture alone, fitted to the page, and still lint-clean."""
    drawio = tmp_path / (example.stem + ".drawio")
    r = _py(example, drawio, cwd=tmp_path, as_shipped=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "plain=True" in example.read_text(encoding="utf-8"), "an example ships plain: a request gets that by default"
    bad = [f for f in lintmod.lint(drawio) if f[0] in "EW"]
    assert not bad, "lint E/W on the plain %s:\n%s" % (example.name, "\n".join("  %s %s %s" % f for f in bad))
    xml = drawio.read_text(encoding="utf-8")
    for cid in ("title", "subtitle", "rule", "panel", "pt1", "pb1", "pnote"):
        assert 'id="%s"' % cid not in xml, cid
    assert "ellipse;" not in xml, "a badge survived"
    x0, y0, x1, y1 = lintmod.drawing_bounds(drawio)
    w, h = (int(v) for v in re.search(r'pageWidth="(\d+)" pageHeight="(\d+)"', xml).groups())
    assert 28 <= x0 <= 31 and 28 <= y0 <= 31 and 29 <= w - x1 <= 32 and 29 <= h - y1 <= 32, (x0, y0, w - x1, h - y1)


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda p: p.stem)
def test_example(example: Path, tmp_path: Path):
    case = CASES_BY_EXAMPLE.get(example.name)
    out_dir = OUT / example.stem
    out_dir.mkdir(parents=True, exist_ok=True)
    # The .drawio is an intermediate and never ships, so it goes to a temp dir;
    # tests/out keeps what an agent would hand over - the generator and, when
    # this run can render, the .drawio.png.
    drawio = tmp_path / (example.stem + ".drawio")
    shutil.copy(example, out_dir / example.name)      # ship the generator beside the outputs, as an agent would
    r = _py(example, drawio, cwd=out_dir)             # run the original: its sys.path line is relative to examples/
    assert r.returncode == 0, r.stdout + r.stderr
    assert "WARNING" not in r.stdout + r.stderr, "builder warnings:\n" + r.stdout + r.stderr
    fs = lintmod.lint(drawio)
    bad = [f for f in fs if f[0] in "EW"]
    assert not bad, "lint E/W on %s:\n%s" % (example.name, "\n".join("  %s %s %s" % f for f in bad))
    checked = drawio
    if RENDER:
        # build.py is what an agent runs: generate, lint, render, embed, and
        # leave exactly one artifact. The .drawio above was only the input to
        # the lint assertions; the shipped diagram is the .drawio.png.
        shipped = out_dir / (example.stem + ".drawio.png")
        r = _py(SCRIPTS / "build.py", example, "-o", shipped, "--time-budget", "60000", timeout=600)
        assert r.returncode == 0 and shipped.exists(), r.stdout + r.stderr
        r = _py(SCRIPTS / "drawio_png.py", "--verify", shipped)
        assert r.returncode == 0, r.stdout + r.stderr
        checked = shipped
    if case is not None:
        # Not for a shipped example: what only an agent's run knows (its answer, where it wrote), and the
        # rule against a sys.path line - an example finds the builder relative to examples/ on purpose.
        # ... nor "plain": this test draws the title, panel and badges to judge them; test_example_plain
        # builds the example as it ships.
        run_only = set(check_case.RUN_CONTEXT) | {"generator_matching", "no_generator_matching", "plain"}
        needs_files = {"files", "drawio_png", "no_files"}
        assertions = [a for a in case.get("assertions", [])
                      if not (run_only & set(a)) and (RENDER or not (needs_files & set(a)))]
        rc = check_case.run(case["id"], assertions, checked, out_dir)
        assert rc == 0, "check_case failed for %s (see output above)" % case["id"]


# ---------------------------------------------------------------- tools/changelog.py

def _changelog():
    sys.path.insert(0, str(ROOT / "tools"))
    import changelog
    return changelog


def _note(kind, body=""):
    fence = chr(96) * 3
    return "%srelease-note:%s%s%s%s%s" % (fence, kind, chr(10), body + chr(10) if body else "", fence, chr(10))


def test_changelog_files_in_the_repository_are_well_formed():
    """What CI's `changelog` job checks for the pull request's own file holds for all of them."""
    cl = _changelog()
    cl.load()                    # raises on a malformed file; right after a release there may be none


def test_changelog_parse_refuses_what_would_be_lost():
    cl = _changelog()
    got = cl.parse(_note("bug", "直した。") + chr(10) + _note("feature", "足した。"), "x")
    assert got == [("bug", "直した。"), ("feature", "足した。")]
    assert cl.parse(_note("none"), "x") == [("none", "")]
    for text, why in ((_note("fix", "x"), "unknown type"), ("直した。", "outside"), ("", "no "),
                      (_note("bug"), "empty"), (_note("none", "x"), "none block is empty"),
                      (_note("bug", "x") + "あとがき", "outside"), (_note("none") + _note("bug", "x"), "stands alone")):
        with pytest.raises(cl.Problem, match=why):
            cl.parse(text, "x")


def test_changelog_render_orders_by_heading_and_links_the_pull_request():
    cl = _changelog()
    body = cl.render({21: cl.parse(_note("bug", "直した。") + _note("note", "理由の段落。"), "x"),
                      20: cl.parse(_note("feature", "足した。" + chr(10) + "続きの行。"), "x"),
                      22: cl.parse(_note("none"), "x")})
    assert body.startswith("理由の段落。")
    assert body.index("### 追加") < body.index("### 修正")
    assert "- 足した。" + chr(10) + "  続きの行。（[#20](%s/pull/20)）" % cl.REPO_URL in body
    assert "- 直した。（[#21](%s/pull/21)）" % cl.REPO_URL in body and "#22" not in body


def test_changelog_release_writes_the_section_and_both_manifests(tmp_path, monkeypatch):
    cl = _changelog()
    log = tmp_path / "CHANGELOG.md"
    log.write_text(chr(10).join(["# 変更履歴", "", "## [1.0.0] - 2026-01-01", "", "- 古い。", "", "[1.0.0]: u", ""]),
                   encoding="utf-8")
    manifests = []
    for name in ("plugin.json", "marketplace.json"):
        m = tmp_path / name
        m.write_text('{"version": "1.0.0"}', encoding="utf-8")
        manifests.append(m)
    d = tmp_path / ".changelog"
    d.mkdir()
    (d / "7.txt").write_text(_note("bug", "直した。"), encoding="utf-8")
    (d / "3.txt").write_text(_note("bug", "前のリリースに入っている。"), encoding="utf-8")
    monkeypatch.setattr(cl, "CHANGELOG", log)
    monkeypatch.setattr(cl, "MANIFESTS", tuple(manifests))
    monkeypatch.setattr(cl, "DIR", d)
    monkeypatch.setattr(cl, "unreleased", lambda: {7})
    cl.release("1.0.1", "2026-02-02")
    text = log.read_text(encoding="utf-8")
    assert text.index("## [1.0.1] - 2026-02-02") < text.index("- 直した。") < text.index("## [1.0.0]")
    assert "前のリリース" not in text
    assert text.index("[1.0.1]: %s/compare/v1.0.0...v1.0.1" % cl.REPO_URL) < text.index("[1.0.0]: u")
    assert all('"1.0.1"' in m.read_text(encoding="utf-8") for m in manifests)
    with pytest.raises(cl.Problem, match="already say"):
        cl.release("1.0.1", "2026-02-02")
    (d / "notes.md").write_text("x", encoding="utf-8")
    with pytest.raises(cl.Problem, match="name the file"):
        cl.files()


# ---------------------------------------------------------------- tools/pr_renders.py

def _pr_renders():
    sys.path.insert(0, str(ROOT / "tools"))
    import pr_renders
    return pr_renders


def test_pr_renders_rewrites_only_its_own_section():
    pr = _pr_renders()
    body = pr.replace_section("## 概要\r\n\r\n手で書いた説明", "examples", "one")
    assert body.startswith("## 概要\n\n手で書いた説明\n\n<!-- pr-renders:examples:start -->\none\n")
    body = pr.replace_section(body, "l2", "L2")
    body = pr.replace_section(body, "examples", "two")           # in place, not appended a second time
    assert body.count("pr-renders:examples:start") == 1 and "one" not in body
    assert body.index("two") < body.index("L2") and "手で書いた説明" in body
    assert pr.replace_section("", "l2", "x").startswith("<!-- pr-renders:l2:start -->")


def test_pr_renders_prune_drops_only_long_closed(monkeypatch, capsys):
    """Images are kept outside refs/heads; prune deletes the refs of pull requests closed longer ago than
    --days, the old branch-held ones included, and keeps open and recently closed ones."""
    import datetime
    pr = _pr_renders()
    assert pr.REF_PREFIX.startswith("refs/") and not pr.REF_PREFIX.startswith("refs/heads/")
    now = datetime.datetime.now(datetime.timezone.utc)
    closed = {1: now - datetime.timedelta(days=200), 2: now - datetime.timedelta(days=5), 3: None}
    remote = {pr.REF_PREFIX: ["refs/pr-renders/1/l2", "refs/pr-renders/2/examples", "refs/pr-renders/3/examples"],
              pr.LEGACY_PREFIX: ["refs/heads/pr-renders/1/examples"]}
    pushed = []

    def git(*args, **kw):
        if args[0] == "ls-remote":
            return "".join("0" * 40 + " " + r + chr(10) for r in remote[args[2][:-1]])
        pushed.append(args)
        return ""

    def api(method, path, payload=None):
        when = closed[int(path.rsplit("/", 1)[1])]
        return {"closed_at": when and when.strftime("%Y-%m-%dT%H:%M:%SZ")}

    monkeypatch.setattr(pr, "_git", git)
    monkeypatch.setattr(pr, "api", api)
    monkeypatch.setattr(pr, "repo_slug", lambda: "o/r")
    assert pr.prune(90, dry_run=True) == 0 and not pushed
    assert pr.prune(90, dry_run=False) == 0
    assert pushed == [("push", "--quiet", "origin", ":refs/pr-renders/1/l2", ":refs/heads/pr-renders/1/examples")]
    assert "#3: open, kept" in capsys.readouterr().out


def test_pr_renders_compare_boxes_what_changed(tmp_path):
    from PIL import Image
    pr = _pr_renders()
    a = Image.new("RGB", (400, 300), "white")
    a.save(tmp_path / "a.png")
    a.save(tmp_path / "same.png")
    b = a.copy()
    b.paste((0, 0, 0), (10, 10, 30, 30))
    b.paste((0, 0, 0), (300, 200, 320, 220))
    b.save(tmp_path / "b.png")
    Image.new("RGB", (400, 320), "white").save(tmp_path / "taller.png")
    diff = tmp_path / "diff.png"
    assert pr.compare(tmp_path / "a.png", tmp_path / "same.png", diff) == ("same", "") and not diff.exists()
    verdict, note = pr.compare(tmp_path / "a.png", tmp_path / "b.png", diff)
    assert verdict == "changed" and note.startswith("2 か所")
    with Image.open(diff) as d:
        assert d.size == (200, 150)
        assert d.getpixel((10, 10)) == (0, 0, 0)                  # the changed area keeps its colour
        r, g, bl = d.getpixel((21, 10))                           # the red box around it
        assert r > 150 and g < 120 and bl < 120
    faint = a.copy()
    faint.putpixel((5, 5), (255, 255, 254))                       # one channel of one pixel, by one
    faint.save(tmp_path / "faint.png")
    assert pr.compare(tmp_path / "a.png", tmp_path / "faint.png", tmp_path / "f.png")[0] == "changed"
    verdict, note = pr.compare(tmp_path / "a.png", tmp_path / "taller.png", diff)
    assert verdict == "resized" and "400×300 → 400×320" in note


def test_pr_renders_examples_section_folds_the_unchanged(tmp_path):
    from PIL import Image
    pr = _pr_renders()
    stems = sorted(p.stem for p in EXAMPLES)
    head, base, work = tmp_path / "head", tmp_path / "base", tmp_path / "work"
    for d in (base, work):
        d.mkdir()
    for i, stem in enumerate(stems):
        (head / stem).mkdir(parents=True)
        im = Image.new("RGB", (200, 120), "white")
        if i >= 2:                                                # stems[1] is new: no base render at all
            im.save(base / (stem + ".drawio.png"))
        elif i == 0:
            Image.new("RGB", (200, 120), "black").save(base / (stem + ".drawio.png"))
        im.save(head / stem / (stem + ".drawio.png"))
    md, files = pr.examples_section(head, base, work, lambda p: "IMAGES/" + p, head_sha="abc1234",
                                    base_label="main", label="CI")
    assert "%d 本中 1 本が変わり、%d 本は 1 画素も変わっていません" % (len(stems), len(stems) - 2) in md
    assert "### `%s`: 変更あり" % stems[0] in md and "新しい例" in md
    assert md.index("<details>") < md.index("#### `%s`" % stems[2])          # unchanged ones are folded
    assert md.index("### `%s`: 変更あり" % stems[0]) < md.index("<details>")
    assert {"head/%s.drawio.png" % s for s in stems} <= set(files)
    assert "base/%s.drawio.png" % stems[0] in files and "diff/%s.png" % stems[0] in files
    assert "base/%s.drawio.png" % stems[2] not in files                      # nothing uploaded twice
    assert all(("IMAGES/" + f) in md for f in files)


def test_pr_renders_l2_section_judges_the_run_again(tmp_path):
    """A run's check.log may predate a change to the assertions; the section is written from a fresh verdict."""
    pr = _pr_renders()
    run = tmp_path / "2026-01-01-some-model"
    case = run / "serverless-no-vpc"
    case.mkdir(parents=True)
    drawio = tmp_path / "s.drawio"
    r = _py(SKILL / "examples" / "serverless_api.py", drawio, as_shipped=True)
    assert r.returncode == 0, r.stdout + r.stderr
    from PIL import Image
    Image.new("RGB", (40, 30), "white").save(tmp_path / "blank.png")
    (case / "serverless-api.drawio.png").write_bytes(
        drawio_png.embed((tmp_path / "blank.png").read_bytes(), drawio.read_text(encoding="utf-8")))
    shutil.copy(SKILL / "examples" / "serverless_api.py", case / "serverless-api.py")
    (case / "check.log").write_text("  FAIL stale\n== 0/9 passed\n", encoding="utf-8")
    # what run_evals.py records about the run itself; the case asserts where the diagram was written
    (case / "context.json").write_text(json.dumps({
        "answer": "", "handover": "この図を直すときは、スキルをもう一度呼んでください。", "shipped": "serverless-api.drawio.png",
        "cwd_files": ["serverless-api.drawio.png", "serverless-api.py"]}), encoding="utf-8")
    (run / "multi-az-vpc").mkdir()                                            # the agent left nothing
    (run / "run.json").write_text(json.dumps({"cases": {
        "serverless-no-vpc": {"verdict": "FAIL", "model": "some-model", "commit": "0123456789", "dirty": True},
        "multi-az-vpc": {"verdict": "TIMEOUT", "model": "some-model", "commit": "0123456789", "dirty": False}}}),
        encoding="utf-8")
    md, files = pr.l2_section(run, lambda p: "IMAGES/" + p)
    assert list(files) == ["serverless-no-vpc/serverless-api.drawio.png"]
    n = len(json.loads((SKILL / "evals" / "evals.json").read_text(encoding="utf-8"))["evals"])
    assert "シナリオ %d 本のうち 2 本を実行し、1 本が構造アサーションに合格" % n in md and "stale" not in md
    assert "実行していないシナリオが %d 本" % (n - 2) in md and md.count("**未実行**") == n - 2
    assert "`0123456`＋未コミットの変更" in md and "**時間切れ**" in md and "`some-model`" in md


def test_lint_flags_a_store_that_only_its_own_replica_touches(tmp_path):
    """A cache primary and replica joined by a replication edge, and nothing that uses either."""
    def build(with_client: bool) -> Path:
        d = Diagram(width=1000, height=600)
        d.service("app", "ecs", "Amazon ECS", 100, 200, C.COMPUTE)
        d.service("db", "dynamodb", "Amazon DynamoDB", 100, 380, C.DATABASE)
        d.edge("e0", "app", "db", (0.5, 1), (0.5, 0))
        d.service("c1", "elasticache", "Amazon ElastiCache", 400, 200, C.DATABASE)
        d.service("c2", "elasticache", "Amazon ElastiCache", 700, 200, C.DATABASE)
        d.edge("rep", "c1", "c2", (1, 0.5), (0, 0.5), dashed=True)
        if with_client:
            d.edge("use", "app", "c1", (1, 0.5), (0, 0.5))
        out = tmp_path / ("store-%s.drawio" % with_client)
        d.save(out)
        return out
    assert [f for f in _findings(build(False), "W", "store-without-client") if "elasticache" in f[2]]
    assert not _findings(build(True), "W", "store-without-client")


# ---------------------------------------------------- house style: remarks on the L2 renders
def _vpc_with_tiers():
    """A VPC with an application tier over a data tier, both boxes 100 px inside it on the sides."""
    d = Diagram(width=1400, height=1000)
    d.group("vpc", "VPC<div>10.0.0.0/16</div>", 100, 40, 900, 900, C.VPC, gricon="group_vpc2")
    d.subnet("sn-app", 200, 120, 700, 300, "app")
    d.subnet("sn-db", 200, 480, 700, 300, "data")
    d.service("ecs", "ecs", "Amazon ECS", 526, 200, C.COMPUTE)
    d.service("db-a", "aurora", "Amazon Aurora", 300, 600, C.DATABASE)
    d.service("db-c", "aurora", "Amazon Aurora", 750, 600, C.DATABASE)
    return d


def test_lint_flags_a_database_path_that_runs_outside_the_subnet_tiers(tmp_path):
    """ECS -> Aurora down a lane beside the tiers is the old detour: W tier-detour.
    The straight drop with a fork above the instances is clean."""
    d = _vpc_with_tiers()
    d.edge("e1", "ecs", "db-a", (0, 0.5), (0, 0.5), points=[(150, 224), (150, 624)])     # lane outside the tiers
    d.edge("e2", "ecs", "db-c", (1, 0.5), (1, 0.5), points=[(950, 224), (950, 624)])
    d.edge("e3", "db-a", "db-c", (1, 0.5), (0, 0.5), dashed=1)
    bad = tmp_path / "detour.drawio"
    d.save(bad)
    hits = _findings(bad, "W", "tier-detour")
    assert len(hits) == 2 and "e1" in hits[0][2] and "e2" in hits[1][2]

    d = _vpc_with_tiers()
    d.edge("e1", "ecs", "db-a", (0.5, 1), (0.5, 0), points=[(550, 560), (324, 560)])    # down the spine, fork above
    d.edge("e2", "ecs", "db-c", (0.5, 1), (0.5, 0), points=[(550, 560), (774, 560)])
    d.edge("e3", "db-a", "db-c", (1, 0.5), (0, 0.5), dashed=1)
    good = tmp_path / "fork.drawio"
    d.save(good)
    assert not _findings(good, "W", "tier-detour")


def test_tier_detour_leaves_an_edge_with_one_end_outside_the_tiers_alone(tmp_path):
    """A pipeline outside the tiers deploys down a lane beside them: that is the lane that stays."""
    d = _vpc_with_tiers()
    d.service("pipe", "codepipeline", "AWS CodePipeline", 130, 60, C.DEV_TOOLS)       # inside the VPC box, in no tier
    d.edge("e1", "pipe", "ecs", (0.5, 1), (0, 0.5), points=[(154, 224)])
    out = tmp_path / "deploy.drawio"
    d.save(out)
    assert not _findings(out, "W", "tier-detour")


def test_lint_flags_a_global_service_inside_a_region_box(tmp_path):
    """IAM roles, Route 53 and CloudFront never sit in a Region box; a regional WAF may."""
    def build(role_in_region: bool, shape, label, color):
        d = Diagram(width=900, height=500)
        d.group("acct", "Production account", 40, 40, 820, 420, C.ACCOUNT, gricon="group_account")
        d.group("region", "ap-northeast-1", 100, 200, 700, 220, C.REGION, gricon="group_region", dashed=1, dash="3 1")
        d.service("ecs", "ecs", "Amazon ECS", 400, 280, C.COMPUTE)
        d.icon("role", "role", "IAM role", 400, 240 if role_in_region else 100, C.SECURITY)
        d.edge("e1", "role", "ecs", (0.5, 1), (0.5, 0))
        d.service("x", shape, label, 600, 280, color)
        out = tmp_path / ("g-%s-%s.drawio" % (role_in_region, shape))
        d.save(out)
        return out
    hits = _findings(build(True, "route_53", "Amazon Route 53", C.NETWORK), "W", "global-in-region")
    assert {f[2].split()[0] for f in hits} == {"role", "x"}                 # the role and Route 53
    hits = _findings(build(False, "cloudfront", "Amazon CloudFront", C.NETWORK), "W", "global-in-region")
    assert {f[2].split()[0] for f in hits} == {"x"}                         # the role is out, CloudFront is not
    assert not _findings(build(False, "waf", "AWS WAF", C.SECURITY), "W", "global-in-region")


def test_multi_az_example_takes_the_database_path_down_the_spine(tmp_path):
    """One drop from the ECS service frame's bottom-face centre, a fork above the instances, no lane beside the tiers."""
    drawio = tmp_path / "maz.drawio"
    r = _py(SKILL / "examples" / "multi_az_alb_ecs_aurora.py", drawio, cwd=tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    cells, _ = check_case.load(drawio)
    by_id = {c.id: c for c in cells}
    edges = [e for e in cells if e.kind == "edge"]
    db = [e for e in edges if by_id[e.src].stencil == "ecs_service" and by_id[e.tgt].stencil == "aurora"]
    assert len(db) == 2
    for e in db:
        assert (e.style.get("exitX"), e.style.get("exitY")) == ("0.5", "1")
        assert (e.style.get("entryX"), e.style.get("entryY")) == ("0.5", "0")
    assert not _findings(drawio, "W", "tier-detour")
    # edges end on the service frame, not on the cluster or the task; its left face is free for a deploy edge
    assert not [e for e in edges if {by_id[e.src].stencil, by_id[e.tgt].stencil} & {"ecs", "ecs_task"}]
    assert not [e for e in edges if by_id[e.src].stencil == "ecs_service" and e.style.get("exitX") == "0"]


def test_zone_frames_can_still_be_asked_for(tmp_path, monkeypatch):
    """layout.md "Availability Zone frames, when the request asks for them": az() over the tiers, an icon per zone."""
    monkeypatch.setenv("AWSDIAGRAM_PLAIN", "")          # plain, as it would ship: the builder sizes the page
    d = Diagram(width=1300, height=1300, plain=True)
    sp, top, h = 600, 230, 945
    d.group("vpc", "VPC", sp - 480, top - 130, 960, h + 190, C.VPC, gricon="group_vpc2")
    d.subnet("sn-pub", sp - 390, top, 780, 180, "public")
    d.subnet("sn-app", sp - 390, top + 220, 780, 370, "app")
    d.subnet("sn-db", sp - 390, top + 630, 780, 315, "data")
    d.az("az-a", "Availability Zone<div>ap-northeast-1a</div>", sp - 450, top - 70, 360, h + 100)
    d.az("az-c", "Availability Zone<div>ap-northeast-1c</div>", sp + 90, top - 70, 360, h + 100)
    d.service("ic-alb", "elastic_load_balancing", "ALB<div>(2AZ)</div>", sp - 24, top + 50, C.NETWORK, label_pos="right")
    d.frame("cl", "Amazon ECS<div>cluster</div>", sp - 310, top + 280, 620, 280, C.COMPUTE, gricon="ecs")
    d.frame("sv", "Amazon ECS<div>service</div>", sp - 270, top + 340, 540, 190, C.COMPUTE, gricon="ecs_service")
    d.frame("db", "Aurora<div>DB cluster</div>", sp - 270, top + 690, 540, 225, C.DATABASE, gricon="aurora")
    for z, cx, role in (("a", sp - 180, "ライター"), ("c", sp + 180, "リーダー")):
        d.icon("ic-nat-" + z, "nat_gateway", "NAT gateway", cx - 24, top + 50, C.NETWORK)
        d.icon("ic-task-" + z, "ecs_task", "Task<div><i>AWS Fargate</i></div>", cx - 24, top + 400, C.COMPUTE)
        d.service("ic-db-" + z, "aurora", "Amazon Aurora<div><i>%s</i></div>" % role, cx - 24, top + 770, C.DATABASE)
        d.edge("e-db-" + z, "sv", "ic-db-" + z, (0.5, 1), (0.5, 0), points=[(sp, top + 740), (cx, top + 740)])
    d.edge("e", "ic-alb", "sv", (0.5, 1), (0.5, 0))
    out = tmp_path / "not-asked.drawio"
    d.save(out)
    assert {f[1] for f in lintmod.lint(out) if f[0] in "EW"} == {"az-frame"}
    d.asked("az-frame", "AZ の枠も描いてください")
    out = tmp_path / "asked.drawio"
    d.save(out)
    assert not [f for f in lintmod.lint(out) if f[0] in "EW"]


def test_agentcore_example_keeps_the_in_house_api_outside_the_aws_cloud(tmp_path):
    drawio = tmp_path / "ac.drawio"
    r = _py(SKILL / "examples" / "agentcore_agent.py", drawio, cwd=tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    cells, page = check_case.load(drawio)
    ok = lambda a: check_case.check(a, cells, page, drawio, tmp_path)[0]  # noqa: E731
    assert ok({"outside_text": r"社内\s*API", "of": "group_aws_cloud"})
    assert ok({"inside_text": r"社内\s*API", "of": "group_corporate_data_center"})
    assert not ok({"inside_text": r"社内\s*API", "of": "group_aws_cloud"})
    assert ok({"inside": "lambda", "of": "group_aws_cloud"})        # the Lambda tool IS on AWS
    assert ok({"count_box": "tile", "min": 0, "max": 0})                # AgentCore capabilities are plain icons
    assert ok({"count": "bedrock_agentcore", "min": 4})


def test_multi_account_example_keeps_the_iam_roles_out_of_the_region_boxes(tmp_path):
    drawio = tmp_path / "ma.drawio"
    r = _py(SKILL / "examples" / "multi_account_cicd.py", drawio, cwd=tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    cells, page = check_case.load(drawio)
    ok = lambda a: check_case.check(a, cells, page, drawio, tmp_path)[0]  # noqa: E731
    assert ok({"inside": "role", "of": "group_account"})
    assert ok({"outside": "role", "of": "group_region"})
    assert not _findings(drawio, "W", "global-in-region")


def test_the_public_export_carries_no_private_name_history_or_address():
    """tools/export_public.py: what the public repository gets is this tree under its public name, and no more."""
    if not (ROOT / "tools" / "export_public.py").exists():
        pytest.skip("this is the exported tree: the export script stays in the private repository")
    sys.path.insert(0, str(ROOT / "tools"))
    import export_public as ex
    tree = ex.build_tree("1.0.0", "2026-01-02")
    stop, _ = ex.scan(tree)
    assert not stop, stop
    assert "README.md" in tree and "skills/draw/SKILL.md" in tree and ".changelog/README.md" in tree
    assert not [f for f in tree if f.startswith(("tools/public/", ".changelog/")) and f != ".changelog/README.md"]
    assert "tools/export_public.py" not in tree
    for manifest in (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json"):
        assert '"version": "1.0.0"' in tree[manifest].decode("utf-8")
    assert json.loads(tree[".claude-plugin/plugin.json"])["name"] == ex.PUBLIC
    changelog = tree["CHANGELOG.md"].decode("utf-8")
    assert "## [1.0.0] - 2026-01-02" in changelog and changelog.count("\n## [") == 1
    # the scan is what stands between a slip and a public repository: it has to see one
    slip = "mail someone" + "@corp.co.jp or see C:" + chr(92) + "Users" + chr(92) + "somebody, aws-arch" + "-diagram"
    bad = dict(tree, **{"docs/x.md": slip.encode("utf-8")})      # put together here so this file passes the scan
    found = " ".join(ex.scan(bad)[0])
    assert "e-mail" in found and "home directory" in found and "private name" in found
    # the public versioning page is kept by hand: it may drop sections of this one, never grow its own
    here = {ln for ln in (ROOT / "docs" / "versioning.md").read_text(encoding="utf-8").splitlines() if ln.startswith("## ")}
    there = {ln for ln in tree["docs/versioning.md"].decode("utf-8").splitlines() if ln.startswith("## ")}
    assert there <= here, there - here
