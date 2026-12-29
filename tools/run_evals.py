"""Run L2 scenarios end to end: a fresh headless agent draws each one, check_case.py judges it.

    python tools/run_evals.py multi-az-vpc hybrid-two-vpcs      # the cases named
    python tools/run_evals.py --all                             # every case in evals.json
    python tools/run_evals.py --all --jobs 3 --model claude-haiku-5-5

A `claude -p` process is started per case with THIS working tree as the plugin
(--plugin-dir) and the case's `query` as its only input. It works in a fresh
temporary directory OUTSIDE the repository: Claude Code refuses, as "a
sensitive file", every write into the directory a plugin is loaded from, so an
agent started under tests/out could not save its generator. What it leaves
behind - one generator and one .drawio.png - is copied to
tests/out/l2/<date>-<model>/<case id>/ (not committed) and checked against the
case's `assertions` (tests/check_case.py). The agent's answer is kept there as
agent.log, the verdict as check.log, and the last lines say which cases passed.
run.json beside the case directories records, per case, the verdict, the model
and the commit the working tree was at; `python tools/pr_renders.py l2` puts
the diagrams and that record into the pull request's description.

The model defaults to Claude Haiku 5.5: the skill is verified with a small
model, so that what passes does not depend on a large one filling the gaps in
SKILL.md (.claude/rules/models.md). Passing here is the gate to the human
review of the renders (tests/README.md, L3), not a replacement for it.

A case that revises an existing diagram names its input in `setup`:
{"build": {"<example>.py": "<path>.py"}} copies that shipped example ("<directory>/<name>.py":
a generator under tests/fixtures) to the path inside the agent's working
directory (the one the request names) and builds it there. A diagram the agent leaves exactly as it was given does not
count as shipped. A case that draws an existing environment names its input the
same way: {"copy": {"<path under tests/fixtures>": "<path>"}} copies a state
file or a directory of Terraform code into the working directory. A case with `"expect": "no_diagram"` passes when the agent
draws nothing and its answer satisfies the assertions.

Beside agent.log (the answer) the case directory gets handover.log - what the
skill's subagent returned to the conversation, before it was retold - and
context.json, which holds both, the path of the shipped diagram relative to the
agent's working directory and the files left there. The assertions about the
answer, the hand-over and where the files went read it (tests/check_case.py).
The agent may run Bash, Read, Write, Edit, Glob, Grep and
Skill without asking; run this only in a checkout you trust.
Exit code 1 if any case fails or leaves no diagram.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "skills" / "draw" / "evals" / "evals.json"
FIXTURES = ROOT / "tests" / "fixtures"
DEFAULT_MODEL = "claude-haiku-5-5"
MODELS: dict[str, dict[str, int]] = {}     # case id -> {model: output tokens}, filled as cases finish
RECORDING = threading.Lock()
TOOLS = ["Bash", "Read", "Write", "Edit", "Glob", "Grep", "Skill"]
PLUGIN = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["name"]


def only_this_plugin(folder: Path) -> Path:
    """A settings file that turns off every plugin the user has installed.

    An installed copy of this plugin (or of the one it was renamed from) offers a `draw` skill with nearly the same
    description, and the agent picks either: three of twenty cases of one run were drawn by the installed release
    instead of the working tree. The run then says nothing about the change under test.
    """
    enabled: dict = {}
    for f in (Path.home() / ".claude" / "settings.json", Path.home() / ".claude" / "settings.local.json"):
        try:
            enabled.update(json.loads(f.read_text(encoding="utf-8")).get("enabledPlugins") or {})
        except (OSError, ValueError):
            pass
    path = folder.resolve() / "only-this-plugin.json"       # the agent runs in another directory
    path.write_text(json.dumps({"enabledPlugins": {k: False for k in enabled}}), encoding="utf-8")
    return path


def run_case(case: dict, out: Path, model: str, timeout: int) -> tuple[str, str]:
    """Returns (verdict, detail): verdict is pass / FAIL / NO DIAGRAM / TIMEOUT / AGENT ERROR."""
    if out.exists():
        shutil.rmtree(out)                  # a rerun must not be judged on the last run's diagram
    out.mkdir(parents=True)
    claude = shutil.which("claude")
    if not claude:
        return "AGENT ERROR", "claude is not on PATH"
    work = Path(tempfile.mkdtemp(prefix="awsdiagram-l2-%s-" % case["id"]))
    try:
        return _run_in(case, work, out, claude, model, timeout)
    finally:
        for f in work.rglob("*"):           # keep what the agent shipped, wherever it stopped
            if f.is_file() and f.suffix in (".py", ".png"):
                dest = out / f.relative_to(work)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dest)
        shutil.rmtree(work, ignore_errors=True)


def prepare(case: dict, work: Path) -> dict[Path, bytes]:
    """What the case's `setup` puts into the agent's working directory before it starts: `build` maps a
    shipped example, or with a directory in its name a generator under tests/fixtures, to the path of a
    generator, which is copied there and built into the .drawio.png beside it (a revision needs a diagram
    to revise); `copy` maps a file or directory under tests/fixtures to where
    the request says it is (state files, a repository to read). Returns the built diagrams and their bytes."""
    given: dict[Path, bytes] = {}
    for fixture, dest in (case.get("setup") or {}).get("copy", {}).items():
        src, to = FIXTURES / fixture, work / dest
        if src.is_dir():
            shutil.copytree(src, to, dirs_exist_ok=True)
        else:
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, to)
    for example, dest in (case.get("setup") or {}).get("build", {}).items():
        gen = work / dest
        gen.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy((FIXTURES if "/" in example else ROOT / "skills" / "draw" / "examples") / example, gen)
        b = subprocess.run([sys.executable, str(ROOT / "skills" / "draw" / "scripts" / "build.py"), str(gen)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        png = gen.with_name(gen.stem + ".drawio.png")
        if not png.exists():
            raise RuntimeError("could not prepare the input diagram: " + (b.stdout + b.stderr).strip()[-200:])
        given[png] = png.read_bytes()
    return given


def read_stream(stdout: str) -> dict:
    """The lines of `claude -p --output-format stream-json`: the answer and the model usage (the last
    `result` line), and the hand-over - what the Skill tool gave back to the conversation, which is the
    forked subagent's last message before the conversation retold it."""
    out = {"answer": "", "handover": "", "usage": {}, "parsed": False, "skills": []}
    skill_calls: set[str] = set()
    handovers: list[str] = []
    for line in stdout.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        if ev.get("type") == "result":
            out.update(answer=ev.get("result") or "", parsed=True,
                       usage={m: u.get("outputTokens", 0) for m, u in (ev.get("modelUsage") or {}).items()})
        if ev.get("parent_tool_use_id"):
            continue                        # the subagent's own traffic, not the conversation's
        message = ev.get("message")         # a dict on assistant / user lines; some system lines carry a string
        content = message.get("content") if isinstance(message, dict) else None
        for block in content if isinstance(content, list) else []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use" and block.get("name") == "Skill":
                skill_calls.add(block.get("id"))
                out["skills"].append(str((block.get("input") or {}).get("skill")))
            elif block.get("type") == "tool_result" and block.get("tool_use_id") in skill_calls:
                body = block.get("content")
                if isinstance(body, list):
                    body = "\n".join(b.get("text", "") for b in body if isinstance(b, dict))
                handovers.append(body or "")
    out["handover"] = "\n\n".join(h for h in handovers if h)
    return out


