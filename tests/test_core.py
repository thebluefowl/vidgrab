"""The engine's own logic: the worker gate, option building, and the queue."""

import threading
import time

import pytest

from vidgrab import core, state


# ---- Gate
# A plain Semaphore is fixed at construction, so raising the concurrent-download
# limit from the settings sheet would never reach anything already waiting.

def test_gate_admits_up_to_its_limit():
    gate = core.Gate(2)
    with gate:
        with gate:
            assert gate.limit == 2


def test_gate_blocks_past_its_limit():
    gate = core.Gate(1)
    entered = threading.Event()

    def second():
        with gate:
            entered.set()

    with gate:
        t = threading.Thread(target=second, daemon=True)
        t.start()
        assert not entered.wait(0.3), "the gate let a second holder straight through"
    assert entered.wait(2), "the waiter never got in after the gate was freed"
    t.join(timeout=2)


def test_raising_the_limit_releases_a_waiter():
    """The whole reason Gate exists rather than threading.Semaphore."""
    gate = core.Gate(1)
    entered = threading.Event()

    def second():
        with gate:
            entered.set()

    with gate:
        t = threading.Thread(target=second, daemon=True)
        t.start()
        assert not entered.wait(0.2)
        gate.set_limit(2)
        assert entered.wait(2), "raising the limit did not wake the waiter"
    t.join(timeout=2)


def test_gate_never_goes_below_one():
    gate = core.Gate(4)
    gate.set_limit(0)
    assert gate.limit == 1


def test_manager_exposes_its_worker_count():
    m = core.Manager(workers=3)
    assert m.workers == 3
    m.set_workers(6)
    assert m.workers == 6


# ---- option building

def test_layout_picks_the_template():
    opts = core.build_opts(core.Options(layout="uploader"))
    assert opts["outtmpl"]["default"] == core.LAYOUTS["uploader"]


def test_an_explicit_template_beats_the_layout():
    opts = core.build_opts(core.Options(layout="plex", template="%(id)s.%(ext)s"))
    assert opts["outtmpl"]["default"] == "%(id)s.%(ext)s"


def test_without_ffmpeg_presets_drop_to_a_single_file(monkeypatch):
    # Merging needs ffmpeg; without it the "+" arm of a preset would hand back
    # an audio-only file.
    monkeypatch.setattr(core, "have_ffmpeg", lambda: False)
    opts = core.build_opts(core.Options(fmt="1080p"))
    assert opts["format"] == core.SINGLE_FILE_PRESETS["1080p"]
    assert opts["postprocessors"] == []
    assert "merge_output_format" not in opts


def test_without_ffmpeg_a_raw_selector_is_left_alone(monkeypatch):
    monkeypatch.setattr(core, "have_ffmpeg", lambda: False)
    raw = "248+251"
    assert core.build_opts(core.Options(fmt=raw))["format"] == raw


def test_section_becomes_a_download_range():
    opts = core.build_opts(core.Options(section="1:00-1:20"))
    assert "download_ranges" in opts
    assert opts["force_keyframes_at_cuts"] is True


def test_live_duration_hands_the_transfer_to_ffmpeg():
    opts = core.build_opts(core.Options(live_duration=300))
    assert opts["external_downloader"] == {"default": "ffmpeg"}
    assert opts["external_downloader_args"]["ffmpeg_o"] == ["-t", "300"]


def test_aria2c_drops_yt_dlps_own_chunking():
    opts = core.build_opts(core.Options(downloader="aria2c"))
    assert opts["external_downloader"] == {"default": "aria2c"}
    assert "http_chunk_size" not in opts


# ---- the queue

def test_queue_round_trips():
    m = core.Manager(workers=1)
    job = core.Job(id="h0", url="https://example.com/v", opts=core.Options(fmt="720p"))
    job.status, job.title = "done", "A video"
    m.jobs[job.id] = job
    m.order.append(job.id)

    state.save(m)
    restored = core.Manager(workers=1)
    requeued = state.restore(restored, resume=True)

    assert requeued == 0, "a finished job must come back as history, not a download"
    assert [j["title"] for j in restored.list()] == ["A video"]
    assert restored.list()[0]["format"] == "720p"


def test_restore_can_be_told_not_to_resume():
    m = core.Manager(workers=1)
    job = core.Job(id="h0", url="https://example.com/v", opts=core.Options())
    job.status = "downloading"
    m.jobs[job.id] = job
    m.order.append(job.id)
    state.save(m)

    restored = core.Manager(workers=1)
    assert state.restore(restored, resume=False) == 0
    assert restored.list()[0]["status"] == "downloading"


def test_load_survives_a_corrupt_queue():
    with open(state.QUEUE_FILE, "w") as fh:
        fh.write("{not json")
    assert state.load() == []


def test_clear_finished_keeps_running_jobs():
    m = core.Manager(workers=1)
    for i, status in enumerate(("done", "downloading", "error")):
        job = core.Job(id=f"j{i}", url="u", opts=core.Options())
        job.status = status
        m.jobs[job.id] = job
        m.order.append(job.id)
    assert m.clear_finished() == 2
    assert [j["status"] for j in m.list()] == ["downloading"]
