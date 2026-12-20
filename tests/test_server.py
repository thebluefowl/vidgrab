"""The HTTP API the UI talks to.

Every failure here should reach the user as one clear sentence with the right
status code, never as a traceback or a dead socket.
"""

import json
import urllib.error
import urllib.request

import pytest

from vidgrab import server, singleton


def _request(url, path, body=None, headers=None):
    full = url + path.lstrip("/")
    if body is None:
        req = urllib.request.Request(full, headers=headers or {})
    else:
        req = urllib.request.Request(
            full, data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", **(headers or {})},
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


def test_no_files_are_served(running_server):
    # The web UI is gone; only the API and the pairing page answer.
    _, url, _ = running_server()
    assert _request(url, "index.html")[0] == 404
    assert _request(url, "../../../etc/passwd")[0] == 404


def test_a_second_engine_is_refused(running_server):
    running_server()
    with pytest.raises(singleton.AlreadyRunning):
        server.start(port=0)


def test_remove_endpoint(running_server):
    _, url, _ = running_server()
    for jid, st in (("a", "error"), ("b", "downloading")):
        j = server.core.Job(id=jid, url="u", opts=server.core.Options())
        j.status = st
        server.MANAGER.jobs[jid] = j
        server.MANAGER.order.append(jid)
    assert _request(url, "api/remove", {"id": "a"})[0] == 200
    assert _request(url, "api/remove", {"id": "b"})[0] == 409
    assert _request(url, "api/remove", {"id": "zz"})[0] == 404
    assert [j["id"] for j in _request(url, "api/jobs")[1]["jobs"]] == ["b"]


def test_retry_replaces_the_failed_job(running_server, monkeypatch):
    monkeypatch.setattr(server.core.Manager, "_run", lambda self, job: None)
    _, url, _ = running_server()
    j = server.core.Job(id="old", url="https://x/y", opts=server.core.Options())
    j.status, j.tries = "error", 2
    server.MANAGER.jobs["old"] = j
    server.MANAGER.order.append("old")
    code, body = _request(url, "api/retry", {"id": "old"})
    assert code == 200
    jobs = _request(url, "api/jobs")[1]["jobs"]
    assert [x["id"] for x in jobs] == [body["id"]] and jobs[0]["tries"] == 3


def test_retry_keeps_the_page_title(running_server, monkeypatch):
    monkeypatch.setattr(server.core.Manager, "_run", lambda self, job: None)
    _, url, _ = running_server()
    _failed_job("old")
    code, body = _request(url, "api/retry", {"id": "old"})
    assert code == 200 and server.MANAGER.get(body["id"]).title == "Old title"


def test_retry_takes_the_current_sign_in(running_server, monkeypatch):
    monkeypatch.setattr(server.core.Manager, "_run", lambda self, job: None)
    _, url, _ = running_server()
    j = server.core.Job(id="old", url="https://x/y", opts=server.core.Options())
    j.status = "error"
    server.MANAGER.jobs["old"] = j
    server.MANAGER.order.append("old")
    code, body = _request(url, "api/retry", {"id": "old", "cookies_from_browser": "chrome"})
    assert code == 200
    assert server.MANAGER.get(body["id"]).opts.cookies_from_browser == "chrome"


def test_open_page_uses_the_named_browser(running_server, monkeypatch):
    opened = []
    monkeypatch.setattr(server, "_launch", lambda argv, fb: opened.append(argv))
    monkeypatch.setattr(server.sys, "platform", "darwin")
    monkeypatch.setattr(server, "_installed", lambda app: app == "Google Chrome")
    _, url, _ = running_server()
    j = server.core.Job(id="f", url="https://x/y", opts=server.core.Options())
    j.status = "error"
    server.MANAGER.jobs["f"] = j
    server.MANAGER.order.append("f")
    assert _request(url, "api/open-page", {"id": "f", "browser": "chrome"})[0] == 200
    assert len(opened) == 1 and opened[0][:3] == ["open", "-a", "Google Chrome"] and opened[0][3].startswith("https://x/y#vidgrab-capture=")
    assert _request(url, "api/open-page", {"id": "nope"})[0] == 404


# ---- trust: Host, Origin, pairing token

EXT = "chrome-extension://abcdefgh"
COOKIE = {"domain": ".example.com", "path": "/", "secure": True, "name": "cf_clearance",
          "value": "SECRET", "httpOnly": True}


def _quiet(monkeypatch):
    # Never reach for the network: the job thread just fails fast.
    monkeypatch.setattr(server.core, "_cached_or_extract", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))