def _run_in(case: dict, work: Path, out: Path, claude: str, model: str, timeout: int) -> tuple[str, str]:
    try:
        given = prepare(case, work)
    except RuntimeError as e:
        return "AGENT ERROR", str(e)
    cmd = [claude, "-p", "--model", model, "--plugin-dir", str(ROOT), "--settings", str(only_this_plugin(out)),
           "--permission-mode", "acceptEdits",
           "--allowedTools", *TOOLS, "--output-format", "stream-json", "--verbose", "--", case["query"]]
    # The skill names its own model (SKILL.md: context: fork, model). A subagent-model override inherited from
    # the shell - this repository's .claude/settings.json sets one for development - would silently replace it,
    # and the run would test another model than the one a user gets.
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_CODE_SUBAGENT_MODEL")}
    try:
        r = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return "TIMEOUT", "no answer after %d s" % timeout
    # The JSON result says which model wrote how much: the skill forks into its own model (SKILL.md), so the
    # model named on the command line is not necessarily the one that drew.
    stream = read_stream(r.stdout)
    answer = stream["answer"] if stream["parsed"] else r.stdout
    MODELS[case["id"]] = stream["usage"]
    (out / "agent.log").write_text(answer + ("\n--- stderr ---\n" + r.stderr if r.stderr.strip() else ""),
                                   encoding="utf-8")
    if stream["handover"]:
        (out / "handover.log").write_text(stream["handover"], encoding="utf-8")
    if r.returncode != 0:
        return "AGENT ERROR", "claude exited %d (agent.log)" % r.returncode
    others = sorted({s for s in stream["skills"] if s.endswith(":draw") and not s.startswith(PLUGIN + ":")})
    if others:
        return "WRONG PLUGIN", "drawn by %s, not by this working tree: the run tests nothing" % ", ".join(others)
    # A diagram the setup put there and the agent did not touch is not something it shipped.
    pngs = sorted((p for p in work.rglob("*.drawio.png") if given.get(p) != p.read_bytes()),
                  key=lambda p: p.stat().st_mtime)
    shipped = pngs[-1] if pngs else None
    # What only this run knows, for the assertions about the answer, the hand-over and where the files went
    # (tests/check_case.py). Kept with the outputs, so that pr_renders.py can judge the run again.
    context = {"answer": answer, "handover": stream["handover"],
               "shipped": shipped.relative_to(work).as_posix() if shipped else None,
               "cwd_files": sorted(f.relative_to(work).as_posix() for f in work.rglob("*") if f.is_file())}
    (out / "context.json").write_text(json.dumps(context, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    check = [sys.executable, str(ROOT / "tests" / "check_case.py"), case["id"]]
    if case.get("expect") == "no_diagram":
        if shipped:
            return "FAIL", "drew %s although the request gives nothing to draw (agent.log)" % shipped.name
        check += ["-", "--context", str(out / "context.json")]
    elif not shipped:
        if given:
            return "NO DIAGRAM", "the agent left the input diagram as it was (agent.log says why)"
        return "NO DIAGRAM", "the agent left no .drawio.png in its working directory (agent.log says why)"
    else:
        check += [str(shipped), "--dir", str(shipped.parent), "--context", str(out / "context.json")]
    c = subprocess.run(check, capture_output=True, text=True, encoding="utf-8", errors="replace")
    (out / "check.log").write_text(c.stdout + c.stderr, encoding="utf-8")
    shipped_name = shipped.name if shipped else "no diagram, as expected"
    fails = [ln.strip() for ln in c.stdout.splitlines() if ln.strip().startswith("FAIL")]
    tally = next((ln for ln in reversed(c.stdout.splitlines()) if ln.startswith("== ") and "passed" in ln), "")
    if c.returncode == 0:
        return "pass", "%s  %s" % (tally.strip("= "), shipped_name)
    return "FAIL", "%s  %s\n      %s" % (tally.strip("= "), shipped_name, "\n      ".join(fails[:6]))


def record(root: Path, results: dict[str, tuple[str, str]], model: str) -> None:
    """Merge this invocation's cases into <root>/run.json (a rerun of one case keeps the others' records)."""
    def git(*args: str) -> str:
        r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return r.stdout.strip() if r.returncode == 0 else ""
    path = root / "run.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"cases": {}}
    commit, dirty = git("rev-parse", "HEAD"), bool(git("status", "--porcelain", "--untracked-files=no"))
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    for cid, (verdict, detail) in results.items():
        data["cases"][cid] = {"verdict": verdict, "detail": detail.splitlines()[0] if detail else "", "model": model, "output_tokens": MODELS.get(cid, {}),
                              "commit": commit, "dirty": dirty, "finished": now}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cases", nargs="*", help="case ids from evals.json")
    ap.add_argument("--all", action="store_true", help="every case in evals.json")
    ap.add_argument("--model", default=DEFAULT_MODEL, help="model id (default %s)" % DEFAULT_MODEL)
    ap.add_argument("--jobs", type=int, default=2, help="agents running at once (default 2)")
    ap.add_argument("--timeout", type=int, default=2400, help="seconds per case (default 2400)")
    ap.add_argument("--out", type=Path, help="output root (default tests/out/l2/<date>-<model>)")
    ns = ap.parse_args()

    known = {e["id"]: e for e in json.loads(EVALS.read_text(encoding="utf-8"))["evals"]}
    ids = list(known) if ns.all else ns.cases
    if not ids:
        ap.error("name at least one case, or pass --all (ids: %s)" % ", ".join(known))
    unknown = [i for i in ids if i not in known]
    if unknown:
        ap.error("unknown case id: %s" % ", ".join(unknown))
    root = ns.out or ROOT / "tests" / "out" / "l2" / ("%s-%s" % (datetime.date.today().isoformat(), ns.model))
    print("model %s, %d case(s), %d at once -> %s" % (ns.model, len(ids), ns.jobs, root), flush=True)

    def one(cid: str):
        verdict, detail = run_case(known[cid], root / cid, ns.model, ns.timeout)
        drew = ", ".join("%s %d" % kv for kv in sorted(MODELS.get(cid, {}).items(), key=lambda kv: -kv[1]))
        detail += ("\n      output tokens: " + drew) if drew else ""
        print(("%-11s %-28s %s" % (verdict, cid, detail)).encode("ascii", "replace").decode("ascii"), flush=True)
        with RECORDING:                     # case by case: a run that is stopped keeps what it finished
            record(root, {cid: (verdict, detail)}, ns.model)
        return verdict, detail

    with ThreadPoolExecutor(max_workers=max(1, ns.jobs)) as pool:
        results = dict(zip(ids, pool.map(one, ids)))
    verdicts = [v for v, _ in results.values()]
    passed = verdicts.count("pass")
    print("== %d/%d passed with %s" % (passed, len(ids), ns.model))
    return 0 if passed == len(ids) else 1


if __name__ == "__main__":
    sys.exit(main())
