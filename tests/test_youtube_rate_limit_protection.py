"""
test_youtube_rate_limit_protection.py
Unit and integration tests for YouTube session rate-limit classification,
request pacing (-t sleep alignment), InfoManager download=False optimization,
and DownloadManager rate-limit circuit breaker.
"""

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from core.availability import AvailabilityStatus, YouTubeAvailabilityDetector
from core.error_classifier import ErrorCategory, ErrorClassifier
from core.models import DownloadMode, DownloadSettings, VideoItem, VideoStatus
from core.settings import SettingsManager
from downloader.download_manager import DownloadManager
from downloader.info_manager import InfoManager
from downloader.ytdlp_engine import YtDlpEngine
from gui.settings_dialog import SettingsDialog


RAW_YT_RATE_LIMIT_ERROR = (
    "ERROR: [youtube] htHIh3qh6Xk: Video unavailable. This content isn't available, "
    "try again later. The current session has been rate-limited by YouTube for up to an hour. "
    "It is recommended to use \u202f-t sleep\u202f to add a delay between video requests to avoid "
    "exceeding the rate limit. For more information, refer to "
    "https://github.com/yt-dlp/yt-dlp/wiki/Extractors#this-content-isnt-available-try-again-later"
)


class TestYouTubeRateLimitClassification(unittest.TestCase):
    """Ensures YouTube session rate limits are never misclassified as unavailable videos."""

    def test_error_classifier_detects_session_rate_limit(self):
        err = ErrorClassifier.classify(
            raw_error=RAW_YT_RATE_LIMIT_ERROR,
            stage="metadata",
            video_id="htHIh3qh6Xk",
            video_title="Sample Video",
            platform="youtube",
        )
        self.assertEqual(err.category, ErrorCategory.RATE_LIMITED)
        self.assertEqual(err.title, "YouTube session rate limited")
        self.assertTrue(err.retryable)
        self.assertFalse(ErrorClassifier.is_unavailable_video(RAW_YT_RATE_LIMIT_ERROR))
        self.assertTrue(ErrorClassifier.is_session_rate_limited(RAW_YT_RATE_LIMIT_ERROR))

    def test_plain_unavailable_video_still_classified_as_unavailable(self):
        err = ErrorClassifier.classify(
            raw_error="ERROR: [youtube] abc123: Video unavailable. This video has been removed by the uploader.",
            video_id="abc123",
            platform="youtube",
        )
        self.assertEqual(err.category, ErrorCategory.VIDEO_UNAVAILABLE)
        self.assertFalse(ErrorClassifier.is_session_rate_limited(err.raw_error))

    def test_availability_detector_treats_session_rate_limit_as_temporary(self):
        detector = YouTubeAvailabilityDetector()
        avail = detector.detect_error(RAW_YT_RATE_LIMIT_ERROR, video_id="htHIh3qh6Xk")
        self.assertEqual(avail.status, AvailabilityStatus.TEMPORARY_ERROR)
        self.assertFalse(avail.is_definitively_inaccessible())
        self.assertTrue(avail.is_selectable())


class TestYtdlpPacingAndInfoExtraction(unittest.TestCase):
    """Tests yt-dlp sleep option injection and InfoManager metadata-only extraction."""

    def test_build_base_ydl_opts_pacing_modes(self):
        auto_settings = DownloadSettings(request_pacing_mode="auto")
        opts_auto = YtDlpEngine.build_base_ydl_opts(platform="youtube", settings=auto_settings)
        self.assertEqual(opts_auto.get("sleep_interval_requests"), 0.75)
        self.assertNotIn("sleep_interval_subtitles", opts_auto)

        safe_settings = DownloadSettings(request_pacing_mode="safe")
        opts_safe = YtDlpEngine.build_base_ydl_opts(platform="youtube", settings=safe_settings)
        self.assertEqual(opts_safe.get("sleep_interval_requests"), 0.75)
        self.assertEqual(opts_safe.get("sleep_interval_subtitles"), 5)

        off_settings = DownloadSettings(request_pacing_mode="off")
        opts_off = YtDlpEngine.build_base_ydl_opts(platform="youtube", settings=off_settings)
        self.assertNotIn("sleep_interval_requests", opts_off)
        self.assertNotIn("sleep_interval_subtitles", opts_off)

        # Non-YouTube platforms should not receive YouTube sleep injection
        opts_tt = YtDlpEngine.build_base_ydl_opts(platform="tiktok", settings=safe_settings)
        self.assertNotIn("sleep_interval_requests", opts_tt)

    def test_info_manager_metadata_only_uses_download_false(self):
        tmp_dir = Path(tempfile.mkdtemp(prefix="ch_meta_only_"))
        try:
            video = VideoItem(
                index=1,
                video_id="htHIh3qh6Xk",
                title="Metadata Only Video",
                duration="02:00",
                url="https://www.youtube.com/watch?v=htHIh3qh6Xk",
                platform="youtube",
            )
            settings = DownloadSettings(
                download_mode=DownloadMode.ASSETS_ONLY,
                save_metadata=True,
                save_description=False,
                save_chapters=False,
                download_folder=str(tmp_dir),
            )

            with patch("downloader.info_manager.yt_dlp.YoutubeDL") as mock_ydl_cls:
                mock_ydl = MagicMock()
                mock_ydl.__enter__.return_value = mock_ydl
                mock_ydl.extract_info.return_value = {
                    "id": "htHIh3qh6Xk",
                    "title": "Metadata Only Video",
                    "webpage_url": "https://www.youtube.com/watch?v=htHIh3qh6Xk",
                }
                mock_ydl_cls.return_value = mock_ydl

                res = InfoManager.save_video_info(video, settings, tmp_dir)

            self.assertTrue(res["success"])
            mock_ydl.extract_info.assert_called_once_with(video.url, download=False)
            self.assertTrue((tmp_dir / "Metadata Only Video.metadata.txt").is_file())
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)


