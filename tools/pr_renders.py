"""Put the rendered diagrams into a pull request's description, so the PR can be judged by looking at it.

    python tools/pr_renders.py examples --build-head --base-ref origin/main   # the shipped examples vs main
    python tools/pr_renders.py l2 tests/out/l2/2026-11-23-claude-haiku-5-5   # what tools/run_evals.py left
    python tools/pr_renders.py l2                                # the newest run under tests/out/l2
    python tools/pr_renders.py examples --dry-run                # print the section, push and edit nothing
    python tools/pr_renders.py prune --days 90                   # drop the images of long-closed pull requests

Two sections, each rewritten in place between its own markers and leaving the
rest of the description alone:

  examples  tests/out/<example>/<example>.drawio.png, as `AWSDIAGRAM_TEST_RENDER=1
            pytest` leaves them, or built now with --build-head. With
            --base-ref the same examples are built from that commit (its
            generators, its builder, its renderer) and compared exactly, every
            channel of every pixel: a changed diagram is shown beside the old
            one with the changed areas boxed in red, an unchanged one is
            folded away. ci.yml does this on every push to a pull request,
            in two steps: `build` draws both sides and has no token, `examples
            --built` compares and publishes.
  l2        the diagrams a fresh agent drew from each scenario's request alone
            (tools/run_evals.py), with the verdict of tests/check_case.py.
            Run by hand: the scenarios need a Claude login, which CI has not.

The images are committed to a ref of their own per pull request and section
(refs/pr-renders/<number>/examples, .../l2: one parentless commit, force-pushed,
so nothing accumulates within a pull request) and the description links to that
commit. The ref is deliberately not a branch: it stays out of the branch list
and a plain `git clone` or `git fetch` does not download it. The repository is
private; a github.com/.../blob/<sha>/...?raw=true link is served to whoever may
read the repository. `prune` deletes the refs of pull requests closed more than
--days ago (prune-renders.yml runs it weekly); the pictures in those
descriptions then stop showing.

The pull request defaults to the open one of the current branch. The token is
GH_TOKEN / GITHUB_TOKEN, else whatever `git credential fill` answers for
github.com in this repository - so the account is the one `git push` uses.
Needs Pillow (requirements-dev.txt). Exit code 1 if there is nothing to show.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "skills" / "draw" / "examples"
EVALS = ROOT / "skills" / "draw" / "evals" / "evals.json"
OUT = ROOT / "tests" / "out"
BODY_LIMIT = 65536          # GitHub refuses a longer description
REF_PREFIX = "refs/pr-renders/"            # not under refs/heads: no branch, not fetched by a plain clone
LEGACY_PREFIX = "refs/heads/pr-renders/"   # where the images were at first
TILE = 40                   # px: changed pixels are gathered into tiles of this size before boxing


# ---------------------------------------------------------------- git / GitHub

def _git(*args: str, env: dict | None = None, input: bytes | None = None, check: bool = True) -> str:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, input=input,
                       env={**os.environ, **(env or {})})
    if check and r.returncode != 0:
        raise SystemExit("git %s failed:\n%s" % (" ".join(args[:3]), r.stderr.decode("utf-8", "replace")))
    return r.stdout.decode("utf-8", "replace").strip()


def repo_slug() -> str:
    if os.environ.get("GITHUB_REPOSITORY"):
        return os.environ["GITHUB_REPOSITORY"]
    m = re.search(r"github\.com[:/]+([^/]+/[^/]+?)(?:\.git)?/?$", _git("remote", "get-url", "origin"))
    if not m:
        raise SystemExit("origin is not a github.com repository")
    return m.group(1)


_TOKEN: list[str] = []


def token() -> str:
    if not _TOKEN:
        _TOKEN.append(_find_token())
    return _TOKEN[0]


def _find_token() -> str:
    for name in ("GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(name):
            return os.environ[name]
    out = _git("credential", "fill", input=b"protocol=https\nhost=github.com\n\n",
               env={"GIT_TERMINAL_PROMPT": "0"}, check=False)
    m = re.search(r"^password=(.+)$", out, re.M)
    if not m:
        raise SystemExit("no GitHub token: set GH_TOKEN, or make `git push` work in this repository first")
    return m.group(1)


def api(method: str, path: str, payload: dict | None = None):
    req = urllib.request.Request(
        "https://api.github.com" + path, method=method,
        data=None if payload is None else json.dumps(payload).encode("utf-8"),
        headers={"Authorization": "Bearer " + token(), "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "pr-renders"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise SystemExit("GitHub %s %s: %d %s" % (method, path, e.code, e.read().decode("utf-8", "replace")[:300]))


def find_pr(repo: str) -> int:
    branch = _git("rev-parse", "--abbrev-ref", "HEAD")
    prs = api("GET", "/repos/%s/pulls?state=open&head=%s:%s" % (repo, repo.split("/")[0], branch))
    if not prs:
        raise SystemExit("no open pull request for branch %s; pass --pr <number>" % branch)
    return prs[0]["number"]


def push_images(files: dict[str, Path], ref: str, message: str) -> str:
    """One parentless commit holding exactly `files` (path in the tree -> file on disk), force-pushed to
    <ref> (a full ref name). Built with a throwaway index, so the working tree and the real index are not touched."""
    with tempfile.TemporaryDirectory() as tmp:
        env = {"GIT_INDEX_FILE": str(Path(tmp) / "index")}
        for name in ("AUTHOR", "COMMITTER"):       # a CI checkout has no identity configured
            for key, conf, default in (("NAME", "user.name", "pr-renders"),
                                       ("EMAIL", "user.email", "pr-renders@users.noreply.github.com")):
                var = "GIT_%s_%s" % (name, key)
                if not os.environ.get(var):
                    env[var] = _git("config", conf, check=False) or default
        for path, src in sorted(files.items()):
            blob = _git("hash-object", "-w", "--no-filters", str(src))
            _git("update-index", "--add", "--cacheinfo", "100644,%s,%s" % (blob, path), env=env)
        tree = _git("write-tree", env=env)
        commit = _git("commit-tree", tree, "-m", message, env=env)
    _git("push", "--force", "--quiet", "origin", "%s:%s" % (commit, ref))
    return commit


# ---------------------------------------------------------------- the description

def markers(section: str) -> tuple[str, str]:
    return "<!-- pr-renders:%s:start -->" % section, "<!-- pr-renders:%s:end -->" % section


def replace_section(body: str, section: str, content: str) -> str:
    """`content` between the section's markers: in place when the markers are there, else appended."""
    start, end = markers(section)
    block = "%s\n%s\n%s" % (start, content.strip("\n"), end)
    body = (body or "").replace("\r\n", "\n")
    i, j = body.find(start), body.find(end)
    if i != -1 and j > i:
        return body[:i] + block + body[j + len(end):]
    return (body.rstrip("\n") + "\n\n" if body.strip() else "") + block + "\n"


