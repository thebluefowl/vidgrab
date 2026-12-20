"""The engine's own logic: the worker gate, option building, and the queue."""

import sys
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


def test_auto_gives_aria2c_only_plain_files(monkeypatch):
    monkeypatch.setattr(core, "have_aria2", lambda: True)
    opts = core.build_opts(core.Options(downloader="auto"))
    assert opts["external_downloader"] == {"http": "aria2c"}


# ---- one page fetch per download

class FakeYDL:
    """Stands in for yt_dlp.YoutubeDL, counting page fetches and downloads."""

    extracted = 0
    downloaded: list = []

    def __init__(self, params):
        self.params = params

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def extract_info(self, url, download=False):
        assert not download
        FakeYDL.extracted += 1
        return {"id": "x", "title": "T", "webpage_url": url,
                "formats": [{"format_id": "18", "ext": "mp4"}]}

    @staticmethod
    def sanitize_info(info, remove_private_keys=False):
        return dict(info)

    def process_ie_result(self, info, download=True):
        FakeYDL.downloaded.append((info["id"], self.params["format"]))


@pytest.fixture
def fake_ydl(monkeypatch, tmp_path):
    FakeYDL.extracted, FakeYDL.downloaded = 0, []
    monkeypatch.setattr(core.yt_dlp, "YoutubeDL", FakeYDL)
    monkeypatch.setattr(core, "_INFO", {})
    return core.Options(out_dir=str(tmp_path), downloader="native")


def _finish(m, job):
    deadline = time.time() + 5
    while job.status not in ("done", "error", "cancelled") and time.time() < deadline:
        time.sleep(0.01)
    assert job.status == "done", job.error


def test_a_download_fetches_the_page_once(fake_ydl):
    m = core.Manager(workers=1)
    _finish(m, m.submit("https://example.com/v", fake_ydl))
    assert FakeYDL.extracted == 1
    # Without ffmpeg (as on CI) the selector falls back to a single file; take whatever it picks.
    assert FakeYDL.downloaded == [("x", core.build_opts(fake_ydl)["format"])]


def test_a_playlist_downloads_every_entry(fake_ydl, monkeypatch):
    # sanitize_info strips "entries", so a playlist must not go through process_ie_result.
    pl = {"_type": "playlist", "id": "p", "webpage_url": "https://example.com/list", "entries": [{"id": "a"}]}
    got = []
    monkeypatch.setattr(FakeYDL, "download", lambda self, urls: got.extend(urls), raising=False)
    core._download_info(pl, fake_ydl)
    assert got == ["https://example.com/list"] and FakeYDL.downloaded == []


def test_save_after_check_link_reuses_the_check(fake_ydl):
    core.probe("https://example.com/v", fake_ydl)
    m = core.Manager(workers=1)
    # Pinning a format from the check's table must still reuse it.
    _finish(m, m.submit("https://example.com/v", core.replace(fake_ydl, fmt="18")))
    assert FakeYDL.extracted == 1
    assert FakeYDL.downloaded == [("x", "18")]


def test_a_stale_check_is_fetched_again(fake_ydl, monkeypatch):
    core.probe("https://example.com/v", fake_ydl)
    monkeypatch.setattr(core, "INFO_TTL", 0.0)
    m = core.Manager(workers=1)
    _finish(m, m.submit("https://example.com/v", fake_ydl))
    assert FakeYDL.extracted == 2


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


def test_a_speed_limit_turns_off_the_throttle_floor():
    # Otherwise a low cap split across parallel pieces reads as site throttling and aborts.
    assert core.build_opts(core.Options())["throttledratelimit"] == 100 << 10
    capped = core.build_opts(core.Options(rate_limit=1 << 20))
    assert capped["ratelimit"] == 1 << 20 and capped["throttledratelimit"] is None


def test_segmented_only_streams_skip_the_throttle_floor():
    assert core._segmented_only({"formats": [{"protocol": "m3u8_native"}]})
    assert not core._segmented_only({"formats": [{"protocol": "m3u8_native"}, {"protocol": "https"}]})
    assert not core._segmented_only({"protocol": "https"})


def test_a_cloudflare_check_retries_as_a_browser(monkeypatch):
    import yt_dlp

    seen = []

    class Blocked(FakeYDL):
        def extract_info(self, url, download=False):
            args = self.params.get("extractor_args", {})
            seen.append(args)
            if "generic" not in args:
                raise yt_dlp.utils.DownloadError(
                    'Got HTTP Error 403 caused by Cloudflare anti-bot challenge; '
                    'try again with --extractor-args "generic:impersonate"')
            return super().extract_info(url, download)

    monkeypatch.setattr(core.yt_dlp, "YoutubeDL", Blocked)
    assert core.extract("https://cf.example/v", core.Options())["id"] == "x"
    assert seen[-1]["generic"] == {"impersonate": [""]} and len(seen) == 2


