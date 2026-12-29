#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Career OS Streamlit Application (Production / Daily Driver v2.0)
Coordinator integrating SSOT Manager, Auto CV Compiler, and Interview Prep
with runtime environment telemetry and strict zero-leakage security.
"""

import sys
import json
from pathlib import Path
from typing import Any, Callable, Dict, Optional

# Dynamic root resolution (Strict Zero-Local-Path Policy)
PROJECT_ROOT: Path = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
scripts_dir = PROJECT_ROOT / "scripts"
if str(scripts_dir) not in sys.path:
    sys.path.insert(0, str(scripts_dir))

try:
    import streamlit as st
except ImportError:
    st = None  # type: ignore

try:
    from scripts.core.secret_vault import CompliantSecretVault
    from scripts.core.mcp_server import generate_desktop_mcp_config
    from scripts.core.version import APP_VERSION
    from scripts.core.updater import AutoUpdaterService, UpdateVerificationError, UpdateInfo
except ImportError:
    try:
        from core.secret_vault import CompliantSecretVault
        from core.mcp_server import generate_desktop_mcp_config
        from core.version import APP_VERSION
        from core.updater import AutoUpdaterService, UpdateVerificationError, UpdateInfo
    except ImportError:
        CompliantSecretVault = None  # type: ignore
        generate_desktop_mcp_config = None  # type: ignore
        APP_VERSION = "2.2.1"
        AutoUpdaterService = None  # type: ignore
        UpdateVerificationError = Exception  # type: ignore
        UpdateInfo = None  # type: ignore

try:
    from scripts.ui.shared import get_environment_telemetry
    from scripts.ui.tab_ssot import render_ssot_tab
    from scripts.ui.tab_cv_compiler import render_cv_compiler_tab
    from scripts.ui.tab_interview import render_interview_tab
except ImportError:
    from ui.shared import get_environment_telemetry
    from ui.tab_ssot import render_ssot_tab
    from ui.tab_cv_compiler import render_cv_compiler_tab
    from ui.tab_interview import render_interview_tab


_DEFAULT_ST = object()


class CareerOSApp:
    """
    Top-level Career OS Application Coordinator.
    Implements OOP architecture coordinating the sidebar telemetry and
    the 3 core functional tabs (SSOT Manager, Auto CV Compiler, Interview Prep).
    """

    AI_MODES = [
        "Direct API (BYOK)",
        "Local MCP Server",
        "Zero-API Prompt Bridge",
    ]

    def __init__(
        self,
        st_module: Any = _DEFAULT_ST,
        ssot_renderer: Optional[Callable[[], None]] = None,
        cv_renderer: Optional[Callable[[], None]] = None,
        interview_renderer: Optional[Callable[[], None]] = None,
        telemetry_provider: Optional[Callable[[], Dict[str, Any]]] = None,
        vault: Optional[Any] = None,
        updater: Optional[Any] = None,
    ):
        self.st = st if st_module is _DEFAULT_ST else st_module
        self.ssot_renderer = ssot_renderer or render_ssot_tab
        self.cv_renderer = cv_renderer or render_cv_compiler_tab
        self.interview_renderer = interview_renderer or render_interview_tab
        self.telemetry_provider = telemetry_provider or get_environment_telemetry
        self.vault = (
            vault
            if vault is not None
            else (CompliantSecretVault() if CompliantSecretVault is not None else None)
        )
        self.updater = (
            updater
            if updater is not None
            else (AutoUpdaterService() if AutoUpdaterService is not None else None)
        )
        self.app_version = APP_VERSION

    def configure_page(self) -> None:
        """Configures Streamlit page layout and title."""
        if self.st is None:
            return
        self.st.set_page_config(
            page_title="Career OS",
            layout="wide",
            page_icon="💼",
        )

    def render_sidebar(self, telemetry: Optional[Dict[str, Any]] = None) -> None:
        """
        Renders AI Mode selector, Secret Vault controls, runtime telemetry,
        and LaTeX binary alerts in the sidebar.
        Zero-Leakage Policy: Strictly reports status booleans, never outputs raw secrets or absolute paths.
        """
        if self.st is None:
            return

        telem = telemetry if telemetry is not None else self.telemetry_provider()

        with self.st.sidebar:
            self.st.title("💼 Career OS")
            self.st.caption(f"Personal Career Operating System v{self.app_version}")
            self.st.divider()

            # 0. 1-Click Auto-Updater
            self.st.subheader("🔄 Phiên bản & Cập nhật")
            self.st.markdown(f"**Phiên bản hiện tại:** `v{self.app_version}`")
            if self.st.button("🔍 Kiểm tra cập nhật", key="sidebar_check_update_btn", use_container_width=True):
                if self.updater is not None:
                    with self.st.spinner("Đang kết nối kiểm tra bản phát hành mới..."):
                        u_info = self.updater.check_for_updates()
                        if hasattr(self.st, "session_state"):
                            self.st.session_state["update_info"] = u_info

            # Process cached update state
            cached_update: Optional[Any] = None
            if hasattr(self.st, "session_state"):
                cached_update = self.st.session_state.get("update_info")

            if cached_update is not None:
                if getattr(cached_update, "error", None):
                    self.st.warning(f"⚠️ {cached_update.error}")
                elif getattr(cached_update, "has_update", False):
                    self.st.success(f"🎉 **Đã có bản phát hành mới: v{cached_update.latest_version}**")
                    if getattr(cached_update, "release_notes", None):
                        with self.st.expander("📋 Release Notes", expanded=False):
                            self.st.markdown(cached_update.release_notes)

                    if self.st.button("🚀 Cập nhật ngay (1-Click)", key="sidebar_apply_update_btn", use_container_width=True):
                        if self.updater is not None:
                            prog_bar = self.st.progress(0, text="Bắt đầu tải gói cập nhật...")
                            status_holder = self.st.empty()

                            def progress_callback(downloaded: int, total: int) -> None:
                                if total > 0:
                                    ratio = min(1.0, downloaded / total)
                                    prog_bar.progress(
                                        ratio,
                                        text=f"Đang tải: {downloaded // 1024} KB / {total // 1024} KB ({int(ratio * 100)}%)",
                                    )
                                else:
                                    status_holder.caption(f"Đã tải {downloaded // 1024} KB...")

                            try:
                                status_holder.info("⏳ Đang tải và xác thực chữ ký SHA-256...")
                                downloaded_pkg = self.updater.download_and_verify(
                                    cached_update,
                                    progress_cb=progress_callback,
                                )
                                prog_bar.progress(1.0, text="✅ Xác thực chữ ký SHA-256 thành công!")
                                status_holder.success("✅ Xác thực mã băm SHA-256 thành công!")
                                ok, apply_msg = self.updater.apply_update_and_restart(downloaded_pkg)
                                if ok:
                                    self.st.success(f"🚀 {apply_msg}")
                                else:
                                    self.st.info(f"ℹ️ {apply_msg}")
                            except UpdateVerificationError as uve:
                                status_holder.error(f"❌ Xác thực toàn vẹn thất bại: {uve}")
                            except Exception as err:
                                status_holder.error(f"❌ Lỗi tiến trình cập nhật: {err}")
                else:
                    self.st.info(f"✅ Bạn đang sử dụng phiên bản mới nhất (`v{self.app_version}`).")

            self.st.divider()

            # 1. AI Mode Selector
            self.st.subheader("🤖 AI Runtime Gateway")
            current_mode = self.st.session_state.get("ai_mode", "Direct API (BYOK)")
            mode_idx = self.AI_MODES.index(current_mode) if current_mode in self.AI_MODES else 0
            selected_mode = self.st.selectbox(
                "Chọn chế độ hoạt động:",
                options=self.AI_MODES,
                index=mode_idx,
                key="sidebar_ai_mode_select",
                help="Direct API: gọi Gemini/OpenAI trực tiếp; Local MCP: kết nối qua Model Context Protocol; Zero-API: copy payload ký sang web LLM.",
            )
            self.st.session_state["ai_mode"] = selected_mode

            # If Local MCP Server: provide export/copy JSON configuration
            if selected_mode == "Local MCP Server":
                with self.st.expander("🔌 MCP Configuration (Claude / Cursor / agy)", expanded=True):
                    self.st.caption("Cấu hình MCP stdio cho Desktop AI IDEs:")
                    mcp_conf = (
                        generate_desktop_mcp_config()
                        if generate_desktop_mcp_config is not None
                        else {
                            "mcpServers": {
                                "career-os": {
                                    "command": sys.executable,
                                    "args": ["scripts/core/mcp_server.py"],
                                }
                            }
                        }
                    )
                    mcp_conf_str = json.dumps(mcp_conf, indent=2)
                    self.st.code(mcp_conf_str, language="json")
                    self.st.download_button(
                        label="📥 Xuất cấu hình MCP JSON",
                        data=mcp_conf_str,
                        file_name="career_os_mcp_config.json",
                        mime="application/json",
                        key="sidebar_export_mcp_btn",
                        use_container_width=True,
                    )

            self.st.divider()

            # 2. Secret Vault (OS Keyring / Zero-Leakage)
            self.st.subheader("🔐 Secret Vault (OS Keyring)")
            self.st.caption("Quản lý khóa API trực tiếp qua OS Vault. Không ghi plaintext xuống disk hay .env.")

            # Display Status: strictly "Đã lưu trong OS Vault" or "Chưa cấu hình"
            gemini_in_vault = bool(self.vault.get_secret("GEMINI_API_KEY")) if self.vault else False
            openai_in_vault = bool(self.vault.get_secret("OPENAI_API_KEY")) if self.vault else False
            stitch_in_vault = bool(self.vault.get_secret("STITCH_API_KEY")) if self.vault else False

            st_gemini = "Đã lưu trong OS Vault" if gemini_in_vault else "Chưa cấu hình"
            st_openai = "Đã lưu trong OS Vault" if openai_in_vault else "Chưa cấu hình"
            st_stitch = "Đã lưu trong OS Vault" if stitch_in_vault else "Chưa cấu hình"

            badge_gemini = f"🔒 `GEMINI_API_KEY`: {st_gemini}" if gemini_in_vault else f"⚪ `GEMINI_API_KEY`: {st_gemini}"
            badge_openai = f"🔒 `OPENAI_API_KEY`: {st_openai}" if openai_in_vault else f"⚪ `OPENAI_API_KEY`: {st_openai}"
            badge_stitch = f"🔒 `STITCH_API_KEY`: {st_stitch}" if stitch_in_vault else f"⚪ `STITCH_API_KEY`: {st_stitch}"

            self.st.markdown(badge_gemini)
            self.st.markdown(badge_openai)
            self.st.markdown(badge_stitch)

            # API Key Input
            with self.st.expander("🔑 Cập nhật API Key", expanded=not (gemini_in_vault or openai_in_vault or stitch_in_vault)):
                input_gemini = self.st.text_input(
                    "GEMINI_API_KEY:",
                    type="password",
                    key="vault_input_gemini",
                    placeholder="Nhập khóa Gemini API...",
                )
                input_openai = self.st.text_input(
                    "OPENAI_API_KEY:",
                    type="password",
                    key="vault_input_openai",
                    placeholder="Nhập khóa OpenAI API...",
                )
                input_stitch = self.st.text_input(
                    "STITCH_API_KEY:",
                    type="password",
                    key="vault_input_stitch",
                    placeholder="Nhập khóa Stitch API...",
                )
                if self.st.button("💾 Lưu vào OS Vault", key="vault_save_keys_btn", use_container_width=True):
                    if self.vault is not None:
                        saved = False
                        if input_gemini.strip():
                            self.vault.set_secret("GEMINI_API_KEY", input_gemini.strip())
                            saved = True
                        if input_openai.strip():
                            self.vault.set_secret("OPENAI_API_KEY", input_openai.strip())
                            saved = True
                        if input_stitch.strip():
                            self.vault.set_secret("STITCH_API_KEY", input_stitch.strip())
                            saved = True
                        if saved:
                            self.st.success("✅ Đã lưu khóa vào OS Keyring thành công!")
                            self.st.rerun()

            # Right to Erasure Button
            if self.st.button("🗑️ Xóa toàn bộ Keys (Right to Erasure)", key="vault_wipe_keys_btn", use_container_width=True):
                if self.vault is not None:
                    self.vault.wipe_all_secrets()
                self.st.warning("⚠️ Đã xóa toàn bộ khóa bí mật khỏi Vault & RAM!")
                self.st.rerun()

            self.st.divider()

            # 3. LaTeX Toolchain Status & OS Warning Banner
            self.st.subheader("⚙️ Runtime & LaTeX Telemetry")
            py_ver = telem.get("python_version", sys.version.split()[0])
            os_name = telem.get("os_type", "Unknown")
            self.st.markdown(f"**Hệ điều hành:** `{os_name}` | **Python:** `{py_ver}`")

            latex_tools = [
                ("pdflatex", telem.get("has_pdflatex", False)),
                ("xelatex", telem.get("has_xelatex", False)),
                ("pdfinfo", telem.get("has_pdfinfo", False)),
            ]
            for tool_name, is_present in latex_tools:
                status_text = "Đã nạp" if is_present else "Chưa phát hiện"
                badge = f"✅ `{tool_name}`: {status_text}" if is_present else f"⚠️ `{tool_name}`: {status_text}"
                self.st.markdown(badge)

            # OS-specific LaTeX Missing Warning Banner
            missing_binaries = telem.get("missing_binaries", [])
            if not telem.get("has_pdflatex") or not telem.get("has_pdfinfo") or missing_binaries:
                guide = telem.get("latex_install_guide") or ""
                self.st.error(f"⚠️ **Cảnh báo LaTeX ({os_name}):** Thiếu binary biên dịch ({', '.join(missing_binaries) or 'pdflatex/pdfinfo'}).")
                if guide:
                    with self.st.expander(f"📋 Hướng dẫn cài đặt ({os_name})", expanded=False):
                        self.st.markdown(guide)

            self.st.divider()
            self.st.caption("Zero-Leakage & SSOT Verified Architecture")

    def render_main(self) -> None:
        """Renders the 3 main workspace tabs."""
        if self.st is None:
            return

        tab_titles = ["SSOT Manager", "Auto CV Compiler", "Interview Prep"]
        tabs = self.st.tabs(tab_titles)

        with tabs[0]:
            self.ssot_renderer()

        with tabs[1]:
            self.cv_renderer()

        with tabs[2]:
            self.interview_renderer()

    def run(self) -> None:
        """
        Executes complete application rendering pipeline.
        Defensively checks for Streamlit availability in headless test environments.
        """
        if self.st is None:
            raise RuntimeError(
                "Streamlit is not installed in the runtime environment. "
                "Please install it via 'pip install -r requirements.txt' or execute via 'streamlit run ui_app.py'."
            )

        self.configure_page()
        self.render_sidebar()
        self.render_main()


def main() -> None:
    """Main CLI / Streamlit entry point."""
    if st is None:
        print("[ERROR] Streamlit is not installed. Please install dependencies via 'pip install -r requirements.txt'.")
        print("To launch the Career OS interface: streamlit run ui_app.py")
        sys.exit(1)
    app = CareerOSApp()
    app.run()


if __name__ == "__main__":
    main()
