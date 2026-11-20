"""
taskbar_progress.py
OS Taskbar / Dock Progress Integration for Channel Harvest.

- Windows: Real-time taskbar icon progress bar using native ITaskbarList3 COM interface.
- macOS:   Native NSDockTile progress bar overlay and badge integration via PyObjC (AppKit),
           safely no-oping when AppKit is unavailable.
"""

import sys
from typing import Optional, Any
from PySide6.QtWidgets import QWidget


class TaskbarProgressManager:
    """
    Manages OS-level taskbar / Dock icon progress bar for a PySide6 top-level window.
    Safely no-ops on unsupported platforms or if native integration is unavailable.
    """

    # Windows TBPFLAG definitions
    TBPF_NOPROGRESS    = 0x00000000
    TBPF_INDETERMINATE = 0x00000001
    TBPF_NORMAL        = 0x00000002
    TBPF_ERROR         = 0x00000004
    TBPF_PAUSED        = 0x00000008

    def __init__(self, window: Optional[QWidget] = None) -> None:
        self._window = window
        self._taskbar: Optional[Any] = None
        self._set_value_fn: Optional[Any] = None
        self._set_state_fn: Optional[Any] = None
        self._dock_tile: Optional[Any] = None
        self._dock_progress_indicator: Optional[Any] = None
        self._is_dock_mode: bool = False
        self._current_state = self.TBPF_NOPROGRESS
        self._last_completed: int = 0
        self._last_total: int = 100
        self._is_available = False

        if sys.platform == "win32":
            self._init_com()
        elif sys.platform == "darwin":
            self._init_dock()

    def _init_com(self) -> None:
        """Initializes the ITaskbarList3 COM interface via ctypes."""
        if sys.platform != "win32":
            return

        try:
            import ctypes
            from ctypes import wintypes, byref, c_void_p, POINTER, Structure, c_int, c_ulonglong, WINFUNCTYPE

            class GUID(Structure):
                _fields_ = [
                    ("Data1", wintypes.DWORD),
                    ("Data2", wintypes.WORD),
                    ("Data3", wintypes.WORD),
                    ("Data4", wintypes.BYTE * 8),
                ]

            ole32 = ctypes.windll.ole32
            # Initialize COM in single-threaded / apartment mode
            ole32.CoInitialize(None)

            clsid = GUID()
            iid = GUID()
            # CLSID_TaskbarList: {56FDF344-FD6D-11d0-958A-006097C9A090}
            ole32.IIDFromString("{56FDF344-FD6D-11D0-958A-006097C9A090}", byref(clsid))
            # IID_ITaskbarList3: {EA1AFB91-9E28-4B86-90E9-9E9F8A5EEFAF}
            ole32.IIDFromString("{EA1AFB91-9E28-4B86-90E9-9E9F8A5EEFAF}", byref(iid))

            p_taskbar = c_void_p()
            CLSCTX_INPROC_SERVER = 1
            hr = ole32.CoCreateInstance(byref(clsid), None, CLSCTX_INPROC_SERVER, byref(iid), byref(p_taskbar))
            if hr != 0 or not p_taskbar.value:
                return

            self._taskbar = p_taskbar
            vtable = ctypes.cast(p_taskbar, POINTER(POINTER(c_void_p))).contents

            # VTable Index 3: HrInit(this)
            try:
                hr_init_fn = WINFUNCTYPE(c_int, c_void_p)(vtable[3])
                hr_init_fn(self._taskbar)
            except Exception:
                pass

            # VTable Index 9: SetProgressValue(this, hwnd, completed, total)
            self._set_value_fn = WINFUNCTYPE(
                c_int, c_void_p, wintypes.HWND, c_ulonglong, c_ulonglong
            )(vtable[9])

            # VTable Index 10: SetProgressState(this, hwnd, flags)
            self._set_state_fn = WINFUNCTYPE(
                c_int, c_void_p, wintypes.HWND, c_int
            )(vtable[10])

            self._is_available = True
        except Exception:
            self._taskbar = None
            self._set_value_fn = None
            self._set_state_fn = None
            self._is_available = False

    def _init_dock(self) -> None:
        """Initializes macOS NSDockTile progress overlay via AppKit (PyObjC)."""
        if sys.platform != "darwin":
            return
        try:
            import AppKit  # type: ignore

            ns_app = AppKit.NSApplication.sharedApplication()
            dock_tile = ns_app.dockTile() if ns_app else None
            if dock_tile is None:
                return

            self._dock_tile = dock_tile
            self._is_dock_mode = True
            self._is_available = True
        except Exception:
            self._dock_tile = None
            self._dock_progress_indicator = None
            self._is_dock_mode = False
            self._is_available = False

    def _update_dock_tile(self) -> None:
        """Renders native macOS Dock progress indicator overlay onto NSDockTile."""
        if not self._is_dock_mode or self._dock_tile is None:
            return
        try:
            import AppKit  # type: ignore
            import Foundation  # type: ignore

            if self._current_state == self.TBPF_NOPROGRESS:
                self._dock_tile.setContentView_(None)
                self._dock_tile.display()
                self._dock_progress_indicator = None
                return

            ns_app = AppKit.NSApplication.sharedApplication()
            tile_size = self._dock_tile.size()
            w = float(getattr(tile_size, "width", 128.0) or 128.0)
            h = float(getattr(tile_size, "height", 128.0) or 128.0)

            container = AppKit.NSView.alloc().initWithFrame_(Foundation.NSMakeRect(0, 0, w, h))
            icon_img = ns_app.applicationIconImage()
            if icon_img is not None:
                img_view = AppKit.NSImageView.alloc().initWithFrame_(Foundation.NSMakeRect(0, 0, w, h))
                img_view.setImage_(icon_img)
                container.addSubview_(img_view)

            bar_h = max(10.0, h * 0.11)
            pad_x = max(8.0, w * 0.08)
            bar_y = max(6.0, h * 0.06)
            bar_w = max(20.0, w - 2.0 * pad_x)

            indicator = AppKit.NSProgressIndicator.alloc().initWithFrame_(
                Foundation.NSMakeRect(pad_x, bar_y, bar_w, bar_h)
            )
            indicator.setStyle_(AppKit.NSProgressIndicatorStyleBar)
            indicator.setIndeterminate_(self._current_state == self.TBPF_INDETERMINATE)
            indicator.setMinValue_(0.0)
            indicator.setMaxValue_(float(max(1, self._last_total)))
            indicator.setDoubleValue_(float(self._last_completed))
            container.addSubview_(indicator)

            self._dock_progress_indicator = indicator
            self._dock_tile.setContentView_(container)
            self._dock_tile.display()
        except Exception:
            pass

    def set_badge(self, text: Optional[str] = None) -> None:
        """Sets or clears the macOS Dock icon badge label (safe no-op on Windows)."""
        if not self._is_dock_mode or self._dock_tile is None:
            return
        try:
            self._dock_tile.setBadgeLabel_(text or "")
        except Exception:
            pass

    @property
    def is_available(self) -> bool:
        """Returns True if OS Taskbar / Dock progress integration is active."""
        return self._is_available

    def set_window(self, window: QWidget) -> None:
        """Assigns the parent window."""
        self._window = window

    def _get_hwnd(self) -> int:
        """Resolves the Win32 HWND from the assigned QWidget."""
        if self._window is None:
            return 0
        try:
            return int(self._window.winId())
        except Exception:
            return 0

    def set_progress(self, completed: int, total: int = 100) -> None:
        """
        Updates the taskbar / Dock progress bar value.
        If the current state is not NORMAL (e.g. NOPROGRESS), it activates NORMAL state.
        """
        if not self._is_available:
            return

        clamped_total = max(1, int(total))
        clamped_completed = max(0, min(clamped_total, int(completed)))
        self._last_completed = clamped_completed
        self._last_total = clamped_total

        if self._is_dock_mode:
            self._current_state = self.TBPF_NORMAL
            self._update_dock_tile()
            return

        hwnd = self._get_hwnd()
        if not hwnd:
            return

        try:
            if self._current_state != self.TBPF_NORMAL:
                self._current_state = self.TBPF_NORMAL
                self._set_state_fn(self._taskbar, hwnd, self.TBPF_NORMAL)

            self._set_value_fn(self._taskbar, hwnd, clamped_completed, clamped_total)
        except Exception:
            pass

    def set_state(self, state: int) -> None:
        """Sets the taskbar / Dock progress state directly using TBPFLAG values."""
        if not self._is_available:
            return

        if self._is_dock_mode:
            self._current_state = state
            self._update_dock_tile()
            return

        hwnd = self._get_hwnd()
        if not hwnd:
            return

        try:
            self._current_state = state
            self._set_state_fn(self._taskbar, hwnd, state)
            if state in (self.TBPF_NORMAL, self.TBPF_PAUSED, self.TBPF_ERROR) and self._last_total > 0:
                self._set_value_fn(self._taskbar, hwnd, self._last_completed, self._last_total)
        except Exception:
            pass

    def pause(self) -> None:
        """Switches the taskbar / Dock progress bar to paused state."""
        self.set_state(self.TBPF_PAUSED)

    def resume(self) -> None:
        """Restores the taskbar / Dock progress bar to active normal state."""
        self.set_state(self.TBPF_NORMAL)

    def clear(self) -> None:
        """Removes the progress bar (and badge on macOS) from the taskbar / Dock icon."""
        if not self._is_available:
            return

        if self._is_dock_mode:
            self._current_state = self.TBPF_NOPROGRESS
            self._update_dock_tile()
            self.set_badge("")
            return

        hwnd = self._get_hwnd()
        if not hwnd:
            return

        try:
            self._current_state = self.TBPF_NOPROGRESS
            self._set_state_fn(self._taskbar, hwnd, self.TBPF_NOPROGRESS)
        except Exception:
            pass
