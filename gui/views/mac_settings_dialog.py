"""
gui/views/mac_settings_dialog.py
macOS System Settings-style split-pane layout builder for SettingsDialog.

Organizes the shared SettingsDialog section widgets into a native macOS sidebar +
QStackedWidget navigation layout without duplicating any underlying form controls.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Dict

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.i18n import tr
from gui.mac_components import MacTitleCaseDelegate

if TYPE_CHECKING:
    from gui.settings_dialog import SettingsDialog


def _make_scroll_page(*widgets: QWidget) -> QScrollArea:
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setObjectName("macSettingsPageScroll")

    container = QWidget()
    container.setStyleSheet("background-color: transparent;")
    layout = QVBoxLayout(container)
    layout.setContentsMargins(14, 6, 14, 14)
    layout.setSpacing(14)
    for w in widgets:
        layout.addWidget(w)
    layout.addStretch(1)

    scroll.setWidget(container)
    return scroll


def build_macos_settings_layout(
    dialog: "SettingsDialog",
    header_layout: QHBoxLayout,
    sections: Dict[str, QWidget],
    footer_layout: QHBoxLayout,
) -> None:
    """Builds a macOS System Settings sidebar + stacked-page layout around shared section widgets."""
    dialog.setMaximumSize(16777215, 16777215)
    dialog.resize(840, 730)
    dialog.setMinimumSize(740, 540)

    root_layout = QVBoxLayout(dialog)
    root_layout.setContentsMargins(18, 16, 18, 16)
    root_layout.setSpacing(12)

    root_layout.addLayout(header_layout)
    root_layout.addWidget(dialog._create_divider())

    body_layout = QHBoxLayout()
    body_layout.setContentsMargins(0, 0, 0, 0)
    body_layout.setSpacing(14)

    sidebar = QListWidget()
    sidebar.setObjectName("macSettingsSidebar")
    sidebar.setFixedWidth(182)
    sidebar.setFrameShape(QFrame.Shape.NoFrame)
    sidebar.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    sidebar.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    sidebar.setItemDelegate(MacTitleCaseDelegate(sidebar))

    stack = QStackedWidget()
    stack.setObjectName("macSettingsStack")

    # 4 clean macOS System Settings categories composed from the 6 shared sections
    stack.addWidget(_make_scroll_page(sections["general"], sections["appearance"]))
    stack.addWidget(_make_scroll_page(sections["auth"]))
    stack.addWidget(_make_scroll_page(sections["runtime"]))
    stack.addWidget(_make_scroll_page(sections["diagnostics"], sections["data"]))

    item_general = QListWidgetItem()
    item_auth = QListWidgetItem()
    item_runtime = QListWidgetItem()
    item_diag = QListWidgetItem()
    for item in (item_general, item_auth, item_runtime, item_diag):
        sidebar.addItem(item)

    sidebar.currentRowChanged.connect(stack.setCurrentIndex)
    sidebar.setCurrentRow(0)

    body_layout.addWidget(sidebar)
    body_layout.addWidget(stack, stretch=1)
    root_layout.addLayout(body_layout, stretch=1)

    root_layout.addWidget(dialog._create_divider())
    root_layout.addLayout(footer_layout)

    dialog._mac_sidebar = sidebar
    dialog._mac_sidebar_items = (item_general, item_auth, item_runtime, item_diag)
    retranslate_macos_settings_sidebar(dialog)


def retranslate_macos_settings_sidebar(dialog: "SettingsDialog") -> None:
    """Updates macOS Settings sidebar labels on language change."""
    items = getattr(dialog, "_mac_sidebar_items", None)
    if items:
        item_general, item_auth, item_runtime, item_diag = items
        item_general.setText(tr("settings_general"))
        item_auth.setText(tr("settings_auth"))
        item_runtime.setText(tr("runtime_manager_title"))
        item_diag.setText(tr("diagnostic_report_title"))
