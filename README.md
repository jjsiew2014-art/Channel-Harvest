# Channel Harvest

<p align="center">
  <img src="Channel Harvest__Logo.png" alt="Channel Harvest Logo" width="120"/>
</p>

<p align="center">
  <strong>YouTube, YouTube Music, TikTok, Bilibili, Facebook, Instagram, X (Twitter) & RedNote (Xiaohongshu) media and creator downloader</strong><br/>
  Harvest channels, creator profiles, spaces, pages, and accounts. Keep every media item — with full video, photo, audio, subtitle, cover art, synchronized lyrics, and metadata archival.<br/>
  Built with Python, PySide6 (Qt for Python), yt-dlp, gallery-dl, Deno, and FFmpeg.
</p>

<p align="center">
  <strong>English</strong> | <a href="README_CN.md">简体中文</a>
</p>

<p align="center">
  <img alt="Version" src="https://img.shields.io/badge/version-1.4.3-6C63FF?style=flat-square"/>
  <img alt="Platform" src="https://img.shields.io/badge/platform-Windows%2010%2F11%20%7C%20macOS%20Apple%20Silicon-blue?style=flat-square"/>
  <img alt="License" src="https://img.shields.io/badge/license-MIT-22C55E?style=flat-square"/>
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-F59E0B?style=flat-square"/>
</p>

<p align="center">
  <img src="Channel%20Harvest%20Screenshot.png" alt="Channel Harvest Screenshot" width="900"/>
</p>

---

## 🌟 Key Features

### 🌐 Multi-Platform Support (YouTube, YouTube Music, TikTok, Bilibili, Facebook, Instagram, X & RedNote)
Easily switch between platforms directly from the top navigation bar with adaptive URL placeholder cues:
* **YouTube Video, Shorts, Playlist & Channel Archival**:
  * Full support for single videos, Shorts, playlists, and entire channel archives (`/channel/`, `/@handle`, `/c/`).
  * Bundled **EJS & Deno JavaScript challenge solver** directly in `runtime/` to resolve client-side `n-sig` player challenge decryption, eliminating download throttling and HTTP 403 Forbidden errors.
  * Multi-lingual subtitle detection & auto-conversion to standard SubRip (`.srt`) format, timestamped chapter navigation markers (`.chapters.txt`), and structured metadata.
* **YouTube Music Dedicated Platform Support**:
  * Native platform integration with top navigation switcher and automated URL detection (`music.youtube.com`).
  * Automatically defaults to **Audio Only** mode for albums, singles, and playlists.
  * **1:1 Square Album Cover Art**: Extracts Google CDN original uncompressed master artwork, automatically names files by album, deduplicates across tracks, and embeds directly into audio tags.
  * **LRC Synchronized Lyrics**: Intelligent discovery and downloading of synchronized `.lrc` lyrics with seamless audio tag embedding (MP3, M4A, FLAC, Opus).
* **Facebook Video, Watch, Reels & Deep Profile Media Archival**:
  * Full support for Facebook Watch (`/watch/?v=...`), page/creator videos (`/{user}/videos/...`), and Facebook Reels (`/reel/`, `fb.watch`).
  * **Comet GraphQL Deep Profile Enumeration**: Built-in Facebook Comet GraphQL engine supporting both public unauthenticated mode and cookie login, seamlessly enumerating complete photo galleries (Photos tab) and comprehensive video/Reel archives (Videos & Reels tabs) up to thousands of items without Meta Graph API keys.
  * **Native Caption Optimization**: Automatically extracts authentic post captions, strips hashtag `#` symbols to prevent filename clutter, and applies intelligent length truncation (50 Chinese chars / 30 English words) with graceful fallback.
* **Instagram Reels, Video Posts, Carousels & Deep Profile Archival**:
  * Full support for single Reels (`/reel/`, `/reels/`), standard video posts (`/p/`), IGTV (`/tv/`), and creator profiles (`/<username>/`).
  * **Logged-Out GraphQL Cursor Pagination**: Dedicated `PolarisOwnerToTimelineMediaLoggedOutQuery_connection` engine bypassing rate-limit walls and extracting entire creator feeds (photos, multi-image carousels, and 880+ Reels) in seconds.
  * **Intelligent Title Cleaning**: Extracts real post captions, removes `#` tags, and bounds length gracefully.
