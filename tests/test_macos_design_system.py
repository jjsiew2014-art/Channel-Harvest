# -*- coding: utf-8 -*-
"""
tests/test_macos_design_system.py

Unit tests for the centralized macOS Design Token System, reusable macOS components,
live Light/Dark/System appearance switching, and responsive table/inspector behavior.
"""

import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from core.i18n import I18nManager
from gui.design_tokens import compile_macos_stylesheet, get_semantic_status_colors, get_tokens
from gui.mac_components import (
    EmptyState,
    MacTitleCaseDelegate,
    PrimaryButton,
    ProgressIndicator,
    SecondaryButton,
    SectionHeader,
    SettingsGroup,
    format_mac_section_title,
)
from gui.main_window import MainWindow
from gui.styles import ThemeManager, ThemeMode

app = QApplication.instance() or QApplication([])


class TestMacOSDesignTokens(unittest.TestCase):
    """Verifies centralized Light/Dark tokens and compiled macOS stylesheets."""

    def test_dark_and_light_tokens_have_expected_graphite_and_accent_values(self):
        dark = get_tokens(is_dark=True)
        light = get_tokens(is_dark=False)

        self.assertEqual(dark.colors.window_bg, "#1C1C1E")
        self.assertEqual(dark.colors.surface_primary, "#242426")
        self.assertEqual(dark.colors.surface_secondary, "#2C2C2E")
        self.assertEqual(dark.colors.surface_elevated, "#343438")
        self.assertEqual(dark.colors.accent.lower(), "#0a84ff")
        self.assertEqual(dark.colors.success, "#30D158")
        self.assertEqual(dark.colors.error, "#FF453A")

        self.assertEqual(light.colors.window_bg, "#F5F5F7")
        self.assertEqual(light.colors.surface_primary, "#FFFFFF")
        self.assertEqual(light.colors.accent.lower(), "#007aff")

    def test_compiled_macos_qss_excludes_windows_navy_colors(self):
        qss_dark = compile_macos_stylesheet(
            is_dark=True,
            font_stack='".AppleSystemUIFont", sans-serif',
            mono_css='"SF Mono", Menlo, monospace',
            arrow_down_path="arrow_dark.png",
            checkmark_path="check.png",
        )
        self.assertIn("#1C1C1E", qss_dark)
        self.assertIn("#0a84ff", qss_dark)
        self.assertNotIn("#0f172a", qss_dark)
        self.assertNotIn("#1e293b", qss_dark)

        qss_light = compile_macos_stylesheet(
            is_dark=False,
            font_stack='".AppleSystemUIFont", sans-serif',
            mono_css='"SF Mono", Menlo, monospace',
            arrow_down_path="arrow_light.png",
            checkmark_path="check.png",
        )
        self.assertIn("#F5F5F7", qss_light)
        self.assertIn("#007aff", qss_light)

    def test_semantic_status_colors_differ_for_light_and_dark(self):
        dark_sc = get_semantic_status_colors(True)
        light_sc = get_semantic_status_colors(False)
        self.assertNotEqual(dark_sc["completed"], light_sc["completed"])
        self.assertNotEqual(dark_sc["failed"], light_sc["failed"])


class TestMacOSComponentsAndChrome(unittest.TestCase):
    """Verifies reusable macOS components and live appearance switching."""

    def test_format_mac_section_title_normalizes_ascii_uppercase_only(self):
        self.assertEqual(format_mac_section_title("ADDITIONAL ASSETS"), "Additional Assets")
        self.assertEqual(format_mac_section_title("MEDIA"), "Media")
        self.assertEqual(format_mac_section_title("附加内容"), "附加内容")
        self.assertEqual(format_mac_section_title("來源名稱"), "來源名稱")

    def test_reusable_components_construct_cleanly(self):
        hdr = SectionHeader("FILE ORGANIZATION")
        self.assertEqual(hdr.text(), "File Organization")
        grp = SettingsGroup()
        self.assertEqual(grp.objectName(), "subSectionCard")
        pbtn = PrimaryButton("Scan")
        self.assertEqual(pbtn.objectName(), "primaryButton")
        sbtn = SecondaryButton("Browse")
        self.assertEqual(sbtn.objectName(), "secondaryButton")
        prog = ProgressIndicator()
        self.assertFalse(prog.isTextVisible())
        empty = EmptyState("No media", "Scan to begin", is_dark=True)
        self.assertEqual(empty.title_label.text(), "No media")
        empty.update_theme(False)
        self.assertIsNotNone(MacTitleCaseDelegate())

    def test_live_theme_switching_updates_main_window_without_restart(self):
        with patch("sys.platform", "darwin"):
            orig_pref = ThemeManager.current_preference()
            orig_lang = I18nManager.get_language()
            I18nManager.set_language("en")
            win = MainWindow()
            try:
                ThemeManager.apply_theme(ThemeMode.DARK, app=app)
                self.assertTrue(ThemeManager.is_dark())
                ThemeManager.apply_theme(ThemeMode.LIGHT, app=app)
                self.assertFalse(ThemeManager.is_dark())
                self.assertFalse(win.current_progress_bar.isTextVisible())
                self.assertFalse(win.overall_progress_bar.isTextVisible())
                self.assertEqual(win.media_title.text(), "Media")
                self.assertEqual(win.assets_title.text(), "Additional Assets")
                self.assertEqual(win.org_title.text(), "File Organization")
            finally:
                win.close()
                ThemeManager.apply_theme(orig_pref, app=app)
                I18nManager.set_language(orig_lang)


if __name__ == "__main__":
    unittest.main()
