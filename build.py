"""
build.py
Production Build and Release Automation Script for Channel Harvest.

Performs:
1. Environment and dependency verification.
2. Multi-resolution icon generation (if missing).
3. Bundled binary staging (ffmpeg.exe, ffprobe.exe, yt-dlp.exe).
4. PyInstaller onedir freeze with version metadata and resources.
5. Runtime binaries deployment to distribution bundle.
6. Standalone portable ZIP creation (ChannelHarvest-Portable-v<version>.zip).
7. Inno Setup installer compilation (ChannelHarvest-Setup-v<version>.exe).
8. SHA-256 checksum generation (SHA256SUMS.txt).
"""

import os
import re
import sys
import shutil
import hashlib
import zipfile
import argparse
import subprocess
from pathlib import Path
from typing import Optional, List, Dict

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.version import __version__, __app_name__
from downloader.updater import parse_version, validate_standalone_ytdlp

MIN_YTDLP_VERSION = "2026.12.06"
MIN_GALLERYDL_VERSION = "1.32.22"
MIN_FFMPEG_VERSION = "9.1"
FFMPEG_WIN_DOWNLOAD_URL = f"https://github.com/GyanD/codexffmpeg/releases/download/{MIN_FFMPEG_VERSION}/ffmpeg-{MIN_FFMPEG_VERSION}-essentials_build.zip"
FFMPEG_WIN_FALLBACK_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"


def _is_running_in_wine() -> bool:
    """Returns True when executing under Wine on macOS/Linux."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        return hasattr(ctypes.windll.ntdll, "wine_get_version")
    except Exception:
        return "WINELOADER" in os.environ


def _validate_ytdlp_for_build(candidate_path: Path):
    """Validate standalone yt-dlp.exe, handling Wine's PyInstaller-onefile _MEI bootloader restriction."""
    is_valid, reason, info = validate_standalone_ytdlp(candidate_path)
    if is_valid:
        return True, reason, info

    if _is_running_in_wine() and "Security validation failure" in (reason or ""):
        try:
            import struct
            import pefile
            from PyInstaller.archive.readers import CArchiveReader

            data = candidate_path.read_bytes()
            if len(data) < 5 * 1024 * 1024:
                return False, reason, info
            pe_off = struct.unpack_from("<I", data, 0x3C)[0]
            machine = struct.unpack_from("<H", data, pe_off + 4)[0]
            if machine != 0x8664:
                return False, reason, info

            reader = CArchiveReader(str(candidate_path))
            pyz_name = "PYZ-00.pyz" if "PYZ-00.pyz" in reader.toc else "PYZ.pyz"
            pyz = reader.open_embedded_archive(pyz_name)
            if "yt_dlp.version" not in pyz.toc or not any("curl_cffi" in k for k in pyz.toc):
                return False, reason, info

            pe = pefile.PE(data=data, fast_load=False)
            ver_str = ""
            for fi in getattr(pe, "FileInfo", []):
                for entry in fi:
                    if hasattr(entry, "StringTable"):
                        for st in entry.StringTable:
                            raw = st.entries.get(b"ProductVersion") or st.entries.get(b"FileVersion")
                            if raw:
                                ver_str = raw.decode("utf-8", errors="ignore").strip()
                                break

            info = dict(info)
            info.update({
                "machine": "x86_64",
                "version": ver_str or info.get("version") or "",
                "build_type": "Official Standalone (PyInstaller x64, verified via PE/PYZ under Wine)",
                "curl_cffi": "Available",
                "impersonation": "Available (curl_cffi)",
            })
            return bool(info["version"]), "" if info["version"] else reason, info
        except Exception as wine_err:
            return False, f"{reason} (Wine structural check failed: {wine_err})", info

    return False, reason, info


