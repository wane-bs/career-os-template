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
    from scripts.core.cv_ocr_parser import HarvardCVOCRService
except ImportError:
    try:
        from core.stage_token import StageTokenManager
        from core.secret_vault import CompliantSecretVault
        from core.backup_manager import WorkspaceBackupManager
        from core.ssot_normalizer import SSOTNormalizer
        from core.database import CareerOSDatabase
        from core.cv_ocr_parser import HarvardCVOCRService
    except ImportError:
        StageTokenManager = None  # type: ignore
        CompliantSecretVault = None  # type: ignore
        WorkspaceBackupManager = None  # type: ignore
        SSOTNormalizer = None  # type: ignore
        CareerOSDatabase = None  # type: ignore
        HarvardCVOCRService = None  # type: ignore

_FALLBACK_ROOT: Path = Path(__file__).resolve().parent.parent.parent

try:
    from scripts.core.config import resolve_workspace_root, resolve_active_profile_root
except ImportError:
    try:
        from core.config import resolve_workspace_root, resolve_active_profile_root
    except ImportError:
        resolve_workspace_root = None  # type: ignore
        resolve_active_profile_root = None  # type: ignore

try:
    from scripts.ui.shared import (
        PROJECT_ROOT,
        SafeProcessAdapter,
        SafeStorageAdapter,
        resolve_active_profile_root as _shared_resolve_active_profile_root,
        run_script_safe,
        safe_read_text,
        safe_write_text,
        get_environment_telemetry,
        render_stage_token_chain,
    )
except ImportError:
    from ui.shared import (
        PROJECT_ROOT,
        SafeProcessAdapter,
        SafeStorageAdapter,
        resolve_active_profile_root as _shared_resolve_active_profile_root,
        run_script_safe,
        safe_read_text,
        safe_write_text,
        get_environment_telemetry,
        render_stage_token_chain,
    )

if resolve_workspace_root is None:
    def resolve_workspace_root(fallback_root: Optional[Path] = None) -> Path:  # type: ignore
        return (fallback_root or PROJECT_ROOT).resolve()

if resolve_active_profile_root is None:
    resolve_active_profile_root = _shared_resolve_active_profile_root  # type: ignore


class SSOTFileManager:
    """Manages file browsing, scanning, and safe I/O for SSOT metadata files."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or resolve_workspace_root(_FALLBACK_ROOT)).resolve()
        self.active_root = resolve_active_profile_root(self.project_root)
        self.storage = SafeStorageAdapter(self.active_root)
        self.backup_mgr = (
            WorkspaceBackupManager(self.active_root)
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

        target_dir = self.active_root / target_subpath
        if not target_dir.exists():
            return []

        results: List[Path] = []
        if target_subpath == Path("metadata"):
            scan_dirs = [
                self.active_root / "metadata" / "core",
                self.active_root / "metadata" / "portfolio",
            ]
            for s_dir in scan_dirs:
                if s_dir.exists():
                    for p in s_dir.rglob("*.md"):
                        if p.is_file():
                            results.append(p.relative_to(self.active_root))
        else:
            for p in target_dir.rglob("*.md"):
                if p.is_file():
                    results.append(p.relative_to(self.active_root))

        return sorted(results, key=lambda x: str(x))

    def read_content(self, rel_path: Path) -> str:
        """Reads file content safely using SafeStorageAdapter."""
        target = (self.active_root / rel_path) if not rel_path.is_absolute() else rel_path
        return self.storage.read_text(target)

    def write_content(self, rel_path: Path, content: str, reason: str = "manual_edit") -> bool:
        """Writes file content safely using SafeStorageAdapter after creating snapshot."""
        if self.backup_mgr is not None:
            try:
                self.backup_mgr.create_snapshot(reason=reason)
            except Exception:
                pass
        target = (self.active_root / rel_path) if not rel_path.is_absolute() else rel_path
        return self.storage.write_text(target, content)


class SSOTValidationController:
    """Manages SSOT integrity audits and sentinel execution."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or resolve_workspace_root(_FALLBACK_ROOT)).resolve()
        self.active_root = resolve_active_profile_root(self.project_root)
        self.process_adapter = SafeProcessAdapter(self.project_root)

    def run_validation(self) -> Tuple[bool, str, str]:
        """Executes scripts/validate_ssot.py via safe process runner."""
        script_path = Path("scripts/validate_ssot.py")
        return self.process_adapter.run_script(
            script_path,
            cwd=self.project_root,
            env_overrides={"CAREER_OS_HOME": str(self.project_root)},
        )


