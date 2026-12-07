# -*- coding: utf-8 -*-
"""
tests/test_mac_window_and_deno_update.py

Unit tests covering:
1. Deno update check fallback (dl.deno.land + GitHub web redirect) when GitHub API returns 403 rate limit.
2. macOS first-launch windowed maximization (not native full-screen Space) persisted in settings.
3. Bundled FFmpeg minimum version pin (9.1) in build.py and build_mac.py.
"""

import io
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

import build
import build_mac
from core.settings import SettingsManager
from downloader.runtime_manager import ComponentInfo, RuntimeManager
from gui.main_window import MainWindow


def _mock_response(body: str, status: int = 200, url: str = ""):
    resp = MagicMock()
    resp.status = status
    resp.read.return_value = body.encode("utf-8")
    resp.geturl.return_value = url
    resp.__enter__.return_value = resp
    return resp


class TestDenoUpdateFallback(unittest.TestCase):
    """Ensures Deno update detection/install recovers cleanly from GitHub API 403 rate limits."""

    def setUp(self):
        RuntimeManager.invalidate_cache()

    def test_deno_check_falls_back_to_dl_deno_land_on_github_api_403(self):
        rate_limit_err = urllib.error.HTTPError(
            RuntimeManager.DENO_GITHUB_API, 403, "rate limit exceeded", {}, io.BytesIO(b"")
        )

        def fake_urlopen(req, timeout=8):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if url == RuntimeManager.DENO_GITHUB_API:
                raise rate_limit_err
            if url == RuntimeManager.DENO_LATEST_TXT_URL:
                return _mock_response("v2.9.8\n", url=RuntimeManager.DENO_LATEST_TXT_URL)
            raise AssertionError(f"Unexpected URL: {url}")

        deno_cached = ComponentInfo(
            key=RuntimeManager.KEY_DENO,
            display_name="Deno",
            current_version="2.7.5",
            status="Up to date",
        )
        with patch.object(
            RuntimeManager, "get_cached_versions_if_valid", return_value={RuntimeManager.KEY_DENO: deno_cached}
        ), patch("urllib.request.urlopen", side_effect=fake_urlopen):
            info = RuntimeManager.check_component_update(RuntimeManager.KEY_DENO)

        self.assertEqual(info.latest_version, "2.9.8")
        self.assertTrue(info.has_update)
        self.assertEqual(info.status, "Update available")
        self.assertEqual(info.error_message, "")

    def test_deno_check_falls_back_to_github_web_redirect_when_dl_deno_land_fails(self):
        rate_limit_err = urllib.error.HTTPError(
            RuntimeManager.DENO_GITHUB_API, 403, "rate limit exceeded", {}, io.BytesIO(b"")
        )
        dns_err = urllib.error.URLError("temporary DNS failure")

        def fake_urlopen(req, timeout=8):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if url == RuntimeManager.DENO_GITHUB_API:
                raise rate_limit_err
            if url == RuntimeManager.DENO_LATEST_TXT_URL:
                raise dns_err
            if url == RuntimeManager.DENO_GITHUB_LATEST_WEB_URL:
                return _mock_response(
                    "",
                    url="https://github.com/denoland/deno/releases/tag/v2.9.8",
                )
            raise AssertionError(f"Unexpected URL: {url}")

        deno_cached = ComponentInfo(
            key=RuntimeManager.KEY_DENO,
            display_name="Deno",
            current_version="2.9.8",
            status="Up to date",
        )
        with patch.object(
            RuntimeManager, "get_cached_versions_if_valid", return_value={RuntimeManager.KEY_DENO: deno_cached}
        ), patch("urllib.request.urlopen", side_effect=fake_urlopen):
            info = RuntimeManager.check_component_update(RuntimeManager.KEY_DENO)

        self.assertEqual(info.latest_version, "2.9.8")
        self.assertFalse(info.has_update)
        self.assertEqual(info.status, "Up to date")


class TestMacFirstLaunchWindowedMaximize(unittest.TestCase):
    """Verifies macOS launches maximized in windowed mode (not native full screen) on first run."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_first_launch_maximizes_windowed_and_persists_flag(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            settings_path = Path(tmpdir) / "settings.json"

            # First launch on macOS: mac_first_launch_maximized defaults to False
            sm1 = SettingsManager(settings_path=settings_path)
            with patch("gui.main_window.SettingsManager", return_value=sm1), \
                 patch("gui.main_window.is_macos", return_value=True):
                win1 = MainWindow()
                self.assertTrue(win1._pending_mac_initial_maximize)
                with patch.object(win1, "showMaximized") as mock_max, \
                     patch.object(win1, "isFullScreen", return_value=False):
                    win1.apply_mac_initial_maximize()
                    mock_max.assert_called_once()
                self.assertFalse(win1.isFullScreen())
                self.assertFalse(win1._pending_mac_initial_maximize)
                self.assertTrue(sm1.get("mac_first_launch_maximized"))
                win1.close()

            # Second launch reads persisted mac_first_launch_maximized=True -> does not force maximize
            sm2 = SettingsManager(settings_path=settings_path)
            self.assertTrue(sm2.get("mac_first_launch_maximized"))
            with patch("gui.main_window.SettingsManager", return_value=sm2), \
                 patch("gui.main_window.is_macos", return_value=True):
                win2 = MainWindow()
                self.assertFalse(win2._pending_mac_initial_maximize)
                with patch.object(win2, "showMaximized") as mock_max, \
                     patch.object(win2, "show") as mock_show:
                    win2.apply_mac_initial_maximize()
                    mock_max.assert_not_called()
                    mock_show.assert_called_once()
                win2.close()

    def test_unisolated_unittest_does_not_persist_to_real_settings(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            real_path = Path(tmpdir) / "real_settings.json"
            sm = SettingsManager(settings_path=real_path)
            with patch("gui.main_window.SettingsManager", return_value=sm), \
                 patch("gui.main_window.get_settings_file", return_value=real_path), \
                 patch("gui.main_window.is_macos", return_value=True):
                win = MainWindow()
                self.assertFalse(win._should_persist_window_state())
                win.apply_mac_initial_maximize()
                win.close()

            reloaded = SettingsManager(settings_path=real_path)
            self.assertFalse(reloaded.get("mac_first_launch_maximized"))


class TestBuildFFmpegVersionPin(unittest.TestCase):
    """Verifies both Windows and macOS build scripts pin FFmpeg to 9.1."""

    def test_ffmpeg_min_version_pinned_to_9_1(self):
        self.assertEqual(build.MIN_FFMPEG_VERSION, "9.1")
        self.assertEqual(build_mac.MIN_FFMPEG_VERSION, "9.1")


if __name__ == "__main__":
    unittest.main()
