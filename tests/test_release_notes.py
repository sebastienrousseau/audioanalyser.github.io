# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Tests for scripts/release_notes.py, the release tag and notes check."""

import hashlib
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "release_notes.py"
spec = importlib.util.spec_from_file_location("release_notes", SCRIPT)
rn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rn)

GOOD = (
    "* **Path traversal fixed**: the endpoints serve only recordings.\n"
    "* **Loopback only**: other Host headers get 403.\n"
)
VERSIONS = {"VERSION": "0.0.10", "setup.cfg": "0.0.10"}


class TestHighlights:
    def test_accepts_two_to_four_bullets(self):
        assert rn.highlight_errors(GOOD) == []
        assert rn.highlight_errors(GOOD * 2) == []

    @pytest.mark.parametrize("count", [1, 5])
    def test_refuses_too_few_or_too_many(self, count):
        bullets = "* **A**: b.\n" * count

        assert rn.highlight_errors(bullets) == [
            f"{count} highlights; the standard wants 2 to 4"
        ]

    @pytest.mark.parametrize(
        "line", ["- **A**: b.", "* A: b.", "* **A** b.", "* **A**:", "text"]
    )
    def test_refuses_a_line_that_is_not_a_bullet(self, line):
        errors = rn.highlight_errors(GOOD + line + "\n")

        assert errors[0] == f"not a highlight bullet: {line!r}"

    def test_refuses_an_em_dash(self):
        errors = rn.highlight_errors(GOOD.replace("only", "\u2014 only"))

        assert errors == ["highlights contain an em dash"]


class TestTag:
    def test_accepts_an_annotated_tag_that_matches(self):
        errors = rn.tag_errors(
            "v0.0.10", "tag", "audioanalyser v0.0.10", VERSIONS
        )

        assert errors == []

    def test_refuses_a_lightweight_tag(self):
        errors = rn.tag_errors(
            "v0.0.10", "commit", "audioanalyser v0.0.10", VERSIONS
        )

        assert errors == ["v0.0.10 is a commit, not an annotated tag"]

    @pytest.mark.parametrize(
        "subject", ["Release v0.0.10", "audioanalyser 0.0.10", "v0.0.10"]
    )
    def test_refuses_another_message(self, subject):
        errors = rn.tag_errors("v0.0.10", "tag", subject, VERSIONS)

        assert errors == [
            f"tag message starts {subject!r}, not 'audioanalyser v0.0.10'"
        ]

    def test_refuses_a_version_file_that_disagrees(self):
        versions = dict(VERSIONS, **{"setup.py": "0.0.9"})

        errors = rn.tag_errors(
            "v0.0.10", "tag", "audioanalyser v0.0.10", versions
        )

        assert errors == ["setup.py says 0.0.9, the tag v0.0.10"]

    def test_reads_every_version_file_of_this_repository(self):
        versions = rn.file_versions()

        assert set(versions) == {
            "VERSION", "setup.cfg", "__init__.py", "pyproject.toml",
            "setup.py",
        }
        assert len(set(versions.values())) == 1


class TestNotes:
    def test_lists_each_pull_request(self):
        prs = [{
            "title": "audioanalyser 0.0.10",
            "author": {"login": "sebastienrousseau"},
            "url": "https://github.com/o/r/pull/84",
        }]

        assert rn.whats_changed(prs) == [
            "* audioanalyser 0.0.10 by @sebastienrousseau in "
            "https://github.com/o/r/pull/84"
        ]

    def test_hashes_each_asset_by_name(self, tmp_path):
        (tmp_path / "b.tar.gz").write_bytes(b"sdist")
        (tmp_path / "a.whl").write_bytes(b"wheel")

        lines = rn.checksums(tmp_path.iterdir())

        assert lines == [
            f"{hashlib.sha256(b'wheel').hexdigest()}  a.whl",
            f"{hashlib.sha256(b'sdist').hexdigest()}  b.tar.gz",
        ]

    def test_puts_the_sections_in_the_standard_order(self):
        notes = rn.compose(
            GOOD, ["* change"], ["abc  a.whl"], "o/r", "v0.0.9", "v0.0.10"
        )

        headings = [line for line in notes.splitlines()
                    if line.startswith(("## ", "**Full"))]
        assert headings == [
            "## Highlights ⭐️",
            "## What's Changed",
            "## Checksums",
            "**Full Changelog**: https://github.com/o/r/compare/"
            "v0.0.9...v0.0.10",
        ]
        assert "```text\nabc  a.whl\n```" in notes
        assert notes.endswith("\n")