def _probe_binary_version(bin_path: Path) -> str:
    """Return parsed version string (e.g. '9.1') from running ``<bin> -version``, or ''."""
    try:
        res = subprocess.run(
            [str(bin_path), "-version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        if res.returncode == 0:
            m = re.search(r"version\s+(?:n)?(\d+(?:\.\d+)+)", res.stdout)
            if m:
                return m.group(1)
    except Exception:
        pass
    return ""


def print_step(step_name: str) -> None:
    print("\n" + "=" * 70)
    print(f">> {step_name}")
    print("=" * 70)


def print_success(msg: str) -> None:
    print(f"[SUCCESS] {msg}")


def print_error(msg: str) -> None:
    print(f"[ERROR] {msg}", file=sys.stderr)


def calculate_sha256(file_path: Path) -> str:
    """Calculates SHA-256 hexadecimal digest for a file."""
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def find_inno_setup() -> Optional[Path]:
    """Locates ISCC.exe compiler."""
    # 1. System PATH
    iscc_path = shutil.which("ISCC.exe") or shutil.which("iscc")
    if iscc_path:
        return Path(iscc_path)

    # 2. Common Windows locations (Inno Setup 7 & 6)
    candidates: List[Path] = []
    for ver_dir in ("Inno Setup 7", "Inno Setup 6"):
        candidates.extend([
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / ver_dir / "ISCC.exe",
            Path("C:/Users/Admin/AppData/Local/Programs") / ver_dir / "ISCC.exe",
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / ver_dir / "ISCC.exe",
            Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / ver_dir / "ISCC.exe",
        ])
    for c in candidates:
        if c.is_file():
            return c
    return None


def ensure_icon() -> None:
    """Ensures multi-resolution ChannelHarvest.ico exists."""
    ico_path = PROJECT_ROOT / "ChannelHarvest.ico"
    png_path = PROJECT_ROOT / "Channel Harvest__Logo.png"

    if not ico_path.exists() and png_path.exists():
        print_step("Generating ChannelHarvest.ico from Logo PNG")
        try:
            from PIL import Image
            img = Image.open(png_path)
            img.save(
                ico_path,
                format="ICO",
                sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
            )
            print_success(f"Generated {ico_path}")
        except Exception as e:
            print_error(f"Failed to generate icon: {e}")


def ensure_dependencies() -> bool:
    """Verifies that yt-dlp, yt-dlp-ejs, and curl_cffi are installed and compatible."""
    print_step("Verifying Python Dependencies (yt-dlp, yt-dlp-ejs, curl_cffi, gallery-dl)")
    all_ok = True
    try:
        import yt_dlp
        ytdlp_ver = str(getattr(yt_dlp.version, "__version__", "0"))
        if parse_version(ytdlp_ver) < parse_version(MIN_YTDLP_VERSION):
            print(f"[INFO] yt-dlp {ytdlp_ver} < {MIN_YTDLP_VERSION}, upgrading...")
            subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", f"yt-dlp>={MIN_YTDLP_VERSION}"], check=True)
            import importlib
            importlib.reload(yt_dlp)
            importlib.reload(yt_dlp.version)
            ytdlp_ver = str(getattr(yt_dlp.version, "__version__", "unknown"))
        print_success(f"yt-dlp version: {ytdlp_ver}")
    except Exception as e:
        print_error(f"Missing or outdated dependency yt-dlp: {e}")
        all_ok = False

    try:
        import yt_dlp_ejs
        print_success(f"yt-dlp-ejs version: {getattr(yt_dlp_ejs, 'version', 'unknown')}")
    except ImportError as e:
        print_error(f"Missing dependency: {e}. Installing yt-dlp-ejs...")
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "yt-dlp-ejs"], check=True)
            print_success("yt-dlp-ejs installed.")
        except Exception as install_err:
            print_error(f"Failed to install yt-dlp-ejs: {install_err}")
            all_ok = False

    try:
        import curl_cffi
        print_success(f"curl_cffi version: {getattr(curl_cffi, '__version__', 'unknown')}")
    except ImportError as e:
        print_error(f"Missing dependency: {e}. Installing curl_cffi...")
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "curl_cffi"], check=True)
            print_success("curl_cffi installed.")
        except Exception as install_err:
            print_error(f"Failed to install curl_cffi: {install_err}")
            all_ok = False

    try:
        import gallery_dl
        gdl_ver = str(getattr(gallery_dl, "__version__", "0"))
        if parse_version(gdl_ver) < parse_version(MIN_GALLERYDL_VERSION):
            print(f"[INFO] gallery-dl {gdl_ver} < {MIN_GALLERYDL_VERSION}, upgrading...")
            subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", f"gallery-dl>={MIN_GALLERYDL_VERSION}"], check=True)
            import importlib
            importlib.reload(gallery_dl)
            gdl_ver = str(getattr(gallery_dl, "__version__", "unknown"))
        print_success(f"gallery-dl version: {gdl_ver}")
    except ImportError as e:
        print_error(f"Missing dependency: {e}. Installing gallery-dl...")
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", f"gallery-dl>={MIN_GALLERYDL_VERSION}"], check=True)
            print_success("gallery-dl installed.")
        except Exception as install_err:
            print_error(f"Failed to install gallery-dl: {install_err}")
            all_ok = False
    except Exception as e:
        print_error(f"Failed to verify/upgrade gallery-dl: {e}")
        all_ok = False

    try:
        import PIL
        print_success(f"Pillow version: {getattr(PIL, '__version__', 'unknown')}")
    except ImportError as e:
        print_error(f"Missing dependency: {e}. Installing Pillow...")
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "Pillow>=10.0.0"], check=True)
            print_success("Pillow installed.")
        except Exception as install_err:
            print_error(f"Failed to install Pillow: {install_err}")
            all_ok = False

    def _certifi_is_valid() -> bool:
        import importlib
        importlib.invalidate_caches()
        if "certifi" in sys.modules:
            del sys.modules["certifi"]
        mod = importlib.import_module("certifi")
        where_fn = getattr(mod, "where", None)
        return callable(where_fn) and Path(where_fn()).is_file()

    try:
        if not _certifi_is_valid():
            raise ImportError("certifi missing callable where() or cacert.pem")
        import certifi
        print_success(f"certifi bundle: {certifi.where()}")
    except Exception as e:
        print_error(f"Invalid or missing dependency certifi ({e}). Installing certifi...")
        try:
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "--force-reinstall", "certifi>=2024.0.0"],
                check=True,
            )
            if not _certifi_is_valid():
                raise RuntimeError("certifi remains invalid after reinstall")
            import certifi
            print_success(f"certifi installed: {certifi.where()}")
        except Exception as install_err:
            print_error(f"Failed to verify/install certifi: {install_err}")
            all_ok = False

    return all_ok


