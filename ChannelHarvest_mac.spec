# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

from core.version import __version__

block_cipher = None

datas = [
    ('Channel Harvest__Logo.png', '.'),
    ('gui/arrow_down.png', 'gui'),
    ('gui/arrow_down_dark.png', 'gui'),
    ('gui/checkmark.png', 'gui'),
]
if Path('ChannelHarvest.icns').is_file():
    datas.append(('ChannelHarvest.icns', '.'))

datas += collect_data_files('yt_dlp')
datas += collect_data_files('yt_dlp_ejs')
datas += collect_data_files('curl_cffi')
datas += collect_data_files('gallery_dl')
datas += collect_data_files('certifi')

hidden_imports = [
    'PySide6.QtCore',
    'PySide6.QtGui',
    'PySide6.QtWidgets',
    'PySide6.QtSvg',
    'PySide6.QtNetwork',
    'PIL',
    'PIL.Image',
    'curl_cffi',
    '_cffi_backend',
    'yt_dlp',
    'yt_dlp.version',
    'yt_dlp.extractor',
    'yt_dlp.postprocessor',
    'yt_dlp_ejs',
    'yt_dlp_ejs._version',
    'yt_dlp_ejs.yt',
    'yt_dlp_ejs.yt.solver',
    'core',
    'core.diagnostics',
    'core.error_classifier',
    'core.i18n',
    'core.models',
    'core.paths',
    'core.os_compat',
    'core.os_compat.win32',
    'core.os_compat.macos',
    'core.inventory',
    'core.media_classifier',
    'core.single_instance',
    'downloader.gallerydl_engine',
    'downloader.engine_router',
    'downloader.profile_scan_manager',
    'downloader.profile_video_discovery_engine',
    'downloader.scan_reporter',
    'downloader.cover_art_manager',
    'gallery_dl',
    'gallery_dl.extractor',
    'gallery_dl.job',
    'gallery_dl.output',
    'core.settings',
    'core.version',
    'core.platform',
    'core.platform.base',
    'core.platform.capabilities',
    'core.platform.detector',
    'core.platform.registry',
    'core.platform.youtube',
    'core.platform.youtubemusic',
    'core.platform.tiktok',
    'core.platform.douyin',
    'core.platform.bilibili',
    'core.platform.facebook',
    'core.platform.facebook_comet',
    'core.platform.instagram',
    'core.platform.instagram_web',
    'core.platform.x',
    'core.platform.rednote',
    'core.platform.auth',
    'core.availability',
    'metadata',
    'metadata.base_formatter',
    'metadata.youtube_formatter',
    'metadata.tiktok_formatter',
    'metadata.bilibili_formatter',
    'metadata.facebook_formatter',
    'metadata.instagram_formatter',
    'metadata.x_formatter',
    'metadata.rednote_formatter',
    'metadata.generic_formatter',
    'metadata.metadata_exporter',
    'downloader',
    'downloader.auth_checker',
    'downloader.deno_checker',
    'downloader.download_manager',
    'downloader.ffmpeg_checker',
    'downloader.format_selector',
    'downloader.runtime_manager',
    'downloader.subtitle_manager',
    'downloader.thumbnail_manager',
    'downloader.info_manager',
    'downloader.lyrics_manager',
    'downloader.updater',
    'downloader.ytdlp_engine',
    'gui',
    'gui.views',
    'gui.views.mac_main_window',
    'gui.views.mac_settings_dialog',
    'gui.design_tokens',
    'gui.mac_components',
    'gui.activity_log_dialog',
    'gui.circular_progress',
    'gui.auth_result_dialog',
    'gui.error_details_dialog',
    'gui.main_window',
    'gui.settings_dialog',
    'gui.toggle_switch',
    'gui.styles',
    'gui.summary_dialog',
    'gui.video_table',
    'gui.taskbar_progress',
    'AppKit',
    'Foundation',
]
hidden_imports += collect_submodules('curl_cffi')
hidden_imports += collect_submodules('syncedlyrics')
hidden_imports += ['certifi', 'certifi.core'] + collect_submodules('certifi')

a = Analysis(
    ['app.py'],
    pathex=['.'],
    binaries=[],
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=['rthook_certifi.py'],
    excludes=['tkinter', 'unittest', 'test'],
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='ChannelHarvest',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch='arm64',
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='ChannelHarvest',
)

app = BUNDLE(
    coll,
    name='Channel Harvest.app',
    icon='ChannelHarvest.icns' if Path('ChannelHarvest.icns').is_file() else None,
    bundle_identifier='com.channelharvest.app',
    info_plist={
        'CFBundleName': 'Channel Harvest',
        'CFBundleDisplayName': 'Channel Harvest',
        'CFBundleShortVersionString': __version__,
        'CFBundleVersion': __version__,
        'NSHighResolutionCapable': True,
        'LSMinimumSystemVersion': '12.0',
        'LSApplicationCategoryType': 'public.app-category.utilities',
        'NSRequiresAquaSystemAppearance': False,
    },
)
