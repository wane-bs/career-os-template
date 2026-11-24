#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Career OS UI Smoke & Integration Test Suite (Architecture v2.0 - OOP)
Verifies:
- Importability of UI modules (ui_app, shared, tab_ssot, tab_cv_compiler, tab_interview)
- Mock rendering of CareerOSApp (page config, sidebar telemetry, tab orchestration)
- Strict widget key prefix isolation across all tabs (ssot_, cv_, iv_)
- Anti-path-traversal protection in safe_read_text and safe_write_text
"""

import re
import sys
import unittest
from pathlib import Path
from typing import List
from unittest.mock import MagicMock

# Dynamic root resolution (Strict Zero-Local-Path Policy)
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
scripts_dir = PROJECT_ROOT / "scripts"
if str(scripts_dir) not in sys.path:
    sys.path.insert(0, str(scripts_dir))

import ui_app
from ui_app import CareerOSApp
from scripts.ui.shared import (
    PROJECT_ROOT as SHARED_ROOT,
    run_script_safe,
    list_active_applications,
    safe_read_text,
    safe_write_text,
    sanitize_slug,
    get_environment_telemetry,
)
from scripts.ui.tab_ssot import render_ssot_tab, SSOTTabController
from scripts.ui.tab_cv_compiler import render_cv_compiler_tab, CVCompilerTabController
from scripts.ui.tab_interview import render_interview_tab, InterviewTabController


class TestUIImports(unittest.TestCase):
    """Verifies that all UI modules and contracts are correctly exported and importable."""

    def test_import_ui_app(self):
        """Assert ui_app exports CareerOSApp and main."""
        self.assertTrue(hasattr(ui_app, "CareerOSApp"))
        self.assertTrue(hasattr(ui_app, "main"))
        self.assertTrue(callable(ui_app.main))

    def test_import_scripts_ui_shared(self):
        """Assert scripts.ui.shared exports all required scaffolding primitives."""
        self.assertEqual(SHARED_ROOT.resolve(), PROJECT_ROOT.resolve())
        self.assertTrue(callable(run_script_safe))
        self.assertTrue(callable(list_active_applications))
        self.assertTrue(callable(safe_read_text))
        self.assertTrue(callable(safe_write_text))
        self.assertTrue(callable(sanitize_slug))
        self.assertTrue(callable(get_environment_telemetry))

    def test_import_tab_renderers(self):
        """Assert each tab exports its public rendering callable and OOP controller."""
        self.assertTrue(callable(render_ssot_tab))
        self.assertTrue(hasattr(SSOTTabController, "render"))

        self.assertTrue(callable(render_cv_compiler_tab))
        self.assertTrue(hasattr(CVCompilerTabController, "render"))

        self.assertTrue(callable(render_interview_tab))
        self.assertTrue(hasattr(InterviewTabController, "render"))


class TestUIRenderingMock(unittest.TestCase):
    """Tests the CareerOSApp coordinator rendering lifecycle using mock Streamlit primitives."""

    def setUp(self):
        self.mock_st = MagicMock()

        # Context manager support for st.sidebar
        self.mock_sidebar_ctx = MagicMock()
        self.mock_st.sidebar.__enter__ = MagicMock(return_value=self.mock_sidebar_ctx)
        self.mock_st.sidebar.__exit__ = MagicMock(return_value=None)

        # Context managers for the 3 tabs
        self.tab_mocks = [MagicMock(), MagicMock(), MagicMock()]
        for tm in self.tab_mocks:
            tm.__enter__ = MagicMock(return_value=tm)
            tm.__exit__ = MagicMock(return_value=None)
        self.mock_st.tabs.return_value = self.tab_mocks

        # Tab render mocks
        self.mock_ssot_renderer = MagicMock()
        self.mock_cv_renderer = MagicMock()
        self.mock_interview_renderer = MagicMock()

        # Telemetry mock
        self.mock_telemetry = {
            "python_version": "3.13.0",
            "has_pdflatex": True,
            "has_xelatex": False,
            "has_pdfinfo": True,
            "api_keys_status": {
                "GEMINI_API_KEY": True,
                "OPENAI_API_KEY": False,
                "STITCH_API_KEY": False,
            },
        }

    def test_headless_execution_without_streamlit_raises(self):
        """Assert calling run() when st is None raises RuntimeError with installation instructions."""
        app = CareerOSApp(st_module=None)
        with self.assertRaises(RuntimeError) as ctx:
            app.run()
        self.assertIn("Streamlit is not installed", str(ctx.exception))

    def test_full_application_rendering_lifecycle(self):
        """Assert CareerOSApp configures page, renders sidebar telemetry, and orchestrates tabs."""
        app = CareerOSApp(
            st_module=self.mock_st,
            ssot_renderer=self.mock_ssot_renderer,
            cv_renderer=self.mock_cv_renderer,
            interview_renderer=self.mock_interview_renderer,
            telemetry_provider=lambda: self.mock_telemetry,
        )

        app.run()

        # 1. Page Config
        self.mock_st.set_page_config.assert_called_once_with(
            page_title="Career OS",
            layout="wide",
            page_icon="💼",
        )

        # 2. Tabs orchestration
        self.mock_st.tabs.assert_called_once_with(
            ["SSOT Manager", "Auto CV Compiler", "Interview Prep"]
        )
        self.mock_ssot_renderer.assert_called_once()
        self.mock_cv_renderer.assert_called_once()
        self.mock_interview_renderer.assert_called_once()

        # 3. Sidebar telemetry rendering audit
        markdown_calls: List[str] = [
            str(call.args[0]) for call in self.mock_st.markdown.mock_calls if call.args
        ]
        all_markdown = "\n".join(markdown_calls)

        self.assertIn("3.13.0", all_markdown)
        self.assertIn("pdflatex", all_markdown)
        self.assertIn("xelatex", all_markdown)
        self.assertIn("pdfinfo", all_markdown)
        self.assertIn("GEMINI_API_KEY", all_markdown)
        self.assertIn("OPENAI_API_KEY", all_markdown)
        self.assertIn("STITCH_API_KEY", all_markdown)
        self.assertIn("Đã nạp", all_markdown)
        self.assertIn("Chưa phát hiện", all_markdown)
        self.assertIn("Chưa cấu hình", all_markdown)

        # 4. Strict Zero-Leakage check on all rendered content
        prohibited_path_patterns = [
            re.compile(r"/media/[a-zA-Z0-9_-]+/"),
            re.compile(r"/home/[a-zA-Z0-9_-]+/"),
            re.compile(r"[A-Z]:\\Users\\[a-zA-Z0-9_.-]+"),
        ]
        for pattern in prohibited_path_patterns:
            self.assertIsNone(
                pattern.search(all_markdown),
                f"Sidebar telemetry leaked prohibited path: {pattern.pattern}",
            )


class TestWidgetKeyIsolation(unittest.TestCase):
    """
    Audits all Streamlit widget keys across tab modules to ensure 100% key prefix isolation.
    - tab_ssot.py must use prefix 'ssot_'
    - tab_cv_compiler.py must use prefix 'cv_'
    - tab_interview.py must use prefix 'iv_'
    """

    def _extract_keys(self, file_path: Path) -> List[str]:
        content = file_path.read_text(encoding="utf-8")
        return re.findall(r'key=[\"\']([a-zA-Z0-9_\-]+)[\"\']', content)

    def test_ssot_tab_key_isolation(self):
        """Assert all widget keys in tab_ssot.py start with 'ssot_'."""
        path = PROJECT_ROOT / "scripts" / "ui" / "tab_ssot.py"
        keys = self._extract_keys(path)
        self.assertGreater(len(keys), 0, "tab_ssot.py should define widget keys")
        for k in keys:
            self.assertTrue(
                k.startswith("ssot_"),
                f"Key '{k}' in tab_ssot.py violates isolation (must start with 'ssot_')",
            )

    def test_cv_compiler_tab_key_isolation(self):
        """Assert all widget keys in tab_cv_compiler.py start with 'cv_'."""
        path = PROJECT_ROOT / "scripts" / "ui" / "tab_cv_compiler.py"
        keys = self._extract_keys(path)
        self.assertGreater(len(keys), 0, "tab_cv_compiler.py should define widget keys")
        for k in keys:
            self.assertTrue(
                k.startswith("cv_"),
                f"Key '{k}' in tab_cv_compiler.py violates isolation (must start with 'cv_')",
            )

    def test_interview_tab_key_isolation(self):
        """Assert all widget keys in tab_interview.py start with 'iv_'."""
        path = PROJECT_ROOT / "scripts" / "ui" / "tab_interview.py"
        keys = self._extract_keys(path)
        self.assertGreater(len(keys), 0, "tab_interview.py should define widget keys")
        for k in keys:
            self.assertTrue(
                k.startswith("iv_"),
                f"Key '{k}' in tab_interview.py violates isolation (must start with 'iv_')",
            )

    def test_cross_tab_key_isolation(self):
        """Assert all widget keys across the three tabs are mutually disjoint and strictly isolated."""
        ssot_keys = set(self._extract_keys(PROJECT_ROOT / "scripts" / "ui" / "tab_ssot.py"))
        cv_keys = set(self._extract_keys(PROJECT_ROOT / "scripts" / "ui" / "tab_cv_compiler.py"))
        iv_keys = set(self._extract_keys(PROJECT_ROOT / "scripts" / "ui" / "tab_interview.py"))

        self.assertTrue(
            ssot_keys.isdisjoint(cv_keys),
            f"Key collision between SSOT and CV tabs: {ssot_keys & cv_keys}",
        )
        self.assertTrue(
            ssot_keys.isdisjoint(iv_keys),
            f"Key collision between SSOT and Interview tabs: {ssot_keys & iv_keys}",
        )
        self.assertTrue(
            cv_keys.isdisjoint(iv_keys),
            f"Key collision between CV and Interview tabs: {cv_keys & iv_keys}",
        )


class TestAntiPathTraversal(unittest.TestCase):
    """Verifies that safe_read_text and safe_write_text prevent directory traversal attacks."""

    def test_safe_read_text_anti_traversal(self):
        """Assert safe_read_text raises ValueError when path attempts to escape project root."""
        traversal_attempts = [
            Path("../../etc/passwd"),
            Path("/etc/passwd"),
            Path("../outside.txt"),
            Path("../../../var/log"),
        ]
        for bad_path in traversal_attempts:
            with self.assertRaises(ValueError, msg=f"Should raise ValueError on {bad_path}"):
                safe_read_text(bad_path)

    def test_safe_write_text_anti_traversal(self):
        """Assert safe_write_text raises ValueError when path attempts to escape project root."""
        traversal_attempts = [
            Path("../../etc/malicious.txt"),
            Path("/tmp/outside_career_os.txt"),
            Path("../forbidden_file.txt"),
        ]
        for bad_path in traversal_attempts:
            with self.assertRaises(ValueError, msg=f"Should raise ValueError on {bad_path}"):
                safe_write_text(bad_path, "payload")

    def test_safe_read_write_legitimate(self):
        """Assert reading and writing legitimate files within project root functions correctly."""
        # 1. Read existing config
        content = safe_read_text(Path("template.config.json"))
        self.assertIn("placeholders", content)

        # 2. Write and read temporary test file within project dist/
        test_file = Path("dist") / "test_safe_traversal_check.tmp"
        test_payload = "Career OS Anti-Traversal Verification Token"
        try:
            write_ok = safe_write_text(test_file, test_payload)
            self.assertTrue(write_ok)
            read_back = safe_read_text(test_file)
            self.assertEqual(read_back, test_payload)
        finally:
            resolved = (PROJECT_ROOT / test_file).resolve()
            if resolved.exists():
                resolved.unlink()


if __name__ == "__main__":
    unittest.main()