def stage_runtime_binaries(target_dir: Path) -> bool:
    """
    Stages ffmpeg.exe, ffprobe.exe, yt-dlp.exe, and deno.exe into target_dir.
    Enforces that yt-dlp.exe is an official standalone Windows x64 binary with curl_cffi.
    Rejects pip wrappers, simple_launcher stubs, and developer Python-dependent scripts.
    """
    print_step("Staging Runtime Binaries (ffmpeg, ffprobe, yt-dlp, deno)")
    target_dir.mkdir(parents=True, exist_ok=True)
    all_ok = True

    # -------------------------------------------------------------------------
    # 1. Stage yt-dlp.exe (Strict standalone Windows x64 binary requirement)
    # -------------------------------------------------------------------------
    print("[INFO] Checking standalone yt-dlp.exe requirement...")
    dest_ytdlp = target_dir / "yt-dlp.exe"
    ytdlp_ready = False

    # Check existing binary in target_dir
    if dest_ytdlp.is_file():
        is_valid, reason, info = _validate_ytdlp_for_build(dest_ytdlp)
        cur_ver = str(info.get("version") or "")
        if is_valid and parse_version(cur_ver) >= parse_version(MIN_YTDLP_VERSION):
            print_success(
                f"Existing standalone yt-dlp ready: {dest_ytdlp} "
                f"(v{info.get('version')}, {info.get('build_type')}, {dest_ytdlp.stat().st_size:,} bytes, {info.get('impersonation')})"
            )
            ytdlp_ready = True
        else:
            why = reason if not is_valid else f"version {cur_ver} < {MIN_YTDLP_VERSION}"
            print(f"[WARNING] Existing binary at {dest_ytdlp} requires update/replacement: {why}")
            dest_ytdlp.unlink(missing_ok=True)

    # Check project runtime directory if target_dir is different
    if not ytdlp_ready and target_dir.resolve() != (PROJECT_ROOT / "runtime").resolve():
        proj_ytdlp = PROJECT_ROOT / "runtime" / "yt-dlp.exe"
        if proj_ytdlp.is_file():
            is_valid, reason, info = _validate_ytdlp_for_build(proj_ytdlp)
            cur_ver = str(info.get("version") or "")
            if is_valid and parse_version(cur_ver) >= parse_version(MIN_YTDLP_VERSION):
                shutil.copy2(proj_ytdlp, dest_ytdlp)
                print_success(
                    f"Staged standalone yt-dlp from project runtime: {proj_ytdlp} -> {dest_ytdlp} "
                    f"(v{info.get('version')}, {info.get('build_type')})"
                )
                ytdlp_ready = True
            else:
                why = reason if not is_valid else f"version {cur_ver} < {MIN_YTDLP_VERSION}"
                print(f"[WARNING] Project runtime binary {proj_ytdlp} skipped: {why}")

    # Fallback download official standalone Windows x64 release
    if not ytdlp_ready:
        print("[INFO] Downloading official standalone yt-dlp.exe from GitHub Releases...")
        import urllib.request

        download_urls = [
            f"https://github.com/yt-dlp/yt-dlp/releases/download/{MIN_YTDLP_VERSION}/yt-dlp.exe",
            "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe",
        ]
        temp_dest = target_dir / "temp_yt-dlp.exe"
        if temp_dest.exists():
            temp_dest.unlink(missing_ok=True)

        download_success = False
        for url in download_urls:
            try:
                print(f"[INFO] Fetching {url}...")
                req = urllib.request.Request(
                    url,
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ChannelHarvest-Build"},
                )
                with urllib.request.urlopen(req, timeout=120) as resp, open(temp_dest, "wb") as out_f:
                    shutil.copyfileobj(resp, out_f)

                # Validate downloaded binary before accepting
                is_valid, reason, info = _validate_ytdlp_for_build(temp_dest)
                if is_valid:
                    if dest_ytdlp.exists():
                        dest_ytdlp.unlink(missing_ok=True)
                    temp_dest.replace(dest_ytdlp)
                    print_success(
                        f"Downloaded and validated official standalone yt-dlp to {dest_ytdlp} "
                        f"(v{info.get('version')}, {info.get('build_type')}, {dest_ytdlp.stat().st_size:,} bytes)"
                    )
                    download_success = True
                    ytdlp_ready = True
                    break
                else:
                    print_error(f"Downloaded yt-dlp binary from {url} failed validation: {reason}")
                    temp_dest.unlink(missing_ok=True)
            except Exception as dl_err:
                print_error(f"Download failed from {url}: {dl_err}")
                if temp_dest.exists():
                    temp_dest.unlink(missing_ok=True)

        if not download_success:
            print_error(
                "FATAL: Could not locate or download a valid official standalone Windows x64 yt-dlp binary.\n"
                "Release build aborted to prevent bundling broken/python-dependent wrappers."
            )
            all_ok = False

    # -------------------------------------------------------------------------
    # 2. Stage other runtime binaries (ffmpeg, ffprobe, deno)
    #    (Excludes developer Python directories from search paths)
    # -------------------------------------------------------------------------
    other_binaries = ["ffmpeg.exe", "ffprobe.exe", "deno.exe"]
    search_paths = [
        PROJECT_ROOT / "runtime",
        Path(os.environ.get("USERPROFILE", "")) / ".deno" / "bin",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages",
    ]

    for bin_name in other_binaries:
        dest_bin = target_dir / bin_name
        is_ffmpeg_pair = bin_name in ("ffmpeg.exe", "ffprobe.exe")
        if dest_bin.is_file() and dest_bin.stat().st_size > 0:
            if is_ffmpeg_pair:
                cur_ver = _probe_binary_version(dest_bin)
                if cur_ver and parse_version(cur_ver) >= parse_version(MIN_FFMPEG_VERSION):
                    print_success(
                        f"Existing binary ready: {dest_bin} v{cur_ver} ({dest_bin.stat().st_size:,} bytes)"
                    )
                    continue
                if cur_ver:
                    print(
                        f"[INFO] Existing {bin_name} ({cur_ver}) is older than {MIN_FFMPEG_VERSION}; updating..."
                    )
                else:
                    print_success(f"Existing binary ready: {dest_bin} ({dest_bin.stat().st_size:,} bytes)")
                    continue
            else:
                print_success(f"Existing binary ready: {dest_bin} ({dest_bin.stat().st_size:,} bytes)")
                continue

        found_path: Optional[Path] = None

        # Search candidates
        for sp in search_paths:
            if not sp.exists():
                continue
            cand = sp / bin_name
            if cand.is_file():
                if is_ffmpeg_pair:
                    cver = _probe_binary_version(cand)
                    if cver and parse_version(cver) < parse_version(MIN_FFMPEG_VERSION):
                        continue
                found_path = cand
                break
            # Recursive check in WinGet Packages
            if "WinGet" in str(sp):
                matches = list(sp.glob(f"**/{bin_name}"))
                for mpath in matches:
                    if is_ffmpeg_pair:
                        cver = _probe_binary_version(mpath)
                        if cver and parse_version(cver) < parse_version(MIN_FFMPEG_VERSION):
                            continue
                    found_path = mpath
                    break
                if found_path:
                    break

        # Check system PATH
        if not found_path:
            which_res = shutil.which(bin_name)
            if which_res:
                cand = Path(which_res)
                cver = _probe_binary_version(cand) if is_ffmpeg_pair else ""
                if not (is_ffmpeg_pair and cver and parse_version(cver) < parse_version(MIN_FFMPEG_VERSION)):
                    found_path = cand

        if found_path and found_path.is_file():
            shutil.copy2(found_path, dest_bin)
            print_success(f"Staged {bin_name} from {found_path} -> {dest_bin}")
        else:
            import urllib.request

            if bin_name == "deno.exe":
                print("[INFO] Downloading official Deno runtime from GitHub Releases...")
                zip_temp = target_dir / "deno_temp.zip"
                url = "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip"
                try:
                    urllib.request.urlretrieve(url, zip_temp)
                    with zipfile.ZipFile(zip_temp, "r") as zf:
                        zf.extract("deno.exe", target_dir)
                    zip_temp.unlink(missing_ok=True)
                    print_success(f"Downloaded and unpacked {bin_name} to {dest_bin}")
                except Exception as e:
                    print_error(f"Failed to download {bin_name}: {e}")
                    all_ok = False
            elif is_ffmpeg_pair:
                zip_temp = target_dir / "ffmpeg_win_temp.zip"
                downloaded = False
                for ff_url in (FFMPEG_WIN_DOWNLOAD_URL, FFMPEG_WIN_FALLBACK_URL):
                    try:
                        print(f"[INFO] Downloading Windows FFmpeg runtime from {ff_url}...")
                        req = urllib.request.Request(
                            ff_url, headers={"User-Agent": "ChannelHarvest-Build/1.0"}
                        )
                        with urllib.request.urlopen(req, timeout=300) as resp, open(zip_temp, "wb") as out_f:
                            shutil.copyfileobj(resp, out_f)
                        with zipfile.ZipFile(zip_temp, "r") as zf:
                            for target_exe in ("ffmpeg.exe", "ffprobe.exe"):
                                member = next(
                                    (
                                        n
                                        for n in zf.namelist()
                                        if n.endswith(f"/{target_exe}") or n == target_exe
                                    ),
                                    None,
                                )
                                if member:
                                    with zf.open(member) as src, open(target_dir / target_exe, "wb") as dst:
                                        shutil.copyfileobj(src, dst)
                        downloaded = dest_bin.is_file() and dest_bin.stat().st_size > 0
                        if downloaded:
                            break
                    except Exception as e:
                        print(f"[WARNING] Download failed from {ff_url}: {e}")
                zip_temp.unlink(missing_ok=True)
                if downloaded:
                    print_success(f"Downloaded and unpacked {bin_name} to {dest_bin}")
                else:
                    print_error(f"Could not locate or download required binary: {bin_name}")
                    all_ok = False
            else:
                print_error(f"Could not locate required binary: {bin_name}")
                all_ok = False

    return all_ok


