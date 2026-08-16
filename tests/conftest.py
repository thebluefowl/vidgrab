"""Test isolation.

Everything here writes to a tmp_path. None of it may touch the real queue, the
real settings, or the real engine directory — a test run must never disturb an
installed vidgrab, and must never depend on one either.
"""

import pytest

from vidgrab import core, server, settings, singleton, state


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    """Point every persistent path at tmp_path for the duration of a test."""
    monkeypatch.setattr(state, "STATE_DIR", str(tmp_path))
    monkeypatch.setattr(state, "QUEUE_FILE", str(tmp_path / "queue.json"))
    monkeypatch.setattr(settings, "SETTINGS_FILE", str(tmp_path / "settings.json"))
    monkeypatch.setenv("VIDGRAB_ENGINE_DIR", str(tmp_path / "engine"))
    monkeypatch.setenv("VIDGRAB_STATE_DIR", str(tmp_path))

    # server keeps module-level state, so each test gets a fresh manager, a
    # fresh lock and the default settings.
    monkeypatch.setattr(server, "MANAGER", core.Manager(workers=2))
    monkeypatch.setattr(server, "LOCK", singleton.InstanceLock(str(tmp_path / "instance.lock")))
    monkeypatch.setattr(server, "SETTINGS", dict(settings.DEFAULTS))
    monkeypatch.setattr(server, "NOTIFY", True)

    # Belt and braces. An earlier version of this fixture looked correct but did
    # nothing, because state.save/load bound QUEUE_FILE as a default argument at
    # definition time — so the suite quietly read and wrote the real queue.
    # Assert the isolation actually took rather than trusting it.
    assert str(tmp_path) in state.QUEUE_FILE
    assert str(tmp_path) in settings.SETTINGS_FILE
    import inspect

    for fn in (state.save, state.load, state.restore):
        default = inspect.signature(fn).parameters["path"].default
        assert default is None, (
            f"{fn.__name__} binds a path default at import time, which makes it "
            "unpatchable and lets tests write to the real state directory"
        )
    yield


@pytest.fixture
def running_server():
    """A started server, torn down whatever the test does."""
    started = []

    def start(**kw):
        httpd, url, requeued = server.start(port=0, **kw)
        started.append(httpd)
        return httpd, url, requeued

    yield start
    for httpd in started:
        server.stop(httpd)
