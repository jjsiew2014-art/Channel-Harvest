"""
gui/design_tokens.py
Centralized macOS Design Token System & Stylesheet Compiler for Channel Harvest.

Implements a modern native macOS Sequoia / Tahoe visual language:
- Neutral graphite surfaces in Dark Appearance (#1C1C1E base, #242426, #2C2C2E, #343438)
- Clean neutral surfaces in Light Appearance (#F5F5F7 base, #FFFFFF, #F2F2F7, #E5E5EA)
- Restrained semantic and accent colors (#0A84FF dark / #007AFF light)
- Unified typography, spacing, corner radii, control heights, focus, hover, and disabled tokens
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class ColorTokens:
    """Semantic color palette for a single appearance (Dark or Light)."""

    window_bg: str
    surface_primary: str
    surface_secondary: str
    surface_elevated: str
    input_bg: str
    input_disabled_bg: str

    text_primary: str
    text_secondary: str
    text_tertiary: str
    text_disabled: str

    separator: str
    separator_subtle: str

    accent: str
    accent_hover: str
    accent_pressed: str
    accent_subtle: str
    accent_border_subtle: str
    accent_disabled_bg: str
    accent_disabled_text: str

    success: str
    success_subtle: str
    success_border: str
    warning: str
    warning_subtle: str
    warning_border: str
    error: str
    error_hover: str
    error_pressed: str
    error_subtle: str
    error_border: str

    toolbar_bg: str
    toolbar_hover: str

    button_secondary_bg: str
    button_secondary_hover: str
    button_secondary_pressed: str
    button_secondary_disabled_bg: str
    button_secondary_border: str

    table_bg: str
    table_alt_bg: str
    table_header_bg: str
    table_row_hover: str
    selection_row: str

    progress_track: str
    scrollbar_handle: str
    scrollbar_handle_hover: str

    toggle_off_bg: str
    checkbox_unchecked_bg: str
    checkbox_border: str
    checkbox_disabled_checked: str

    log_bg: str
    log_text: str


@dataclass(frozen=True)
class TypographyTokens:
    """Font sizes and weights establishing clear desktop hierarchy."""

    app_title: int = 18
    dialog_title: int = 16
    section_title: int = 13
    body: int = 13
    control: int = 13
    label: int = 12
    secondary: int = 12
    caption: int = 11
    mono: int = 11


@dataclass(frozen=True)
class SpacingTokens:
    """Consistent spacing rhythm."""

    xs: int = 4
    sm: int = 8
    md: int = 12
    lg: int = 16
    xl: int = 20


@dataclass(frozen=True)
class RadiusTokens:
    """Consistent macOS corner radii."""

    sm: int = 5
    md: int = 7
    lg: int = 10
    pill: int = 999


@dataclass(frozen=True)
class ControlMetrics:
    """Standard macOS control dimensions."""

    height_sm: int = 26
    height_md: int = 30
    height_lg: int = 34
    icon_btn: int = 30
    checkbox: int = 16


@dataclass(frozen=True)
class DesignTokens:
    """Complete token bundle for a given appearance."""

    is_dark: bool
    colors: ColorTokens
    typography: TypographyTokens
    spacing: SpacingTokens
    radius: RadiusTokens
    controls: ControlMetrics


MAC_DARK_COLORS = ColorTokens(
    window_bg="#1C1C1E",
    surface_primary="#242426",
    surface_secondary="#2C2C2E",
    surface_elevated="#343438",
    input_bg="#303034",
    input_disabled_bg="#252528",
    text_primary="#F5F5F7",
    text_secondary="#A1A1AA",
    text_tertiary="#74747C",
    text_disabled="#63636A",
    separator="#3A3A3C",
    separator_subtle="#313134",
    accent="#0a84ff",
    accent_hover="#409CFF",
    accent_pressed="#0070E0",
    accent_subtle="rgba(10, 132, 255, 0.16)",
    accent_border_subtle="rgba(10, 132, 255, 0.35)",
    accent_disabled_bg="#2A2E35",
    accent_disabled_text="#6E7480",
    success="#30D158",
    success_subtle="rgba(48, 209, 88, 0.14)",
    success_border="rgba(48, 209, 88, 0.35)",
    warning="#FFD60A",
    warning_subtle="rgba(255, 214, 10, 0.12)",
    warning_border="rgba(255, 214, 10, 0.32)",
    error="#FF453A",
    error_hover="#FF6961",
    error_pressed="#D70015",
    error_subtle="rgba(255, 69, 58, 0.14)",
    error_border="rgba(255, 69, 58, 0.35)",
    toolbar_bg="#242426",
    toolbar_hover="rgba(255, 255, 255, 0.08)",
    button_secondary_bg="#323236",
    button_secondary_hover="#3C3C40",
    button_secondary_pressed="#28282B",
    button_secondary_disabled_bg="#262629",
    button_secondary_border="#424246",
    table_bg="#1F1F21",
    table_alt_bg="#242427",
    table_header_bg="#27272A",
    table_row_hover="rgba(255, 255, 255, 0.04)",
    selection_row="rgba(10, 132, 255, 0.20)",
    progress_track="#343438",
    scrollbar_handle="rgba(255, 255, 255, 0.20)",
    scrollbar_handle_hover="rgba(255, 255, 255, 0.36)",
    toggle_off_bg="#3A3A3E",
    checkbox_unchecked_bg="#2C2C30",
    checkbox_border="#4E4E54",
    checkbox_disabled_checked="#35557A",
    log_bg="#161618",
    log_text="#E5E5EA",
)

MAC_LIGHT_COLORS = ColorTokens(
    window_bg="#F5F5F7",
    surface_primary="#FFFFFF",
    surface_secondary="#F2F2F7",
    surface_elevated="#E8E8ED",
    input_bg="#FFFFFF",
    input_disabled_bg="#F2F2F5",
    text_primary="#1D1D1F",
    text_secondary="#6E6E73",
    text_tertiary="#8E8E93",
    text_disabled="#AEAEB2",
    separator="#D1D1D6",
    separator_subtle="#E5E5EA",
    accent="#007aff",
    accent_hover="#0066D6",
    accent_pressed="#0052B2",
    accent_subtle="rgba(0, 122, 255, 0.12)",
    accent_border_subtle="rgba(0, 122, 255, 0.32)",
    accent_disabled_bg="#E5E5EA",
    accent_disabled_text="#9E9EA4",
    success="#1F9D45",
    success_subtle="rgba(40, 205, 65, 0.12)",
    success_border="rgba(40, 205, 65, 0.35)",
    warning="#B25000",
    warning_subtle="rgba(255, 159, 10, 0.12)",
    warning_border="rgba(255, 159, 10, 0.35)",
    error="#D70015",
    error_hover="#FF3B30",
    error_pressed="#B00012",
    error_subtle="rgba(255, 59, 48, 0.10)",
    error_border="rgba(255, 59, 48, 0.32)",
    toolbar_bg="#ECECEF",
    toolbar_hover="rgba(0, 0, 0, 0.06)",
    button_secondary_bg="#FFFFFF",
    button_secondary_hover="#F2F2F7",
    button_secondary_pressed="#E5E5EA",
    button_secondary_disabled_bg="#F5F5F7",
    button_secondary_border="#D1D1D6",
    table_bg="#FFFFFF",
    table_alt_bg="#FAFAFC",
    table_header_bg="#F5F5F7",
    table_row_hover="rgba(0, 0, 0, 0.03)",
    selection_row="rgba(0, 122, 255, 0.12)",
    progress_track="#E5E5EA",
    scrollbar_handle="rgba(0, 0, 0, 0.20)",
    scrollbar_handle_hover="rgba(0, 0, 0, 0.36)",
    toggle_off_bg="#D1D1D6",
    checkbox_unchecked_bg="#FFFFFF",
    checkbox_border="#C7C7CC",
    checkbox_disabled_checked="#A7C9F2",
    log_bg="#FAFAFC",
    log_text="#1D1D1F",
)

_TYPOGRAPHY = TypographyTokens()
_SPACING = SpacingTokens()
_RADIUS = RadiusTokens()
_CONTROLS = ControlMetrics()


def get_tokens(is_dark: bool) -> DesignTokens:
    """Returns the centralized DesignTokens instance for Light or Dark Appearance."""
    return DesignTokens(
        is_dark=is_dark,
        colors=MAC_DARK_COLORS if is_dark else MAC_LIGHT_COLORS,
        typography=_TYPOGRAPHY,
        spacing=_SPACING,
        radius=_RADIUS,
        controls=_CONTROLS,
    )


def get_semantic_status_colors(is_dark: bool) -> Dict[str, str]:
    """Semantic text colors for VideoTableWidget and diagnostic badges."""
    c = MAC_DARK_COLORS if is_dark else MAC_LIGHT_COLORS
    return {
        "downloading": c.accent,
        "processing": "#BF5AF2" if is_dark else "#8944AB",
        "completed": c.success,
        "skipped": c.text_secondary,
        "waiting": c.text_secondary,
        "cancelled": c.text_tertiary,
        "warning": c.warning,
        "failed": c.error,
        "inaccessible": c.text_tertiary,
        "default": c.text_secondary,
        "photo": "#64D2FF" if is_dark else "#0071A4",
        "reel": "#BF5AF2" if is_dark else "#8944AB",
        "video": "#5AC8FA" if is_dark else "#0A7E8C",
    }


def compile_macos_stylesheet(
    is_dark: bool,
    font_stack: str,
    mono_css: str,
    arrow_down_path: str,
    checkmark_path: str,
) -> str:
    """
    Compiles the complete, self-contained macOS Sequoia / Tahoe QSS stylesheet
    from the centralized design token system.
    """
    t = get_tokens(is_dark)
    c = t.colors
    ty = t.typography
    r = t.radius

    return f"""
