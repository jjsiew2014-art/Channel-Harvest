"""
core/os_compat/__init__.py
Platform Abstraction Layer (PAL) for Channel Harvest.

Centralizes OS-specific behaviors across Windows (win32) and macOS (darwin / Apple Silicon),
keeping business logic and UI controllers platform-agnostic while preserving full backward
compatibility on Windows.
"""

from __future__ import annotations

import platform
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from core.os_compat import macos as _macos_impl
from core.os_compat import win32 as _win32_impl


def is_windows() -> bool:
    """Returns True when running on Windows."""
    return sys.platform == "win32"


def is_macos() -> bool:
    """Returns True when running on macOS (Darwin)."""
    return sys.platform == "darwin"


def is_apple_silicon() -> bool:
    """Returns True when running natively on Apple Silicon (arm64 / aarch64)."""
    return is_macos() and platform.machine().lower() in ("arm64", "aarch64")


def executable_name(base_name: str) -> str:
    """
    Normalizes an executable filename for the current OS.
    Examples:
        executable_name("ffmpeg") -> "ffmpeg.exe" on Windows, "ffmpeg" on macOS/POSIX.
        executable_name("ffmpeg.exe") -> "ffmpeg.exe" on Windows, "ffmpeg" on macOS/POSIX.
    """
    stem = base_name[:-4] if base_name.lower().endswith(".exe") else base_name
    return f"{stem}.exe" if is_windows() else stem


def _backend():
    if is_macos():
        return _macos_impl
    return _win32_impl


def get_app_data_dir_candidates() -> Tuple[Path, Optional[Path]]:
    """Returns (primary_app_data_dir, optional_legacy_migration_dir)."""
    return _backend().get_app_data_dir_candidates()


def get_temp_dir_candidates(app_data_dir: Path) -> List[Path]:
    """Returns ordered candidate temporary directories for the current OS."""
    return _backend().get_temp_dir_candidates(app_data_dir)


def get_protected_system_roots() -> Set[Path]:
    """Returns resolved system-protected directories that must never be used as cwd/temp/output."""
    return _backend().get_protected_system_roots()


def get_extra_binary_search_dirs(binary_base: str) -> List[Path]:
    """Returns OS-specific extra search directories for external CLI tools (ffmpeg, deno, etc.)."""
    return _backend().get_extra_binary_search_dirs(binary_base)


def open_directory(path: Path) -> None:
    """Opens a directory in the native file manager (Windows Explorer / macOS Finder)."""
    _backend().open_directory(path)


def reveal_in_file_manager(path: Path) -> None:
    """Reveals a file (or opens a directory) in the native file manager."""
    _backend().reveal_in_file_manager(path)


def kill_process_tree(
    parent_pid: Optional[int] = None,
    targets: Optional[Tuple[str, ...]] = None,
) -> None:
    """Terminates descendant media child processes spawned by this application."""
    _backend().kill_process_tree(parent_pid=parent_pid, targets=targets)


def is_process_elevated() -> bool:
    """Returns True if the current process is running with elevated privileges (Admin/root)."""
    return _backend().is_process_elevated()


def is_browser_process_running(browser_name: str) -> bool:
    """Returns True if the target browser process is currently active."""
    return _backend().is_browser_process_running(browser_name)


def get_browser_database_path(browser_name: str, profile: Optional[str] = None) -> Optional[Path]:
    """Locates the primary cookie database file for a supported browser."""
    return _backend().get_browser_database_path(browser_name, profile=profile)


def get_browser_profiles(browser_name: str) -> List[str]:
    """Discovers available user profile names for the specified browser."""
    return _backend().get_browser_profiles(browser_name)


def activate_window_foreground(hwnd: Optional[int] = None) -> None:
    """Brings the application window to OS foreground focus."""
    _backend().activate_window_foreground(hwnd=hwnd)


def get_ui_font_stack(lang: Optional[str] = None) -> str:
    """Returns CSS font-family stack tailored for the active OS and UI language."""
    return _backend().get_ui_font_stack(lang=lang)


