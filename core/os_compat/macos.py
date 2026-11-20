"""
core/os_compat/macos.py
macOS (Apple Silicon / arm64) OS compatibility implementations for Channel Harvest.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple


_BROWSER_PROCESS_MAP: Dict[str, List[str]] = {
    "chrome": ["Google Chrome"],
    "edge": ["Microsoft Edge"],
    "brave": ["Brave Browser"],
    "firefox": ["firefox", "Firefox"],
    "opera": ["Opera"],
    "vivaldi": ["Vivaldi"],
    "safari": ["Safari"],
    "arc": ["Arc"],
}

_MEDIA_CHILD_NAMES: Set[str] = {
    "deno",
    "ffmpeg",
    "ffprobe",
    "yt-dlp",
    "yt-dlp_macos",
    "gallery-dl",
}


def get_app_data_dir_candidates() -> Tuple[Path, Optional[Path]]:
    app_support = Path.home() / "Library" / "Application Support"
    return app_support / "ChannelHarvest", app_support / "YouTubeChannelDownloader"


def get_temp_dir_candidates(app_data_dir: Path) -> List[Path]:
    candidates: List[Path] = []
    for env_var in ("TMPDIR", "TEMP", "TMP"):
        val = os.environ.get(env_var)
        if val:
            try:
                candidates.append(Path(val).resolve() / "ChannelHarvest")
            except Exception:
                pass

    try:
        candidates.append(Path(tempfile.gettempdir()).resolve() / "ChannelHarvest")
    except Exception:
        pass

    candidates.append(Path.home() / "Library" / "Caches" / "ChannelHarvest" / "temp")
    candidates.append(app_data_dir / "temp")
    return candidates


def get_protected_system_roots() -> Set[Path]:
    roots: Set[Path] = set()
    for fixed in ("/System", "/Library", "/Applications", "/usr", "/bin", "/sbin"):
        p = Path(fixed)
        if p.exists():
            try:
                roots.add(p.resolve())
            except Exception:
                roots.add(p)

    # Protect inside a frozen .app bundle (e.g. /Applications/ChannelHarvest.app/Contents)
    if getattr(sys, "frozen", False):
        try:
            exe_resolved = Path(sys.executable).resolve()
            for parent in exe_resolved.parents:
                if parent.name == "Contents" and parent.parent.name.endswith(".app"):
                    roots.add(parent)
                    break
        except Exception:
            pass
    return roots


def get_extra_binary_search_dirs(binary_base: str) -> List[Path]:
    dirs: List[Path] = [
        Path("/opt/homebrew/bin"),  # Apple Silicon Homebrew default
        Path("/usr/local/bin"),
    ]
    base = binary_base.lower().removesuffix(".exe")
    if base == "deno":
        dirs.insert(0, Path.home() / ".deno" / "bin")
    return dirs


def open_directory(path: Path) -> None:
    subprocess.Popen(["open", str(path)])


def reveal_in_file_manager(path: Path) -> None:
    if path.is_file():
        subprocess.Popen(["open", "-R", str(path)])
    else:
        open_directory(path)


def kill_process_tree(
    parent_pid: Optional[int] = None,
    targets: Optional[Tuple[str, ...]] = None,
) -> None:
    """Terminates descendant media worker processes cleanly on macOS."""
    target_names = targets or tuple(_MEDIA_CHILD_NAMES)
    try:
        root_pid = parent_pid if parent_pid is not None else os.getpid()
        proc = subprocess.run(
            ["ps", "-eo", "pid=,ppid=,comm="],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=3,
        )
        if proc.returncode != 0 or not proc.stdout:
            return

        children_map: Dict[int, List[Tuple[int, str]]] = {}
        for line in proc.stdout.splitlines():
            parts = line.strip().split(None, 2)
            if len(parts) < 3:
                continue
            try:
                pid = int(parts[0])
                ppid = int(parts[1])
                comm = Path(parts[2].strip()).name.lower()
            except ValueError:
                continue
            children_map.setdefault(ppid, []).append((pid, comm))

        to_kill: List[int] = []
        queue = [root_pid]
        visited = {root_pid}
        while queue:
            cur = queue.pop(0)
            for child_pid, comm in children_map.get(cur, []):
                if child_pid not in visited:
                    visited.add(child_pid)
                    queue.append(child_pid)
                    if comm in _MEDIA_CHILD_NAMES or any(t in comm for t in target_names):
                        to_kill.append(child_pid)

        for pid in to_kill:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass

        if to_kill:
            time.sleep(0.15)
            for pid in to_kill:
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
    except Exception:
        pass


def is_process_elevated() -> bool:
    try:
        geteuid = getattr(os, "geteuid", None)
        return bool(geteuid is not None and geteuid() == 0)
    except Exception:
        return False


def is_browser_process_running(browser_name: str) -> bool:
    targets = _BROWSER_PROCESS_MAP.get((browser_name or "").lower(), [])
    if not targets:
        return False
    try:
        for target in targets:
            res = subprocess.run(
                ["pgrep", "-xi", target],
                capture_output=True,
                timeout=3,
            )
            if res.returncode == 0:
                return True
    except Exception:
        pass
    return False


def _app_support() -> Path:
    return Path.home() / "Library" / "Application Support"


def _chromium_cookie_file(root: Path, profile: Optional[str]) -> Path:
    prof = profile or "Default"
    cand = root / prof / "Cookies"
    if cand.is_file():
        return cand
    cand_net = root / prof / "Network" / "Cookies"
    if cand_net.is_file():
        return cand_net
    return root


def get_browser_database_path(browser_name: str, profile: Optional[str] = None) -> Optional[Path]:
    b_name = (browser_name or "").lower().strip()
    support = _app_support()

    if b_name == "chrome":
        return _chromium_cookie_file(support / "Google" / "Chrome", profile)
    if b_name == "edge":
        return _chromium_cookie_file(support / "Microsoft Edge", profile)
    if b_name == "brave":
        return _chromium_cookie_file(support / "BraveSoftware" / "Brave-Browser", profile)
    if b_name == "vivaldi":
        return _chromium_cookie_file(support / "Vivaldi", profile)
    if b_name == "arc":
        return _chromium_cookie_file(support / "Arc" / "User Data", profile)
    if b_name == "opera":
        root = support / "com.operasoftware.Opera"
        cand = root / "Cookies"
        if cand.is_file():
            return cand
        return root
    if b_name == "firefox":
        root = support / "Firefox" / "Profiles"
        if root.is_dir():
            for p in root.glob("*"):
                cand = p / "cookies.sqlite"
                if cand.is_file():
                    return cand
        return root
    if b_name == "safari":
        cand = Path.home() / "Library" / "Containers" / "com.apple.Safari" / "Data" / "Library" / "Cookies" / "Cookies.binarycookies"
        if cand.is_file():
            return cand
        return Path.home() / "Library" / "Cookies" / "Cookies.binarycookies"
    return None


def get_browser_profiles(browser_name: str) -> List[str]:
    b_name = (browser_name or "").lower().strip()
    support = _app_support()
    profiles: List[str] = []

    try:
        user_data_path: Optional[Path] = None
        if b_name == "chrome":
            user_data_path = support / "Google" / "Chrome"
        elif b_name == "edge":
            user_data_path = support / "Microsoft Edge"
        elif b_name == "brave":
            user_data_path = support / "BraveSoftware" / "Brave-Browser"
        elif b_name == "vivaldi":
            user_data_path = support / "Vivaldi"
        elif b_name == "arc":
            user_data_path = support / "Arc" / "User Data"
        elif b_name == "opera":
            user_data_path = support / "com.operasoftware.Opera"
        elif b_name == "firefox":
            ff_root = support / "Firefox" / "Profiles"
            if ff_root.is_dir():
                for p in sorted(ff_root.glob("*")):
                    if p.is_dir() and (p / "cookies.sqlite").exists():
                        profiles.append(p.name)
            return profiles or ["Default"]
        elif b_name == "safari":
            return ["Default"]

        if user_data_path and user_data_path.is_dir():
            if (user_data_path / "Default").is_dir():
                profiles.append("Default")
            for p in sorted(user_data_path.glob("Profile *")):
                if p.is_dir():
                    profiles.append(p.name)
    except Exception:
        pass

    return profiles or ["Default"]


def activate_window_foreground(hwnd: Optional[int] = None) -> None:
    try:
        from AppKit import NSApplication  # type: ignore
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
    except Exception:
        pass


def get_ui_font_stack(lang: Optional[str] = None) -> str:
    if lang == "zh_TW":
        return '".AppleSystemUIFont", "PingFang TC", "SF Pro Text", "Heiti TC", -apple-system, sans-serif'
    if lang in ("zh_CN", "zh"):
        return '".AppleSystemUIFont", "PingFang SC", "SF Pro Text", "Heiti SC", -apple-system, sans-serif'
    return '".AppleSystemUIFont", "SF Pro Text", -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif'


def get_ui_base_font_spec(lang: Optional[str] = None) -> Tuple[str, int]:
    if lang == "zh_TW":
        return ("PingFang TC", 13)
    if lang in ("zh_CN", "zh"):
        return ("PingFang SC", 13)
    return (".AppleSystemUIFont", 13)


def get_monospace_font_family() -> str:
    return "SF Mono"


def get_monospace_font_css() -> str:
    return '"SF Mono", "Menlo", "Monaco", monospace'


def prepare_downloaded_executable(path: Path) -> None:
    """Marks a binary executable (0o755) and clears macOS Gatekeeper quarantine attribute if present."""
    try:
        os.chmod(path, 0o755)
    except Exception:
        pass
    try:
        subprocess.run(
            ["xattr", "-d", "com.apple.quarantine", str(path)],
            capture_output=True,
            timeout=3,
        )
    except Exception:
        pass


def begin_background_activity(reason: str = "Channel Harvest background task") -> Optional[object]:
    """Acquires an NSProcessInfo activity assertion to prevent macOS App Nap throttling."""
    try:
        import Foundation  # type: ignore

        process_info = Foundation.NSProcessInfo.processInfo()
        # NSActivityUserInitiatedAllowingIdleSystemSleep (allows display/idle sleep when idle, blocks App Nap)
        options = getattr(Foundation, "NSActivityUserInitiatedAllowingIdleSystemSleep", 0x00EFFFFF)
        return process_info.beginActivityWithOptions_reason_(options, reason or "Channel Harvest active task")
    except Exception:
        return None


def end_background_activity(token: Optional[object]) -> None:
    """Releases a previously acquired NSProcessInfo activity assertion."""
    if token is None:
        return
    try:
        import Foundation  # type: ignore

        Foundation.NSProcessInfo.processInfo().endActivity_(token)
    except Exception:
        pass


def open_macos_privacy_settings(pane: str = "Privacy_AllFiles") -> bool:
    """Opens macOS System Settings Privacy & Security pane."""
    try:
        subprocess.Popen(["open", f"x-apple.systempreferences:com.apple.preference.security?{pane}"])
        return True
    except Exception:
        return False


def detect_macos_theme() -> str:
    """Detects current macOS system appearance ('Light' or 'Dark')."""
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QGuiApplication

        hints = QGuiApplication.styleHints()
        if hints and hasattr(hints, "colorScheme"):
            scheme = hints.colorScheme()
            if scheme == Qt.ColorScheme.Dark:
                return "Dark"
            if scheme == Qt.ColorScheme.Light:
                return "Light"
    except Exception:
        pass

    if sys.platform == "darwin":
        try:
            proc = subprocess.run(
                ["defaults", "read", "-g", "AppleInterfaceStyle"],
                capture_output=True,
                text=True,
                timeout=1,
            )
            if proc.returncode == 0 and "dark" in (proc.stdout or "").lower():
                return "Dark"
        except Exception:
            pass
    return "Light"


def apply_macos_appearance(preference: str) -> None:
    """
    Syncs native NSApplication appearance (titlebars, native dialogs, menus)
    with the selected theme preference ('System', 'Light', 'Dark').
    """
    if sys.platform != "darwin":
        return
    try:
        from AppKit import NSAppearance, NSApplication  # type: ignore

        ns_app = NSApplication.sharedApplication()
        if ns_app is None:
            return
        if preference == "Dark":
            ns_app.setAppearance_(NSAppearance.appearanceNamed_("NSAppearanceNameDarkAqua"))
        elif preference == "Light":
            ns_app.setAppearance_(NSAppearance.appearanceNamed_("NSAppearanceNameAqua"))
        else:
            # None resets NSApplication to follow macOS System Settings appearance
            ns_app.setAppearance_(None)
    except Exception:
        pass
