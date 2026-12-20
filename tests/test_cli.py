"""`vidgrab serve`: the engine without a window or a browser."""

from vidgrab import cli, server


def test_serve_passes_the_port(monkeypatch):
    seen = {}
    monkeypatch.setattr(server, "serve", lambda *a, **k: seen.update(args=a, kw=k))
    assert cli.main(["serve", "--port", "9123", "--no-resume"]) == 0
    assert seen["args"] == ("127.0.0.1", 9123)
    assert seen["kw"]["resume"] is False


def test_serve_respects_the_instance_lock(running_server, capsys):
    running_server()  # holds instance.lock
    assert cli.main(["serve", "--port", "0"]) == 0
    assert "already running" in capsys.readouterr().out


def test_app_skips_an_old_build_in_applications(tmp_path):
    import plistlib
    for name, ident in (("old.app", "dev.thebluefowl.vidgrab"), ("new.app", "app.vidgrab.mac")):
        (tmp_path / name / "Contents").mkdir(parents=True)
        with open(tmp_path / name / "Contents" / "Info.plist", "wb") as fh:
            plistlib.dump({"CFBundleIdentifier": ident}, fh)
    assert not cli._is_swift_app(str(tmp_path / "old.app"))
    assert cli._is_swift_app(str(tmp_path / "new.app"))
    assert not cli._is_swift_app(str(tmp_path / "missing.app"))
