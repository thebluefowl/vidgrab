import hashlib
import io
import os
import zipfile

import pytest

from vidgrab import tools


def _zip(name: str, script: str = "#!/bin/sh\necho ok\n") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(name, script)
    return buf.getvalue()


@pytest.fixture
def fake(monkeypatch, tmp_path):
    """One pinned tool, served from memory instead of the network."""
    blob = _zip("ffmpeg")
    monkeypatch.setenv("VIDGRAB_ENGINE_DIR", str(tmp_path / "engine"))
    monkeypatch.setattr(tools, "TOOLS", {"ffmpeg": ("https://x/ffmpeg.zip", hashlib.sha256(blob).hexdigest(), len(blob), ())})
    monkeypatch.setattr(tools, "supported", lambda: True)
    monkeypatch.setattr(tools.shutil, "which", lambda n: None)
    monkeypatch.setattr(tools.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(blob))
    monkeypatch.setattr(tools, "STATE", {"installing": False, "done": 0, "total": 0, "error": ""})
    return blob


def test_install_puts_a_checked_tool_in_place(fake):
    assert tools.status()["missing"] == ["ffmpeg"]
    tools.install()
    exe = os.path.join(tools.tools_dir(), "ffmpeg")
    assert tools.STATE["error"] == "" and os.access(exe, os.X_OK)
    assert tools.STATE["done"] == tools.STATE["total"] == len(fake)


def test_a_bad_checksum_installs_nothing(fake, monkeypatch):
    monkeypatch.setattr(tools.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(_zip("ffmpeg", "#!/bin/sh\nevil\n")))
    tools.install()
    assert "checksum" in tools.STATE["error"]
    assert not os.path.exists(os.path.join(tools.tools_dir(), "ffmpeg"))


def test_a_tool_that_will_not_run_is_not_installed(fake, monkeypatch):
    blob = _zip("ffmpeg", "#!/bin/sh\nexit 3\n")
    monkeypatch.setattr(tools, "TOOLS", {"ffmpeg": ("https://x/ffmpeg.zip", hashlib.sha256(blob).hexdigest(), len(blob), ())})
    monkeypatch.setattr(tools.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(blob))
    tools.install()
    assert tools.STATE["error"] and not os.path.exists(os.path.join(tools.tools_dir(), "ffmpeg"))


def test_node_counts_as_a_js_runtime(monkeypatch):
    monkeypatch.setattr(tools, "supported", lambda: True)
    monkeypatch.setattr(tools.shutil, "which", lambda n: "/x/node" if n == "node" else None)
    assert "deno" not in tools.missing() and "ffmpeg" in tools.missing()
