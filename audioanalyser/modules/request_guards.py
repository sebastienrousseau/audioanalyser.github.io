# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Request checks for the dashboard server, as CherryPy tools.

The server listens on 127.0.0.1 only, but a web page in the user's
browser can still reach it: through DNS rebinding (its own domain
resolving to 127.0.0.1) or by posting a form there. `local_host` and
`same_origin` refuse both; CONFIG switches them on, and server_config
applies it to every path.
"""

from urllib.parse import urlsplit

import cherrypy

LOCAL_HOSTS = ("127.0.0.1", "localhost")


def _require_local_host():
    """
    Refuse a request whose Host header does not name this machine. The
    server listens on 127.0.0.1 only, but a page using DNS rebinding
    reaches it under its own domain, which the browser sends as Host.
    """
    host = cherrypy.request.headers.get("Host", "")
    if host.split(":", 1)[0].lower() not in LOCAL_HOSTS:
        raise cherrypy.HTTPError(403, "Host not allowed")


cherrypy.tools.local_host = cherrypy.Tool(
    "on_start_resource", _require_local_host
)


SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def _require_same_origin():
    """
    Refuse a state-changing request sent by a page on another origin. A
    page elsewhere can POST a form to 127.0.0.1 with Host 127.0.0.1, so
    the Host check does not stop it; the browser's Origin header names
    the page that sent it. A request without Origin is not from such a
    page: browsers send Origin on every cross-origin POST.
    """
    if cherrypy.request.method in SAFE_METHODS:
        return
    origin = cherrypy.request.headers.get("Origin")
    if origin is not None and urlsplit(origin).hostname not in LOCAL_HOSTS:
        raise cherrypy.HTTPError(403, "Cross-origin request refused")


cherrypy.tools.same_origin = cherrypy.Tool(
    "on_start_resource", _require_same_origin
)

CONFIG = {"tools.local_host.on": True, "tools.same_origin.on": True}
