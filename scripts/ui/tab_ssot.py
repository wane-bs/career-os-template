#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Single Source of Truth (SSOT) Manager Tab (Career OS Architecture v2.0 - OOP)
Provides UI capabilities for:
- Browsing and editing Markdown metadata in metadata/core/ and metadata/portfolio/
- Executing SSOT Sentinel verification with expandable telemetry output
- Dispatching natural-language achievements to DSPy ReAct Update Engine
"""

import sys
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

try:
    import streamlit as st
except ImportError:
    st = None  # type: ignore

try:
    from scripts.core.stage_token import StageTokenManager
    from scripts.core.secret_vault import CompliantSecretVault
except ImportError:
    try:
        from core.stage_token import StageTokenManager
        from core.secret_vault import CompliantSecretVault
    except ImportError:
        StageTokenManager = None  # type: ignore
        CompliantSecretVault = None  # type: ignore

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
        """
        Scans and returns all Markdown files (*.md and *.template.md)
        for the given category. Returned paths are relative to project_root.
        """
        categories = self.get_categories()
        target_subpath = categories.get(category_name, Path("metadata")) if category_name else Path("metadata")

        target_dir = self.project_root / target_subpath
        if not target_dir.exists():
            return []

        results: List[Path] = []
        if target_subpath == Path("metadata"):
            # Scan metadata/core and metadata/portfolio explicitly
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

    def write_content(self, rel_path: Path, content: str) -> bool:
        """Writes file content safely using safe_write_text."""
        return safe_write_text(rel_path, content)


class SSOTValidationController:
    """Manages SSOT integrity audits and sentinel execution."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or PROJECT_ROOT).resolve()

    def run_validation(self) -> Tuple[bool, str, str]:
        """
        Executes scripts/validate_ssot.py via safe process runner.
        Returns: (success: bool, stdout: str, stderr: str)
        """
        script_path = Path("scripts/validate_ssot.py")
        return run_script_safe(script_path, cwd=self.project_root)