/* ============================================================================
   Channel Harvest — Native macOS Design System ({'Dark' if is_dark else 'Light'} Appearance)
   ============================================================================ */

QWidget {{
    font-family: {font_stack};
    font-size: {ty.body}px;
    color: {c.text_primary};
    background-color: {c.window_bg};
}}

QMainWindow,
QWidget#macCentralRoot {{
    background-color: {c.window_bg};
}}

QDialog {{
    background-color: {c.window_bg};
    color: {c.text_primary};
}}

QLabel {{
    background-color: transparent;
    color: {c.text_primary};
}}

/* Typography Hierarchy Helpers */
QLabel#appTitleLabel,
QLabel#summaryTitleLabel {{
    font-size: {ty.app_title}px;
    font-weight: 600;
    color: {c.text_primary};
    background-color: transparent;
}}

QLabel#appSubtitleLabel {{
    font-size: {ty.secondary}px;
    font-weight: 400;
    color: {c.text_secondary};
    background-color: transparent;
}}

QLabel#sectionHeader {{
    font-size: {ty.section_title}px;
    font-weight: 600;
    color: {c.text_primary};
    background-color: transparent;
}}

QLabel#subSectionTitle {{
    font-size: {ty.section_title}px;
    font-weight: 600;
    color: {c.text_primary};
    background-color: transparent;
}}

