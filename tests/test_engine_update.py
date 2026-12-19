"""Updating the download engine.

This code downloads a wheel and then runs what is inside it, so the checks that
stop it running the wrong thing are the point of the file. None of these tests
reach the network.
"""

import hashlib
import io
import os
import sys
import zipfile

import pytest

from vidgrab import engine_update as eu


# ---- version comparison
# The real bug: PyPI publishes 2026.7.4 while the package reports 2026.07.04, so
# comparing the strings called every check an update and re-downloaded forever.

@pytest.mark.parametrize(
    "candidate,current,newer",
    [
        ("2026.7.4", "2026.07.04", False),
        ("2026.07.04", "2026.7.4", False),
        ("2026.8.1", "2026.07.04", True),
        ("2026.07.04", "2026.8.1", False),
        ("2026.7.4.1", "2026.7.4", True),
        ("2026.7.4", "", True),
    ],
)
def test_is_newer(candidate, current, newer):
    assert eu.is_newer(candidate, current) is newer


def test_is_newer_survives_an_unorderable_version():
    # Mixed shapes must not raise; falling back to inequality is fine.
    assert eu.is_newer("2026.7.4", "nightly") in (True, False)


# ---- platform placement

def test_engine_dir_honours_the_override(tmp_path, monkeypatch):
    monkeypatch.setenv("VIDGRAB_ENGINE_DIR", str(tmp_path / "elsewhere"))
    assert eu.engine_dir() == str(tmp_path / "elsewhere")


def test_engine_dir_is_platform_appropriate(monkeypatch):
    monkeypatch.delenv("VIDGRAB_ENGINE_DIR", raising=False)
    d = eu.engine_dir()
    assert d.endswith(os.path.join("vidgrab", "engine"))
    if sys.platform == "darwin":
        assert "Application Support" in d
    elif sys.platform == "win32":
        assert "AppData" in d or "LOCALAPPDATA" in os.environ
    else:
        assert ".local" in d or "XDG_DATA_HOME" in os.environ


# ---- the safety checks

class _FakeResponse:
    def __init__(self, blob: bytes) -> None:
        self._blob = blob

    def read(self, n: int = -1) -> bytes:
        return self._blob

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_a_wrong_checksum_is_refused(monkeypatch):
    # No network: the point is the check, not the transport.
    monkeypatch.setattr(eu.urllib.request, "urlopen", lambda *a, **k: _FakeResponse(b"payload"))
    with pytest.raises(RuntimeError, match="checksum"):
        eu._download("https://example.com/x.whl", "00" * 32, 1)


def test_a_matching_checksum_is_accepted(monkeypatch):
    blob = b"payload"
    monkeypatch.setattr(eu.urllib.request, "urlopen", lambda *a, **k: _FakeResponse(blob))
    digest = hashlib.sha256(blob).hexdigest()
    assert eu._download("https://example.com/x.whl", digest, 1) == blob


def test_an_oversized_download_is_refused(monkeypatch):
    huge = b"x" * (eu.MAX_WHEEL_BYTES + 1)
    monkeypatch.setattr(eu.urllib.request, "urlopen", lambda *a, **k: _FakeResponse(huge))
    with pytest.raises(RuntimeError, match="larger"):
        eu._download("https://example.com/x.whl", "00" * 32, 1)


def test_plain_http_is_refused():
    with pytest.raises(RuntimeError, match="plain HTTP"):
        eu._download("http://example.com/x.whl", "00" * 32, 1)


