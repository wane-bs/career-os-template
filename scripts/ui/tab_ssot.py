#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Single Source of Truth (SSOT) Manager Tab (Career OS Architecture v2.1).
Provides End-User-Centric UI capabilities for:
- In-Form AI Auto-Fill: Scans natural language declarations to automatically
  populate structured form fields.
- Visual Form Editors for Core Profile, Experiences, Projects, and Credentials.
- Automated Bidirectional Synchronization (Form <-> SSOT Markdown).
- Snapshot Auto-Backup and 1-Click Rollback.
- Advanced Raw Markdown Editor for expert inspection.
"""

import sys
import uuid
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

try:
    import streamlit as st
except ImportError:
    st = None  # type: ignore

try:
    from scripts.core.stage_token import StageTokenManager
    from scripts.core.secret_vault import CompliantSecretVault
    from scripts.core.backup_manager import WorkspaceBackupManager
    from scripts.core.ssot_normalizer import SSOTNormalizer
    from scripts.core.database import CareerOSDatabase
except ImportError:
    try:
        from core.stage_token import StageTokenManager
        from core.secret_vault import CompliantSecretVault
        from core.backup_manager import WorkspaceBackupManager
        from core.ssot_normalizer import SSOTNormalizer
        from core.database import CareerOSDatabase
    except ImportError:
        StageTokenManager = None  # type: ignore
        CompliantSecretVault = None  # type: ignore
        WorkspaceBackupManager = None  # type: ignore
        SSOTNormalizer = None  # type: ignore
        CareerOSDatabase = None  # type: ignore

try:
    from scripts.ui.shared import (
        PROJECT_ROOT,
        run_script_safe,
        safe_read_text,
        safe_write_text,
        get_environment_telemetry,
        render_stage_token_chain,
    )
except ImportError:
    from ui.shared import (
        PROJECT_ROOT,
        run_script_safe,
        safe_read_text,
        safe_write_text,
        get_environment_telemetry,
        render_stage_token_chain,
    )


class SSOTFileManager:
    """Manages file browsing, scanning, and safe I/O for SSOT metadata files."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or PROJECT_ROOT).resolve()
        self.backup_mgr = (
            WorkspaceBackupManager(self.project_root)
            if WorkspaceBackupManager is not None
            else None
        )

    def get_categories(self) -> Dict[str, Path]:
        """Returns map of category display names to their directory paths relative to project root."""
        return {
            "Tất cả danh mục (All SSOT Files)": Path("metadata"),
            "Core Profile (metadata/core)": Path("metadata/core"),
            "Experiences (metadata/portfolio/experiences)": Path("metadata/portfolio/experiences"),
            "Projects (metadata/portfolio/projects)": Path("metadata/portfolio/projects"),
            "Credentials (metadata/portfolio/credentials)": Path("metadata/portfolio/credentials"),
        }

    def list_markdown_files(self, category_name: Optional[str] = None) -> List[Path]:
        """Scans and returns all Markdown files for the given category."""
        categories = self.get_categories()
        target_subpath = categories.get(category_name, Path("metadata")) if category_name else Path("metadata")

        target_dir = self.project_root / target_subpath
        if not target_dir.exists():
            return []

        results: List[Path] = []
        if target_subpath == Path("metadata"):
            scan_dirs = [
                self.project_root / "metadata" / "core",
                self.project_root / "metadata" / "portfolio",
            ]
            for s_dir in scan_dirs:
                if s_dir.exists():
                    for p in s_dir.rglob("*.md"):
                        if p.is_file():
                            results.append(p.relative_to(self.project_root))
        else:
            for p in target_dir.rglob("*.md"):
                if p.is_file():
                    results.append(p.relative_to(self.project_root))

        return sorted(results, key=lambda x: str(x))

    def read_content(self, rel_path: Path) -> str:
        """Reads file content safely using safe_read_text."""
        return safe_read_text(rel_path)

    def write_content(self, rel_path: Path, content: str, reason: str = "manual_edit") -> bool:
        """Writes file content safely using safe_write_text after creating snapshot."""
        if self.backup_mgr is not None:
            try:
                self.backup_mgr.create_snapshot(reason=reason)
            except Exception:
                pass
        return safe_write_text(rel_path, content)


