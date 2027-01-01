"""Open the local dashboard in an installed Chromium browser's app window."""

import os
from pathlib import Path
import subprocess
from urllib.parse import urlsplit

BROWSER_PATHS = (
    Path("Google/Chrome/Application/chrome.exe"),
    Path("BraveSoftware/Brave-Browser/Application/brave.exe"),
    Path("Microsoft/Edge/Application/msedge.exe"),
)


def installed_browsers():
    """Yield supported executables from the standard Windows installation folders."""
    roots = dict.fromkeys(
        Path(value) for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")
        if (value := os.environ.get(key)) and Path(value).is_absolute()
    )
    for relative in BROWSER_PATHS:
        for root in roots:
            candidate = root / relative
            if candidate.is_file():
                yield candidate


def open_app_window(url, profile_dir):
    """Open a local app window using its own profile, or report that launch was unavailable."""
    if os.name != "nt":
        return False
    target = urlsplit(url)
    if target.scheme != "http" or target.hostname != "127.0.0.1" or not target.port:
        raise ValueError("App window requires a local dashboard address.")
    try:
        profile_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        return False

    for browser in installed_browsers():
        try:
            subprocess.Popen([
                str(browser),
                "--app=" + url,
                "--user-data-dir=" + str(profile_dir),
                "--window-size=1180,800",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-background-mode",
                "--disable-background-networking",
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError:
            continue
    return False
