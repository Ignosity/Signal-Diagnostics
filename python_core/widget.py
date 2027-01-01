"""Optional Windows Forms tray and floating readout, owned by the local sidecar."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time


class DesktopWidget:
    """Manage the optional Windows Forms tray and floating overlay process."""
    def __init__(self):
        """Initialize the reentrant lock and empty helper process and directory state."""
        self.lock = threading.RLock()
        self.process = self.directory = None

    def close(self):
        """Stop the helper when present and dispose of its temporary state directory."""
        with self.lock:
            if self.process and self.process.poll() is None:
                (Path(self.directory.name) / "stop").touch()
                try:
                    self.process.wait(2)
                except subprocess.TimeoutExpired:
                    self.process.terminate()
                    self.process.wait(2)
            self.process = None
            if self.directory:
                self.directory.cleanup()
                self.directory = None

    def update(self, data):
        """Start, refresh, or stop the widget for a requested settings snapshot.

        When enabled, atomically publishes display data and waits for the helper to signal startup.
        """
        with self.lock:
            if data.get("enabled") is not True:
                self.close()
                return False
            if os.name != "nt":
                raise ValueError("Requires Windows desktop.")
            if self.process and self.process.poll() is not None:
                self.close()
                raise ValueError("The desktop widget closed. Enable it again in Settings.")
            if self.directory is None:
                self.directory = tempfile.TemporaryDirectory(prefix="signal-widget-")
            root = Path(self.directory.name)
            values = {k:str(data.get(k,""))[:90] for k in ("ping","jitter","loss","health","alert")}
            values["overlay"] = data.get("overlay") is True
            temp = root / "pending"
            temp.write_text(json.dumps(values), encoding="ascii")
            temp.replace(root/"state.json")
            if self.process is None:
                shell = Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
                self.process = subprocess.Popen([str(shell),"-NoProfile","-NonInteractive","-STA","-File",
                    str(Path(__file__).with_name("widget.ps1")),str(root),str(os.getpid())],
                    creationflags=subprocess.CREATE_NO_WINDOW, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                for _ in range(60):
                    if (root/"ready").exists():
                        return True
                    if self.process.poll() is not None:
                        break
                    time.sleep(.1)
                self.close()
                raise ValueError("Windows could not start the tray. Check PowerShell and Windows Forms availability.")
            return True
