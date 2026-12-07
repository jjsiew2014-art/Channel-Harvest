"""
build_mac.py
Production Build and Release Automation Script for Channel Harvest on macOS (Apple Silicon arm64).

Performs:
1. Environment and Python dependency verification (PySide6, yt-dlp, yt-dlp-ejs, curl_cffi, gallery-dl, PyObjC).
2. Multi-resolution .icns icon generation from Channel Harvest__Logo.png.
3. Bundled Apple Silicon runtime binary staging (yt-dlp_macos, deno, ffmpeg, ffprobe).
4. PyInstaller target_arch='arm64' .app bundle freeze (ChannelHarvest_mac.spec).
5. Runtime binaries deployment to ChannelHarvest.app/Contents/Resources/runtime/ + post-build validation.
6. Code signing (Developer ID if APPLE_SIGNING_IDENTITY is configured, else mandatory Apple Silicon ad-hoc sign).
7. macOS DMG creation (ChannelHarvest-v<version>-macOS-arm64.dmg) and optional notarization.
8. SHA-256 checksum generation (SHA256SUMS-macOS.txt).
"""

import argparse
import hashlib
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.os_compat import prepare_downloaded_executable
from core.version import __version__
from downloader.runtime_manager import RuntimeManager
from downloader.updater import YtDlpUpdater, parse_version, validate_standalone_ytdlp

MIN_YTDLP_VERSION = "2026.12.06"
MIN_GALLERYDL_VERSION = "1.32.22"
MIN_FFMPEG_VERSION = "9.1"


def _probe_ffmpeg_version(bin_path: Path) -> str:
    """Return parsed version string (e.g. '9.1') from ffmpeg/ffprobe -version, or ''."""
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
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def ensure_icns(project_root: Path = PROJECT_ROOT) -> Optional[Path]:
    """Generates ChannelHarvest.icns from Channel Harvest__Logo.png using iconutil or Pillow."""
    icns_path = project_root / "ChannelHarvest.icns"
    png_path = project_root / "Channel Harvest__Logo.png"
    if icns_path.is_file():
        return icns_path
    if not png_path.is_file():
        print_error(f"Logo PNG not found: {png_path}")
        return None

    print_step("Generating ChannelHarvest.icns from Logo PNG")
    try:
        from PIL import Image

        img = Image.open(png_path).convert("RGBA")
        iconutil_bin = shutil.which("iconutil")
        if iconutil_bin:
            with tempfile.TemporaryDirectory(prefix="ch_iconset_") as td:
                iconset_dir = Path(td) / "ChannelHarvest.iconset"
                iconset_dir.mkdir(parents=True, exist_ok=True)
                sizes = [
                    (16, "icon_16x16.png"),
                    (32, "icon_16x16@2x.png"),
                    (32, "icon_32x32.png"),
                    (64, "icon_32x32@2x.png"),
                    (128, "icon_128x128.png"),
                    (256, "icon_128x128@2x.png"),
                    (256, "icon_256x256.png"),
                    (512, "icon_256x256@2x.png"),
                    (512, "icon_512x512.png"),
                    (1024, "icon_512x512@2x.png"),
                ]
                for px, fname in sizes:
                    resized = img.resize((px, px), Image.Resampling.LANCZOS)
                    resized.save(iconset_dir / fname, format="PNG")
                subprocess.run([iconutil_bin, "-c", "icns", str(iconset_dir), "-o", str(icns_path)], check=True)
        else:
            img.save(icns_path, format="ICNS")

        if icns_path.is_file():
            print_success(f"Generated {icns_path}")
            return icns_path
    except Exception as e:
        print_error(f"Failed to generate .icns icon: {e}")
    return None


