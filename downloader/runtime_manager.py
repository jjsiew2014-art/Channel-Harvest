"""
runtime_manager.py
Unified Channel Harvest Runtime Manager and Coordinated Update Coordinator.

Coordinates all four core YouTube extraction and media processing components:
1. yt-dlp (Download engine & YouTube extractor)
2. yt-dlp-ejs (YouTube JavaScript challenge solver scripts & NPM components)
3. Deno (JavaScript execution runtime)
4. FFmpeg & FFprobe (High-definition video/audio multiplexer & converter)

Features:
- Live version detection from bundled or user-updated environments.
- Coordinated update checking against official release endpoints (GitHub Releases / PyPI / Gyan.dev).
- Safe, non-blocking background QThread workers for UI responsiveness.
- Active download locking: refuses to replace binaries while downloads are in flight.
- Atomic replacement with pre-execution validation (--version / -version) and rollback protection.
- Fully self-contained: resolves strictly relative to application runtime or %APPDATA%/ChannelHarvest.
"""

import os
import re
import sys
import json
import platform
import shutil
import zipfile
import logging
import threading
import subprocess
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any

from PySide6.QtCore import QThread, Signal, QObject

from core.os_compat import (
    executable_name,
    get_deno_release_asset_name,
    is_apple_silicon,
    is_macos,
    prepare_downloaded_executable,
    subprocess_no_window_kwargs,
)
from core.paths import (
    get_runtime_dir,
    get_user_runtime_dir,
    get_bundled_executable,
    get_ytdlp_binary_path,
    get_deno_executable,
    get_app_data_dir,
    get_logs_dir,
)
from downloader.updater import (
    YtDlpUpdater,
    parse_version,
    _is_dir_writable,
    validate_standalone_ytdlp,
    invalidate_ytdlp_validation_cache,
)
from downloader.deno_checker import DenoChecker
from downloader.ffmpeg_checker import FFmpegChecker
from core.diagnostics import ErrorTracker

_logger = logging.getLogger("ChannelHarvest.RuntimeManager")


def _log_runtime(msg: str) -> None:
    try:
        log_file = get_logs_dir() / "runtime_manager.log"
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(f"{msg}\n")
    except Exception:
        pass


from enum import Enum


class ImpersonationState(str, Enum):
    AVAILABLE = "IMPERSONATION_AVAILABLE"
    UNAVAILABLE = "IMPERSONATION_UNAVAILABLE"
    INCOMPATIBLE = "RUNTIME_INCOMPATIBLE"


@dataclass
class ComponentInfo:
    """Represents live status and version metadata for a runtime component."""
    key: str
    display_name: str
    current_version: str = "Unknown"
    latest_version: str = ""
    has_update: bool = False
    status: str = "Checking"  # "Up to date", "Update available", "Not Found", "Error"
    error_message: str = ""
    path: str = ""
    build_type: str = ""
    architecture: str = ""
    curl_cffi: str = ""
    impersonation: str = ""
    runtime_type: str = ""
    curl_cffi_version: str = ""
    impersonation_state: str = ""
    available_targets: List[str] = field(default_factory=list)
    default_target: str = ""


