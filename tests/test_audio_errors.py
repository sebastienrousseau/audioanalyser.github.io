# SPDX-License-Identifier: Apache-2.0 OR MIT
"""serve_audio and download_audio answer an error as JSON, like the
other endpoints, through the whole server."""

import json
from unittest.mock import patch

import cherrypy
import pytest

from tests.http_client import wsgi_request

HOST = {"Host": "127.0.0.1:8080"}


@pytest.mark.parametrize("endpoint", ["serve_audio", "download_audio"])
def test_missing_recording_is_a_json_404(workspace, endpoint):
    status, body = wsgi_request(workspace, f"/{endpoint}/missing.wav",
                                headers=HOST)

    assert status == 404
    assert json.loads(body) == {"error": "No such recording"}


@pytest.mark.parametrize("endpoint", ["serve_audio", "download_audio"])
def test_unreadable_recording_is_a_json_500(workspace, endpoint):
    wav = workspace / "resources" / "input" / "a.wav"
    wav.write_bytes(b"RIFF")
    real_serve_file = cherrypy.lib.static.serve_file

    def serve_file(path, *args, **kwargs):
        # The static-dir tool serves through this too: fail only for the
        # recording.
        if path == str(wav.resolve()):
            raise OSError("gone")
        return real_serve_file(path, *args, **kwargs)

    with patch.object(cherrypy.lib.static, "serve_file", serve_file):
        status, body = wsgi_request(workspace, f"/{endpoint}/a.wav",
                                    headers=HOST)

    assert status == 500
    assert "error" in json.loads(body)
