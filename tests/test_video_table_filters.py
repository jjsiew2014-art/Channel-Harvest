"""
test_video_table_filters.py
Unit tests for VideoTableWidget Status & Duration dropdown filters,
combined search+filter behavior, select-all on filtered rows, i18n,
and Windows / macOS platform-specific toolbar layouts.
"""

import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from core.i18n import I18nManager
from core.models import MediaType, VideoItem, VideoStatus
from gui.video_table import VideoTableWidget


class TestVideoTableFilters(unittest.TestCase):
    """Tests Status and Duration dropdown filtering across platforms."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        I18nManager.set_language("en")
        self.table_widget = VideoTableWidget()
        self.sample_videos = [
            VideoItem(index=1, video_id="v_ready_short", title="Quick Clip", duration="00:45", duration_seconds=45, status=VideoStatus.READY),
            VideoItem(index=2, video_id="v_done_3m", title="Completed 3m Tutorial", duration="02:50", duration_seconds=170, status=VideoStatus.COMPLETED),
            VideoItem(index=3, video_id="v_fail_10m", title="Failed 10m Lecture", duration="09:30", duration_seconds=570, status="Failed — HTTP 403"),
            VideoItem(index=4, video_id="v_skip_30m", title="Skipped 25m Stream", duration="25:00", duration_seconds=1500, status=VideoStatus.SKIPPED),
            VideoItem(index=5, video_id="v_wait_60m", title="Active 55m Documentary", duration="55:00", duration_seconds=3300, status=VideoStatus.DOWNLOADING),
            VideoItem(index=6, video_id="v_cancel_long", title="Cancelled 90m Podcast", duration="1:30:00", duration_seconds=5400, status=VideoStatus.CANCELLED),
            VideoItem(index=7, video_id="v_unavail", title="[Unavailable video]", duration="-", duration_seconds=None, status=VideoStatus.READY),
            VideoItem(index=8, video_id="v_photo", title="Photo Album", duration="Photo", duration_seconds=None, media_type=MediaType.PHOTO, status=VideoStatus.COMPLETED),
        ]
        self.table_widget.load_videos(self.sample_videos)

    def tearDown(self):
        I18nManager.set_language("en")
        self.table_widget.close()

    def _visible_ids(self):
        ids = []
        t = self.table_widget.table
        for r in range(t.rowCount()):
            if not t.isRowHidden(r):
                ids.append(t.item(r, VideoTableWidget.COL_SELECT).data(0x0100))  # Qt.UserRole
        return ids

    def _select_status(self, key: str):
        idx = self.table_widget.status_filter_combo.findData(key)
        self.assertGreaterEqual(idx, 0, f"Missing status option: {key}")
        self.table_widget.status_filter_combo.setCurrentIndex(idx)

    def _select_duration(self, key: str):
        idx = self.table_widget.duration_filter_combo.findData(key)
        self.assertGreaterEqual(idx, 0, f"Missing duration option: {key}")
        self.table_widget.duration_filter_combo.setCurrentIndex(idx)

    def test_01_status_filter_options(self):
        self._select_status("completed")
        self.assertEqual(self._visible_ids(), ["v_done_3m", "v_photo"])
        self.assertFalse(self.table_widget.reset_filters_btn.isHidden())
        self.assertIn("2 of 8", self.table_widget.found_label.text())

        self._select_status("failed")
        self.assertEqual(self._visible_ids(), ["v_fail_10m"])

        self._select_status("skipped")
        self.assertEqual(self._visible_ids(), ["v_skip_30m"])

        self._select_status("in_progress")
        self.assertEqual(self._visible_ids(), ["v_wait_60m"])

        self._select_status("cancelled")
        self.assertEqual(self._visible_ids(), ["v_cancel_long"])

        self._select_status("unavailable")
        self.assertEqual(self._visible_ids(), ["v_unavail"])

        self._select_status("ready")
        self.assertEqual(self._visible_ids(), ["v_ready_short"])

        self.table_widget.reset_filters()
        self.assertEqual(len(self._visible_ids()), 8)
        self.assertTrue(self.table_widget.reset_filters_btn.isHidden())

    def test_02_duration_filter_options(self):
        self._select_duration("under_1m")
        self.assertEqual(self._visible_ids(), ["v_ready_short"])

        self._select_duration("under_3m")
        self.assertEqual(self._visible_ids(), ["v_ready_short", "v_done_3m"])

        self._select_duration("under_5m")
        self.assertEqual(self._visible_ids(), ["v_ready_short", "v_done_3m"])

        self._select_duration("under_10m")
        self.assertEqual(self._visible_ids(), ["v_ready_short", "v_done_3m", "v_fail_10m"])

        self._select_duration("under_30m")
        self.assertEqual(self._visible_ids(), ["v_ready_short", "v_done_3m", "v_fail_10m", "v_skip_30m"])

        self._select_duration("under_60m")
        self.assertEqual(self._visible_ids(), ["v_ready_short", "v_done_3m", "v_fail_10m", "v_skip_30m", "v_wait_60m"])

        self._select_duration("over_60m")
        self.assertEqual(self._visible_ids(), ["v_cancel_long"])

        self._select_duration("photo")
        self.assertEqual(self._visible_ids(), ["v_photo"])

        self._select_duration("unknown")
        self.assertEqual(self._visible_ids(), ["v_unavail"])

    def test_03_combined_filters_and_select_all_visible_only(self):
        self._select_status("completed")
        self._select_duration("under_5m")
        self.assertEqual(self._visible_ids(), ["v_done_3m"])

        # Deselect all visible -> only v_done_3m becomes unchecked
        self.table_widget.select_all(False)
        selected_ids = [v.video_id for v in self.table_widget.get_selected_videos()]
        self.assertNotIn("v_done_3m", selected_ids)
        self.assertIn("v_ready_short", selected_ids)

        # Combine with search input
        self._select_status("all")
        self._select_duration("under_30m")
        self.table_widget.search_input.setText("Lecture")
        self.assertEqual(self._visible_ids(), ["v_fail_10m"])

        # Clear table resets filters
        self.table_widget.clear_table()
        self.assertEqual(self.table_widget.status_filter_combo.currentData(), "all")
        self.assertEqual(self.table_widget.duration_filter_combo.currentData(), "all")
        self.assertEqual(self.table_widget.search_input.text(), "")

    def test_04_live_status_update_refreshes_active_filter(self):
        self._select_status("completed")
        self.assertEqual(self._visible_ids(), ["v_done_3m", "v_photo"])

        self.table_widget.update_video_status("v_ready_short", VideoStatus.COMPLETED)
        self.assertEqual(self._visible_ids(), ["v_ready_short", "v_done_3m", "v_photo"])

    def test_05_windows_and_macos_platform_layouts(self):
        # macOS layout: dedicated filter bar row
        with patch("core.os_compat.is_macos", return_value=True):
            mac_table = VideoTableWidget()
            self.assertTrue(mac_table._is_mac)
            self.assertGreater(mac_table._filter_bar_row.count(), 0)
            mac_table._relayout_toolbar(520)
            self.assertTrue(mac_table._toolbar_compact)
            mac_table._relayout_toolbar(780)
            self.assertFalse(mac_table._toolbar_compact)
            mac_table.close()

        # Windows layout: single-row wide, responsive 2-row when narrow (< 1020px)
        with patch("core.os_compat.is_macos", return_value=False):
            win_table = VideoTableWidget()
            self.assertFalse(win_table._is_mac)
            self.assertEqual(win_table._filter_bar_row.count(), 0)
            win_table._relayout_windows_toolbar(850)
            self.assertTrue(win_table._win_toolbar_compact)
            self.assertGreater(win_table._filter_bar_row.count(), 0)
            win_table._relayout_windows_toolbar(1150)
            self.assertFalse(win_table._win_toolbar_compact)
            self.assertEqual(win_table._filter_bar_row.count(), 0)
            win_table.close()

    def test_06_dynamic_retranslation(self):
        I18nManager.set_language("zh_CN")
        self.assertEqual(self.table_widget.status_filter_combo.itemText(0), "全部状态")
        self.assertEqual(self.table_widget.duration_filter_combo.itemText(2), "3 分钟以内")

        I18nManager.set_language("zh_TW")
        self.assertEqual(self.table_widget.status_filter_combo.itemText(0), "全部狀態")
        self.assertEqual(self.table_widget.duration_filter_combo.itemText(2), "3 分鐘以內")


if __name__ == "__main__":
    unittest.main()
