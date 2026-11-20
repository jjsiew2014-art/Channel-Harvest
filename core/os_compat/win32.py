"""
core/os_compat/win32.py
Windows-specific OS compatibility implementations for Channel Harvest.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple


_BROWSER_PROCESS_MAP: Dict[str, List[str]] = {
    "chrome": ["chrome.exe"],
    "edge": ["msedge.exe"],
    "brave": ["brave.exe"],
    "firefox": ["firefox.exe"],
    "opera": ["opera.exe"],
    "vivaldi": ["vivaldi.exe"],
}

_MEDIA_CHILD_TARGETS: Tuple[str, ...] = (
    "deno",
    "ffmpeg",
    "ffprobe",
    "yt-dlp",
    "gallery-dl",
    "conhost",
)


def get_app_data_dir_candidates() -> Tuple[Path, Optional[Path]]:
    app_data_env = os.environ.get("APPDATA")
    if app_data_env:
        base_dir = Path(app_data_env)
    else:
        base_dir = Path.home() / "AppData" / "Roaming"

    return base_dir / "ChannelHarvest", base_dir / "YouTubeChannelDownloader"


def get_temp_dir_candidates(app_data_dir: Path) -> List[Path]:
    candidates: List[Path] = []
    for env_var in ("TEMP", "TMP"):
        val = os.environ.get(env_var)
        if val:
            try:
                candidates.append(Path(val).resolve() / "ChannelHarvest")
            except Exception:
                pass

    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        try:
            candidates.append(Path(local_app_data).resolve() / "Temp" / "ChannelHarvest")
        except Exception:
            pass

    try:
        candidates.append(Path.home() / "AppData" / "Local" / "Temp" / "ChannelHarvest")
    except Exception:
        pass

    candidates.append(app_data_dir / "temp")
    return candidates


def get_protected_system_roots() -> Set[Path]:
    protected_roots: Set[Path] = set()
    for var in ("SystemRoot", "windir", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432"):
        val = os.environ.get(var)
        if val:
            try:
                protected_roots.add(Path(val).resolve())
            except Exception:
                pass

    for fb in (
        r"C:\Windows",
        r"C:\Windows\System32",
        r"C:\Windows\SysWOW64",
        r"C:\Program Files",
        r"C:\Program Files (x86)",
    ):
        fb_p = Path(fb)
        if fb_p.exists():
            try:
                protected_roots.add(fb_p.resolve())
            except Exception:
                pass
    return protected_roots


def get_extra_binary_search_dirs(binary_base: str) -> List[Path]:
    dirs: List[Path] = []
    base = binary_base.lower().removesuffix(".exe")

    if base == "deno":
        user_profile = os.environ.get("USERPROFILE")
        if user_profile:
            dirs.append(Path(user_profile) / ".deno" / "bin")
        else:
            dirs.append(Path.home() / ".deno" / "bin")
    elif base in ("ffmpeg", "ffprobe"):
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            winget_pkg = Path(local_app_data) / "Microsoft" / "WinGet" / "Packages"
            if winget_pkg.exists():
                for match in winget_pkg.glob(f"**/{base}.exe"):
                    dirs.append(match.parent)
        program_files = os.environ.get("ProgramFiles")
        if program_files:
            dirs.append(Path(program_files) / "ffmpeg" / "bin")
    return dirs


def open_directory(path: Path) -> None:
    os.startfile(str(path))  # type: ignore[attr-defined]


def reveal_in_file_manager(path: Path) -> None:
    if path.is_file():
        subprocess.Popen(["explorer", "/select,", str(path)])
    else:
        open_directory(path)


def kill_process_tree(
    parent_pid: Optional[int] = None,
    targets: Optional[Tuple[str, ...]] = None,
) -> None:
    if sys.platform != "win32":
        return
    target_names = targets or _MEDIA_CHILD_TARGETS
    try:
        import ctypes
        from ctypes import wintypes

        TH32CS_SNAPPROCESS = 0x00000002
        PROCESS_TERMINATE = 0x0001

        class PROCESSENTRY32(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", ctypes.c_char * 260),
            ]

        root_pid = parent_pid if parent_pid is not None else os.getpid()
        kernel32 = ctypes.windll.kernel32
        h_snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if h_snapshot == -1:
            return

        entry = PROCESSENTRY32()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32)

        procs: List[Tuple[int, int, str]] = []
        if kernel32.Process32First(h_snapshot, ctypes.byref(entry)):
            while True:
                child_pid = entry.th32ProcessID
                parent = entry.th32ParentProcessID
                exe_name = entry.szExeFile.decode("utf-8", errors="ignore").lower()
                procs.append((child_pid, parent, exe_name))
                if not kernel32.Process32Next(h_snapshot, ctypes.byref(entry)):
                    break
        kernel32.CloseHandle(h_snapshot)

        to_kill: List[int] = []
        queue = [root_pid]
        visited = {root_pid}
        while queue:
            pid = queue.pop(0)
            for child_pid, parent, exe_name in procs:
                if parent == pid and child_pid not in visited:
                    visited.add(child_pid)
                    queue.append(child_pid)
                    if any(target in exe_name for target in target_names):
                        to_kill.append(child_pid)

        for child_pid in to_kill:
            h_proc = kernel32.OpenProcess(PROCESS_TERMINATE, False, child_pid)
            if h_proc:
                kernel32.TerminateProcess(h_proc, 1)
                kernel32.CloseHandle(h_proc)
    except Exception:
        pass


def is_process_elevated() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def is_browser_process_running(browser_name: str) -> bool:
    if sys.platform != "win32":
        return False

    exe_targets = _BROWSER_PROCESS_MAP.get(browser_name.lower(), [])
    if not exe_targets:
        return False
    exe_targets_lower = {e.lower() for e in exe_targets}

    try:
        import ctypes
        from ctypes import wintypes

        TH32CS_SNAPPROCESS = 0x00000002

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", ctypes.c_wchar * 260),
            ]

        snap = ctypes.windll.kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if snap == -1:
            return False
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        found = False
        if ctypes.windll.kernel32.Process32FirstW(snap, ctypes.byref(entry)):
            while True:
                if entry.szExeFile.lower() in exe_targets_lower:
                    found = True
                    break
                if not ctypes.windll.kernel32.Process32NextW(snap, ctypes.byref(entry)):
                    break
        ctypes.windll.kernel32.CloseHandle(snap)
        return found
    except Exception:
        return False


def _chromium_cookie_file(root: Path, profile: Optional[str]) -> Path:
    prof = profile or "Default"
    cand = root / prof / "Network" / "Cookies"
    if cand.is_file():
        return cand
    cand_legacy = root / prof / "Cookies"
    if cand_legacy.is_file():
        return cand_legacy
    return root


def get_browser_database_path(browser_name: str, profile: Optional[str] = None) -> Optional[Path]:
    b_name = (browser_name or "").lower().strip()
    if sys.platform != "win32":
        return None

    appdata_local = os.environ.get("LOCALAPPDATA", "")
    appdata_roaming = os.environ.get("APPDATA", "")

    if b_name == "chrome":
        return _chromium_cookie_file(Path(appdata_local) / "Google" / "Chrome" / "User Data", profile)
    if b_name == "edge":
        return _chromium_cookie_file(Path(appdata_local) / "Microsoft" / "Edge" / "User Data", profile)
    if b_name == "brave":
        return _chromium_cookie_file(Path(appdata_local) / "BraveSoftware" / "Brave-Browser" / "User Data", profile)
    if b_name == "vivaldi":
        return _chromium_cookie_file(Path(appdata_local) / "Vivaldi" / "User Data", profile)
    if b_name == "opera":
        root = Path(appdata_roaming) / "Opera Software" / "Opera Stable"
        cand = root / "Network" / "Cookies"
        if cand.is_file():
            return cand
        cand_legacy = root / "Cookies"
        if cand_legacy.is_file():
            return cand_legacy
        return root
    if b_name == "firefox":
        root = Path(appdata_roaming) / "Mozilla" / "Firefox" / "Profiles"
        if root.is_dir():
            for p in root.glob("*"):
                cand = p / "cookies.sqlite"
                if cand.is_file():
                    return cand
        return root
    return None


def get_browser_profiles(browser_name: str) -> List[str]:
    b_name = (browser_name or "").lower().strip()
    if sys.platform != "win32":
        return ["Default"]

    appdata_local = os.environ.get("LOCALAPPDATA", "")
    appdata_roaming = os.environ.get("APPDATA", "")
    profiles: List[str] = []

    try:
        user_data_path: Optional[Path] = None
        if b_name == "chrome":
            user_data_path = Path(appdata_local) / "Google" / "Chrome" / "User Data"
        elif b_name == "edge":
            user_data_path = Path(appdata_local) / "Microsoft" / "Edge" / "User Data"
        elif b_name == "brave":
            user_data_path = Path(appdata_local) / "BraveSoftware" / "Brave-Browser" / "User Data"
        elif b_name == "vivaldi":
            user_data_path = Path(appdata_local) / "Vivaldi" / "User Data"
        elif b_name == "opera":
            user_data_path = Path(appdata_roaming) / "Opera Software" / "Opera Stable"
        elif b_name == "firefox":
            ff_root = Path(appdata_roaming) / "Mozilla" / "Firefox" / "Profiles"
            if ff_root.is_dir():
                for p in sorted(ff_root.glob("*")):
                    if p.is_dir() and (p / "cookies.sqlite").exists():
                        profiles.append(p.name)
            return profiles or ["Default"]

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
    if sys.platform != "win32" or not hwnd:
        return
    try:
        import ctypes
        ctypes.windll.user32.SetForegroundWindow(int(hwnd))
    except Exception:
        pass


def get_ui_font_stack(lang: Optional[str] = None) -> str:
    if lang == "zh_TW":
        return '"Microsoft JhengHei UI", "Microsoft JhengHei", "Noto Sans TC", "Segoe UI", "Segoe UI Variable", -apple-system, BlinkMacSystemFont, Roboto, sans-serif'
    if lang in ("zh_CN", "zh"):
        return '"Noto Sans SC", "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", "Segoe UI Variable", -apple-system, BlinkMacSystemFont, Roboto, sans-serif'
    return '"Segoe UI", "Segoe UI Variable", -apple-system, BlinkMacSystemFont, Roboto, sans-serif'


def get_ui_base_font_spec(lang: Optional[str] = None) -> Tuple[str, int]:
    if lang == "zh_TW":
        return ("Microsoft JhengHei UI", 9)
    if lang in ("zh_CN", "zh"):
        return ("Noto Sans SC", 9)
    return ("Segoe UI", 9)


def get_monospace_font_family() -> str:
    return "Consolas"


def get_monospace_font_css() -> str:
    return '"Consolas", "Cascadia Code", "Courier New", monospace'


def prepare_downloaded_executable(path: Path) -> None:
    return None


def begin_background_activity(reason: str = "") -> Optional[object]:
    return None


def end_background_activity(token: Optional[object]) -> None:
    return None


def open_macos_privacy_settings(pane: str = "Privacy_AllFiles") -> bool:
    return False