def clean_build_artifacts() -> None:
    """Removes temporary Windows build directories (without deleting macOS .app bundles)."""
    print_step("Cleaning Previous Build Artifacts")
    for folder in [PROJECT_ROOT / "build" / "ChannelHarvest", PROJECT_ROOT / "dist" / "ChannelHarvest"]:
        if folder.exists():
            shutil.rmtree(folder, ignore_errors=True)
            print(f"[CLEAN] Removed {folder}")


def verify_frozen_certifi(output_exe: Path) -> bool:
    """Verifies that the PyInstaller build contains both `certifi` bytecode and `cacert.pem`."""
    pem_path = output_exe.parent / "_internal" / "certifi" / "cacert.pem"
    if not pem_path.is_file():
        print_error(f"Frozen bundle is missing CA certificates: {pem_path}")
        return False

    try:
        from PyInstaller.archive.readers import CArchiveReader
        reader = CArchiveReader(str(output_exe))
        pyz = reader.open_embedded_archive("PYZ.pyz")
        missing = [mod for mod in ("certifi", "certifi.core") if mod not in pyz.toc]
        if missing:
            print_error(f"Embedded PYZ.pyz is missing required modules: {', '.join(missing)}")
            return False
    except Exception as e:
        print_error(f"Failed to inspect embedded PYZ archive for certifi: {e}")
        return False

    print_success(f"Verified frozen certifi modules and CA bundle: {pem_path}")
    return True


