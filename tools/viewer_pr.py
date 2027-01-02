"""Open the pull request that moves render.py to the newest draw.io release.

    python tools/viewer_pr.py update moved.json    # update the working tree; say in moved.json what changed
    python tools/viewer_pr.py publish moved.json   # push the branch, open the pull request

.github/workflows/drawio-update.yml runs this once a month, in two steps because the update runs the code of a
draw.io release nobody has looked at yet, in a browser that may read local files: that step has no token. The update itself is tools/pin_viewer.py; nobody
merges the pull request but a person. Nothing happens when render.py already draws with the newest release, or
while an earlier pull request of this script is open: what somebody added to it by hand is never overwritten.

GitHub holds back the CI of a pull request that a workflow opened until somebody presses "Approve workflows to
run". The number that names the .changelog file is known only once the pull request exists, so the branch is
pushed twice. The first commit says [skip ci], so that there is one run to approve and not two; the second push
replaces that commit, because on main the words would skip the CI of the merge.

`publish` needs gh with a token that may push and open pull requests. Exit code 1 if something went wrong.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import changelog  # noqa: E402
import pin_viewer  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BRANCH = "drawio-update"
BOT = ("github-actions[bot]", "41898282+github-actions[bot]@users.noreply.github.com")


def run(*cmd: str) -> str:
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise pin_viewer.Problem("%s failed: %s" % (" ".join(cmd)[:160], (r.stderr or r.stdout).strip()[-600:]))
    return r.stdout.strip()


def code(names) -> str:
    return "、".join("`%s`" % n for n in names)


def notes(before: str, version: str, added: dict[str, str]) -> str:
    """The .changelog file."""
    blocks = [("enhancement", "描画に使う draw.io を %s から %s に上げました。更新したあと最初に図を描くときに、"
                              "新しいファイル（約 9 MB）をダウンロードします。" % (before, version))]
    if added:
        blocks.insert(0, ("feature", "新しい AWS アイコンを %d 個使えるようにしました（%s）。" % (len(added), code(added))))
    return "\n".join("%srelease-note:%s\n%s\n%s\n" % (changelog.FENCE, kind, text, changelog.FENCE) for kind, text in blocks)


def body(before: str, version: str, added: dict[str, str], redrawn: list[str]) -> str:
    look = [*added, *redrawn]
    todo = ["「Approve workflows to run」を押して CI を動かす（ワークフローが作った PR の CI は、押すまで始まらない）",
            "「同梱の例」の図が変わっていないことを見る。変わっていれば、この更新は MAJOR になる"]
    if look:
        todo.append("アイコンを見て、公式のアイコンと比べる: `python skills/draw/scripts/probe.py %s -o probe.png`" % " ".join(look))
    if added:
        todo.append("よく使いそうなアイコンを `skills/draw/reference/icons.md` に足し、`.changelog` の文をサービス名に直す")
    return "\n".join([
        "描画に使う draw.io を %s から %s に上げます（[差分](https://github.com/jgraph/drawio/compare/v%s...v%s)）。"
        % (before, version, before, version), "",
        "- 増えたアイコン: %s" % (code(added) or "なし"),
        "- 絵が変わったアイコン: %s" % (code(redrawn) or "なし"), "",
        "## マージの前に", "", *("- [ ] " + t for t in todo), "",
        "`tools/viewer_pr.py` が作った PR です。見送るときは閉じてください。次の月に、そのときの最新版で作り直します。", ""])


def open_pull_request(before: str, version: str, added: dict[str, str], redrawn: list[str]) -> str:
    title = "描画に使う draw.io を %s に上げる" % version
    commit = ["git", "-c", "user.name=" + BOT[0], "-c", "user.email=" + BOT[1], "commit", "-q"]
    run("git", "switch", "-q", "-C", BRANCH)
    run("git", "add", "--", str(pin_viewer.RENDER_PY), str(pin_viewer.REGISTRY))
    run(*commit, "-m", title, "-m", "[skip ci]")
    run("git", "push", "-q", "--force", "origin", BRANCH)
    url = run("gh", "pr", "create", "--base", "main", "--head", BRANCH, "--title", title,
              "--body", body(before, version, added, redrawn)).splitlines()[-1]
    number = re.search(r"/pull/(\d+)$", url)
    if not number:
        raise pin_viewer.Problem("gh pr create did not answer with a pull request: %r" % url)
    note = changelog.DIR / (number.group(1) + ".txt")
    note.write_text(notes(before, version, added), encoding="utf-8", newline="\n")
    run("git", "add", "--", str(note))
    run(*commit, "--amend", "-m", title)
    run("git", "push", "-q", "--force", "origin", BRANCH)
    return url


def update(moved: Path) -> None:
    before, version = pin_viewer.render.DRAWIO_VERSION, pin_viewer.newest()
    if not re.fullmatch(r"\d+(\.\d+)+", version):
        raise pin_viewer.Problem("draw.io's newest release has a name this script does not expect: %r" % version)
    if not pin_viewer.newer(version, before):
        print("render.py draws with draw.io %s; the newest release is %s" % (before, version))
        return
    added, redrawn = pin_viewer.update(version)
    moved.write_text(json.dumps([before, version, added, redrawn]), encoding="utf-8")
    print("\n%s\n\n%s" % (notes(before, version, added), body(before, version, added, redrawn)))


def publish(moved: Path) -> None:
    if not moved.exists():
        print("nothing to publish")
        return
    change = json.loads(moved.read_text(encoding="utf-8"))
    waiting = [pr for pr in json.loads(run("gh", "pr", "list", "--head", BRANCH, "--state", "open", "--json", "url,isCrossRepository"))
               if not pr["isCrossRepository"]]      # a fork may have a branch of this name too
    if waiting:
        print("::warning::draw.io %s is out, but %s is still open: merge or close it" % (change[1], waiting[0]["url"]))
        return
    print("opened " + open_pull_request(*change))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("step", choices=["update", "publish"])
    ap.add_argument("moved", type=Path, help="the file that hands the change from one step to the other")
    ns = ap.parse_args(argv)
    try:
        {"update": update, "publish": publish}[ns.step](ns.moved)
    except pin_viewer.Problem as e:
        print("::error::" + str(e).replace("%", "%25").replace("\n", "%0A"))
        return 1
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")       # the texts are Japanese, a Windows console is cp932
    sys.exit(main())