* **X (Twitter) Video Post & Multi-Media Archival**:
  * Direct support for single video and GIF posts (`x.com/<user>/status/<id>`, `twitter.com/<user>/status/<id>`, `mobile.twitter.com`, `x.com/i/status/<id>`).
  * Intelligent multi-video tweet extraction: unpacks and enumerates individual video streams (`/video/1`, `/video/2`) with parent post caption and metadata preservation.
  * Adaptive title cleaning (`clean_x_title`): strips redundant `User on X: "..."` wrappers, removes trailing `t.co` media links, and enforces safe filename length limits while preserving Unicode characters, CJK scripts, and emojis.
  * Dedicated Netscape `cookies.txt` authentication support (`auth_token`, `ct0`, `twid`) with session validation and sensitive credential scrubbing for protected accounts and login-gated content.
* **RedNote (Xiaohongshu / 小红书) Note, Profile & Collection Archival**:
  * Native platform integration with top navigation switcher and automated URL detection (`xiaohongshu.com`, `rednote.com`, `xhslink.com`).
  * **Full Photo & Video Note Extraction**: Downloads full-resolution uncompressed image carousels (with companion Live Photo video stream pairing) and pristine video notes directly from high-speed origin CDNs.
  * **Creator Profile Waterfall Scanning**: Automatically extracts public creator notes with universal `[YYYY-MM-DD]` date prefix enrichment and comprehensive metadata parsing.
  * **Series / Collections & Columns Batch Scanning**: Enumerate and download creator tutorial series, study columns, and note boards (`/collection/`, `/column/`, `/board/`, `/series/`).
  * **Dedicated Platform Metadata & Cookie Auth**: Generates structured `.metadata.txt` capturing engagement stats, tags, IP location, and creator attribution. Supports Netscape `cookies.txt` or browser session cookies.
* **TikTok Video & Creator Archival**:
  * High-speed batch scanning and watermark-free video downloads for video links (`/video/...`, `vt.tiktok.com`, `vm.tiktok.com`) and creator profiles (`/@username`).
* **Bilibili Video, Multi-Part & Space Archival (哔哩哔哩)**:
  * Full support for videos (`BV...`/`av...`), multi-part (分P) episodes with clean part preservation, and creator Space archives (`space.bilibili.com/{mid}`) with anti-crawler Wbi request protection.

### 🎛️ Flexible Download & Archival Modes
* **Video + Audio**: High-definition video with merged audio streams (MP4, MOV, MKV) and companion image preservation.
* **Video + Image**: Combined download mode for platforms with mixed video and photo content (Facebook, Instagram, X, RedNote), downloading high-definition videos alongside full photo sets with intelligent mutual interlocking and dynamic graying-out states when no photos are present.
* **Video Only**: Standalone video stream downloads.
* **Audio Only**: Pristine standalone audio extraction (WAV, MP3, M4A, FLAC, AAC, OPUS) with customizable bitrates.
* **Image Only**: Dedicated image and photo-set archival with customizable format conversion (Keep Original, JPG, PNG, WEBP) and quality settings (70% - 100%).
* **Assets Only**: Rapidly extracts subtitles (`.srt`), covers/thumbnails (`.jpg`, `.png`), descriptions (`.description`), chapters, and metadata records in seconds without re-downloading media streams.
* **Platform-Dedicated Structured Metadata**: Modular exporter (`metadata/`) generating platform-tailored UTF-8 `.metadata.txt` records capturing uploader info, metrics, timestamps, and canonical source URLs.

### 🛡️ Smart File Organization & Naming
* **Skip Downloaded Media**: Configurable in Settings -> General, persistent `download_archive.txt` tracking avoids redundant re-downloads across scans.
* **Add Sequence No. to Filename**: Prepends 1-based scan order numbers (`01_`, `001_`, supporting up to 6 digits e.g. `000001_`) to downloaded filenames across media and companion assets.
* **Include Media ID in Filename**: Appends canonical platform media IDs (`[<id>]`) to filename stems.
* **Create Individual Media Folders**: Automatically places each media item and its accompanying assets into its own dedicated subfolder.
* **Create Channel Subfolder**: Groups downloads neatly under the channel or creator's name.
* **Create Custom Folder Name**: Download directly into a custom user-defined folder name, automatically disabling channel subfolders.

