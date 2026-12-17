"""CHANGELOG.md is generated at release time from one small file per pull request.

    python tools/changelog.py check --pr 14     # .changelog/14.txt exists and is well-formed (CI runs this)
    python tools/changelog.py check             # every file under .changelog/ is well-formed
    python tools/changelog.py preview           # what the next release's section would say so far
    python tools/changelog.py release 4.1.0     # write that section into CHANGELOG.md, set both manifests

The way terraform-provider-aws does it: nobody edits CHANGELOG.md in a pull request, so two pull requests
never collide there. A pull request adds `.changelog/<its number>.txt`, which holds one or more blocks:

    ```release-note:enhancement
    lint: `tier-detour` も矢印の折れ点を数える。
    ```

The types, in the order their headings appear in a release's section:

    note             a paragraph at the top, no bullet (why this is a MAJOR, how to upgrade)
    breaking-change  互換性のない変更
    feature          追加
    enhancement      変更
    bug              修正
    security         セキュリティ
    none             nothing to tell (CI, tests, repository housekeeping); says so on purpose

The files are kept. A release takes the ones that the previous release's tag does not have, so nothing is
deleted and nothing is listed twice. Exit code 1 with a message on stderr when something is wrong.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / ".changelog"
CHANGELOG = ROOT / "CHANGELOG.md"
MANIFESTS = (ROOT / ".claude-plugin" / "plugin.json", ROOT / ".claude-plugin" / "marketplace.json")
REPO_URL = "https://github.com/quadruple-o/aws-koseizu"

HEADINGS = {                       # type -> heading; this order is the order in the section
    "note": None,
    "breaking-change": "互換性のない変更",
    "feature": "追加",
    "enhancement": "変更",
    "bug": "修正",
    "security": "セキュリティ",
    "none": None,
}
FENCE = "`" * 3
BLOCK = re.compile(r"^%srelease-note:(?P<type>[a-z-]+)[ \t]*\n(?P<body>.*?)^%s[ \t]*$" % (FENCE, FENCE), re.M | re.S)
SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(-[0-9A-Za-z.-]+)?$")


class Problem(Exception):
    pass


def parse(text: str, name: str) -> list[tuple[str, str]]:
    """[(type, body)] of one file. Everything in the file must be inside a block."""
    text = text.replace("\r\n", "\n")
    entries = []
    for m in BLOCK.finditer(text):
        kind, body = m.group("type"), m.group("body").strip()
        if kind not in HEADINGS:
            raise Problem("%s: unknown type release-note:%s (one of: %s)" % (name, kind, ", ".join(HEADINGS)))
        if kind == "none":
            if body:
                raise Problem("%s: a release-note:none block is empty; a change worth describing has a type" % name)
        elif not body:
            raise Problem("%s: the release-note:%s block is empty" % (name, kind))
        entries.append((kind, body))
    rest = BLOCK.sub("", text).strip()
    if rest:
        raise Problem("%s: text outside a %srelease-note:<type> block: %r" % (name, FENCE, rest[:60]))
    if not entries:
        raise Problem("%s: no %srelease-note:<type> block" % (name, FENCE))
    if len(entries) > 1 and any(k == "none" for k, _ in entries):
        raise Problem("%s: release-note:none stands alone" % name)
    return entries


def files() -> dict[int, Path]:
    out = {}
    for p in sorted(DIR.glob("*")) if DIR.is_dir() else []:
        if p.name == "README.md":
            continue
        if not re.fullmatch(r"[1-9]\d*\.txt", p.name):
            raise Problem(".changelog/%s: name the file <pull request number>.txt" % p.name)
        out[int(p.stem)] = p
    return out


def load(numbers=None) -> dict[int, list[tuple[str, str]]]:
    return {n: parse(p.read_text(encoding="utf-8"), ".changelog/" + p.name)
            for n, p in sorted(files().items()) if numbers is None or n in numbers}


def current_version() -> str:
    return json.loads(MANIFESTS[0].read_text(encoding="utf-8"))["version"]


def unreleased() -> set[int]:
    """Pull requests whose file the tag of the current version does not have."""
    tag = "v" + current_version()
    r = subprocess.run(["git", "ls-tree", "-r", "--name-only", tag, "--", ".changelog/"], cwd=ROOT,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise Problem("cannot read tag %s (%s); fetch the tags (`git fetch --tags`)" % (tag, r.stderr.strip()))
    had = {Path(line).name for line in r.stdout.splitlines()}
    return {n for n, p in files().items() if p.name not in had}


def render(entries: dict[int, list[tuple[str, str]]]) -> str:
    """The body of a release's section: the notes as paragraphs, then one bulleted list per heading."""
    parts = []
    for kind, heading in HEADINGS.items():
        items = [(n, body) for n, es in sorted(entries.items()) for k, body in es if k == kind]
        if kind == "none" or not items:
            continue
        if heading is None:
            parts.extend(body for _, body in items)
            continue
        lines = ["### " + heading, ""]
        for n, body in items:
            first, *more = body.split("\n")
            link = "（[#%d](%s/pull/%d)）" % (n, REPO_URL, n)
            lines.append("- " + first + ("" if more else link))
            lines.extend(("  " + line).rstrip() for line in more)
            if more:
                lines[-1] += link
        parts.append("\n".join(lines))
    return "\n\n".join(parts)


