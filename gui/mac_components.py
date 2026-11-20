"""
gui/mac_components.py
Reusable macOS-native styled UI components and SVG iconography for Channel Harvest.

All styling is derived from gui.design_tokens rather than hardcoded per-widget colors.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QStyle,
    QStyleOptionViewItem,
    QStyledItemDelegate,
    QVBoxLayout,
    QWidget,
)

from gui.design_tokens import get_tokens


def format_mac_section_title(text: str) -> str:
    """
    Formats all-caps English section labels (e.g. 'ADDITIONAL ASSETS') into clean
    macOS Title Case ('Additional Assets') without altering non-Latin translations.
    """
    raw = (text or "").strip()
    if not raw:
        return raw
    # Only normalize pure ASCII all-caps headings
    if raw.isascii() and any(ch.isalpha() for ch in raw) and raw == raw.upper():
        return " ".join(w.capitalize() for w in raw.split())
    return raw


def render_svg_icon(svg: str, size: int = 20) -> QIcon:
    """Renders an inline SVG string into a crisp QIcon."""
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    renderer.render(painter)
    painter.end()
    return QIcon(pix)


def render_svg_pixmap(svg: str, size: int = 44) -> QPixmap:
    """Renders an inline SVG string into a crisp QPixmap."""
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    renderer.render(painter)
    painter.end()
    return pix


def get_search_icon(is_dark: bool) -> QIcon:
    """Subtle monochrome magnifying glass icon for search inputs."""
    color = get_tokens(is_dark).colors.text_tertiary
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">'
        f'<circle cx="11" cy="11" r="7"/>'
        f'<line x1="20" y1="20" x2="16.2" y2="16.2"/>'
        f'</svg>'
    )
    return render_svg_icon(svg, size=16)


def get_empty_media_pixmap(is_dark: bool) -> QPixmap:
    """Subtle native-style monochrome media stack icon for the empty media state."""
    color = get_tokens(is_dark).colors.text_tertiary
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">'
        f'<rect x="2.5" y="4.5" width="19" height="15" rx="3"/>'
        f'<polygon points="10 9.5 15.5 12 10 14.5 10 9.5" fill="{color}" fill-opacity="0.22"/>'
        f'</svg>'
    )
    return render_svg_pixmap(svg, size=44)


class SectionHeader(QLabel):
    """
    Restrained macOS section title label.
    Renders ASCII all-caps headings in Title Case while preserving underlying text()
    when preserve_raw_text=True (for i18n/test compatibility).
    """

    def __init__(
        self,
        text: str = "",
        parent: Optional[QWidget] = None,
        object_name: str = "sectionHeader",
        preserve_raw_text: bool = False,
    ):
        self._preserve_raw = preserve_raw_text
        super().__init__(text if preserve_raw_text else format_mac_section_title(text), parent)
        self.setObjectName(object_name)

    def paintEvent(self, event) -> None:
        if not self._preserve_raw:
            super().paintEvent(event)
            return
        from PySide6.QtWidgets import QStyleOption
        painter = QPainter(self)
        opt = QStyleOption()
        opt.initFrom(self)
        display = format_mac_section_title(self.text())
        self.style().drawItemText(
            painter,
            self.contentsRect(),
            int(self.alignment()) | Qt.AlignmentFlag.AlignVCenter,
            self.palette(),
            self.isEnabled(),
            display,
            self.foregroundRole(),
        )
        painter.end()


class SettingsGroup(QFrame):
    """Subtle grouped surface container with consistent padding and hairline border."""

    def __init__(self, parent: Optional[QWidget] = None, object_name: str = "subSectionCard"):
        super().__init__(parent)
        self.setObjectName(object_name)


class PrimaryButton(QPushButton):
    """macOS accent primary action button."""

    def __init__(self, text: str = "", parent: Optional[QWidget] = None, object_name: str = "primaryButton"):
        super().__init__(text, parent)
        self.setObjectName(object_name)
        self.setMinimumHeight(30)


class SecondaryButton(QPushButton):
    """Restrained macOS secondary action button."""

    def __init__(self, text: str = "", parent: Optional[QWidget] = None, object_name: str = "secondaryButton"):
        super().__init__(text, parent)
        self.setObjectName(object_name)
        self.setMinimumHeight(30)


class NativeStyleDropdown(QComboBox):
    """macOS-proportioned combo box."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setMinimumHeight(28)


class NativeStyleCheckbox(QCheckBox):
    """macOS-proportioned checkbox."""

    def __init__(self, text: str = "", parent: Optional[QWidget] = None):
        super().__init__(text, parent)
        self.setMinimumHeight(24)


class NativeStyleTextField(QLineEdit):
    """macOS-proportioned single-line text field."""

    def __init__(self, placeholder: str = "", parent: Optional[QWidget] = None):
        super().__init__(parent)
        if placeholder:
            self.setPlaceholderText(placeholder)
        self.setMinimumHeight(30)


class ProgressIndicator(QProgressBar):
    """Refined thin macOS progress track."""

    def __init__(self, height: int = 5, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setTextVisible(False)
        self.setFixedHeight(height)


class EmptyState(QWidget):
    """Polished neutral empty-state view with subtle media icon, title, and guidance."""

    def __init__(self, title: str = "", subtitle: str = "", is_dark: bool = True, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("emptyStateWidget")

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(6)
        layout.setContentsMargins(24, 24, 24, 24)

        self.icon_label = QLabel()
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_label.setPixmap(get_empty_media_pixmap(is_dark))
        layout.addWidget(self.icon_label)

        layout.addSpacing(4)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("emptyStateTitle")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.title_label)

        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setObjectName("emptyStateSubtitle")
        self.subtitle_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.subtitle_label.setWordWrap(True)
        layout.addWidget(self.subtitle_label)

    def update_theme(self, is_dark: bool) -> None:
        self.icon_label.setPixmap(get_empty_media_pixmap(is_dark))


class MacTitleCaseDelegate(QStyledItemDelegate):
    """
    Renders ASCII ALL-CAPS sidebar labels in clean Title Case visually while
    preserving the underlying QListWidgetItem.text() for i18n/unit-test parity.
    """

    def initStyleOption(self, option: QStyleOptionViewItem, index) -> None:
        super().initStyleOption(option, index)
        if option.text:
            option.text = format_mac_section_title(option.text)
        # Remove focus dotted rectangle on macOS sidebar
        option.state &= ~QStyle.StateFlag.State_HasFocus
