"""Tests for choosing and launching the installed browser app window."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import network_diagnostic
from python_core import app_window


class AppWindowTests(unittest.TestCase):
    """Check launch arguments and entry points without opening a browser."""

    def test_arguments_use_only_local_url_and_isolated_profile(self):
        """Open the fixed browser path with a loopback URL and a separate profile."""
        with TemporaryDirectory() as folder:
            browser = Path(folder) / "chrome.exe"
            profile = Path(folder) / "profile"
            with patch.object(app_window.os, "name", "nt"), patch.object(
                app_window, "installed_browsers", return_value=[browser]
            ), patch.object(app_window.subprocess, "Popen") as launch:
                self.assertTrue(app_window.open_app_window("http://127.0.0.1:8000/", profile))
                self.assertTrue(profile.is_dir())
                argv = launch.call_args.args[0]
                self.assertEqual(argv[0], str(browser))
                self.assertIn("--app=http://127.0.0.1:8000/", argv)
                self.assertIn("--user-data-dir=" + str(profile), argv)

    def test_missing_browser_falls_back(self):
        """Return False when no supported browser exists so the caller can use its default."""
        with TemporaryDirectory() as folder:
            profile = Path(folder) / "profile"
            with patch.object(app_window.os, "name", "nt"), patch.object(
                app_window, "installed_browsers", return_value=[]
            ):
                self.assertFalse(app_window.open_app_window("http://127.0.0.1:8000/", profile))

    def test_nonlocal_target_is_rejected(self):
        """Reject external addresses before launching or creating a profile."""
        profile = Path.cwd() / "unused-test-profile"
        with patch.object(app_window.os, "name", "nt"), patch.object(
            app_window.subprocess, "Popen"
        ) as launch:
            with self.assertRaises(ValueError):
                app_window.open_app_window("https://example.invalid/", profile)
            launch.assert_not_called()

    def test_entry_points_keep_both_modes(self):
        """Choose app presentation for SignalApp.exe and retain explicit browser mode."""
        with patch.object(network_diagnostic, "desktop", return_value=0) as desktop, patch.object(
            network_diagnostic.sys, "frozen", True, create=True
        ), patch.object(network_diagnostic.sys, "executable", r"C:\Signal\SignalApp.exe"):
            with patch.object(network_diagnostic.sys, "argv", ["SignalApp.exe"]):
                network_diagnostic.main()
            desktop.assert_called_once_with(app_window=True)
            desktop.reset_mock()
            with patch.object(network_diagnostic.sys, "argv", ["SignalApp.exe", "--gui"]):
                network_diagnostic.main()
            desktop.assert_called_once_with()