def test_other_errors_are_not_retried(monkeypatch):
    import yt_dlp

    class Gone(FakeYDL):
        def extract_info(self, url, download=False):
            raise yt_dlp.utils.DownloadError("HTTP Error 404: Not Found")

    monkeypatch.setattr(core.yt_dlp, "YoutubeDL", Gone)
    with pytest.raises(yt_dlp.utils.DownloadError):
        core.extract("https://x.example/v", core.Options())


def _seed(m, jid, status):
    job = core.Job(id=jid, url="u", opts=core.Options())
    job.status = status
    m.jobs[jid] = job
    m.order.append(jid)


def test_remove_drops_one_finished_job_and_refuses_live_or_unknown():
    m = core.Manager(workers=1)
    _seed(m, "a", "error")
    _seed(m, "b", "done")
    _seed(m, "c", "downloading")
    assert m.remove("a") is True
    assert [j["id"] for j in m.list()] == ["b", "c"]
    assert m.remove("c") is False and "c" in m.jobs
    with pytest.raises(KeyError):
        m.remove("nope")


def test_script_extension_is_renamed_by_content_type():
    from vidgrab import core
    info = {"ext": "php", "formats": [{"format_id": "mp4", "ext": "php"}, {"format_id": "x-weird", "ext": "aspx", "vcodec": "none"}]}
    core._fix_script_ext(info)
    assert info["ext"] == "mp4" and info["formats"][0]["ext"] == "mp4" and info["formats"][1]["ext"] == "m4a"


def test_direct_link_gets_page_title_and_short_id():
    from vidgrab import core
    info = {"direct": True, "id": "remote_control.php?file=" + "x" * 300, "title": "remote_control"}
    core._name_direct(info, "Kitchen | Site")
    assert info["title"] == "Kitchen | Site" and len(info["id"]) == 10


@pytest.mark.skipif(sys.platform == "win32", reason="Windows reports no allocated blocks")
def test_largest_recent_counts_written_bytes_not_sparse_size(tmp_path):
    # aria2c writes far into the file first; the apparent size then overstates progress.
    from vidgrab.core import _largest_recent
    f = tmp_path / "x.mp4.part"
    with open(f, "wb") as fh:
        fh.write(b"a" * 4096)
        fh.seek(500 << 20)
        fh.write(b"b")
    assert _largest_recent(str(tmp_path)) < 1 << 20


def test_stop_kills_the_external_downloader_at_once():
    # aria2c reports no progress, so only killing it makes Stop immediate.
    import sys as _sys
    from vidgrab import core
    m = core.Manager.__new__(core.Manager)
    job = core.Job(id="j", url="u", opts=core.Options())
    job.status = "downloading"
    m.jobs, m._changed = {"j": job}, lambda: None
    core._WORKER.job = job
    try:
        p = core._TrackedPopen([_sys.executable, "-c", "import time; time.sleep(30)"])
    finally:
        core._WORKER.job = None
    assert m.cancel("j")
    assert p.wait(timeout=5) != 0


def test_two_streams_named_master_get_different_files():
    from vidgrab import core
    a = {"id": "master", "title": "master", "extractor_key": "Generic"}
    b = dict(a)
    core._name_direct(a, "master", "https://cdn.x/videos/1/master.m3u8?hash=a")
    core._name_direct(b, "master", "https://cdn.x/videos/2/master.m3u8?hash=b")
    assert a["id"] != b["id"]
    c = dict(a, id="master")
    core._name_direct(c, "", "https://cdn.x/videos/1/master.m3u8?hash=other-token")
    assert c["id"] == a["id"], "same video, new token: same file, so a resume still works"


def test_leftovers_finds_pieces_but_not_videos_or_live_files(tmp_path):
    import os as _os, time as _time
    from vidgrab.core import leftovers
    names = ["a.mp4.part", "a.mp4.part-Frag16.part", "a.mp4.part.aria2", "b.f401.mp4", "b.f251-1.webm",
             "x.ytdl", "keep.mp4", "keep [abc].mkv", "live.mp4.part"]
    for n in names:
        (tmp_path / n).write_bytes(b"x")
    old = _time.time() - 3600
    for n in names[:-1]:
        _os.utime(tmp_path / n, (old, old))
    got = sorted(_os.path.basename(p) for p, _ in leftovers(str(tmp_path)))
    assert got == sorted(names[:6])


def test_leftovers_spare_pieces_a_failed_job_can_resume(tmp_path):
    import os as _os, time as _time
    names = ["Show [x1].f401.mp4.part", "Show [x1].f401.mp4.aria2", "Gone [x2].mp4.part"]
    for n in names:
        (tmp_path / n).write_bytes(b"x")
        _os.utime(tmp_path / n, (_time.time() - 3600,) * 2)
    failed = core.Job(id="a", url="u", opts=core.Options(), status="error",
                      filename=str(tmp_path / "Show [x1].f401.mp4"))
    done = core.Job(id="b", url="u", opts=core.Options(), status="done",
                    filename=str(tmp_path / "Gone [x2].mp4"))
    keep = core.resumable([failed, done])
    assert keep == ("Show [x1]",)
    assert [_os.path.basename(p) for p, _ in core.leftovers(str(tmp_path), keep=keep)] == ["Gone [x2].mp4.part"]
