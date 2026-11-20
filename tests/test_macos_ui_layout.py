# -*- coding: utf-8 -*-
"""
tests/test_macos_ui_layout.py

Unit tests verifying Phase 3 macOS HIG UI layout & styling:
1. MainWindow builds Unified Toolbar, QMenuBar, Master-Inspector QSplitter,
   Segmented Control (Media | Assets | Files), and HUD Progress Footer on macOS.
2. Full functional/widget attribute parity between Windows and macOS layouts.
3. Dynamic retranslation (en / zh_CN / zh_TW) updates macOS menus & segmented tabs.
4. SettingsDialog builds macOS System Settings sidebar + QStackedWidget layout.
5. Theme stylesheets apply macOS HIG QSS overrides only on darwin.
"""

import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from core.i18n import I18nManager
from gui.main_window import MainWindow
from gui.settings_dialog import SettingsDialog
from gui.styles import ThemeMode, get_theme_stylesheet

app = QApplication.instance() or QApplication([])


class TestMacOSMainWindowLayout(unittest.TestCase):
    """Verifies macOS HIG MainWindow ergonomics and full control parity."""

    def test_macos_layout_structure_and_widget_contract(self):
        with patch("sys.platform", "darwin"):
            win = MainWindow()
            try:
                # 1. Native macOS chrome elements exist
                self.assertTrue(hasattr(win, "_mac_toolbar"))
                self.assertTrue(hasattr(win, "_mac_splitter"))
                self.assertTrue(hasattr(win, "_mac_inspector_panel"))
                self.assertGreaterEqual(len(win.menuBar().actions()), 4)

                # 2. Full shared widget contract exists
                required_attrs = [
                    "platform_combo", "url_input", "scan_btn", "scan_spinner",
                    "activity_log_btn", "settings_btn", "source_title_value", "video_table",
                    "folder_input", "browse_btn", "mode_combo", "quality_combo",
                    "format_combo", "bitrate_combo", "audio_format_combo", "audio_bitrate_combo",
                    "image_format_combo", "image_quality_combo", "preserve_original_images_cb",
                    "subtitles_cb", "thumbnail_cb", "cover_art_cb", "download_lrc_cb",
                    "save_desc_cb", "save_meta_cb", "save_chapters_cb",
                    "add_number_cb", "embed_cover_art_cb", "embed_metadata_cb", "embed_lyrics_cb",
                    "individual_media_folder_cb", "channel_folder_cb",
                    "create_unique_filename_cb", "unique_folder_input",
                    "download_btn", "pause_btn", "resume_btn", "cancel_btn", "open_folder_btn",
                    "current_video_label", "item_stats_label", "current_progress_bar",
                    "queue_label", "speed_label", "eta_label", "queue_stats_label",
                    "overall_progress_bar", "status_bar",
                ]
                for attr in required_attrs:
                    self.assertTrue(hasattr(win, attr), f"Missing shared MainWindow attribute: {attr}")

                # 3. Inspector toggle button controls visibility (note: widget isVisible requires show() or check isHidden)
                self.assertFalse(win._mac_inspector_panel.isHidden())
                win.inspector_toggle_btn.setChecked(False)
                self.assertTrue(win._mac_inspector_panel.isHidden())
                win.inspector_toggle_btn.setChecked(True)
                self.assertFalse(win._mac_inspector_panel.isHidden())

                # 4. Unified inspector shows all 3 cards (Media, Additional Assets, File Organization) in one scroll view
                from PySide6.QtWidgets import QWidget
                unified = win._mac_inspector_panel.findChild(QWidget, "macInspectorUnifiedContainer")
                self.assertIsNotNone(unified)
                cards = [c for c in unified.findChildren(QWidget, "macInspectorCardInner") if c.parent() is unified]
                self.assertEqual(len(cards), 3)
                for card in cards:
                    self.assertFalse(card.isHidden())

                # 5. Dynamic retranslation updates macOS menus
                from core.i18n import tr
                I18nManager.set_language("zh_CN")
                win.retranslate_ui()
                self.assertEqual(win._mac_menu_actions["open_folder"].text(), tr("btn_open_folder"))

                I18nManager.set_language("en")
                win.retranslate_ui()
                self.assertEqual(win._mac_menu_actions["open_folder"].text(), tr("btn_open_folder"))
            finally:
                win.close()

    def test_windows_layout_remains_classic_4_groupbox(self):
        with patch("sys.platform", "win32"):
            win = MainWindow()
            try:
                self.assertFalse(hasattr(win, "_mac_toolbar"))
                self.assertTrue(hasattr(win, "url_group"))
                self.assertTrue(hasattr(win, "video_group"))
                self.assertTrue(hasattr(win, "download_group"))
                self.assertTrue(hasattr(win, "progress_group"))
            finally:
                win.close()


class TestMacOSSettingsDialogLayout(unittest.TestCase):
    """Verifies macOS System Settings split-pane layout and HIG stylesheets."""

    def test_macos_settings_sidebar_navigation_and_retranslation(self):
        with patch("sys.platform", "darwin"):
            dlg = SettingsDialog()
            try:
                self.assertTrue(hasattr(dlg, "_mac_sidebar"))
                self.assertEqual(dlg._mac_sidebar.count(), 4)
                stack = dlg.findChild(type(dlg.layout().itemAt(2).layout().itemAt(1).widget()), "macSettingsStack")
                self.assertIsNotNone(stack)
                self.assertEqual(stack.count(), 4)

                dlg._mac_sidebar.setCurrentRow(1)
                self.assertEqual(stack.currentIndex(), 1)
                dlg._mac_sidebar.setCurrentRow(2)
                self.assertEqual(stack.currentIndex(), 2)
                dlg._mac_sidebar.setCurrentRow(3)
                self.assertEqual(stack.currentIndex(), 3)

                # Shared controls still accessible on dialog
                for attr in ("notif_cb", "theme_combo", "lang_combo", "auth_platform_combo", "close_btn"):
                    self.assertTrue(hasattr(dlg, attr), f"Missing SettingsDialog attribute: {attr}")

                from core.i18n import tr
                en_general = dlg._mac_sidebar_items[0].text()
                I18nManager.set_language("zh_CN")
                dlg.retranslate_ui()
                self.assertEqual(dlg._mac_sidebar_items[0].text(), tr("settings_general"))
                self.assertNotEqual(dlg._mac_sidebar_items[0].text(), en_general)
                I18nManager.set_language("en")
                dlg.retranslate_ui()
            finally:
                dlg.close()

    def test_macos_hig_stylesheet_isolation(self):
        with patch("sys.platform", "darwin"):
            light_qss = get_theme_stylesheet(ThemeMode.LIGHT)
            dark_qss = get_theme_stylesheet(ThemeMode.DARK)
            self.assertIn("macUnifiedToolbar", light_qss)
            self.assertIn("#007aff", light_qss)
            self.assertIn("SF Mono", light_qss)
            self.assertIn("#0a84ff", dark_qss)
            self.assertIn("macInspectorPanel", dark_qss)

        with patch("sys.platform", "win32"):
            win_qss = get_theme_stylesheet(ThemeMode.LIGHT)
            self.assertNotIn("macUnifiedToolbar", win_qss)


if __name__ == "__main__":
    unittest.main()