def _ensure_min_pip_package(import_name: str, pip_name: str, min_version: str) -> bool:
    """Ensures a Python package meets min_version, upgrading via pip if outdated."""
    import importlib

    try:
        mod = importlib.import_module(import_name)
        ver_mod = getattr(mod, "version", None)
        cur_ver = str(getattr(ver_mod, "__version__", None) or getattr(mod, "__version__", "0"))
        if parse_version(cur_ver) >= parse_version(min_version):
            return True
        print(f"[INFO] {pip_name} {cur_ver} < {min_version}, upgrading...")
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--upgrade", f"{pip_name}>={min_version}"],
            check=True,
        )
        importlib.invalidate_caches()
        if ver_mod is not None:
            importlib.reload(ver_mod)
        importlib.reload(mod)
        new_ver = str(getattr(getattr(mod, "version", None), "__version__", None) or getattr(mod, "__version__", "unknown"))
        print_success(f"Upgraded {pip_name} to {new_ver}")
        return True
    except Exception as e:
        print_error(f"Failed to verify/upgrade {pip_name} >= {min_version}: {e}")
        return False


def ensure_dependencies_mac() -> bool:
    """Verifies required Python packages for macOS Apple Silicon build."""
    print_step("Verifying Python Dependencies for macOS arm64")
    required = ["PySide6", "yt_dlp", "yt_dlp_ejs", "curl_cffi", "gallery_dl", "PIL", "certifi", "PyInstaller"]
    all_ok = True
    for mod_name in required:
        try:
            __import__(mod_name)
            print_success(f"Verified module: {mod_name}")
        except ImportError as e:
            print_error(f"Missing required Python module '{mod_name}': {e}")
            all_ok = False

    if all_ok:
        if not _ensure_min_pip_package("yt_dlp", "yt-dlp", MIN_YTDLP_VERSION):
            all_ok = False
        if not _ensure_min_pip_package("gallery_dl", "gallery-dl", MIN_GALLERYDL_VERSION):
            all_ok = False

    for optional_cocoa in ("AppKit", "Foundation"):
        try:
            __import__(optional_cocoa)
            print_success(f"Verified PyObjC module: {optional_cocoa}")
        except ImportError:
            print(f"[WARNING] Optional PyObjC module '{optional_cocoa}' not installed; Dock/App Nap features will no-op.")

    return all_ok