class TestMain:
    def test_check_highlights_reads_the_file(self, tmp_path, capsys):
        good = tmp_path / "good.md"
        good.write_text(GOOD)
        bad = tmp_path / "bad.md"
        bad.write_text("* only one\n")

        assert rn.main(["check-highlights", str(good)]) == 0
        assert rn.main(["check-highlights", str(bad)]) == 1
        assert "release: " in capsys.readouterr().err

    def test_refuses_an_unknown_command(self):
        assert rn.main(["publish"]) == 1


@pytest.fixture
def release_repo(tmp_path, monkeypatch):
    """A git repository holding this one's version files at 0.0.10,
    with v0.0.9 tagged on its first commit."""
    for name in ("VERSION", "setup.cfg", "pyproject.toml", "setup.py",
                 "audioanalyser/__init__.py"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / name, tmp_path / name)
    versions = rn.file_versions(tmp_path)
    for name, path in (("VERSION", "VERSION"), ("setup.cfg", "setup.cfg"),
                       ("__init__.py", "audioanalyser/__init__.py"),
                       ("pyproject.toml", "pyproject.toml"),
                       ("setup.py", "setup.py")):
        text = (tmp_path / path).read_text()
        (tmp_path / path).write_text(text.replace(versions[name], "0.0.10"))

    def git(*args):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
             "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args],
            cwd=tmp_path, check=True, capture_output=True,
        )

    git("init", "-q")
    git("add", ".")
    git("commit", "-q", "-m", "release")
    monkeypatch.setattr(rn, "ROOT", tmp_path)
    return tmp_path, git


class TestCommandsOnARepository:
    def test_check_tag_accepts_a_good_annotated_tag(self, release_repo):
        _, git = release_repo
        git("tag", "-a", "v0.0.10", "-m", "audioanalyser v0.0.10\n\n" + GOOD)

        assert rn.main(["check-tag", "v0.0.10"]) == 0

    def test_check_tag_refuses_a_lightweight_tag(self, release_repo, capsys):
        _, git = release_repo
        git("tag", "v0.0.10")

        assert rn.main(["check-tag", "v0.0.10"]) == 1
        assert "not an annotated tag" in capsys.readouterr().err

    def test_notes_uses_the_tag_highlights(self, release_repo, capsys):
        root, git = release_repo
        git("tag", "-a", "v0.0.10", "-m", "audioanalyser v0.0.10\n\n" + GOOD)
        (root / "dist").mkdir()
        (root / "dist" / "a.whl").write_bytes(b"wheel")
        prs = root / "prs.json"
        prs.write_text(json.dumps([{
            "title": "audioanalyser 0.0.10",
            "author": {"login": "sebastienrousseau"},
            "url": "https://github.com/o/r/pull/84",
        }]))

        code = rn.main(["notes", "v0.0.10", "v0.0.9", "o/r",
                        str(root / "dist"), str(prs)])

        notes = capsys.readouterr().out
        assert code == 0
        assert notes.startswith("## Highlights ⭐️\n\n" + GOOD)
        assert "in https://github.com/o/r/pull/84" in notes
        assert hashlib.sha256(b"wheel").hexdigest() + "  a.whl" in notes

    def test_notes_refuses_a_release_without_pull_requests(
        self, release_repo, capsys
    ):
        root, git = release_repo
        git("tag", "-a", "v0.0.10", "-m", "audioanalyser v0.0.10\n\n" + GOOD)
        (root / "dist").mkdir()
        prs = root / "prs.json"
        prs.write_text("[]")

        code = rn.main(["notes", "v0.0.10", "v0.0.9", "o/r",
                        str(root / "dist"), str(prs)])

        assert code == 1
        assert "no pull request merged since v0.0.9" in capsys.readouterr().err
