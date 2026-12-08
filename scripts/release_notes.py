#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Check a release tag and write its GitHub release notes.

Used by .github/workflows/release.yml when a `v<version>` tag is pushed,
and by scripts/tag-release.sh before it creates one.

    release_notes.py check-highlights FILE
    release_notes.py check-tag TAG
    release_notes.py notes TAG PREVIOUS_TAG REPO DIST_DIR PRS_JSON

The rules come from the release standard: the tag is annotated, its
message starts with `audioanalyser v<version>`, the version files agree
with it, and the notes are Highlights (2 to 4 bullets written by hand in
the tag message), What's Changed, Checksums and the Full Changelog link.
"""

import configparser
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

PROJECT = "audioanalyser"
ROOT = Path(__file__).resolve().parent.parent
HIGHLIGHT = re.compile(r"^\* \*\*[^*]+\*\*: \S.*$")
EM_DASH = "\u2014"


def highlight_errors(text):
    """Problems with a Highlights block: 2 to 4 `* **Headline**: text`
    bullets, nothing else, no em dash."""
    lines = [line for line in text.strip().splitlines() if line.strip()]
    errors = [f"not a highlight bullet: {line!r}"
              for line in lines if not HIGHLIGHT.match(line)]
    if not 2 <= len(lines) <= 4:
        errors.append(f"{len(lines)} highlights; the standard wants 2 to 4")
    if EM_DASH in text:
        errors.append("highlights contain an em dash")
    return errors


def file_versions(root=None):
    """The version each version-bearing file states."""
    root = root or ROOT
    cfg = configparser.ConfigParser()
    cfg.read(root / "setup.cfg")
    init = (root / PROJECT / "__init__.py").read_text()
    pyproject = (root / "pyproject.toml").read_text()
    setup = (root / "setup.py").read_text()
    return {
        "VERSION": (root / "VERSION").read_text().strip(),
        "setup.cfg": cfg.get("metadata", "version"),
        "__init__.py": re.search(r'__version__ = "([^"]+)"', init)[1],
        "pyproject.toml": re.search(r'^version = "([^"]+)"', pyproject,
                                    re.M)[1],
        "setup.py": re.search(r"version='([^']+)'", setup)[1],
    }


def tag_errors(tag, object_type, subject, versions):
    """Problems with a release tag, given what git says about it."""
    errors = []
    if object_type != "tag":
        errors.append(f"{tag} is a {object_type}, not an annotated tag")
    if subject != f"{PROJECT} {tag}":
        errors.append(f"tag message starts {subject!r}, "
                      f"not '{PROJECT} {tag}'")
    for name, version in versions.items():
        if f"v{version}" != tag:
            errors.append(f"{name} says {version}, the tag {tag}")
    return errors


def whats_changed(prs):
    """`* <title> by @<author> in <url>`, one line per pull request."""
    return [f"* {pr['title']} by @{pr['author']['login']} in {pr['url']}"
            for pr in prs]


def checksums(paths):
    """`<sha256>  <file name>` for each release asset."""
    return [f"{hashlib.sha256(Path(p).read_bytes()).hexdigest()}  "
            f"{Path(p).name}" for p in sorted(paths)]


def compose(highlights, changes, sums, repo, previous_tag, tag):
    """The release notes, in the standard's section order."""
    return "\n".join([
        "## Highlights ⭐️", "", highlights.strip(), "",
        "## What's Changed", "", *changes, "",
        "## Checksums", "",
        "SHA-256 of every asset attached to this release:", "",
        "```text", *sums, "```", "",
        f"**Full Changelog**: https://github.com/{repo}/compare/"
        f"{previous_tag}...{tag}",
    ]) + "\n"


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True,
                          capture_output=True, text=True).stdout.strip()


def tag_body(tag):
    return git("for-each-ref", f"refs/tags/{tag}",
               "--format=%(contents:body)")


def fail(errors):
    for error in errors:
        print(f"release: {error}", file=sys.stderr)
    return 1 if errors else 0


def main(argv):
    command, args = argv[0], argv[1:]
    if command == "check-highlights":
        return fail(highlight_errors(Path(args[0]).read_text()))
    if command == "check-tag":
        tag = args[0]
        errors = tag_errors(tag, git("cat-file", "-t", tag),
                            git("for-each-ref", f"refs/tags/{tag}",
                                "--format=%(contents:subject)"),
                            file_versions())
        return fail(errors + highlight_errors(tag_body(tag)))
    if command == "notes":
        tag, previous_tag, repo, dist, prs_json = args
        prs = json.loads(Path(prs_json).read_text())
        if not prs:
            return fail([f"no pull request merged since {previous_tag}"])
        notes = compose(tag_body(tag), whats_changed(prs),
                        checksums(Path(dist).iterdir()), repo,
                        previous_tag, tag)
        if EM_DASH in notes:
            return fail(["release notes contain an em dash"])
        sys.stdout.write(notes)
        return 0
    return fail([f"unknown command {command!r}"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