def stage_runtime_binaries_mac(target_dir: Path) -> bool:
    """
    Stages Apple Silicon (arm64) runtime binaries into target_dir:
    - yt-dlp_macos (official standalone Mach-O/Universal2 with curl_cffi)
    - deno (deno-aarch64-apple-darwin)
    - ffmpeg & ffprobe (arm64 static binaries)
    """
    print_step("Staging Apple Silicon Runtime Binaries (yt-dlp_macos, deno, ffmpeg, ffprobe)")
    target_dir.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": "ChannelHarvest-Build/1.0"}
    all_ok = True

    # 1. yt-dlp_macos
    dest_ytdlp = target_dir / "yt-dlp_macos"
    ytdlp_ready = False
    if dest_ytdlp.is_file():
        prepare_downloaded_executable(dest_ytdlp)
        ok, reason, info = validate_standalone_ytdlp(dest_ytdlp)
        cur_ver = str(info.get("version") or "")
        if ok and parse_version(cur_ver) >= parse_version(MIN_YTDLP_VERSION):
            print_success(f"Existing yt-dlp_macos ready: v{info.get('version')} ({info.get('machine')})")
            ytdlp_ready = True
        else:
            why = reason if not ok else f"version {cur_ver} < {MIN_YTDLP_VERSION}"
            print(f"[WARNING] Removing outdated/invalid yt-dlp_macos: {why}")
            dest_ytdlp.unlink(missing_ok=True)

    if not ytdlp_ready:
        temp_ytdlp = target_dir / "temp_yt-dlp_macos"
        download_urls = [
            f"https://github.com/yt-dlp/yt-dlp/releases/download/{MIN_YTDLP_VERSION}/yt-dlp_macos",
            YtDlpUpdater.GITHUB_MACOS_DOWNLOAD_URL,
        ]
        for url in download_urls:
            try:
                print(f"[INFO] Downloading {url}...")
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=120) as resp, open(temp_ytdlp, "wb") as out_f:
                    shutil.copyfileobj(resp, out_f)
                prepare_downloaded_executable(temp_ytdlp)
                ok, reason, info = validate_standalone_ytdlp(temp_ytdlp)
                if ok:
                    temp_ytdlp.replace(dest_ytdlp)
                    print_success(f"Staged yt-dlp_macos v{info.get('version')} ({info.get('machine')})")
                    ytdlp_ready = True
                    break
                temp_ytdlp.unlink(missing_ok=True)
                print_error(f"Downloaded yt-dlp_macos failed validation: {reason}")
            except Exception as e:
                temp_ytdlp.unlink(missing_ok=True)
                print_error(f"Failed to download yt-dlp_macos from {url}: {e}")
        if not ytdlp_ready:
            all_ok = False

    # 2. deno (aarch64-apple-darwin)
    dest_deno = target_dir / "deno"
    if not dest_deno.is_file():
        found_deno = None
        for cand in (Path.home() / ".deno" / "bin" / "deno", Path("/opt/homebrew/bin/deno")):
            if cand.is_file():
                found_deno = cand
                break
        if found_deno:
            shutil.copy2(found_deno, dest_deno)
            prepare_downloaded_executable(dest_deno)
            print_success(f"Staged deno from {found_deno}")
        else:
            zip_tmp = target_dir / "deno_mac_arm64.zip"
            deno_url = f"https://github.com/denoland/deno/releases/latest/download/{RuntimeManager.DENO_MAC_ARM64_ASSET_NAME}"
            try:
                print(f"[INFO] Downloading {deno_url}...")
                req = urllib.request.Request(deno_url, headers=headers)
                with urllib.request.urlopen(req, timeout=120) as resp, open(zip_tmp, "wb") as out_f:
                    shutil.copyfileobj(resp, out_f)
                with zipfile.ZipFile(zip_tmp, "r") as zf:
                    zf.extract("deno", target_dir)
                zip_tmp.unlink(missing_ok=True)
                prepare_downloaded_executable(dest_deno)
                print_success(f"Downloaded and staged deno to {dest_deno}")
            except Exception as e:
                zip_tmp.unlink(missing_ok=True)
                print_error(f"Failed to download Apple Silicon deno: {e}")
                all_ok = False
    else:
        prepare_downloaded_executable(dest_deno)

    # 3. ffmpeg & ffprobe (arm64)
    ffmpeg_urls = {
        "ffmpeg": RuntimeManager.FFMPEG_MAC_ARM64_DOWNLOAD_URL,
        "ffprobe": RuntimeManager.FFPROBE_MAC_ARM64_DOWNLOAD_URL,
    }
    for bin_name, dl_url in ffmpeg_urls.items():
        dest_bin = target_dir / bin_name
        if dest_bin.is_file() and dest_bin.stat().st_size > 0:
            prepare_downloaded_executable(dest_bin)
            cur_ver = _probe_ffmpeg_version(dest_bin)
            if cur_ver and parse_version(cur_ver) >= parse_version(MIN_FFMPEG_VERSION):
                print_success(f"Existing {bin_name} v{cur_ver} ready")
                continue
            print(
                f"[INFO] Existing {bin_name} ({cur_ver or 'unknown'}) < {MIN_FFMPEG_VERSION}; downloading latest..."
            )
            dest_bin.unlink(missing_ok=True)

        hb_cand = Path("/opt/homebrew/bin") / bin_name
        if hb_cand.is_file():
            # Verify arm64 thin or universal binary via lipo/file if available; prefer static download when Homebrew has dylib deps
            print(f"[INFO] Found Homebrew {bin_name}, preferring self-contained static arm64 archive for portable .app bundle...")

        zip_tmp = target_dir / f"temp_{bin_name}.zip"
        try:
            print(f"[INFO] Downloading static arm64 {bin_name} from {dl_url}...")
            req = urllib.request.Request(dl_url, headers=headers)
            with urllib.request.urlopen(req, timeout=300) as resp, open(zip_tmp, "wb") as out_f:
                shutil.copyfileobj(resp, out_f)
            with zipfile.ZipFile(zip_tmp, "r") as zf:
                member = next((n for n in zf.namelist() if n == bin_name or n.endswith(f"/{bin_name}")), None)
                if not member:
                    raise RuntimeError(f"Archive did not contain {bin_name}")
                with zf.open(member) as src, open(dest_bin, "wb") as dst:
                    shutil.copyfileobj(src, dst)
            zip_tmp.unlink(missing_ok=True)
            prepare_downloaded_executable(dest_bin)
            print_success(f"Staged static arm64 {bin_name} to {dest_bin}")
        except Exception as e:
            zip_tmp.unlink(missing_ok=True)
            if hb_cand.is_file():
                shutil.copy2(hb_cand, dest_bin)
                prepare_downloaded_executable(dest_bin)
                print(f"[WARNING] Fallback copied {hb_cand} -> {dest_bin}: {e}")
            else:
                print_error(f"Failed to stage {bin_name}: {e}")
                all_ok = False

    return all_ok


