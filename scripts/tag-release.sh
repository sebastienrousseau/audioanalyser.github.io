#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0 OR MIT
# Tags a release from main: checks that it may ship, makes the signed
# annotated tag "audioanalyser v<version>" with the release Highlights as
# its body, and pushes it, which starts .github/workflows/release.yml.
#
#   scripts/tag-release.sh HIGHLIGHTS_FILE
#   DRY_RUN=1 scripts/tag-release.sh HIGHLIGHTS_FILE   # checks only
#
# HIGHLIGHTS_FILE holds 2 to 4 lines `* **Headline**: one or two plain
# sentences`. The version comes from setup.cfg.
set -euo pipefail

highlights=${1:?usage: scripts/tag-release.sh HIGHLIGHTS_FILE}
highlights="$(cd "$(dirname "$highlights")" && pwd)/$(basename "$highlights")"
cd "$(dirname "$0")/.."
repo=sebastienrousseau/audioanalyser.github.io
version=$(python3 -c 'import configparser; c = configparser.ConfigParser(); c.read("setup.cfg"); print(c.get("metadata", "version"))')
tag="v${version}"

fail() {
  echo "tag-release: $*" >&2
  exit 1
}

echo "== Preflight for ${tag}"
git fetch --quiet --tags origin main
[ "$(git rev-parse --abbrev-ref HEAD)" = main ] || fail "check out main first"
[ -z "$(git status --porcelain)" ] || fail "the working tree is not clean"
head=$(git rev-parse HEAD)
[ "$head" = "$(git rev-parse origin/main)" ] || fail "main is not at origin/main"
if git rev-parse -q --verify "refs/tags/${tag}" >/dev/null; then
  fail "${tag} already exists"
fi
python3 scripts/release_notes.py check-highlights "$highlights" \
  || fail "fix the highlights in ${highlights}"
alerts=$(gh api "repos/${repo}/dependabot/alerts?state=open" --jq length)
[ "$alerts" -eq 0 ] || fail "${alerts} open Dependabot alert(s)"
issues=$(gh issue list --repo "$repo" --state open --json number --jq length)
[ "$issues" -eq 0 ] || fail "${issues} open issue(s)"
red=$(gh api "repos/${repo}/commits/${head}/check-runs?per_page=100" \
  --jq '[.check_runs[] | select(.conclusion != "success" and .conclusion != "skipped" and .conclusion != "neutral")] | length')
[ "$red" -eq 0 ] || fail "${red} check(s) on ${head:0:7} not green yet"
echo "preflight ok: ${head:0:7}, no open issue or Dependabot alert, checks green"
[ "${DRY_RUN:-0}" = 1 ] && exit 0

echo "== Tag"
message=$(mktemp)
trap 'rm -f "$message"' EXIT
{ printf 'audioanalyser %s\n\n' "$tag"; cat "$highlights"; } >"$message"
git tag -s -F "$message" "$tag" "$head"
if ! python3 scripts/release_notes.py check-tag "$tag" \
  || ! git tag -v "$tag" >/dev/null 2>&1; then
  git tag -d "$tag" >/dev/null
  fail "${tag} failed its checks; deleted the local tag"
fi

echo "== Push"
git push origin "refs/tags/${tag}"
echo "pushed ${tag}; the release runs at https://github.com/${repo}/actions/workflows/release.yml"
