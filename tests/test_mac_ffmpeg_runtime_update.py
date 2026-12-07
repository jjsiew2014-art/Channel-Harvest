# -*- coding: utf-8 -*-
"""
tests/test_mac_ffmpeg_runtime_update.py

Unit tests for macOS FFmpeg update checking in RuntimeManager and
bundled dependency version pins (yt-dlp >= 2026.11.23, gallery-dl >= 1.32.21).
"""

import io
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, patch

from downloader.ffmpeg_checker import FFmpegChecker
from downloader.runtime_manager import RuntimeManager
from downloader.updater import parse_version

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _mock_urlopen_response(body: str, status: int = 200, url: str = "https://ffmpeg.martin-riedl.de/"):
    resp = MagicMock()
    resp.status = status
    resp.read.return_value = body.encode("utf-8")
    resp.geturl.return_value = url
    resp.__enter__.return_value = resp
    return resp


class TestMacFFmpegRuntimeUpdate(unittest.TestCase):
    """Verifies macOS FFmpeg update detection across primary and fallback endpoints."""

    def setUp(self):
        RuntimeManager.invalidate_cache()
        FFmpegChecker._cached_result = None

    def test_macos_ffmpeg_parses_history_html_and_detects_update(self):
        history_html = """
        <table><tbody>
            <tr><td><a href="/info/detail/macos/arm64/1789931890_9.0.2">9.0.2</a></td></tr>
            <tr><td><a href="/info/detail/macos/arm64/1795207104_9.1">9.1</a></td></tr>
        </tbody></table>
        """
        with patch("downloader.runtime_manager.is_macos", return_value=True), \
             patch.object(FFmpegChecker, "detect", return_value=(True, "/app/runtime/ffmpeg", "9.0.2-martin-riedl", "ok")), \
             patch("urllib.request.urlopen", return_value=_mock_urlopen_response(history_html)):
            RuntimeManager.get_installed_versions(force_refresh=True)
            info = RuntimeManager.check_component_update(RuntimeManager.KEY_FFMPEG)

        self.assertEqual(info.current_version, "9.0.2")
        self.assertEqual(info.latest_version, "9.1")
        self.assertTrue(info.has_update)
        self.assertEqual(info.status, "Update available")
        self.assertEqual(info.error_message, "")

    def test_macos_ffmpeg_up_to_date(self):
        history_html = '<a href="/info/detail/macos/arm64/1795207104_9.1">9.1</a>'
        with patch("downloader.runtime_manager.is_macos", return_value=True), \
             patch.object(FFmpegChecker, "detect", return_value=(True, "/app/runtime/ffmpeg", "9.1-martin-riedl", "ok")), \
             patch("urllib.request.urlopen", return_value=_mock_urlopen_response(history_html)):
            RuntimeManager.get_installed_versions(force_refresh=True)
            info = RuntimeManager.check_component_update(RuntimeManager.KEY_FFMPEG)

        self.assertEqual(info.current_version, "9.1")
        self.assertEqual(info.latest_version, "9.1")
        self.assertFalse(info.has_update)
        self.assertEqual(info.status, "Up to date")

    def test_macos_ffmpeg_fallbacks_to_redirect_location_on_history_404(self):
        not_found = urllib.error.HTTPError(
            RuntimeManager.FFMPEG_MAC_ARM64_INFO_URL, 404, "Not Found", {}, io.BytesIO(b"")
        )
        redirect_err = urllib.error.HTTPError(
            RuntimeManager.FFMPEG_MAC_ARM64_DOWNLOAD_URL,
            307,
            "Temporary Redirect",
            {"Location": "/download/macos/arm64/1795207104_9.1/ffmpeg.zip"},
            io.BytesIO(b""),
        )
        mock_opener = MagicMock()
        mock_opener.open.side_effect = redirect_err

        with patch("downloader.runtime_manager.is_macos", return_value=True), \
             patch.object(FFmpegChecker, "detect", return_value=(True, "/app/runtime/ffmpeg", "9.0.2", "ok")), \
             patch("urllib.request.urlopen", side_effect=not_found), \
             patch("urllib.request.build_opener", return_value=mock_opener):
            RuntimeManager.get_installed_versions(force_refresh=True)
            info = RuntimeManager.check_component_update(RuntimeManager.KEY_FFMPEG)

        self.assertEqual(info.latest_version, "9.1")
        self.assertTrue(info.has_update)
        self.assertEqual(info.status, "Update available")

    def test_macos_ffmpeg_fallbacks_to_homepage_when_history_and_redirect_fail(self):
        not_found = urllib.error.HTTPError(
            RuntimeManager.FFMPEG_MAC_ARM64_INFO_URL, 404, "Not Found", {}, io.BytesIO(b"")
        )
        homepage_html = '<a href="/download/macos/arm64/1795207104_9.1/ffmpeg.zip">FFmpeg (ZIP)</a>'
        mock_opener = MagicMock()
        mock_opener.open.side_effect = RuntimeError("redirect blocked")

        with patch("downloader.runtime_manager.is_macos", return_value=True), \
             patch.object(FFmpegChecker, "detect", return_value=(True, "/app/runtime/ffmpeg", "9.0.2", "ok")), \
             patch("urllib.request.urlopen", side_effect=[not_found, _mock_urlopen_response(homepage_html)]), \
             patch("urllib.request.build_opener", return_value=mock_opener):
            RuntimeManager.get_installed_versions(force_refresh=True)
            info = RuntimeManager.check_component_update(RuntimeManager.KEY_FFMPEG)

        self.assertEqual(info.latest_version, "9.1")
        self.assertTrue(info.has_update)
        self.assertEqual(info.status, "Update available")

    def test_macos_ffmpeg_reports_error_when_all_sources_fail(self):
        mock_opener = MagicMock()
        mock_opener.open.side_effect = RuntimeError("network down")

        with patch("downloader.runtime_manager.is_macos", return_value=True), \
             patch.object(FFmpegChecker, "detect", return_value=(True, "/app/runtime/ffmpeg", "9.0.2", "ok")), \
             patch("urllib.request.urlopen", side_effect=RuntimeError("network down")), \
             patch("urllib.request.build_opener", return_value=mock_opener):
            RuntimeManager.get_installed_versions(force_refresh=True)
            info = RuntimeManager.check_component_update(RuntimeManager.KEY_FFMPEG)

        self.assertEqual(info.status, "Error")
        self.assertIn("Could not check macOS FFmpeg updates", info.error_message)


