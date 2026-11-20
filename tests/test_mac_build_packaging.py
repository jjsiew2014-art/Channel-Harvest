# -*- coding: utf-8 -*-
"""
tests/test_mac_build_packaging.py

Unit tests validating Phase 4 macOS Apple Silicon packaging configuration,
build_mac.py helpers, codesign command construction, and dual-platform CI workflow.
"""

import ast
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build_mac

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestMacBuildAndCI(unittest.TestCase):
    """Validates macOS spec, build script helpers, and GitHub Actions workflow."""

    def test_macos_spec_syntax_and_arm64_bundle_config(self):
        spec_path = PROJECT_ROOT / "ChannelHarvest_mac.spec"
        self.assertTrue(spec_path.is_file(), "ChannelHarvest_mac.spec must exist")
        source = spec_path.read_text(encoding="utf-8")
        # Ensure spec parses as valid Python AST
        ast.parse(source)
        self.assertIn("target_arch='arm64'", source)
        self.assertIn("BUNDLE(", source)
        self.assertIn("Channel Harvest.app", source)
        self.assertIn("core.os_compat", source)
        self.assertIn("gui.views.mac_main_window", source)
        self.assertIn("gui.views.mac_settings_dialog", source)
        self.assertIn("NSHighResolutionCapable", source)

    def test_codesign_command_adhoc_vs_developer_id(self):
        app_path = Path("/tmp/ChannelHarvest.app")
        adhoc = build_mac.get_codesign_command(app_path, identity="")
        self.assertEqual(adhoc, ["codesign", "--force", "--deep", "--sign", "-", str(app_path)])

        dev_id = build_mac.get_codesign_command(app_path, identity="Developer ID Application: Test (TEAMID)")
        self.assertIn("--options", dev_id)
        self.assertIn("runtime", dev_id)
        self.assertIn("--timestamp", dev_id)
        self.assertIn("Developer ID Application: Test (TEAMID)", dev_id)

    def test_ensure_icns_generates_file_via_pillow_fallback(self):
        logo_src = PROJECT_ROOT / "Channel Harvest__Logo.png"
        self.assertTrue(logo_src.is_file(), "Logo PNG must exist")
        with tempfile.TemporaryDirectory() as td:
            tmp_root = Path(td)
            (tmp_root / "Channel Harvest__Logo.png").write_bytes(logo_src.read_bytes())
            with patch("shutil.which", return_value=None):
                out_icns = build_mac.ensure_icns(project_root=tmp_root)
                self.assertIsNotNone(out_icns)
                self.assertTrue(out_icns.is_file())
                self.assertGreater(out_icns.stat().st_size, 0)

    def test_generate_checksums_mac(self):
        with tempfile.TemporaryDirectory() as td:
            rel_dir = Path(td)
            dmg = rel_dir / "ChannelHarvest-v1.4.3-macOS-arm64.dmg"
            dmg.write_bytes(b"fake-dmg-payload")
            csum = build_mac.generate_checksums(rel_dir)
            self.assertTrue(csum.is_file())
            txt = csum.read_text(encoding="utf-8")
            self.assertIn("ChannelHarvest-v1.4.3-macOS-arm64.dmg", txt)

    def test_ci_workflow_defines_windows_and_macos_arm64_matrix(self):
        wf_path = PROJECT_ROOT / ".github" / "workflows" / "ci-release.yml"
        self.assertTrue(wf_path.is_file(), "CI workflow file must exist")
        content = wf_path.read_text(encoding="utf-8")
        self.assertIn("windows-latest", content)
        self.assertIn("macos-14", content)
        self.assertIn("requirements-build.txt", content)
        self.assertIn("requirements-mac.txt", content)
        self.assertIn("python build.py", content)
        self.assertIn("python build_mac.py", content)


if __name__ == "__main__":
    unittest.main()
