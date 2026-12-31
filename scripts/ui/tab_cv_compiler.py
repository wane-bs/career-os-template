#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Auto CV Compiler Tab (Architecture v2.0 - OOP)
Streamlit tab providing end-to-end active application selection, JD ingestion,
3-step deterministic compilation pipeline (Tailor -> Validate -> Compile),
real-time status reporting, and single-page Harvard PDF delivery.
"""

import os
import re
import json
import uuid
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional, Dict, Tuple, Any, List

try:
    import streamlit as st
except ImportError:
    st = None

try:
    from scripts.core.stage_token import StageTokenManager
    from scripts.core.secret_vault import CompliantSecretVault
    from scripts.core.adk_orchestrator import AIProviderGateway, AIMode
    from scripts.core.database import CareerOSDatabase
except ImportError:
    try:
        from core.stage_token import StageTokenManager
        from core.secret_vault import CompliantSecretVault
        from core.adk_orchestrator import AIProviderGateway, AIMode
        from core.database import CareerOSDatabase
    except ImportError:
        StageTokenManager = None  # type: ignore
        CompliantSecretVault = None  # type: ignore
        AIProviderGateway = None  # type: ignore
        AIMode = None  # type: ignore
        CareerOSDatabase = None  # type: ignore

_FALLBACK_ROOT: Path = Path(__file__).resolve().parent.parent.parent
_CANONICAL_LEVEL_GROUPS: List[str] = [
    "intern",
    "fresher",
    "junior",
    "middle",
    "senior",
    "lead",
    "manager",
    "director",
    "fullstack",
]

try:
    from scripts.core.config import (
        resolve_toolchain_binary,
        resolve_workspace_root,
        resolve_active_profile_root,
        parse_yaml_frontmatter,
        normalize_slug,
    )
except ImportError:
    try:
        from core.config import (
            resolve_toolchain_binary,
            resolve_workspace_root,
            resolve_active_profile_root,
            parse_yaml_frontmatter,
            normalize_slug,
        )
    except ImportError:
        def resolve_toolchain_binary(binary_name: str) -> Optional[str]:
            return shutil.which(binary_name)

        resolve_workspace_root = None  # type: ignore
        resolve_active_profile_root = None  # type: ignore
        parse_yaml_frontmatter = None  # type: ignore
        normalize_slug = None  # type: ignore

try:
    from scripts.ui.shared import (
        PROJECT_ROOT,
        UIConfigManager,
        SafeStorageAdapter,
        SafeProcessAdapter,
        resolve_active_profile_root as _shared_resolve_active_profile_root,
        run_script_safe,
        list_active_applications,
        safe_read_text,
        safe_write_text,
        sanitize_slug,
        get_environment_telemetry,
        render_stage_token_chain,
    )
except ImportError:
    from ui.shared import (
        PROJECT_ROOT,
        UIConfigManager,
        SafeStorageAdapter,
        SafeProcessAdapter,
        resolve_active_profile_root as _shared_resolve_active_profile_root,
        run_script_safe,
        list_active_applications,
        safe_read_text,
        safe_write_text,
        sanitize_slug,
        get_environment_telemetry,
        render_stage_token_chain,
    )

if resolve_workspace_root is None:
    def resolve_workspace_root(fallback_root: Optional[Path] = None) -> Path:  # type: ignore
        return (fallback_root or PROJECT_ROOT).resolve()

if resolve_active_profile_root is None:
    resolve_active_profile_root = _shared_resolve_active_profile_root  # type: ignore


class CVCompilerTabController:
    """
    Controller for the Auto CV Compiler tab interface.
    Adheres to OOP principles, Streamlit key isolation (cv_ prefix),
    and defensive programming.
    """

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or resolve_workspace_root(_FALLBACK_ROOT)).resolve()
        self.active_root = resolve_active_profile_root(self.project_root)
        self.ui_config = UIConfigManager(self.project_root)
        self.storage = SafeStorageAdapter(self.project_root)
        self.process = SafeProcessAdapter(self.project_root)
        self.vault = CompliantSecretVault() if CompliantSecretVault is not None else None
        self.token_mgr = (
            StageTokenManager(vault=self.vault) if StageTokenManager is not None else None
        )
        self.gateway = (
            AIProviderGateway(
                vault=self.vault,
                token_mgr=self.token_mgr,
                workspace_dir=self.project_root,
            )
            if AIProviderGateway is not None
            else None
        )

    def extract_metadata(self, app_dir: Path) -> Dict[str, str]:
        """
        Extracts company, role, status, and slug from application folder context files.
        Falls back to folder name if context metadata is missing or templated.
        """
        context_file = app_dir / "context.md"
        if not context_file.exists():
            context_file = app_dir / "context.template.md"

        company = ""
        role = ""
        status = "draft"

        if context_file.exists():
            try:
                content = self.storage.read_text(context_file)
                if parse_yaml_frontmatter is not None:
                    meta, _ = parse_yaml_frontmatter(content)
                    raw_c = str(meta.get("company") or "").strip()
                    raw_r = str(meta.get("role") or "").strip()
                    raw_s = str(meta.get("status") or "").strip()
                    if raw_c and not raw_c.startswith("["):
                        company = raw_c
                    if raw_r and not raw_r.startswith("["):
                        role = raw_r
                    if raw_s:
                        status = raw_s
                else:
                    c_match = re.search(r"^company:\s*[\"']?([^\"'\n]+)[\"']?", content, re.MULTILINE)
                    r_match = re.search(r"^role:\s*[\"']?([^\"'\n]+)[\"']?", content, re.MULTILINE)
                    s_match = re.search(r"^status:\s*[\"']?([^\"'\n]+)[\"']?", content, re.MULTILINE)
                    if c_match and not c_match.group(1).strip().startswith("["):
                        company = c_match.group(1).strip()
                    if r_match and not r_match.group(1).strip().startswith("["):
                        role = r_match.group(1).strip()
                    if s_match:
                        status = s_match.group(1).strip()
            except Exception:
                pass

        # Fallback to deriving from slug/folder name if context was missing or placeholder
        if not company or not role:
            parts = app_dir.name.split("_")
            if len(parts) >= 2:
                company = company or parts[0].capitalize()
                role = role or " ".join(p.capitalize() for p in parts[1:])
            else:
                company = company or app_dir.name.capitalize()
                role = role or "Target Role"

        slug = sanitize_slug(f"{company}_{role}") or app_dir.name
        return {
            "company": company,
            "role": role,
            "status": status,
            "slug": slug,
        }

    def create_new_application(self, company: str, role: str) -> Tuple[bool, str, Optional[Path]]:
        """
        Scaffolds a new active application directory in metadata/applications/active/<slug>/.
        Writes initial context.md and jd.md via SafeStorageAdapter.
        """
        clean_company = company.strip()
        clean_role = role.strip()
        if not clean_company or not clean_role:
            return False, "Vui lòng nhập đầy đủ Tên công ty và Vị trí ứng tuyển.", None

        # Use ACID SQLite workflow if database is already initialized
        if CareerOSDatabase is not None:
            try:
                db = CareerOSDatabase(self.project_root)
                if db.is_initialized():
                    app_rec = db.create_application(clean_company, clean_role)
                    created_dir = (self.project_root / app_rec["rel_dir_path"]).resolve()
                    return True, f"Đã khởi tạo thành công hồ sơ ứng tuyển (SQL ACID): {app_rec['slug']}", created_dir
            except Exception as exc:
                return False, f"Không thể tạo hồ sơ qua SQLite: {exc}", None

        slug = sanitize_slug(f"{clean_company}_{clean_role}")
        app_dir = self.active_root / "metadata" / "applications" / "active" / slug
        if app_dir.exists():
            return True, f"Thư mục ứng tuyển '{slug}' đã tồn tại, tự động chuyển đến hồ sơ.", app_dir

        app_id_json = json.dumps(f"app_{slug}", ensure_ascii=False)
        company_json = json.dumps(clean_company, ensure_ascii=False)
        role_json = json.dumps(clean_role, ensure_ascii=False)

        context_content = f"""---