QLabel#subGroupTitle {{
    font-size: {ty.label}px;
    font-weight: 600;
    color: {c.text_secondary};
    background-color: transparent;
    padding-top: 2px;
}}

QLabel#formLabel {{
    font-size: {ty.label}px;
    font-weight: 500;
    color: {c.text_secondary};
    background-color: transparent;
}}

QLabel#mutedLabel {{
    font-size: {ty.secondary}px;
    font-weight: 400;
    color: {c.text_secondary};
    background-color: transparent;
}}

QLabel#captionLabel {{
    font-size: {ty.caption}px;
    font-weight: 400;
    color: {c.text_tertiary};
    background-color: transparent;
}}

QLabel#monoLabel {{
    font-family: {mono_css};
    font-size: {ty.mono}px;
    color: {c.text_secondary};
    background-color: transparent;
}}

/* ============================================================================
   Unified macOS Window Toolbar
   ============================================================================ */

QToolBar#macUnifiedToolbar {{
    background-color: {c.toolbar_bg};
    border: none;
    border-bottom: 1px solid {c.separator};
    spacing: 6px;
    padding: 2px 6px;
}}

QWidget#macToolbarContainer {{
    background-color: transparent;
}}

QFrame#macToolbarSeparator {{
    background-color: {c.separator};
    width: 1px;
    border: none;
}}

QLineEdit#macToolbarUrlInput {{
    background-color: {c.input_bg};
    border: 1px solid {c.separator};
    border-radius: {r.md}px;
    padding: 4px 10px;
    color: {c.text_primary};
    font-size: {ty.control}px;
    min-height: 20px;
}}

QLineEdit#macToolbarUrlInput:hover {{
    border-color: {c.text_tertiary};
}}

QLineEdit#macToolbarUrlInput:focus {{
    border: 1.5px solid {c.accent};
    padding: 3px 9px;
}}

QPushButton#macToolbarIconButton {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: {r.md}px;
    padding: 4px;
}}

