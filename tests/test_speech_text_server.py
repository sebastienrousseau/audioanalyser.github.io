# Copyright (C) 2023-2024 Sebastien Rousseau.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or
# implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
"""Tests for audioanalyser.modules.speech_text_server.

The endpoints are ordinary methods - cherrypy's decorators only attach
attributes - so they are called directly rather than over HTTP.
"""

import io
import os
import signal
from unittest.mock import MagicMock, patch

import cherrypy
import pytest

from audioanalyser.modules import speech_text_server as sts


@pytest.fixture
def server():
    return sts.SpeechTextAnalysisServer()


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """A working directory laid out the way the endpoints expect."""
    for relative in (
        "dashboard",
        "resources/input",
        "resources/transcripts",
        "resources/reports",
        "resources/recommendations",
        "resources/translations",
    ):
        (tmp_path / relative).mkdir(parents=True)
    (tmp_path / "dashboard" / "index.html").write_text("<h1>dashboard</h1>")
    monkeypatch.chdir(tmp_path)
    return tmp_path


class TestIndex:
    def test_serves_the_dashboard_file(self, server, workspace):
        handle = server.index()

        try:
            assert handle.read() == "<h1>dashboard</h1>"
        finally:
            handle.close()


class TestSpeechToTextEndpoint:
    def test_reports_completion_and_restores_stdout(self, server, workspace):
        before = sts.sys.stdout

        with patch.object(sts, "transcribe_audio_files") as transcribe:
            result = server.process_all_speech_to_text()

        transcribe.assert_called_once_with()
        assert result["result"] == "Processing completed"
        assert sts.sys.stdout is before

    def test_captures_stdout_as_logs(self, server, workspace):
        with patch.object(
            sts, "transcribe_audio_files", side_effect=lambda: print("working")
        ):
            result = server.process_all_speech_to_text()

        assert "working" in result["logs"]

    def test_returns_500_on_failure(self, server, workspace):
        with patch.object(
            sts, "transcribe_audio_files", side_effect=RuntimeError("boom")
        ):
            result = server.process_all_speech_to_text()

        assert cherrypy.response.status == 500
        assert "error" in result


class TestTextToSpeechEndpoint:
    def test_forwards_every_argument(self, server, workspace):
        with patch.object(sts, "text_to_speech") as tts:
            result = server.text_to_speech(
                "hello", "greeting", "fr-FR", "voice"
            )

        tts.assert_called_once_with("hello", "greeting", "fr-FR", "voice")
        assert result["result"] == "Processing completed"

    def test_applies_the_default_language_and_voice(self, server, workspace):
        with patch.object(sts, "text_to_speech") as tts:
            server.text_to_speech("hello", "greeting")

        tts.assert_called_once_with(
            "hello", "greeting", "en-GB", "en-GB-RyanNeural"
        )

    def test_returns_500_on_failure(self, server, workspace):
        with patch.object(
            sts, "text_to_speech", side_effect=ValueError("bad")
        ):
            result = server.text_to_speech("hello", "greeting")

        assert cherrypy.response.status == 500
        assert "error" in result


class TestRecordAudioEndpoint:
    def test_returns_the_recorded_file_path(self, server, workspace):
        with patch.object(sts, "audio_recorder", return_value="/tmp/a.wav"):
            result = server.record_audio()

        assert result["recorded_file"] == "/tmp/a.wav"
        assert result["result"] == "Recording completed"

    def test_returns_500_when_recording_yields_nothing(
        self, server, workspace
    ):
        with patch.object(sts, "audio_recorder", return_value=None):
            result = server.record_audio()

        assert cherrypy.response.status == 500
        assert result["error"] == "Failed to record audio."

    def test_returns_500_when_the_recorder_raises(self, server, workspace):
        with patch.object(
            sts, "audio_recorder", side_effect=OSError("no device")
        ):
            result = server.record_audio()

        assert cherrypy.response.status == 500
        assert "no device" in result["error"]


class TestListAudioFiles:
    def test_lists_only_wav_files(self, server, workspace):
        inputs = workspace / "resources" / "input"
        (inputs / "one.wav").write_bytes(b"RIFF")
        (inputs / "two.wav").write_bytes(b"RIFF")
        (inputs / "notes.txt").write_text("skip")
        (inputs / "nested").mkdir()

        files = server.list_audio_files()

        assert sorted(f["name"] for f in files) == ["one.wav", "two.wav"]
        assert all(os.path.isabs(f["full_path"]) for f in files)

    def test_returns_500_when_the_folder_is_missing(
        self, server, tmp_path, monkeypatch
    ):
        monkeypatch.chdir(tmp_path)

        result = server.list_audio_files()

        assert cherrypy.response.status == 500
        assert "error" in result


