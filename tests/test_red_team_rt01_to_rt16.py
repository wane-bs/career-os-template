#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Red Team Regression Test Suite (RT-01 through RT-16).
Verifies security boundaries, state callbacks, escaping, SSRF/path confinement,
YAML parsing/serialization, dynamic workspace/profile resolution, backup pruning,
updater safety, and template hygiene completely offline.
"""

import asyncio
import contextlib
import io
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import urllib.error
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from scripts import compile_cv
from scripts import one_click_tailor
from scripts import react_update_engine
from scripts import validate_cv_rules
from scripts import validate_ssot
from scripts.core.adk_orchestrator import ADKLifecycleCallbacks, AIMode, CoreToolRegistry
from scripts.core.backup_manager import WorkspaceBackupManager
from scripts.core.campaign_tracker import CampaignConfigManager, CampaignTrackerEngine
from scripts.core.config import (
    TemplateConfig,
    ensure_workspace,
    normalize_slug,
    parse_yaml_frontmatter,
    resolve_active_profile_root,
    resolve_workspace_root,
)
from scripts.core.database import CareerOSDatabase
from scripts.core.latex_adapter import LaTeXSafeAdapter
from scripts.core.mcp_server import create_mcp_server
from scripts.core.secret_vault import CompliantSecretVault
from scripts.core.sentinels import SSOTSentinel
from scripts.core.skill_manager import PDKSkillValidator, SkillManager
from scripts.core.ssot_normalizer import SSOTNormalizer
from scripts.core.stage_token import StageTokenManager
from scripts.core.updater import AutoUpdaterService, UpdateInfo, UpdateVerificationError
from scripts.tailor_pipeline import TailorEngine
from scripts.ui import shared as ui_shared
from scripts.ui.tab_cv_compiler import CVCompilerTabController
from scripts.ui.tab_interview import ApplicationContextParser, InterviewTabController
from scripts.ui.tab_ssot import SSOTTabController


def _make_minimal_workspace(root: Path, custom_config: dict | None = None) -> Path:
    """Create a self-contained CareerOS workspace under root without touching repo files."""
    ensure_workspace(REPO_ROOT, root)
    if custom_config is not None:
        cfg_path = root / "template.config.json"
        base = json.loads(cfg_path.read_text(encoding="utf-8"))
        base.update(custom_config)
        cfg_path.write_text(json.dumps(base, indent=2), encoding="utf-8")
    return root


def _call_mcp_tool(server, tool_name: str, arguments: dict) -> str:
    """Invoke a FastMCP tool deterministically via asyncio and return text payload."""
    async def _run():
        res = await server.call_tool(tool_name, arguments)
        if isinstance(res, tuple):
            blocks = res[0]
        elif hasattr(res, "content"):
            blocks = res.content
        else:
            blocks = res
        if isinstance(blocks, list) and blocks:
            first = blocks[0]
            return getattr(first, "text", str(first))
        return str(res)

    return asyncio.run(_run())


class TestRT01ValidationAndAuxAudit(unittest.TestCase):
    """RT-01: tailored_bullets, summary, metadata, dist/aux/*.tex, and MCP audit."""

    def test_rt01_sentinel_and_tailor_reject_summary_and_tailored_bullets_violations(self):
        with tempfile.TemporaryDirectory() as td:
            ws = _make_minimal_workspace(Path(td))
            cfg = TemplateConfig(ws / "template.config.json")
            sentinel = SSOTSentinel(ws, config=cfg)
            engine = TailorEngine(ws, config=cfg)
            ssot_nums = sentinel.collect_ssot_metrics()
            registry = engine.load_ssot_portfolio_registry()
            tmpl = (ws / "cv" / "Harvard_Master_Resume.template.tex").read_text(encoding="utf-8")

            fake_leak = "/me" + "dia/dev_user/secret_file"
            fake_secret = "AIzaSy" + "DummyTestKey123456789012345678901234"

            bad_cases = [
                ("ungrounded_summary", {"summary": "Boosted alpha by 999% in Q4.", "tailored_bullets": []}),
                ("forbidden_prof_summary", {"professional_summary": "Senior Student building models with 40% gain."}),
                ("leak_summary", {"summary": f"Loaded dataset from {fake_leak}."}),
                ("secret_summary", {"professional_summary": f"Configured {fake_secret} token."}),
                (
                    "ungrounded_tailored_bullet",
                    {
                        "tailored_bullets": [
                            {"id": "tb1", "source_entity_id": "exp_sample_01", "text": "Cut latency by 876%."}
                        ]
                    },
                ),
                (
                    "forbidden_tailored_bullet",
                    {
                        "experiences": [
                            {
                                "entity_id": "exp_sample_01",
                                "company": "Acme",
                                "role": "Analyst",
                                "duration": "2025",
                                "location": "NYC",
                                "bullets": [
                                    {"id": "b1", "source_entity_id": "exp_sample_01", "text": "Reduced overhead by 40%."}
                                ],
                            }
                        ],
                        "tailored_bullets": [
                            {"id": "tb2", "source_entity_id": "exp_sample_01", "text": "Passed CFA Level 1 with 40%."}
                        ],
                    },
                ),
                ("leak_metadata", {"company": fake_leak, "tailored_bullets": []}),
                ("non_str_summary_int", {"summary": 999999, "experiences": []}),
                ("non_str_prof_summary_list", {"professional_summary": [fake_leak, 999999], "experiences": []}),
                (
                    "non_str_exp_bullet_int",
                    {
                        "experiences": [
                            {
                                "entity_id": "exp_sample_01",
                                "company": "Acme",
                                "role": "Analyst",
                                "duration": "2025",
                                "location": "NYC",
                                "bullets": [{"id": "b1", "source_entity_id": "exp_sample_01", "text": 999999}],
                            }
                        ]
                    },
                ),
                (
                    "non_str_tailored_bullet_list",
                    {
                        "tailored_bullets": [
                            {"id": "tb3", "source_entity_id": "exp_sample_01", "text": [fake_leak]}
                        ]
                    },
                ),
            ]

            for label, payload in bad_cases:
                with self.subTest(label=label):
                    errs = sentinel.audit_payload_dict(payload, ssot_nums, label)
                    self.assertTrue(errs, f"SSOTSentinel.audit_payload_dict should reject {label}")

                    ok, _, render_errs = engine.render_latex_template(tmpl, payload, registry)
                    self.assertFalse(ok, f"TailorEngine.render_latex_template should reject {label}")
                    self.assertTrue(render_errs)

            # None bullet text must not raise TypeError in audit_payload_dict or render_latex_template
            none_bullet_payload = {
                "experiences": [
                    {
                        "entity_id": "exp_sample_01",
                        "company": "Acme",
                        "role": "Analyst",
                        "duration": "2025",
                        "location": "NYC",
                        "bullets": [{"id": "b1", "source_entity_id": "exp_sample_01", "text": None}],
                    }
                ],
                "tailored_bullets": [{"id": "tb_none", "source_entity_id": "exp_sample_01", "text": None}],
            }
            self.assertIsInstance(sentinel.audit_payload_dict(none_bullet_payload, ssot_nums, "none_bullet"), list)
            ok_none, _, _ = engine.render_latex_template(tmpl, none_bullet_payload, registry)
            self.assertTrue(ok_none)

    def test_rt01_audit_payload_numbers_and_dist_aux_tex_scan(self):
        with tempfile.TemporaryDirectory() as td:
            ws = _make_minimal_workspace(Path(td))
            cfg = TemplateConfig(ws / "template.config.json")
            bad_payload_path = ws / "metadata" / "applications" / "active" / "sample_role" / "tailored_payload.json"
            bad_payload_path.write_text(
                json.dumps(
                    {
                        "professional_summary": "Generated 777% return with Senior Student.",
                        "tailored_bullets": [
                            {"id": "b1", "source_entity_id": "exp_sample_01", "text": "Saved 654 hours."}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            sentinel = SSOTSentinel(ws, config=cfg)
            payload_errs = sentinel.audit_payload_numbers(sentinel.collect_ssot_metrics())
            self.assertGreaterEqual(len(payload_errs), 2)

            # Fix tailored_payload.json, then place leaky unbalanced .tex into dist/aux/
            bad_payload_path.write_text(json.dumps({"professional_summary": "Cut reporting latency by 40%."}), encoding="utf-8")
            aux_dir = ws / "dist" / "aux"
            aux_dir.mkdir(parents=True, exist_ok=True)
            fake_home = "/ho" + "me/alice/cv"
            (aux_dir / "bad_artifact.tex").write_text(
                f"\\begin{{itemize}}\n\\item Path {fake_home}\n", encoding="utf-8"
            )
            # Non-.tex aux file should not fail audit
            (aux_dir / "ignored.log").write_text("log noise", encoding="utf-8")

            with contextlib.redirect_stdout(io.StringIO()):
                passed = sentinel.run_audit(json_mode=True)
            self.assertFalse(passed)
            self.assertTrue(any("bad_artifact.tex" in e for e in sentinel.errors))

            # Nested subdirectory dist/aux/nested/leak.tex must also be audited
            (aux_dir / "bad_artifact.tex").unlink()
            nested_dir = aux_dir / "nested"
            nested_dir.mkdir(parents=True, exist_ok=True)
            (nested_dir / "leak.tex").write_text(
                f"\\begin{{document}}\n\\item Path {fake_home}\n\\end{{document}}\n", encoding="utf-8"
            )
            with contextlib.redirect_stdout(io.StringIO()):
                passed_nested = sentinel.run_audit(json_mode=True)
            self.assertFalse(passed_nested)
            self.assertTrue(any("leak.tex" in e for e in sentinel.errors))

    def test_rt01_mcp_submit_payload_rejects_bad_filenames_and_ungrounded_summary(self):
        with tempfile.TemporaryDirectory() as td:
            ws = _make_minimal_workspace(Path(td))
            vault = CompliantSecretVault(isolated=True)
            tmgr = StageTokenManager(vault=vault)
            srv = create_mcp_server(workspace_dir=ws, token_mgr=tmgr, vault=vault)

            s0_resp = json.loads(_call_mcp_tool(srv, "get_ssot_context", {}))
            s0_token = s0_resp["stage_token"]

            for bad_name in (".", "notes.txt"):
                with self.assertRaises(Exception):
                    _call_mcp_tool(
                        srv,
                        "submit_tailored_payload",
                        {
                            "stage_token": s0_token,
                            "tailored_payload": json.dumps({"tailored_bullets": []}),
                            "output_filename": bad_name,
                        },
                    )

            bad_resp = json.loads(
                _call_mcp_tool(
                    srv,
                    "submit_tailored_payload",
                    {
                        "stage_token": s0_token,
                        "tailored_payload": json.dumps(
                            {
                                "summary": "Achieved 9999% impossible ROI.",
                                "tailored_bullets": [
                                    {"id": "b1", "source_entity_id": "exp_sample_01", "text": "Cut overhead by 12 hours."}
                                ],
                            }
                        ),
                        "output_filename": "rejected.tex",
                    },
                )
            )
            self.assertFalse(bad_resp["success"])
            self.assertEqual(bad_resp["stage"], "S1_INVALID")
            self.assertFalse((ws / "dist" / "aux" / "rejected.tex").exists())

            # Non-string summary & bullet text must be rejected cleanly without TypeError
            for tc_label, tc_payload in (
                ("summary_int", {"summary": 999999, "experiences": []}),
                (
                    "bullet_int",
                    {
                        "experiences": [
                            {
                                "company": "Acme",
                                "role": "Analyst",
                                "duration": "2025",
                                "location": "NYC",
                                "bullets": [{"id": "b1", "source_entity_id": "exp_sample_01", "text": 999999}],
                            }
                        ]
                    },
                ),
            ):
                tc_resp = json.loads(
                    _call_mcp_tool(
                        srv,
                        "submit_tailored_payload",
                        {
                            "stage_token": s0_token,
                            "tailored_payload": json.dumps(tc_payload),
                            "output_filename": f"rejected_{tc_label}.tex",
                        },
                    )
                )
                self.assertFalse(tc_resp["success"], f"Expected rejection for {tc_label}")
                self.assertEqual(tc_resp["stage"], "S1_INVALID")
                self.assertFalse((ws / "dist" / "aux" / f"rejected_{tc_label}.tex").exists())


class TestRT02AndRT03CallbacksArtifactBindingAndStdout(unittest.TestCase):
    """RT-02 & RT-03: ADK callback gating, MCP artifact binding, and zero stdout leakage."""

    def test_rt02_adk_after_tool_callback_blocks_falsy_success_and_registry_confines_paths(self):
        vault = CompliantSecretVault(isolated=True)
        tmgr = StageTokenManager(vault=vault)
        cb = ADKLifecycleCallbacks(tmgr, vault, ai_mode=AIMode.BYOK)

        s0 = tmgr.issue_token("run-rt02", "S0", b"init", ai_mode=AIMode.BYOK)
        ctx = SimpleNamespace(run_id="run-rt02", state={"current_stage_token": s0})
        tool = SimpleNamespace(name="validate_ssot")

        fail_resp = {"tool": "validate_ssot", "success": False, "errors": ["boom"]}
        out = cb.after_tool_callback(tool, {"stage_token": s0}, ctx, fail_resp)
        self.assertNotIn("next_stage_token", out)
        self.assertEqual(ctx.state["current_stage_token"], s0)

        non_dict = cb.after_tool_callback(tool, {"stage_token": s0}, ctx, None)  # type: ignore[arg-type]
        self.assertIsNone(non_dict)
        self.assertEqual(ctx.state["current_stage_token"], s0)

        ok_resp = {"tool": "validate_ssot", "success": True}
        ok_out = cb.after_tool_callback(tool, {"stage_token": s0}, ctx, ok_resp)
        self.assertIn("next_stage_token", ok_out)
        self.assertEqual(ok_out["stage"], "S1")
        self.assertNotEqual(ctx.state["current_stage_token"], s0)

        with tempfile.TemporaryDirectory() as td:
            ws = _make_minimal_workspace(Path(td))
            reg = CoreToolRegistry(workspace_dir=ws, token_mgr=tmgr)
            t_res = reg.tailor_pipeline({"tailored_bullets": []}, template_path="../../outside.tex")
            self.assertFalse(t_res["success"])
            c_res = reg.compile_cv(tex_path="metadata/core/profile.template.md")
            self.assertFalse(c_res["success"])
            s_res = reg.compile_cv(output_stem="../escape")
            self.assertFalse(s_res["success"])

    def test_rt02_and_rt03_mcp_artifact_binding_failure_gating_and_stdout_isolation(self):
        with tempfile.TemporaryDirectory() as td:
            ws = _make_minimal_workspace(Path(td))
            vault = CompliantSecretVault(isolated=True)
            tmgr = StageTokenManager(vault=vault)
            srv = create_mcp_server(workspace_dir=ws, token_mgr=tmgr, vault=vault)

            s0 = json.loads(_call_mcp_tool(srv, "get_ssot_context", {}))["stage_token"]
            valid_payload = {
                "professional_summary": "Delivered data systems reducing reporting latency by 40%.",
                "tailored_bullets": [
                    {
                        "id": "b1",
                        "source_entity_id": "exp_sample_01",
                        "text": "Engineered Python pipeline saving 12 hours weekly across 15 accounts.",
                        "keywords": ["Python"],
                    }
                ],
            }

            stdout_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf):
                s2_resp = json.loads(
                    _call_mcp_tool(
                        srv,
                        "submit_tailored_payload",
                        {
                            "stage_token": s0,
                            "tailored_payload": json.dumps(valid_payload),
                            "output_filename": "custom_approved.tex",
                        },
                    )
                )
                self.assertTrue(s2_resp["success"])
                s2_tok = s2_resp["stage_token"]

                s3_resp = json.loads(_call_mcp_tool(srv, "run_sentinel_audit", {"stage_token": s2_tok}))
                self.assertTrue(s3_resp["success"])
                s3_tok = s3_resp["stage_token"]

                # Mismatched tex_path must be rejected
                mismatch_resp = json.loads(
                    _call_mcp_tool(
                        srv,
                        "compile_cv_pdf",
                        {"stage_token": s3_tok, "tex_path": "cv/Harvard_Master_Resume.template.tex"},
                    )
                )
                self.assertFalse(mismatch_resp["success"])
                self.assertEqual(mismatch_resp["stage"], "S3_COMPILE_FAILED")

                # Compilation failure must NOT issue S4_COMPLETE
                import compile_cv as _top_compile_cv
                with patch.object(_top_compile_cv, "compile_tex_file", return_value=False) as mock_comp:
                    fail_compile = json.loads(
                        _call_mcp_tool(srv, "compile_cv_pdf", {"stage_token": s3_tok})
                    )
                    self.assertFalse(fail_compile["success"])
                    self.assertNotIn("stage_token", fail_compile)
                    self.assertEqual(Path(mock_comp.call_args[0][0]).name, "custom_approved.tex")

                # Compilation success binds automatically to custom_approved.tex and issues S4_COMPLETE
                def _fake_compile(tex_path, output_stem=None, workspace_root=None):
                    pdf_dir = Path(workspace_root) / "dist" / "pdf"
                    pdf_dir.mkdir(parents=True, exist_ok=True)
                    stem = _top_compile_cv.sanitize_output_stem(output_stem or Path(tex_path).stem)
                    (pdf_dir / f"{stem}.pdf").write_bytes(b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n")
                    return True

                with patch.object(_top_compile_cv, "compile_tex_file", side_effect=_fake_compile):
                    ok_compile = json.loads(
                        _call_mcp_tool(srv, "compile_cv_pdf", {"stage_token": s3_tok})
                    )
                    self.assertTrue(ok_compile["success"])
                    self.assertEqual(ok_compile["stage"], "S4_COMPLETE")
                    self.assertTrue(ok_compile["pdf_path"].endswith("custom_approved.pdf"))

                # Dotted .tex stems (e.g. role.v1.tex & Harvard_Master_Resume.template.tex) must succeed
                dotted_s2 = json.loads(
                    _call_mcp_tool(
                        srv,
                        "submit_tailored_payload",
                        {
                            "stage_token": s0,
                            "tailored_payload": json.dumps(valid_payload),
                            "output_filename": "role.v1.tex",
                        },
                    )
                )
                self.assertTrue(dotted_s2["success"])
                dotted_s3 = json.loads(
                    _call_mcp_tool(srv, "run_sentinel_audit", {"stage_token": dotted_s2["stage_token"]})
                )
                self.assertTrue(dotted_s3["success"])
                with patch.object(_top_compile_cv, "compile_tex_file", side_effect=_fake_compile):
                    dotted_s4 = json.loads(
                        _call_mcp_tool(srv, "compile_cv_pdf", {"stage_token": dotted_s3["stage_token"]})
                    )
                    self.assertTrue(dotted_s4["success"], dotted_s4)
                    self.assertEqual(dotted_s4["stage"], "S4_COMPLETE")
                    self.assertTrue(dotted_s4["pdf_path"].endswith("role_v1.pdf"))

                    # Stateless MCP call on dotted template filename
                    stateless_s3 = tmgr.issue_token("stateless-dotted", "S3", b"x", ai_mode="MCP")
                    tmpl_s4 = json.loads(
                        _call_mcp_tool(
                            srv,
                            "compile_cv_pdf",
                            {"stage_token": stateless_s3, "tex_path": "cv/Harvard_Master_Resume.template.tex"},
                        )
                    )
                    self.assertTrue(tmpl_s4["success"], tmpl_s4)
                    self.assertEqual(tmpl_s4["stage"], "S4_COMPLETE")
                    self.assertTrue(tmpl_s4["pdf_path"].endswith("Harvard_Master_Resume_template.pdf"))

                    # CoreToolRegistry.compile_cv on dotted stems
                    adk_reg = CoreToolRegistry(workspace_dir=ws, token_mgr=tmgr)
                    adk_dotted = adk_reg.compile_cv(tex_path="dist/aux/role.v1.tex")
                    self.assertTrue(adk_dotted["success"], adk_dotted)
                    self.assertTrue(str(adk_dotted["pdf_path"]).endswith("role_v1.pdf"))
                    adk_tmpl = adk_reg.compile_cv(tex_path="cv/Harvard_Master_Resume.template.tex")
                    self.assertTrue(adk_tmpl["success"], adk_tmpl)
                    self.assertTrue(str(adk_tmpl["pdf_path"]).endswith("Harvard_Master_Resume_template.pdf"))

            self.assertEqual(stdout_buf.getvalue(), "", "MCP tools must emit 0 bytes to sys.stdout")


class TestRT04AndRT05CompilerAndPDFDelivery(unittest.TestCase):
    """RT-04 & RT-05: Output stem sanitization, path confinement, stale/multipage PDF unlink."""

    def test_rt04_sanitize_stem_confinement_and_one_click_slug_stem(self):
        with self.assertRaises(ValueError):
            compile_cv.sanitize_output_stem("../../evil")
        with self.assertRaises(ValueError):
            compile_cv.sanitize_output_stem("dir/evil")
        with self.assertRaises(ValueError):
            compile_cv.sanitize_output_stem("C:evil")
        self.assertEqual(compile_cv.sanitize_output_stem("Acme Role! (2026)"), "Acme_Role_2026")

        with tempfile.TemporaryDirectory() as td:
            ws = _make_minimal_workspace(Path(td))
            with self.assertRaises(ValueError):
                compile_cv.confine_path_to_dir(ws / "outside.pdf", ws / "dist" / "pdf")

            tex = ws / "cv" / "Harvard_Master_Resume.template.tex"
            with self.assertRaises(ValueError):
                compile_cv.compile_tex_file(tex, output_stem="../../evil", workspace_root=ws)

            jd_file = ws / "sample_jd.txt"
            jd_file.write_text("Python SQL Financial Modeling role", encoding="utf-8")

            with contextlib.redirect_stdout(io.StringIO()), patch("subprocess.run") as mock_sub:
                mock_sub.return_value = SimpleNamespace(returncode=0, stdout="ok", stderr="")
                res = one_click_tailor.run_pipeline(
                    ws,
                    file_path=str(jd_file),
                    company="Acme: Corp/../Evil",
                    role="Senior/Dev",
                    skip_compile=False,
                )
            self.assertEqual(res["slug"], "acme_corp_evil_senior_dev")
            cmd = mock_sub.call_args[0][0]
            out_idx = cmd.index("--output-name")
            self.assertEqual(cmd[out_idx + 1], "acme_corp_evil_senior_dev_Resume")

    def test_rt05_compile_tex_file_and_ui_unlink_stale_and_multipage_pdfs(self):
        with tempfile.TemporaryDirectory() as td:
            ws = _make_minimal_workspace(Path(td))
            tex = ws / "cv" / "Harvard_Master_Resume.template.tex"
            pdf_dir = ws / "dist" / "pdf"
            pdf_dir.mkdir(parents=True, exist_ok=True)
            stale_pdf = pdf_dir / "rt05_cv.pdf"
            stale_pdf.write_bytes(b"%PDF-1.4\nstale")

            # 1) Non-zero pdflatex exit code must unlink stale PDF even if file recreated
            def _fail_pdflatex(cmd, **kwargs):
                stale_pdf.write_bytes(b"%PDF-1.4\nbroken")
                return SimpleNamespace(returncode=1, stdout="err", stderr="err")

            with contextlib.redirect_stdout(io.StringIO()), patch(
                "scripts.compile_cv.subprocess.run", side_effect=_fail_pdflatex
            ):
                ok = compile_cv.compile_tex_file(tex, output_stem="rt05_cv", workspace_root=ws)
            self.assertFalse(ok)
            self.assertFalse(stale_pdf.exists())

            # 2) Pages > 1 must unlink compiled PDF and return False
            def _multipage_run(cmd, **kwargs):
                if "pdflatex" in str(cmd[0]):
                    stale_pdf.write_bytes(b"%PDF-1.4\n2pages")
                    return SimpleNamespace(returncode=0, stdout="ok", stderr="")
                return SimpleNamespace(returncode=0, stdout="Pages:          2\n", stderr="")

            with contextlib.redirect_stdout(io.StringIO()), patch(
                "scripts.compile_cv.subprocess.run", side_effect=_multipage_run
            ):
                ok_multi = compile_cv.compile_tex_file(tex, output_stem="rt05_cv", workspace_root=ws)
            self.assertFalse(ok_multi)
            self.assertFalse(stale_pdf.exists())

            # 3) UI render_pdf_delivery refuses failed compile status and multipage PDF
            controller = CVCompilerTabController(project_root=ws)
            fake_st = MagicMock()
            fake_st.session_state = {"cv_compile_status_demo": "failed"}
            demo_pdf = pdf_dir / "demo_Resume.pdf"
            demo_pdf.write_bytes(b"%PDF-1.4\nstale")

            with patch("scripts.ui.tab_cv_compiler.st", fake_st):
                controller.render_pdf_delivery("demo")
            self.assertFalse(demo_pdf.exists())
            fake_st.download_button.assert_not_called()

            fake_st.reset_mock()
            fake_st.session_state = {"cv_compile_status_demo": "ok"}
            demo_pdf.write_bytes(b"%PDF-1.4\nmultipage")
            with patch("scripts.ui.tab_cv_compiler.st", fake_st), patch(
                "scripts.ui.tab_cv_compiler.resolve_toolchain_binary", return_value="pdfinfo"
            ), patch(
                "scripts.ui.tab_cv_compiler.subprocess.run",
                return_value=SimpleNamespace(returncode=0, stdout="Pages:          2\n", stderr=""),
            ):
                controller.render_pdf_delivery("demo")
            self.assertFalse(demo_pdf.exists())
            fake_st.download_button.assert_not_called()


class TestRT06AndRT07EscapingAndSSRF(unittest.TestCase):
    """RT-06 & RT-07: LaTeX backslash/URL escaping and SSRF + HTTPS checks."""

    def test_rt06_latex_backslash_and_url_scheme_escaping(self):
        escaped = LaTeXSafeAdapter.escape_latex(r"\$100 & {50%} #1 _~^")
        self.assertTrue(escaped.startswith(r"\textbackslash{}\$100"))
        self.assertIn(r"\&", escaped)
        self.assertIn(r"\{50\%\}", escaped)
        self.assertIn(r"\#1", escaped)
        self.assertIn(r"\_\textasciitilde{}\textasciicircum{}", escaped)
        self.assertNotIn(r"\textbackslash\{\}", escaped)

        for unsafe_url in ("javascript:alert(1)", "file:///etc/passwd", "data:text/html,<h1>x</h1>", "[REPO_URL]"):
            self.assertEqual(LaTeXSafeAdapter.escape_url(unsafe_url), "")
            item = LaTeXSafeAdapter.format_project_item("Proj", "Python", unsafe_url, ["Built tool"])
            self.assertIn("[Internal Project]", item)
            self.assertNotIn(r"\href{", item)

        safe_url = LaTeXSafeAdapter.escape_url(r"https://example.com/a\b{c}%20#top")
        self.assertIn(r"\textbackslash{}", safe_url)
        self.assertIn(r"\{c\}", safe_url)
        self.assertIn(r"\%20", safe_url)
        self.assertIn(r"\#top", safe_url)
        self.assertTrue(LaTeXSafeAdapter.escape_url("mailto:candidate@example.com").startswith("mailto:"))

    def test_rt07_ssrf_blocking_redirects_and_updater_https(self):
        for blocked in (
            "file:///etc/passwd",
            "http://127.0.0.1/admin",
            "http://169.254.169.254/latest/meta-data/",
            "http://localhost:8080/health",
            "http://10.0.0.1/internal",
            "http://[::1]/loopback",
        ):
            with self.subTest(url=blocked), self.assertRaises(ValueError):
                one_click_tailor.fetch_url_content(blocked)

        # Pre-redirect SSRF defense inside _SafeHTTPRedirectHandler
        handler = one_click_tailor._SafeHTTPRedirectHandler()
        orig_req = urllib.request.Request("https://example.com/jobs")
        for redir_target in ("http://127.0.0.1/secret", "http://169.254.169.254/", "file:///etc/passwd"):
            with self.assertRaises(ValueError):
                handler.redirect_request(orig_req, io.BytesIO(b""), 302, "Found", {}, redir_target)

        # Mocked opener verifying redirect handler runs inside fetch_url_content
        class _DummyOpener:
            def open(self, req, timeout=15):
                handler.redirect_request(req, io.BytesIO(b""), 302, "Found", {}, "http://10.0.0.5/private")
                raise AssertionError("Should not reach here")

        with patch("scripts.one_click_tailor.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443))]), patch(
            "scripts.one_click_tailor.urllib.request.build_opener", return_value=_DummyOpener()
        ):
            with self.assertRaises(ValueError):
                one_click_tailor.fetch_url_content("https://example.com/jobs")

        # AutoUpdaterService rejects http:// and file:// URLs
        updater = AutoUpdaterService(repo="owner/repo", current_version="2.2.2")
        for bad_proto in ("http://example.com/pkg.tar.gz", "file:///tmp/pkg.tar.gz"):
            info = UpdateInfo(
                current_version="2.2.2",
                latest_version="2.3.0",
                has_update=True,
                release_name="v2.3.0",
                release_notes="",
                asset_name="CareerOS-Linux-x64.tar.gz",
                asset_download_url=bad_proto,
                checksum_url="https://example.com/SHA256SUMS.txt",
            )
            with self.assertRaises(UpdateVerificationError):
                updater.download_and_verify(info)


class TestRT08AndRT09SlugAndLevelVocab(unittest.TestCase):
    """RT-08 & RT-09: Cross-layer slug consistency and controlled level_groups alignment."""

    def test_rt08_unified_slug_normalization_across_all_layers(self):
        self.assertEqual(normalize_slug("-foo-"), "foo")
        self.assertEqual(normalize_slug("Acme-Corp_Senior-Dev"), "acme_corp_senior_dev")
        self.assertEqual(ui_shared.sanitize_slug("Acme-Corp Senior-Dev"), "acme_corp_senior_dev")

        with tempfile.TemporaryDirectory() as td:
            ws = _make_minimal_workspace(Path(td))
            db = CareerOSDatabase(workspace_dir=ws)
            db.initialize()
            app = db.create_application(company="Acme-Corp", role_title="Senior-Dev")
            self.assertEqual(app["slug"], "acme_corp_senior_dev")

            tracker = CampaignTrackerEngine(workspace_dir=ws, db=db)
            row = tracker.upsert_application_tracker(company="Acme-Corp", role_title="Senior-Dev")
            self.assertEqual(row["slug"], "acme_corp_senior_dev")

            jd_file = ws / "jd.txt"
            jd_file.write_text("Python SQL", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                pipe = one_click_tailor.run_pipeline(
                    ws, file_path=str(jd_file), company="Acme-Corp", role="Senior-Dev", skip_compile=True
                )
            self.assertEqual(pipe["slug"], "acme_corp_senior_dev")

    def test_rt09_level_groups_alignment_and_analytics_bucketing(self):
        expected_levels = [
            "intern", "fresher", "junior", "middle", "senior", "lead", "manager", "director", "fullstack"
        ]
        schema_data = json.loads(
            (REPO_ROOT / ".agents" / "protocols" / "campaign_tracker_xom_schema.json").read_text(encoding="utf-8")
        )
        self.assertEqual(schema_data["controlled_vocabularies"]["level_groups"], expected_levels)
        from scripts.ui import tab_cv_compiler
        self.assertEqual(list(tab_cv_compiler._CANONICAL_LEVEL_GROUPS), expected_levels)

        with tempfile.TemporaryDirectory() as td:
            ws = _make_minimal_workspace(Path(td))
            cfg_mgr = CampaignConfigManager(workspace_dir=ws)
            self.assertEqual(cfg_mgr.vocab["level_groups"], expected_levels)

            db = CareerOSDatabase(workspace_dir=ws)
            db.initialize()
            tracker = CampaignTrackerEngine(workspace_dir=ws, db=db)
            for idx, lvl in enumerate(expected_levels):
                rec = tracker.upsert_application_tracker(
                    company=f"Co{idx}",
                    role_title=f"Role {lvl}",
                    level_group=lvl,
                    skill_keywords="Python, SQL",
                )
                self.assertTrue(rec["app_code"].startswith("APP-"))
                with db.adapter.connect() as conn:
                    row = conn.execute(
                        "SELECT level_group FROM application_tracker_meta WHERE application_id = ?;",
                        (rec["application_id"],),
                    ).fetchone()
                    self.assertEqual(row["level_group"], lvl)

            analytics = tracker.get_keyword_and_demand_analytics()
            py_row = next(r for r in analytics["top_keywords"] if r["keyword"].lower() == "python")
            self.assertEqual(py_row["junior_count"], 3)  # intern + fresher + junior
            self.assertEqual(py_row["middle_count"], 1)  # middle
            self.assertEqual(py_row["senior_plus_count"], 5)  # senior + lead + manager + director + fullstack


class TestRT10DynamicWorkspaceAndProfileResolution(unittest.TestCase):
    """RT-10: Dynamic CAREER_OS_HOME, secondary SQLite profile, and explicit project_root."""

    def test_rt10_dynamic_workspace_and_secondary_profile_resolution(self):
        with tempfile.TemporaryDirectory() as td1, tempfile.TemporaryDirectory() as td2:
            ws1 = _make_minimal_workspace(Path(td1))
            ws2 = _make_minimal_workspace(Path(td2))

            # Explicit project_root without mutating os.environ
            db2 = CareerOSDatabase(workspace_dir=ws2)
            db2.initialize()
            sec = db2.create_profile(slug="quant_track", display_name="Quant Track")
            db2.switch_profile(sec["id"])

            sec_root = resolve_active_profile_root(ws2)
            self.assertEqual(sec_root, (ws2 / "profiles" / "quant_track").resolve())

            # Ensure controllers bind to ws2 & sec_root cleanly without CAREER_OS_HOME set
            ssot_ctrl = SSOTTabController(project_root=ws2)
            cv_ctrl = CVCompilerTabController(project_root=ws2)
            iv_ctrl = InterviewTabController(project_root=ws2)
            self.assertEqual(ssot_ctrl.project_root, ws2.resolve())
            self.assertEqual(ssot_ctrl.file_manager.active_root, sec_root)
            self.assertEqual(cv_ctrl.active_root, sec_root)
            self.assertEqual(iv_ctrl.project_root, ws2.resolve())
            ok_new, _, new_app_dir = cv_ctrl.create_new_application("Gamma", "Analyst")
            self.assertTrue(ok_new)
            self.assertEqual(new_app_dir.resolve(), (sec_root / "metadata" / "applications" / "active" / "gamma_analyst").resolve())
            listed_apps = [p.name for p in ui_shared.UIConfigManager(ws2).list_active_applications()]
            self.assertIn("gamma_analyst", listed_apps)

            # Dynamic CAREER_OS_HOME switch post-import
            with patch.dict(os.environ, {"CAREER_OS_HOME": str(ws1)}):
                self.assertEqual(resolve_workspace_root(), ws1.resolve())
                self.assertEqual(CareerOSDatabase().workspace_dir, ws1.resolve())
                self.assertEqual(CampaignTrackerEngine().workspace_dir, ws1.resolve())
                self.assertEqual(SkillManager().workspace_dir, ws1.resolve())
                self.assertEqual(CoreToolRegistry().workspace_dir, ws1.resolve())
                with contextlib.redirect_stdout(io.StringIO()), patch.object(sys, "argv", ["validate_ssot.py"]):
                    self.assertEqual(validate_ssot.main(), 0)
                with contextlib.redirect_stdout(io.StringIO()), patch.object(sys, "argv", ["validate_cv_rules.py"]):
                    self.assertEqual(validate_cv_rules.main(), 0)

            with patch.dict(os.environ, {"CAREER_OS_HOME": str(ws2)}):
                self.assertEqual(resolve_workspace_root(), ws2.resolve())
                self.assertEqual(resolve_active_profile_root(), sec_root)
                _, active_comp, _, pdf_dir, _ = compile_cv._resolve_compiler_paths(None)
                self.assertEqual(active_comp, sec_root)
                self.assertEqual(pdf_dir, (ws2 / "dist" / "pdf").resolve())

                # one_click_tailor.main() respects CAREER_OS_HOME and active secondary profile
                jd_file = ws2 / "jd.txt"
                jd_file.write_text("Python SQL", encoding="utf-8")
                with contextlib.redirect_stdout(io.StringIO()), patch.object(
                    sys,
                    "argv",
                    ["one_click_tailor.py", "--file", str(jd_file), "--company", "Beta", "--role", "Quant", "--skip-compile"],
                ):
                    one_click_tailor.main()
                self.assertTrue((sec_root / "metadata" / "applications" / "active" / "beta_quant" / "tailored_payload.json").exists())
                self.assertFalse((ws2 / "metadata" / "applications" / "active" / "beta_quant").exists())


class TestRT11YAMLSerializationAndInterviewParser(unittest.TestCase):
    """RT-11: Consistent YAML parsing, malformed YAML resilience, quoting, and tailored_bullets."""

    def test_rt11_multiline_yaml_coercion_malformed_handling_and_roundtrip(self):
        # Malformed YAML returns ({}, content) safely
        malformed = "---\nkey: [unclosed\n---\nBody text\n"
        meta_bad, body_bad = parse_yaml_frontmatter(malformed)
        self.assertEqual(meta_bad, {})
        self.assertEqual(body_bad, malformed)

        with tempfile.TemporaryDirectory() as td:
            ws = _make_minimal_workspace(Path(td))
            exp_file = ws / "metadata" / "portfolio" / "experiences" / "exp_multiline.md"
            exp_file.write_text(
                "---\n"
                "id: 101\n"
                "company: Acme & Co\n"
                "role: Quant Analyst\n"
                "duration: 2025-01-15\n"
                "verified_numbers:\n"
                "  - 42%\n"
                "  - 9\n"
                "---\n\n"
                "- Reduced slippage by 42% over 9 months.\n",
                encoding="utf-8",
            )
            proj_file = ws / "metadata" / "portfolio" / "projects" / "proj_multiline.md"
            proj_file.write_text(
                "---\n"
                "id: proj_ml\n"
                "name: Alpha Engine\n"
                "repository: https://example.com/alpha\n"
                "tech_stack:\n"
                "  - Python\n"
                "  - SQL\n"
                "verified_numbers:\n"
                "  - 42%\n"
                "---\n\n"
                "- Processed feeds with 42% speedup.\n",
                encoding="utf-8",
            )

            sentinel = SSOTSentinel(ws)
            self.assertIn("42%", sentinel.collect_ssot_metrics())

            engine = TailorEngine(ws)
            reg = engine.load_ssot_portfolio_registry()
            self.assertIn("101", reg)
            self.assertEqual(reg["101"]["duration"], "2025-01-15")
            self.assertEqual(reg["proj_ml"]["tech_stack"], "Python, SQL")
            self.assertEqual(reg["proj_ml"]["repo_url"], "https://example.com/alpha")

            parsed_exp = SSOTNormalizer.parse_experience(exp_file.read_text(encoding="utf-8"))
            parsed_proj = SSOTNormalizer.parse_project(proj_file.read_text(encoding="utf-8"))
            self.assertEqual(parsed_exp["duration"], "2025-01-15")
            self.assertEqual(parsed_proj["tech_stack"], "Python, SQL")
            self.assertEqual(parsed_proj["repository"], "https://example.com/alpha")

            # Special YAML characters serialize cleanly and roundtrip via yaml.safe_load
            serialized = SSOTNormalizer.serialize_experience(
                {
                    "id": "exp_special",
                    "company": 'Acme: "Alpha" #1',
                    "role": "Lead: Quant",
                    "duration": "2024 - 2025",
                    "location": "New York: NY",
                    "department": "R&D",
                    "verified_numbers": ["15%"],
                    "bullets": ["Built pipeline: cut latency by 15% #fast"],
                }
            )
            fm_meta, _ = parse_yaml_frontmatter(serialized)
            self.assertEqual(fm_meta["company"], 'Acme: "Alpha" #1')

            sm = SkillManager(ws)
            skill_dir = sm.scaffold_custom_skill(
                "quoted-skill",
                description='Handles "quotes": colons & #hashes cleanly',
                author='Dev: "One"',
            )
            skill_meta, _ = parse_yaml_frontmatter((skill_dir / "SKILL.md").read_text(encoding="utf-8"))
            self.assertEqual(skill_meta["description"], 'Handles "quotes": colons & #hashes cleanly')

            db = CareerOSDatabase(workspace_dir=ws)
            db.initialize()
            db_app = db.create_application(company='Foo: "Bar" #2', role_title="Dev: Lead")
            ctx_meta, _ = parse_yaml_frontmatter(
                (ws / db_app["rel_dir_path"] / "context.md").read_text(encoding="utf-8")
            )
            self.assertEqual(ctx_meta["company"], 'Foo: "Bar" #2')

    def test_rt11_interview_parser_tailored_bullets_and_string_bullets(self):
        with tempfile.TemporaryDirectory() as td:
            ws = _make_minimal_workspace(Path(td))
            app_dir = ws / "metadata" / "applications" / "active" / "demo_app"
            app_dir.mkdir(parents=True, exist_ok=True)
            (app_dir / "context.md").write_text(
                "---\ncompany: 2026\nrole: Quant\nstatus: applied\n---\n", encoding="utf-8"
            )
            (app_dir / "tailored_payload.json").write_text(
                json.dumps(
                    {
                        "professional_summary": "Improved throughput by 35%.",
                        "tailored_bullets": [
                            {"id": "b1", "source_entity_id": "exp_01", "text": "Cut cost by 22% using Python."},
                            {"id": "b2", "source_entity_id": "proj_01", "text": "Built engine handling 3x load."},
                            "Standalone string bullet saving 8 hours.",
                        ],
                    }
                ),
                encoding="utf-8",
            )
            parser = ApplicationContextParser(project_root=ws)
            ctx = parser.load_context(app_dir)
            self.assertEqual(ctx.company, "2026")
            self.assertEqual(len(ctx.experiences), 2)
            self.assertEqual(len(ctx.projects), 1)
            self.assertIsInstance(ctx.projects[0]["tech_stack"], str)
            self.assertTrue(any("22%" in m for m in ctx.metrics))
            self.assertTrue(any("3x" in m for m in ctx.metrics))


class TestRT12RT13RT14RT15RT16(unittest.TestCase):
    """RT-12 (PDK regex/aux), RT-13 (backup prune), RT-14 (DB/vault), RT-15 (updater), RT-16 (templates)."""

    def test_rt12_pdk_skill_validator_regex_and_auxiliary_scan(self):
        with tempfile.TemporaryDirectory() as td:
            ws = _make_minimal_workspace(Path(td))
            skills_root = ws / ".agents" / "skills"

            def _make_skill(name: str, body: str, aux_rel: str | None = None, aux_body: str = "") -> Path:
                d = skills_root / name
                d.mkdir(parents=True, exist_ok=True)
                (d / "SKILL.md").write_text(
                    f"---\nname: {name}\ndescription: Valid test skill\n---\n\n{body}\n",
                    encoding="utf-8",
                )
                if aux_rel:
                    ap = d / aux_rel
                    ap.parent.mkdir(parents=True, exist_ok=True)
                    ap.write_text(aux_body, encoding="utf-8")
                return d

            # Allowed domains & harmless non-Users Windows path should pass
            ok_dir = _make_skill(
                "clean-skill",
                "Contacts: a@example.com, b@example.org, c@example.net. Path C:\\Archive\\notes.txt",
            )
            ok, errs, _ = PDKSkillValidator.validate_skill_directory(ok_dir, ws)
            self.assertTrue(ok, f"Clean skill should pass, got: {errs}")

            # /media/, C:\Users\, evil@example.com.attacker.org, and leaky aux script must fail
            bad_media = _make_skill("bad-media", "Path: " + "/me" + "dia/user/repo")
            self.assertFalse(PDKSkillValidator.validate_skill_directory(bad_media, ws)[0])

            bad_win = _make_skill("bad-win", "Path: " + "C:\\Use" + "rs\\alice\\file.txt")
            self.assertFalse(PDKSkillValidator.validate_skill_directory(bad_win, ws)[0])

            bad_email = _make_skill("bad-email", "Email: " + "evil@example.com" + ".attacker.org")
            self.assertFalse(PDKSkillValidator.validate_skill_directory(bad_email, ws)[0])

            bad_aux = _make_skill("bad-aux", "Clean SKILL.md", "scripts/helper.py", "p = '/ho" "me/bob/key'\n")
            ok_aux, errs_aux, _ = PDKSkillValidator.validate_skill_directory(bad_aux, ws)
            self.assertFalse(ok_aux)
            self.assertTrue(any("scripts/helper.py" in e for e in errs_aux))

    def test_rt13_backup_restore_prunes_post_snapshot_files_and_symlinks(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            meta = ws / "metadata"
            (meta / "core").mkdir(parents=True)
            (meta / "empty_kept").mkdir(parents=True)
            kept_file = meta / "core" / "profile.md"
            kept_file.write_text("v1", encoding="utf-8")

            mgr = WorkspaceBackupManager(ws)
            snap = mgr.create_snapshot("baseline")

            # Mutate after snapshot: extra file, extra dir, extra symlink to kept file
            kept_file.write_text("v2", encoding="utf-8")
            extra_file = meta / "post_extra.txt"
            extra_file.write_text("delete me", encoding="utf-8")
            extra_dir = meta / "post_dir"
            extra_dir.mkdir()
            (extra_dir / "nested.txt").write_text("nested", encoding="utf-8")
            extra_link = meta / "sneaky_link.md"
            extra_link.symlink_to(kept_file)

            self.assertTrue(mgr.restore_snapshot(snap.name))
            self.assertEqual(kept_file.read_text(encoding="utf-8"), "v1")
            self.assertFalse(extra_file.exists())
            self.assertFalse(extra_dir.exists())
            self.assertFalse(extra_link.exists() or extra_link.is_symlink())
            self.assertTrue((meta / "empty_kept").is_dir())
            self.assertTrue((ws / ".backups" / snap.name).exists())

    def test_rt14_database_initialize_workspace_dir_and_vault_keyring_rotation(self):
        with tempfile.TemporaryDirectory() as td:
            ws = _make_minimal_workspace(
                Path(td),
                custom_config={"llm": {"gemini_models": ["gemini-custom-rt14"]}},
            )
            db = CareerOSDatabase(workspace_dir=ws)
            db.initialize()
            with db.adapter.connect() as conn:
                row = conn.execute(
                    "SELECT model_name FROM feature_models WHERE feature_name = 'cv_tailor';"
                ).fetchone()
            self.assertEqual(row["model_name"], "gemini-custom-rt14")

        # Keyring rotation clears stale _ephemeral_store
        fake_store = {}
        mock_kr = MagicMock()
        mock_kr.get_keyring.return_value = MagicMock()
        mock_kr.set_password.side_effect = lambda svc, k, v: fake_store.__setitem__((svc, k), v)
        mock_kr.get_password.side_effect = lambda svc, k: fake_store.get((svc, k))

        with patch("scripts.core.secret_vault.keyring", mock_kr):
            vault = CompliantSecretVault(isolated=True)
            vault._ephemeral_store["GEMINI_API_KEY"] = "stale-ram-key"
            vault.set_secret("GEMINI_API_KEY", "rotated-keyring-key")
            self.assertNotIn("GEMINI_API_KEY", vault._ephemeral_store)
            self.assertEqual(vault.get_secret("GEMINI_API_KEY"), "rotated-keyring-key")

    def test_rt15_updater_windows_robocopy_posix_shlex_quote_and_tar_symlink_safety(self):
        svc = AutoUpdaterService(repo="owner/repo", current_version="2.2.2")
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)

            # 1) Windows cross-drive robocopy fallback
            win_zip = td_path / "CareerOS-Windows-Portable.zip"
            with zipfile.ZipFile(win_zip, "w") as zf:
                zf.writestr("CareerOS/CareerOS.exe", b"mz")
            app_dir = td_path / "win_app"
            app_dir.mkdir()
            fake_exe = app_dir / "CareerOS.exe"
            fake_exe.write_bytes(b"old")

            with patch("platform.system", return_value="Windows"), patch.object(
                sys, "frozen", True, create=True
            ), patch.object(sys, "executable", str(fake_exe)), patch("subprocess.Popen") as mock_popen:
                ok, _ = svc.apply_update_and_restart(win_zip, app_dir=app_dir, schedule_exit=False)
                self.assertTrue(ok)
                cmd_path = Path(mock_popen.call_args[0][0][2])
                cmd_text = cmd_path.read_text(encoding="utf-8")
                self.assertIn("robocopy", cmd_text)
                self.assertIn("careeros_stage_", cmd_text)
                cmd_path.unlink(missing_ok=True)
                for m in set(__import__("re").findall(r'rmdir /s /q "([^"]*careeros_stage_[^"]*)"', cmd_text)):
                    shutil.rmtree(m, ignore_errors=True)

            # 2) POSIX shlex.quote with spaces and metacharacters
            linux_tar = td_path / "CareerOS-Linux-x64.tar.gz"
            with tarfile.open(linux_tar, "w:gz") as tf:
                ti = tarfile.TarInfo(name="CareerOS/CareerOS")
                data = b"elf"
                ti.size = len(data)
                ti.mode = 0o755
                tf.addfile(ti, io.BytesIO(data))
            space_app = td_path / "app with $spaces"
            space_app.mkdir()
            space_bin = space_app / "CareerOS"
            space_bin.write_bytes(b"old")

            with patch("platform.system", return_value="Linux"), patch.object(
                sys, "frozen", True, create=True
            ), patch.object(sys, "executable", str(space_bin)), patch("subprocess.Popen") as mock_popen:
                ok, _ = svc.apply_update_and_restart(linux_tar, app_dir=space_app, schedule_exit=False)
                self.assertTrue(ok)
                sh_path = Path(mock_popen.call_args[0][0][0][1] if isinstance(mock_popen.call_args[0][0][0], list) else mock_popen.call_args[0][0][1])
                sh_text = sh_path.read_text(encoding="utf-8")
                self.assertIn("'app with $spaces'", sh_text.replace(str(td_path) + "/", ""))
                sh_path.unlink(missing_ok=True)
                import re as _re
                for _, stage_m in _re.findall(r"""rm -rf (["']?)([^"'\s]*careeros_stage_[^"'\s]*)\1""", sh_text):
                    shutil.rmtree(stage_m, ignore_errors=True)

            # 3) Tar symlink escape & filter="data" on Python 3.12+
            evil_tar = td_path / "evil_symlink.tar.gz"
            with tarfile.open(evil_tar, "w:gz") as tf:
                ti = tarfile.TarInfo(name="escape_link")
                ti.type = tarfile.SYMTYPE
                ti.linkname = "../../etc/passwd"
                tf.addfile(ti)

            with patch("platform.system", return_value="Linux"), patch.object(
                sys, "frozen", True, create=True
            ):
                ok_sym, msg_sym = svc.apply_update_and_restart(evil_tar, app_dir=space_app, schedule_exit=False)
                self.assertFalse(ok_sym)
                self.assertIn("Tar slip", msg_sym)

            if hasattr(tarfile, "data_filter"):
                with patch("platform.system", return_value="Linux"), patch.object(
                    sys, "frozen", True, create=True
                ), patch.object(sys, "executable", str(space_bin)), patch("subprocess.Popen") as mock_popen, patch(
                    "tarfile.TarFile.extract", autospec=True
                ) as mock_extract:
                    ok_f, _ = svc.apply_update_and_restart(linux_tar, app_dir=space_app, schedule_exit=False)
                    self.assertTrue(ok_f)
                    self.assertEqual(mock_extract.call_args.kwargs.get("filter"), "data")
                    sh_path = Path(mock_popen.call_args[0][0][1])
                    sh_text = sh_path.read_text(encoding="utf-8")
                    sh_path.unlink(missing_ok=True)
                    import re as _re
                    for _, stage_m in _re.findall(r"""rm -rf (["']?)([^"'\s]*careeros_stage_[^"'\s]*)\1""", sh_text):
                        shutil.rmtree(stage_m, ignore_errors=True)

    def test_rt16_template_github_ai_tells_and_unique_scaffolder(self):
        tmpl_text = (REPO_ROOT / "cv" / "Harvard_Master_Resume.template.tex").read_text(encoding="utf-8")
        self.assertIn("https://github.com/[GITHUB_USERNAME]", tmpl_text)
        self.assertNotIn("Results-driven", tmpl_text)
        self.assertNotIn("Demonstrated track record", tmpl_text)

        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            scaffolder = react_update_engine.MetadataScaffolder(ws)
            p1 = scaffolder.scaffold_entry(react_update_engine.INTENT_EXP, "Built ETL cutting latency 40%.", ["40%"])
            p2 = scaffolder.scaffold_entry(react_update_engine.INTENT_EXP, "Built ETL cutting latency 40%.", ["40%"])
            self.assertIsNotNone(p1)
            self.assertIsNotNone(p2)
            self.assertNotEqual(p1, p2)
            m1, _ = parse_yaml_frontmatter(p1.read_text(encoding="utf-8"))
            m2, _ = parse_yaml_frontmatter(p2.read_text(encoding="utf-8"))
            self.assertNotEqual(m1["id"], m2["id"])


if __name__ == "__main__":
    unittest.main()