class SSOTReActController:
    """Manages DSPy ReAct updates and offline/online routing."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or PROJECT_ROOT).resolve()

    def get_api_key_status(self) -> bool:
        """Checks whether GEMINI_API_KEY is configured in runtime environment."""
        telemetry = get_environment_telemetry()
        api_status = telemetry.get("api_keys_status", {})
        return bool(api_status.get("GEMINI_API_KEY", False))

    def run_react_update(
        self, user_input: str, dry_run: bool = False
    ) -> Tuple[bool, str, str]:
        """
        Executes scripts/react_update_engine.py with candidate update text.
        Returns: (success: bool, stdout: str, stderr: str)
        """
        script_path = Path("scripts/react_update_engine.py")
        args = ["--input", user_input]
        if dry_run:
            args.append("--dry-run")
        return run_script_safe(script_path, args=args, cwd=self.project_root)


class SSOTTabController:
    """Master UI Controller coordinating SSOT editing, verification, and updates."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or PROJECT_ROOT).resolve()
        self.file_manager = SSOTFileManager(self.project_root)
        self.validator = SSOTValidationController(self.project_root)
        self.react_controller = SSOTReActController(self.project_root)
        self.token_mgr = StageTokenManager() if StageTokenManager is not None else None

    def _render_header(self) -> None:
        """Renders header banner and operational guidelines."""
        st.header("🗃️ Single Source of Truth (SSOT) Manager")
        st.caption(
            "Trung tâm kiểm soát và chuẩn hóa dữ liệu lý lịch gốc (Ground Truth). "
            "Mọi thay đổi tại đây được đối chiếu tự động bởi SSOT Sentinel để ngăn ngừa hallucination."
        )

    def _render_validation_section(self) -> None:
        """Renders SSOT validation trigger, metrics, stage token chain, and expandable log."""
        st.subheader("🛡️ Kiểm Định Toàn Vẹn SSOT (Sentinel Audit)")
        st.markdown(
            "Thực thi `scripts/validate_ssot.py` để kiểm tra toàn diện tính toàn vẹn cú pháp, "
            "bằng chứng định lượng và phòng chống rò rỉ dữ liệu cá nhân."
        )

        # Stage Token Chain visual status bar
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
                    # Issue cryptographic S0 StageToken anchoring validated SSOT state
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
                st.success("✅ Toàn bộ dữ liệu SSOT đã vượt qua kiểm định thành công! Không có rò rỉ dữ liệu hoặc lỗi hallucination.")
            else:
                st.error("❌ Phát hiện lỗi trong kiểm định SSOT Sentinel. Vui lòng kiểm tra chi tiết bên dưới.")

            with st.expander("Chi tiết kiểm định SSOT Sentinel", expanded=not success):
                log_text = stdout
                if stderr:
                    log_text = f"{stdout}\n\n[STDERR]:\n{stderr}"
                st.code(log_text.strip() or "Không có log đầu ra.", language="text")

    def _render_file_editor_section(self) -> None:
        """Renders file browsing and in-place Markdown editor."""
        st.subheader("📁 Duyệt & Chỉnh Sửa Tệp Hồ Sơ (SSOT Editor)")
        st.markdown(
            "Xem và chỉnh sửa trực tiếp các tệp Markdown trong `metadata/core/` và `metadata/portfolio/`. "
            "Tất cả các thao tác lưu tệp đều được kiểm tra an toàn chống path traversal."
        )

        categories = self.file_manager.get_categories()
        col_cat, col_file = st.columns([1, 2])

        with col_cat:
            selected_category = st.selectbox(
                "Chọn phân loại danh mục:",
                options=list(categories.keys()),
                key="ssot_category_select",
            )

        files = self.file_manager.list_markdown_files(selected_category)
        file_options = [str(f) for f in files]

        with col_file:
            if not file_options:
                st.selectbox(
                    "Chọn tệp Markdown:",
                    options=["[Không tìm thấy tệp]"],
                    key="ssot_file_select",
                    disabled=True,
                )
                selected_file = None
            else:
                selected_file = st.selectbox(
                    "Chọn tệp Markdown để xem / chỉnh sửa:",
                    options=file_options,
                    key="ssot_file_select",
                )

        if selected_file and selected_file != "[Không tìm thấy tệp]":
            # Synchronize session state content on file switch
            if (
                "ssot_active_file" not in st.session_state
                or st.session_state["ssot_active_file"] != selected_file
            ):
                st.session_state["ssot_active_file"] = selected_file
                try:
                    loaded_content = self.file_manager.read_content(Path(selected_file))
                except Exception as e:
                    loaded_content = f"Lỗi đọc tệp: {e}"
                st.session_state["ssot_content_area"] = loaded_content

            st.text_area(
                label=f"Nội dung tệp (`{selected_file}`):",
                height=350,
                key="ssot_content_area",
            )

            btn_save_col, btn_reload_col, _ = st.columns([1, 1, 3])
            with btn_save_col:
                if st.button("💾 Lưu tệp", key="ssot_save_btn", type="primary"):
                    content_to_save = st.session_state.get("ssot_content_area", "")
                    try:
                        self.file_manager.write_content(Path(selected_file), content_to_save)
                        st.success(f"✅ Đã lưu tệp thành công: {selected_file}")
                    except Exception as e:
                        st.error(f"❌ Lỗi khi lưu tệp: {e}")

            with btn_reload_col:
                if st.button("🔄 Tải lại từ đĩa", key="ssot_reload_btn"):
                    try:
                        fresh_content = self.file_manager.read_content(Path(selected_file))
                        st.session_state["ssot_content_area"] = fresh_content
                        st.info(f"🔄 Đã tải lại nội dung gốc từ đĩa.")
                        if hasattr(st, "rerun"):
                            st.rerun()
                    except Exception as e:
                        st.error(f"❌ Lỗi khi tải lại tệp: {e}")

    def _render_react_section(self) -> None:
        """Renders Smart ReAct update form and execution trace display."""
        st.subheader("🤖 Cập Nhật Thông Minh (DSPy ReAct Update Engine)")
        st.markdown(
            "Nhập mô tả thành tích, kinh nghiệm hoặc dự án mới bằng ngôn ngữ tự nhiên. "
            "Động cơ ReAct sẽ phân loại ý định (Intent), tạo cấu trúc YAML Frontmatter và xác thực toàn vẹn SSOT."
        )

        has_gemini = self.react_controller.get_api_key_status()
        if has_gemini:
            st.info("🟢 **Gemini API Key:** Đã kích hoạt trong môi trường. DSPy ReAct Update Engine sẽ tận dụng LLM trực tuyến để nâng cao ngữ nghĩa.")
        else:
            st.info(
                "ℹ️ **Chế độ ReAct Ngoại tuyến Xác định (Deterministic Offline ReAct):** Đang hoạt động.\n\n"
                "Động cơ phân tích cú pháp và phân loại ý định (Intent Classifier) hoạt động hoàn toàn tự chủ mà không cần API key.\n\n"
                "💡 *Hướng dẫn cấu hình*: Nếu muốn kích hoạt suy luận LLM trực tuyến, hãy thêm khóa `GEMINI_API_KEY=your_key_here` "
                "vào tệp `.env` tại thư mục gốc của dự án hoặc biến môi trường hệ thống."
            )

        user_input = st.text_area(
            label="Mô tả cập nhật mới (Ngôn ngữ tự nhiên):",
            placeholder="Ví dụ: Tham gia phát triển hệ thống giao dịch tại TechCorp từ 06/2024 đến 12/2024, xây dựng pipeline ETL dữ liệu xử lý 50k bản ghi/giây...",
            height=120,
            key="ssot_react_input",
        )

        col_dry, col_btn = st.columns([1, 2])
        with col_dry:
            dry_run = st.checkbox("Chế độ chạy thử mô phỏng (Dry-Run)", value=True, key="ssot_react_dry_run")
        with col_btn:
            submit_react = st.button("🚀 Thực thi ReAct Update", key="ssot_react_btn", type="primary")

        if submit_react:
            cleaned_input = user_input.strip()
            if not cleaned_input:
                st.warning("⚠️ Vui lòng nhập nội dung mô tả trước khi thực thi ReAct Update.")
            else:
                with st.spinner("Đang thực thi ReAct Loop..."):
                    success, stdout, stderr = self.react_controller.run_react_update(
                        cleaned_input, dry_run=dry_run
                    )
                    st.session_state["ssot_react_result"] = {
                        "success": success,
                        "stdout": stdout,
                        "stderr": stderr,
                    }

        if "ssot_react_result" in st.session_state:
            react_res = st.session_state["ssot_react_result"]
            if react_res["success"]:
                st.success("✅ ReAct Update Engine đã thực thi thành công!")
                st.markdown("#### 📋 Nhật Ký Thực Thi (Execution Trace & Canned Response):")
                st.code(react_res["stdout"], language="markdown")
            else:
                st.error("❌ ReAct Update Engine gặp lỗi khi thực thi:")
                err_detail = react_res["stderr"] if react_res["stderr"] else react_res["stdout"]
                st.code(err_detail, language="text")

    def render(self) -> None:
        """Renders the complete SSOT Manager Tab."""
        if st is None:
            print("[INFO] Streamlit is not installed in the runtime environment. Skipping UI render.")
            return

        self._render_header()
        st.divider()

        self._render_validation_section()
        st.divider()

        self._render_file_editor_section()
        st.divider()

        self._render_react_section()


def render_ssot_tab() -> None:
    """Entry point for Career OS SSOT Manager Tab."""
    controller = SSOTTabController()
    controller.render()