def img(url: str, alt: str, width: int | None = None) -> str:
    w = ' width="%d"' % width if width else ""
    return '<a href="%s"><img src="%s" alt="%s"%s></a>' % (url, url, alt, w)


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


# ---------------------------------------------------------------- examples

def compare(base: Path, head: Path, diff_out: Path) -> tuple[str, str]:
    """('same' | 'changed' | 'resized', note). For 'changed', writes to diff_out the new render at half size,
    washed out except where it differs from the old one, each such area boxed in red."""
    from PIL import Image, ImageChops, ImageDraw
    with Image.open(base) as a, Image.open(head) as b:
        a, b = a.convert("RGBA"), b.convert("RGBA")
    if a.size != b.size:
        return "resized", "%d×%d → %d×%d px" % (*a.size, *b.size)
    # "same" is exact: any difference in any channel of any pixel, alpha included, counts.
    mask = None
    for band in ImageChops.difference(a, b).split():
        mask = band if mask is None else ImageChops.lighter(mask, band)
    mask = mask.point(lambda v: 255 if v else 0)
    if mask.getbbox() is None:
        return "same", ""
    a, b = a.convert("RGB"), b.convert("RGB")
    w, h = b.size
    gw, gh = -(-w // TILE), -(-h // TILE)
    # A tile is "changed" when any pixel in it is: BOX averages the tile, so any non-zero average means one was.
    small = mask.resize((gw, gh), Image.BOX).point(lambda v: 255 if v > 0 else 0)
    px = small.load()
    seen, boxes = set(), []
    for y in range(gh):
        for x in range(gw):
            if not px[x, y] or (x, y) in seen:
                continue
            stack, x0, y0, x1, y1 = [(x, y)], x, y, x, y
            seen.add((x, y))
            while stack:                            # 8-connected tiles become one box
                cx, cy = stack.pop()
                x0, y0, x1, y1 = min(x0, cx), min(y0, cy), max(x1, cx), max(y1, cy)
                for nx in (cx - 1, cx, cx + 1):
                    for ny in (cy - 1, cy, cy + 1):
                        if 0 <= nx < gw and 0 <= ny < gh and px[nx, ny] and (nx, ny) not in seen:
                            seen.add((nx, ny))
                            stack.append((nx, ny))
            boxes.append((x0 * TILE, y0 * TILE, min(w, (x1 + 1) * TILE), min(h, (y1 + 1) * TILE)))
    out = Image.blend(b, Image.new("RGB", b.size, "white"), 0.65)
    draw = ImageDraw.Draw(out)
    for box in boxes:
        out.paste(b.crop(box), box[:2])
    for x0, y0, x1, y1 in boxes:
        draw.rectangle((x0 - 6, y0 - 6, x1 + 5, y1 + 5), outline=(220, 0, 0), width=6)
    out.resize((w // 2, h // 2), Image.LANCZOS).save(diff_out, optimize=True)
    share = 100.0 * sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in boxes) / (w * h)
    return "changed", "%d か所、図の %s" % (len(boxes), "約 %.0f%%" % share if share >= 1 else "1% 未満")


def build_examples(tree: Path, dest: Path, who: str, nested: bool = False) -> dict[str, str]:
    """Build every example of the checkout at `tree` with that checkout's own build.py, into
    dest/<stem>.drawio.png (or dest/<stem>/<stem>.drawio.png when nested, the layout pytest leaves).
    Both sides of a comparison go through here: same command, same machine, same browser.
    Returns {stem: why it could not be built}."""
    failed = {}
    for gen in sorted((tree / "skills" / "draw" / "examples").glob("*.py")):
        out = (dest / gen.stem if nested else dest) / (gen.stem + ".drawio.png")
        out.parent.mkdir(parents=True, exist_ok=True)
        try:
            r = subprocess.run([sys.executable, str(tree / "skills" / "draw" / "scripts" / "build.py"), str(gen),
                                "-o", str(out)], capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=900)
            said = (r.stdout + r.stderr).strip().splitlines()
        except subprocess.TimeoutExpired:
            said = ["no result after 900 s"]
        if not out.exists():
            failed[gen.stem] = said[-1][:200] if said else "build.py wrote nothing"
        print("%s %-28s %s" % (who, gen.stem, "FAILED: " + failed[gen.stem] if gen.stem in failed else "built"),
              flush=True)
    return failed


def build_base(ref: str, dest: Path) -> tuple[str, dict[str, str]]:
    """Build every example of commit `ref` with that commit's own scripts into dest/<stem>.drawio.png.
    Returns (short sha, {stem: why it could not be built})."""
    sha = _git("rev-parse", "--verify", ref + "^{commit}")
    tree = Path(tempfile.mkdtemp(prefix="pr-renders-base-"))
    try:
        _git("worktree", "add", "--detach", "--force", str(tree), sha)
        failed = build_examples(tree, dest, "base")
    finally:
        _git("worktree", "remove", "--force", str(tree), check=False)
        shutil.rmtree(tree, ignore_errors=True)
    return sha[:7], failed


def examples_section(head_dir: Path, base_dir: Path | None, work: Path, url, *, head_sha: str, base_label: str,
                     label: str, base_failed: dict[str, str] | None = None) -> tuple[str, dict[str, Path]]:
    """(markdown, {path in the image commit: file}). `url(path)` is called while writing the markdown and may
    return a placeholder: the commit that will hold the files does not exist yet."""
    base_failed = base_failed or {}
    stems = sorted(p.stem for p in EXAMPLES.glob("*.py"))
    files: dict[str, Path] = {}
    rows, changed, same, other = [], [], [], []
    for stem in stems:
        head = head_dir / stem / (stem + ".drawio.png")
        base = base_dir / (stem + ".drawio.png") if base_dir else None
        if not head.exists():
            rows.append((stem, "**描けなかった**（`renders` ジョブのログを確認）"))
            continue
        files["head/%s.drawio.png" % stem] = head
        if base is None:
            other.append((stem, ""))
            rows.append((stem, "比較なし"))
        elif not base.exists():
            why = "比較先で作れなかった" if stem in base_failed else "**新しい例**（比較先に無い）"
            other.append((stem, why))
            rows.append((stem, why))
        else:
            verdict, note = compare(base, head, work / (stem + ".diff.png"))
            if verdict == "same":
                same.append(stem)
                rows.append((stem, "同じ"))
            else:
                files["base/%s.drawio.png" % stem] = base
                if verdict == "changed":
                    files["diff/%s.png" % stem] = work / (stem + ".diff.png")
                changed.append((stem, verdict, note))
                rows.append((stem, "**変更あり**（%s）" % note))
    removed = sorted(p.name[:-len(".drawio.png")] for p in base_dir.glob("*.drawio.png")) if base_dir else []
    removed = [s for s in removed if s not in stems]
    rows += [(s, "**削除された例**") for s in removed]

    md = ["## 図の確認: 同梱の例（CI のレンダリング）", ""]
    md.append("> コミット `%s`（CI ではマージ先に取り込んだ状態）を %s が描いた図です。push のたびに書き換わります（`tools/pr_renders.py`）。画像はクリックで原寸。"
              % (head_sha, label))
    md.append("")
    if base_dir:
        md.append("**%s と比べて、%d 本中 %d 本が変わり、%d 本は 1 画素も変わっていません。**"
                  % (base_label, len(stems), len(changed), len(same))
                  + ("" if len(changed) + len(same) == len(stems) else " 残りは下の表のとおりです。"))
    else:
        md.append("比較先のレンダリングが無いので、この PR の図だけを載せます。")
    md += ["", "| 例 | %s との比較 |" % (base_label if base_dir else "main"), "| --- | --- |"]
    md += ["| `%s` | %s |" % r for r in rows]
    for stem, verdict, note in changed:
        md += ["", "### `%s`: 変更あり（%s）" % (stem, note), ""]
        if verdict == "changed":
            md += ["変わった箇所（赤枠の中だけ色を残しています）:", "", img(url("diff/%s.png" % stem), stem + " の差分"), ""]
        md += ["| %s | この PR |" % base_label, "| --- | --- |",
               "| %s | %s |" % (img(url("base/%s.drawio.png" % stem), stem + "（変更前）", 440),
                               img(url("head/%s.drawio.png" % stem), stem + "（この PR）", 440))]
    for stem, why in other:
        md += ["", "### `%s`%s" % (stem, ": " + why.replace("*", "") if why else ""), "",
               img(url("head/%s.drawio.png" % stem), stem)]
    if same:
        md += ["", "<details><summary>変わっていない図（%d 本）</summary>" % len(same), ""]
        for stem in same:
            md += ["#### `%s`" % stem, "", img(url("head/%s.drawio.png" % stem), stem), ""]
        md.append("</details>")
    return "\n".join(md), files


# ---------------------------------------------------------------- L2 scenarios

def read_run(run: Path) -> list[dict]:
    """One entry per case directory of a tools/run_evals.py run: verdict, tally, the diagram, failing lines.
    Each diagram is judged again with tests/check_case.py, against the assertions as they are now. run.json
    (written by run_evals.py) says which model drew it, from which commit, and why a case left no diagram."""
    known = {e["id"]: e for e in json.loads(EVALS.read_text(encoding="utf-8"))["evals"]}
    meta = {}
    if (run / "run.json").exists():
        meta = json.loads((run / "run.json").read_text(encoding="utf-8")).get("cases", {})
    cases = []
    for d in sorted(p for p in run.iterdir() if p.is_dir() and p.name in known):
        pngs = sorted(d.rglob("*.drawio.png"), key=lambda p: p.stat().st_mtime)
        if pngs:        # judge again: the assertions may have changed since the run, and check.log would be stale
            r = subprocess.run([sys.executable, str(ROOT / "tests" / "check_case.py"), d.name, str(pngs[-1]),
                                "--dir", str(pngs[-1].parent)], capture_output=True, text=True, encoding="utf-8",
                               errors="replace")
            (d / "check.log").write_text(r.stdout + r.stderr, encoding="utf-8")
        none_wanted = known[d.name].get("expect") == "no_diagram" and not pngs and (d / "context.json").exists()
        if none_wanted:  # nothing to draw is the right outcome: the assertions are about the answer alone
            r = subprocess.run([sys.executable, str(ROOT / "tests" / "check_case.py"), d.name, "-",
                                "--context", str(d / "context.json")], capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            (d / "check.log").write_text(r.stdout + r.stderr, encoding="utf-8")
        log =(d / "check.log").read_text(encoding="utf-8", errors="replace") if (d / "check.log").exists() else ""
        tally = re.findall(r"^== (\d+)/(\d+) passed", log, re.M)
        fails = [ln.strip()[4:].strip() for ln in log.splitlines() if ln.strip().startswith("FAIL")]
        m = meta.get(d.name, {})
        if pngs and known[d.name].get("expect") == "no_diagram":
            verdict, fails = "FAIL", ["描かないはずの依頼で図を描いた: %s" % pngs[-1].name]
        elif pngs or none_wanted:
            verdict = "pass" if tally and tally[-1][0] == tally[-1][1] else "FAIL"
        else:
            verdict = m.get("verdict") if m.get("verdict") not in (None, "pass", "FAIL") else "NO DIAGRAM"
        cases.append({"id": d.name, "verdict": verdict, "tally": "%s/%s" % tally[-1] if tally else "",
                      "png": pngs[-1] if pngs else None, "fails": fails, "model": m.get("model", ""),
                      "commit": m.get("commit", ""), "tokens": m.get("output_tokens", {}), "dirty": m.get("dirty", False), "when": m.get("finished", ""),
                      "category": known[d.name].get("category", ""), "query": known[d.name]["query"],
                      "none_wanted": none_wanted})
    return cases


def l2_section(run: Path, url) -> tuple[str, dict[str, Path]]:
    cases = read_run(run)
    known = {e["id"]: e for e in json.loads(EVALS.read_text(encoding="utf-8"))["evals"]}
    missing = [i for i in known if i not in {c["id"] for c in cases}]
    files = {"%s/%s" % (c["id"], c["png"].name): c["png"] for c in cases if c["png"]}
    passed = sum(c["verdict"] == "pass" for c in cases)
    # Who drew: the model that wrote the most output in a case (the skill may fork into its own model),
    # else the model the run was started with.
    for c in cases:
        if c["tokens"]:
            c["model"] = max(c["tokens"], key=c["tokens"].get)
    models = sorted({c["model"] for c in cases if c["model"]})
    m = re.match(r"\d{4}-\d{2}-\d{2}-(.+)$", run.name)
    model = "、".join(models) or (m.group(1) if m else "不明")
    word = {"pass": "合格", "FAIL": "**不合格**", "NO DIAGRAM": "**図なし**", "TIMEOUT": "**時間切れ**",
            "AGENT ERROR": "**エージェントのエラー**"}

    def ran_at(c: dict) -> str:
        if not c["commit"]:
            return "記録なし"
        return "`%s`%s" % (c["commit"][:7], "＋未コミットの変更" if c["dirty"] else "")

    md = ["## 図の確認: シナリオテスト（L2）", ""]
    md.append("> `%s` が、依頼文だけを渡されて SKILL.md の手順で描いた図です（`tools/run_evals.py` の出力 `%s`、%s に掲載）。"
              "判定は `tests/check_case.py` の構造アサーションで、見た目の良し悪しは下の図で判断します。画像はクリックで原寸。"
              % (model, run.name, _now()))
    md += ["", "**シナリオ %d 本のうち %d 本を実行し、%d 本が構造アサーションに合格。**%s"
           % (len(known), len(cases), passed, " 実行していないシナリオが %d 本あります。" % len(missing) if missing else ""), "",
           "| シナリオ | 何を試すか | 判定 | アサーション | 実行時のコミット |", "| --- | --- | --- | --- | --- |"]
    md += ["| `%s` | %s | %s | %s | %s |" % (c["id"], c["category"].replace("|", "/"), word.get(c["verdict"], c["verdict"]),
                                           c["tally"] or "なし", ran_at(c)) for c in cases]
    md += ["| `%s` | %s | **未実行** | なし | なし |" % (i, known[i].get("category", "").replace("|", "/")) for i in missing]
    for c in cases:
        md += ["", "### `%s`: %s%s" % (c["id"], word.get(c["verdict"], c["verdict"]).replace("*", ""),
                                       "（%s）" % c["tally"] if c["tally"] else ""), "",
               "<details><summary>依頼文</summary>", "", "> " + c["query"].replace("\n", "\n> "), "", "</details>", ""]
        if c["fails"]:
            md += ["通らなかったアサーション:", "", "```"] + c["fails"][:12] + ["```", ""]
        md.append(img(url("%s/%s" % (c["id"], c["png"].name)), c["id"]) if c["png"]
                  else "図を描かないのが正しいシナリオです（判定は返答の文面）。" if c["none_wanted"]
                  else "図は残っていません（`agent.log`）。")
    return "\n".join(md), files


def newest_run() -> Path:
    runs = [p for p in (OUT / "l2").glob("*") if p.is_dir()] if (OUT / "l2").is_dir() else []
    if not runs:
        raise SystemExit("no run under tests/out/l2; run tools/run_evals.py first or name the directory")
    return max(runs, key=lambda p: p.stat().st_mtime)


# ---------------------------------------------------------------- main

def publish(section: str, make, ns) -> int:
    """`make(url)` -> (markdown, files). Written once with placeholder links to learn the files, pushed, then
    written again with the commit in the links."""
    md, files = make(lambda path: "IMAGES/" + path)
    if not files:
        print("nothing to show: no renders found", file=sys.stderr)
        return 1
    if ns.dry_run:
        sys.stdout.buffer.write((md + "\n").encode("utf-8"))
        print("-- dry run: %d image(s), %d characters; nothing pushed, the pull request is untouched"
              % (len(files), len(md)), file=sys.stderr)
        return 0
    repo = repo_slug()
    pr = ns.pr or find_pr(repo)
    ref = "%s%d/%s" % (REF_PREFIX, pr, section)
    commit = push_images(files, ref, "renders for #%d (%s)" % (pr, section))
    md = md.replace("IMAGES/", "https://github.com/%s/blob/%s/" % (repo, commit))
    md = re.sub(r'((?:href|src)="https://github\.com/[^"]+?\.png)"', r'\1?raw=true"', md)
    body = replace_section(api("GET", "/repos/%s/pulls/%d" % (repo, pr)).get("body") or "", section, md)
    if len(body) > BODY_LIMIT:
        raise SystemExit("the description would be %d characters (limit %d); shorten the hand-written part"
                         % (len(body), BODY_LIMIT))
    api("PATCH", "/repos/%s/pulls/%d" % (repo, pr), {"body": body})
    print("#%d: section '%s' updated, %d image(s) at %s (%s)" % (pr, section, len(files), ref, commit[:7]))
    return 0


def prune(days: int, dry_run: bool) -> int:
    """Delete the image refs of pull requests that were closed more than `days` ago. Also finds the branches
    that held the images before they moved out of refs/heads."""
    repo = repo_slug()
    now = datetime.datetime.now(datetime.timezone.utc)
    by_pr: dict[int, list[str]] = {}
    for prefix in (REF_PREFIX, LEGACY_PREFIX):
        for line in _git("ls-remote", "origin", prefix + "*").splitlines():
            ref = line.split()[-1]
            m = re.match(r"(\d+)/", ref[len(prefix):])
            if m:
                by_pr.setdefault(int(m.group(1)), []).append(ref)
    gone = 0
    for pr, refs in sorted(by_pr.items()):
        closed = api("GET", "/repos/%s/pulls/%d" % (repo, pr)).get("closed_at")
        if not closed:
            print("#%d: open, kept" % pr)
            continue
        age = (now - datetime.datetime.fromisoformat(closed.replace("Z", "+00:00"))).days
        if age <= days:
            print("#%d: closed %d day(s) ago, kept" % (pr, age))
            continue
        print("#%d: closed %d day(s) ago, %s %s" % (pr, age, "would delete" if dry_run else "deleting", ", ".join(refs)))
        if not dry_run:
            _git("push", "--quiet", "origin", *[":" + r for r in refs])
        gone += len(refs)
    print("%d ref(s) %s, %d pull request(s) looked at" % (gone, "to delete" if dry_run else "deleted", len(by_pr)))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="section", required=True)
    ex = sub.add_parser("examples", help="the shipped examples as rendered under tests/out")
    ex.add_argument("--head", type=Path, default=OUT, help="where <example>/<example>.drawio.png are (default tests/out)")
    ex.add_argument("--build-head", action="store_true",
                    help="build this checkout's examples now instead of reading --head; with --base-ref both sides "
                         "are then drawn by the same command in the same process environment")
    ex.add_argument("--built", type=Path, metavar="DIR", help="show what `build` left there, instead of building or reading --head")
    ex.add_argument("--base-ref", help="build the examples of this commit too and compare (e.g. origin/main)")
    ex.add_argument("--base-dir", type=Path, help="compare with <example>.drawio.png in this directory instead of building")
    ex.add_argument("--base-label", help="what to call the comparison in the text (default: main and the short sha)")
    ex.add_argument("--label", default="この環境", help='who rendered, e.g. "CI（ubuntu-latest / Python 3.13）"')
    ex.add_argument("--head-sha", help="commit the renders were made from (default: HEAD)")
    bd = sub.add_parser("build", help="only draw the examples of this checkout and of --base-ref, for `examples --built`: the "
                                      "drawing runs draw.io's code, so CI does it in a step that has no token")
    bd.add_argument("dir", type=Path)
    bd.add_argument("--base-ref", required=True)
    l2 = sub.add_parser("l2", help="the diagrams of a tools/run_evals.py run")
    l2.add_argument("run", nargs="?", type=Path, help="run directory (default: the newest under tests/out/l2)")
    pn = sub.add_parser("prune", help="delete the image refs of pull requests closed long ago")
    pn.add_argument("--days", type=int, default=90, help="keep the images this many days after the close (default 90)")
    pn.add_argument("--dry-run", action="store_true", help="say what would be deleted; delete nothing")
    for p in (ex, l2):
        p.add_argument("--pr", type=int, help="pull request number (default: the open one of this branch)")
        p.add_argument("--dry-run", action="store_true", help="print the section; push nothing, edit nothing")
    ns = ap.parse_args()

    if ns.section == "prune":
        return prune(ns.days, ns.dry_run)
    if ns.section == "build":
        (ns.dir / "base").mkdir(parents=True)
        sha, failed = build_base(ns.base_ref, ns.dir / "base")
        build_examples(ROOT, ns.dir / "head", "head", nested=True)
        (ns.dir / "base.json").write_text(json.dumps({"sha": sha, "failed": failed}), encoding="utf-8")
        return 0
    if ns.section == "l2":
        run = ns.run or newest_run()
        if not run.is_dir():
            ap.error("%s is not a directory" % run)
        return publish("l2", lambda url: l2_section(run, url), ns)

    with tempfile.TemporaryDirectory(prefix="pr-renders-") as tmp:
        work = Path(tmp)
        base_dir, base_label, failed = ns.base_dir, ns.base_label, {}
        if ns.base_ref:
            base_dir = work / "base"
            base_dir.mkdir()
            sha, failed = build_base(ns.base_ref, base_dir)
            base_label = base_label or "main（`%s`）" % sha
        head_dir = ns.head
        if ns.built:
            base = json.loads((ns.built / "base.json").read_text(encoding="utf-8"))
            base_dir, head_dir, failed = ns.built / "base", ns.built / "head", base["failed"]
            base_label = base_label or "main（`%s`）" % base["sha"]
        elif ns.build_head:
            head_dir = work / "head"
            build_examples(ROOT, head_dir, "head", nested=True)
        head_sha = (ns.head_sha or _git("rev-parse", "HEAD"))[:7]
        return publish("examples", lambda url: examples_section(
            head_dir, base_dir, work, url, head_sha=head_sha, base_label=base_label or "比較先",
            label=ns.label, base_failed=failed), ns)


if __name__ == "__main__":
    sys.exit(main())