class RuntimeManager:
    """
    Coordinates detection, checking, and updating for all four runtime components.
    """

    KEY_YTDLP = "ytdlp"
    KEY_EJS = "ejs"
    KEY_DENO = "deno"
    KEY_FFMPEG = "ffmpeg"
    KEY_GALLERYDL = "gallerydl"

    ALL_COMPONENTS = [KEY_YTDLP, KEY_GALLERYDL, KEY_EJS, KEY_DENO, KEY_FFMPEG]

    # Official API endpoints
    EJS_PYPI_API = "https://pypi.org/pypi/yt-dlp-ejs/json"
    EJS_GITHUB_API = "https://api.github.com/repos/yt-dlp/yt-dlp-ejs/releases/latest"

    GALLERYDL_PYPI_API = "https://pypi.org/pypi/gallery-dl/json"
    GALLERYDL_GITHUB_API = "https://api.github.com/repos/mikf/gallery-dl/releases/latest"

    DENO_GITHUB_API = "https://api.github.com/repos/denoland/deno/releases/latest"
    DENO_LATEST_TXT_URL = "https://dl.deno.land/release-latest.txt"
    DENO_GITHUB_LATEST_WEB_URL = "https://github.com/denoland/deno/releases/latest"
    DENO_WIN_ASSET_NAME = "deno-x86_64-pc-windows-msvc.zip"
    DENO_MAC_ARM64_ASSET_NAME = "deno-aarch64-apple-darwin.zip"

    FFMPEG_GYAN_VERSION_URL = "https://www.gyan.dev/ffmpeg/builds/release-version"
    FFMPEG_GYAN_DOWNLOAD_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
    FFMPEG_BTBN_GITHUB_API = "https://api.github.com/repos/BtbN/FFmpeg-Builds/releases/latest"
    FFMPEG_MAC_ARM64_INFO_URL = "https://ffmpeg.martin-riedl.de/info/history/macos/arm64/release"
    FFMPEG_MAC_HOME_URL = "https://ffmpeg.martin-riedl.de/"
    FFMPEG_MAC_ARM64_DOWNLOAD_URL = "https://ffmpeg.martin-riedl.de/redirect/latest/macos/arm64/release/ffmpeg.zip"
    FFPROBE_MAC_ARM64_DOWNLOAD_URL = "https://ffmpeg.martin-riedl.de/redirect/latest/macos/arm64/release/ffprobe.zip"

    # Cache file location in %APPDATA%/ChannelHarvest/runtime_cache.json
    _CACHE_FILE_NAME = "runtime_cache.json"
    _detect_lock = threading.Lock()

    # In-memory cache for fast, non-blocking UI access
    _cached_versions: Optional[Dict[str, ComponentInfo]] = None

    @classmethod
    def _get_cache_file_path(cls) -> Path:
        return get_app_data_dir() / cls._CACHE_FILE_NAME

    @classmethod
    def _load_disk_cache(cls) -> Optional[Dict[str, ComponentInfo]]:
        """
        Loads cached component versions from disk if valid and binaries are unchanged.
        Validates paths, file sizes, and modification timestamps in < 1 ms.
        """
        try:
            cache_file = cls._get_cache_file_path()
            if not cache_file.is_file():
                return None

            with open(cache_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            if not isinstance(data, dict):
                return None

            for k in cls.ALL_COMPONENTS:
                if k not in data:
                    return None

            # Invalidate stale cache if yt-dlp impersonation data is not yet recorded
            ytdlp_cached = data.get(cls.KEY_YTDLP, {})
            if not ytdlp_cached.get("impersonation_state"):
                return None

            results: Dict[str, ComponentInfo] = {}

            for key in cls.ALL_COMPONENTS:
                item = data[key]
                path_str = item.get("path", "")

                if key == cls.KEY_EJS:
                    try:
                        import yt_dlp_ejs
                        cur_ver = getattr(yt_dlp_ejs, "__version__", getattr(yt_dlp_ejs, "version", "Unknown"))
                        if cur_ver != item.get("current_version"):
                            return None
                    except Exception:
                        return None
                else:
                    if not path_str:
                        return None
                    bin_path = Path(path_str)
                    if not bin_path.is_file():
                        return None

                    st = bin_path.stat()
                    if st.st_size != item.get("file_size"):
                        return None
                    cached_mtime = item.get("mtime_ns")
                    cur_mtime = getattr(st, "st_mtime_ns", int(st.st_mtime * 1e9))
                    if cached_mtime is not None and cur_mtime != cached_mtime:
                        return None

                imp_state_val = item.get("impersonation_state", "")
                try:
                    imp_state = ImpersonationState(imp_state_val) if imp_state_val else ImpersonationState.UNAVAILABLE
                except ValueError:
                    imp_state = ImpersonationState.UNAVAILABLE

                results[key] = ComponentInfo(
                    key=item.get("key", key),
                    display_name=item.get("display_name", key),
                    current_version=item.get("current_version", ""),
                    latest_version=item.get("latest_version", ""),
                    status=item.get("status", "Up to date"),
                    has_update=item.get("has_update", False),
                    error_message=item.get("error_message", ""),
                    path=path_str,
                    build_type=item.get("build_type", ""),
                    architecture=item.get("architecture", ""),
                    curl_cffi=item.get("curl_cffi", ""),
                    impersonation=item.get("impersonation", ""),
                    runtime_type=item.get("runtime_type", ""),
                    curl_cffi_version=item.get("curl_cffi_version", ""),
                    impersonation_state=imp_state,
                    available_targets=item.get("available_targets", []),
                    default_target=item.get("default_target", ""),
                )

            return results
        except Exception as e:
            _logger.debug(f"Failed to load runtime cache: {e}")
            return None

    @classmethod
    def _save_disk_cache(cls, components: Dict[str, ComponentInfo]) -> None:
        """Saves verified component versions to persistent disk cache."""
        try:
            cache_file = cls._get_cache_file_path()
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            data = {}

            for key, info in components.items():
                entry: Dict[str, Any] = {
                    "key": info.key,
                    "display_name": info.display_name,
                    "current_version": info.current_version,
                    "latest_version": info.latest_version,
                    "status": info.status,
                    "has_update": info.has_update,
                    "error_message": info.error_message,
                    "path": info.path,
                    "build_type": info.build_type,
                    "architecture": info.architecture,
                    "curl_cffi": info.curl_cffi,
                    "impersonation": info.impersonation,
                    "runtime_type": info.runtime_type,
                    "curl_cffi_version": info.curl_cffi_version,
                    "impersonation_state": info.impersonation_state.value if isinstance(info.impersonation_state, ImpersonationState) else str(info.impersonation_state or ""),
                    "available_targets": info.available_targets,
                    "default_target": info.default_target,
                }
                if info.path and Path(info.path).is_file():
                    st = Path(info.path).stat()
                    entry["file_size"] = st.st_size
                    entry["mtime_ns"] = getattr(st, "st_mtime_ns", int(st.st_mtime * 1e9))
                data[key] = entry

            temp_file = cache_file.with_suffix(".tmp")
            with open(temp_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            temp_file.replace(cache_file)
        except Exception as e:
            _logger.debug(f"Failed to save runtime cache: {e}")

    @classmethod
    def invalidate_cache(cls) -> None:
        """Invalidates the in-memory cached component version details."""
        cls._cached_versions = None
        invalidate_ytdlp_validation_cache()

    @classmethod
    def get_cached_versions_if_valid(cls) -> Optional[Dict[str, ComponentInfo]]:
        """
        Returns cached component versions if available in memory or persistent disk cache.
        Does NOT execute any subprocesses. Returns in < 1 ms.
        Returns None if cache is cold or invalid.
        """
        if cls._cached_versions is not None:
            return {k: ComponentInfo(**v.__dict__) for k, v in cls._cached_versions.items()}

        disk_cached = cls._load_disk_cache()
        if disk_cached is not None:
            cls._cached_versions = disk_cached
            return {k: ComponentInfo(**v.__dict__) for k, v in disk_cached.items()}

        return None

    @classmethod
    def get_placeholder_versions(cls) -> Dict[str, ComponentInfo]:
        """
        Returns immediate placeholder ComponentInfo objects for UI initial rendering.
        Zero latency.
        """
        return {
            cls.KEY_YTDLP: ComponentInfo(key=cls.KEY_YTDLP, display_name="yt-dlp", current_version="...", status="Detecting..."),
            cls.KEY_GALLERYDL: ComponentInfo(key=cls.KEY_GALLERYDL, display_name="gallery-dl", current_version="...", status="Detecting..."),
            cls.KEY_EJS: ComponentInfo(key=cls.KEY_EJS, display_name="EJS", current_version="...", status="Detecting...", path="Python Package (yt-dlp-ejs)"),
            cls.KEY_DENO: ComponentInfo(key=cls.KEY_DENO, display_name="Deno", current_version="...", status="Detecting..."),
            cls.KEY_FFMPEG: ComponentInfo(key=cls.KEY_FFMPEG, display_name="FFmpeg", current_version="...", status="Detecting..."),
        }

    # -------------------------------------------------------------------------
    # 1. Version Detection
    # -------------------------------------------------------------------------

    @classmethod
    def get_installed_versions(cls, force_refresh: bool = False) -> Dict[str, ComponentInfo]:
        """
        Gathers live versions and status for all four runtime components.
        Uses in-memory and persistent disk caching for instantaneous responses.
        Uses concurrent thread execution for cold/forced checks.
        """
        if not force_refresh:
            cached = cls.get_cached_versions_if_valid()
            if cached is not None:
                return cached

        with cls._detect_lock:
            # Re-check under lock in case another thread just completed detection
            if not force_refresh:
                cached = cls.get_cached_versions_if_valid()
                if cached is not None:
                    return cached

            results: Dict[str, ComponentInfo] = {}

            def _detect_ytdlp() -> ComponentInfo:
                ytdlp_bin = get_ytdlp_binary_path()
                build_type = "Unknown"
                arch_type = "arm64" if is_apple_silicon() else "x86_64"
                curl_cffi_status = "Unavailable"
                curl_cffi_version = ""
                impersonation_status = "Unavailable"
                impersonation_state = ImpersonationState.UNAVAILABLE
                available_targets: List[str] = []
                default_target = ""
                status_str = "Not Found"
                err_msg = ""
                ver = "Not Found"

                is_frozen = getattr(sys, "frozen", False)
                runtime_type = "Frozen Standalone (PyInstaller)" if is_frozen else f"Python {platform.python_version()} ({platform.python_implementation()})"

                if ytdlp_bin and ytdlp_bin.is_file():
                    is_valid, v_reason, v_info = validate_standalone_ytdlp(ytdlp_bin, force_refresh=force_refresh)
                    ver = v_info.get("version") or "Unknown"
                    build_type = v_info.get("build_type", "Unknown")
                    arch_type = v_info.get("machine", "x86_64")
                    curl_cffi_status = v_info.get("curl_cffi", "Unavailable")
                    curl_cffi_version = v_info.get("curl_cffi_version", "")
                    impersonation_status = v_info.get("impersonation", "Unavailable")
                    impersonation_state = v_info.get("impersonation_state", ImpersonationState.UNAVAILABLE)
                    available_targets = list(v_info.get("available_targets", []))
                    default_target = v_info.get("default_target", "")
                    if not is_valid:
                        status_str = "INVALID — Python-dependent launcher" if ("launcher" in v_reason.lower() or "script wrapper" in v_reason.lower()) else "Error"
                        err_msg = v_reason
                        impersonation_state = ImpersonationState.INCOMPATIBLE
                    else:
                        status_str = "Up to date"
                elif not ytdlp_bin:
                    # In-process python detection fallback
                    try:
                        import yt_dlp
                        ver = getattr(yt_dlp.version, "__version__", "Unknown")
                        build_type = "Python In-process"
                        status_str = "Up to date"
                    except Exception as e:
                        err_msg = f"Bundled yt-dlp.exe not found and module import failed: {e}"
                        impersonation_state = ImpersonationState.INCOMPATIBLE

                # Also verify in-process curl_cffi and available targets
                try:
                    import curl_cffi
                    in_proc_curl_ver = getattr(curl_cffi, "__version__", "")
                    if not curl_cffi_version and in_proc_curl_ver:
                        curl_cffi_version = in_proc_curl_ver
                        curl_cffi_status = "Available"

                    if not available_targets:
                        try:
                            import yt_dlp.networking._curlcffi as c_rh
                            rh = getattr(c_rh, "CurlCFFIRH", None)
                            if rh and hasattr(rh, "supported_targets"):
                                for t in rh.supported_targets:
                                    available_targets.append(str(t))
                                if available_targets:
                                    impersonation_status = f"Available ({len(available_targets)} targets)"
                                    if impersonation_state != ImpersonationState.INCOMPATIBLE:
                                        impersonation_state = ImpersonationState.AVAILABLE
                                    default_target = "chrome"
                        except Exception:
                            pass
                    elif impersonation_state != ImpersonationState.INCOMPATIBLE:
                        impersonation_state = ImpersonationState.AVAILABLE
                except ImportError:
                    pass

                return ComponentInfo(
                    key=cls.KEY_YTDLP,
                    display_name="yt-dlp",
                    current_version=ver,
                    status=status_str,
                    error_message=err_msg,
                    path=str(ytdlp_bin) if ytdlp_bin else "Python In-process",
                    build_type=build_type,
                    architecture=arch_type,
                    curl_cffi=curl_cffi_status,
                    impersonation=impersonation_status,
                    runtime_type=runtime_type,
                    curl_cffi_version=curl_cffi_version,
                    impersonation_state=impersonation_state,
                    available_targets=available_targets,
                    default_target=default_target,
                )

            def _detect_deno() -> ComponentInfo:
                is_deno_ok, deno_path, deno_ver, _ = DenoChecker.detect(force_refresh=force_refresh)
                return ComponentInfo(
                    key=cls.KEY_DENO,
                    display_name="Deno",
                    current_version=deno_ver if is_deno_ok else "Not Found",
                    status="Up to date" if is_deno_ok else "Not Found",
                    path=str(deno_path) if deno_path else "",
                )

            def _detect_ffmpeg() -> ComponentInfo:
                is_ffmpeg_ok, ffmpeg_path, ffmpeg_ver, _ = FFmpegChecker.detect(force_refresh=force_refresh)
                parsed_ver = ffmpeg_ver
                m = re.search(r"(\d+\.\d+(?:\.\d+)?)", ffmpeg_ver)
                if m:
                    parsed_ver = m.group(1)
                return ComponentInfo(
                    key=cls.KEY_FFMPEG,
                    display_name="FFmpeg",
                    current_version=parsed_ver if is_ffmpeg_ok else "Not Found",
                    status="Up to date" if is_ffmpeg_ok else "Not Found",
                    path=str(ffmpeg_path) if ffmpeg_path else "",
                )

            def _detect_gallerydl() -> ComponentInfo:
                from downloader.gallerydl_engine import GalleryDlEngine
                det = GalleryDlEngine.detect_runtime(force_refresh=force_refresh)
                is_avail = det.available
                ver = det.version if is_avail else "Not Found"
                status_str = "Up to date" if is_avail else "Not Found"
                err_msg = det.error if not is_avail else ""
                path_str = det.executable_path or ("Python Module (gallery_dl)" if det.is_python_module else "")

                return ComponentInfo(
                    key=cls.KEY_GALLERYDL,
                    display_name="gallery-dl",
                    current_version=ver,
                    status=status_str,
                    error_message=err_msg,
                    path=path_str,
                )

            # Run external binary detections concurrently
            with ThreadPoolExecutor(max_workers=4) as executor:
                future_ytdlp = executor.submit(_detect_ytdlp)
                future_deno = executor.submit(_detect_deno)
                future_ffmpeg = executor.submit(_detect_ffmpeg)
                future_gallerydl = executor.submit(_detect_gallerydl)

                # In-process: EJS
                ejs_ver = "Not Installed"
                try:
                    import yt_dlp_ejs
                    ejs_ver = getattr(yt_dlp_ejs, "__version__", getattr(yt_dlp_ejs, "version", "Unknown"))
                except ImportError:
                    pass
                ejs_ok = ejs_ver not in ("Not Installed", "Unknown", "")
                results[cls.KEY_EJS] = ComponentInfo(
                    key=cls.KEY_EJS,
                    display_name="EJS",
                    current_version=ejs_ver,
                    status="Up to date" if ejs_ok else "Not Installed",
                    path="Python Package (yt-dlp-ejs)",
                )

                results[cls.KEY_YTDLP] = future_ytdlp.result()
                results[cls.KEY_DENO] = future_deno.result()
                results[cls.KEY_FFMPEG] = future_ffmpeg.result()
                results[cls.KEY_GALLERYDL] = future_gallerydl.result()

            cls._cached_versions = {k: ComponentInfo(**v.__dict__) for k, v in results.items()}
            cls._save_disk_cache(results)
            return {k: ComponentInfo(**v.__dict__) for k, v in results.items()}

    @classmethod
    def get_impersonation_diagnostic(cls, force_refresh: bool = False) -> Dict[str, Any]:
        """
        Inspects live impersonation and curl_cffi readiness across both
        in-process Python runtime and bundled standalone yt-dlp binary.

        Returns a dictionary containing:
        - impersonation_state: IMPERSONATION_AVAILABLE | IMPERSONATION_UNAVAILABLE | RUNTIME_INCOMPATIBLE
        - ytdlp_version: yt-dlp version string
        - ytdlp_build_type: build type (e.g. Windows x64 Standalone)
        - runtime_type: Python or Frozen application descriptor
        - curl_cffi_available: bool
        - curl_cffi_version: version string
        - available_targets: list of impersonation targets
        - default_target: selected/default impersonation target
        - ffmpeg_status: FFmpeg detection status
        """
        versions = cls.get_installed_versions(force_refresh=force_refresh)
        ytdlp_info = versions.get(cls.KEY_YTDLP)
        ffmpeg_info = versions.get(cls.KEY_FFMPEG)

        y_ver = ytdlp_info.current_version if ytdlp_info else "Unknown"
        y_build = ytdlp_info.build_type if ytdlp_info else "Unknown"
        r_type = ytdlp_info.runtime_type if ytdlp_info else "Unknown"
        curl_avail = bool(ytdlp_info and ytdlp_info.curl_cffi and ytdlp_info.curl_cffi != "Unavailable")
        curl_ver = ytdlp_info.curl_cffi_version if ytdlp_info else ""
        targets = list(ytdlp_info.available_targets) if ytdlp_info else []
        def_tgt = ytdlp_info.default_target if ytdlp_info else ""
        imp_state = ytdlp_info.impersonation_state if ytdlp_info else ImpersonationState.UNAVAILABLE
        if isinstance(imp_state, ImpersonationState):
            imp_state_val = imp_state.value
        else:
            imp_state_val = str(imp_state or ImpersonationState.UNAVAILABLE.value)
        ff_status = ffmpeg_info.status if ffmpeg_info else "Unknown"

        return {
            "impersonation_state": imp_state_val,
            "state": imp_state_val,
            "ytdlp_version": y_ver,
            "ytdlp_build_type": y_build,
            "runtime_type": r_type,
            "curl_cffi_available": curl_avail,
            "curl_cffi_version": curl_ver,
            "available_targets": targets,
            "default_target": def_tgt,
            "ffmpeg_status": ff_status,
        }

    # -------------------------------------------------------------------------
    # 2. Check for Updates
    # -------------------------------------------------------------------------

    @classmethod
    def _fetch_macos_ffmpeg_latest_version(cls, headers: Dict[str, str], timeout: int = 8) -> Tuple[str, str]:
        """Queries Martin Riedl's FFmpeg build server for the latest macOS arm64 release version."""
        last_err = ""

        # 1. Primary: History page (or JSON if returned)
        try:
            req = urllib.request.Request(cls.FFMPEG_MAC_ARM64_INFO_URL, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    body = resp.read().decode("utf-8", errors="replace")
                    if body.lstrip().startswith("{"):
                        data = json.loads(body)
                        m = re.search(r"(\d+\.\d+(?:\.\d+)*)", str(data.get("version", "")))
                        if m:
                            return m.group(1), ""
                    matches = re.findall(r"/info/detail/macos/arm64/\d+_(\d+(?:\.\d+)*)", body)
                    if matches:
                        return max(matches, key=parse_version), ""
        except Exception as e:
            last_err = str(e)
            _log_runtime(f"[FFMPEG] macOS history check failed: {e}")

        # 2. Fallback: Inspect redirect Location header from latest release download URL without downloading zip
        class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, hdrs, newurl):
                return None

        try:
            opener = urllib.request.build_opener(_NoRedirectHandler)
            req = urllib.request.Request(cls.FFMPEG_MAC_ARM64_DOWNLOAD_URL, headers=headers)
            try:
                with opener.open(req, timeout=timeout) as resp:
                    loc = resp.geturl()
            except urllib.error.HTTPError as redir_err:
                if redir_err.code in (301, 302, 303, 307, 308):
                    loc = redir_err.headers.get("Location", "")
                else:
                    raise
            m = re.search(r"/download/macos/arm64/\d+_(\d+(?:\.\d+)*)/", loc or "")
            if m:
                return m.group(1), ""
        except Exception as e:
            last_err = str(e)
            _log_runtime(f"[FFMPEG] macOS redirect check failed: {e}")

        # 3. Fallback: Homepage release links
        try:
            req = urllib.request.Request(cls.FFMPEG_MAC_HOME_URL, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    body = resp.read().decode("utf-8", errors="replace")
                    matches = re.findall(r"/download/macos/arm64/\d+_(\d+(?:\.\d+)*)/ffmpeg\.zip", body)
                    if matches:
                        return max(matches, key=parse_version), ""
        except Exception as e:
            last_err = str(e)
            _log_runtime(f"[FFMPEG] macOS homepage check failed: {e}")

        return "", f"Could not check macOS FFmpeg updates: {last_err or 'Version not found'}"

    @classmethod
    def check_component_update(cls, key: str, timeout: int = 8) -> ComponentInfo:
        """Checks official release channels for a specific component."""
        headers = {"User-Agent": "ChannelHarvest-Downloader/1.0"}
        info = cls.get_installed_versions().get(key)
        if not info:
            return ComponentInfo(key=key, display_name=key, status="Error", error_message="Unknown component")

        try:
            if key == cls.KEY_YTDLP:
                has_up, cur_v, lat_v, err = YtDlpUpdater.check_latest_version(timeout=timeout)
                info.current_version = cur_v
                info.latest_version = lat_v
                info.has_update = has_up
                info.error_message = err
                if err:
                    info.status = "Error"
                elif has_up:
                    info.status = "Update available"
                else:
                    info.status = "Up to date"

            elif key == cls.KEY_EJS:
                latest_v = ""
                err = ""
                # Try PyPI first
                try:
                    req = urllib.request.Request(cls.EJS_PYPI_API, headers=headers)
                    with urllib.request.urlopen(req, timeout=timeout) as resp:
                        if resp.status == 200:
                            data = json.loads(resp.read().decode("utf-8"))
                            latest_v = str(data.get("info", {}).get("version", ""))
                except Exception as pypi_err:
                    _log_runtime(f"[EJS] PyPI check failed: {pypi_err}, trying GitHub...")

                # Fallback to GitHub
                if not latest_v:
                    try:
                        req = urllib.request.Request(cls.EJS_GITHUB_API, headers=headers)
                        with urllib.request.urlopen(req, timeout=timeout) as resp:
                            if resp.status == 200:
                                data = json.loads(resp.read().decode("utf-8"))
                                latest_v = str(data.get("tag_name", "")).lstrip("v")
                    except Exception as gh_err:
                        err = f"Could not check EJS updates: {gh_err}"

                if latest_v:
                    info.latest_version = latest_v
                    cur_t = parse_version(info.current_version)
                    lat_t = parse_version(latest_v)
                    info.has_update = lat_t > cur_t
                    info.status = "Update available" if info.has_update else "Up to date"
                else:
                    info.status = "Error"
                    info.error_message = err or "Unable to contact update server"

            elif key == cls.KEY_DENO:
                deno_asset_name = get_deno_release_asset_name()
                latest_v, _, err = cls._fetch_deno_latest_release(
                    headers, deno_asset_name, timeout=timeout
                )

                if latest_v:
                    info.latest_version = latest_v
                    cur_t = parse_version(info.current_version)
                    lat_t = parse_version(latest_v)
                    info.has_update = lat_t > cur_t
                    info.status = "Update available" if info.has_update else "Up to date"
                else:
                    info.status = "Error"
                    info.error_message = err or "Unable to contact update server"

            elif key == cls.KEY_FFMPEG:
                latest_v = ""
                err = ""
                if is_macos():
                    latest_v, err = cls._fetch_macos_ffmpeg_latest_version(headers, timeout=timeout)
                else:
                    # Try Gyan.dev release-version endpoint
                    try:
                        req = urllib.request.Request(cls.FFMPEG_GYAN_VERSION_URL, headers=headers)
                        with urllib.request.urlopen(req, timeout=timeout) as resp:
                            if resp.status == 200:
                                txt = resp.read().decode("utf-8").strip()
                                m = re.search(r"(\d+\.\d+(?:\.\d+)?)", txt)
                                if m:
                                    latest_v = m.group(1)
                    except Exception as gyan_err:
                        _log_runtime(f"[FFMPEG] Gyan version check failed: {gyan_err}")

                    # Fallback to BtbN GitHub Releases
                    if not latest_v:
                        try:
                            req = urllib.request.Request(cls.FFMPEG_BTBN_GITHUB_API, headers=headers)
                            with urllib.request.urlopen(req, timeout=timeout) as resp:
                                if resp.status == 200:
                                    data = json.loads(resp.read().decode("utf-8"))
                                    tag = str(data.get("tag_name", ""))
                                    m = re.search(r"(\d+\.\d+(?:\.\d+)?)", tag)
                                    if m:
                                        latest_v = m.group(1)
                        except Exception as btbn_err:
                            err = f"Could not check FFmpeg updates: {btbn_err}"

                if latest_v:
                    info.latest_version = latest_v
                    cur_t = parse_version(info.current_version)
                    lat_t = parse_version(latest_v)
                    info.has_update = lat_t > cur_t
                    info.status = "Update available" if info.has_update else "Up to date"
                else:
                    info.status = "Error"
                    info.error_message = err or "Unable to contact update server"

            elif key == cls.KEY_GALLERYDL:
                latest_v = ""
                err = ""
                # Try PyPI first
                try:
                    req = urllib.request.Request(cls.GALLERYDL_PYPI_API, headers=headers)
                    with urllib.request.urlopen(req, timeout=timeout) as resp:
                        if resp.status == 200:
                            pypi_data = json.loads(resp.read().decode("utf-8"))
                            latest_v = str(pypi_data.get("info", {}).get("version", ""))
                except Exception as pypi_err:
                    _log_runtime(f"[GALLERY-DL] PyPI check failed: {pypi_err}, trying GitHub...")

                # Fallback to GitHub tag
                if not latest_v:
                    try:
                        req = urllib.request.Request(cls.GALLERYDL_GITHUB_API, headers=headers)
                        with urllib.request.urlopen(req, timeout=timeout) as resp:
                            if resp.status == 200:
                                data = json.loads(resp.read().decode("utf-8"))
                                latest_v = str(data.get("tag_name", "")).lstrip("v")
                    except Exception as gh_err:
                        err = f"Could not check gallery-dl updates: {gh_err}"

                if latest_v:
                    info.latest_version = latest_v
                    cur_t = parse_version(info.current_version)
                    lat_t = parse_version(latest_v)
                    info.has_update = lat_t > cur_t
                    info.status = "Update available" if info.has_update else "Up to date"
                else:
                    info.status = "Error"
                    info.error_message = err or "Unable to contact update server"

        except Exception as e:
            _log_runtime(f"[CHECK EXCEPTION] {key}: {e}")
            info.status = "Error"
            info.error_message = str(e)

        return info

    @classmethod
    def check_all_updates(cls, timeout: int = 8) -> Dict[str, ComponentInfo]:
        """Checks updates for all 4 runtime components."""
        cls.get_installed_versions(force_refresh=True)
        results: Dict[str, ComponentInfo] = {}
        for key in cls.ALL_COMPONENTS:
            results[key] = cls.check_component_update(key, timeout=timeout)
        return results

    # -------------------------------------------------------------------------
    # 3. Component Update Installation (Safe, Validated, Atomic)
    # -------------------------------------------------------------------------

    @classmethod
    def install_update(cls, key: str, is_download_active: bool = False) -> Tuple[bool, str, str]:
        """
        Safely installs an update for the specified component.
        Guarantees:
        1. Refuses to replace binaries if is_download_active is True.
        2. Downloads to temporary file first.
        3. Pre-validates binary execution before replacement.
        4. Keeps .old backup so rollback is immediate if an error occurs.
        5. Relative paths only via core.paths.

        Returns:
            Tuple of (success: bool, new_version: str, error_message: str)
        """
        if is_download_active:
            msg = "Download queue is currently active. Please pause or wait for downloads to complete before updating."
            _log_runtime(f"[INSTALL BLOCKED] {key}: {msg}")
            return False, "", msg

        _log_runtime(f"[INSTALL START] Updating component: {key}")

        if key == cls.KEY_YTDLP:
            res = YtDlpUpdater.install_update()
        elif key == cls.KEY_EJS:
            res = cls._install_ejs_update()
        elif key == cls.KEY_DENO:
            res = cls._install_deno_update()
        elif key == cls.KEY_FFMPEG:
            res = cls._install_ffmpeg_update()
        elif key == cls.KEY_GALLERYDL:
            res = cls._install_gallerydl_update()
        else:
            return False, "", f"Unknown component key: {key}"

        if res[0]:
            cls.invalidate_cache()
            cls.get_installed_versions(force_refresh=True)
        return res

    @classmethod
    def _install_ejs_update(cls) -> Tuple[bool, str, str]:
        """Updates yt-dlp-ejs via pip (dev mode) or wheel extraction (frozen mode)."""
        headers = {"User-Agent": "ChannelHarvest-Downloader/1.0"}
        is_frozen = getattr(sys, "frozen", False)

        # 1. In source mode, try pip install --upgrade yt-dlp-ejs
        if not is_frozen:
            try:
                creation_flags = 0
                if sys.platform == "win32":
                    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                cmd = [sys.executable, "-m", "pip", "install", "--upgrade", "--no-warn-script-location", "yt-dlp-ejs"]
                proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=creation_flags, timeout=120)
                if proc.returncode == 0:
                    import importlib
                    try:
                        import yt_dlp_ejs
                        importlib.reload(yt_dlp_ejs)
                    except Exception:
                        pass
                    info = cls.get_installed_versions().get(cls.KEY_EJS)
                    new_ver = info.current_version if info else "Updated"
                    _log_runtime(f"[EJS] Updated via pip to {new_ver}")
                    return True, new_ver, ""
            except Exception as e:
                _log_runtime(f"[EJS] pip update exception: {e}, falling back to wheel download...")

        # 2. Standalone wheel download to %APPDATA%/ChannelHarvest/packages/
        try:
            req = urllib.request.Request(cls.EJS_PYPI_API, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as resp:
                pypi_data = json.loads(resp.read().decode("utf-8"))

            urls = pypi_data.get("urls", [])
            whl_url = None
            target_ver = pypi_data.get("info", {}).get("version", "Unknown")
            for u in urls:
                if u.get("filename", "").endswith("-none-any.whl") or u.get("filename", "").endswith(".whl"):
                    whl_url = u.get("url")
                    break

            if not whl_url:
                return False, "", "Could not locate compatible wheel package on PyPI."

            pkgs_dir = get_app_data_dir() / "packages"
            pkgs_dir.mkdir(parents=True, exist_ok=True)
            temp_whl = pkgs_dir / "temp_ejs.whl"

            whl_req = urllib.request.Request(whl_url, headers=headers)
            with urllib.request.urlopen(whl_req, timeout=90) as resp:
                with open(temp_whl, "wb") as f:
                    shutil.copyfileobj(resp, f)

            with zipfile.ZipFile(temp_whl, "r") as zf:
                for member in zf.namelist():
                    if member.startswith("yt_dlp_ejs/"):
                        zf.extract(member, pkgs_dir)

            temp_whl.unlink(missing_ok=True)

            if str(pkgs_dir) not in sys.path:
                sys.path.insert(0, str(pkgs_dir))

            import importlib
            importlib.invalidate_caches()
            try:
                import yt_dlp_ejs
                importlib.reload(yt_dlp_ejs)
            except Exception:
                pass

            _log_runtime(f"[EJS] Standalone wheel extracted to {pkgs_dir}, version: {target_ver}")
            return True, target_ver, ""

        except Exception as e:
            _log_runtime(f"[EJS] Install failed: {e}")
            return False, "", f"Failed to update EJS: {e}"

    @classmethod
    def _fetch_deno_latest_release(
        cls, headers: dict, asset_name: str, timeout: int = 8
    ) -> Tuple[str, str, str]:
        """Resolve latest Deno version and zip URL without relying solely on rate-limited GitHub API.

        Returns ``(version, download_url, error_message)``.
        """
        last_err = ""

        # 1. Try GitHub API first (exact asset URL + tag_name)
        try:
            req = urllib.request.Request(cls.DENO_GITHUB_API, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    tag_name = str(data.get("tag_name", "")).lstrip("v").strip()
                    if tag_name:
                        asset_url = ""
                        for asset in data.get("assets", []):
                            if asset.get("name") == asset_name:
                                asset_url = str(asset.get("browser_download_url", "") or "")
                                break
                        if not asset_url:
                            asset_url = (
                                f"https://github.com/denoland/deno/releases/download/"
                                f"v{tag_name}/{asset_name}"
                            )
                        return tag_name, asset_url, ""
        except Exception as e:
            last_err = str(e)

        # 2. Fallback: dl.deno.land/release-latest.txt (unrate-limited official endpoint)
        try:
            req = urllib.request.Request(cls.DENO_LATEST_TXT_URL, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    body = resp.read().decode("utf-8", errors="ignore").strip()
                    m = re.search(r"v?(\d+\.\d+\.\d+(?:[.-]\w+)*)", body)
                    if m:
                        version = m.group(1)
                        dl_url = f"https://dl.deno.land/release/v{version}/{asset_name}"
                        return version, dl_url, ""
        except Exception as e:
            if not last_err:
                last_err = str(e)

        # 3. Fallback: GitHub web redirect /releases/latest -> /releases/tag/vX.Y.Z
        try:
            req = urllib.request.Request(cls.DENO_GITHUB_LATEST_WEB_URL, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                final_url = resp.geturl()
                m = re.search(r"/tag/v?(\d+\.\d+\.\d+(?:[.-]\w+)*)", final_url)
                if m:
                    version = m.group(1)
                    dl_url = (
                        f"https://github.com/denoland/deno/releases/download/"
                        f"v{version}/{asset_name}"
                    )
                    return version, dl_url, ""
        except Exception as e:
            if not last_err:
                last_err = str(e)

        return (
            "",
            "",
            f"Could not check Deno updates: {last_err or 'Unable to contact update server'}",
        )

    @classmethod
    def _install_deno_update(cls) -> Tuple[bool, str, str]:
        """Downloads official Deno zip, verifies deno --version, and atomically replaces it."""
        headers = {"User-Agent": "ChannelHarvest-Downloader/1.0"}
        deno_asset_name = get_deno_release_asset_name()
        deno_bin_name = executable_name("deno")

        # 1. Fetch latest release info to get asset download URL
        tag_name, asset_url, err = cls._fetch_deno_latest_release(
            headers, deno_asset_name, timeout=15
        )
        if not asset_url:
            _log_runtime(f"[DENO] Failed to query release assets: {err}")
            return False, "", f"Failed to locate Deno download URL: {err}"

        # 2. Determine target directories
        runtime_dir = get_runtime_dir()
        target_dir = runtime_dir if _is_dir_writable(runtime_dir) else get_user_runtime_dir()
        target_dir.mkdir(parents=True, exist_ok=True)

        temp_zip = target_dir / "temp_deno.zip"
        temp_exe = target_dir / f"{deno_bin_name}.new"
        final_exe = target_dir / deno_bin_name
        old_backup = target_dir / f"{deno_bin_name}.old"

        try:
            # Download zip
            _log_runtime(f"[DENO] Downloading {asset_url} to {temp_zip}...")
            dl_req = urllib.request.Request(asset_url, headers=headers)
            with urllib.request.urlopen(dl_req, timeout=120) as resp:
                with open(temp_zip, "wb") as f:
                    shutil.copyfileobj(resp, f)

            # Unpack deno binary
            with zipfile.ZipFile(temp_zip, "r") as zf:
                member_name = next((n for n in zf.namelist() if n == deno_bin_name or n.endswith(f"/{deno_bin_name}")), None)
                if not member_name:
                    temp_zip.unlink(missing_ok=True)
                    return False, "", f"Downloaded zip did not contain {deno_bin_name}"
                with zf.open(member_name) as src, open(temp_exe, "wb") as dst:
                    shutil.copyfileobj(src, dst)

            temp_zip.unlink(missing_ok=True)
            prepare_downloaded_executable(temp_exe)

            # Verify the new binary executes
            test_proc = subprocess.run(
                [str(temp_exe), "--version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
                **subprocess_no_window_kwargs(),
            )

            if test_proc.returncode != 0 or not test_proc.stdout.strip():
                temp_exe.unlink(missing_ok=True)
                err_msg = f"Downloaded Deno binary failed execution test: {test_proc.stderr}"
                _log_runtime(f"[DENO ERROR] {err_msg}")
                return False, "", err_msg

            # Parse new version
            first_line = test_proc.stdout.strip().splitlines()[0]
            m = re.search(r"deno\s+([0-9]+\.[0-9]+(?:\.[0-9]+)?)", first_line, re.IGNORECASE)
            new_ver = m.group(1) if m else tag_name

            # Atomically swap
            if old_backup.exists():
                old_backup.unlink(missing_ok=True)
            if final_exe.exists():
                try:
                    final_exe.rename(old_backup)
                except Exception:
                    pass

            temp_exe.replace(final_exe)
            old_backup.unlink(missing_ok=True)

            DenoChecker._cached_result = None  # Reset detection cache
            _log_runtime(f"[DENO SUCCESS] Deno updated to {new_ver} at {final_exe}")
            return True, new_ver, ""

        except Exception as e:
            _log_runtime(f"[DENO EXCEPTION] {e}")
            temp_zip.unlink(missing_ok=True)
            temp_exe.unlink(missing_ok=True)
            # Restore backup if needed
            if old_backup.exists() and not final_exe.exists():
                try:
                    old_backup.rename(final_exe)
                except Exception:
                    pass
            return False, "", f"Deno update failed: {e}"

    @classmethod
    def _install_ffmpeg_update(cls) -> Tuple[bool, str, str]:
        """Downloads official FFmpeg build for the active OS, verifies -version, and atomically replaces it."""
        headers = {"User-Agent": "ChannelHarvest-Downloader/1.0"}
        ffmpeg_bin_name = executable_name("ffmpeg")
        ffprobe_bin_name = executable_name("ffprobe")

        runtime_dir = get_runtime_dir()
        target_dir = runtime_dir if _is_dir_writable(runtime_dir) else get_user_runtime_dir()
        target_dir.mkdir(parents=True, exist_ok=True)

        temp_zip = target_dir / "temp_ffmpeg.zip"
        temp_probe_zip = target_dir / "temp_ffprobe.zip"
        temp_ffmpeg = target_dir / f"{ffmpeg_bin_name}.new"
        temp_ffprobe = target_dir / f"{ffprobe_bin_name}.new"
        final_ffmpeg = target_dir / ffmpeg_bin_name
        final_ffprobe = target_dir / ffprobe_bin_name
        old_ffmpeg_backup = target_dir / f"{ffmpeg_bin_name}.old"
        old_ffprobe_backup = target_dir / f"{ffprobe_bin_name}.old"

        try:
            if is_macos():
                _log_runtime(f"[FFMPEG] Downloading macOS arm64 {cls.FFMPEG_MAC_ARM64_DOWNLOAD_URL}...")
                dl_req = urllib.request.Request(cls.FFMPEG_MAC_ARM64_DOWNLOAD_URL, headers=headers)
                with urllib.request.urlopen(dl_req, timeout=300) as resp, open(temp_zip, "wb") as f:
                    shutil.copyfileobj(resp, f)

                with zipfile.ZipFile(temp_zip, "r") as zf:
                    ffmpeg_member = next((n for n in zf.namelist() if n == "ffmpeg" or n.endswith("/ffmpeg")), None)
                    if not ffmpeg_member:
                        temp_zip.unlink(missing_ok=True)
                        return False, "", "Downloaded macOS archive did not contain ffmpeg"
                    with zf.open(ffmpeg_member) as src, open(temp_ffmpeg, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                temp_zip.unlink(missing_ok=True)

                try:
                    probe_req = urllib.request.Request(cls.FFPROBE_MAC_ARM64_DOWNLOAD_URL, headers=headers)
                    with urllib.request.urlopen(probe_req, timeout=300) as resp, open(temp_probe_zip, "wb") as f:
                        shutil.copyfileobj(resp, f)
                    with zipfile.ZipFile(temp_probe_zip, "r") as zf:
                        probe_member = next((n for n in zf.namelist() if n == "ffprobe" or n.endswith("/ffprobe")), None)
                        if probe_member:
                            with zf.open(probe_member) as src, open(temp_ffprobe, "wb") as dst:
                                shutil.copyfileobj(src, dst)
                    temp_probe_zip.unlink(missing_ok=True)
                except Exception as probe_err:
                    _log_runtime(f"[FFMPEG] Optional macOS ffprobe download failed ({probe_err}), continuing with ffmpeg.")
                    temp_probe_zip.unlink(missing_ok=True)
            else:
                _log_runtime(f"[FFMPEG] Downloading {cls.FFMPEG_GYAN_DOWNLOAD_URL} to {temp_zip}...")
                dl_req = urllib.request.Request(cls.FFMPEG_GYAN_DOWNLOAD_URL, headers=headers)
                with urllib.request.urlopen(dl_req, timeout=300) as resp:
                    with open(temp_zip, "wb") as f:
                        shutil.copyfileobj(resp, f)

                # Unpack ffmpeg.exe and ffprobe.exe
                with zipfile.ZipFile(temp_zip, "r") as zf:
                    ffmpeg_member = None
                    ffprobe_member = None
                    for name in zf.namelist():
                        if name.endswith("bin/ffmpeg.exe") or name.endswith("/ffmpeg.exe") or name == "ffmpeg.exe":
                            ffmpeg_member = name
                        elif name.endswith("bin/ffprobe.exe") or name.endswith("/ffprobe.exe") or name == "ffprobe.exe":
                            ffprobe_member = name

                    if not ffmpeg_member:
                        temp_zip.unlink(missing_ok=True)
                        return False, "", "Downloaded archive did not contain ffmpeg.exe"

                    with zf.open(ffmpeg_member) as src, open(temp_ffmpeg, "wb") as dst:
                        shutil.copyfileobj(src, dst)

                    if ffprobe_member:
                        with zf.open(ffprobe_member) as src, open(temp_ffprobe, "wb") as dst:
                            shutil.copyfileobj(src, dst)

                temp_zip.unlink(missing_ok=True)

            prepare_downloaded_executable(temp_ffmpeg)
            if temp_ffprobe.exists():
                prepare_downloaded_executable(temp_ffprobe)

            # Verify the new ffmpeg runs
            test_proc = subprocess.run(
                [str(temp_ffmpeg), "-version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
                **subprocess_no_window_kwargs(),
            )

            if test_proc.returncode != 0 or not test_proc.stdout.strip():
                temp_ffmpeg.unlink(missing_ok=True)
                temp_ffprobe.unlink(missing_ok=True)
                err_msg = f"Downloaded FFmpeg binary failed execution test: {test_proc.stderr}"
                _log_runtime(f"[FFMPEG ERROR] {err_msg}")
                return False, "", err_msg

            # Parse new version
            first_line = test_proc.stdout.strip().splitlines()[0]
            m = re.search(r"ffmpeg\s+version\s+(\d+\.\d+(?:\.\d+)?)", first_line, re.IGNORECASE)
            if not m:
                m = re.search(r"ffmpeg\s+version\s+([0-9A-Za-z_\.\-]+)", first_line, re.IGNORECASE)
            new_ver = m.group(1) if m else "Updated"

            # Atomically swap ffmpeg.exe
            if old_ffmpeg_backup.exists():
                old_ffmpeg_backup.unlink(missing_ok=True)
            if final_ffmpeg.exists():
                try:
                    final_ffmpeg.rename(old_ffmpeg_backup)
                except Exception:
                    pass
            temp_ffmpeg.replace(final_ffmpeg)
            old_ffmpeg_backup.unlink(missing_ok=True)

            # Atomically swap ffprobe.exe if present
            if temp_ffprobe.exists():
                if old_ffprobe_backup.exists():
                    old_ffprobe_backup.unlink(missing_ok=True)
                if final_ffprobe.exists():
                    try:
                        final_ffprobe.rename(old_ffprobe_backup)
                    except Exception:
                        pass
                temp_ffprobe.replace(final_ffprobe)
                old_ffprobe_backup.unlink(missing_ok=True)

            FFmpegChecker._cached_result = None  # Reset cache
            _log_runtime(f"[FFMPEG SUCCESS] FFmpeg updated to {new_ver} at {final_ffmpeg}")
            return True, new_ver, ""

        except Exception as e:
            _log_runtime(f"[FFMPEG EXCEPTION] {e}")
            temp_zip.unlink(missing_ok=True)
            temp_probe_zip.unlink(missing_ok=True)
            temp_ffmpeg.unlink(missing_ok=True)
            temp_ffprobe.unlink(missing_ok=True)
            if old_ffmpeg_backup.exists() and not final_ffmpeg.exists():
                try:
                    old_ffmpeg_backup.rename(final_ffmpeg)
                except Exception:
                    pass
            if old_ffprobe_backup.exists() and not final_ffprobe.exists():
                try:
                    old_ffprobe_backup.rename(final_ffprobe)
                except Exception:
                    pass
            return False, "", f"FFmpeg update failed: {e}"

    @classmethod
    def _install_gallerydl_update(cls) -> Tuple[bool, str, str]:
        """Safely updates gallery-dl via pip (dev mode) or wheel extraction (frozen mode)."""
        headers = {"User-Agent": "ChannelHarvest-Downloader/1.0"}
        is_frozen = getattr(sys, "frozen", False)

        # 1. In source mode, try pip install --upgrade gallery-dl
        if not is_frozen:
            try:
                creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if sys.platform == "win32" else 0
                cmd = [sys.executable, "-m", "pip", "install", "--upgrade", "--no-warn-script-location", "gallery-dl"]
                proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=creation_flags, timeout=120)
                if proc.returncode == 0:
                    from downloader.gallerydl_engine import GalleryDlEngine
                    GalleryDlEngine.invalidate_cache()
                    det = GalleryDlEngine.detect_runtime(force_refresh=True)
                    new_ver = det.version if det.available else "Updated"
                    _log_runtime(f"[GALLERY-DL] Updated via pip to {new_ver}")
                    return True, new_ver, ""
            except Exception as e:
                _log_runtime(f"[GALLERY-DL] pip update failed: {e}, falling back to wheel download...")

        # 2. Standalone wheel download to %APPDATA%/ChannelHarvest/packages/
        try:
            req = urllib.request.Request(cls.GALLERYDL_PYPI_API, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as resp:
                pypi_data = json.loads(resp.read().decode("utf-8"))

            urls = pypi_data.get("urls", [])
            whl_url = None
            target_ver = pypi_data.get("info", {}).get("version", "Unknown")
            for u in urls:
                if u.get("filename", "").endswith("-none-any.whl") or u.get("filename", "").endswith(".whl"):
                    whl_url = u.get("url")
                    break

            if not whl_url:
                return False, "", "Could not locate compatible gallery-dl wheel on PyPI."

            pkgs_dir = get_app_data_dir() / "packages"
            pkgs_dir.mkdir(parents=True, exist_ok=True)
            temp_whl = pkgs_dir / "temp_gallerydl.whl"

            whl_req = urllib.request.Request(whl_url, headers=headers)
            with urllib.request.urlopen(whl_req, timeout=90) as resp:
                with open(temp_whl, "wb") as f:
                    shutil.copyfileobj(resp, f)

            with zipfile.ZipFile(temp_whl, "r") as zf:
                for member in zf.namelist():
                    if member.startswith("gallery_dl/") or member.startswith("gallery_dl-"):
                        zf.extract(member, pkgs_dir)

            temp_whl.unlink(missing_ok=True)

            if str(pkgs_dir) not in sys.path:
                sys.path.insert(0, str(pkgs_dir))

            import importlib
            importlib.invalidate_caches()
            try:
                import gallery_dl
                importlib.reload(gallery_dl)
            except Exception:
                pass

            from downloader.gallerydl_engine import GalleryDlEngine
            GalleryDlEngine.invalidate_cache()
            _log_runtime(f"[GALLERY-DL] Standalone wheel extracted to {pkgs_dir}, version: {target_ver}")
            return True, target_ver, ""

        except Exception as e:
            _log_runtime(f"[GALLERY-DL] Install failed: {e}")
            return False, "", f"Failed to update gallery-dl: {e}"


# =============================================================================
# Background QThread Workers for UI Responsiveness
# =============================================================================

class CheckRuntimeWorker(QThread):
    """
    Background worker thread checking all 4 runtime components without blocking the GUI.
    """
    # Emits dict of {component_key: ComponentInfo}
    check_completed = Signal(dict)
    progress = Signal(str)

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)

    def run(self):
        self.progress.emit("Checking runtime updates...")
        results = RuntimeManager.check_all_updates()
        self.check_completed.emit(results)


class InstallRuntimeWorker(QThread):
    """
    Background worker thread installing updates for specified components.
    """
    # (component_key, success, new_ver, error_msg)
    component_finished = Signal(str, bool, str, str)
    # (total_success, total_failed)
    all_finished = Signal(int, int)
    progress = Signal(str, str)

    def __init__(self, components_to_update: List[str], is_download_active: bool = False, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.components = list(components_to_update)
        self.is_download_active = is_download_active

    def run(self):
        success_count = 0
        fail_count = 0

        for key in self.components:
            self.progress.emit(key, "Updating...")
            success, new_ver, err = RuntimeManager.install_update(key, is_download_active=self.is_download_active)
            if success:
                success_count += 1
            else:
                fail_count += 1
            self.component_finished.emit(key, success, new_ver, err)

        self.all_finished.emit(success_count, fail_count)


class DetectRuntimeWorker(QThread):
    """
    Background worker thread detecting installed versions for all 4 runtime components
    without blocking the GUI thread.
    """
    detection_completed = Signal(dict)

    def __init__(self, force_refresh: bool = False, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.force_refresh = force_refresh

    def run(self):
        try:
            results = RuntimeManager.get_installed_versions(force_refresh=self.force_refresh)
            self.detection_completed.emit(results)
        except Exception:
            pass