application_id: {app_id_json}
company: {company_json}
role: {role_json}
status: "draft"
ats_target_keywords: []
---

# APPLICATION CONTEXT: {clean_company} — {clean_role}

## 1. Role Overview
- **Company**: {clean_company}
- **Target Role**: {clean_role}
- **Application Status**: draft

## 2. JD Decoding (4-Part Analytical Matrix)
- **Part 1 (Hard Skills & Tech Stack)**: 
- **Part 2 (Domain & Functional Expertise)**: 
- **Part 3 (Soft Skills & Culture)**: 
- **Part 4 (Key Deliverables)**: 

## 3. Tailored CV Strategy & Payload Mapping
- Master CV Template: `cv/Harvard_Master_Resume.template.tex`
- Output Payload: `tailored_payload.json`
"""
        jd_content = f"# JOB DESCRIPTION: {clean_company} — {clean_role}\n\n(Dán nội dung Job Description chi tiết tại đây)\n"

        try:
            self.storage.write_text(app_dir / "context.md", context_content)
            self.storage.write_text(app_dir / "jd.md", jd_content)
            return True, f"Đã khởi tạo thành công hồ sơ ứng tuyển: {slug}", app_dir
        except Exception as e:
            return False, f"Không thể tạo hồ sơ: {str(e)}", None

    def run_tailor_step(self, jd_path: Path, company: str, role: str) -> Tuple[bool, str, str]:
        """
        Executes Step 1: one_click_tailor.py to decode JD and produce tailored_payload.json.
        Returns: (success: bool, stdout: str, stderr: str)
        """
        script_path = self.project_root / "scripts" / "one_click_tailor.py"
        args = [
            "--file", str(jd_path),
            "--company", company,
            "--role", role,
            "--skip-compile",
        ]
        return self.process.run_script(
            script_path,
            args=args,
            timeout=120,
            cwd=self.project_root,
            env_overrides={"CAREER_OS_HOME": str(self.project_root)},
        )

    def run_validate_step(self) -> Tuple[bool, str, str]:
        """
        Executes Step 2: validate_cv_rules.py to verify ATS keywords and CV rules.
        Returns: (success: bool, stdout: str, stderr: str)
        """
        script_path = self.project_root / "scripts" / "validate_cv_rules.py"
        return self.process.run_script(
            script_path,
            args=[],
            timeout=60,
            cwd=self.project_root,
            env_overrides={"CAREER_OS_HOME": str(self.project_root)},
        )

    def run_compile_step(self, app_dir: Path, slug: str) -> Tuple[bool, str, str, Optional[Path]]:
        """
        Executes Step 3: compile_cv.py to compile Harvard 1-Page PDF.
        Performs pre-flight LaTeX compiler verification and cleans stale/failed PDFs.
        Returns: (success: bool, stdout: str, stderr: str, pdf_path: Optional[Path])
        """
        output_stem = f"{slug}_Resume"
        expected_pdf = self.project_root / "dist" / "pdf" / f"{output_stem}.pdf"
        expected_pdf.unlink(missing_ok=True)

        def _set_compile_status(status_val: str) -> None:
            if st is not None:
                st.session_state[f"cv_compile_status_{slug}"] = status_val

        # Pre-flight LaTeX compiler check
        has_latex = (
            resolve_toolchain_binary("pdflatex") is not None
            or resolve_toolchain_binary("xelatex") is not None
        )
        if not has_latex:
            _set_compile_status("failed")
            msg = (
                "Trình biên dịch LaTeX (pdflatex hoặc xelatex) chưa được cài đặt trên hệ thống. "
                "Vui lòng cài đặt TeX Live / MiKTeX / BasicTeX cùng Poppler (xem hướng dẫn Strategy B ở sidebar) để biên dịch PDF."
            )
            return False, "", msg, None

        # Resolve payload path
        payload_path = app_dir / "tailored_payload.json"
        if not payload_path.exists():
            # Fallback to slug-based directory if app_dir differs
            alt_path = self.active_root / "metadata" / "applications" / "active" / slug / "tailored_payload.json"
            if alt_path.exists():
                payload_path = alt_path
            else:
                _set_compile_status("failed")
                msg = (
                    f"Không tìm thấy 'tailored_payload.json' tại {app_dir.name}/. "
                    "Vui lòng thực hiện Bước 1 (Tailor CV) trước để tạo payload dữ liệu."
                )
                return False, "", msg, None

        script_path = self.project_root / "scripts" / "compile_cv.py"
        args = [
            "--payload", str(payload_path),
            "--output-name", output_stem,
        ]
        ok, stdout, stderr = self.process.run_script(
            script_path,
            args=args,
            timeout=120,
            cwd=self.project_root,
            env_overrides={"CAREER_OS_HOME": str(self.project_root)},
        )

        if ok and expected_pdf.exists():
            _set_compile_status("ok")
            return True, stdout, stderr, expected_pdf

        expected_pdf.unlink(missing_ok=True)
        _set_compile_status("failed")
        err_msg = stderr or "Biên dịch LaTeX không tạo ra file PDF đầu ra hợp lệ."
        return False, stdout, err_msg, None

    def render_application_management(self) -> Optional[Path]:
        """
        Renders application selection or creation controls.
        Returns the currently active application Path, or None if no application is active.
        """
        if st is None:
            return None

        st.subheader("📁 Hồ sơ Ứng tuyển Mục tiêu")

        mode = st.radio(
            "Chọn chế độ làm việc:",
            ["Chọn hồ sơ có sẵn", "Tạo đợt ứng tuyển mới"],
            key="cv_mode_radio",
            horizontal=True,
        )

        active_apps = self.ui_config.list_active_applications()

        if mode == "Chọn hồ sơ có sẵn":
            if not active_apps:
                st.warning("Chưa có hồ sơ ứng tuyển nào trong metadata/applications/active/. Vui lòng tạo hồ sơ mới!")
                return None

            app_names = [p.name for p in active_apps]
            default_index = 0
            if "cv_selected_app" in st.session_state and st.session_state["cv_selected_app"] in app_names:
                default_index = app_names.index(st.session_state["cv_selected_app"])

            selected_name = st.selectbox(
                "Chọn thư mục ứng tuyển:",
                app_names,
                index=default_index,
                key="cv_app_select",
            )
            st.session_state["cv_selected_app"] = selected_name
            return next(p for p in active_apps if p.name == selected_name)

        else:
            col1, col2 = st.columns(2)
            new_company = col1.text_input(
                "Tên công ty (Company):",
                placeholder="e.g. Citadel, Point72, Vietcombank",
                key="cv_company_input",
            )
            new_role = col2.text_input(
                "Vị trí ứng tuyển (Target Role):",
                placeholder="e.g. Quantitative Risk Analyst",
                key="cv_role_input",
            )

            if st.button("➕ Khởi tạo hồ sơ ứng tuyển", key="cv_create_app_btn"):
                ok, msg, created_dir = self.create_new_application(new_company, new_role)
                if ok and created_dir:
                    st.success(msg)
                    st.session_state["cv_selected_app"] = created_dir.name
                    return created_dir
                else:
                    st.error(msg)

            if "cv_selected_app" in st.session_state:
                matched = [p for p in active_apps if p.name == st.session_state["cv_selected_app"]]
                if matched:
                    return matched[0]

            return active_apps[0] if active_apps else None

    def render_jd_management(self, app_dir: Path) -> str:
        """
        Renders Job Description editor and save functionality.
        Returns the current text in the JD editor.
        """
        if st is None:
            return ""

        st.subheader("📋 Quản lý Job Description (JD)")

        jd_file = app_dir / "jd.md"
        initial_content = ""
        if jd_file.exists():
            try:
                initial_content = self.storage.read_text(jd_file)
            except Exception:
                pass
        elif (app_dir / "context.template.md").exists():
            try:
                initial_content = self.storage.read_text(app_dir / "context.template.md")
            except Exception:
                pass

        jd_widget_key = f"cv_jd_text_{app_dir.name}"
        if jd_widget_key not in st.session_state:
            st.session_state[jd_widget_key] = initial_content

        jd_text = st.text_area(
            "Nội dung Job Description (JD dạng văn bản hoặc HTML thô):",
            height=200,
            key=jd_widget_key,
            help="Dán nội dung JD từ bài tuyển dụng. Hệ thống sẽ bóc tách từ khóa và cấu trúc 4 phần tự động.",
        )

        col_save, _ = st.columns([1, 3])
        if col_save.button("💾 Lưu nội dung JD", key="cv_save_jd_btn"):
            try:
                self.storage.write_text(jd_file, jd_text)
                st.success(f"✅ Đã lưu JD vào `{jd_file.name}` thành công!")
            except Exception as e:
                st.error(f"Lỗi khi lưu JD: {str(e)}")

        return jd_text

    def render_pipeline_controls(
        self,
        app_dir: Path,
        slug: str,
        company: str,
        role: str,
        jd_text: str,
    ) -> None:
        """
        Renders 3-step pipeline buttons and 1-Click execution workflow.
        """
        if st is None:
            return

        st.subheader("⚙️ Pipeline Biên dịch CV 3 Bước")

        telemetry = get_environment_telemetry(self.project_root)
        has_latex = (
            telemetry.get("has_pdflatex")
            or telemetry.get("has_xelatex")
            or resolve_toolchain_binary("pdflatex") is not None
            or resolve_toolchain_binary("xelatex") is not None
        )

        if not has_latex:
            st.warning(
                "⚠️ Chưa phát hiện trình biên dịch LaTeX (pdflatex/xelatex) trên máy. "
                "Bước 1 (Tailor) và Bước 2 (Validate) vẫn hoạt động bình thường, "
                "nhưng Bước 3 sẽ cần LaTeX để xuất file PDF."
            )
        else:
            active_compiler = "pdflatex" if telemetry.get("has_pdflatex") else "xelatex"
            st.info(f"✨ Trình biên dịch LaTeX khả dụng: `{active_compiler}`.")

        # Stage Token Chain visual status bar
        render_stage_token_chain(st, self.token_mgr)

        ai_mode = st.session_state.get("ai_mode", "Direct API (BYOK)")

        # Zero-API Prompt Bridge Workflow
        if ai_mode == "Zero-API Prompt Bridge":
            st.markdown("---")
            st.subheader("🌉 Zero-API Prompt Bridge (RFC 7519 Signed Payload)")
            st.caption(
                "Chế độ bảo mật tuyệt đối không gọi API từ máy trạm: "
                "Tạo Signed Payload S0 đã che giấu PII để dán vào Claude/ChatGPT/Gemini Web."
            )

            jd_file = app_dir / "jd.md"
            bridge_pkg_key = f"bridge_package_{app_dir.name}"
            stage_tokens_key = f"stage_tokens_{app_dir.name}"
            bridge_resp_cache_key = f"cv_bridge_resp_cache_{app_dir.name}"
            if st.session_state.get("cv_bridge_active_app") != app_dir.name:
                st.session_state["cv_bridge_active_app"] = app_dir.name
                st.session_state["cv_bridge_response_input"] = st.session_state.get(bridge_resp_cache_key, "")

            col_bridge_btn1, col_bridge_btn2 = st.columns(2)
            with col_bridge_btn1:
                if st.button("📋 1. Copy Signed Payload (Stage S0)", key="cv_bridge_gen_payload_btn", use_container_width=True):
                    if not jd_file.exists() or not self.storage.read_text(jd_file).strip():
                        if jd_text.strip():
                            self.storage.write_text(jd_file, jd_text)
                        else:
                            st.error("Vui lòng nhập và lưu Job Description (JD) trước khi tạo payload.")

                    if jd_file.exists() and self.gateway is not None:
                        cur_jd = self.storage.read_text(jd_file)
                        run_id = str(uuid.uuid4())
                        pkg = self.gateway.generate_bridge_package(run_id=run_id, job_description=cur_jd)
                        st.session_state[bridge_pkg_key] = pkg
                        st.session_state.setdefault(stage_tokens_key, {})["S0"] = pkg["stage_token"]
                        st.session_state.setdefault("stage_tokens", {})["S0"] = pkg["stage_token"]
                        jti_short = ""
                        if self.token_mgr is not None:
                            try:
                                s0_claims = self.token_mgr.verify_token(pkg["stage_token"], expected_stage="S0")
                                jti_short = s0_claims.get("jti", "")[:8]
                            except Exception:
                                pass
                        st.success(f"✅ Đã tạo Signed Payload S0 (Token jti: `{jti_short or 'valid'}`)")

            if bridge_pkg_key in st.session_state:
                pkg = st.session_state[bridge_pkg_key]
                with st.expander("📄 Nội dung Prompt đã ký (Copy để dán vào Web LLM)", expanded=True):
                    st.caption("Prompt đã được ẩn danh hóa PII (email, số điện thoại) theo chuẩn GDPR Zero-Retention.")
                    st.code(pkg["prompt"], language="text")

            st.markdown("#### 📥 2. Dán JSON Phản Hồi Từ LLM (Bridge Response Payload)")
            bridge_json_input = st.text_area(
                "Dán kết quả JSON nhận được từ Claude/ChatGPT/Gemini Web:",
                height=180,
                key="cv_bridge_response_input",
                placeholder='{\n  "tailored_bullets": [\n    {\n      "id": "b1",\n      "source_entity_id": "exp_sample_01",\n      "text": "...",\n      "keywords": []\n    }\n  ]\n}',
            )
            st.session_state[bridge_resp_cache_key] = bridge_json_input

            if st.button("🚀 3. Chạy tiếp S2 Audit & S3 Compile", key="cv_bridge_advance_btn", type="primary", use_container_width=True):
                tokens = st.session_state.get(stage_tokens_key) or st.session_state.get("stage_tokens", {})
                s0_token = tokens.get("S0")
                if not s0_token:
                    st.error("Chưa có StageToken S0 hợp lệ. Vui lòng bấm '1. Copy Signed Payload' trước!")
                elif not bridge_json_input.strip():
                    st.error("Vui lòng dán JSON phản hồi từ LLM vào ô trên.")
                elif self.gateway is not None and self.token_mgr is not None:
                    with st.status("Đang kiểm định Bridge Payload và xúc tiến Pipeline...", expanded=True) as bridge_status:
                        try:
                            # 1. Verify S0 and issue S1 for received LLM response
                            s0_claims = self.token_mgr.verify_token(s0_token, expected_stage="S0")
                            run_id = s0_claims.get("run_id", str(uuid.uuid4()))
                            s0_jti = s0_claims.get("jti")

                            s1_token = self.token_mgr.issue_token(
                                run_id=run_id,
                                stage="S1",
                                payload_bytes=bridge_json_input.strip().encode("utf-8"),
                                ai_mode="BRIDGE",
                                prev_jti=s0_jti,
                            )
                            tokens["S1"] = s1_token
                            s1_claims = self.token_mgr.verify_token(s1_token, expected_stage="S1")
                            s1_jti = s1_claims.get("jti")

                            # 2. Advance through S2 Audit
                            bridge_status.update(label="Đang kiểm định grounding chống hallucination (S2 Audit)...")
                            adv_res = self.gateway.verify_and_advance_bridge(
                                bridge_output_json=bridge_json_input.strip(),
                                stage_token=s1_token,
                            )
                            if not adv_res.get("success"):
                                bridge_status.update(label="S2 Audit thất bại!", state="error", expanded=True)
                                st.error(f"Kiểm định thất bại: {adv_res.get('errors')}")
                            else:
                                s2_token = self.token_mgr.issue_token(
                                    run_id=run_id,
                                    stage="S2",
                                    payload_bytes=b"audit_passed",
                                    ai_mode="BRIDGE",
                                    prev_jti=s1_jti,
                                )
                                tokens["S2"] = s2_token
                                s2_claims = self.token_mgr.verify_token(s2_token, expected_stage="S2")
                                s2_jti = s2_claims.get("jti")

                                # Save tailored payload safely to app_dir
                                self.storage.write_text(app_dir / "tailored_payload.json", bridge_json_input.strip())

                                # 3. Advance to S3 Compilation
                                bridge_status.update(label="S2 Audit thành công! Đang biên dịch Harvard 1-Page PDF (S3)...")
                                ok_comp, out_comp, err_comp, gen_pdf = self.run_compile_step(app_dir, slug)
                                if ok_comp and gen_pdf:
                                    s3_token = self.token_mgr.issue_token(
                                        run_id=run_id,
                                        stage="S3",
                                        payload_bytes=gen_pdf.name.encode("utf-8"),
                                        ai_mode="BRIDGE",
                                        prev_jti=s2_jti,
                                    )
                                    tokens["S3"] = s3_token
                                    st.session_state["stage_tokens"] = tokens

                                    bridge_status.update(label="🎉 Pipeline Bridge hoàn tất thành công!", state="complete", expanded=False)
                                    st.success(f"✨ Biên dịch thành công: `{gen_pdf.name}`")
                                else:
                                    bridge_status.update(label="Lỗi biên dịch PDF (S3 Compile Error)", state="error", expanded=True)
                                    st.error(f"Biên dịch PDF thất bại: {err_comp}")
                        except Exception as e:
                            bridge_status.update(label=f"Lỗi: {str(e)}", state="error", expanded=True)
                            st.error(f"Lỗi xử lý Bridge Payload: {str(e)}")
            st.markdown("---")

        # 1-Click Complete Pipeline Button
        run_complete = st.button(
            "🚀 Chạy toàn bộ Pipeline (1-Click Complete Pipeline)",
            key="cv_run_pipeline_btn",
            type="primary",
            use_container_width=True,
        )

        # Individual Step Action Buttons
        col_s1, col_s2, col_s3 = st.columns(3)
        run_s1 = col_s1.button("1️⃣ Bước 1: Tailor CV", key="cv_tailor_step_btn", use_container_width=True)
        run_s2 = col_s2.button("2️⃣ Bước 2: Validate Rules", key="cv_validate_step_btn", use_container_width=True)
        run_s3 = col_s3.button("3️⃣ Bước 3: Compile PDF", key="cv_compile_step_btn", use_container_width=True)

        jd_file = app_dir / "jd.md"

        # Complete Pipeline Execution
        if run_complete:
            with st.status("Đang thực thi pipeline biên dịch CV...", expanded=True) as status:
                # Pre-check JD file
                if not jd_file.exists() or not self.storage.read_text(jd_file).strip():
                    if jd_text.strip():
                        self.storage.write_text(jd_file, jd_text)
                    else:
                        status.update(label="Lỗi: Chưa có nội dung JD", state="error", expanded=True)
                        st.error("Vui lòng nhập và lưu Job Description (JD) trước khi chạy pipeline.")
                        return

                # Step 1: Tailor
                status.update(label="Bước 1/3: Đang tối ưu hóa CV theo JD (Tailor Engine)...")
                st.write("🔄 Đang chạy `scripts/one_click_tailor.py`...")
                run_id = str(uuid.uuid4())
                if self.token_mgr is not None:
                    s0_tok = self.token_mgr.issue_token(
                        run_id=run_id, stage="S0", payload_bytes=jd_text.encode("utf-8"), ai_mode=ai_mode
                    )
                    st.session_state.setdefault("stage_tokens", {})["S0"] = s0_tok

                ok1, out1, err1 = self.run_tailor_step(jd_file, company, role)
                with st.expander("Log Bước 1 (Tailor CV)", expanded=not ok1):
                    if out1:
                        st.code(out1, language="text")
                    if err1:
                        st.error(err1)
                if not ok1:
                    status.update(label="Bước 1 thất bại (Tailor CV Error)", state="error", expanded=True)
                    st.error("Quá trình Tailor CV gặp lỗi. Vui lòng kiểm tra log trên.")
                    return

                if self.token_mgr is not None:
                    payload_file = app_dir / "tailored_payload.json"
                    s1_tok = self.token_mgr.issue_token(
                        run_id=run_id,
                        stage="S1",
                        payload_bytes=payload_file.read_bytes() if payload_file.exists() else out1.encode("utf-8"),
                        ai_mode=ai_mode,
                    )
                    st.session_state.setdefault("stage_tokens", {})["S1"] = s1_tok

                # Step 2: Validate
                status.update(label="Bước 2/3: Đang kiểm định quy tắc ATS và CV Rules Sentinel...")
                st.write("🔄 Đang chạy `scripts/validate_cv_rules.py`...")
                ok2, out2, err2 = self.run_validate_step()
                with st.expander("Log Bước 2 (Validate Rules)", expanded=not ok2):
                    if out2:
                        st.code(out2, language="text")
                    if err2:
                        st.error(err2)
                if not ok2:
                    status.update(label="Bước 2 thất bại (CV Rules Validation Error)", state="error", expanded=True)
                    st.error("Kiểm định quy tắc CV thất bại. Vui lòng kiểm tra log trên.")
                    return

                if self.token_mgr is not None:
                    s2_tok = self.token_mgr.issue_token(
                        run_id=run_id,
                        stage="S2",
                        payload_bytes=out2.encode("utf-8") if out2 else b"rules_valid",
                        ai_mode=ai_mode,
                    )
                    st.session_state.setdefault("stage_tokens", {})["S2"] = s2_tok

                # Step 3: Compile PDF
                status.update(label="Bước 3/3: Đang biên dịch Harvard 1-Page PDF bằng LaTeX...")
                st.write("🔄 Đang chạy `scripts/compile_cv.py`...")
                ok3, out3, err3, generated_pdf = self.run_compile_step(app_dir, slug)
                with st.expander("Log Bước 3 (Compile PDF)", expanded=not ok3):
                    if out3:
                        st.code(out3, language="text")
                    if err3:
                        st.error(err3)
                if not ok3 or not generated_pdf:
                    status.update(label="Bước 3 thất bại (PDF Compilation Error)", state="error", expanded=True)
                    st.error(f"Biên dịch PDF thất bại: {err3}")
                    return

                if self.token_mgr is not None and generated_pdf:
                    s3_tok = self.token_mgr.issue_token(
                        run_id=run_id,
                        stage="S3",
                        payload_bytes=generated_pdf.name.encode("utf-8"),
                        ai_mode=ai_mode,
                    )
                    st.session_state.setdefault("stage_tokens", {})["S3"] = s3_tok

                status.update(
                    label="🎉 Pipeline biên dịch CV hoàn tất thành công! (Chuẩn Harvard 1-Trang)",
                    state="complete",
                    expanded=False,
                )
                st.success(f"✨ Biên dịch thành công: `{generated_pdf.name}`")

        # Individual Step 1: Tailor
        elif run_s1:
            if not jd_file.exists() or not self.storage.read_text(jd_file).strip():
                if jd_text.strip():
                    self.storage.write_text(jd_file, jd_text)
                else:
                    st.error("Vui lòng nhập và lưu Job Description (JD) trước khi chạy.")
                    return

            st.write("🔄 Đang chạy Bước 1: Tailor CV...")
            ok, out, err = self.run_tailor_step(jd_file, company, role)
            if ok:
                st.success("✅ Bước 1 (Tailor CV) hoàn tất thành công! Đã tạo tailored_payload.json.")
                if self.token_mgr is not None:
                    run_id = str(uuid.uuid4())
                    s0_tok = self.token_mgr.issue_token(
                        run_id=run_id, stage="S0", payload_bytes=jd_text.encode("utf-8"), ai_mode=ai_mode
                    )
                    payload_file = app_dir / "tailored_payload.json"
                    s1_tok = self.token_mgr.issue_token(
                        run_id=run_id,
                        stage="S1",
                        payload_bytes=payload_file.read_bytes() if payload_file.exists() else out.encode("utf-8"),
                        ai_mode=ai_mode,
                    )
                    st.session_state.setdefault("stage_tokens", {})["S0"] = s0_tok
                    st.session_state["stage_tokens"]["S1"] = s1_tok
            else:
                st.error("❌ Bước 1 (Tailor CV) thất bại.")
            with st.expander("Xem log chi tiết Bước 1", expanded=True):
                if out:
                    st.code(out, language="text")
                if err:
                    st.error(err)

        # Individual Step 2: Validate
        elif run_s2:
            st.write("🔄 Đang chạy Bước 2: Validate Rules...")
            ok, out, err = self.run_validate_step()
            if ok:
                st.success("✅ Bước 2 (Validate Rules) hoàn tất thành công! Mọi quy tắc CV & ATS đều hợp lệ.")
                if self.token_mgr is not None:
                    run_id = str(uuid.uuid4())
                    s2_tok = self.token_mgr.issue_token(
                        run_id=run_id, stage="S2", payload_bytes=out.encode("utf-8") if out else b"rules_valid", ai_mode=ai_mode
                    )
                    st.session_state.setdefault("stage_tokens", {})["S2"] = s2_tok
            else:
                st.error("❌ Bước 2 (Validate Rules) thất bại.")
            with st.expander("Xem log chi tiết Bước 2", expanded=True):
                if out:
                    st.code(out, language="text")
                if err:
                    st.error(err)

        # Individual Step 3: Compile
        elif run_s3:
            st.write("🔄 Đang chạy Bước 3: Compile PDF...")
            ok, out, err, generated_pdf = self.run_compile_step(app_dir, slug)
            if ok and generated_pdf:
                st.success(f"✅ Bước 3 (Compile PDF) hoàn tất thành công! Đã tạo `{generated_pdf.name}`.")
                if self.token_mgr is not None:
                    run_id = str(uuid.uuid4())
                    s3_tok = self.token_mgr.issue_token(
                        run_id=run_id, stage="S3", payload_bytes=generated_pdf.name.encode("utf-8"), ai_mode=ai_mode
                    )
                    st.session_state.setdefault("stage_tokens", {})["S3"] = s3_tok
            else:
                st.error("❌ Bước 3 (Compile PDF) thất bại.")
            with st.expander("Xem log chi tiết Bước 3", expanded=True):
                if out:
                    st.code(out, language="text")
                if err:
                    st.error(err)

    def render_pdf_delivery(self, slug: str) -> None:
        """
        Renders download button and artifact metadata for the compiled single-page PDF.
        Refuses delivery and unlinks invalid/stale/multi-page artifacts.
        """
        if st is None:
            return

        output_name = f"{slug}_Resume.pdf"
        pdf_path = self.project_root / "dist" / "pdf" / output_name

        if st.session_state.get(f"cv_compile_status_{slug}") == "failed":
            pdf_path.unlink(missing_ok=True)
            st.error("❌ Biên dịch PDF lần gần nhất thất bại. Không thể cung cấp tệp tải xuống.")
            return

        if pdf_path.exists():
            try:
                pdf_bytes = pdf_path.read_bytes()
                if not pdf_bytes or not pdf_bytes.startswith(b"%PDF-"):
                    pdf_path.unlink(missing_ok=True)
                    st.error("❌ Tệp PDF không hợp lệ hoặc bị hỏng (%PDF- header missing). Đã xóa tệp lỗi.")
                    return

                pdfinfo_bin = resolve_toolchain_binary("pdfinfo")
                if pdfinfo_bin:
                    res = subprocess.run(
                        [pdfinfo_bin, str(pdf_path)],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        stdin=subprocess.DEVNULL,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=30,
                    )
                    pages = -1
                    for line in res.stdout.splitlines():
                        if line.startswith("Pages:"):
                            try:
                                pages = int(line.split(":", 1)[1].strip())
                            except ValueError:
                                pages = -1
                            break
                    if res.returncode != 0 or pages != 1:
                        pdf_path.unlink(missing_ok=True)
                        st.error(
                            f"❌ Tệp PDF vi phạm chuẩn Harvard 1 Trang (Pages={pages}). "
                            "Đã hủy tệp PDF vượt trang để tránh nộp nhầm."
                        )
                        return

                st.markdown("---")
                st.subheader("📄 Tải xuống CV đã biên dịch (Harvard 1-Page PDF)")
                size_kb = len(pdf_bytes) // 1024
                rel_path = pdf_path.relative_to(self.project_root)

                st.success(f"✨ Tệp PDF sẵn sàng: `{rel_path}` ({size_kb} KB — Chuẩn Harvard 1 Trang)")
                st.download_button(
                    label=f"⬇️ Tải xuống {output_name} ({size_kb} KB)",
                    data=pdf_bytes,
                    file_name=output_name,
                    mime="application/pdf",
                    key="cv_download_pdf_btn",
                    use_container_width=True,
                )
            except Exception as e:
                st.error(f"Không thể đọc file PDF: {str(e)}")

    def render_lifecycle_management(self, app_dir: Path) -> None:
        """Renders ACID application status transition and archived dossier restore controls."""
        if st is None or CareerOSDatabase is None:
            return

        statuses = [
            "draft",
            "tailored",
            "validated",
            "compiled",
            "applied",
            "interviewing",
            "offered",
            "rejected",
            "archived",
        ]
        with st.expander("🔄 Quản lý Vòng đời & Chuyển Hồ sơ Ứng tuyển (SQL ACID Lifecycle)", expanded=False):
            target_status = st.selectbox(
                "Chuyển trạng thái hồ sơ hiện tại:",
                options=statuses,
                key="cv_lifecycle_status_select",
            )
            if st.button("⚡ Cập nhật / Chuyển Trạng Thái Hồ Sơ", key="cv_lifecycle_apply_btn"):
                try:
                    db = CareerOSDatabase(self.project_root)
                    db.initialize()
                    db.sync_filesystem_applications()
                    res = db.transition_application(app_dir.name, target_status)
                    st.success(
                        f"✅ Đã chuyển `{res['slug']}` sang `{res['status']}` (zone: `{res['storage_zone']}`)."
                    )
                except Exception as exc:
                    st.error(f"❌ Chuyển trạng thái thất bại: {exc}")

            archived_dir = self.active_root / "metadata" / "applications" / "archived"
            archived_apps = (
                sorted([p.name for p in archived_dir.iterdir() if p.is_dir() and not p.name.startswith(".")])
                if archived_dir.exists()
                else []
            )
            if archived_apps:
                restore_slug = st.selectbox(
                    "Hồ sơ đã lưu trữ (archived):",
                    options=archived_apps,
                    key="cv_lifecycle_restore_select",
                )
                if st.button("♻️ Khôi phục về Active", key="cv_lifecycle_restore_btn"):
                    try:
                        db = CareerOSDatabase(self.project_root)
                        db.initialize()
                        db.sync_filesystem_applications()
                        res = db.transition_application(restore_slug, "draft")
                        st.success(f"✅ Đã khôi phục `{res['slug']}` về `active/`.")
                    except Exception as exc:
                        st.error(f"❌ Khôi phục thất bại: {exc}")

    def render_campaign_analytics_panel(self, app_dir: Path, slug: str, company: str, role: str) -> None:
        """
        Renders read-only-safe 'theme cho xóm' Campaign Analytics & Longitudinal Profile Revision panel.
        All widget keys are strictly prefixed with 'cv_xom_' for tab isolation.
        """
        if st is None or CareerOSDatabase is None:
            return

        with st.expander("📊 Campaign Analytics & Theo dõi Multi-JD (Theme Xóm Engine)", expanded=False):
            db = CareerOSDatabase(self.project_root)
            if db.is_initialized():
                try:
                    from scripts.core.campaign_tracker import CampaignTrackerEngine
                except ImportError:
                    from core.campaign_tracker import CampaignTrackerEngine

                tracker = CampaignTrackerEngine(workspace_dir=self.project_root, db=db)
                if tracker.is_ready():
                    cockpit = tracker.get_weekly_tracking_cockpit()
                    funnel = tracker.get_funnel_and_bottleneck_diagnostics()
                    c1, c2, c3, c4 = st.columns(4)
                    c1.metric("SSOT Revision", f"v{cockpit['latest_profile_revision']}")
                    c2.metric("Open JDs / Stale CV", f"{cockpit['open_applications']} / {cockpit['stale_cv_count']}")
                    c3.metric("HR ≥7d / Ghosted ≥14d", f"{cockpit['hr_followup_7d_count']} / {cockpit['hr_ghosted_14d_count']}")
                    bn = funnel["diagnostics"].get("main_bottleneck_stage") or {}
                    c4.metric("Bottleneck Drop-off", f"{bn.get('drop_off_pct', 0.0)}%")
                else:
                    st.info("Chưa có dữ liệu Campaign Tracker. Nhấn lưu bên dưới để khởi tạo hồ sơ theo dõi.")
            else:
                st.caption("Chế độ chỉ đọc: CSDL SQLite chưa được khởi tạo (sẽ chỉ tạo khi bạn nhấn lưu).")

            col_a, col_b, col_c = st.columns(3)
            c_status = col_a.selectbox(
                "Trạng thái chiến dịch:",
                options=[
                    "preparing_cv",
                    "cv_submitted",
                    "waiting_response",
                    "interviewing",
                    "offer_received",
                    "negotiating",
                    "rejected",
                    "ghosted",
                    "withdrawn",
                    "closed_expired",
                    "offer_accepted",
                    "offer_declined",
                ],
                key=f"cv_xom_status_select_{app_dir.name}",
            )
            level_options = list(_CANONICAL_LEVEL_GROUPS)
            try:
                try:
                    from scripts.core.campaign_tracker import CampaignConfigManager
                except ImportError:
                    from core.campaign_tracker import CampaignConfigManager
                loaded_levels = CampaignConfigManager(self.project_root).vocab.get("level_groups")
                if isinstance(loaded_levels, list) and loaded_levels:
                    level_options = list(loaded_levels)
            except Exception:
                pass
            c_level = col_b.selectbox(
                "Cấp bậc:",
                options=level_options,
                key=f"cv_xom_level_select_{app_dir.name}",
            )
            c_mode = col_c.selectbox(
                "Hình thức:",
                options=["hybrid", "onsite", "remote"],
                key=f"cv_xom_mode_select_{app_dir.name}",
            )

            col_d, col_e = st.columns(2)
            c_domain = col_d.selectbox(
                "Ngành / Domain:",
                options=[
                    "Fintech",
                    "Banking & Finance",
                    "E-commerce",
                    "Software & IT Services",
                    "Mobility & SuperApp",
                    "SaaS & Enterprise",
                    "Gaming & Digital Media",
                    "Retail & FMCG",
                    "Other",
                ],
                key=f"cv_xom_domain_select_{app_dir.name}",
            )
            c_source = col_e.selectbox(
                "Nguồn JD:",
                options=[
                    "linkedin",
                    "topcv",
                    "vietnamworks",
                    "itviec",
                    "careerbuilder",
                    "company_website",
                    "referral",
                    "headhunter",
                    "other",
                ],
                key=f"cv_xom_source_select_{app_dir.name}",
            )

            col_i, col_m = st.columns(2)
            c_interest = col_i.slider("Mức độ hứng thú (1-5):", 1, 5, 4, key=f"cv_xom_interest_slider_{app_dir.name}")
            c_match = col_m.slider("Độ khớp JD (1-5):", 1, 5, 4, key=f"cv_xom_match_slider_{app_dir.name}")

            col_n1, col_n2 = st.columns(2)
            c_action = col_n1.text_input("Hành động tiếp theo:", value="", key=f"cv_xom_action_input_{app_dir.name}")
            c_due = col_n2.text_input("Hạn chót (YYYY-MM-DD):", value="", key=f"cv_xom_due_input_{app_dir.name}")

            b1, b2 = st.columns(2)
            if b1.button("💾 Lưu Campaign Tracker", key="cv_xom_save_btn"):
                try:
                    try:
                        from scripts.core.campaign_tracker import CampaignTrackerEngine
                    except ImportError:
                        from core.campaign_tracker import CampaignTrackerEngine

                    tracker = CampaignTrackerEngine(workspace_dir=self.project_root)
                    res = tracker.upsert_application_tracker(
                        company=company,
                        role_title=role,
                        campaign_status=c_status,
                        level_group=c_level,
                        work_mode=c_mode,
                        domain=c_domain,
                        application_source=c_source,
                        interest_level=c_interest,
                        jd_match_score=c_match,
                        next_action=c_action,
                        action_due_date=c_due,
                    )
                    st.success(f"✅ Đã lưu `{res['app_code']}` (`{res['campaign_status']}`).")
                except Exception as exc:
                    st.error(f"❌ Không thể lưu tracker: {exc}")

            if b2.button("📌 Snapshot Nâng cấp Hồ sơ (Rev+1)", key="cv_xom_record_upgrade_btn"):
                try:
                    try:
                        from scripts.core.campaign_tracker import CampaignTrackerEngine
                    except ImportError:
                        from core.campaign_tracker import CampaignTrackerEngine

                    tracker = CampaignTrackerEngine(workspace_dir=self.project_root)
                    rev = tracker.record_profile_upgrade(upgrade_note="Manual UI snapshot")
                    st.success(
                        f"✅ SSOT Profile Revision: v{rev['revision_num']} "
                        f"(new={rev['created_new']}, docs={rev['total_docs_count']})."
                    )
                except Exception as exc:
                    st.error(f"❌ Không thể snapshot hồ sơ: {exc}")

    def render(self) -> None:
        """Main rendering routine for the Auto CV Compiler tab."""
        if st is None:
            return

        st.header("🎯 Auto CV Compiler & 1-Page LaTeX Engine")
        st.caption("Tối ưu hóa nội dung CV theo Job Description (JD), kiểm định quy tắc ATS và biên dịch Harvard 1-Page PDF.")

        # 1. Application Directory Selection / Creation
        app_dir = self.render_application_management()
        if not app_dir:
            return

        meta = self.extract_metadata(app_dir)

        # Allow user to inspect or adjust active company and role (scoped per application directory)
        col_c, col_r = st.columns(2)
        company = col_c.text_input("Tên công ty mục tiêu:", value=meta["company"], key=f"cv_active_company_{app_dir.name}")
        role = col_r.text_input("Vị trí mục tiêu:", value=meta["role"], key=f"cv_active_role_{app_dir.name}")
        slug = sanitize_slug(f"{company}_{role}") or meta["slug"]

        # 2. JD Management
        jd_text = self.render_jd_management(app_dir)

        # 3. 3-Step Pipeline Controls
        self.render_pipeline_controls(app_dir, slug, company, role, jd_text)

        # 4. Lifecycle Transition & Archival Controls
        self.render_lifecycle_management(app_dir)

        # 5. 'theme cho xóm' Multi-JD Campaign Analytics & Longitudinal Profile Revision Panel
        self.render_campaign_analytics_panel(app_dir, slug, company, role)

        # 6. PDF Delivery & Download
        self.render_pdf_delivery(slug)


def render_cv_compiler_tab() -> None:
    """Convenience functional interface exporting tab rendering."""
    if st is None:
        raise RuntimeError("Streamlit package is not installed. Please install streamlit to render UI.")
    controller = CVCompilerTabController()
    controller.render()