QPushButton#macToolbarIconButton:hover {{
    background-color: {c.toolbar_hover};
}}

QPushButton#macToolbarIconButton:pressed {{
    background-color: {c.surface_elevated};
}}

QPushButton#macToolbarIconButton:checked {{
    background-color: {c.accent_subtle};
    border: 1px solid {c.accent_border_subtle};
}}

/* ============================================================================
   Primary Surfaces, Cards & Splitters
   ============================================================================ */

QFrame#macWorkspaceCard,
QFrame#macInspectorPanel,
QFrame#macProgressFooter {{
    background-color: {c.surface_primary};
    border: 1px solid {c.separator};
    border-radius: {r.lg}px;
}}

QFrame#macInspectorCardInner,
QFrame#subSectionCard {{
    background-color: {c.surface_secondary};
    border: 1px solid {c.separator_subtle};
    border-radius: {r.lg}px;
    padding: 10px 12px;
}}

QFrame#macSaveToCard {{
    background-color: {c.surface_secondary};
    border: 1px solid {c.separator_subtle};
    border-radius: {r.lg}px;
}}

QWidget#macInspectorUnifiedContainer,
QScrollArea#macInspectorScroll,
QScrollArea#macSettingsPageScroll,
QStackedWidget#macInspectorStack,
QStackedWidget#macSettingsStack {{
    background-color: transparent;
    border: none;
}}

QFrame#macActionFooter {{
    background-color: transparent;
    border-top: 1px solid {c.separator_subtle};
}}

QSplitter#macMainSplitter::handle {{
    background-color: transparent;
}}

QFrame#divider {{
    background-color: {c.separator};
    border: none;
    max-height: 1px;
}}

QFrame#cardInnerDivider {{
    background-color: {c.separator_subtle};
    border: none;
    max-height: 1px;
}}

/* Group Boxes (used in dialogs like Summary, Error Details, Auth Results) */
QGroupBox {{
    background-color: {c.surface_primary};
    border: 1px solid {c.separator};
    border-radius: {r.lg}px;
    margin-top: 22px;
    padding: 14px 14px 12px 14px;
    font-weight: 600;
    font-size: {ty.section_title}px;
    color: {c.text_primary};
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 6px;
    top: 2px;
    padding: 0px 4px;
    font-weight: 600;
    font-size: {ty.label}px;
    color: {c.text_secondary};
    background-color: transparent;
}}

/* ============================================================================
   Available Media Header, Source Bar & Empty State
   ============================================================================ */

QFrame#sourceTitleCard {{
    background-color: {c.surface_secondary};
    border: 1px solid {c.separator_subtle};
    border-radius: {r.md}px;
    padding: 4px 10px;
}}

QLabel#sourceTitleBadge {{
    font-size: {ty.label}px;
    font-weight: 600;
    color: {c.text_secondary};
    background: transparent;
}}

QLabel#sourceTitleSeparator {{
    font-size: {ty.label}px;
    font-weight: 500;
    color: {c.text_tertiary};
    background: transparent;
}}

QLabel#sourceTitleValue {{
    font-size: {ty.body}px;
    font-weight: 600;
    color: {c.text_primary};
    background: transparent;
}}

QLabel#sourceTitleValue[isPlaceholder="true"] {{
    color: {c.text_tertiary};
    font-style: normal;
    font-weight: 400;
}}

QLabel#sourceTitleValue[isPlaceholder="false"] {{
    color: {c.text_primary};
    font-style: normal;
    font-weight: 600;
}}

QWidget#emptyStateWidget {{
    background-color: {c.table_bg};
    border: 1px solid {c.separator_subtle};
    border-radius: {r.md}px;
}}

QLabel#emptyStateTitle {{
    font-size: 15px;
    font-weight: 600;
    color: {c.text_primary};
    background: transparent;
}}

QLabel#emptyStateSubtitle {{
    font-size: {ty.secondary}px;
    font-weight: 400;
    color: {c.text_secondary};
    background: transparent;
}}

/* ============================================================================
   Inputs & Search Field
   ============================================================================ */

QLineEdit {{
    background-color: {c.input_bg};
    border: 1px solid {c.separator};
    border-radius: {r.md}px;
    padding: 5px 10px;
    font-size: {ty.control}px;
    color: {c.text_primary};
    selection-background-color: {c.accent};
    selection-color: #FFFFFF;
    min-height: 18px;
}}

QLineEdit:hover {{
    border-color: {c.text_tertiary};
}}