def test_bad_host_is_refused(running_server):
    _, url, _ = running_server()
    code, body = _request(url, "api/jobs", headers={"Host": "evil.example:80"})
    assert code == 403 and "Host" in body["error"]


def test_localhost_host_is_allowed(running_server):
    _, url, _ = running_server()
    port = url.rstrip("/").rsplit(":", 1)[1]
    assert _request(url, "api/jobs", headers={"Host": f"localhost:{port}"})[0] == 200


def test_foreign_origin_post_refused(running_server):
    _, url, _ = running_server()
    code, body = _request(url, "api/download", {"urls": []}, {"Origin": "https://evil.example"})
    assert code == 403 and "origin" in body["error"]


def test_own_origin_and_no_origin_post_allowed(running_server):
    _, url, _ = running_server()
    own = url.rstrip("/")
    assert _request(url, "api/download", {"urls": []}, {"Origin": own})[0] == 400
    assert _request(url, "api/download", {"urls": []})[0] == 400


def test_extension_token_refuses_foreign_origin(running_server):
    _, url, _ = running_server()
    for origin in ("https://evil.example", EXT):
        assert _request(url, "api/extension-token", headers={"Origin": origin})[0] == 403
    code, body = _request(url, "api/extension-token")
    assert code == 200 and len(body["token"]) > 20


def test_enqueue_needs_the_right_token(running_server):
    _, url, _ = running_server()
    req = {"url": "https://example.com/v"}
    assert _request(url, "api/enqueue", req, {"Origin": EXT})[0] == 403
    assert _request(url, "api/enqueue", req, {"Origin": EXT, "X-Vidgrab-Token": "nope"})[0] == 403
    assert _request(url, "api/enqueue", req)[0] == 403


def test_enqueue_with_token_writes_private_cookies_and_cleans_up(running_server, tmp_path, monkeypatch):
    import os, stat

    _quiet(monkeypatch)
    _, url, _ = running_server()
    token = _request(url, "api/extension-token")[1]["token"]
    code, body = _request(
        url, "api/enqueue",
        {"url": "https://example.com/v", "referer": "https://example.com/", "user_agent": "UA/1",
         "cookies": [COOKIE]},
        {"Origin": EXT, "X-Vidgrab-Token": token},
    )
    assert code == 200
    job = server.MANAGER.get(body["id"])
    path = job.opts.cookie_file
    assert path.startswith(str(tmp_path)) and job.opts.user_agent == "UA/1"
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    assert "#HttpOnly_.example.com\tTRUE\t/\tTRUE" in open(path).read()
    assert "SECRET" not in json.dumps(_request(url, "api/jobs")[1])
    server.state.save(server.MANAGER)
    assert "SECRET" not in open(tmp_path / "queue.json").read()

    import time
    for _ in range(100):
        if job.status in ("error", "done"):
            break
        time.sleep(0.05)
    assert os.path.exists(path)  # kept so retry keeps working
    os.utime(path, (1, 1))  # past the grace period that protects a file mid-enqueue
    assert _request(url, "api/remove", {"id": body["id"]})[0] == 200
    assert not os.path.exists(path)


def test_sweep_spares_a_cookie_file_whose_job_is_not_made_yet(running_server, tmp_path, monkeypatch):
    import os

    _quiet(monkeypatch)
    running_server()
    path = server._write_cookies([COOKIE])
    server._sweep_cookies()
    assert os.path.exists(path)


def test_open_page_falls_back_to_an_installed_browser(running_server, monkeypatch):
    opened = []
    monkeypatch.setattr(server, "_launch", lambda argv, fb: opened.append(argv))
    monkeypatch.setattr(server.sys, "platform", "darwin")
    monkeypatch.setattr(server, "_installed", lambda app: app == "Brave Browser")
    _, url, _ = running_server()
    j = server.core.Job(id="g", url="https://x/z", opts=server.core.Options())
    j.status = "error"
    server.MANAGER.jobs["g"] = j
    server.MANAGER.order.append("g")
    code, body = _request(url, "api/open-page", {"id": "g", "browser": "chrome"})
    assert code == 200 and body["browser"] == "brave"
    assert opened[0][:3] == ["open", "-a", "Brave Browser"] and opened[0][3].startswith("https://x/z#vidgrab-capture=")


# ---- one-click pairing and auto-capture

def _failed_job(jid, url="https://x/y"):
    j = server.core.Job(id=jid, url=url, opts=server.core.Options())
    j.status, j.title, j.tries = "error", "Old title", 2
    server.MANAGER.jobs[jid] = j
    server.MANAGER.order.append(jid)