### 🔒 Platform-Scoped & Universal Authentication
* **Universal 'All' Cookie Mode**: Configure a single Netscape `cookies.txt` under the **All (全部平台)** platform option to connect all supported platforms at once without importing individual files.
* **TikTok Custom Cookie Support**: Dedicated TikTok platform authentication in Settings with Netscape `cookies.txt` validation for age-restricted, login-required, and private creator content.
* **Isolated Credentials**: Granular platform selection (YouTube, YouTube Music, TikTok, Facebook, Instagram, X, Bilibili, Douyin) preventing cross-platform leakage.
* **Session Verification**: Built-in session health checks for YouTube, TikTok, Instagram (`sessionid`), Bilibili (`SESSDATA`), and Facebook.

### 🖥️ Modern Desktop Experience & Diagnostics
* **Auto-Scan on Paste**: Toggleable in Settings -> General. Seamlessly triggers link inspection and scanning when a valid URL is pasted into the input field.
* **Available Media Table**: Clear `"XXX media found"` counters, `"No media available"` empty state, automatic post-scan item selection, and live status badges.
* **Responsive PySide6 UI (Windows & macOS Native)**:
  * **Windows 10/11**: Crisp Light & Dark themes with Windows taskbar dynamic progress bar (`ITaskbarList3`).
  * **macOS Apple Silicon (arm64)**: Native macOS Sequoia/Tahoe-inspired graphite Dark & Light appearances with live System Appearance switching, unified titlebar/toolbar, native menu bar (`Cmd+,`, `Cmd+O`, `Cmd+L`, `Cmd+I`), collapsible Inspector sidebar, and App Nap prevention during active tasks.
* **Decoupled Progress Tracking**: Independent `Current Media` and `Overall Progress` tracking with smooth stage weighting.
* **Trilingual Localization**: Instant dynamic switching between English, 简体中文, and 繁體中文 directly from Settings without application restart.
* **Component Dashboard & Diagnostics**: Live health inspection of core binaries, one-click system diagnostics, and background in-app updater for both yt-dlp and gallery-dl.
* **Dedicated Activity Log Window**: Standalone modeless Activity Log window accessible via the header button with real-time log streaming, one-click Copy All, and Clear Log controls.

---

## 📥 Download & Installation

