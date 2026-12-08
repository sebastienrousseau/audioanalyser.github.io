# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Tests for the recording upload: audioanalyser.modules.uploads and the
/upload_audio endpoint."""

import io
import os
from unittest.mock import MagicMock

import cherrypy
import pytest

from audioanalyser.modules import uploads
from tests.http_client import wsgi_request


WAV = b"RIFF\x24\x00\x00\x00WAVEfmt " + bytes(28)


def multipart(name, data, field="file"):
    """A multipart/form-data body holding one file, and its type."""
    boundary = "xBOUNDARYx"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{field}"; '
        f'filename="{name}"\r\n'
        "Content-Type: audio/wav\r\n\r\n"
    ).encode() + data + f"\r\n--{boundary}--\r\n".encode()
    return body, f"multipart/form-data; boundary={boundary}"


class TestUploadName:
    @pytest.mark.parametrize(
        "name, expected",
        [
            ("call.wav", "call.wav"),
            ("Call 2.WAV", "Call 2.wav"),
            ("C:\\fakepath\\call.wav", "call.wav"),
            ("a/b/call.wav", "call.wav"),
        ],
    )
    def test_keeps_the_base_name(self, name, expected):
        assert uploads.upload_name(name) == expected

    @pytest.mark.parametrize(
        "name",
        [None, "", ".wav", ".hidden.wav", "call.mp3", "call.wav.exe",
         "../x/", "caf\u00e9.wav", "a\"b.wav", "x" * 101 + ".wav"],
    )
    def test_refuses_other_names(self, name):
        assert uploads.upload_name(name) is None


class TestUploadEndpoint:
    @staticmethod
    def part(name, data):
        part = MagicMock()
        part.filename = name
        part.file = io.BytesIO(data)
        return part

    def test_saves_a_wav_in_the_input_folder(self, server, workspace):
        result = server.upload_audio(self.part("call.wav", WAV))

        assert cherrypy.response.status == 201
        assert result == {"result": "Uploaded", "name": "call.wav"}
        saved = workspace / "resources" / "input" / "call.wav"
        assert saved.read_bytes() == WAV
        assert os.listdir(saved.parent) == ["call.wav"]

    def test_refuses_a_bad_name(self, server, workspace):
        result = server.upload_audio(self.part("../call.mp3", WAV))

        assert cherrypy.response.status == 400
        assert "error" in result

    def test_refuses_a_request_without_a_file(self, server, workspace):
        result = server.upload_audio("not a file part")

        assert cherrypy.response.status == 400
        assert "error" in result

    def test_refuses_bytes_that_are_not_wav(self, server, workspace):
        result = server.upload_audio(self.part("call.wav", b"ID3" + WAV))

        assert cherrypy.response.status == 415
        assert "error" in result
        assert os.listdir(workspace / "resources" / "input") == []

    def test_does_not_overwrite_a_recording(self, server, workspace):
        existing = workspace / "resources" / "input" / "call.wav"
        existing.write_bytes(b"original")

        result = server.upload_audio(self.part("call.wav", WAV))

        assert cherrypy.response.status == 409
        assert "error" in result
        assert existing.read_bytes() == b"original"
        assert os.listdir(existing.parent) == ["call.wav"]

    def test_creates_the_input_folder(self, server, workspace):
        (workspace / "resources" / "input").rmdir()

        server.upload_audio(self.part("call.wav", WAV))

        assert cherrypy.response.status == 201


class TestUploadOverHttp:
    """The upload through CherryPy: POST only, a size cap, and no
    cross-origin form posts (a page elsewhere can POST to 127.0.0.1
    with Host 127.0.0.1, so the Host check alone does not stop it)."""

    HOST = {"Host": "127.0.0.1:8080"}

    def post(self, workspace, data=WAV, headers=None):
        body, content_type = multipart("call.wav", data)
        merged = dict(self.HOST, **{"Content-Type": content_type})
        merged.update(headers or {})
        return wsgi_request(
            workspace, "/upload_audio", "POST", merged, body
        )

    @pytest.mark.parametrize(
        "origin", [None, "http://127.0.0.1:8080", "http://localhost:8080"]
    )
    def test_accepts_a_same_origin_post(self, workspace, origin):
        headers = {"Origin": origin} if origin else {}

        status, body = self.post(workspace, headers=headers)

        assert status == 201, body
        assert (workspace / "resources" / "input" / "call.wav").exists()

    @pytest.mark.parametrize(
        "origin",
        ["http://attacker.example", "null",
         "http://127.0.0.1.attacker.example"],
    )
    def test_refuses_a_cross_origin_post(self, workspace, origin):
        status, _ = self.post(workspace, headers={"Origin": origin})

        assert status == 403
        assert not (workspace / "resources" / "input" / "call.wav").exists()

    def test_refuses_a_get(self, workspace):
        status, _ = wsgi_request(workspace, "/upload_audio", headers=self.HOST)

        assert status == 405

    def test_refuses_a_body_over_the_limit(self, workspace, monkeypatch):
        monkeypatch.setattr(uploads, "MAX_UPLOAD_BYTES", 1024)

        status, _ = self.post(workspace, data=WAV + bytes(2048))

        assert status == 413
        assert os.listdir(workspace / "resources" / "input") == []