def release(version: str, date: str) -> str:
    if not SEMVER.match(version):
        raise Problem("%r is not a semantic version" % version)
    prev = current_version()
    if version == prev:
        raise Problem("the manifests already say %s" % version)
    body = render(load(unreleased()))
    if not body:
        raise Problem("nothing to release: no file under .changelog/ since v%s describes a change" % prev)
    text = CHANGELOG.read_text(encoding="utf-8")
    head = re.search(r"^## \[", text, re.M)
    link = re.search(r"^\[%s\]: " % re.escape(prev), text, re.M)
    if not head or not link:
        raise Problem("CHANGELOG.md: cannot find the newest section or the link line of %s" % prev)
    section = "## [%s] - %s\n\n%s\n\n" % (version, date, body)
    new_link = "[%s]: %s/compare/v%s...v%s\n" % (version, REPO_URL, prev, version)
    text = text[:head.start()] + section + text[head.start():link.start()] + new_link + text[link.start():]
    CHANGELOG.write_text(text, encoding="utf-8", newline="\n")
    for path in MANIFESTS:
        raw = path.read_text(encoding="utf-8")
        new, n = re.subn(r'("version"\s*:\s*")%s(")' % re.escape(prev), r"\g<1>%s\g<2>" % version, raw)
        if n != 1:
            raise Problem("%s: expected exactly one \"version\": \"%s\"" % (path.name, prev))
        path.write_text(new, encoding="utf-8", newline="\n")
    return body


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    ck = sub.add_parser("check", help="the files under .changelog/ are well-formed")
    ck.add_argument("--pr", type=int, help="also require .changelog/<this number>.txt")
    sub.add_parser("preview", help="print the section the next release would get")
    rl = sub.add_parser("release", help="write the section into CHANGELOG.md and set the version in both manifests")
    rl.add_argument("version")
    rl.add_argument("--date", default=datetime.date.today().isoformat(), help="YYYY-MM-DD (default: today)")
    ns = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        if ns.cmd == "check":
            entries = load()
            if ns.pr and ns.pr not in entries:
                raise Problem(
                    "this pull request has no .changelog/%d.txt. Add one holding a %srelease-note:<type> block "
                    "(feature, enhancement, bug, security, breaking-change, note), or release-note:none when "
                    "there is nothing to tell a user. See .changelog/README.md" % (ns.pr, FENCE))
            print("ok: %d file(s) under .changelog/" % len(entries))
        elif ns.cmd == "preview":
            body = render(load(unreleased()))
            print(body or "(no change to describe since v%s)" % current_version())
        else:
            release(ns.version, ns.date)
            print("CHANGELOG.md has a section for %s and both manifests say %s; read it, then commit and tag"
                  % (ns.version, ns.version))
    except Problem as e:
        print("changelog: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