def build_pyinstaller_mac(project_root: Path = PROJECT_ROOT) -> bool:
    """Runs PyInstaller using ChannelHarvest_mac.spec to produce dist/ChannelHarvest.app."""
    print_step("Building ChannelHarvest.app (Apple Silicon arm64)")
    spec_file = project_root / "ChannelHarvest_mac.spec"
    if not spec_file.is_file():
        print_error(f"Spec file not found: {spec_file}")
        return False

    cmd = [sys.executable, "-m", "PyInstaller", str(spec_file), "--noconfirm", "--clean"]
    res = subprocess.run(cmd, cwd=str(project_root))
    if res.returncode != 0:
        print_error(f"PyInstaller failed with exit code {res.returncode}")
        return False

    app_bundle = project_root / "dist" / "Channel Harvest.app"
    exe_bin = app_bundle / "Contents" / "MacOS" / "ChannelHarvest"
    if not exe_bin.is_file():
        print_error(f"Built .app executable missing: {exe_bin}")
        return False

    print_success(f"Built macOS bundle: {app_bundle}")
    return True


def deploy_runtime_into_app(project_runtime: Path, app_bundle: Path) -> bool:
    """Deploys staged runtime binaries into ChannelHarvest.app/Contents/Resources/runtime and validates yt-dlp_macos."""
    res_runtime = app_bundle / "Contents" / "Resources" / "runtime"
    res_runtime.mkdir(parents=True, exist_ok=True)

    for item in project_runtime.iterdir():
        if item.is_file() and item.suffix.lower() != ".exe":
            dst = res_runtime / item.name
            shutil.copy2(item, dst)
            prepare_downloaded_executable(dst)

    dist_ytdlp = res_runtime / "yt-dlp_macos"
    if not dist_ytdlp.is_file():
        print_error(f"Missing yt-dlp_macos in app bundle: {dist_ytdlp}")
        return False

    ok, reason, info = validate_standalone_ytdlp(dist_ytdlp, force_refresh=True)
    if not ok:
        print_error(f"Post-build yt-dlp_macos validation failed: {reason}")
        return False

    print_success(f"Validated bundled yt-dlp_macos v{info.get('version')} ({info.get('machine')})")
    return True


def get_codesign_command(app_bundle: Path, identity: Optional[str] = None) -> List[str]:
    """Builds the codesign command for Developer ID or Apple Silicon ad-hoc signing."""
    ident = (identity or "").strip() or "-"
    cmd = ["codesign", "--force", "--deep"]
    if ident != "-":
        cmd.extend(["--options", "runtime", "--timestamp"])
    cmd.extend(["--sign", ident, str(app_bundle)])
    return cmd


def codesign_app(app_bundle: Path) -> bool:
    """Signs ChannelHarvest.app (required on Apple Silicon even for ad-hoc distribution)."""
    print_step("Code Signing ChannelHarvest.app")
    identity = os.environ.get("APPLE_SIGNING_IDENTITY", "").strip()
    cmd = get_codesign_command(app_bundle, identity=identity)
    res = subprocess.run(cmd)
    if res.returncode != 0:
        print_error(f"codesign failed with exit code {res.returncode}")
        return False
    verify = subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app_bundle)], capture_output=True, text=True)
    if verify.returncode != 0:
        print_error(f"codesign verification failed: {verify.stderr}")
        return False
    print_success(f"Signed and verified {app_bundle} (identity={'Developer ID' if identity else 'ad-hoc'})")
    return True