QLineEdit:focus {{
    border: 1.5px solid {c.accent};
}}

QLineEdit:disabled {{
    background-color: {c.input_disabled_bg};
    color: {c.text_disabled};
    border-color: {c.separator_subtle};
}}

QLineEdit#searchBox {{
    background-color: {c.input_bg};
    border: 1px solid {c.separator};
    border-radius: {r.md}px;
    padding: 4px 10px;
    font-size: {ty.secondary}px;
    color: {c.text_primary};
    min-width: 120px;
    max-width: 240px;
    min-height: 18px;
}}

QLineEdit#searchBox:focus {{
    border: 1.5px solid {c.accent};
}}

/* ============================================================================
   Dropdowns (QComboBox) — Clean Native macOS Pop-Up Style
   ============================================================================ */

QComboBox {{
    background-color: {c.input_bg};
    border: 1px solid {c.separator};
    border-radius: {r.md}px;
    padding: 4px 20px 4px 8px;
    font-size: {ty.control}px;
    color: {c.text_primary};
    min-height: 20px;
}}

QComboBox:hover {{
    border-color: {c.text_tertiary};
    background-color: {c.surface_elevated if is_dark else c.surface_secondary};
}}

QComboBox:focus {{
    border: 1.5px solid {c.accent};
}}

QComboBox:disabled {{
    background-color: {c.input_disabled_bg};
    color: {c.text_disabled};
    border-color: {c.separator_subtle};
}}

QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: center right;
    width: 22px;
    border: none;
    background: transparent;
}}

QComboBox::down-arrow {{
    image: url("{arrow_down_path}");
    width: 10px;
    height: 10px;
}}

QComboBox QAbstractItemView {{
    background-color: {c.surface_elevated if is_dark else c.surface_primary};
    border: 1px solid {c.separator};
    border-radius: {r.md}px;
    color: {c.text_primary};
    selection-background-color: {c.accent};
    selection-color: #FFFFFF;
    padding: 4px;
    outline: none;
}}

QComboBox QAbstractItemView::item {{
    padding: 5px 10px;
    border-radius: {r.sm}px;
}}

QComboBox QAbstractItemView::item:disabled {{
    color: {c.text_disabled};
    background-color: transparent;
}}

QComboBox#tableFilterCombo {{
    background-color: {c.surface_secondary};
    border: 1px solid {c.separator};
    border-radius: {r.md}px;
    padding: 2px 22px 2px 9px;
    font-size: {ty.secondary}px;
    font-weight: 500;
    color: {c.text_primary};
    min-height: 20px;
}}

QComboBox#tableFilterCombo:hover {{
    background-color: {c.surface_elevated};
    border-color: {c.text_tertiary};
}}

QComboBox#tableFilterCombo:focus {{
    border: 1.5px solid {c.accent};
}}

/* ============================================================================
   Buttons — Restrained Primary & Secondary Hierarchy
   ============================================================================ */

QPushButton {{
    background-color: {c.button_secondary_bg};
    border: 1px solid {c.button_secondary_border};
    border-radius: {r.md}px;
    padding: 5px 12px;
    font-weight: 500;
    font-size: {ty.control}px;
    color: {c.text_primary};
    min-height: 18px;
}}

QPushButton:hover {{
    background-color: {c.button_secondary_hover};
}}

QPushButton:pressed {{
    background-color: {c.button_secondary_pressed};
}}

QPushButton:disabled {{
    background-color: {c.button_secondary_disabled_bg};
    color: {c.text_disabled};
    border-color: {c.separator_subtle};
}}

/* Primary Actions: Scan Channel & Start Download */
QPushButton#primaryButton,
QPushButton#scanButton,
QPushButton#downloadButton {{
    background-color: {c.accent};
    border: 1px solid {c.accent};
    border-radius: {r.md}px;
    color: #FFFFFF;
    font-weight: 600;
    font-size: {ty.control}px;
    padding: 5px 16px;
}}

QPushButton#primaryButton:hover,
QPushButton#scanButton:hover,
QPushButton#downloadButton:hover {{
    background-color: {c.accent_hover};
    border-color: {c.accent_hover};
}}

QPushButton#primaryButton:pressed,
QPushButton#scanButton:pressed,
QPushButton#downloadButton:pressed {{
    background-color: {c.accent_pressed};
    border-color: {c.accent_pressed};
}}