def get_ui_base_font_spec(lang: Optional[str] = None) -> Tuple[str, int]:
    """Returns (font_family, point_size) for QApplication.setFont()."""
    return _backend().get_ui_base_font_spec(lang=lang)


def get_monospace_font_family() -> str:
    """Returns primary monospace font family name for QFont(...)."""
    return _backend().get_monospace_font_family()


def get_monospace_font_css() -> str:
    """Returns CSS monospace font-family stack."""
    return _backend().get_monospace_font_css()


def subprocess_no_window_kwargs() -> Dict[str, Any]:
    """Returns subprocess kwargs needed to suppress console popups on Windows (empty on macOS)."""
    if not is_windows():
        return {}
    kwargs: Dict[str, Any] = {}
    create_no_window = getattr(subprocess, "CREATE_NO_WINDOW", None)
    if create_no_window is not None:
        kwargs["creationflags"] = create_no_window
    startupinfo_cls = getattr(subprocess, "STARTUPINFO", None)
    startf_useshowwindow = getattr(subprocess, "STARTF_USESHOWWINDOW", None)
    if startupinfo_cls is not None and startf_useshowwindow is not None:
        si = startupinfo_cls()
        si.dwFlags |= startf_useshowwindow
        si.wShowWindow = 0
        kwargs["startupinfo"] = si
    return kwargs


def prepare_downloaded_executable(path: Path) -> None:
    """Ensures a newly downloaded runtime binary is executable and unquarantined on macOS."""
    _backend().prepare_downloaded_executable(path)


def begin_background_activity(reason: str = "Channel Harvest background task") -> Optional[Any]:
    """
    Prevents macOS App Nap from throttling active scans/downloads.
    Returns an opaque activity token (or None on Windows / unsupported hosts).
    """
    return _backend().begin_background_activity(reason)


def end_background_activity(token: Optional[Any]) -> None:
    """Releases an activity assertion previously acquired via begin_background_activity."""
    _backend().end_background_activity(token)


def open_macos_privacy_settings(pane: str = "Privacy_AllFiles") -> bool:
    """Opens macOS System Settings -> Privacy & Security pane (no-op returning False on Windows)."""
    return _backend().open_macos_privacy_settings(pane)


def apply_macos_appearance(preference: str) -> None:
    """Syncs native NSApplication appearance on macOS (no-op on Windows)."""
    if is_macos() and hasattr(_macos_impl, "apply_macos_appearance"):
        _macos_impl.apply_macos_appearance(preference)


def detect_macos_theme() -> str:
    """Detects macOS system Light/Dark appearance."""
    if hasattr(_macos_impl, "detect_macos_theme"):
        return _macos_impl.detect_macos_theme()
    return "Light"


def get_ytdlp_release_asset_name() -> str:
    """Returns official GitHub Release asset name for standalone yt-dlp on the active OS."""
    return "yt-dlp_macos" if is_macos() else "yt-dlp.exe"


def get_deno_release_asset_name() -> str:
    """Returns official GitHub Release zip asset name for Deno on the active OS."""
    return "deno-aarch64-apple-darwin.zip" if is_macos() else "deno-x86_64-pc-windows-msvc.zip"


__all__ = [
    "is_windows",
    "is_macos",
    "is_apple_silicon",
    "executable_name",
    "get_app_data_dir_candidates",
    "get_temp_dir_candidates",
    "get_protected_system_roots",
    "get_extra_binary_search_dirs",
    "open_directory",
    "reveal_in_file_manager",
    "kill_process_tree",
    "is_process_elevated",
    "is_browser_process_running",
    "get_browser_database_path",
    "get_browser_profiles",
    "activate_window_foreground",
    "get_ui_font_stack",
    "get_ui_base_font_spec",
    "get_monospace_font_family",
    "get_monospace_font_css",
    "subprocess_no_window_kwargs",
    "prepare_downloaded_executable",
    "begin_background_activity",
    "end_background_activity",
    "open_macos_privacy_settings",
    "get_ytdlp_release_asset_name",
    "get_deno_release_asset_name",
]
