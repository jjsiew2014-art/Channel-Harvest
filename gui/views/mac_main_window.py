"""
gui/views/mac_main_window.py
macOS Native Design System MainWindow layout builder for Channel Harvest.

Layout architecture:
- Native global QMenuBar (Preferences Cmd+,, Open Folder Cmd+O, Activity Log Cmd+L, Toggle Inspector Cmd+I)
- Unified Title/Toolbar (Platform selector | URL PasteAwareLineEdit | Scan | Inspector | Log | Settings)
- Horizontal Master-Inspector QSplitter:
  * Left:  Source Title strip + expansive VideoTableWidget workspace
  * Right: Collapsible Inspector sidebar with Save-To card, unified scrollable settings cards
           (Media, Additional Assets, File Organization), and sticky primary/secondary action controls
- Bottom refined Progress Footer (Current Media + Overall Queue)
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QGuiApplication, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStatusBar,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from core.i18n import tr
from gui.design_tokens import get_tokens
from gui.mac_components import format_mac_section_title, render_svg_icon
from gui.styles import ThemeManager

if TYPE_CHECKING:
    from gui.main_window import MainWindow


def _get_sidebar_icon(is_open: bool = True) -> QIcon:
    c = get_tokens(ThemeManager.is_dark()).colors
    color = c.accent if is_open else c.text_secondary
    fill_opacity = "0.24" if is_open else "0.0"
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        f'<rect x="3" y="4" width="18" height="16" rx="3"/>'
        f'<rect x="14" y="4" width="7" height="16" rx="2" fill="{color}" fill-opacity="{fill_opacity}" stroke="none"/>'
        f'<line x1="14" y1="4" x2="14" y2="20"/>'
        f'</svg>'
    )
    return render_svg_icon(svg, size=20)


def _apply_mac_card_spacing(layout: QLayout) -> None:
    """Applies comfortable macOS spacing and responsive combo/checkbox sizing inside inspector cards."""
    if isinstance(layout, QGridLayout):
        layout.setVerticalSpacing(6)
        layout.setHorizontalSpacing(10)
    elif isinstance(layout, QVBoxLayout):
        if layout.spacing() > 2:
            layout.setSpacing(8)
    for idx in range(layout.count()):
        item = layout.itemAt(idx)
        widget = item.widget()
        if isinstance(widget, QCheckBox) and widget.minimumHeight() < 24:
            widget.setMinimumHeight(24)
        elif isinstance(widget, QComboBox):
            widget.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            widget.setMinimumContentsLength(6)
            widget.setMinimumWidth(0)
            widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sub = item.layout()
        if sub is not None:
            _apply_mac_card_spacing(sub)


def _wrap_scroll(widget: QWidget) -> QScrollArea:
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setObjectName("macInspectorScroll")
    scroll.setWidget(widget)
    return scroll


def _setup_macos_menubar(window: "MainWindow") -> None:
    menubar = window.menuBar()
    menubar.clear()

    # Application menu (Qt merges PreferencesRole into the macOS App Menu)
    app_menu = menubar.addMenu("Channel Harvest")
    act_settings = QAction(tr("settings_tooltip"), window)
    act_settings.setShortcut(QKeySequence("Ctrl+,"))
    act_settings.setMenuRole(QAction.MenuRole.PreferencesRole)
    act_settings.triggered.connect(window._on_settings_clicked)
    app_menu.addAction(act_settings)

    # File menu
    file_menu = menubar.addMenu("File")
    act_paste_scan = QAction("Paste URL && Scan", window)
    act_paste_scan.setShortcut(QKeySequence("Ctrl+Shift+V"))
    act_paste_scan.triggered.connect(lambda: _paste_and_scan(window))
    file_menu.addAction(act_paste_scan)

    act_choose_folder = QAction(tr("browse"), window)
    act_choose_folder.triggered.connect(window._on_browse_clicked)
    file_menu.addAction(act_choose_folder)

    act_open_folder = QAction(tr("btn_open_folder"), window)
    act_open_folder.setShortcut(QKeySequence("Ctrl+O"))
    act_open_folder.triggered.connect(window._on_open_folder_clicked)
    file_menu.addAction(act_open_folder)

    # Queue menu
    queue_menu = menubar.addMenu("Queue")
    act_start = QAction("Start Download", window)
    act_start.setShortcut(QKeySequence("Ctrl+Return"))
    act_start.triggered.connect(lambda: window.download_btn.click() if window.download_btn.isEnabled() else None)
    queue_menu.addAction(act_start)

    act_pause = QAction(tr("btn_pause"), window)
    act_pause.triggered.connect(lambda: window.pause_btn.click() if window.pause_btn.isEnabled() else None)
    queue_menu.addAction(act_pause)

    act_resume = QAction(tr("btn_resume"), window)
    act_resume.triggered.connect(lambda: window.resume_btn.click() if window.resume_btn.isEnabled() else None)
    queue_menu.addAction(act_resume)

    act_cancel = QAction(tr("btn_cancel"), window)
    act_cancel.triggered.connect(lambda: window.cancel_btn.click() if window.cancel_btn.isEnabled() else None)
    queue_menu.addAction(act_cancel)

    queue_menu.addSeparator()
    act_toggle_inspector = QAction("Toggle Inspector", window)
    act_toggle_inspector.setShortcut(QKeySequence("Ctrl+I"))
    act_toggle_inspector.triggered.connect(lambda: window.inspector_toggle_btn.click())
    queue_menu.addAction(act_toggle_inspector)

    # Window menu
    win_menu = menubar.addMenu("Window")
    act_log = QAction(tr("btn_activity_log_tooltip"), window)
    act_log.setShortcut(QKeySequence("Ctrl+L"))
    act_log.triggered.connect(window._on_activity_log_clicked)
    win_menu.addAction(act_log)

    act_min = QAction("Minimize", window)
    act_min.setShortcut(QKeySequence("Ctrl+M"))
    act_min.triggered.connect(window.showMinimized)
    win_menu.addAction(act_min)

    window._mac_menu_actions = {
        "settings": act_settings,
        "open_folder": act_open_folder,
        "choose_folder": act_choose_folder,
        "pause": act_pause,
        "resume": act_resume,
        "cancel": act_cancel,
        "log": act_log,
    }


def _paste_and_scan(window: "MainWindow") -> None:
    cb = QGuiApplication.clipboard()
    if cb:
        text = cb.text().strip()
        if text:
            window.url_input.setText(text)
            window._on_scan_clicked()


def build_macos_main_window_ui(window: "MainWindow") -> None:
    """Builds the native macOS layout on MainWindow while preserving every shared widget attribute."""
    try:
        window.setUnifiedTitleAndToolBarOnMac(True)
    except Exception:
        pass

    _setup_macos_menubar(window)

    # -------------------------------------------------------------------------
    # 1. Unified Toolbar (Platform + URL + Scan + Inspector + Log + Settings)
    # -------------------------------------------------------------------------
    toolbar = QToolBar("Main Toolbar", window)
    toolbar.setObjectName("macUnifiedToolbar")
    toolbar.setMovable(False)
    toolbar.setFloatable(False)
    toolbar.setIconSize(QSize(16, 16))
    window.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)
    window._mac_toolbar = toolbar

    tb_container = QWidget()
    tb_container.setObjectName("macToolbarContainer")
    tb_layout = QHBoxLayout(tb_container)
    tb_layout.setContentsMargins(10, 6, 10, 6)
    tb_layout.setSpacing(8)

    window._create_platform_selector()
    window.platform_label.setVisible(False)
    window.platform_combo.setMinimumWidth(128)
    window.platform_combo.setFixedHeight(30)
    tb_layout.addWidget(window.platform_combo)

    window._create_url_controls()
    window.url_label.setVisible(False)
    window.url_input.setObjectName("macToolbarUrlInput")
    window.url_input.setFixedHeight(30)
    tb_layout.addWidget(window.url_input, stretch=1)

    tb_layout.addWidget(window.scan_spinner, alignment=Qt.AlignmentFlag.AlignCenter)

    window.scan_btn.setFixedHeight(30)
    window.scan_btn.setMinimumWidth(104)
    tb_layout.addWidget(window.scan_btn)

    sep = QFrame()
    sep.setFrameShape(QFrame.Shape.VLine)
    sep.setObjectName("macToolbarSeparator")
    sep.setFixedHeight(18)
    tb_layout.addWidget(sep)

    window.inspector_toggle_btn = QPushButton()
    window.inspector_toggle_btn.setObjectName("macToolbarIconButton")
    window.inspector_toggle_btn.setCheckable(True)
    window.inspector_toggle_btn.setChecked(True)
    window.inspector_toggle_btn.setIcon(_get_sidebar_icon(True))
    window.inspector_toggle_btn.setIconSize(QSize(16, 16))
    window.inspector_toggle_btn.setFixedSize(30, 30)
    window.inspector_toggle_btn.setToolTip("Toggle Inspector (Cmd+I)")
    window.inspector_toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    tb_layout.addWidget(window.inspector_toggle_btn)

    window._create_header_utility_buttons()
    window.activity_log_btn.setObjectName("macToolbarIconButton")
    window.activity_log_btn.setFixedSize(30, 30)
    window.settings_btn.setObjectName("macToolbarIconButton")
    window.settings_btn.setFixedSize(30, 30)
    tb_layout.addWidget(window.activity_log_btn)
    tb_layout.addWidget(window.settings_btn)

    toolbar.addWidget(tb_container)

    # -------------------------------------------------------------------------
    # 2. Central Container: Splitter (Video Table + Right Inspector) + Progress Footer
    # -------------------------------------------------------------------------
    central_root = QWidget()
    central_root.setObjectName("macCentralRoot")
    window.setCentralWidget(central_root)

    root_layout = QVBoxLayout(central_root)
    root_layout.setContentsMargins(12, 10, 12, 10)
    root_layout.setSpacing(10)

    splitter = QSplitter(Qt.Orientation.Horizontal)
    splitter.setObjectName("macMainSplitter")
    splitter.setHandleWidth(8)
    splitter.setChildrenCollapsible(False)
    window._mac_splitter = splitter

    # Left: Source Title strip + Expansive VideoTableWidget
    left_pane = QFrame()
    left_pane.setObjectName("macWorkspaceCard")
    left_layout = QVBoxLayout(left_pane)
    left_layout.setContentsMargins(12, 12, 12, 12)
    left_layout.setSpacing(10)

    window._create_video_list_widgets()
    left_layout.addWidget(window.source_title_card)
    left_layout.addWidget(window.video_table, stretch=1)
    splitter.addWidget(left_pane)

    # Right: Collapsible Inspector Sidebar
    inspector = QFrame()
    inspector.setObjectName("macInspectorPanel")
    inspector.setMinimumWidth(356)
    inspector.setMaximumWidth(460)
    window._mac_inspector_panel = inspector

    insp_layout = QVBoxLayout(inspector)
    insp_layout.setContentsMargins(12, 12, 12, 12)
    insp_layout.setSpacing(10)

    # Save-To card
    save_to_card = QFrame()
    save_to_card.setObjectName("macSaveToCard")
    save_to_layout = QVBoxLayout(save_to_card)
    save_to_layout.setContentsMargins(12, 10, 12, 10)
    save_to_layout.setSpacing(0)
    dest_layout = window._create_destination_bar()
    save_to_layout.addLayout(dest_layout)
    insp_layout.addWidget(save_to_card)

    # Unified single-scroll Inspector containing 3 cards (Media, Additional Assets, File Organization)
    cards_container = QWidget()
    cards_container.setObjectName("macInspectorUnifiedContainer")
    cards_layout = QVBoxLayout(cards_container)
    cards_layout.setContentsMargins(0, 0, 4, 2)
    cards_layout.setSpacing(10)

    media_card = window._create_media_card()
    assets_card = window._create_assets_card()
    org_card = window._create_org_card()
    for card in (media_card, assets_card, org_card):
        card.setObjectName("macInspectorCardInner")
        card_layout = card.layout()
        if card_layout is not None:
            card_layout.setContentsMargins(14, 12, 14, 12)
            _apply_mac_card_spacing(card_layout)
        cards_layout.addWidget(card)
    cards_layout.addStretch(1)

    insp_layout.addWidget(_wrap_scroll(cards_container), stretch=1)

    # Sticky Action Footer inside Inspector
    action_footer = QFrame()
    action_footer.setObjectName("macActionFooter")
    af_layout = QVBoxLayout(action_footer)
    af_layout.setContentsMargins(0, 10, 0, 0)
    af_layout.setSpacing(8)

    window._create_action_buttons()
    window.download_btn.setFixedHeight(34)
    af_layout.addWidget(window.download_btn)

    sec_grid = QGridLayout()
    sec_grid.setContentsMargins(0, 0, 0, 0)
    sec_grid.setHorizontalSpacing(8)
    sec_grid.setVerticalSpacing(6)
    for sec_btn in (window.pause_btn, window.resume_btn, window.cancel_btn, window.open_folder_btn):
        sec_btn.setFixedHeight(30)
    sec_grid.addWidget(window.pause_btn, 0, 0)
    sec_grid.addWidget(window.resume_btn, 0, 1)
    sec_grid.addWidget(window.cancel_btn, 1, 0)
    sec_grid.addWidget(window.open_folder_btn, 1, 1)
    sec_grid.setColumnStretch(0, 1)
    sec_grid.setColumnStretch(1, 1)
    af_layout.addLayout(sec_grid)
    insp_layout.addWidget(action_footer)

    splitter.addWidget(inspector)
    splitter.setStretchFactor(0, 7)
    splitter.setStretchFactor(1, 3)
    splitter.setSizes([790, 386])

    def _toggle_inspector(checked: bool) -> None:
        inspector.setVisible(checked)
        window.inspector_toggle_btn.setIcon(_get_sidebar_icon(checked))
        if hasattr(window, "settings_manager") and not getattr(window, "_loading_settings", False):
            window.settings_manager.set("mac_inspector_visible", bool(checked))

    window.inspector_toggle_btn.toggled.connect(_toggle_inspector)
    saved_insp_vis = bool(window.settings_manager.get("mac_inspector_visible", True)) if hasattr(window, "settings_manager") else True
    if not saved_insp_vis:
        window.inspector_toggle_btn.setChecked(False)
    root_layout.addWidget(splitter, stretch=1)

    # -------------------------------------------------------------------------
    # 3. Bottom Compact Progress Footer
    # -------------------------------------------------------------------------
    progress_footer = QFrame()
    progress_footer.setObjectName("macProgressFooter")
    pf_layout = QVBoxLayout(progress_footer)
    pf_layout.setContentsMargins(14, 10, 14, 10)
    pf_layout.setSpacing(6)

    window._create_progress_widgets()
    top_row = QHBoxLayout()
    top_row.setSpacing(12)
    top_row.addWidget(window.current_video_label, stretch=1)
    top_row.addWidget(window.item_stats_label)
    pf_layout.addLayout(top_row)

    window.current_progress_bar.setFixedHeight(6)
    window.current_progress_bar.setTextVisible(False)
    pf_layout.addWidget(window.current_progress_bar)

    queue_row = QHBoxLayout()
    queue_row.setSpacing(10)
    queue_row.addWidget(window.queue_label)
    queue_row.addWidget(window.speed_label)
    queue_row.addWidget(window.eta_label)
    queue_row.addStretch()
    queue_row.addWidget(window.queue_stats_label)
    pf_layout.addLayout(queue_row)

    window.overall_progress_bar.setFixedHeight(5)
    window.overall_progress_bar.setTextVisible(False)
    pf_layout.addWidget(window.overall_progress_bar)

    root_layout.addWidget(progress_footer, stretch=0)

    # In-memory activity log state & Status Bar (shared contract)
    window._log_history = []
    window.log_output = QPlainTextEdit()
    window._activity_log_dialog = None

    window.status_bar = QStatusBar()
    window.status_bar.setSizeGripEnabled(False)
    window.setStatusBar(window.status_bar)
    window.status_bar.showMessage(tr("status_ready"))

    # Avoid activating InputMethodKit on url_input before the window is shown
    window.setFocus()


def retranslate_macos_chrome(window: "MainWindow") -> None:
    """Refreshes macOS-specific toolbar, menu bar, and clean title-case headers on language change."""
    acts = getattr(window, "_mac_menu_actions", None)
    if acts:
        acts["settings"].setText(tr("settings_tooltip"))
        acts["open_folder"].setText(tr("btn_open_folder"))
        acts["choose_folder"].setText(tr("browse"))
        acts["pause"].setText(tr("btn_pause"))
        acts["resume"].setText(tr("btn_resume"))
        acts["cancel"].setText(tr("btn_cancel"))
        acts["log"].setText(tr("btn_activity_log_tooltip"))

    # Normalize all-caps English section headers to refined Title Case on macOS
    for attr in ("source_title_badge", "media_title", "assets_title", "info_header", "org_title"):
        lbl = getattr(window, attr, None)
        if isinstance(lbl, QLabel):
            lbl.setText(format_mac_section_title(lbl.text()))


def update_macos_chrome_icons(window: "MainWindow") -> None:
    """Refreshes macOS-specific toolbar and video table icons on theme switch."""
    if hasattr(window, "inspector_toggle_btn"):
        window.inspector_toggle_btn.setIcon(_get_sidebar_icon(window.inspector_toggle_btn.isChecked()))
    if hasattr(window, "video_table") and hasattr(window.video_table, "update_theme"):
        window.video_table.update_theme()