Visit the [GitHub Releases](https://github.com/jjsiew2014-art/ChannelHarvest/releases) page to download the latest release for **Windows 10 / 11 (64-bit)** and **macOS (Apple Silicon arm64)**:

| Package | File | Description |
| :--- | :--- | :--- |
| **Windows Installer** (Recommended) | `ChannelHarvest-Setup-v1.4.3.exe` | Standard setup wizard (Inno Setup) with desktop shortcuts and uninstaller |
| **Standalone Portable ZIP** | `ChannelHarvest-Portable-v1.4.3.zip` | Zero installation — extract anywhere and run `ChannelHarvest.exe` |
| **macOS Apple Silicon DMG** | `ChannelHarvest-mac-arm64-v1.4.3.dmg` | Native Apple Silicon `Channel Harvest.app` bundle with refined macOS UI |

All packages are self-contained with bundled `runtime/` binaries (`ffmpeg`, `ffprobe`, `deno`, `yt-dlp`).

---

## 🍎 macOS Installation & Gatekeeper Notice

1. Open `ChannelHarvest-mac-arm64-v1.4.3.dmg` and drag **`Channel Harvest.app`** into **Applications**.
2. Because the macOS app is ad-hoc signed without an Apple Developer ID certificate, macOS Gatekeeper may block the first launch (`"Channel Harvest.app" is damaged and can't be opened` or `cannot be verified`).
3. To allow launch, run in Terminal:
   ```bash
   xattr -cr "/Applications/Channel Harvest.app"
   ```
   *(Or right-click `Channel Harvest.app` -> **Open**, or allow in **System Settings -> Privacy & Security**).*

Verify the SHA-256 checksum on macOS:
```bash
shasum -a 256 ChannelHarvest-mac-arm64-v1.4.3.dmg
```

---

## 🛡️ Windows SmartScreen Notice

Because Channel Harvest is an open-source tool and not signed with an expensive commercial Code Signing Certificate:

1. Windows Defender SmartScreen may display: **"Windows protected your PC"**.
2. Click **"More info"**.
3. Click **"Run anyway"**.

You can verify the SHA-256 integrity hash of your downloaded file against `SHA256SUMS.txt` published on the GitHub Releases page:

```powershell
Get-FileHash ChannelHarvest-Setup-v1.4.3.exe -Algorithm SHA256
Get-FileHash ChannelHarvest-Portable-v1.4.3.zip -Algorithm SHA256
```

---

## 📁 Project Architecture

```
Channel Harvest/
├── app.py                         # Application entry point
├── build.py                       # Automated 1-click build & release pipeline
├── build_release.bat              # Windows batch file to run build.py
├── ChannelHarvest.spec            # PyInstaller onedir freeze specification
├── version_info.txt               # Windows PE executable version resource metadata
├── ChannelHarvest.ico             # Multi-resolution application icon (16x16 to 256x256)
├── Channel Harvest__Logo.png      # High-resolution branding logo
├── requirements.txt               # Runtime Python dependencies
├── requirements-build.txt         # Build-time dependencies (PyInstaller, Pillow)
├── LICENSE                        # MIT License
├── README.md                      # Documentation
│
├── core/                          # Data Models, Paths, Diagnostics & Settings
│   ├── __init__.py
│   ├── availability.py            # Platform-aware media accessibility & skip detection
│   ├── diagnostics.py             # System & runtime diagnostic report generator
│   ├── error_classifier.py        # Intelligent error categorization & action advice
│   ├── i18n.py                    # Tri-lingual internationalization (English / 简体中文 / 繁體中文)
│   ├── inventory.py               # Profile media inventory tracking
│   ├── media_classifier.py        # Media type classification (Photo, Video, Reel)
│   ├── models.py                  # VideoItem, DownloadSettings, VideoStatus, ScanResult
│   ├── paths.py                   # AppData & runtime path resolution and Windows sanitization
│   ├── settings.py                # Persistent JSON SettingsManager
│   ├── version.py                 # Central version & branding constants
│   └── platform/                  # Extensible Multi-Platform Architecture
│       ├── __init__.py
│       ├── auth.py                # Platform-specific auth configuration & models
│       ├── base.py                # BasePlatformAdapter contract
│       ├── capabilities.py        # Platform capability definitions & flags
│       ├── detector.py            # Automatic URL-to-platform detection
│       ├── youtube.py             # YouTube platform adapter
│       ├── youtubemusic.py        # YouTube Music dedicated adapter
│       ├── tiktok.py              # TikTok platform adapter
│       ├── bilibili.py            # Bilibili platform adapter
│       ├── facebook.py            # Facebook platform adapter
│       ├── instagram.py           # Instagram platform adapter
│       ├── x.py                   # X (Twitter) platform adapter
│       └── douyin.py              # Douyin platform adapter (frozen)
│
├── downloader/                    # Download & Extraction Engine
│   ├── __init__.py
│   ├── auth_checker.py            # Browser cookie extractor & Netscape format validator
│   ├── cover_art_manager.py       # 1:1 Square cover art detection, deduplication & embedding
│   ├── deno_checker.py            # Deno & JavaScript engine environment detection
│   ├── download_manager.py        # Background QThread queue dispatcher
│   ├── engine_router.py           # Dual-engine download router (yt-dlp vs gallery-dl)
│   ├── ffmpeg_checker.py          # Runtime & system FFmpeg/FFprobe detection
│   ├── format_selector.py         # Dynamic format spec builder
│   ├── gallerydl_engine.py        # gallery-dl image & photo-set downloader
│   ├── info_manager.py            # Description, metadata & chapters extraction engine
│   ├── lyrics_manager.py          # LRC synchronized lyrics search, download & tag embedding
│   ├── profile_scan_manager.py    # Dual-engine profile scanning coordinator
│   ├── profile_video_discovery_engine.py # Dedicated Facebook & Instagram video discovery
│   ├── runtime_manager.py         # Live component tracking, version cache & updates
│   ├── scan_reporter.py           # Scan diagnostics & summary reporter
│   ├── subtitle_manager.py        # Intelligent subtitle detection, conversion & normalization
│   ├── thumbnail_manager.py       # Cover & thumbnail downloader
│   ├── updater.py                 # Standalone yt-dlp updater (binary & wheel)
│   └── ytdlp_engine.py            # Direct yt-dlp Python API integration
│
├── metadata/                      # Platform-Dedicated Structured Metadata Exporters
│   ├── __init__.py
│   ├── base_formatter.py          # Abstract metadata TXT formatter
│   ├── metadata_exporter.py       # Exporter dispatching to platform formatters
│   ├── youtube_formatter.py       # YouTube .metadata.txt record formatter
│   ├── tiktok_formatter.py        # TikTok .metadata.txt record formatter
│   ├── bilibili_formatter.py      # Bilibili .metadata.txt record formatter
│   ├── facebook_formatter.py      # Facebook .metadata.txt record formatter
│   ├── instagram_formatter.py     # Instagram .metadata.txt record formatter
│   ├── x_formatter.py             # X (Twitter) .metadata.txt record formatter
│   └── generic_formatter.py       # Universal fallback metadata formatter
│
├── gui/                           # Desktop User Interface (PySide6)
│   ├── __init__.py
│   ├── activity_log_dialog.py     # Standalone modeless Activity Log viewer
│   ├── auth_result_dialog.py      # Authentication test results dialog
│   ├── circular_progress.py       # Anti-aliased circular progress spinner indicator
│   ├── error_details_dialog.py    # Formatted error details & actionable solutions dialog
│   ├── main_window.py             # Main application window with platform switcher
│   ├── settings_dialog.py         # Settings, Runtime Manager & Diagnostics dialog
│   ├── styles.py                  # Dark/Light Windows theme engine
│   ├── summary_dialog.py          # Download completion summary dialog
│   ├── taskbar_progress.py        # Windows taskbar ITaskbarList3 dynamic progress bar
│   ├── toggle_switch.py           # Modern animated toggle switch widget
│   └── video_table.py             # Media queue table with live progress badges
│
├── installer/                     # Inno Setup Windows Installer
│   └── ChannelHarvest.iss         # Inno Setup 6 compiler configuration
│
└── runtime/                       # Bundled External Executables
    ├── deno.exe                   # Deno JavaScript runtime for YouTube EJS challenges
    ├── ffmpeg.exe                 # FFmpeg media converter
    ├── ffprobe.exe                # FFprobe media stream analyzer
    └── yt-dlp.exe                 # yt-dlp standalone engine
```

---

## 🔨 Building From Source

### Prerequisites
* Windows 10 or 11 (64-bit)
* Python 3.10+ (tested with Python 3.14 64-bit)
* [Inno Setup 6](https://jrsoftware.org/isdl.php) (for compiling installer EXE)

### 1. Clone & Setup Environment
```powershell
git clone https://github.com/jjsiew2014-art/ChannelHarvest.git
cd "ChannelHarvest"
pip install -r requirements-build.txt
```

### 2. Run from Source (Development)
```powershell
python app.py
```

### 3. Build Release Packages (Automated)
Run the automated build script:
```powershell
python build.py
```
*(Or double-click `build_release.bat`)*

The script will automatically:
1. Verify runtime binaries (`deno.exe`, `ffmpeg.exe`, `ffprobe.exe`, `yt-dlp.exe`).
2. Generate multi-resolution icons and PE metadata.
3. Clean and freeze the application using PyInstaller.
4. Deploy the `runtime/` folder into `dist/ChannelHarvest/`.
5. Package `release/ChannelHarvest-Portable-v1.4.3.zip`.
6. Compile `release/ChannelHarvest-Setup-v1.4.3.exe` using Inno Setup.
7. Generate cryptographic SHA-256 hashes in `release/SHA256SUMS.txt`.

### macOS (Apple Silicon arm64)
```bash
git clone https://github.com/jjsiew2014-art/ChannelHarvest.git
cd "ChannelHarvest"
python3 -m venv .venv_mac
.venv_mac/bin/pip install -r requirements-mac.txt

# Run from source (or double-click Launch_ChannelHarvest_Mac.command)
.venv_mac/bin/python app.py

# Build Channel Harvest.app & release/ChannelHarvest-mac-arm64-v1.4.3.dmg
.venv_mac/bin/python build_mac.py
```

---

## 📜 License

Distributed under the [MIT License](LICENSE). Copyright (c) 2026 jjsiew2014-art.