def create_dmg(app_bundle: Path, release_dir: Path, version: str = __version__) -> Optional[Path]:
    """Packages ChannelHarvest.app into a compressed Apple Silicon DMG with an Applications symlink."""
    print_step("Creating macOS Apple Silicon DMG")
    release_dir.mkdir(parents=True, exist_ok=True)
    dmg_name = f"ChannelHarvest-mac-arm64-v{version}.dmg"
    dmg_path = release_dir / dmg_name
    if dmg_path.exists():
        dmg_path.unlink()

    with tempfile.TemporaryDirectory(prefix="ch_dmg_") as td:
        staging_dir = Path(td) / "dmg_root"
        staging_dir.mkdir(parents=True, exist_ok=True)
        shutil.copytree(app_bundle, staging_dir / app_bundle.name, symlinks=True)
        apps_link = staging_dir / "Applications"
        try:
            apps_link.symlink_to("/Applications")
        except Exception:
            pass

        cmd = [
            "hdiutil",
            "create",
            "-volname",
            f"Channel Harvest v{version}",
            "-srcfolder",
            str(staging_dir),
            "-ov",
            "-format",
            "UDZO",
            str(dmg_path),
        ]
        res = subprocess.run(cmd)
        if res.returncode != 0 or not dmg_path.is_file():
            print_error(f"hdiutil DMG creation failed (exit {res.returncode})")
            return None

    print_success(f"Created DMG: {dmg_path} ({dmg_path.stat().st_size:,} bytes)")
    return dmg_path


def generate_checksums(release_dir: Path) -> Path:
    print_step("Generating SHA-256 Checksums (macOS)")
    checksum_file = release_dir / "SHA256SUMS-macOS.txt"
    entries = []
    for f in sorted(release_dir.iterdir()):
        if f.is_file() and f.suffix in (".dmg", ".zip") and not f.name.startswith("SHA256SUMS"):
            entries.append(f"{calculate_sha256(f)}  {f.name}")
    checksum_file.write_text("\n".join(entries) + ("\n" if entries else ""), encoding="utf-8")
    print_success(f"Saved checksums to {checksum_file}")
    return checksum_file


def main() -> None:
    parser = argparse.ArgumentParser(description="Channel Harvest macOS Apple Silicon Release Builder")
    parser.add_argument("--skip-clean", action="store_true", help="Do not clean build/dist before building")
    parser.add_argument("--skip-dmg", action="store_true", help="Skip DMG creation")
    args = parser.parse_args()

    if sys.platform != "darwin":
        print_error("build_mac.py must be executed on macOS (darwin).")
        sys.exit(1)

    if platform.machine().lower() not in ("arm64", "aarch64"):
        print_error(f"Apple Silicon (arm64) host required; detected: {platform.machine()}")
        sys.exit(1)

    if not args.skip_clean:
        for d in (PROJECT_ROOT / "build", PROJECT_ROOT / "dist"):
            if d.exists():
                shutil.rmtree(d, ignore_errors=True)

    ensure_icns()
    if not ensure_dependencies_mac():
        sys.exit(1)

    project_runtime = PROJECT_ROOT / "runtime"
    if not stage_runtime_binaries_mac(project_runtime):
        sys.exit(1)

    if not build_pyinstaller_mac():
        sys.exit(1)

    app_bundle = PROJECT_ROOT / "dist" / "Channel Harvest.app"
    if not deploy_runtime_into_app(project_runtime, app_bundle):
        sys.exit(1)

    if not codesign_app(app_bundle):
        sys.exit(1)

    release_dir = PROJECT_ROOT / "release"
    if not args.skip_dmg:
        if create_dmg(app_bundle, release_dir) is None:
            sys.exit(1)

    generate_checksums(release_dir)
    print_step("macOS Apple Silicon Build Complete")


if __name__ == "__main__":
    main()
