"""Queue persistence: the job list survives a restart and resumes partials.

yt-dlp already keeps the bytes on disk (`.part`, `.part-FragNNN.part`, `.ytdl`),
so resuming is a matter of remembering which URLs were mid-flight and with what
options, then re-submitting them.
"""

from __future__ import annotations

import json
import os
import secrets
import tempfile
from dataclasses import asdict, fields
from typing import Any

from .core import Job, Manager, Options

STATE_DIR = os.path.expanduser(
    os.environ.get("VIDGRAB_STATE_DIR") or "~/.local/state/vidgrab"
)
QUEUE_FILE = os.path.join(STATE_DIR, "queue.json")

def extension_token() -> str:
    """The pairing secret for the browser extension, created once, kept 0600."""
    path = os.path.join(STATE_DIR, "extension-token")
    os.makedirs(STATE_DIR, exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write(secrets.token_urlsafe(32))
    except FileExistsError:
        pass
    with open(path) as fh:
        return fh.read().strip()


UNFINISHED = ("queued", "probing", "downloading", "processing")


def _options_from_dict(d: dict[str, Any]) -> Options:
    known = {f.name for f in fields(Options)}
    return Options(**{k: v for k, v in d.items() if k in known})


def save(manager: Manager, path: str | None = None) -> None:
    """Atomically write the queue. Never raises — losing state beats crashing."""
    path = path or QUEUE_FILE
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        rows = []
        for job in (manager.jobs[i] for i in list(manager.order)):
            rows.append({
                "url": job.url,
                "title": job.title,
                "thumbnail": job.thumbnail,
                "status": job.status,
                "percent": job.percent,
                "filename": job.filename,
                "error": job.error,
                "started": job.started,
                "finished": job.finished,
                "tries": job.tries,
                "opts": asdict(job.opts),
            })
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
        with os.fdopen(fd, "w") as fh:
            json.dump({"version": 1, "jobs": rows}, fh)
        os.replace(tmp, path)
    except Exception:  # noqa: BLE001
        pass


def load(path: str | None = None) -> list[dict[str, Any]]:
    path = path or QUEUE_FILE
    try:
        with open(path) as fh:
            data = json.load(fh)
        return data.get("jobs") or []
    except (OSError, json.JSONDecodeError):
        return []


def restore(manager: Manager, path: str | None = None, resume: bool = True) -> int:
    """Re-populate `manager` from disk. Returns how many jobs were re-queued.

    Finished, errored and cancelled jobs come back as history only. Anything that
    was mid-flight is re-submitted, which continues from the partial file.
    """
    requeued = 0
    for row in load(path):
        opts = _options_from_dict(row.get("opts") or {})
        if resume and row.get("status") in UNFINISHED:
            manager.submit(row["url"], opts)
            requeued += 1
            continue
        job = Job(id=f"h{len(manager.order)}", url=row.get("url", ""), opts=opts)
        job.title = row.get("title") or job.url
        job.thumbnail = row.get("thumbnail") or ""
        job.status = row.get("status") or "done"
        job.percent = row.get("percent") or 0.0
        job.filename = row.get("filename") or ""
        job.error = row.get("error") or ""
        job.started = row.get("started") or job.started
        job.finished = row.get("finished") or 0.0
        job.tries = row.get("tries") or 1
        with manager._lock:  # noqa: SLF001 - same package, deliberate
            manager.jobs[job.id] = job
            manager.order.append(job.id)
    return requeued