def build_pyinstaller() -> bool:
    """Runs PyInstaller using ChannelHarvest.spec."""
    print_step("Building Channel Harvest with PyInstaller (onedir mode)")

    spec_file = PROJECT_ROOT / "ChannelHarvest.spec"
    if not spec_file.exists():
        print_error(f"Spec file not found: {spec_file}")
        return False

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        str(spec_file),
        "--noconfirm",
        "--clean",
    ]

    result = subprocess.run(cmd, cwd=str(PROJECT_ROOT))
    if result.returncode != 0:
        print_error(f"PyInstaller failed with exit code {result.returncode}")
        return False

    output_exe = PROJECT_ROOT / "dist" / "ChannelHarvest" / "ChannelHarvest.exe"
    if not output_exe.is_file():
        print_error(f"PyInstaller output executable not found: {output_exe}")
        return False

    if not verify_frozen_certifi(output_exe):
        return False

    print_success(f"PyInstaller compilation complete: {output_exe}")
    return True


def create_portable_zip(release_dir: Path) -> Optional[Path]:
    """Packages dist/ChannelHarvest into a standalone portable ZIP."""
    print_step("Creating Standalone Portable ZIP")
    release_dir.mkdir(parents=True, exist_ok=True)

    dist_dir = PROJECT_ROOT / "dist" / "ChannelHarvest"
    zip_filename = f"ChannelHarvest-Portable-v{__version__}.zip"
    zip_path = release_dir / zip_filename

    if zip_path.exists():
        zip_path.unlink()

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for file in dist_dir.rglob("*"):
            if file.is_file():
                rel_path = file.relative_to(dist_dir)
                archive_name = Path("ChannelHarvest") / rel_path
                zf.write(file, arcname=str(archive_name))

    print_success(f"Created Portable ZIP: {zip_path} ({zip_path.stat().st_size:,} bytes)")
    return zip_path


