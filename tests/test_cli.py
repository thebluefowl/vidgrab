"""`vidgrab serve`: the engine without a window or a browser."""

from vidgrab import cli, server


def test_serve_is_headless_and_passes_the_port(monkeypatch):
    seen = {}
    monkeypatch.setattr(server, "serve", lambda *a, **k: seen.update(args=a, kw=k))
    assert cli.main(["serve", "--port", "9123", "--no-resume"]) == 0
    assert seen["args"] == ("127.0.0.1", 9123, False)  # open_browser is off
    assert seen["kw"]["resume"] is False


def test_serve_respects_the_instance_lock(running_server, capsys):
    running_server()  # holds instance.lock
    assert cli.main(["serve", "--port", "0"]) == 0
    assert "already running" in capsys.readouterr().out
