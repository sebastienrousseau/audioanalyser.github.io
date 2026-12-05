#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Check the ssg pin in mise.toml.

Fails when the pin is not the latest ssg release, when a workflow installs
another version (SSG_VERSION), or when the site in docs/ was built by
another version (docs/sbom.cdx.json records the generator; skipped when
docs/ has not been built). --offline skips the release lookup.

Usage: python3 scripts/check-ssg-pin.py [--offline]
"""
import json
import os
import re
import sys
import tomllib
import urllib.request
from pathlib import Path

RELEASES = (
    "https://api.github.com/repos/sebastienrousseau/"
    "static-site-generator/releases/latest"
)
WORKFLOW_PIN = re.compile(r'^\s*SSG_VERSION:\s*"([^"]+)"', re.MULTILINE)


def pinned(path="mise.toml"):
    with open(path, "rb") as f:
        return tomllib.load(f)["tools"]["cargo:ssg"]


def workflow_pins(folder=".github/workflows"):
    for wf in sorted(Path(folder).glob("*.yml")):
        for version in WORKFLOW_PIN.findall(wf.read_text(encoding="utf-8")):
            yield wf.name, version


def built_with(path="docs/sbom.cdx.json"):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        tools = json.load(f)["metadata"]["tools"]
    return next(t["version"] for t in tools if t["name"] == "ssg")


def latest():
    req = urllib.request.Request(RELEASES)
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["tag_name"].removeprefix("v")


def main(argv):
    pin = pinned()
    errors = [
        f"{name} installs ssg {version}, mise.toml pins {pin}"
        for name, version in workflow_pins()
        if version != pin
    ]
    built = built_with()
    if built is not None and built != pin:
        errors.append(f"docs/ was built with ssg {built}, mise.toml pins {pin}")
    if "--offline" not in argv:
        newest = latest()
        if newest != pin:
            errors.append(f"mise.toml pins ssg {pin}; the latest release is {newest}")
    for e in errors:
        print(f"::error::{e}")
    if not errors:
        print(f"ssg {pin}: pinned, latest, installed by every workflow, built docs/")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
