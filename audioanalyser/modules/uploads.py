# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Recordings uploaded from the dashboard (POST /upload_audio).

A recording is kept only under a plain ASCII name ending in .wav, only
if its bytes start as RIFF/WAVE, and never over an existing file. The
size cap is applied by CherryPy (request.body.maxbytes in
speech_text_server.server_config) before the body is read.
"""

import os
import re
import tempfile

MAX_UPLOAD_BYTES = 100 * 1024 * 1024
UPLOAD_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._ -]{0,95}\.wav$")
WAV_MAGIC = re.compile(rb"^RIFF....WAVE", re.DOTALL)


BAD_NAME = (
    "Send one .wav file with a plain name (letters, digits, spaces, "
    "dots, dashes, underscores)"
)


def upload_name(filename):
    """
    The name to save an upload under, or None. Only the last path part
    is kept (browsers may send a full Windows path), it must be a plain
    ASCII name ending in .wav, and the extension is made lower case so
    the recording lists and serves like the others.
    """
    base = re.split(r"[\\/]", filename or "")[-1].strip()
    if base.lower().endswith(".wav"):
        base = base[:-4] + ".wav"
    return base if UPLOAD_NAME.match(base) else None


def save_upload(source, name, folder):
    """
    Copy the upload into `folder` as `name`; returns (HTTP status, JSON
    body). Anything that is not RIFF/WAVE is refused and no file is
    replaced: the bytes go to a temporary file first, which is linked
    to the final name only if that name is free.
    """
    os.makedirs(folder, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=folder, suffix=".part")
    try:
        with os.fdopen(handle, "wb") as out:
            head = source.read(12)
            if not WAV_MAGIC.match(head):
                return 415, {"error": "Not a WAV file"}
            out.write(head)
            while chunk := source.read(1024 * 1024):
                out.write(chunk)
        os.link(temporary, os.path.join(folder, name))
    except FileExistsError:
        return 409, {"error": f"{name} already exists"}
    finally:
        os.unlink(temporary)
    return 201, {"result": "Uploaded", "name": name}
