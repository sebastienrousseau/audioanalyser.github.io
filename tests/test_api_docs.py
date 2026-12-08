# SPDX-License-Identifier: Apache-2.0 OR MIT
"""The HTTP API section of _posts/documentation.md lists every endpoint
the dashboard server exposes, and nothing it does not."""

import re
from pathlib import Path

from audioanalyser.modules import speech_text_server as sts

DOCS = Path(__file__).resolve().parent.parent / "_posts" / "documentation.md"


def exposed():
    return {
        name for name, member in vars(sts.SpeechTextAnalysisServer).items()
        if getattr(member, "exposed", False) and name != "index"
    }


def documented():
    section = DOCS.read_text().split("## HTTP API", 1)[1]
    return set(re.findall(r"^\| `/([a-z_]+)", section, re.M))


def test_every_endpoint_is_documented():
    assert exposed() - documented() == set()


def test_no_documented_endpoint_is_missing_from_the_server():
    assert documented() - exposed() == set()