class SSOTValidationController:
    """Manages SSOT integrity audits and sentinel execution."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or PROJECT_ROOT).resolve()

    def run_validation(self) -> Tuple[bool, str, str]:
        """Executes scripts/validate_ssot.py via safe process runner."""
        script_path = Path("scripts/validate_ssot.py")
        return run_script_safe(script_path, cwd=self.project_root)


class SSOTTabController:
    """Master UI Controller coordinating End-User Visual Forms, AI Auto-Fill, and Sentinel Audits."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or PROJECT_ROOT).resolve()
        self.file_manager = SSOTFileManager(self.project_root)
        self.validator = SSOTValidationController(self.project_root)
        self.token_mgr = StageTokenManager() if StageTokenManager is not None else None
        self.vault = CompliantSecretVault() if CompliantSecretVault is not None else None
        self.backup_mgr = (
            WorkspaceBackupManager(self.project_root)
            if WorkspaceBackupManager is not None
            else None
        )

    def _render_header(self) -> None:
        """Renders header banner and operational guidelines."""
        st.header("🗃️ Single Source of Truth (SSOT) Manager")
        st.caption(
            "Trung tâm quản lý lý lịch gốc (Ground Truth). Cập nhật thông tin nhanh chóng qua **Form trực quan** "
            "với **Trợ lý AI tự động quét & điền form từ ngôn ngữ tự nhiên**."
        )

    def _render_validation_section(self) -> None:
        """Renders SSOT validation trigger, metrics, stage token chain, and expandable log."""
        st.subheader("🛡️ Kiểm Định Toàn Vẹn SSOT (Sentinel Audit)")
        render_stage_token_chain(st, self.token_mgr)

        btn_col, _ = st.columns([1, 3])
        with btn_col:
            trigger_val = st.button("🔍 Validate SSOT", key="ssot_validate_btn", type="primary")

        if trigger_val:
            with st.spinner("Đang thực thi kiểm định SSOT Sentinel..."):
                success, stdout, stderr = self.validator.run_validation()
                st.session_state["ssot_validation_result"] = {
                    "success": success,
                    "stdout": stdout,
                    "stderr": stderr,
                }
                if success and self.token_mgr is not None:
                    s0_token = self.token_mgr.issue_token(
                        run_id=str(uuid.uuid4()),
                        stage="S0",
                        payload_bytes=stdout.encode("utf-8") if stdout else b"ssot_valid",
                        ai_mode=st.session_state.get("ai_mode", "Direct API (BYOK)"),
                    )
                    st.session_state.setdefault("stage_tokens", {})["S0"] = s0_token

        if "ssot_validation_result" in st.session_state:
            res = st.session_state["ssot_validation_result"]
            success = res["success"]
            stdout = res["stdout"]
            stderr = res["stderr"]

            m_col1, m_col2 = st.columns(2)
            with m_col1:
                st.metric(
                    label="Kết quả Kiểm định",
                    value="PASSED" if success else "FAILED",
                    delta="Đạt chuẩn Groundedness" if success else "Phát hiện vi phạm",
                    delta_color="normal" if success else "inverse",
                )
            with m_col2:
                st.metric(
                    label="Mã thoát (Exit Code)",
                    value="0" if success else "1",
                )

            if success:
                st.success("✅ Toàn bộ dữ liệu SSOT đã vượt qua kiểm định thành công! Không có rò rỉ dữ liệu hoặc hallucination.")
            else:
                st.error("❌ Phát hiện lỗi trong kiểm định SSOT Sentinel. Vui lòng kiểm tra chi tiết bên dưới.")

            with st.expander("Chi tiết kiểm định SSOT Sentinel", expanded=not success):
                log_text = stdout
                if stderr:
                    log_text = f"{stdout}\n\n[STDERR]:\n{stderr}"
                st.code(log_text.strip() or "Không có log đầu ra.", language="text")

    # -------------------------------------------------------------------------
    # TAB 1: CORE PROFILE & GROUND TRUTH FORM
    # -------------------------------------------------------------------------

    def _render_core_profile_tab(self) -> None:
        st.subheader("👤 Hồ Sơ Cá Nhân & Định Danh Tối Cao (Core Profile)")
        st.caption(
            "Cập nhật thông tin nhận diện cốt lõi (Họ tên, Email, Số điện thoại, GPA, Vị trí mục tiêu). "
            "Dữ liệu được tự động đồng bộ đồng thời vào `profile.md` và `GROUND_TRUTH.md`."
        )

        # 1. In-Form AI Auto-Fill Scanner
        with st.container(border=True):
            st.markdown("##### 🎙️ Trợ Lý AI: Quét & Tự Động Điền Form")
            st.caption("Dán văn bản tự giới thiệu, bio hoặc lời khai báo bằng ngôn ngữ tự nhiên. AI sẽ quét và tự động điền vào các ô form bên dưới:")
            ai_bio_input = st.text_area(
                "Lời khai báo tự do:",
                placeholder="Ví dụ: Tôi là Ứng Viên A, tốt nghiệp loại giỏi Đại Học Bách Khoa GPA 3.6/4.0, mục tiêu vị trí Kỹ Sư Phần Mềm, email candidate@example.com, sđt (+84) 900-000-000, có chứng chỉ Chuyên Viên Đám Mây...",
                key="ssot_profile_ai_input",
                height=90,
            )
            col_scan_btn, col_scan_mode = st.columns([1, 2])
            with col_scan_btn:
                scan_clicked = st.button("⚡ Quét & Điền Form", key="ssot_profile_scan_btn", type="primary")

            if scan_clicked and ai_bio_input.strip():
                with st.spinner("AI đang quét và trích xuất thực thể..."):
                    api_key = self.vault.get_secret("GEMINI_API_KEY") if self.vault else None
                    current_fields = st.session_state.get("ssot_form_profile_data", {})
                    if SSOTNormalizer:
                        updated_fields = SSOTNormalizer.scan_and_autofill_profile(
                            raw_text=ai_bio_input,
                            current_data=current_fields,
                            api_key=api_key,
                        )
                        st.session_state["ssot_form_profile_data"] = updated_fields
                        st.success("✅ Đã trích xuất và điền tự động vào Form thành công! Hãy xem và chỉnh sửa bên dưới.")
                    else:
                        st.error("Lỗi: Không tìm thấy module SSOTNormalizer.")

        # 2. Initialize or load current data from disk if not yet in session
        if "ssot_form_profile_data" not in st.session_state:
            # Read from existing GROUND_TRUTH.md or GROUND_TRUTH.template.md
            gt_path = self.project_root / "metadata" / "core" / "GROUND_TRUTH.md"
            if not gt_path.exists():
                gt_path = self.project_root / "metadata" / "core" / "GROUND_TRUTH.template.md"

            content = gt_path.read_text(encoding="utf-8") if gt_path.exists() else ""
            parsed = SSOTNormalizer.parse_ground_truth(content) if SSOTNormalizer else {}
            st.session_state["ssot_form_profile_data"] = parsed

        data = st.session_state["ssot_form_profile_data"]

        # 3. Visual Form Fields (2 columns)
        st.markdown("##### 📝 Thông Tin Hồ Sơ (Visual Form Fields)")
        c1, c2 = st.columns(2)
        with c1:
            name_val = st.text_input("Họ và tên đầy đủ:", value=data.get("full_name", ""), key="ssot_input_name")
            email_val = st.text_input("Địa chỉ Email liên hệ:", value=data.get("email", ""), key="ssot_input_email")
            phone_val = st.text_input("Số điện thoại:", value=data.get("phone", ""), key="ssot_input_phone")
            loc_val = st.text_input("Địa điểm (Thành phố, Quốc gia):", value=data.get("location", ""), key="ssot_input_location")

        with c2:
            deg_val = st.text_input("Học vị / Tình trạng tốt nghiệp:", value=data.get("degree_status", "Final-Year Student"), key="ssot_input_degree")
            uni_val = st.text_input("Trường Đại học:", value=data.get("university", ""), key="ssot_input_uni")
            gpa_val = st.text_input("Điểm tích lũy GPA:", value=data.get("gpa", ""), key="ssot_input_gpa")
            role_val = st.text_input("Vị trí nghề nghiệp mục tiêu:", value=data.get("target_role", ""), key="ssot_input_role")

        certs_list = data.get("certifications", [])
        certs_str = "\n".join(certs_list) if isinstance(certs_list, list) else str(certs_list)
        certs_val = st.text_area(
            "Danh sách chứng chỉ đã xác nhận (Mỗi dòng một chứng chỉ):",
            value=certs_str,
            key="ssot_input_certs",
            height=100,
        )

        # 4. Save and Preview Actions
        btn_save_profile, btn_reset_profile, _ = st.columns([1, 1, 2])
        with btn_save_profile:
            if st.button("💾 Lưu Hồ Sơ SSOT", key="ssot_profile_save_btn", type="primary"):
                updated_profile_data = {
                    "full_name": name_val.strip(),
                    "email": email_val.strip(),
                    "phone": phone_val.strip(),
                    "location": loc_val.strip(),
                    "degree_status": deg_val.strip(),
                    "university": uni_val.strip(),
                    "gpa": gpa_val.strip(),
                    "target_role": role_val.strip(),
                    "certifications": [c.strip() for c in certs_val.splitlines() if c.strip()],
                }
                st.session_state["ssot_form_profile_data"] = updated_profile_data

                if SSOTNormalizer:
                    gt_md = SSOTNormalizer.serialize_ground_truth(updated_profile_data)
                    prof_md = SSOTNormalizer.serialize_profile(updated_profile_data)

                    # Determine target file paths
                    gt_rel = Path("metadata/core/GROUND_TRUTH.md")
                    prof_rel = Path("metadata/core/profile.md")
                    if not (self.project_root / gt_rel).exists() and (self.project_root / "metadata/core/GROUND_TRUTH.template.md").exists():
                        gt_rel = Path("metadata/core/GROUND_TRUTH.template.md")
                    if not (self.project_root / prof_rel).exists() and (self.project_root / "metadata/core/profile.template.md").exists():
                        prof_rel = Path("metadata/core/profile.template.md")

                    try:
                        self.file_manager.write_content(gt_rel, gt_md, reason="profile_update")
                        self.file_manager.write_content(prof_rel, prof_md, reason="profile_update")
                        st.success(f"✅ Đã lưu hồ sơ thành công vào `{gt_rel}` và `{prof_rel}`!")
                        # Trigger validation
                        success, stdout, stderr = self.validator.run_validation()
                        st.session_state["ssot_validation_result"] = {"success": success, "stdout": stdout, "stderr": stderr}
                    except Exception as err:
                        st.error(f"❌ Lỗi khi lưu hồ sơ: {err}")

        with btn_reset_profile:
            if st.button("🔄 Tải lại dữ liệu gốc", key="ssot_profile_reset_btn"):
                st.session_state.pop("ssot_form_profile_data", None)
                if hasattr(st, "rerun"):
                    st.rerun()

        # Advanced Preview Expander
        with st.expander("🔍 Xem trước mã Markdown SSOT được tạo tự động"):
            current_form = {
                "full_name": name_val,
                "email": email_val,
                "phone": phone_val,
                "location": loc_val,
                "degree_status": deg_val,
                "university": uni_val,
                "gpa": gpa_val,
                "target_role": role_val,
                "certifications": [c.strip() for c in certs_val.splitlines() if c.strip()],
            }
            if SSOTNormalizer:
                st.markdown("**`GROUND_TRUTH.md` Preview:**")
                st.code(SSOTNormalizer.serialize_ground_truth(current_form), language="markdown")

    # -------------------------------------------------------------------------
    # TAB 2: EXPERIENCE ENTRY FORM
    # -------------------------------------------------------------------------

    def _render_experience_tab(self) -> None:
        st.subheader("🏢 Kinh Nghiệm Làm Việc (Work Experience)")
        st.caption("Thêm mới hoặc chỉnh sửa kinh nghiệm công tác. Mọi bullet point sẽ được chuẩn hóa Harvard & neo số liệu định lượng.")

        # File selector: Pick existing or New
        exp_dir = self.project_root / "metadata" / "portfolio" / "experiences"
        exp_files = sorted(list(exp_dir.glob("*.md"))) if exp_dir.exists() else []
        file_options = ["➕ Thêm kinh nghiệm mới"] + [str(f.name) for f in exp_files if f.name != "AGENTS.md"]

        selected_exp = st.selectbox("Chọn mục kinh nghiệm:", options=file_options, key="ssot_exp_file_select")

        # 1. In-Form AI Auto-Fill Scanner
        with st.container(border=True):
            st.markdown("##### 🎙️ Trợ Lý AI: Quét Lời Kể Kinh Nghiệm")
            st.caption("Dán mô tả công việc, trách nhiệm và thành tích. AI sẽ bóc tách công ty, chức vụ, thời gian, số liệu và chuẩn hóa bullet points:")
            exp_ai_input = st.text_area(
                "Mô tả công việc tự do:",
                placeholder="Ví dụ: Tôi làm việc tại TechCorp từ 06/2023 đến 12/2024 vị trí Data Analyst tại Hà Nội. Đã xây dựng pipeline ETL xử lý 50k bản ghi/giây bằng Python và SQL, giúp giảm 40% độ trễ dữ liệu...",
                key="ssot_exp_ai_input",
                height=90,
            )
            if st.button("⚡ Quét & Điền Form Kinh Nghiệm", key="ssot_exp_scan_btn", type="primary"):
                if exp_ai_input.strip() and SSOTNormalizer:
                    with st.spinner("AI đang quét và chuẩn hóa kinh nghiệm..."):
                        api_key = self.vault.get_secret("GEMINI_API_KEY") if self.vault else None
                        curr = st.session_state.get("ssot_form_exp_data", {})
                        updated = SSOTNormalizer.scan_and_autofill_experience(
                            raw_text=exp_ai_input,
                            current_data=curr,
                            api_key=api_key,
                        )
                        st.session_state["ssot_form_exp_data"] = updated
                        st.success("✅ Đã quét và cập nhật form thành công!")

        # 2. Load data from selected file if not yet loaded or on switch
        if selected_exp != "➕ Thêm kinh nghiệm mới":
            target_f = exp_dir / selected_exp
            if "ssot_loaded_exp_file" not in st.session_state or st.session_state["ssot_loaded_exp_file"] != selected_exp:
                st.session_state["ssot_loaded_exp_file"] = selected_exp
                if target_f.exists() and SSOTNormalizer:
                    parsed = SSOTNormalizer.parse_experience(target_f.read_text(encoding="utf-8"))
                    st.session_state["ssot_form_exp_data"] = parsed
        else:
            if st.session_state.get("ssot_loaded_exp_file") != "NEW":
                st.session_state["ssot_loaded_exp_file"] = "NEW"
                st.session_state["ssot_form_exp_data"] = {
                    "id": f"exp_entry_{uuid.uuid4().hex[:6]}",
                    "company": "",
                    "role": "",
                    "duration": "01/2024 – Present",
                    "location": "Hà Nội / TP.HCM",
                    "department": "Engineering",
                    "verified_numbers": [],
                    "bullets": [],
                }

        exp_data = st.session_state.get("ssot_form_exp_data", {})

        # 3. Form fields
        col_e1, col_e2 = st.columns(2)
        with col_e1:
            e_comp = st.text_input("Tên Công ty / Doanh nghiệp:", value=exp_data.get("company", ""), key="ssot_exp_comp")
            e_role = st.text_input("Chức danh / Vị trí công tác:", value=exp_data.get("role", ""), key="ssot_exp_role")
            e_dur = st.text_input("Thời gian (MM/YYYY – MM/YYYY):", value=exp_data.get("duration", ""), key="ssot_exp_dur")

        with col_e2:
            e_loc = st.text_input("Địa điểm làm việc:", value=exp_data.get("location", ""), key="ssot_exp_loc")
            e_dept = st.text_input("Phòng ban / Bộ phận:", value=exp_data.get("department", ""), key="ssot_exp_dept")
            nums_str = ", ".join(exp_data.get("verified_numbers", []))
            e_nums = st.text_input("Số liệu định lượng neo giữ (Verified Metrics):", value=nums_str, key="ssot_exp_nums")

        bullets_str = "\n".join(exp_data.get("bullets", []))
        e_bullets = st.text_area(
            "Các gạch đầu dòng Harvard Bullet Points (Mỗi dòng một bullet):",
            value=bullets_str,
            key="ssot_exp_bullets",
            height=130,
        )

        # 4. Save Action
        if st.button("💾 Lưu Kinh Nghiệm Này", key="ssot_exp_save_btn", type="primary"):
            raw_nums = [n.strip() for n in e_nums.split(",") if n.strip()]
            bullets_list = [b.strip() for b in e_bullets.splitlines() if b.strip()]
            save_payload = {
                "id": exp_data.get("id") or f"exp_entry_{uuid.uuid4().hex[:6]}",
                "company": e_comp.strip() or "Company",
                "role": e_role.strip() or "Role",
                "duration": e_dur.strip() or "2024",
                "location": e_loc.strip(),
                "department": e_dept.strip(),
                "verified_numbers": raw_nums,
                "bullets": bullets_list,
            }
            if SSOTNormalizer:
                rendered_md = SSOTNormalizer.serialize_experience(save_payload)
                slug_name = re.sub(r"[^a-zA-Z0-9_]+", "_", f"exp_{e_comp}_{e_role}").lower().strip("_") + ".md"
                if selected_exp != "➕ Thêm kinh nghiệm mới":
                    target_rel = Path(f"metadata/portfolio/experiences/{selected_exp}")
                else:
                    target_rel = Path(f"metadata/portfolio/experiences/{slug_name}")

                try:
                    self.file_manager.write_content(target_rel, rendered_md, reason="experience_update")
                    st.success(f"✅ Đã lưu kinh nghiệm thành công vào `{target_rel}`!")
                    success, stdout, stderr = self.validator.run_validation()
                    st.session_state["ssot_validation_result"] = {"success": success, "stdout": stdout, "stderr": stderr}
                except Exception as err:
                    st.error(f"❌ Lỗi khi lưu kinh nghiệm: {err}")

        with st.expander("🔍 Xem trước Markdown"):
            if SSOTNormalizer:
                st.code(SSOTNormalizer.serialize_experience(exp_data), language="markdown")

    # -------------------------------------------------------------------------
    # TAB 3: PROJECT ENTRY FORM
    # -------------------------------------------------------------------------

    def _render_project_tab(self) -> None:
        st.subheader("💻 Dự Án Kỹ Thuật (Technical Projects)")
        st.caption("Quản lý các dự án kỹ thuật, mã nguồn GitHub và các bullet points kiến trúc.")

        proj_dir = self.project_root / "metadata" / "portfolio" / "projects"
        proj_files = sorted(list(proj_dir.glob("*.md"))) if proj_dir.exists() else []
        file_options = ["➕ Thêm dự án mới"] + [str(f.name) for f in proj_files if f.name != "AGENTS.md"]

        selected_proj = st.selectbox("Chọn dự án kỹ thuật:", options=file_options, key="ssot_proj_file_select")

        # 1. In-Form AI Auto-Fill Scanner
        with st.container(border=True):
            st.markdown("##### 🎙️ Trợ Lý AI: Quét Mô Tả Dự Án")
            proj_ai_input = st.text_area(
                "Mô tả dự án tự do:",
                placeholder="Ví dụ: Dự án Portfolio Optimizer phát triển pipeline ETL tải dữ liệu tài chính với Python, Docker, PostgreSQL, mô phỏng Monte Carlo 10,000 lần, đạt hiệu quả tăng 18% Sharpe ratio...",
                key="ssot_proj_ai_input",
                height=90,
            )
            if st.button("⚡ Quét & Điền Form Dự Án", key="ssot_proj_scan_btn", type="primary"):
                if proj_ai_input.strip() and SSOTNormalizer:
                    with st.spinner("AI đang quét và chuẩn hóa dự án..."):
                        api_key = self.vault.get_secret("GEMINI_API_KEY") if self.vault else None
                        curr = st.session_state.get("ssot_form_proj_data", {})
                        updated = SSOTNormalizer.scan_and_autofill_project(
                            raw_text=proj_ai_input,
                            current_data=curr,
                            api_key=api_key,
                        )
                        st.session_state["ssot_form_proj_data"] = updated
                        st.success("✅ Đã quét và cập nhật form dự án thành công!")

        # 2. Load data from file if switching
        if selected_proj != "➕ Thêm dự án mới":
            target_f = proj_dir / selected_proj
            if "ssot_loaded_proj_file" not in st.session_state or st.session_state["ssot_loaded_proj_file"] != selected_proj:
                st.session_state["ssot_loaded_proj_file"] = selected_proj
                if target_f.exists() and SSOTNormalizer:
                    parsed = SSOTNormalizer.parse_project(target_f.read_text(encoding="utf-8"))
                    st.session_state["ssot_form_proj_data"] = parsed
        else:
            if st.session_state.get("ssot_loaded_proj_file") != "NEW":
                st.session_state["ssot_loaded_proj_file"] = "NEW"
                st.session_state["ssot_form_proj_data"] = {
                    "id": f"proj_entry_{uuid.uuid4().hex[:6]}",
                    "name": "",
                    "repository": "https://github.com/your-username/repo",
                    "tech_stack": "Python, SQL, Docker",
                    "timeline": "2024",
                    "verified_numbers": [],
                    "bullets": [],
                }

        proj_data = st.session_state.get("ssot_form_proj_data", {})

        col_p1, col_p2 = st.columns(2)
        with col_p1:
            p_name = st.text_input("Tên Dự án:", value=proj_data.get("name", ""), key="ssot_proj_name")
            p_repo = st.text_input("Kho mã nguồn (GitHub URL):", value=proj_data.get("repository", ""), key="ssot_proj_repo")

        with col_p2:
            p_tech = st.text_input("Tech Stack (Ngăn cách bởi dấu phẩy):", value=proj_data.get("tech_stack", ""), key="ssot_proj_tech")
            p_time = st.text_input("Thời gian thực hiện:", value=proj_data.get("timeline", ""), key="ssot_proj_time")

        p_nums = st.text_input("Số liệu định lượng neo giữ:", value=", ".join(proj_data.get("verified_numbers", [])), key="ssot_proj_nums")
        p_bullets = st.text_area("Các bullet points kỹ thuật:", value="\n".join(proj_data.get("bullets", [])), key="ssot_proj_bullets", height=120)

        if st.button("💾 Lưu Dự Án Này", key="ssot_proj_save_btn", type="primary"):
            raw_nums = [n.strip() for n in p_nums.split(",") if n.strip()]
            bullets_list = [b.strip() for b in p_bullets.splitlines() if b.strip()]
            save_payload = {
                "id": proj_data.get("id") or f"proj_entry_{uuid.uuid4().hex[:6]}",
                "name": p_name.strip() or "Project",
                "repository": p_repo.strip(),
                "tech_stack": p_tech.strip(),
                "timeline": p_time.strip(),
                "verified_numbers": raw_nums,
                "bullets": bullets_list,
            }
            if SSOTNormalizer:
                rendered_md = SSOTNormalizer.serialize_project(save_payload)
                slug_name = re.sub(r"[^a-zA-Z0-9_]+", "_", f"proj_{p_name}").lower().strip("_") + ".md"
                if selected_proj != "➕ Thêm dự án mới":
                    target_rel = Path(f"metadata/portfolio/projects/{selected_proj}")
                else:
                    target_rel = Path(f"metadata/portfolio/projects/{slug_name}")

                try:
                    self.file_manager.write_content(target_rel, rendered_md, reason="project_update")
                    st.success(f"✅ Đã lưu dự án thành công vào `{target_rel}`!")
                    success, stdout, stderr = self.validator.run_validation()
                    st.session_state["ssot_validation_result"] = {"success": success, "stdout": stdout, "stderr": stderr}
                except Exception as err:
                    st.error(f"❌ Lỗi khi lưu dự án: {err}")

    # -------------------------------------------------------------------------
    # TAB 4: ADVANCED RAW MARKDOWN EDITOR & BACKUPS
    # -------------------------------------------------------------------------

    def _render_advanced_editor_tab(self) -> None:
        st.subheader("📄 Chế Độ Chuyên Gia (Raw Markdown Editor)")
        st.caption("Duyệt và chỉnh sửa trực tiếp mã nguồn Markdown thô cho các trường hợp đặc biệt.")

        categories = self.file_manager.get_categories()
        c_cat, c_file = st.columns([1, 2])
        with c_cat:
            selected_cat = st.selectbox("Chọn phân loại:", options=list(categories.keys()), key="ssot_raw_cat_select")
        files = self.file_manager.list_markdown_files(selected_cat)
        with c_file:
            selected_file = st.selectbox("Chọn tệp Markdown:", options=[str(f) for f in files], key="ssot_raw_file_select")

        if selected_file:
            if "ssot_raw_active_file" not in st.session_state or st.session_state["ssot_raw_active_file"] != selected_file:
                st.session_state["ssot_raw_active_file"] = selected_file
                st.session_state["ssot_raw_content"] = self.file_manager.read_content(Path(selected_file))

            st.text_area("Mã nguồn tệp:", key="ssot_raw_content", height=350)
            col_save, _ = st.columns([1, 3])
            with col_save:
                if st.button("💾 Lưu Mã Nguồn", key="ssot_raw_save_btn", type="primary"):
                    try:
                        self.file_manager.write_content(Path(selected_file), st.session_state["ssot_raw_content"])
                        st.success(f"✅ Đã lưu `{selected_file}` thành công!")
                        success, stdout, stderr = self.validator.run_validation()
                        st.session_state["ssot_validation_result"] = {"success": success, "stdout": stdout, "stderr": stderr}
                    except Exception as e:
                        st.error(f"❌ Lỗi khi lưu tệp: {e}")

    def _render_backup_restore_tab(self) -> None:
        st.subheader("📦 Sao Lưu & Khôi Phục SSOT (Snapshot Retention)")
        st.markdown(
            "Hệ thống tự động lưu trữ tối đa 5 bản sao lưu gần nhất của thư mục `metadata/`. "
            "Bạn có thể chủ động tạo snapshot mới hoặc bấm **Khôi phục (Rollback)** 1-click để phục hồi dữ liệu."
        )
        col_create, _ = st.columns([1, 2])
        with col_create:
            if st.button("📸 Tạo bản sao lưu ngay", key="ssot_backup_create_btn"):
                if self.backup_mgr is not None:
                    try:
                        snap = self.backup_mgr.create_snapshot(reason="manual")
                        st.success(f"✅ Đã tạo bản sao lưu thành công: `{snap.name}`")
                        if hasattr(st, "rerun"):
                            st.rerun()
                    except Exception as e:
                        st.error(f"❌ Lỗi khi tạo sao lưu: {e}")

        snapshots = self.backup_mgr.list_snapshots() if self.backup_mgr is not None else []
        if not snapshots:
            st.info("Chưa có bản sao lưu nào trong `.backups/`.")
        else:
            st.markdown("##### 📦 Danh Sách Bản Sao Lưu Gần Nhất:")
            for idx, snap in enumerate(snapshots):
                c_name, c_time, c_size, c_action = st.columns([3, 2, 2, 2])
                with c_name:
                    st.text(f"📄 {snap['filename']}")
                with c_time:
                    st.caption(f"🕒 {snap['created_at']}")
                with c_size:
                    st.caption(f"💾 {snap['size_kb']} KB")
                with c_action:
                    if st.button("⏪ Khôi phục", key=f"ssot_backup_restore_{idx}"):
                        try:
                            ok = self.backup_mgr.restore_snapshot(snap["filename"])
                            if ok:
                                st.success(f"✅ Đã khôi phục thành công từ bản sao lưu: `{snap['filename']}`")
                                st.session_state.pop("ssot_form_profile_data", None)
                                st.session_state.pop("ssot_form_exp_data", None)
                                st.session_state.pop("ssot_form_proj_data", None)
                                st.session_state.pop("ssot_raw_active_file", None)
                                st.session_state.pop("ssot_raw_content", None)
                                if hasattr(st, "rerun"):
                                    st.rerun()
                            else:
                                st.error(f"❌ Không thể khôi phục từ `{snap['filename']}`.")
                        except Exception as err:
                            st.error(f"❌ Lỗi bảo mật / khôi phục: {err}")

    def _render_database_profiles_tab(self) -> None:
        st.subheader("🗄️ Đa Hồ Sơ & SQLite FTS5 Engine (Local-First ACID)")
        st.caption(
            "Lưu trữ trạng thái quan hệ, tìm kiếm bullet điểm chuẩn Google XYZ bằng `FTS5` BM25 "
            "và chuyển đổi nhiều hồ sơ ứng viên với khóa trần RAM thiết bị (`WAL`, `8 MB` page cache, `Zero-BLOB`, `Zero-Secret`)."
        )
        if CareerOSDatabase is None:
            st.error("Không tìm thấy module `scripts/core/database.py`.")
            return

        db = CareerOSDatabase(self.project_root)
        if not db.is_initialized():
            telem = db.get_device_storage_telemetry()
            c1, c2, c3 = st.columns(3)
            c1.metric("Chế độ nhật ký", telem["journal_mode"])
            c2.metric("Trần Cache RAM", f"{telem['cache_ceiling_kb']} KB")
            c3.metric("Trần OS MMap", f"{telem['mmap_ceiling_mb']} MB")
            st.info(
                "Cơ sở dữ liệu SQLite cục bộ (`.state/career_os.db`) chưa được khởi tạo. "
                "Tệp Markdown gốc vẫn giữ nguyên 100%."
            )
            if st.button("⚡ Khởi tạo & Đồng bộ SQLite FTS5 Index", key="ssot_db_init_sync_btn", type="primary"):
                db.initialize()
                stats = db.sync_ssot_index()
                apps_count = db.sync_filesystem_applications()
                st.success(
                    f"✅ Đã khởi tạo SQLite: {stats['indexed_docs']} docs, {stats['indexed_chunks']} chunks, {apps_count} hồ sơ ứng tuyển."
                )
                if hasattr(st, "rerun"):
                    st.rerun()
            return

        telem = db.get_device_storage_telemetry()
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Dung lượng DB", f"{telem['db_size_kb']} KB")
        m2.metric("Trần Cache RAM", f"{telem['cache_ceiling_kb']} KB")
        m3.metric("Chế độ", telem["journal_mode"].upper())
        m4.metric("Audit Chain", "VALID ✅" if telem["audit_chain_valid"] else "TAMPERED ❌")

        if st.button("🔄 Đồng bộ lại SSOT -> SQL/FTS5", key="ssot_db_resync_btn"):
            stats = db.sync_ssot_index()
            apps_count = db.sync_filesystem_applications()
            st.success(
                f"✅ Đồng bộ gia tăng hoàn tất: +{stats['indexed_docs']} cập nhật, {stats['skipped_unchanged']} không đổi, +{apps_count} hồ sơ."
            )

        st.divider()
        st.markdown("##### 👤 Chuyển đổi Hồ sơ Ứng viên (Multi-Profile Switcher)")
        profiles = db.list_profiles()
        active_profile = db.get_active_profile()
        profile_options = [p["slug"] for p in profiles]
        active_idx = profile_options.index(active_profile["slug"]) if active_profile["slug"] in profile_options else 0
        chosen_slug = st.selectbox(
            "Chọn hồ sơ đang hoạt động:",
            options=profile_options,
            index=active_idx,
            key="ssot_db_profile_select",
        )
        if st.button("🔀 Chuyển Hồ Sơ Active", key="ssot_db_switch_profile_btn"):
            try:
                switched = db.switch_profile(chosen_slug)
                st.success(f"✅ Đã chuyển hồ sơ hoạt động sang `{switched['slug']}` ({switched['display_name']}).")
            except Exception as exc:
                st.error(f"❌ Không thể chuyển hồ sơ: {exc}")

        with st.expander("➕ Tạo Hồ Sơ Định Hướng Mới (Cô lập tại profiles/<slug>/)", expanded=False):
            new_slug = st.text_input("Mã hồ sơ (slug):", placeholder="vd: quant_track", key="ssot_db_new_profile_slug")
            new_name = st.text_input("Tên hiển thị:", placeholder="vd: Quant Finance Profile", key="ssot_db_new_profile_name")
            new_track = st.text_input("Hướng nghề nghiệp:", placeholder="vd: Quantitative Analyst", key="ssot_db_new_profile_track")
            if st.button("➕ Tạo Hồ Sơ Mới", key="ssot_db_create_profile_btn"):
                try:
                    created = db.create_profile(
                        slug=new_slug.strip(),
                        display_name=new_name.strip() or new_slug.strip(),
                        target_track=new_track.strip(),
                    )
                    db.sync_ssot_index(profile_id=created["id"])
                    st.success(f"✅ Đã tạo hồ sơ mới `{created['slug']}` tại `{created['rel_root']}/`.")
                except Exception as exc:
                    st.error(f"❌ Lỗi tạo hồ sơ: {exc}")

        st.divider()
        st.markdown("##### 🔎 Tìm kiếm Bullet điểm có Neo số liệu (FTS5 BM25)")
        fts_query = st.text_input(
            "Nhập từ khóa kỹ năng / JD (vd: Python reconciliation):",
            key="ssot_db_fts_query",
        )
        if fts_query.strip():
            hits = db.query_ssot_chunks(fts_query.strip(), limit=10)
            if not hits:
                st.info("Không tìm thấy bullet điểm phù hợp.")
            else:
                for h in hits:
                    nums = ", ".join(h["verified_numbers"]) or "Không có"
                    st.markdown(f"- **`{h['entity_key']}`** (`{h['rel_path']}`): {h['content_text']} *(Số liệu neo: `{nums}`)*")

    # -------------------------------------------------------------------------
    # MASTER RENDER
    # -------------------------------------------------------------------------

    def render(self) -> None:
        """Renders the complete SSOT Manager Tab."""
        if st is None:
            print("[INFO] Streamlit is not installed in the runtime environment. Skipping UI render.")
            return

        self._render_header()
        st.divider()

        self._render_validation_section()
        st.divider()

        # Modern Categorized Form Hub
        subtab_prof, subtab_exp, subtab_proj, subtab_raw, subtab_backup, subtab_db = st.tabs([
            "👤 Hồ Sơ Cốt Lõi (Core Profile)",
            "🏢 Kinh Nghiệm (Experience)",
            "💻 Dự Án (Projects)",
            "📄 Chế Độ Chuyên Gia (Raw Markdown)",
            "📦 Sao Lưu & Khôi Phục",
            "🗄️ Đa Hồ Sơ & SQLite Engine",
        ])

        with subtab_prof:
            self._render_core_profile_tab()

        with subtab_exp:
            self._render_experience_tab()

        with subtab_proj:
            self._render_project_tab()

        with subtab_raw:
            self._render_advanced_editor_tab()

        with subtab_backup:
            self._render_backup_restore_tab()

        with subtab_db:
            self._render_database_profiles_tab()


def render_ssot_tab() -> None:
    """Entry point for Career OS SSOT Manager Tab."""
    controller = SSOTTabController()
    controller.render()