QPushButton#primaryButton:disabled,
QPushButton#scanButton:disabled,
QPushButton#downloadButton:disabled {{
    background-color: {c.accent_disabled_bg};
    border-color: {c.separator_subtle};
    color: {c.accent_disabled_text};
}}

/* Stop Scan Action */
QPushButton#stopScanButton {{
    background-color: {c.error};
    border: 1px solid {c.error};
    border-radius: {r.md}px;
    color: #FFFFFF;
    font-weight: 600;
    padding: 5px 16px;
}}

QPushButton#stopScanButton:hover {{
    background-color: {c.error_hover};
    border-color: {c.error_hover};
}}

QPushButton#stopScanButton:pressed {{
    background-color: {c.error_pressed};
    border-color: {c.error_pressed};
}}

/* Restrained Secondary Queue Actions */
QPushButton#openFolderButton,
QPushButton#secondaryButton,
QPushButton#pauseButton,
QPushButton#resumeButton,
QPushButton#cancelButton {{
    background-color: {c.button_secondary_bg};
    border: 1px solid {c.button_secondary_border};
    border-radius: {r.md}px;
    color: {c.text_primary};
    font-weight: 500;
    font-size: {ty.control}px;
    padding: 5px 10px;
}}

QPushButton#openFolderButton:hover,
QPushButton#secondaryButton:hover {{
    background-color: {c.button_secondary_hover};
}}

QPushButton#pauseButton:hover {{
    background-color: {c.warning_subtle};
    border-color: {c.warning_border};
    color: {c.warning};
}}

QPushButton#resumeButton:hover {{
    background-color: {c.success_subtle};
    border-color: {c.success_border};
    color: {c.success};
}}

QPushButton#cancelButton:hover {{
    background-color: {c.error_subtle};
    border-color: {c.error_border};
    color: {c.error};
}}

QPushButton#openFolderButton:pressed,
QPushButton#secondaryButton:pressed,
QPushButton#pauseButton:pressed,
QPushButton#resumeButton:pressed,
QPushButton#cancelButton:pressed {{
    background-color: {c.button_secondary_pressed};
}}

QPushButton#openFolderButton:disabled,
QPushButton#secondaryButton:disabled,
QPushButton#pauseButton:disabled,
QPushButton#resumeButton:disabled,
QPushButton#cancelButton:disabled {{
    background-color: {c.button_secondary_disabled_bg};
    border-color: {c.separator_subtle};
    color: {c.text_disabled};
}}

/* Compact Utility Buttons */
QPushButton#compactButton {{
    background-color: {c.button_secondary_bg};
    border: 1px solid {c.button_secondary_border};
    border-radius: {r.sm}px;
    padding: 2px 10px;
    font-size: {ty.caption}px;
    font-weight: 500;
    color: {c.text_primary};
    min-height: 20px;
    max-height: 24px;
}}

QPushButton#compactButton:hover {{
    background-color: {c.button_secondary_hover};
}}

QPushButton#compactButton:pressed {{
    background-color: {c.button_secondary_pressed};
}}

QPushButton#compactButton:disabled {{
    background-color: {c.button_secondary_disabled_bg};
    color: {c.text_disabled};
    border-color: {c.separator_subtle};
}}

/* Table Toolbar Pill Buttons */
QPushButton#tableActionButton {{
    background-color: {c.surface_secondary};
    border: 1px solid {c.separator};
    border-radius: {r.md}px;
    padding: 3px 10px;
    font-size: {ty.secondary}px;
    font-weight: 500;
    color: {c.text_primary};
    min-height: 20px;
}}

QPushButton#tableActionButton:hover {{
    background-color: {c.surface_elevated};
}}

QPushButton#tableActionButton:pressed {{
    background-color: {c.button_secondary_pressed};
}}

/* ============================================================================
   Checkboxes & Radio Buttons — Crisp Native Proportions
   ============================================================================ */

QCheckBox {{
    spacing: 8px;
    font-size: {ty.control}px;
    color: {c.text_primary};
    background: transparent;
}}

QCheckBox:disabled {{
    color: {c.text_disabled};
}}

QCheckBox::indicator,
QTableView::indicator,
QTableWidget::indicator {{
    width: 16px;
    height: 16px;
    border: 1px solid {c.checkbox_border};
    border-radius: 4px;
    background-color: {c.checkbox_unchecked_bg};
}}

QCheckBox::indicator:hover,
QTableView::indicator:hover,
QTableWidget::indicator:hover {{
    border-color: {c.accent};
}}