def _wheel(names: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, content in names.items():
            z.writestr(name, content)
    return buf.getvalue()


def test_unpack_refuses_an_escaping_path(tmp_path):
    blob = _wheel({"../escaped.py": "x"})
    with pytest.raises(RuntimeError, match="unsafe path"):
        eu._unpack(blob, str(tmp_path / "out"))
    assert not (tmp_path / "escaped.py").exists()


def test_unpack_refuses_an_absolute_path(tmp_path):
    blob = _wheel({"/etc/passwd": "x"})
    with pytest.raises(RuntimeError, match="unsafe path"):
        eu._unpack(blob, str(tmp_path / "out"))


def test_unpack_writes_a_normal_wheel(tmp_path):
    blob = _wheel({"yt_dlp/__init__.py": "", "yt_dlp/version.py": "__version__ = '9.9.9'"})
    out = tmp_path / "out"
    eu._unpack(blob, str(out))
    assert (out / "yt_dlp" / "version.py").is_file()


def test_installed_version_reads_without_importing(tmp_path, monkeypatch):
    monkeypatch.setenv("VIDGRAB_ENGINE_DIR", str(tmp_path / "engine"))
    pkg = tmp_path / "engine" / "yt_dlp"
    pkg.mkdir(parents=True)
    (pkg / "version.py").write_text("__version__ = '2030.1.1'\n")
    assert eu.installed_version() == "2030.1.1"


def test_installed_version_is_none_when_absent(tmp_path, monkeypatch):
    monkeypatch.setenv("VIDGRAB_ENGINE_DIR", str(tmp_path / "nothing"))
    assert eu.installed_version() is None


def test_ensure_on_path_only_adds_a_real_engine(tmp_path, monkeypatch):
    monkeypatch.setenv("VIDGRAB_ENGINE_DIR", str(tmp_path / "engine"))
    before = list(sys.path)
    eu.ensure_on_path()
    assert sys.path == before, "an empty engine dir must not join sys.path"

    (tmp_path / "engine" / "yt_dlp").mkdir(parents=True)
    try:
        eu.ensure_on_path()
        assert sys.path[0] == str(tmp_path / "engine")
    finally:
        sys.path[:] = before


def test_update_reports_up_to_date_without_writing(tmp_path, monkeypatch):
    monkeypatch.setenv("VIDGRAB_ENGINE_DIR", str(tmp_path / "engine"))
    monkeypatch.setattr(eu, "current_version", lambda: "2026.7.4")
    monkeypatch.setattr(
        eu, "latest_release", lambda timeout=0: ("2026.07.04", "https://x/y.whl", "ab" * 32)
    )
    result = eu.update()
    assert result["updated"] is False
    assert not (tmp_path / "engine").exists(), "nothing should be written"


def test_update_swaps_in_a_verified_wheel(tmp_path, monkeypatch):
    engine = tmp_path / "engine"
    monkeypatch.setenv("VIDGRAB_ENGINE_DIR", str(engine))
    blob = _wheel({"yt_dlp/__init__.py": "", "yt_dlp/version.py": "__version__ = '2030.1.1'"})
    digest = hashlib.sha256(blob).hexdigest()

    monkeypatch.setattr(eu, "current_version", lambda: "2020.1.1")
    monkeypatch.setattr(
        eu, "latest_release", lambda timeout=0: ("2030.1.1", "https://x/y.whl", digest)
    )
    monkeypatch.setattr(eu, "_download", lambda url, sha, t: blob)

    result = eu.update()
    assert result["updated"] is True
    assert eu.installed_version() == "2030.1.1"
    # No staging or rollback directories left behind.
    assert not os.path.exists(str(engine) + ".staging")
    assert not os.path.exists(str(engine) + ".previous")


def test_a_wheel_without_yt_dlp_leaves_the_old_engine_alone(tmp_path, monkeypatch):
    engine = tmp_path / "engine"
    (engine / "yt_dlp").mkdir(parents=True)
    (engine / "yt_dlp" / "version.py").write_text("__version__ = '1.0.0'\n")
    monkeypatch.setenv("VIDGRAB_ENGINE_DIR", str(engine))

    blob = _wheel({"something_else/__init__.py": ""})
    monkeypatch.setattr(eu, "current_version", lambda: "2020.1.1")
    monkeypatch.setattr(
        eu, "latest_release", lambda timeout=0: ("2030.1.1", "https://x/y.whl", "ab" * 32)
    )
    monkeypatch.setattr(eu, "_download", lambda url, sha, t: blob)

    with pytest.raises(RuntimeError, match="missing yt_dlp"):
        eu.update()
    # The working engine survived a bad update.
    assert eu.installed_version() == "1.0.0"


def test_update_also_stages_the_matching_youtube_helper(tmp_path, monkeypatch):
    # yt-dlp refuses any other yt-dlp-ejs minor version and then finds no YouTube formats.
    engine = tmp_path / "engine"
    monkeypatch.setenv("VIDGRAB_ENGINE_DIR", str(engine))
    vendor = "yt_dlp/extractor/youtube/jsc/_builtin/vendor/_info.py"
    ytdlp = _wheel({"yt_dlp/__init__.py": "", "yt_dlp/version.py": "__version__ = '2030.1.1'",
                    vendor: "VERSION = '0.9.0'\n"})
    ejs = _wheel({"yt_dlp_ejs/__init__.py": "version = '0.9.0'"})
    asked = []

    def release(timeout=0, url=eu.PYPI_URL):
        asked.append(url)
        return ("x", "https://x/ejs.whl" if "ejs" in url else "https://x/y.whl", "ab" * 32)

    monkeypatch.setattr(eu, "current_version", lambda: "2020.1.1")
    monkeypatch.setattr(eu, "latest_release", release)
    monkeypatch.setattr(eu, "_download", lambda url, sha, t: ejs if "ejs" in url else ytdlp)

    assert eu.update()["updated"] is True
    assert asked[-1] == "https://pypi.org/pypi/yt-dlp-ejs/0.9.0/json"
    assert (engine / "yt_dlp_ejs" / "__init__.py").is_file()