class TestServeAndDownload:
    def test_serve_audio_delegates_to_cherrypy_static(self, server, workspace):
        (workspace / "resources" / "input" / "a.wav").write_bytes(b"RIFF")

        with patch.object(
            cherrypy.lib.static, "serve_file", return_value="served"
        ) as serve:
            assert server.serve_audio("a.wav") == "served"

        assert serve.call_args.kwargs["content_type"] == "audio/wav"

    def test_serve_audio_returns_500_on_failure(self, server, workspace):
        (workspace / "resources" / "input" / "a.wav").write_bytes(b"RIFF")

        with patch.object(
            cherrypy.lib.static, "serve_file", side_effect=OSError("gone")
        ):
            result = server.serve_audio("a.wav")

        assert cherrypy.response.status == 500
        assert "error" in result

    def test_download_audio_sets_the_attachment_header(
        self, server, workspace
    ):
        (workspace / "resources" / "input" / "a.wav").write_bytes(b"RIFF")

        with patch.object(
            cherrypy.lib.static, "serve_file", return_value="served"
        ) as serve:
            assert server.download_audio("a.wav") == "served"

        header = cherrypy.response.headers["Content-Disposition"]
        assert header == 'attachment; filename="a.wav"'
        assert (
            serve.call_args.kwargs["content_type"]
            == "application/octet-stream"
        )

    def test_download_audio_returns_500_on_failure(self, server, workspace):
        (workspace / "resources" / "input" / "a.wav").write_bytes(b"RIFF")

        with patch.object(
            cherrypy.lib.static, "serve_file", side_effect=OSError("gone")
        ):
            result = server.download_audio("a.wav")

        assert cherrypy.response.status == 500
        assert "error" in result


class TestTextAnalysisEndpoint:
    def test_starts_a_worker_thread(self, server, workspace):
        with patch.object(sts.threading, "Thread") as thread:
            result = server.process_text_analysis()

        thread.assert_called_once_with(target=server.run_analysis_thread)
        thread.return_value.start.assert_called_once()
        assert result["result"] == "Text analysis process started"

    def test_returns_500_when_the_thread_cannot_start(self, server, workspace):
        with patch.object(
            sts.threading, "Thread", side_effect=RuntimeError("no threads")
        ):
            result = server.process_text_analysis()

        assert cherrypy.response.status == 500
        assert "error" in result

    def test_worker_writes_completed_on_success(self, server, workspace):
        with patch.object(sts.asyncio, "run") as run:
            server.run_analysis_thread()

        run.assert_called_once()
        assert (workspace / "analysis_status.txt").read_text() == "Completed"

    def test_worker_writes_the_error_on_failure(self, server, workspace):
        with patch.object(
            sts.asyncio, "run", side_effect=RuntimeError("boom")
        ):
            server.run_analysis_thread()

        assert (workspace / "analysis_status.txt").read_text() == "Error: boom"

    def test_status_reports_processing_before_the_file_exists(
        self, server, workspace
    ):
        assert server.get_analysis_status() == {"status": "Processing"}

    def test_status_reports_the_file_contents_once_written(
        self, server, workspace
    ):
        (workspace / "analysis_status.txt").write_text("Completed")

        assert server.get_analysis_status() == {"status": "Completed"}


class TestListingEndpoints:
    @pytest.mark.parametrize(
        ("method", "folder"),
        [
            ("get_transcripts_list", "resources/transcripts"),
            ("get_reports_list", "resources/reports"),
            ("get_summaries_list", "resources/recommendations"),
            ("get_translations_list", "resources/translations"),
        ],
    )
    def test_returns_filename_and_content_for_each_txt_file(
        self, server, workspace, method, folder
    ):
        (workspace / folder / "one.txt").write_text("content one")
        (workspace / folder / "skip.md").write_text("ignored")

        items = getattr(server, method)()

        assert items == [{"filename": "one.txt", "content": "content one"}]

    @pytest.mark.parametrize(
        "method",
        [
            "get_transcripts_list",
            "get_reports_list",
            "get_summaries_list",
            "get_translations_list",
        ],
    )
    def test_returns_an_empty_list_when_the_folder_is_absent(
        self, server, tmp_path, monkeypatch, method
    ):
        monkeypatch.chdir(tmp_path)

        assert getattr(server, method)() == []

    @pytest.mark.parametrize(
        "method",
        [
            "get_transcripts_list",
            "get_reports_list",
            "get_summaries_list",
            "get_translations_list",
        ],
    )
    def test_returns_500_when_a_file_cannot_be_read(
        self, server, workspace, method
    ):
        folder = {
            "get_transcripts_list": "resources/transcripts",
            "get_reports_list": "resources/reports",
            "get_summaries_list": "resources/recommendations",
            "get_translations_list": "resources/translations",
        }[method]
        (workspace / folder / "one.txt").write_text("content")

        with patch("builtins.open", side_effect=IOError("unreadable")):
            result = getattr(server, method)()

        assert cherrypy.response.status == 500
        assert "error" in result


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


