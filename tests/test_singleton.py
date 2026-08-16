"""The one-engine-per-machine lock.

Contention is checked from a separate process rather than a second handle in
this one: on Windows a process can re-lock a region it already holds, so testing
in-process would prove nothing there.
"""

import json
import subprocess
import sys
import textwrap

import pytest

from vidgrab import singleton


def test_acquire_and_release(tmp_path):
    lock = singleton.InstanceLock(str(tmp_path / "instance.lock"))
    assert lock.acquire() is True
    lock.release()
    assert lock.acquire() is True
    lock.release()


def test_write_and_peek(tmp_path):
    lock = singleton.InstanceLock(str(tmp_path / "instance.lock"))
    assert lock.acquire()
    try:
        lock.write(url="http://127.0.0.1:9/", port=9)
        got = lock.peek()
        assert got["url"] == "http://127.0.0.1:9/"
        assert got["port"] == 9
        assert isinstance(got["pid"], int)
    finally:
        lock.release()


def test_peek_never_raises_on_rubbish(tmp_path):
    p = tmp_path / "instance.lock"
    p.write_text("{not json")
    assert singleton.InstanceLock(str(p)).peek() == {}


def test_peek_on_a_missing_file(tmp_path):
    assert singleton.InstanceLock(str(tmp_path / "nope.lock")).peek() == {}


HOLDER = textwrap.dedent(
    """
    import sys, time
    sys.path.insert(0, {repo!r})
    from vidgrab import singleton
    lock = singleton.InstanceLock({path!r})
    assert lock.acquire(), "holder could not take the lock"
    lock.write(url="http://127.0.0.1:1234/")
    print("HELD", flush=True)
    time.sleep(30)
    """
)


@pytest.fixture
def holder(tmp_path):
    """A separate process holding the lock."""
    import os

    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = str(tmp_path / "instance.lock")
    proc = subprocess.Popen(
        [sys.executable, "-c", HOLDER.format(repo=repo, path=path)],
        stdout=subprocess.PIPE, text=True,
    )
    assert proc.stdout.readline().strip() == "HELD"
    yield path, proc
    proc.kill()
    proc.wait(timeout=10)


def test_a_second_process_is_refused(holder):
    path, _ = holder
    assert singleton.InstanceLock(path).acquire() is False


def test_the_holder_can_be_reached_through_the_lock_file(holder):
    path, _ = holder
    assert singleton.InstanceLock(path).peek()["url"] == "http://127.0.0.1:1234/"


def test_a_killed_holder_releases_the_lock(holder):
    """The reason the lock lives on a file descriptor and not in a pid file:
    a crash must not leave a lock nobody can clear."""
    path, proc = holder
    proc.kill()
    proc.wait(timeout=10)
    assert singleton.InstanceLock(path).acquire() is True