QCheckBox::indicator:checked,
QTableView::indicator:checked,
QTableWidget::indicator:checked {{
    background-color: {c.accent};
    border-color: {c.accent};
    image: url("{checkmark_path}");
}}

QCheckBox::indicator:disabled,
QTableView::indicator:disabled,
QTableWidget::indicator:disabled {{
    background-color: {c.input_disabled_bg};
    border-color: {c.separator_subtle};
}}

QCheckBox::indicator:checked:disabled {{
    background-color: {c.checkbox_disabled_checked};
    border-color: {c.checkbox_disabled_checked};
    image: url("{checkmark_path}");
}}

QRadioButton {{
    spacing: 8px;
    font-size: {ty.control}px;
    color: {c.text_primary};
    background: transparent;
}}

QRadioButton:disabled {{
    color: {c.text_disabled};
}}

QRadioButton::indicator {{
    width: 16px;
    height: 16px;
    border: 1.5px solid {c.checkbox_border};
    border-radius: 8px;
    background-color: {c.checkbox_unchecked_bg};
}}

QRadioButton::indicator:hover {{
    border-color: {c.accent};
}}

QRadioButton::indicator:checked {{
    border: 1.5px solid {c.accent};
    background-color: qradialgradient(
        cx: 0.5, cy: 0.5, radius: 0.5,
        fx: 0.5, fy: 0.5,
        stop: 0 {c.accent},
        stop: 0.45 {c.accent},
        stop: 0.52 {c.surface_primary},
        stop: 1 {c.surface_primary}
    );
}}

QRadioButton::indicator:disabled {{
    border-color: {c.separator_subtle};
    background-color: {c.input_disabled_bg};
}}

/* ============================================================================
   Media Table (Neutral Graphite, Preserving Semantic Row Colors)
   ============================================================================ */

QTableWidget {{
    background-color: {c.table_bg};
    alternate-background-color: {c.table_alt_bg};
    border: 1px solid {c.separator_subtle};
    border-radius: {r.md}px;
    gridline-color: transparent;
    selection-background-color: {c.selection_row};
    selection-color: {c.text_primary};
    font-size: {ty.body}px;
    color: {c.text_primary};
    outline: none;
}}

/* Note: Intentionally omit 'color' on QTableWidget::item so per-item semantic QColor foregrounds render */
QTableWidget::item {{
    padding: 6px 8px;
    border-bottom: 1px solid {c.separator_subtle};
}}

QTableWidget::item:selected {{
    background-color: {c.selection_row};
}}

QHeaderView::section {{
    background-color: {c.table_header_bg};
    color: {c.text_secondary};
    font-weight: 600;
    font-size: {ty.label}px;
    padding: 7px 8px;
    border: none;
    border-bottom: 1px solid {c.separator};
    border-right: 1px solid {c.separator_subtle};
}}

QHeaderView::section:last {{
    border-right: none;
}}

/* ============================================================================
   Progress Bars (Refined Thin macOS Tracks)
   ============================================================================ */

QProgressBar {{
    background-color: {c.progress_track};
    border: none;
    border-radius: 3px;
    text-align: center;
    font-size: 1px;
    color: transparent;
}}

QProgressBar::chunk {{
    background-color: {c.accent};
    border-radius: 3px;
}}

/* ============================================================================
   Scrollbars (Restrained Overlay-Style)
   ============================================================================ */

QScrollBar:vertical {{
    background-color: transparent;
    width: 8px;
    margin: 2px 1px 2px 1px;
}}

QScrollBar::handle:vertical {{
    background-color: {c.scrollbar_handle};
    border-radius: 3px;
    min-height: 28px;
}}

QScrollBar::handle:vertical:hover {{
    background-color: {c.scrollbar_handle_hover};
}}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {{
    background: transparent;
    height: 0px;
}}

QScrollBar:horizontal {{
    background-color: transparent;
    height: 8px;
    margin: 1px 2px 1px 2px;
}}

QScrollBar::handle:horizontal {{
    background-color: {c.scrollbar_handle};
    border-radius: 3px;
    min-width: 28px;
}}

QScrollBar::handle:horizontal:hover {{
    background-color: {c.scrollbar_handle_hover};
}}

QScrollBar::add-line:horizontal,
QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal,
QScrollBar::sub-page:horizontal {{
    background: transparent;
    width: 0px;
}}