class TestRecommendationsEndpoint:
    def test_starts_a_worker_thread(self, server, workspace):
        with patch.object(sts.threading, "Thread") as thread:
            result = server.generate_recommendations()

        thread.assert_called_once_with(
            target=server.run_recommendations_thread
        )
        assert result["result"] == "Process started"

    def test_returns_500_when_the_thread_cannot_start(self, server, workspace):
        with patch.object(
            sts.threading, "Thread", side_effect=RuntimeError("no threads")
        ):
            result = server.generate_recommendations()

        assert cherrypy.response.status == 500
        assert "error" in result

    def test_worker_writes_completed_on_success(self, server, workspace):
        with patch.object(sts.asyncio, "run"):
            server.run_recommendations_thread()

        assert (
            workspace / "recommendations_status.txt"
        ).read_text() == "Completed"

    def test_worker_writes_the_error_on_failure(self, server, workspace):
        with patch.object(
            sts.asyncio, "run", side_effect=RuntimeError("boom")
        ):
            server.run_recommendations_thread()

        status = (workspace / "recommendations_status.txt").read_text()
        assert status == "Error: boom"


class TestTranslationEndpoint:
    def test_starts_a_worker_thread_with_the_country_code(
        self, server, workspace
    ):
        with patch.object(
            cherrypy, "request", MagicMock(json={"countryCode": "fr"})
        ):
            with patch.object(sts.threading, "Thread") as thread:
                result = server.process_all_translations()

        assert thread.call_args.kwargs["args"] == ("fr",)
        assert result["result"] == "Translation process started: fr"

    def test_returns_an_error_when_the_body_is_unusable(
        self, server, workspace
    ):
        broken = MagicMock()
        type(broken).json = property(
            lambda self: (_ for _ in ()).throw(ValueError("no body"))
        )

        with patch.object(cherrypy, "request", broken):
            result = server.process_all_translations()

        assert result[0]["error"]
        assert result[1] == 500

    def test_worker_calls_the_translator(self, server, workspace):
        with patch.object(sts, "azure_translator") as translator:
            server.run_translation_thread("fr")

        translator.assert_called_once_with("fr")

    def test_worker_logs_instead_of_raising(self, server, workspace):
        with patch.object(
            sts, "azure_translator", side_effect=RuntimeError("boom")
        ):
            server.run_translation_thread("fr")  # must not raise


class TestServerLifecycle:
    def test_graceful_shutdown_exits_the_engine(self, capsys):
        with patch.object(cherrypy.engine, "exit") as engine_exit:
            sts.graceful_shutdown(signal.SIGINT, None)

        engine_exit.assert_called_once()
        assert "Shutting down server" in capsys.readouterr().out

    def test_speech_text_server_configures_and_starts_cherrypy(self):
        with patch.object(cherrypy, "quickstart") as quickstart:
            with patch.object(cherrypy.config, "update") as config_update:
                with patch.object(sts.signal, "signal") as sig:
                    sts.speech_text_server()

        config_update.assert_called_once_with({"server.socket_port": 8080})
        sig.assert_called_once_with(signal.SIGINT, sts.graceful_shutdown)

        root, mount, config = quickstart.call_args.args
        assert isinstance(root, sts.SpeechTextAnalysisServer)
        assert mount == "/"
        assert config["/"]["tools.staticdir.index"] == "index.html"
        assert config["/"]["tools.staticdir.dir"].endswith("dashboard")
        assert config["/"]["tools.local_host.on"] is True