def build_inno_setup(release_dir: Path) -> Optional[Path]:
    """Compiles the Inno Setup installer script."""
    print_step("Compiling Inno Setup Windows Installer")

    iscc_bin = find_inno_setup()
    if not iscc_bin:
        print_error("Inno Setup Compiler (ISCC.exe) not found. Skipping installer generation.")
        return None

    iss_file = PROJECT_ROOT / "installer" / "ChannelHarvest.iss"
    if not iss_file.exists():
        print_error(f"Installer script not found: {iss_file}")
        return None

    cmd = [str(iscc_bin), str(iss_file)]
    result = subprocess.run(cmd, cwd=str(PROJECT_ROOT / "installer"))
    if result.returncode != 0:
        print_error(f"ISCC compilation failed with code {result.returncode}")
        return None

    installer_path = release_dir / f"ChannelHarvest-Setup-v{__version__}.exe"
    if not installer_path.is_file():
        print_error(f"Installer executable not found: {installer_path}")
        return None

    print_success(f"Compiled Windows Installer: {installer_path} ({installer_path.stat().st_size:,} bytes)")
    return installer_path


def generate_checksums(release_dir: Path) -> Path:
    """Generates SHA256SUMS.txt for all files in release directory."""
    print_step("Generating SHA-256 Checksums")

    checksum_file = release_dir / "SHA256SUMS.txt"
    entries = []

    for file in sorted(release_dir.iterdir()):
        if file.is_file() and not file.name.startswith("SHA256SUMS") and file.suffix.lower() in (".exe", ".zip"):
            file_hash = calculate_sha256(file)
            entries.append(f"{file_hash}  {file.name}")
            print(f"  {file_hash}  {file.name} ({file.stat().st_size:,} bytes)")

    with open(checksum_file, "w", encoding="utf-8") as f:
        f.write("\n".join(entries) + "\n")

    print_success(f"Saved checksums to {checksum_file}")
    return checksum_file