class SSOTTabController:
    """Master UI Controller coordinating End-User Visual Forms, AI Auto-Fill, and Sentinel Audits."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or resolve_workspace_root(_FALLBACK_ROOT)).resolve()
        self.active_root = resolve_active_profile_root(self.project_root)
        self.file_manager = SSOTFileManager(self.active_root)
        self.validator = SSOTValidationController(self.project_root)
        self.token_mgr = StageTokenManager() if StageTokenManager is not None else None
        self.vault = CompliantSecretVault() if CompliantSecretVault is not None else None
        self.backup_mgr = (
            WorkspaceBackupManager(self.active_root)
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
    # WIDGET STATE SYNC HELPERS (FIXES STREAMLIT KEY SHADOWING)
    # -------------------------------------------------------------------------

    PROFILE_WIDGET_KEYS = (
        "ssot_input_name",
        "ssot_input_email",
        "ssot_input_phone",
        "ssot_input_location",
        "ssot_input_degree",
        "ssot_input_uni",
        "ssot_input_gpa",
        "ssot_input_role",
        "ssot_input_certs",
    )

    EXP_WIDGET_KEYS = (
        "ssot_exp_comp",
        "ssot_exp_role",
        "ssot_exp_dur",
        "ssot_exp_loc",
        "ssot_exp_dept",
        "ssot_exp_nums",
        "ssot_exp_bullets",
    )

    PROJ_WIDGET_KEYS = (
        "ssot_proj_name",
        "ssot_proj_repo",
        "ssot_proj_tech",
        "ssot_proj_time",
        "ssot_proj_nums",
        "ssot_proj_bullets",
    )

    @classmethod
    def _sync_profile_widget_keys(
        cls,
        data: Dict[str, Any],
        session_state: Optional[Any] = None,
    ) -> None:
        """Synchronizes Core Profile form dict into bound Streamlit widget keys."""
        state = session_state if session_state is not None else (st.session_state if st is not None else None)
        if state is None:
            return
        certs_list = data.get("certifications", [])
        certs_str = "\n".join(certs_list) if isinstance(certs_list, list) else str(certs_list or "")
        state["ssot_input_name"] = str(data.get("full_name", "") or "")
        state["ssot_input_email"] = str(data.get("email", "") or "")
        state["ssot_input_phone"] = str(data.get("phone", "") or "")
        state["ssot_input_location"] = str(data.get("location", "") or "")
        state["ssot_input_degree"] = str(data.get("degree_status", "") or "")
        state["ssot_input_uni"] = str(data.get("university", "") or "")
        state["ssot_input_gpa"] = str(data.get("gpa", "") or "")
        state["ssot_input_role"] = str(data.get("target_role", "") or data.get("target_track", "") or "")
        state["ssot_input_certs"] = certs_str

    @classmethod
    def _sync_experience_widget_keys(
        cls,
        data: Dict[str, Any],
        session_state: Optional[Any] = None,
    ) -> None:
        """Synchronizes Experience form dict into bound Streamlit widget keys."""
        state = session_state if session_state is not None else (st.session_state if st is not None else None)
        if state is None:
            return
        state["ssot_exp_comp"] = str(data.get("company", "") or "")
        state["ssot_exp_role"] = str(data.get("role", "") or "")
        state["ssot_exp_dur"] = str(data.get("duration", "") or "")
        state["ssot_exp_loc"] = str(data.get("location", "") or "")
        state["ssot_exp_dept"] = str(data.get("department", "") or "")
        nums = data.get("verified_numbers", [])
        state["ssot_exp_nums"] = ", ".join(nums) if isinstance(nums, list) else str(nums or "")
        bullets = data.get("bullets", [])
        state["ssot_exp_bullets"] = "\n".join(bullets) if isinstance(bullets, list) else str(bullets or "")

    @classmethod
    def _sync_project_widget_keys(
        cls,
        data: Dict[str, Any],
        session_state: Optional[Any] = None,
    ) -> None:
        """Synchronizes Project form dict into bound Streamlit widget keys."""
        state = session_state if session_state is not None else (st.session_state if st is not None else None)
        if state is None:
            return
        state["ssot_proj_name"] = str(data.get("name", "") or "")
        state["ssot_proj_repo"] = str(data.get("repository", "") or "")
        tech = data.get("tech_stack", "")
        state["ssot_proj_tech"] = ", ".join(tech) if isinstance(tech, list) else str(tech or "")
        state["ssot_proj_time"] = str(data.get("timeline", "") or "")
        nums = data.get("verified_numbers", [])
        state["ssot_proj_nums"] = ", ".join(nums) if isinstance(nums, list) else str(nums or "")
        bullets = data.get("bullets", [])
        state["ssot_proj_bullets"] = "\n".join(bullets) if isinstance(bullets, list) else str(bullets or "")

    @staticmethod
    def _render_scan_feedback(meta: Dict[str, Any]) -> None:
        """Renders accurate, non-false-positive scan feedback with provider and error details."""
        if st is None:
            return
        changed = meta.get("changed_fields") or []
        provider = meta.get("provider", "heuristic")
        model = meta.get("model", "")
        error = meta.get("error")

        provider_labels = {
            "gemini": f"Gemini AI (`{model}`)",
            "openai": f"OpenAI (`{model}`)",
            "heuristic": "Bộ quét Offline Heuristic",
        }
        provider_label = provider_labels.get(provider, provider)

        if error and provider == "heuristic":
            st.warning(f"⚠️ Kết nối AI API thất bại ({error}). Đã tự động chuyển sang {provider_label}.")

        if changed:
            fields_str = ", ".join(f"`{f}`" for f in changed)
            st.success(f"✅ Đã trích xuất và điền {len(changed)} trường ({fields_str}) bằng {provider_label}. Hãy kiểm tra bên dưới.")
        else:
            st.warning(
                "⚠️ Không trích xuất được trường thông tin mới nào từ văn bản đã nhập. "
                "Vui lòng kiểm tra lại API Key trong Secret Vault hoặc bổ sung thông tin rõ ràng hơn (Họ tên, Vị trí, Email, Trường, GPA...)."
            )

    # -------------------------------------------------------------------------
    # TAB 1: CORE PROFILE & GROUND TRUTH FORM
    # -------------------------------------------------------------------------

    def _load_profile_from_disk(self) -> Dict[str, Any]:
        """Loads Core Profile fields from GROUND_TRUTH.md and merges location from profile.md."""
        gt_path = self.active_root / "metadata" / "core" / "GROUND_TRUTH.md"
        if not gt_path.exists():
            gt_path = self.active_root / "metadata" / "core" / "GROUND_TRUTH.template.md"
        content = gt_path.read_text(encoding="utf-8") if gt_path.exists() else ""
        parsed = SSOTNormalizer.parse_ground_truth(content) if SSOTNormalizer else {}

        prof_path = self.active_root / "metadata" / "core" / "profile.md"
        if not prof_path.exists():
            prof_path = self.active_root / "metadata" / "core" / "profile.template.md"
        if prof_path.exists() and SSOTNormalizer:
            prof_parsed = SSOTNormalizer.parse_profile(prof_path.read_text(encoding="utf-8"))
            if prof_parsed.get("location") and not parsed.get("location"):
                parsed["location"] = prof_parsed["location"]
        return parsed

    def _render_core_profile_tab(self) -> None:
        st.subheader("👤 Hồ Sơ Cá Nhân & Định Danh Tối Cao (Core Profile)")
        st.caption(
            "Cập nhật thông tin nhận diện cốt lõi (Họ tên, Email, Số điện thoại, GPA, Vị trí mục tiêu). "
            "Dữ liệu được tự động đồng bộ đồng thời vào `profile.md` và `GROUND_TRUTH.md`."
        )

        # 1. Initialize from disk BEFORE scan button so current_fields and widget keys are ready
        if "ssot_form_profile_data" not in st.session_state:
            parsed = self._load_profile_from_disk()
            st.session_state["ssot_form_profile_data"] = parsed
            self._sync_profile_widget_keys(parsed)

        # 2. In-Form AI Auto-Fill Scanner
        with st.container(border=True):
            st.markdown("##### 🎙️ Trợ Lý AI: Quét & Tự Động Điền Form")
            st.caption("Dán văn bản tự giới thiệu, bio hoặc lời khai báo bằng ngôn ngữ tự nhiên. AI sẽ quét và tự động điền vào các ô form bên dưới:")
            ai_bio_input = st.text_area(
                "Lời khai báo tự do:",
                placeholder="Ví dụ: Tôi là Ứng Viên A, tốt nghiệp loại giỏi Đại Học Bách Khoa GPA 3.6/4.0, mục tiêu vị trí Kỹ Sư Phần Mềm, email candidate@example.com, sđt (+84) 900-000-000, có chứng chỉ Chuyên Viên Đám Mây...",
                key="ssot_profile_ai_input",
                height=90,
            )
            col_scan_btn, _ = st.columns([1, 2])
            with col_scan_btn:
                scan_clicked = st.button("⚡ Quét & Điền Form", key="ssot_profile_scan_btn", type="primary")

            if scan_clicked:
                if not ai_bio_input.strip():
                    st.warning("⚠️ Vui lòng dán văn bản tự giới thiệu trước khi bấm Quét.")
                elif SSOTNormalizer:
                    with st.spinner("AI đang quét và trích xuất thực thể..."):
                        gemini_key = self.vault.get_secret("GEMINI_API_KEY") if self.vault else None
                        openai_key = self.vault.get_secret("OPENAI_API_KEY") if self.vault else None
                        current_fields = st.session_state.get("ssot_form_profile_data", {})
                        updated_fields, meta = SSOTNormalizer.scan_and_autofill_profile_with_meta(
                            raw_text=ai_bio_input,
                            current_data=current_fields,
                            api_key=gemini_key,
                            openai_api_key=openai_key,
                        )
                        st.session_state["ssot_form_profile_data"] = updated_fields
                        self._sync_profile_widget_keys(updated_fields)
                        self._render_scan_feedback(meta)
                else:
                    st.error("Lỗi: Không tìm thấy module SSOTNormalizer.")

        # 3. Visual Form Fields (2 columns) — bound cleanly via synced session_state widget keys
        st.markdown("##### 📝 Thông Tin Hồ Sơ (Visual Form Fields)")
        c1, c2 = st.columns(2)
        with c1:
            name_val = st.text_input("Họ và tên đầy đủ:", key="ssot_input_name")
            email_val = st.text_input("Địa chỉ Email liên hệ:", key="ssot_input_email")
            phone_val = st.text_input("Số điện thoại:", key="ssot_input_phone")
            loc_val = st.text_input("Địa điểm (Thành phố, Quốc gia):", key="ssot_input_location")

        with c2:
            deg_val = st.text_input("Học vị / Tình trạng tốt nghiệp:", placeholder="vd: B.S. Computer Science / Final-Year Student", key="ssot_input_degree")
            uni_val = st.text_input("Trường Đại học:", placeholder="vd: University of Technology", key="ssot_input_uni")
            gpa_val = st.text_input("Điểm tích lũy GPA:", placeholder="vd: 3.65 / 4.0", key="ssot_input_gpa")
            role_val = st.text_input("Vị trí nghề nghiệp mục tiêu:", placeholder="vd: Data Engineer / Financial Analyst", key="ssot_input_role")

        certs_val = st.text_area(
            "Danh sách chứng chỉ đã xác nhận (Mỗi dòng một chứng chỉ):",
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

                    # Always write concrete SSOT files (never overwrite *.template.md)
                    gt_rel = Path("metadata/core/GROUND_TRUTH.md")
                    prof_rel = Path("metadata/core/profile.md")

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
                for wkey in self.PROFILE_WIDGET_KEYS:
                    st.session_state.pop(wkey, None)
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
        exp_dir = self.active_root / "metadata" / "portfolio" / "experiences"
        exp_files = sorted(list(exp_dir.glob("*.md"))) if exp_dir.exists() else []
        file_options = ["➕ Thêm kinh nghiệm mới"] + [str(f.name) for f in exp_files if f.name != "AGENTS.md"]

        selected_exp = st.selectbox("Chọn mục kinh nghiệm:", options=file_options, key="ssot_exp_file_select")

        # 1. Load data from selected file BEFORE scan & form rendering
        if selected_exp != "➕ Thêm kinh nghiệm mới":
            target_f = exp_dir / selected_exp
            if "ssot_loaded_exp_file" not in st.session_state or st.session_state["ssot_loaded_exp_file"] != selected_exp:
                st.session_state["ssot_loaded_exp_file"] = selected_exp
                if target_f.exists() and SSOTNormalizer:
                    parsed = SSOTNormalizer.parse_experience(target_f.read_text(encoding="utf-8"))
                    st.session_state["ssot_form_exp_data"] = parsed
                    self._sync_experience_widget_keys(parsed)
        else:
            if st.session_state.get("ssot_loaded_exp_file") != "NEW":
                st.session_state["ssot_loaded_exp_file"] = "NEW"
                new_exp_data = {
                    "id": f"exp_entry_{uuid.uuid4().hex[:6]}",
                    "company": "",
                    "role": "",
                    "duration": "",
                    "location": "",
                    "department": "",
                    "verified_numbers": [],
                    "bullets": [],
                }
                st.session_state["ssot_form_exp_data"] = new_exp_data
                self._sync_experience_widget_keys(new_exp_data)

        # 2. In-Form AI Auto-Fill Scanner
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
                if not exp_ai_input.strip():
                    st.warning("⚠️ Vui lòng dán mô tả kinh nghiệm trước khi bấm Quét.")
                elif SSOTNormalizer:
                    with st.spinner("AI đang quét và chuẩn hóa kinh nghiệm..."):
                        gemini_key = self.vault.get_secret("GEMINI_API_KEY") if self.vault else None
                        openai_key = self.vault.get_secret("OPENAI_API_KEY") if self.vault else None
                        curr = st.session_state.get("ssot_form_exp_data", {})
                        updated, meta = SSOTNormalizer.scan_and_autofill_experience_with_meta(
                            raw_text=exp_ai_input,
                            current_data=curr,
                            api_key=gemini_key,
                            openai_api_key=openai_key,
                        )
                        st.session_state["ssot_form_exp_data"] = updated
                        self._sync_experience_widget_keys(updated)
                        self._render_scan_feedback(meta)

        exp_data = st.session_state.get("ssot_form_exp_data", {})
        if "ssot_exp_comp" not in st.session_state:
            self._sync_experience_widget_keys(exp_data)

        # 3. Form fields
        col_e1, col_e2 = st.columns(2)
        with col_e1:
            e_comp = st.text_input("Tên Công ty / Doanh nghiệp:", placeholder="vd: TechCorp Inc.", key="ssot_exp_comp")
            e_role = st.text_input("Chức danh / Vị trí công tác:", placeholder="vd: Data Engineer", key="ssot_exp_role")
            e_dur = st.text_input("Thời gian (MM/YYYY – MM/YYYY):", placeholder="vd: 01/2024 – Present", key="ssot_exp_dur")

        with col_e2:
            e_loc = st.text_input("Địa điểm làm việc:", placeholder="vd: Ho Chi Minh City / Remote", key="ssot_exp_loc")
            e_dept = st.text_input("Phòng ban / Bộ phận:", placeholder="vd: Data Platform / Engineering", key="ssot_exp_dept")
            e_nums = st.text_input("Số liệu định lượng neo giữ (Verified Metrics):", placeholder="vd: 40%, 50k/s", key="ssot_exp_nums")

        e_bullets = st.text_area(
            "Các gạch đầu dòng Harvard Bullet Points (Mỗi dòng một bullet):",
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

        proj_dir = self.active_root / "metadata" / "portfolio" / "projects"
        proj_files = sorted(list(proj_dir.glob("*.md"))) if proj_dir.exists() else []
        file_options = ["➕ Thêm dự án mới"] + [str(f.name) for f in proj_files if f.name != "AGENTS.md"]

        selected_proj = st.selectbox("Chọn dự án kỹ thuật:", options=file_options, key="ssot_proj_file_select")

        # 1. Load data from file BEFORE scan & form rendering
        if selected_proj != "➕ Thêm dự án mới":
            target_f = proj_dir / selected_proj
            if "ssot_loaded_proj_file" not in st.session_state or st.session_state["ssot_loaded_proj_file"] != selected_proj:
                st.session_state["ssot_loaded_proj_file"] = selected_proj
                if target_f.exists() and SSOTNormalizer:
                    parsed = SSOTNormalizer.parse_project(target_f.read_text(encoding="utf-8"))
                    st.session_state["ssot_form_proj_data"] = parsed
                    self._sync_project_widget_keys(parsed)
        else:
            if st.session_state.get("ssot_loaded_proj_file") != "NEW":
                st.session_state["ssot_loaded_proj_file"] = "NEW"
                new_proj_data = {
                    "id": f"proj_entry_{uuid.uuid4().hex[:6]}",
                    "name": "",
                    "repository": "",
                    "tech_stack": "",
                    "timeline": "",
                    "verified_numbers": [],
                    "bullets": [],
                }
                st.session_state["ssot_form_proj_data"] = new_proj_data
                self._sync_project_widget_keys(new_proj_data)

        # 2. In-Form AI Auto-Fill Scanner
        with st.container(border=True):
            st.markdown("##### 🎙️ Trợ Lý AI: Quét Mô Tả Dự Án")
            proj_ai_input = st.text_area(
                "Mô tả dự án tự do:",
                placeholder="Ví dụ: Dự án Portfolio Optimizer phát triển pipeline ETL tải dữ liệu tài chính với Python, Docker, PostgreSQL, mô phỏng Monte Carlo 10,000 lần, đạt hiệu quả tăng 18% Sharpe ratio...",
                key="ssot_proj_ai_input",
                height=90,
            )
            if st.button("⚡ Quét & Điền Form Dự Án", key="ssot_proj_scan_btn", type="primary"):
                if not proj_ai_input.strip():
                    st.warning("⚠️ Vui lòng dán mô tả dự án trước khi bấm Quét.")
                elif SSOTNormalizer:
                    with st.spinner("AI đang quét và chuẩn hóa dự án..."):
                        gemini_key = self.vault.get_secret("GEMINI_API_KEY") if self.vault else None
                        openai_key = self.vault.get_secret("OPENAI_API_KEY") if self.vault else None
                        curr = st.session_state.get("ssot_form_proj_data", {})
                        updated, meta = SSOTNormalizer.scan_and_autofill_project_with_meta(
                            raw_text=proj_ai_input,
                            current_data=curr,
                            api_key=gemini_key,
                            openai_api_key=openai_key,
                        )
                        st.session_state["ssot_form_proj_data"] = updated
                        self._sync_project_widget_keys(updated)
                        self._render_scan_feedback(meta)

        proj_data = st.session_state.get("ssot_form_proj_data", {})
        if "ssot_proj_name" not in st.session_state:
            self._sync_project_widget_keys(proj_data)

        col_p1, col_p2 = st.columns(2)
        with col_p1:
            p_name = st.text_input("Tên Dự án:", placeholder="vd: Lakehouse Pipeline Engine", key="ssot_proj_name")
            p_repo = st.text_input("Kho mã nguồn (GitHub URL):", placeholder="vd: https://github.com/username/repo", key="ssot_proj_repo")

        with col_p2:
            p_tech = st.text_input("Tech Stack (Ngăn cách bởi dấu phẩy):", placeholder="vd: Python, SQL, Docker", key="ssot_proj_tech")
            p_time = st.text_input("Thời gian thực hiện:", placeholder="vd: 2024 – Present", key="ssot_proj_time")

        p_nums = st.text_input("Số liệu định lượng neo giữ:", key="ssot_proj_nums")
        p_bullets = st.text_area("Các bullet points kỹ thuật:", key="ssot_proj_bullets", height=120)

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
                                st.session_state.pop("ssot_loaded_exp_file", None)
                                st.session_state.pop("ssot_loaded_proj_file", None)
                                st.session_state.pop("ssot_raw_active_file", None)
                                st.session_state.pop("ssot_raw_content", None)
                                for wkey in self.PROFILE_WIDGET_KEYS + self.EXP_WIDGET_KEYS + self.PROJ_WIDGET_KEYS:
                                    st.session_state.pop(wkey, None)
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
                st.session_state.pop("ssot_form_profile_data", None)
                st.session_state.pop("ssot_form_exp_data", None)
                st.session_state.pop("ssot_form_proj_data", None)
                st.session_state.pop("ssot_loaded_exp_file", None)
                st.session_state.pop("ssot_loaded_proj_file", None)
                st.session_state.pop("ssot_raw_active_file", None)
                st.session_state.pop("ssot_raw_content", None)
                for wkey in self.PROFILE_WIDGET_KEYS + self.EXP_WIDGET_KEYS + self.PROJ_WIDGET_KEYS:
                    st.session_state.pop(wkey, None)
                st.success(f"✅ Đã chuyển hồ sơ hoạt động sang `{switched['slug']}` ({switched['display_name']}).")
                if hasattr(st, "rerun"):
                    st.rerun()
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
    # TAB 0: HARVARD CV OCR & AUTO-IMPORT (DOCLING / MARKER / VISION API)
    # -------------------------------------------------------------------------

    def _render_cv_ocr_import_tab(self) -> None:
        st.subheader("📥 OCR & Phân Tích Tự Động CV Harvard Có Sẵn")
        st.caption(
            "Tải lên CV Harvard hiện có (PDF số, PDF scan ảnh, PNG/JPG hoặc Markdown). "
            "Hệ thống áp dụng kiến trúc đa tầng tham chiếu từ `doc-intelligence-plugin` "
            "(**IBM Docling** bảo toàn Reading Order → **Text-Layer Fast Mode** → **Gemini/OpenAI Vision OCR** → **Tesseract**) "
            "để tự động bóc tách Hồ sơ, Kinh nghiệm, Dự án và neo số liệu định lượng vào SSOT."
        )

        if HarvardCVOCRService is None:
            st.error("Không tìm thấy module `scripts/core/cv_ocr_parser.py`.")
            return

        ocr_service = HarvardCVOCRService(self.active_root)
        gemini_key = self.vault.get_secret("GEMINI_API_KEY") if self.vault else None
        openai_key = self.vault.get_secret("OPENAI_API_KEY") if self.vault else None

        backends = ocr_service.ocr_engine.get_available_backends(
            has_gemini_key=bool(gemini_key),
            has_openai_key=bool(openai_key),
        )
        active_engines = [k for k, v in backends.items() if v]
        st.info(
            f"🔧 **OCR Backends khả dụng:** {', '.join(f'`{e}`' for e in active_engines) if active_engines else '`plain-text only`'}"
        )

        uploaded = st.file_uploader(
            "Chọn tệp CV Harvard cần phân tích:",
            type=["pdf", "png", "jpg", "jpeg", "webp", "md", "txt"],
            key="ssot_cv_ocr_uploader",
            help="Hỗ trợ PDF chuẩn Harvard LaTeX, PDF scan ảnh, ảnh chụp màn hình CV (PNG/JPG/WEBP), hoặc Markdown.",
        )

        col_opt1, col_opt2 = st.columns([2, 1])
        with col_opt1:
            force_ocr = st.checkbox(
                "Bật OCR sâu cho PDF dạng ảnh scan (Docling OCR / Vision API)",
                value=False,
                key="ssot_cv_ocr_force",
                help="Mặc định tắt để giữ nguyên 100% font UTF-8 từ text layer PDF (nhanh). Bật nếu PDF là bản scan ảnh.",
            )
        with col_opt2:
            analyze_clicked = st.button(
                "🔍 Phân Tích & Bóc Tách CV",
                key="ssot_cv_ocr_analyze_btn",
                type="primary",
                disabled=uploaded is None,
            )

        if analyze_clicked and uploaded is not None:
            with st.spinner("Đang thực thi OCR và phân tích cấu trúc CV Harvard..."):
                file_bytes = uploaded.getvalue()
                result = ocr_service.analyze_cv_bytes(
                    file_bytes=file_bytes,
                    filename=uploaded.name,
                    force_ocr=force_ocr,
                    gemini_api_key=gemini_key,
                    openai_api_key=openai_key,
                )
                st.session_state["ssot_cv_ocr_result"] = result

        res = st.session_state.get("ssot_cv_ocr_result")
        if res is None:
            return

        if not res.ok:
            st.error(f"❌ Phân tích CV thất bại: {res.error}")
            for w in res.warnings:
                st.warning(f"⚠️ {w}")
            return

        st.success(
            f"✅ Đã phân tích CV Harvard thành công! "
            f"(OCR Engine: `{res.ocr_engine}` | Parser: `{res.parse_provider}` `{res.parse_model}`)"
        )
        for w in res.warnings:
            st.warning(f"⚠️ {w}")

        m1, m2, m3 = st.columns(3)
        m1.metric("Trường Hồ Sơ", f"{len(res.profile)} trường")
        m2.metric("Mục Kinh Nghiệm", f"{len(res.experiences)} mục")
        m3.metric("Dự Án Kỹ Thuật", f"{len(res.projects)} dự án")

        p_tab1, p_tab2, p_tab3, p_tab4 = st.tabs([
            "👤 Hồ sơ trích xuất",
            f"🏢 Kinh nghiệm ({len(res.experiences)})",
            f"💻 Dự án ({len(res.projects)})",
            "📄 Markdown OCR thô",
        ])
        with p_tab1:
            st.json(res.profile)
        with p_tab2:
            if res.experiences:
                st.json(res.experiences)
            else:
                st.info("Không phát hiện mục Kinh nghiệm trong CV.")
        with p_tab3:
            if res.projects:
                st.json(res.projects)
            else:
                st.info("Không phát hiện mục Dự án trong CV.")
        with p_tab4:
            st.code(res.raw_markdown[:6000], language="markdown")

        st.divider()
        a_col1, a_col2, _ = st.columns([1.2, 1.8, 1])
        with a_col1:
            if st.button("⚡ Điền vào Form Hồ Sơ", key="ssot_cv_ocr_apply_profile_btn"):
                merged = dict(st.session_state.get("ssot_form_profile_data", {}))
                merged.update(res.profile)
                st.session_state["ssot_form_profile_data"] = merged
                self._sync_profile_widget_keys(merged)
                st.success("✅ Đã nạp thông tin Hồ sơ vào tab 'Hồ Sơ Cốt Lõi'!")
        with a_col2:
            if st.button("💾 Lưu Toàn Bộ vào SSOT (Profile + Kinh nghiệm + Dự án)", key="ssot_cv_ocr_save_all_btn", type="primary"):
                try:
                    written = ocr_service.persist_to_ssot(
                        res,
                        file_writer=lambda rel, content: self.file_manager.write_content(
                            rel, content, reason="cv_ocr_import"
                        ),
                    )
                    if res.profile:
                        st.session_state["ssot_form_profile_data"] = dict(res.profile)
                        self._sync_profile_widget_keys(res.profile)
                    st.session_state.pop("ssot_loaded_exp_file", None)
                    st.session_state.pop("ssot_loaded_proj_file", None)
                    st.success(f"✅ Đã lưu {len(written)} tệp SSOT: {', '.join(f'`{p}`' for p in written)}")
                    success, stdout, stderr = self.validator.run_validation()
                    st.session_state["ssot_validation_result"] = {
                        "success": success,
                        "stdout": stdout,
                        "stderr": stderr,
                    }
                except Exception as exc:
                    st.error(f"❌ Lỗi khi lưu dữ liệu OCR vào SSOT: {exc}")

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
        subtab_prof, subtab_ocr, subtab_exp, subtab_proj, subtab_raw, subtab_backup, subtab_db = st.tabs([
            "👤 Hồ Sơ Cốt Lõi (Core Profile)",
            "📥 OCR CV Harvard (PDF / Ảnh)",
            "🏢 Kinh Nghiệm (Experience)",
            "💻 Dự Án (Projects)",
            "📄 Chế Độ Chuyên Gia (Raw Markdown)",
            "📦 Sao Lưu & Khôi Phục",
            "🗄️ Đa Hồ Sơ & SQLite Engine",
        ])

        with subtab_prof:
            self._render_core_profile_tab()

        with subtab_ocr:
            self._render_cv_ocr_import_tab()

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