class TestDownloadManagerPacingAndCircuitBreaker(unittest.TestCase):
    """Tests Assets Only inter-item pacing and session rate-limit pause/resume recovery."""

    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="ch_pacing_"))
        self.videos = [
            VideoItem(index=1, video_id="vid1", title="Video 1", duration="01:00", platform="youtube"),
            VideoItem(index=2, video_id="vid2", title="Video 2", duration="01:00", platform="youtube"),
            VideoItem(index=3, video_id="vid3", title="Video 3", duration="01:00", platform="youtube"),
        ]

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_assets_only_auto_pacing_waits_between_network_items(self):
        settings = DownloadSettings(
            download_mode=DownloadMode.ASSETS_ONLY,
            save_metadata=True,
            download_folder=str(self.tmp_dir),
            create_channel_folder=False,
            request_pacing_mode="auto",
        )
        dm = DownloadManager(self.videos, settings)

        sleep_calls = []
        with patch("downloader.download_manager.InfoManager.save_video_info") as mock_save, \
             patch.object(dm, "_pacing_sleep", side_effect=lambda sec, next_video=None: (sleep_calls.append(sec), False)[1]):
            mock_save.return_value = {"success": True, "skipped": False, "saved_files": [self.tmp_dir / "a.metadata.txt"], "error": ""}
            dm.run()

        # 3 items -> 2 inter-item waits between items 1->2 and 2->3
        self.assertEqual(len(sleep_calls), 2)
        for sec in sleep_calls:
            self.assertGreaterEqual(sec, 3.0)
            self.assertLessEqual(sec, 7.0)
        self.assertEqual(dm.get_queue_statistics()["completed"], 3)

    def test_assets_only_skipped_and_off_mode_do_not_wait(self):
        # 1. Existing files skipped on disk -> 0 sleeps
        settings_auto = DownloadSettings(
            download_mode=DownloadMode.ASSETS_ONLY,
            save_metadata=True,
            download_folder=str(self.tmp_dir),
            create_channel_folder=False,
            request_pacing_mode="auto",
        )
        dm_skip = DownloadManager(self.videos, settings_auto)
        sleep_calls_skip = []
        with patch("downloader.download_manager.InfoManager.save_video_info") as mock_save, \
             patch.object(dm_skip, "_pacing_sleep", side_effect=lambda sec, next_video=None: (sleep_calls_skip.append(sec), False)[1]):
            mock_save.return_value = {"success": True, "skipped": True, "saved_files": [], "error": ""}
            dm_skip.run()
        self.assertEqual(len(sleep_calls_skip), 0)
        self.assertEqual(dm_skip.get_queue_statistics()["skipped_existing"], 3)

        # 2. Pacing mode 'off' -> 0 sleeps
        settings_off = DownloadSettings(
            download_mode=DownloadMode.ASSETS_ONLY,
            save_metadata=True,
            download_folder=str(self.tmp_dir),
            create_channel_folder=False,
            request_pacing_mode="off",
        )
        dm_off = DownloadManager(
            [VideoItem(index=i, video_id=f"o{i}", title=f"Off {i}", duration="01:00", platform="youtube") for i in range(1, 4)],
            settings_off,
        )
        sleep_calls_off = []
        with patch("downloader.download_manager.InfoManager.save_video_info") as mock_save, \
             patch.object(dm_off, "_pacing_sleep", side_effect=lambda sec, next_video=None: (sleep_calls_off.append(sec), False)[1]):
            mock_save.return_value = {"success": True, "skipped": False, "saved_files": [self.tmp_dir / "b.metadata.txt"], "error": ""}
            dm_off.run()
        self.assertEqual(len(sleep_calls_off), 0)

    def test_assets_only_session_rate_limit_pauses_and_retries_same_item_on_resume(self):
        settings = DownloadSettings(
            download_mode=DownloadMode.ASSETS_ONLY,
            save_metadata=True,
            download_folder=str(self.tmp_dir),
            create_channel_folder=False,
            request_pacing_mode="off",
        )
        dm = DownloadManager(self.videos, settings)

        paused_events = []
        call_order = []

        def on_rate_limit_paused(title, msg):
            paused_events.append((title, msg, dm.is_paused()))
            dm.resume()

        dm.rate_limit_paused.connect(on_rate_limit_paused, Qt.ConnectionType.DirectConnection)

        vid2_calls = 0

        def fake_save_video_info(video, **kwargs):
            nonlocal vid2_calls
            call_order.append(video.video_id)
            if video.video_id == "vid2":
                vid2_calls += 1
                if vid2_calls == 1:
                    return {
                        "success": False,
                        "skipped": False,
                        "saved_files": [],
                        "error": RAW_YT_RATE_LIMIT_ERROR,
                    }
            return {
                "success": True,
                "skipped": False,
                "saved_files": [self.tmp_dir / f"{video.video_id}.metadata.txt"],
                "error": "",
            }

        with patch("downloader.download_manager.InfoManager.save_video_info", side_effect=fake_save_video_info):
            dm.run()

        self.assertEqual(len(paused_events), 1)
        self.assertTrue(paused_events[0][2])
        self.assertEqual(call_order, ["vid1", "vid2", "vid2", "vid3"])
        stats = dm.get_queue_statistics()
        self.assertEqual(stats["completed"], 3)
        self.assertEqual(stats["skipped"], 0)
        self.assertEqual(stats["failed"], 0)

    def test_media_mode_session_rate_limit_pauses_without_marking_unavailable(self):
        settings = DownloadSettings(
            download_mode=DownloadMode.VIDEO_ONLY,
            download_folder=str(self.tmp_dir),
            create_channel_folder=False,
            request_pacing_mode="off",
        )
        dm = DownloadManager(self.videos[:2], settings)
        paused_events = []

        def on_rate_limit_paused(title, msg):
            paused_events.append(title)
            dm.resume()

        dm.rate_limit_paused.connect(on_rate_limit_paused, Qt.ConnectionType.DirectConnection)

        v2_attempts = 0

        def fake_download(video, **kwargs):
            nonlocal v2_attempts
            if video.video_id == "vid2":
                v2_attempts += 1
                if v2_attempts == 1:
                    raise Exception(RAW_YT_RATE_LIMIT_ERROR)
            return {"success": True, "skipped": False, "info_dict": {"id": video.video_id, "title": video.title}}

        with patch.object(dm.engine, "download_single_video", side_effect=fake_download):
            dm.run()

        self.assertEqual(len(paused_events), 1)
        self.assertEqual(v2_attempts, 2)
        stats = dm.get_queue_statistics()
        self.assertEqual(stats["completed"], 2)
        self.assertEqual(stats["skipped_unavailable"], 0)


class TestRequestPacingSettingsUI(unittest.TestCase):
    """Tests persistence and synchronization of YouTube Request Pacing in SettingsDialog."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_settings_dialog_request_pacing_persistence(self):
        tmp_dir = Path(tempfile.mkdtemp(prefix="ch_settings_pacing_"))
        try:
            sm = SettingsManager(settings_path=tmp_dir / "settings.json")
            self.assertEqual(sm.get("request_pacing_mode"), "auto")

            dlg = SettingsDialog(settings_manager=sm)
            self.assertEqual(dlg.request_pacing_combo.currentData(), "auto")

            safe_idx = dlg.request_pacing_combo.findData("safe")
            self.assertGreaterEqual(safe_idx, 0)
            dlg.request_pacing_combo.setCurrentIndex(safe_idx)
            self.assertEqual(sm.get("request_pacing_mode"), "safe")

            # Reload from disk into a new SettingsManager and verify sync
            sm_reloaded = SettingsManager(settings_path=tmp_dir / "settings.json")
            self.assertEqual(sm_reloaded.get("request_pacing_mode"), "safe")
            dlg.close()
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