def _delegate_to_wine_on_posix() -> None:
    """When invoked on macOS/Linux, re-exec build.py inside Wine using Windows Python 3.12."""
    wine_bin = shutil.which("wine")
    if not wine_bin:
        print_error("Wine is not installed on this system; cannot compile Windows binaries.")
        sys.exit(1)

    wine_prefix = Path(os.environ.get("WINEPREFIX") or (Path.home() / ".wine"))
    win_py = wine_prefix / "drive_c" / "Python312" / "python.exe"
    if not win_py.is_file():
        print_error(f"Windows Python not found in Wine prefix: {win_py}")
        sys.exit(1)

    env = os.environ.copy()
    env.setdefault("MVK_CONFIG_LOG_LEVEL", "0")
    env.setdefault("WINEDEBUG", "-all")
    env.setdefault("WINEDLLOVERRIDES", "mscoree,mshtml=")

    if "--skip-clean" not in sys.argv[1:]:
        for d in (PROJECT_ROOT / "build" / "ChannelHarvest", PROJECT_ROOT / "dist" / "ChannelHarvest"):
            if d.exists():
                shutil.rmtree(d, ignore_errors=True)

    script_win = f"Z:{Path(__file__).resolve()}"
    cmd = [wine_bin, r"C:\Python312\python.exe", script_win, *sys.argv[1:]]
    print(f"[INFO] Delegating Windows release build to Wine: {' '.join(cmd)}")
    res = subprocess.run(cmd, cwd=str(PROJECT_ROOT), env=env)
    sys.exit(res.returncode)