/* ============================================================================
   Settings Dialog (System Settings Split-Pane) & Cards
   ============================================================================ */

QListWidget#macSettingsSidebar {{
    background-color: {c.surface_primary};
    border: 1px solid {c.separator};
    border-radius: {r.lg}px;
    padding: 6px;
    outline: none;
}}

QListWidget#macSettingsSidebar::item {{
    padding: 8px 12px;
    border-radius: {r.md}px;
    color: {c.text_primary};
    font-size: {ty.body}px;
    font-weight: 500;
    margin-bottom: 2px;
}}

QListWidget#macSettingsSidebar::item:hover:!selected {{
    background-color: {c.toolbar_hover};
}}

QListWidget#macSettingsSidebar::item:selected {{
    background-color: {c.accent};
    color: #FFFFFF;
    font-weight: 600;
}}

QFrame#generalCard,
QFrame#componentCard {{
    background-color: {c.surface_primary};
    border: 1px solid {c.separator};
    border-radius: {r.lg}px;
}}

QFrame#generalCard QLabel,
QFrame#componentCard QLabel {{
    background-color: transparent;
    border: none;
}}

/* ============================================================================
   Status Bar, Menus & Logs
   ============================================================================ */

QStatusBar {{
    background-color: {c.window_bg};
    border-top: 1px solid {c.separator_subtle};
    color: {c.text_secondary};
    font-size: {ty.caption}px;
    padding: 2px 12px;
}}

QMenu {{
    background-color: {c.surface_elevated if is_dark else c.surface_primary};
    border: 1px solid {c.separator};
    border-radius: {r.md}px;
    padding: 4px;
}}

QMenu::item {{
    padding: 5px 20px 5px 12px;
    border-radius: {r.sm}px;
    color: {c.text_primary};
    font-size: {ty.secondary}px;
}}

QMenu::item:selected {{
    background-color: {c.accent};
    color: #FFFFFF;
}}

QMenu::separator {{
    height: 1px;
    background-color: {c.separator_subtle};
    margin: 4px 8px;
}}

QPlainTextEdit#logOutput,
QPlainTextEdit#dialogLogOutput {{
    background-color: {c.log_bg};
    color: {c.log_text};
    font-family: {mono_css};
    font-size: 12px;
    border: 1px solid {c.separator};
    border-radius: {r.md}px;
    padding: 10px;
    selection-background-color: {c.accent_subtle};
    selection-color: {c.text_primary};
}}

QTextEdit#errorTechTextEdit {{
    background-color: {c.log_bg};
    color: {c.text_secondary};
    border: 1px solid {c.separator};
    border-radius: {r.md}px;
    font-family: {mono_css};
    font-size: {ty.mono}px;
    padding: 8px;
}}

/* ============================================================================
   Summary & Error Dialogs
   ============================================================================ */

QLabel#summaryTotalVal {{
    font-weight: 600;
    color: {c.text_primary};
}}

QLabel#summaryCompletedVal {{
    font-weight: 600;
    color: {c.success};
}}

QLabel#summarySkippedVal {{
    font-weight: 600;
    color: {c.text_secondary};
}}

QLabel#summaryFailedVal {{
    font-weight: 600;
    color: {c.error};
}}

QLabel#summaryLyricsVal {{
    font-weight: 600;
    color: {c.warning};
}}

QFrame#summaryLyricsNoticeBox {{
    background-color: {c.warning_subtle};
    border: 1px solid {c.warning_border};
    border-radius: {r.md}px;
}}

QLabel#summaryLyricsNoticeText {{
    color: {c.warning};
    font-size: {ty.secondary}px;
    font-weight: 500;
}}

QLabel#summaryFolderInfo {{
    color: {c.text_secondary};
    font-size: {ty.secondary}px;
    padding: 2px;
}}

QLabel#errorDialogTitle {{
    font-size: {ty.dialog_title}px;
    font-weight: 600;
    color: {c.error};
    background-color: transparent;
}}

QLabel#errorVideoInfoLabel {{
    font-size: {ty.body}px;
    color: {c.text_primary};
}}

QLabel#errorReasonLabel {{
    font-size: {ty.body}px;
    color: {c.text_primary};
}}

QLabel#errorActionLabel {{
    font-size: {ty.body}px;
    color: {c.text_secondary};
}}

QLabel#errorTechMetaLabel {{
    font-size: {ty.caption}px;
    font-weight: 500;
    color: {c.text_secondary};
}}
"""
