# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Tests for audioanalyser.modules.request_guards through the server."""

import pytest

from tests.http_client import wsgi_request


class TestLocalHostOnly:
    """Every request must name this machine in its Host header. A page
    using DNS rebinding reaches 127.0.0.1 under its own domain, which
    the browser sends as the Host, so such a request is refused."""

    @staticmethod
    def request(path, host, workspace, protocol="HTTP/1.1"):
        headers = {} if host is None else {"Host": host}
        status, body = wsgi_request(
            workspace, path, headers=headers, protocol=protocol
        )
        return status, body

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


class TestStateChangesNeedPost:
    """A page elsewhere can make the browser send a GET to 127.0.0.1 (an
    image, a link) with the right Host and no Origin, so an endpoint
    that starts work must refuse GET; a cross-site POST carries Origin
    and meets the same_origin check."""

    @pytest.mark.parametrize(
        "path",
        [
            "/process_all_speech_to_text",
            "/process_text_analysis",
            "/generate_recommendations",
            "/process_all_translations",
            "/record_audio",
            "/text_to_speech",
            "/upload_audio",
        ],
    )
    def test_refuses_a_get(self, workspace, path):
        status, _ = wsgi_request(
            workspace, path, headers={"Host": "127.0.0.1:8080"}
        )

        assert status == 405