def main() -> None:
    if sys.platform != "win32":
        _delegate_to_wine_on_posix()

    parser = argparse.ArgumentParser(description="Channel Harvest Release Build Script")
    parser.add_argument("--skip-clean", action="store_true", help="Do not clean build/dist before building")
    parser.add_argument("--skip-installer", action="store_true", help="Skip Inno Setup installer compilation")
    parser.add_argument("--with-portable", action="store_true", help="Also create legacy Standalone Portable ZIP (discontinued by default)")
    parser.add_argument("--clean-only", action="store_true", help="Clean build directories and exit")
    args = parser.parse_args()

    print("=" * 70)
    print(f"  Channel Harvest Release Builder v{__version__}")
    print("=" * 70)

    if args.clean_only:
        clean_build_artifacts()
        return

    # 1. Staging preparation
    ensure_icon()
    if not ensure_dependencies():
        print_error("Python dependencies verification failed. Aborting build.")
        sys.exit(1)

    # 2. Stage local project runtime/ folder
    project_runtime = PROJECT_ROOT / "runtime"
    if not stage_runtime_binaries(project_runtime):
        print_error("Failed to prepare required runtime binaries. Aborting build.")
        sys.exit(1)

    # 3. Clean previous builds
    if not args.skip_clean:
        clean_build_artifacts()

    # 4. PyInstaller freeze
    if not build_pyinstaller():
        print_error("PyInstaller build failed. Aborting.")
        sys.exit(1)

    # 5. Copy staged runtime binaries and icons into dist/ChannelHarvest/
    dist_root = PROJECT_ROOT / "dist" / "ChannelHarvest"
    dist_runtime = dist_root / "runtime"
    dist_runtime.mkdir(parents=True, exist_ok=True)
    for bin_file in project_runtime.iterdir():
        if bin_file.is_file() and bin_file.suffix.lower() == ".exe":
            shutil.copy2(bin_file, dist_runtime / bin_file.name)
    print_success(f"Deployed runtime binaries to {dist_runtime}")

    for asset_name in ["Channel Harvest__Logo.png", "ChannelHarvest.ico"]:
        src_asset = PROJECT_ROOT / asset_name
        if src_asset.is_file():
            shutil.copy2(src_asset, dist_root / asset_name)
    print_success(f"Copied root assets into {dist_root}")

    # 5b. Post-copy validation check: verify dist/ChannelHarvest/runtime/yt-dlp.exe
    print_step("Validating Distribution Runtime yt-dlp.exe")
    dist_ytdlp = dist_runtime / "yt-dlp.exe"
    if not dist_ytdlp.is_file():
        print_error(f"POST-BUILD VERIFICATION FAILED: {dist_ytdlp} does not exist in distribution bundle.")
        sys.exit(1)

    is_valid, reason, info = _validate_ytdlp_for_build(dist_ytdlp)
    if not is_valid:
        print_error(f"POST-BUILD VERIFICATION FAILED for {dist_ytdlp}: {reason}")
        print_error("Build rejected: Non-standalone or python-dependent yt-dlp executable detected in dist bundle.")
        sys.exit(1)

    print_success(
        f"Verified distribution yt-dlp.exe: version {info.get('version')} ({info.get('build_type')}) | "
        f"Arch: {info.get('machine')} | curl_cffi: {info.get('curl_cffi')} | {info.get('impersonation')}"
    )


    # 6. Release packaging
    release_dir = PROJECT_ROOT / "release"
    release_dir.mkdir(parents=True, exist_ok=True)

    # Portable ZIP (discontinued by default; pass --with-portable to build)
    zip_path = create_portable_zip(release_dir) if args.with_portable else None

    # Inno Setup Installer
    installer_path = None
    if not args.skip_installer:
        installer_path = build_inno_setup(release_dir)

    # Checksums
    checksum_path = generate_checksums(release_dir)

    # Summary
    print_step("Build Complete - Release Assets Summary")
    print(f"Version        : {__version__}")
    print(f"Release Folder : {release_dir}")
    if zip_path and zip_path.exists():
        print(f"Portable ZIP   : {zip_path.name} ({zip_path.stat().st_size:,} bytes)")
    if installer_path and installer_path.exists():
        print(f"Setup EXE      : {installer_path.name} ({installer_path.stat().st_size:,} bytes)")
    if checksum_path.exists():
        print(f"Checksums      : {checksum_path.name}")
    print("=" * 70)


if __name__ == "__main__":
    main()