class TestBundledDependencyPins(unittest.TestCase):
    """Verifies minimum version pins for yt-dlp and gallery-dl in packaging files."""

    def test_requirements_and_build_scripts_pin_target_versions(self):
        req_text = (PROJECT_ROOT / "requirements.txt").read_text(encoding="utf-8")
        self.assertIn("yt-dlp>=2026.12.06", req_text)
        self.assertIn("gallery-dl>=1.32.22", req_text)

        build_win = (PROJECT_ROOT / "build.py").read_text(encoding="utf-8")
        self.assertIn('MIN_YTDLP_VERSION = "2026.12.06"', build_win)
        self.assertIn('MIN_GALLERYDL_VERSION = "1.32.22"', build_win)

        build_mac = (PROJECT_ROOT / "build_mac.py").read_text(encoding="utf-8")
        self.assertIn('MIN_YTDLP_VERSION = "2026.12.06"', build_mac)
        self.assertIn('MIN_GALLERYDL_VERSION = "1.32.22"', build_mac)

    def test_parse_version_handles_ffmpeg_versions(self):
        self.assertGreater(parse_version("9.1"), parse_version("9.0.2"))
        self.assertEqual(parse_version("2026.12.06"), (2026, 12, 6))
        self.assertEqual(parse_version("1.32.22"), (1, 32, 22))


if __name__ == "__main__":
    unittest.main()