def test_pair_start_is_own_origin_only(running_server, monkeypatch):
    monkeypatch.setattr(server, "_open_page", lambda u, b: "brave")
    _, url, _ = running_server()
    assert _request(url, "api/pair-start", {}, {"Origin": EXT})[0] == 403
    assert _request(url, "api/pair-start", {}, {"Origin": "https://evil.example"})[0] == 403
    code, body = _request(url, "api/pair-start", {})
    assert code == 200 and body["url"].endswith("/pair?code=" + body["code"]) and body["browser"] == "brave"


def test_pair_claim_once_only_from_the_extension(running_server, monkeypatch):
    monkeypatch.setattr(server, "_open_page", lambda u, b: "")
    _, url, _ = running_server()
    code = _request(url, "api/pair-start", {})[1]["code"]
    for origin in ("https://evil.example", None):
        h = {"Origin": origin} if origin else {}
        assert _request(url, "api/pair-claim", {"code": code}, h)[0] == 403
    code2, body = _request(url, "api/pair-claim", {"code": code}, {"Origin": EXT})
    assert code2 == 200 and body["token"] == _request(url, "api/extension-token")[1]["token"]
    assert _request(url, "api/pair-claim", {"code": code}, {"Origin": EXT})[0] == 403  # single use
    assert _request(url, "api/pair-claim", {"code": "nope"}, {"Origin": EXT})[0] == 403


def test_pair_code_expires(running_server, monkeypatch):
    monkeypatch.setattr(server, "_open_page", lambda u, b: "")
    _, url, _ = running_server()
    code = _request(url, "api/pair-start", {})[1]["code"]
    server.PAIRS[code] = 0.0
    assert _request(url, "api/pair-claim", {"code": code}, {"Origin": EXT})[0] == 403


def test_pair_page_has_no_token(running_server):
    _, url, _ = running_server()
    token = _request(url, "api/extension-token")[1]["token"]
    with urllib.request.urlopen(url + "pair?code=x") as r:
        html = r.read().decode()
    assert "Connecting vidgrab" in html and token not in html


def test_open_page_returns_a_ticket_and_adds_the_fragment(running_server, monkeypatch):
    opened = []
    monkeypatch.setattr(server, "_open_page", lambda u, b: opened.append(u) or "brave")
    _, url, _ = running_server()
    _failed_job("p1", "https://x/y")
    _failed_job("p2", "https://x/z#t=5")
    t1 = _request(url, "api/open-page", {"id": "p1"})[1]["ticket"]
    t2 = _request(url, "api/open-page", {"id": "p2"})[1]["ticket"]
    assert opened == [f"https://x/y#vidgrab-capture={t1}", f"https://x/z#t=5&vidgrab-capture={t2}"]
    assert server.TICKETS[t1][0] == "p1"


def test_enqueue_with_a_ticket_replaces_the_failed_job(running_server, monkeypatch):
    _quiet(monkeypatch)
    monkeypatch.setattr(server, "_open_page", lambda u, b: "brave")
    _, url, _ = running_server()
    token = _request(url, "api/extension-token")[1]["token"]
    _failed_job("r1")
    ticket = _request(url, "api/open-page", {"id": "r1"})[1]["ticket"]
    h = {"Origin": EXT, "X-Vidgrab-Token": token}
    code, body = _request(url, "api/enqueue", {"url": "https://cdn/v.m3u8", "capture": ticket}, h)
    assert code == 200
    new = server.MANAGER.get(body["id"])
    assert server.MANAGER.get("r1") is None
    assert new.tries == 3 and new.title == "Old title" and new.replaces == "r1"
    # The ticket is spent: a second use is just a normal job.
    _, again = _request(url, "api/enqueue", {"url": "https://cdn/w.m3u8", "capture": ticket}, h)
    assert server.MANAGER.get(again["id"]).tries == 1


def test_enqueue_with_a_bad_ticket_is_a_normal_job(running_server, monkeypatch):
    _quiet(monkeypatch)
    _, url, _ = running_server()
    token = _request(url, "api/extension-token")[1]["token"]
    _failed_job("b1")
    code, body = _request(url, "api/enqueue", {"url": "https://cdn/v.m3u8", "capture": "bogus"},
                          {"Origin": EXT, "X-Vidgrab-Token": token})
    assert code == 200 and server.MANAGER.get("b1") is not None and server.MANAGER.get(body["id"]).tries == 1
