"""Desktop notifications. Best effort — never raises, never blocks."""

from __future__ import annotations

import shutil
import subprocess
import sys


def send(title: str, message: str, sound: str = "") -> bool:
    """`sound` is a macOS system sound name (Glass, Basso, …); empty means silent."""
    try:
        if sys.platform == "darwin":
            # osascript needs the quotes escaped, not the shell.
            body = message.replace('"', '\\"')[:200]
            head = title.replace('"', '\\"')[:80]
            subprocess.Popen(
                ["osascript", "-e",
                 f'display notification "{body}" with title "vidgrab" subtitle "{head}"'
                 + (f' sound name "{sound}"' if sound else "")],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            return True
        if sys.platform.startswith("linux") and shutil.which("notify-send"):
            subprocess.Popen(["notify-send", f"vidgrab — {title}", message[:200]],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        if sys.platform == "win32":
            ps = (
                "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications,"
                " ContentType=WindowsRuntime] > $null;"
                f" Write-Output '{title}: {message[:120]}'"
            )
            subprocess.Popen(["powershell", "-NoProfile", "-Command", ps],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    except Exception:  # noqa: BLE001 - a failed notification must not kill a download
        return False
    return False
