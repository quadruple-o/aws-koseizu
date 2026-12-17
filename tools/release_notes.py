"""Release-note extraction and version consistency check.

    python tools/release_notes.py               # check that plugin.json, marketplace.json
                                                # and the newest CHANGELOG section agree
    python tools/release_notes.py v0.2.0        # also require that version; print its
                                                # CHANGELOG section (the GitHub Release body)

Exit code 1 with a message on stderr when anything disagrees. Used by
.github/workflows/release.yml on a tag push and by tests/test_plugin.py.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / ".claude-plugin" / "plugin.json"
MARKET = ROOT / ".claude-plugin" / "marketplace.json"
CHANGELOG = ROOT / "CHANGELOG.md"

SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(-[0-9A-Za-z.-]+)?$")
HEADING = re.compile(r"^## \[(?P<ver>[^\]]+)\](?: - (?P<date>\d{4}-\d{2}-\d{2}))?\s*$", re.M)


def versions() -> dict[str, str]:
    plugin = json.loads(PLUGIN.read_text(encoding="utf-8"))["version"]
    market = json.loads(MARKET.read_text(encoding="utf-8"))
    entries = [p for p in market.get("plugins", []) if p.get("name") == "aws-koseizu"]
    if len(entries) != 1:
        raise SystemExit("marketplace.json: expected exactly one plugin named aws-koseizu")
    return {"plugin.json": plugin, "marketplace.json": entries[0]["version"]}


def changelog_sections() -> list[tuple[str, str | None, str]]:
    """[(version, date, body)] in file order; 'Unreleased' included."""
    text = CHANGELOG.read_text(encoding="utf-8")
    heads = list(HEADING.finditer(text))
    out = []
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        out.append((m.group("ver"), m.group("date"), text[m.end():end].strip()))
    return out


def check(tag: str | None = None) -> str:
    """Return the release body for the newest released version (or for `tag`)."""
    v = versions()
    if v["plugin.json"] != v["marketplace.json"]:
        raise SystemExit("version mismatch: plugin.json %s vs marketplace.json %s"
                         % (v["plugin.json"], v["marketplace.json"]))
    ver = v["plugin.json"]
    if not SEMVER.match(ver):
        raise SystemExit("plugin.json version %r is not a semantic version" % ver)
    if tag is not None:
        want = tag[1:] if tag.startswith("v") else tag
        if want != ver:
            raise SystemExit("tag %s does not match the manifest version %s" % (tag, ver))
    sections = changelog_sections()
    released = [s for s in sections if s[0].lower() != "unreleased"]
    if not released:
        raise SystemExit("CHANGELOG.md has no released section (## [x.y.z] - YYYY-MM-DD)")
    newest_ver, newest_date, body = released[0]
    if newest_ver != ver:
        raise SystemExit("CHANGELOG.md newest section is %s but the manifests say %s" % (newest_ver, ver))
    if not newest_date:
        raise SystemExit("CHANGELOG.md section %s has no date" % newest_ver)
    if not body:
        raise SystemExit("CHANGELOG.md section %s is empty" % newest_ver)
    return body


def main(argv: list[str]) -> int:
    body = check(argv[0] if argv else None)
    sys.stdout.reconfigure(encoding="utf-8")
    if argv:
        print(body)
    else:
        print("ok: manifests and CHANGELOG agree on %s" % versions()["plugin.json"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
