# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Tests for audioanalyser.modules.report_csv, the CSV export of the
text-analysis reports."""

import csv
import io
import json

import cherrypy

from audioanalyser.modules import report_csv

# The shape analyze_text_files.save_results writes: the Azure results
# dumped through their __dict__.
RESULT = {
    "sentiment": {
        "sentiment": "positive",
        "confidence_scores": {
            "positive": 0.912, "neutral": 0.05, "negative": 0.038,
        },
    },
    "entities": {"entities": [
        {"text": "Azure", "category": "Product"},
        {"text": "London", "category": "Location"},
    ]},
    "key_phrases": {"key_phrases": ["speech analysis", "call quality"]},
    "language": {
        "primary_language": {"name": "English", "iso6391_name": "en"},
    },
    "pii": {"entities": [{"text": "Jane", "category": "Person"}]},
}


def write(folder, name, result):
    (folder / name).write_text(json.dumps(result))


def rows(text):
    return list(csv.reader(io.StringIO(text)))


class TestReportsCsv:
    def test_writes_a_header_and_one_row_per_report(self, tmp_path):
        write(tmp_path, "call_analysis.json", RESULT)

        table = rows(report_csv.reports_csv(tmp_path))

        assert table == [
            list(report_csv.COLUMNS),
            ["call", "positive", "0.91", "0.05", "0.04", "English", "en",
             "speech analysis; call quality", "Azure; London", "yes"],
        ]

    def test_orders_reports_by_name_and_skips_other_files(self, tmp_path):
        write(tmp_path, "b_analysis.json", RESULT)
        write(tmp_path, "a_analysis.json", RESULT)
        (tmp_path / "a_analysis.txt").write_text("not a report")
        (tmp_path / "text_analysis.db").write_bytes(b"sqlite")

        table = rows(report_csv.reports_csv(tmp_path))

        assert [row[0] for row in table[1:]] == ["a", "b"]

    def test_leaves_cells_empty_when_a_section_is_missing(self, tmp_path):
        write(tmp_path, "short_analysis.json", {
            "sentiment": None, "entities": None, "key_phrases": None,
            "language": None, "pii": {"entities": []},
        })

        table = rows(report_csv.reports_csv(tmp_path))

        assert table[1] == ["short", "", "", "", "", "", "", "", "", "no"]

    def test_neutralises_cells_a_spreadsheet_would_run(self, tmp_path):
        # Key phrases come from the transcript, so from whoever spoke.
        result = dict(RESULT, key_phrases={"key_phrases": [
            "=HYPERLINK(\"http://x\")", "+1", "-1", "@SUM(A1)",
        ]})
        write(tmp_path, "evil_analysis.json", result)

        table = rows(report_csv.reports_csv(tmp_path))

        assert table[1][7] == "'=HYPERLINK(\"http://x\"); +1; -1; @SUM(A1)"

    def test_skips_a_report_that_is_not_valid_json(self, tmp_path):
        (tmp_path / "broken_analysis.json").write_text("{")
        write(tmp_path, "good_analysis.json", RESULT)

        table = rows(report_csv.reports_csv(tmp_path))

        assert [row[0] for row in table[1:]] == ["good"]

    def test_gives_only_the_header_without_a_folder(self, tmp_path):
        table = rows(report_csv.reports_csv(tmp_path / "absent"))

        assert table == [list(report_csv.COLUMNS)]


class TestReportsCsvEndpoint:
    def test_downloads_the_reports_as_csv(self, server, workspace):
        reports = workspace / "resources" / "reports"
        (reports / "call_analysis.json").write_text(
            '{"sentiment": {"sentiment": "neutral"}}'
        )

        body = server.export_reports_csv()

        assert body.splitlines()[1].startswith("call,neutral,")
        headers = cherrypy.response.headers
        assert headers["Content-Type"] == "text/csv; charset=utf-8"
        assert headers["Content-Disposition"] == (
            'attachment; filename="analysis-reports.csv"'
        )
