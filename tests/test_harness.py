"""L1, second file: the lint rules that had no test of their own, and the L2 harness itself.

    python -m pytest tests -q

tests/test_plugin.py holds the builder, the house rules and the shipped examples. This file holds what the
review of the test cases (tests/README.md, "テストの見直し") found untested: seven lint rules, the assertions
tests/check_case.py gained for what a run leaves behind (its answer, the skill's hand-over, where the files
went), and tools/run_evals.py - without starting an agent.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from test_plugin import (EVALS, RENDER, ROOT, SCRIPTS, _findings, _pr_renders, _py, _tiny)

import check_case  # noqa: E402  (test_plugin put tests/ and the skill's scripts/ on sys.path)
import drawio_png  # noqa: E402
from awsdiagram import C, Diagram  # noqa: E402


# ---------------------------------------------------- lint rules that had no test of their own
def _two(tmp_path: Path, name: str, extra) -> Path:
    """Lambda -> DynamoDB on one row with room around it; `extra(d)` adds the defect."""
    d = Diagram(width=900, height=500)
    d.service("a", "lambda", "AWS Lambda", 100, 200, C.COMPUTE)
    d.service("b", "dynamodb", "Amazon DynamoDB", 600, 200, C.DATABASE)
    extra(d)
    out = tmp_path / (name + ".drawio")
    d.save(out)
    return out


def test_lint_flags_an_edge_through_an_icon_and_spares_one_that_goes_round(tmp_path):
    def through(d):
        d.service("m", "sqs", "Amazon SQS", 350, 200, C.APP_INT)          # stands on the straight line a -> b
        d.edge("e1", "a", "b", (1, 0.5), (0, 0.5))

    def round_it(d):
        d.service("m", "sqs", "Amazon SQS", 350, 200, C.APP_INT)
        d.edge("e1", "a", "b", (0.5, 0), (0.5, 0), points=[(124, 120), (624, 120)])   # over the top of all three

    hit = _findings(_two(tmp_path, "through", through), "W", "edge-crosses-icon")
    assert hit and "e1" in hit[0][2] and "m" in hit[0][2], hit
    assert not _findings(_two(tmp_path, "round", round_it), "W", "edge-crosses-icon")


def test_lint_flags_badges_and_steps_whose_numbers_do_not_match(tmp_path):
    def extra_badge(d):
        d.badge("b1", "1", 100, 60)
        d.badge("b2", "2", 600, 60)
        d.badge("b3", "3", 600, 400)
        d.steps(["one", "two"])

    def extra_step(d):
        d.badge("b1", "1", 100, 60)
        d.steps(["one", "two"])

    def matching(d):
        d.badge("b1", "1", 100, 60)
        d.badge("b2a", "2", 600, 60)
        d.badge("b2b", "2", 600, 400)      # one step, two places: a per-zone pair
        d.steps(["one", "two"])

    def page(name, extra):
        d = Diagram(width=1300, height=500, panel_x=900)
        d.service("a", "lambda", "AWS Lambda", 100, 200, C.COMPUTE)
        extra(d)
        d.save(tmp_path / (name + ".drawio"))
        return tmp_path / (name + ".drawio")

    assert [f for f in _findings(page("badge", extra_badge), "W", "badge-without-step") if "badge 3" in f[2]]
    assert [f for f in _findings(page("step", extra_step), "W", "step-without-badge") if "step 2" in f[2]]
    clean = page("match", matching)
    no_panel = _two(tmp_path, "nopanel", lambda d: d.badge("b1", "1", 100, 60))      # no steps(): nothing to compare
    assert not _findings(no_panel, "W", "badge-without-step")
    assert not _findings(clean, "W", "badge-without-step") and not _findings(clean, "W", "step-without-badge")


def test_lint_flags_a_badge_on_or_beside_a_line_and_spares_one_that_is_clear(tmp_path):
    def edge(d):
        d.edge("e1", "a", "b", (1, 0.5), (0, 0.5))                        # runs along the middle of the icons

    def on_line(d):
        edge(d)
        d.badge("b1", "1", 350, 206)                                      # the line runs through the badge

    def beside(d):
        edge(d)
        d.badge("b1", "1", 350, 182)                                      # a few px above the line

    def clear(d):
        edge(d)
        d.badge("b1", "1", 350, 80)

    assert [f for f in _findings(_two(tmp_path, "on", on_line), "W", "badge-near-edge") if "runs through" in f[2]]
    near = _findings(_two(tmp_path, "beside", beside), "W", "badge-near-edge")
    assert near and "px from edge e1" in near[0][2], near
    assert not _findings(_two(tmp_path, "clear", clear), "W", "badge-near-edge")


def test_lint_flags_a_repeated_id(tmp_path):
    """The builder refuses a duplicate id, so this can only come from an edited file - which is what lint reads."""
    src = _tiny(tmp_path).read_text(encoding="utf-8")
    assert not _findings(_tiny(tmp_path), "E", "duplicate-id")
    assert '<mxCell id="b" ' in src
    twice = tmp_path / "twice.drawio"
    twice.write_text(src.replace('<mxCell id="b" ', '<mxCell id="a" ', 1), encoding="utf-8")
    hit = _findings(twice, "E", "duplicate-id")
    assert hit and "'a'" in hit[0][2], hit


def test_lint_flags_a_label_that_leaves_the_page_but_not_the_glyph_inside_it(tmp_path):
    d = Diagram(width=600, height=300)
    d.service("a", "cloudwatch_2", "Amazon CloudWatch Synthetics", 20, 100, C.APP_INT)   # glyph on the page, label past x=0
    out = tmp_path / "label.drawio"
    d.save(out)
    hit = _findings(out, "W", "label-out-of-page")
    assert hit and hit[0][2].startswith("a "), hit
    assert not _findings(out, "E", "out-of-page")                         # the cell itself is on the page
    assert not _findings(_tiny(tmp_path), None, "label-out-of-page")


def test_lint_flags_a_cell_that_reaches_into_the_step_panel(tmp_path):
    def diagram(x):
        d = Diagram(width=1300, height=560, panel_x=960, panel_w=340)
        d.title("テスト図", "小さな図。")
        d.service("a", "lambda", "AWS Lambda", 200, 330, C.COMPUTE)
        d.service("b", "dynamodb", "Amazon DynamoDB", x, 330, C.DATABASE)
        d.edge("e1", "a", "b", (1, 0.5), (0, 0.5))
        d.steps(["<b>AWS Lambda</b> が <b>Amazon DynamoDB</b> に書き込む。"])
        out = tmp_path / ("panel%d.drawio" % x)
        d.save(out)
        return out

    hit = _findings(diagram(940), "W", "panel-intrusion")                 # the glyph crosses panel_x = 960
    assert [f for f in hit if f[2].startswith("b ")], hit
    assert not _findings(diagram(700), "W", "panel-intrusion")
    assert not _findings(_tiny(tmp_path), "W", "panel-intrusion")


def test_lint_notes_a_tail_off_the_face_centre_and_a_run_beside_a_border(tmp_path):
    """Both are I: a tail may leave off-centre on purpose (the fan out of one face), and a line near a border
    is for the reviewer to look at (review-checklist A4). Neither may be a W, and a clean diagram has neither."""
    d = Diagram(width=1000, height=600)
    d.group("acct", "Production account", 60, 60, 800, 400, C.ACCOUNT, gricon="group_account")
    d.service("a", "lambda", "AWS Lambda", 150, 200, C.COMPUTE)
    d.service("b", "dynamodb", "Amazon DynamoDB", 650, 200, C.DATABASE)
    d.service("c", "s3", "Amazon S3", 650, 350, C.STORAGE)
    d.edge("e1", "a", "b", (1, 0.25), (0, 0.5))                                         # the tail leaves a quarter down
    d.edge("e2", "a", "c", (0, 0.5), (0, 0.5), points=[(70, 224), (70, 374)])           # 10 px inside the left border
    out = tmp_path / "notes.drawio"
    d.save(out)
    off = _findings(out, "I", "exit-off-centre")
    assert [f for f in off if f[2].startswith("e1:")] and not [f for f in off if f[2].startswith("e2:")], off
    near = _findings(out, "I", "edge-near-border")
    assert near and near[0][2].startswith("e2 ") and "acct" in near[0][2], near
    assert not _findings(out, "W", "exit-off-centre") and not _findings(out, "W", "edge-near-border")
    assert not _findings(out, "W", "arrowhead-off-centre")                              # the HEADS are on face centres
    clean = _tiny(tmp_path)
    assert not _findings(clean, None, "exit-off-centre") and not _findings(clean, None, "edge-near-border")


# ---------------------------------------------------- check_case: what a run leaves behind
def test_check_case_counts_every_icon_with_a_star(tmp_path):
    """`"count": "*"` bounds the size of a diagram: a small request must not come back as a big one."""
    src = _tiny(tmp_path)
    cells, page = check_case.load(src)
    ok = lambda a: check_case.check(a, cells, page, src, tmp_path)[0]  # noqa: E731
    assert ok({"count": "*", "form": "service", "min": 2, "max": 2})
    assert not ok({"count": "*", "form": "service", "max": 1})
    assert ok({"count": "*", "form": "group", "min": 2, "max": 2})      # AWS Cloud and the Region


def test_check_case_no_files_and_generator_assertions(tmp_path):
    src = _tiny(tmp_path)                                               # tiny.drawio in tmp_path
    cells, page = check_case.load(src)
    ok = lambda a, ctx=None: check_case.check(a, cells, page, src, tmp_path, ctx)[0]  # noqa: E731
    assert ok({"no_files": ["*.drawio.png", "crop*.png"]})
    assert not ok({"no_files": ["*.drawio"]})                           # tiny.drawio is there
    assert not check_case.check({"no_files": ["*.x"]}, cells, page, src, None)[0]   # no directory, no context
    # with a run context, what the agent left anywhere in its working directory counts too
    assert not ok({"no_files": ["crop*.png"]}, {"cwd_files": ["work/crop1.png", "tiny.py"]})
    assert ok({"no_files": ["crop*.png"]}, {"cwd_files": ["tiny.py"]})

    assert not ok({"no_generator_matching": r"sys\.path"})              # no generator at all: not a pass
    assert not ok({"generator_matching": "Diagram"})
    (tmp_path / "tiny.py").write_text(
        "import sys\nsys.path.insert(0, '/x/plugins/cache/aws-koseizu/4.0.0/skills/draw/scripts')\n"
        "from awsdiagram import C, Diagram\nd = Diagram(width=600, height=300)\n", encoding="utf-8")
    assert not ok({"no_generator_matching": r"sys\.path"})
    msg = check_case.check({"no_generator_matching": r"sys\.path"}, cells, page, src, tmp_path)[1]
    assert "plugins/cache" in msg                                       # the message quotes the line
    assert ok({"no_generator_matching": "requests"})
    assert ok({"generator_matching": "Diagram", "min": 2, "max": 2})    # counts lines
    assert not ok({"generator_matching": "Diagram", "min": 3})
    # the generator is the one named after the diagram, not any .py that happens to be there
    (tmp_path / "other.py").write_text("import requests\n", encoding="utf-8")
    assert ok({"no_generator_matching": "requests"})


def test_check_case_run_context_assertions(tmp_path):
    src = _tiny(tmp_path)
    cells, page = check_case.load(src)
    ctx = {"answer": "図を作成しました。\n- 図: `C:\\work\\orders.drawio.png`\n判断した点: NAT gateway は各ゾーンに 1 つ。",
           "handover": "done.\n/work/orders.drawio.png\nこの図を直すときは、aws-koseizu:draw スキルをもう一度呼び…",
           "shipped": "orders.drawio.png", "cwd_files": ["orders.drawio.png", "orders.py"]}
    ok = lambda a, c=ctx: check_case.check(a, cells, page, src, tmp_path, c)[0]  # noqa: E731
    assert ok({"answer_matching": "NAT"}) and not ok({"answer_matching": "Bedrock"})
    assert ok({"answer_matching": r"作成.*判断した点"})                   # a pattern may span lines
    assert ok({"no_answer_matching": "Bedrock"}) and not ok({"no_answer_matching": "NAT"})
    assert ok({"handover_matching": "aws-koseizu:draw"}) and not ok({"handover_matching": "NAT"})
    assert ok({"handover_matching": r"[\\/][^\s`]*\.drawio\.png"})
    assert ok({"no_handover_matching": "NAT"})
    assert ok({"shipped_at": "."}) and not ok({"shipped_at": "tests/out/revise"})
    assert ok({"shipped_at": "tests/out/revise"}, dict(ctx, shipped="tests/out/revise/orders.drawio.png"))
    assert not ok({"shipped_at": "."}, dict(ctx, shipped="out/orders.drawio.png"))   # a folder it made up
    assert not ok({"shipped_at": "."}, dict(ctx, shipped=None))
    # without a context none of them can hold - an unrecorded run must not pass by default
    for a in ({"answer_matching": "."}, {"no_answer_matching": "x"}, {"handover_matching": "."},
              {"no_handover_matching": "x"}, {"shipped_at": "."}):
        assert not ok(a, None), a
    # the skill was never called: there is no hand-over, and "it does not say X" is not a pass
    assert not ok({"no_handover_matching": "x"}, dict(ctx, handover=""))


def test_check_case_finds_the_context_above_a_nested_output_and_judges_a_run_without_a_diagram(tmp_path, capsys):
    case = tmp_path / "revise-existing"
    nested = case / "tests" / "out" / "revise"
    nested.mkdir(parents=True)
    assert check_case.find_context(nested) is None
    (case / "context.json").write_text(json.dumps(
        {"answer": "どの図を直すのか、.drawio.png のパスを教えてください。", "handover": "", "shipped": None,
         "cwd_files": []}, ensure_ascii=False), encoding="utf-8")
    assert check_case.find_context(nested) == (case / "context.json").resolve()
    assert check_case.find_context(case) == (case / "context.json").resolve()
    # `-` in place of the diagram: only what the run recorded can be asserted
    rc = check_case.main(["--assert", json.dumps([{"answer_matching": "パス"}, {"no_files": ["*.py", "*.png"]}]),
                          "-", "--context", str(case / "context.json")])
    assert rc == 0, capsys.readouterr().out
    rc = check_case.main(["--assert", json.dumps([{"answer_matching": "パス"}, {"count": "s3", "min": 0, "max": 0}]),
                          "-", "--context", str(case / "context.json")])
    out = capsys.readouterr().out
    assert rc == 1 and "no diagram to check" in out and "1/2 passed" in out
    (case / "context.json").write_text(json.dumps({"answer": "x", "cwd_files": ["orders.py"]}), encoding="utf-8")
    assert check_case.main(["--assert", json.dumps([{"no_files": ["*.py"]}]), "-",
                            "--context", str(case / "context.json")]) == 1


# ---------------------------------------------------- tools/run_evals.py (no agent is started)
def _run_evals():
    sys.path.insert(0, str(ROOT / "tools"))
    import run_evals
    return run_evals


def _stream(*events) -> str:
    return "\n".join(json.dumps(e, ensure_ascii=False) for e in events)


def test_run_evals_reads_the_answer_and_the_hand_over_from_the_stream():
    runner = _run_evals()
    skill = {"type": "tool_use", "id": "toolu_1", "name": "Skill", "input": {"skill": "aws-koseizu:draw"}}
    bash = {"type": "tool_use", "id": "toolu_2", "name": "Bash", "input": {"command": "ls"}}
    out = runner.read_stream(_stream(
        {"type": "system", "subtype": "init"},
        {"type": "system", "subtype": "notice", "message": "a line whose message is text, not a turn"},
        {"type": "user", "message": {"content": "a turn whose content is a plain string"}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "描きます"}, skill, bash]},
         "parent_tool_use_id": None},
        # the subagent's own traffic is not the hand-over, whatever it contains
        {"type": "user", "parent_tool_use_id": "toolu_1",
         "message": {"content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "INNER"}]}},
        {"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "toolu_2", "content": "a.py"},
            {"type": "tool_result", "tool_use_id": "toolu_1",
             "content": [{"type": "text", "text": "図: /w/a.drawio.png"}, {"type": "text", "text": "スキルをもう一度呼び"}]}]}},
        {"type": "result", "result": "図を作成しました。", "modelUsage": {
            "claude-haiku-5-5": {"outputTokens": 900}, "claude-sonnet-5-5": {"outputTokens": 40}}}) + "\nnot json\n[1]\n")
    assert out["parsed"] and out["answer"] == "図を作成しました。"
    assert out["handover"] == "図: /w/a.drawio.png\nスキルをもう一度呼び"
    assert out["usage"] == {"claude-haiku-5-5": 900, "claude-sonnet-5-5": 40}
    # a string result is read too
    out = runner.read_stream(_stream(
        {"type": "assistant", "message": {"content": [skill]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "H"}]}},
        {"type": "result", "result": "A"}))
    assert (out["answer"], out["handover"]) == ("A", "H")
    # the conversation answered without calling the skill: no hand-over
    out = runner.read_stream(_stream({"type": "result", "result": "パスを教えてください"}))
    assert out["handover"] == "" and out["usage"] == {}
    assert not runner.read_stream("claude: command failed\n")["parsed"]   # not a stream at all: the caller keeps stdout


def test_run_evals_prepare_does_nothing_without_a_setup(tmp_path):
    runner = _run_evals()
    assert runner.prepare({"id": "x", "query": "q"}, tmp_path) == {}
    assert not list(tmp_path.iterdir())


@pytest.mark.skipif(not RENDER, reason="builds a diagram (AWSDIAGRAM_TEST_RENDER=1)")
@pytest.mark.parametrize("cid, where", [("revise-existing", "tests/out/revise"),          # a shipped example
                                        ("revise-earlier-style", "docs/arch")])          # tests/fixtures/version-1
def test_run_evals_prepare_builds_the_diagram_a_revision_starts_from(cid, where, tmp_path):
    runner = _run_evals()
    case = next(e for e in EVALS["evals"] if e["id"] == cid)
    given = runner.prepare(case, tmp_path)
    png = tmp_path / where / "orders.drawio.png"
    assert list(given) == [png] and given[png] == png.read_bytes()
    assert (png.parent / "orders.py").is_file()
    assert _py(SCRIPTS / "drawio_png.py", "--verify", png).returncode == 0


def test_pr_renders_l2_section_accepts_a_case_that_must_not_draw(tmp_path):
    """`expect: no_diagram`: no picture is the right outcome, and the verdict comes from the answer."""
    pr = _pr_renders()
    cid = next(e["id"] for e in EVALS["evals"] if e.get("expect") == "no_diagram")
    run = tmp_path / "2026-01-01-some-model"
    (run / cid).mkdir(parents=True)
    meta = {"cases": {cid: {"verdict": "pass", "model": "some-model", "commit": "0123456789", "dirty": False}}}
    (run / "run.json").write_text(json.dumps(meta), encoding="utf-8")
    ctx = {"answer": "どの図を直すのか分かりません。.drawio.png のパスを教えてください。", "handover": "",
           "shipped": None, "cwd_files": []}
    (run / cid / "context.json").write_text(json.dumps(ctx, ensure_ascii=False), encoding="utf-8")
    md, files = pr.l2_section(run, lambda p: "IMAGES/" + p)
    row = next(ln for ln in md.splitlines() if ln.startswith("| `%s` |" % cid))
    assert not files and "| 合格 |" in row and "図なし" not in row, row
    assert "図を描かないのが正しいシナリオです" in md and "1 本が構造アサーションに合格" in md
    # the same case with an answer that does not say what is missing fails, on the answer
    ctx["answer"] = "了解しました。"
    (run / cid / "context.json").write_text(json.dumps(ctx, ensure_ascii=False), encoding="utf-8")
    md, _ = pr.l2_section(run, lambda p: "IMAGES/" + p)
    assert "**不合格**" in md and "answer_matching" in md
    # and one where the agent drew something anyway fails whatever it answered
    from PIL import Image
    Image.new("RGB", (40, 30), "white").save(tmp_path / "blank.png")
    (run / cid / "guess.drawio.png").write_bytes(
        drawio_png.embed((tmp_path / "blank.png").read_bytes(), _tiny(tmp_path).read_text(encoding="utf-8")))
    md, files = pr.l2_section(run, lambda p: "IMAGES/" + p)
    assert "**不合格**" in md and "描かないはずの依頼で図を描いた" in md and files


@pytest.mark.skipif(not RENDER, reason="builds a diagram (AWSDIAGRAM_TEST_RENDER=1)")
def test_a_build_with_a_W_left_still_prints_the_reminders_for_the_hand_over(tmp_path):
    """SKILL.md step 5 hands a diagram over with a W that survived three rebuilds: the member lists and the sentences
    to write around are printed then too, with NOT CLEAN after them."""
    gen = tmp_path / "left.py"
    gen.write_text("# HAND-OVER: aws_ecs_service x6: shop-a, shop-b\n"
                   "from awsdiagram import C, Diagram\nd = Diagram(width=900, height=700, plain=False)\n"
                   'd.service("fn", "lambda", "AWS Lambda<div><i>集計</i></div>", 100, 100, C.COMPUTE)\nd.save()\n',
                   encoding="utf-8")
    r = _py(SCRIPTS / "build.py", gen)
    assert r.returncode == 0, r.stdout + r.stderr
    at = [r.stdout.index(x) for x in ("HAND-OVER NOTES", "HAND-OVER LANGUAGE", "NOT CLEAN")]
    assert at == sorted(at) and "shop-a, shop-b" in r.stdout


def test_build_prints_back_the_generators_hand_over_block(tmp_path, capsys):
    """An overview's member lists are written into the generator when the inventory is read; the build puts them
    in front of whoever writes the hand-over, console-safe."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "draw" / "scripts"))
    import build
    gen = tmp_path / "g.py"
    gen.write_text('"""doc"""\nx = 1\n# HAND-OVER: aws_ecs_service x6: shop-a, shop-b\n# not drawn - 監視 x3\n#\ny = 2\n# another comment\n',
                   encoding="utf-8")
    build.hand_over_notes(gen)
    out = capsys.readouterr().out
    assert "HAND-OVER NOTES" in out and "    aws_ecs_service x6: shop-a, shop-b" in out
    assert "not drawn - \\u76e3\\u8996 x3" in out and "another comment" not in out and out.isascii()
    # the same lines inside the docstring, with or without a #: L2 tfstate-large-other-shape wrote them there
    gen.write_text('"""doc\n\nHAND-OVER: aws_sqs_queue x2: jobs, mails\n# aws_s3_bucket x2: a, b\nnot drawn - alarms x3\n"""\n'
                   'x = 1\n# another comment\n', encoding="utf-8")
    build.hand_over_notes(gen)
    out = capsys.readouterr().out
    assert out.splitlines()[1:] == ["    aws_sqs_queue x2: jobs, mails", "    aws_s3_bucket x2: a, b", "    not drawn - alarms x3"]
    for quotes in ('"""', "'''"):                       # the docstring may close on the last note's line
        gen.write_text(quotes + "doc\n\nHAND-OVER: aws_sqs_queue x2: jobs\nnot drawn - alarms x3" + quotes
                       + "\nimport sys\n", encoding="utf-8")
        build.hand_over_notes(gen)
        assert capsys.readouterr().out.splitlines()[1:] == ["    aws_sqs_queue x2: jobs", "    not drawn - alarms x3"]
    plain = tmp_path / "p.py"
    plain.write_text("x = 1\n", encoding="utf-8")
    build.hand_over_notes(plain)
    assert capsys.readouterr().out == ""
