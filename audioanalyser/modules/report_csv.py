# SPDX-License-Identifier: Apache-2.0 OR MIT
"""The text-analysis reports as one CSV table.

analyze_text_files writes each analysis as `<name>_analysis.json` in the
reports folder: the Azure AI Language results dumped through their
`__dict__`. This module reads those files back and returns one row per
recording, for a spreadsheet.
"""

import csv
import io
import json
from pathlib import Path

COLUMNS = (
    "recording", "sentiment", "positive", "neutral", "negative",
    "language", "language_code", "key_phrases", "entities", "pii",
)
SUFFIX = "_analysis.json"

# A spreadsheet runs a cell that starts with one of these as a formula.
# The key phrases and entities come from the transcript, so from whoever
# spoke, and must not reach a spreadsheet as a formula.
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def _cell(value):
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(FORMULA_START) else text


def _score(scores, name):
    return f"{scores[name]:.2f}" if scores else ""


def _row(name, result):
    sentiment = result.get("sentiment") or {}
    scores = sentiment.get("confidence_scores")
    language = (result.get("language") or {}).get("primary_language") or {}
    phrases = (result.get("key_phrases") or {}).get("key_phrases") or []
    entities = (result.get("entities") or {}).get("entities") or []
    pii = (result.get("pii") or {}).get("entities")
    return [
        name,
        sentiment.get("sentiment"),
        _score(scores, "positive"),
        _score(scores, "neutral"),
        _score(scores, "negative"),
        language.get("name"),
        language.get("iso6391_name"),
        "; ".join(phrases),
        "; ".join(entity["text"] for entity in entities),
        "yes" if pii else "no",
    ]


def _reports(folder):
    """(recording name, result) for each readable report, by name."""
    for path in sorted(Path(folder).glob("*" + SUFFIX)):
        try:
            result = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        yield path.name[: -len(SUFFIX)], result


def reports_csv(folder):
    """The reports in `folder` as CSV text, with a header row."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(COLUMNS)
    for name, result in _reports(folder):
        writer.writerow([_cell(value) for value in _row(name, result)])
    return out.getvalue()
