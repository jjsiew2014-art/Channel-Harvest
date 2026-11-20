# -*- coding: utf-8 -*-
"""
tests/test_os_compat.py

Unit tests for Phase 1 Platform Abstraction Layer (core/os_compat) and
macOS Apple Silicon compatibility paths across core, downloader, and gui modules.
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from core import os_compat
from core.diagnostics import PrivacySanitizer
from core.paths import (
    calculate_safe_stem_length,
    get_app_data_dir,
    get_app_icon_file,
    get_runtime_dir,
    get_temp_dir,
    is_protected_system_dir,
    validate_output_path,
)
from gui.styles import get_font_family


class TestOsCompatLayer(unittest.TestCase):
    """Verifies Windows and mocked macOS Apple Silicon PAL behaviors."""

    def test_executable_name_windows_vs_macos(self):
        with patch("sys.platform", "win32"):
            self.assertEqual(os_compat.executable_name("ffmpeg"), "ffmpeg.exe")
            self.assertEqual(os_compat.executable_name("ffmpeg.exe"), "ffmpeg.exe")
            self.assertEqual(os_compat.executable_name("deno"), "deno.exe")

        with patch("sys.platform", "darwin"):
            self.assertEqual(os_compat.executable_name("ffmpeg"), "ffmpeg")
            self.assertEqual(os_compat.executable_name("ffmpeg.exe"), "ffmpeg")
            self.assertEqual(os_compat.executable_name("yt-dlp.exe"), "yt-dlp")

    def test_apple_silicon_detection(self):
        with patch("sys.platform", "darwin"), patch("platform.machine", return_value="arm64"):
            self.assertTrue(os_compat.is_macos())
            self.assertTrue(os_compat.is_apple_silicon())
            self.assertFalse(os_compat.is_windows())

        with patch("sys.platform", "darwin"), patch("platform.machine", return_value="x86_64"):
            self.assertTrue(os_compat.is_macos())
            self.assertFalse(os_compat.is_apple_silicon())

    def test_macos_app_data_and_temp_candidates(self):
        fake_home = Path(tempfile.gettempdir()) / "fake_mac_home"
        with patch("sys.platform", "darwin"), patch("pathlib.Path.home", return_value=fake_home):
            app_dir, legacy_dir = os_compat.get_app_data_dir_candidates()
            self.assertEqual(app_dir, fake_home / "Library" / "Application Support" / "ChannelHarvest")
            self.assertEqual(legacy_dir, fake_home / "Library" / "Application Support" / "YouTubeChannelDownloader")

            temp_cands = os_compat.get_temp_dir_candidates(app_dir)
            self.assertTrue(any("Caches" in str(p) for p in temp_cands))
            self.assertIn(app_dir / "temp", temp_cands)

    def test_macos_protected_system_roots_and_extra_dirs(self):
        with patch("sys.platform", "darwin"):
            extra_ffmpeg = os_compat.get_extra_binary_search_dirs("ffmpeg")
            self.assertIn(Path("/opt/homebrew/bin"), extra_ffmpeg)

            extra_deno = os_compat.get_extra_binary_search_dirs("deno")
            self.assertEqual(extra_deno[0], Path.home() / ".deno" / "bin")
            self.assertIn(Path("/opt/homebrew/bin"), extra_deno)

            with patch(
                "core.os_compat.macos.get_protected_system_roots",
                return_value={Path("/System").resolve(), Path("/Applications").resolve()},
            ):
                self.assertTrue(is_protected_system_dir(Path("/System/Library")))
                self.assertTrue(is_protected_system_dir(Path("/Applications/ChannelHarvest.app")))

    def test_macos_open_directory_and_reveal(self):
        target_dir = Path(tempfile.gettempdir())
        with patch("sys.platform", "darwin"), patch("subprocess.Popen") as mock_popen:
            os_compat.open_directory(target_dir)
            mock_popen.assert_called_once_with(["open", str(target_dir)])

        with tempfile.NamedTemporaryFile(delete=False) as tf:
            tmp_file = Path(tf.name)
        try:
            with patch("sys.platform", "darwin"), patch("subprocess.Popen") as mock_popen:
                os_compat.reveal_in_file_manager(tmp_file)
                mock_popen.assert_called_once_with(["open", "-R", str(tmp_file)])
        finally:
            tmp_file.unlink(missing_ok=True)

    def test_macos_browser_profiles_and_db_paths(self):
        with tempfile.TemporaryDirectory() as td:
            fake_home = Path(td)
            chrome_def = fake_home / "Library" / "Application Support" / "Google" / "Chrome" / "Default"
            chrome_p1 = fake_home / "Library" / "Application Support" / "Google" / "Chrome" / "Profile 1"
            chrome_def.mkdir(parents=True)
            chrome_p1.mkdir(parents=True)
            cookie_file = chrome_def / "Cookies"
            cookie_file.write_text("sqlite", encoding="utf-8")

            with patch("sys.platform", "darwin"), patch("pathlib.Path.home", return_value=fake_home):
                profiles = os_compat.get_browser_profiles("chrome")
                self.assertEqual(profiles, ["Default", "Profile 1"])

                db_path = os_compat.get_browser_database_path("chrome", "Default")
                self.assertEqual(db_path, cookie_file)

                safari_path = os_compat.get_browser_database_path("safari")
                self.assertIn("Cookies.binarycookies", str(safari_path))

    def test_macos_browser_process_running(self):
        mock_res = MagicMock()
        mock_res.returncode = 0
        with patch("sys.platform", "darwin"), patch("subprocess.run", return_value=mock_res) as mock_run:
            self.assertTrue(os_compat.is_browser_process_running("chrome"))
            mock_run.assert_called_with(["pgrep", "-xi", "Google Chrome"], capture_output=True, timeout=3)

    def test_macos_font_stacks_and_monospace(self):
        with patch("sys.platform", "darwin"):
            en_font = get_font_family("en")
            zh_font = get_font_family("zh_CN")
            tw_font = get_font_family("zh_TW")
            self.assertIn("SF Pro Text", en_font)
            self.assertIn("PingFang SC", zh_font)
            self.assertIn("PingFang TC", tw_font)
            self.assertEqual(os_compat.get_monospace_font_family(), "SF Mono")
            self.assertIn("SF Mono", os_compat.get_monospace_font_css())
            self.assertEqual(os_compat.subprocess_no_window_kwargs(), {})

    def test_macos_path_budget_not_capped_at_260(self):
        with tempfile.TemporaryDirectory() as td:
            deep_dir = Path(td) / ("a" * 120) / ("b" * 100)
            long_name = ("c" * 80) + ".mp4"
            with patch("sys.platform", "darwin"):
                ok, err = validate_output_path(deep_dir, filename=long_name, check_writable=True)
                self.assertTrue(ok, f"Expected macOS path >260 chars to be valid, got: {err}")
                stem_len = calculate_safe_stem_length(target_dir=deep_dir, ext=".mp4")
                self.assertGreaterEqual(stem_len, 100)

    def test_privacy_sanitizer_masks_macos_home_paths(self):
        sample = "Error opening /Users/johndoe/Library/Application Support/ChannelHarvest/settings.json"
        sanitized = PrivacySanitizer.sanitize_message(sample)
        self.assertNotIn("johndoe", sanitized)
        self.assertIn("<UserPath>/Library/Application Support", sanitized)

    def test_macos_app_bundle_runtime_and_icon_resolution(self):
        with tempfile.TemporaryDirectory() as td:
            bundle = Path(td) / "ChannelHarvest.app" / "Contents"
            macos_dir = bundle / "MacOS"
            res_dir = bundle / "Resources"
            rt_dir = res_dir / "runtime"
            macos_dir.mkdir(parents=True)
            rt_dir.mkdir(parents=True)
            fake_exe = macos_dir / "ChannelHarvest"
            fake_exe.write_text("", encoding="utf-8")

            with patch("sys.platform", "darwin"), \
                 patch.object(sys, "frozen", True, create=True), \
                 patch.object(sys, "executable", str(fake_exe)):
                self.assertEqual(get_runtime_dir(), rt_dir)
                icns = get_app_icon_file()
                self.assertTrue(icns.name in ("ChannelHarvest.icns", "Channel Harvest__Logo.png"))


class TestPhase2MacOSRuntimeAndSystem(unittest.TestCase):
    """Phase 2 tests: Mach-O validation, Apple Silicon asset URLs, App Nap, Dock progress, and macOS auth guidance."""

    def _make_macho_arm64(self, path: Path, size_mb: int = 6) -> None:
        buf = bytearray(size_mb * 1024 * 1024)
        buf[0:4] = (0xFEEDFACF).to_bytes(4, "little")
        buf[4:8] = (0x0100000C).to_bytes(4, "little")  # CPU_TYPE_ARM64
        path.write_bytes(buf)

    def _make_macho_universal2(self, path: Path, include_arm64: bool = True, size_mb: int = 6) -> None:
        buf = bytearray(size_mb * 1024 * 1024)
        buf[0:4] = (0xCAFEBABE).to_bytes(4, "big")
        buf[4:8] = (2).to_bytes(4, "big")
        # arch 0: x86_64
        buf[8:12] = (0x01000007).to_bytes(4, "big")
        # arch 1: arm64 or i386
        second_cpu = 0x0100000C if include_arm64 else 0x00000007
        buf[28:32] = second_cpu.to_bytes(4, "big")
        path.write_bytes(buf)

    def test_macos_ytdlp_macho_arm64_and_universal2_validation(self):
        from downloader.updater import YtDlpUpdater, invalidate_ytdlp_validation_cache, validate_standalone_ytdlp

        mock_diag = MagicMock()
        mock_diag.returncode = 0
        mock_diag.stdout = (
            "yt-dlp version stable@2026.10.26\n"
            "Request Handlers: curl_cffi\n"
            "chrome-120 curl_cffi\n"
        )
        mock_diag.stderr = "(pyinstaller) curl_cffi-0.10.0\n"

        with tempfile.TemporaryDirectory() as td:
            arm64_bin = Path(td) / "yt-dlp_macos_arm64"
            self._make_macho_arm64(arm64_bin)
            invalidate_ytdlp_validation_cache()
            with patch("sys.platform", "darwin"), \
                 patch("downloader.updater.prepare_downloaded_executable") as mock_prep, \
                 patch("subprocess.run", return_value=mock_diag):
                ok, reason, info = validate_standalone_ytdlp(arm64_bin, force_refresh=True)
                self.assertTrue(ok, reason)
                self.assertEqual(info["machine"], "arm64")
                self.assertEqual(info["build_type"], "macOS Apple Silicon Standalone")
                mock_prep.assert_called_once_with(arm64_bin)

            univ_bin = Path(td) / "yt-dlp_macos"
            self._make_macho_universal2(univ_bin, include_arm64=True)
            invalidate_ytdlp_validation_cache()
            with patch("sys.platform", "darwin"), \
                 patch("downloader.updater.prepare_downloaded_executable"), \
                 patch("subprocess.run", return_value=mock_diag):
                ok, reason, info = validate_standalone_ytdlp(univ_bin, force_refresh=True)
                self.assertTrue(ok, reason)
                self.assertEqual(info["machine"], "universal2 (arm64)")
                self.assertEqual(info["build_type"], "macOS Universal2 Standalone")

            intel_only = Path(td) / "yt-dlp_x86_64"
            self._make_macho_universal2(intel_only, include_arm64=False)
            invalidate_ytdlp_validation_cache()
            with patch("sys.platform", "darwin"):
                ok, reason, _ = validate_standalone_ytdlp(intel_only, force_refresh=True)
                self.assertFalse(ok)
                self.assertIn("arm64", reason.lower())

        with patch("sys.platform", "win32"):
            self.assertTrue(YtDlpUpdater.get_download_url().endswith("yt-dlp.exe"))
            self.assertEqual(os_compat.get_deno_release_asset_name(), "deno-x86_64-pc-windows-msvc.zip")
        with patch("sys.platform", "darwin"):
            self.assertTrue(YtDlpUpdater.get_download_url().endswith("yt-dlp_macos"))
            self.assertEqual(os_compat.get_deno_release_asset_name(), "deno-aarch64-apple-darwin.zip")

    def test_prepare_downloaded_executable_macos_strips_quarantine(self):
        with tempfile.NamedTemporaryFile(delete=False) as tf:
            p = Path(tf.name)
        try:
            with patch("sys.platform", "darwin"), \
                 patch("os.chmod") as mock_chmod, \
                 patch("subprocess.run") as mock_run:
                os_compat.prepare_downloaded_executable(p)
                mock_chmod.assert_called_once_with(p, 0o755)
                mock_run.assert_called_once_with(
                    ["xattr", "-d", "com.apple.quarantine", str(p)],
                    capture_output=True,
                    timeout=3,
                )
        finally:
            p.unlink(missing_ok=True)

    def test_app_nap_background_activity_assertion(self):
        with patch("sys.platform", "win32"):
            self.assertIsNone(os_compat.begin_background_activity("test"))

        mock_proc_info = MagicMock()
        mock_proc_info.beginActivityWithOptions_reason_.return_value = "ACTIVITY_TOKEN"
        mock_foundation = MagicMock()
        mock_foundation.NSProcessInfo.processInfo.return_value = mock_proc_info
        mock_foundation.NSActivityUserInitiatedAllowingIdleSystemSleep = 0x00EFFFFF

        with patch("sys.platform", "darwin"), patch.dict(sys.modules, {"Foundation": mock_foundation}):
            tok = os_compat.begin_background_activity("Download Queue")
            self.assertEqual(tok, "ACTIVITY_TOKEN")
            mock_proc_info.beginActivityWithOptions_reason_.assert_called_once_with(0x00EFFFFF, "Download Queue")
            os_compat.end_background_activity(tok)
            mock_proc_info.endActivity_.assert_called_once_with("ACTIVITY_TOKEN")

    def test_dock_progress_manager_on_macos(self):
        from PySide6.QtWidgets import QApplication, QWidget
        from gui.taskbar_progress import TaskbarProgressManager

        _ = QApplication.instance() or QApplication([])
        w = QWidget()
        try:
            mock_dock_tile = MagicMock()
            mock_dock_tile.size.return_value = MagicMock(width=128.0, height=128.0)
            mock_ns_app = MagicMock()
            mock_ns_app.dockTile.return_value = mock_dock_tile
            mock_ns_app.applicationIconImage.return_value = MagicMock()

            mock_appkit = MagicMock()
            mock_appkit.NSApplication.sharedApplication.return_value = mock_ns_app
            mock_foundation = MagicMock()

            with patch("sys.platform", "darwin"), \
                 patch.dict(sys.modules, {"AppKit": mock_appkit, "Foundation": mock_foundation}):
                mgr = TaskbarProgressManager(w)
                self.assertTrue(mgr.is_available)
                self.assertTrue(mgr._is_dock_mode)

                mgr.set_progress(45, 100)
                mock_dock_tile.setContentView_.assert_called()
                mock_dock_tile.display.assert_called()

                mgr.set_badge("3")
                mock_dock_tile.setBadgeLabel_.assert_called_with("3")

                mgr.clear()
                mock_dock_tile.setContentView_.assert_called_with(None)
                mock_dock_tile.setBadgeLabel_.assert_called_with("")
        finally:
            w.deleteLater()

    def test_macos_auth_checker_tcc_and_keychain_guidance(self):
        from downloader.auth_checker import AuthChecker, AuthStatusCode

        with tempfile.NamedTemporaryFile(delete=False) as tf:
            fake_db = Path(tf.name)
        try:
            with patch("sys.platform", "darwin"), \
                 patch("downloader.auth_checker.get_browser_database_path", return_value=fake_db), \
                 patch("downloader.auth_checker.is_browser_process_running", return_value=False), \
                 patch.object(AuthChecker, "_probe_database_lock", return_value=(False, "")), \
                 patch.object(
                     AuthChecker,
                     "_extract_browser_cookies",
                     return_value=(None, "Error accessing Keychain for Chrome Safe Storage", False, False),
                 ):
                res = AuthChecker._test_browser("chrome", profile="Default", platform="youtube")
                self.assertFalse(res.success)
                self.assertEqual(res.status_code, AuthStatusCode.COOKIE_DECRYPTION_FAILED)
                self.assertIn("Keychain", res.reason)
                self.assertIn("cookies.txt", res.suggested_action)

            with patch("sys.platform", "darwin"), \
                 patch("downloader.auth_checker.get_browser_database_path", return_value=fake_db), \
                 patch("downloader.auth_checker.is_browser_process_running", return_value=False), \
                 patch.object(AuthChecker, "_probe_database_lock", return_value=(True, "Operation not permitted")):
                res = AuthChecker._test_browser("safari", profile="Default", platform="youtube")
                self.assertFalse(res.success)
                self.assertEqual(res.status_code, AuthStatusCode.COOKIE_DECRYPTION_FAILED)
                self.assertIn("Full Disk Access", res.reason)
        finally:
            fake_db.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