class TestAudioPathContainment:
    """serve_audio and download_audio serve only .wav files directly
    inside resources/input: no other directory, no absolute path."""

    @pytest.fixture
    def outside(self, workspace):
        secret = workspace.parent / f"{workspace.name}-secret.txt"
        secret.write_text("outside the input folder")
        yield secret
        secret.unlink()

    @pytest.mark.parametrize("endpoint", ["serve_audio", "download_audio"])
    @pytest.mark.parametrize(
        "name",
        [
            "../../../{secret}",
            "{abs_secret}",
            "../../dashboard/index.html",
            "../input/a.wav/..",
            "",
        ],
    )
    def test_refuses_names_outside_the_input_folder(
        self, server, workspace, outside, endpoint, name
    ):
        (workspace / "resources" / "input" / "a.wav").write_bytes(b"RIFF")
        name = name.format(secret=outside.name, abs_secret=outside)

        with patch.object(
            cherrypy.lib.static, "serve_file", return_value="served"
        ) as serve:
            result = getattr(server, endpoint)(name)

        serve.assert_not_called()
        assert cherrypy.response.status == 404
        assert "error" in result

    @pytest.mark.parametrize("endpoint", ["serve_audio", "download_audio"])
    def test_refuses_a_file_that_is_not_wav(self, server, workspace, endpoint):
        (workspace / "resources" / "input" / "notes.txt").write_text("x")

        with patch.object(
            cherrypy.lib.static, "serve_file", return_value="served"
        ) as serve:
            getattr(server, endpoint)("notes.txt")

        serve.assert_not_called()
        assert cherrypy.response.status == 404

    def test_refuses_a_symlink_leading_out(self, server, workspace, outside):
        link = workspace / "resources" / "input" / "link.wav"
        link.symlink_to(outside)

        with patch.object(
            cherrypy.lib.static, "serve_file", return_value="served"
        ) as serve:
            server.serve_audio("link.wav")

        serve.assert_not_called()
        assert cherrypy.response.status == 404

    def test_serves_the_resolved_path_inside_the_folder(
        self, server, workspace
    ):
        wav = workspace / "resources" / "input" / "a.wav"
        wav.write_bytes(b"RIFF")

        with patch.object(
            cherrypy.lib.static, "serve_file", return_value="served"
        ) as serve:
            assert server.serve_audio("a.wav") == "served"

        assert serve.call_args.args[0] == str(wav.resolve())

    def test_download_header_cannot_be_broken_by_the_name(
        self, server, workspace
    ):
        name = 'a"; x="y.wav'
        (workspace / "resources" / "input" / name).write_bytes(b"RIFF")

        with patch.object(
            cherrypy.lib.static, "serve_file", return_value="served"
        ):
            server.download_audio(name)

        header = cherrypy.response.headers["Content-Disposition"]
        assert header == 'attachment; filename="a__ x__y.wav"'


class TestLocalHostOnly:
    """Every request must name this machine in its Host header. A page
    using DNS rebinding reaches 127.0.0.1 under its own domain, which
    the browser sends as the Host, so such a request is refused."""

    @staticmethod
    def request(path, host, workspace, protocol="HTTP/1.1"):
        app = cherrypy.Application(
            sts.SpeechTextAnalysisServer(),
            "",
            sts.server_config(str(workspace)),
        )
        environ = {
            "REQUEST_METHOD": "GET",
            "PATH_INFO": path,
            "QUERY_STRING": "",
            "SERVER_NAME": "127.0.0.1",
            "SERVER_PORT": "8080",
            "SERVER_PROTOCOL": protocol,
            "wsgi.url_scheme": "http",
            "wsgi.input": io.BytesIO(b""),
            "wsgi.errors": io.StringIO(),
            "wsgi.multithread": False,
            "wsgi.multiprocess": False,
            "wsgi.run_once": False,
            "wsgi.version": (1, 0),
        }
        if host is not None:
            environ["HTTP_HOST"] = host
        status = []
        body = b"".join(app(environ, lambda s, h, e=None: status.append(s)))
        return int(status[0].split()[0]), body

    @pytest.mark.parametrize(
        "host",
        ["127.0.0.1:8080", "localhost:8080", "LOCALHOST:8080", "127.0.0.1"],
    )
    def test_serves_loopback_hosts(self, workspace, host):
        status, body = self.request("/list_audio_files", host, workspace)

        assert status == 200
        assert body == b"[]"

    @pytest.mark.parametrize(
        "host",
        [
            "attacker.example:8080",
            "127.0.0.1.attacker.example:8080",
            "localhost.attacker.example",
            "",
        ],
    )
    @pytest.mark.parametrize(
        "path", ["/list_audio_files", "/serve_audio", "/index.html"]
    )
    def test_refuses_other_hosts(self, workspace, host, path):
        status, _ = self.request(path, host, workspace)

        assert status == 403

    def test_refuses_a_request_without_a_host(self, workspace):
        # HTTP/1.1 requires Host (CherryPy answers 400); HTTP/1.0 does not.
        status, _ = self.request(
            "/list_audio_files", None, workspace, "HTTP/1.0"
        )

        assert status == 403
