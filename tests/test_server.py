"""The HTTP API the UI talks to.

Every failure here should reach the user as one clear sentence with the right
status code, never as a traceback or a dead socket.
"""

import json
import urllib.error
import urllib.request

import pytest

from vidgrab import server, singleton


def _request(url, path, body=None):
    full = url + path.lstrip("/")
    if body is None:
        req = urllib.request.Request(full)
    else:
        req = urllib.request.Request(
            full, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
        )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_engine_reports_the_toolchain(running_server):
    _, url, _ = running_server()
    code, body = _request(url, "api/engine")
    assert code == 200
    assert body["yt_dlp"]
    assert body["yt_dlp_source"] in ("bundled", "updated", "environment")
    assert "settings" in body and "engine" in body


def test_jobs_starts_empty(running_server):
    _, url, _ = running_server()
    assert _request(url, "api/jobs") == (200, {"jobs": []})


def test_unknown_route_is_json_not_a_traceback(running_server):
    _, url, _ = running_server()
    code, body = _request(url, "api/nope", {})
    assert code == 404 and "error" in body


def test_download_without_a_url(running_server):
    _, url, _ = running_server()
    code, body = _request(url, "api/download", {"urls": []})
    assert code == 400 and "url required" in body["error"]


def test_a_bad_section_is_refused_before_anything_downloads(running_server):
    _, url, _ = running_server()
    code, body = _request(url, "api/probe", {"url": "https://x/y", "section": "banana"})
    assert code == 400 and "START-END" in body["error"]


def test_an_unusable_output_folder_is_refused(running_server, tmp_path):
    _, url, _ = running_server()
    blocked = tmp_path / "afile"
    blocked.write_text("not a directory")
    code, body = _request(
        url, "api/download", {"urls": ["https://x/y"], "out_dir": str(blocked / "sub")}
    )
    assert code == 400 and "folder" in body["error"]


def test_retry_and_open_on_an_unknown_job(running_server):
    _, url, _ = running_server()
    assert _request(url, "api/retry", {"id": "nope"})[0] == 404
    assert _request(url, "api/open", {"id": "nope"})[0] == 404
    assert _request(url, "api/reveal", {"id": "nope"})[0] == 404


def test_settings_round_trip(running_server):
    _, url, _ = running_server()
    code, body = _request(url, "api/settings", {"workers": 5, "theme": "dark"})
    assert code == 200 and body["workers"] == 5 and body["theme"] == "dark"
    assert _request(url, "api/settings")[1]["workers"] == 5
    # And it reached the live manager, not just the file.
    assert server.MANAGER.workers == 5


def test_a_rejected_folder_is_not_persisted(running_server, tmp_path):
    _, url, _ = running_server()
    blocked = tmp_path / "afile"
    blocked.write_text("x")
    code, _ = _request(url, "api/settings", {"out_dir": str(blocked / "sub")})
    assert code == 400
    # The regression: it used to be written before being validated.
    assert _request(url, "api/settings")[1]["out_dir"] == ""


def test_static_serving_refuses_traversal(running_server):
    _, url, _ = running_server()
    assert _request(url, "../../../etc/passwd")[0] == 404


def test_focus_answers_even_without_a_window(running_server):
    _, url, _ = running_server()
    code, body = _request(url, "api/focus", {})
    assert code == 200 and body["focused"] is False


def test_a_second_engine_is_refused(running_server):
    running_server()
    with pytest.raises(singleton.AlreadyRunning):
        server.start(port=0)
