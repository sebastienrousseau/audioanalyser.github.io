# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Requests through the whole dashboard application, tools and config
included, without a socket."""

import io

import cherrypy

from audioanalyser.modules import speech_text_server as sts


def wsgi_request(workspace, path, method="GET", headers=None, body=b"",
                 protocol="HTTP/1.1"):
    """(status, body) of one request through the whole CherryPy
    application, tools and config included."""
    app = cherrypy.Application(
        sts.SpeechTextAnalysisServer(),
        "",
        sts.server_config(str(workspace)),
    )
    environ = {
        "REQUEST_METHOD": method,
        "PATH_INFO": path,
        "QUERY_STRING": "",
        "SERVER_NAME": "127.0.0.1",
        "SERVER_PORT": "8080",
        "SERVER_PROTOCOL": protocol,
        "CONTENT_LENGTH": str(len(body)),
        "wsgi.url_scheme": "http",
        "wsgi.input": io.BytesIO(body),
        "wsgi.errors": io.StringIO(),
        "wsgi.multithread": False,
        "wsgi.multiprocess": False,
        "wsgi.run_once": False,
        "wsgi.version": (1, 0),
    }
    for name, value in (headers or {}).items():
        key = name.upper().replace("-", "_")
        if key != "CONTENT_TYPE":
            key = "HTTP_" + key
        environ[key] = value
    status = []
    out = b"".join(app(environ, lambda s, h, e=None: status.append(s)))
    return int(status[0].split()[0]), out
