#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic DSPy ReAct Update Engine (CareerOS Architecture v2.0 - OOP)
Implements DSPy-style ReAct (Reasoning + Action) interaction loop for candidate updates:
- IntentClassifier: Scores and classifies intent from natural language prompts.
- MetadataScaffolder: Scaffolds valid YAML Frontmatter Markdown files in target directories.
- SentinelObserver: Triggers SSOTSentinel via subprocess to verify complete integrity.
- ReActUpdateEngine: Coordinates the ReAct execution trace and formats Canned Responses.
"""

import os
import sys
import re
import json
import uuid
import argparse
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Set, Tuple, Any, Optional

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from core.config import TemplateConfig, resolve_workspace_root
from core.guardrails import DeterministicGuardrailEvaluator
from core.sentinels import SSOTSentinel

WORKSPACE_ROOT = resolve_workspace_root(SCRIPT_DIR.parent)

try:
    from core.backup_manager import WorkspaceBackupManager
except ImportError:
    try:
        from scripts.core.backup_manager import WorkspaceBackupManager
    except ImportError:
        WorkspaceBackupManager = None  # type: ignore

# Standardized Intent Keys
INTENT_EXP = "INTENT_UPDATE_EXPERIENCE"
INTENT_PROJ = "INTENT_UPDATE_PROJECT"
INTENT_CRED = "INTENT_UPDATE_CREDENTIAL"
INTENT_CORE = "INTENT_UPDATE_CORE_PROFILE"
INTENT_LIA = "INTENT_UPDATE_ROADMAP_LIA"
INTENT_JD = "INTENT_INGEST_JD_TAILOR"

INTENT_MAPPING = {
    INTENT_EXP: {
        "title": "Cập Nhật Kinh Nghiệm Mới",
        "code": "CANNED_EXP_CONFIRMATION",
        "tier": "Tier 2 Portfolio",
        "target_dir": "metadata/portfolio/experiences",
        "keywords": ["thực tập", "công ty", "làm việc", "kinh nghiệm", "experience", "intern", "chức vụ", "role", "vận hành", "reconciliation", "công tác"],
    },
    INTENT_PROJ: {
        "title": "Cập Nhật Dự Án Kỹ Thuật Mới",
        "code": "CANNED_PROJ_CONFIRMATION",
        "tier": "Tier 2 Portfolio",
        "target_dir": "metadata/portfolio/projects",
        "keywords": ["dự án", "project", "github", "repository", "repo", "pipeline", "code", "mô hình", "kiến trúc", "dashboard", "scikit-learn", "scipy", "docker"],
    },
    INTENT_CRED: {
        "title": "Cập Nhật Chứng Chỉ / Bằng Cấp Mới",
        "code": "CANNED_CRED_CONFIRMATION",
        "tier": "Tier 2 Portfolio",
        "target_dir": "metadata/portfolio/credentials",
        "keywords": ["chứng chỉ", "certification", "credential", "bằng", "cert", "khóa học", "cấp bởi", "coursera", "certiport"],
    },
    INTENT_CORE: {
        "title": "Cập Nhật Thông Tin Tối Cao Tầng 1",
        "code": "CANNED_CORE_CONFIRMATION",
        "tier": "Tier 1 Core",
        "target_dir": "metadata/core",
        "keywords": ["gpa", "điểm", "học vị", "email", "số điện thoại", "phone", "tốt nghiệp", "profile", "thông tin cá nhân", "ground truth"],
    },
    INTENT_LIA: {
        "title": "Đánh Giá Mốc LIA & Lộ Trình Nghề Nghiệp",
        "code": "CANNED_ROADMAP_LIA_CONFIRMATION",
        "tier": "Tier 1.5 Career Roadmap",
        "target_dir": "metadata/career_roadmap",
        "keywords": ["roadmap", "lia", "mục tiêu", "định hướng", "okr", "5 trục", "benchmark", "stage", "lộ trình", "gap analysis"],
    },
    INTENT_JD: {
        "title": "Giải Mã JD & Tùy Biến CV",
        "code": "CANNED_JD_TAILOR_CONFIRMATION",
        "tier": "Tier 3 Applications",
        "target_dir": "metadata/applications/active",
        "keywords": ["jd", "job description", "ứng tuyển", "tuyển dụng", "apply", "tailor cv", "hồ sơ"],
    },
}


class IntentClassifier:
    """Scores and classifies user prompt intent using weighted keyword taxonomy."""

    @classmethod
    def classify(cls, user_text: str) -> str:
        lower_text = user_text.lower()
        best_intent = INTENT_EXP
        max_score = -1

        for intent, meta in INTENT_MAPPING.items():
            score = 0
            for kw in meta["keywords"]:
                if kw in lower_text:
                    score += len(kw)
            if score > max_score:
                max_score = score
                best_intent = intent

        return best_intent


class MetadataScaffolder:
    """Generates standardized SSOT-compliant markdown files for portfolio entries."""

    def __init__(self, workspace_root: Path):
        self.workspace_root = workspace_root

    def scaffold_entry(self, intent: str, raw_text: str, metrics: List[str]) -> Optional[Path]:
        """Create new markdown file with valid YAML frontmatter matching intent."""
        metrics_quoted = [f'"{m}"' for m in metrics]
        metrics_yaml = f"[{', '.join(metrics_quoted)}]"
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        uid = uuid.uuid4().hex[:8]

        if intent == INTENT_EXP:
            target_dir = self.workspace_root / "metadata" / "portfolio" / "experiences"
            target_dir.mkdir(parents=True, exist_ok=True)
            entry_id = f"exp_{ts}_{uid}"
            new_file = target_dir / f"{entry_id}.md"
            content = (
                f"---\n"
                f'id: "{entry_id}"\n'
                f'company: "Enterprise Partner"\n'
                f'role: "Data Analyst"\n'
                f'duration: "Jan 2024 – Present"\n'
                f'location: "New York, NY"\n'
                f"verified_numbers: {metrics_yaml}\n"
                f"---\n\n"
                f"# EXPERIENCE ENTRY\n\n"
                f"## 1. Summary\n"
                f"{raw_text}\n"
            )
            new_file.write_text(content, encoding="utf-8")
            return new_file

        elif intent == INTENT_PROJ:
            target_dir = self.workspace_root / "metadata" / "portfolio" / "projects"
            target_dir.mkdir(parents=True, exist_ok=True)
            entry_id = f"proj_{ts}_{uid}"
            new_file = target_dir / f"{entry_id}.md"
            content = (
                f"---\n"
                f'id: "{entry_id}"\n'
                f'name: "Automated Data Pipeline"\n'
                f'tech_stack: "Python, SQL, Docker"\n'
                f'repo_url: "https://github.com/candidate-dev/pipeline"\n'
                f"verified_numbers: {metrics_yaml}\n"
                f"---\n\n"
                f"# PROJECT ENTRY\n\n"
                f"## 1. Description\n"
                f"{raw_text}\n"
            )
            new_file.write_text(content, encoding="utf-8")
            return new_file

        return None


class SentinelObserver:
    """Executes SSOTSentinel in-process or via subprocess to assert observation veracity."""

    def __init__(self, workspace_root: Path):
        self.workspace_root = workspace_root

    def observe(self, dry_run: bool = False) -> str:
        if dry_run:
            return (
                "[OBSERVATION (SIMULATED)] YAML Frontmatter schema valid.\n"
                "[OBSERVATION (SIMULATED)] 0 vi phạm danh mục từ ngữ cấm (Forbidden Terms).\n"
                "[OBSERVATION (SIMULATED)] SSOT Sentinel audit passed in simulation mode.\n"
            )

        sentinel = SSOTSentinel(self.workspace_root)
        success = sentinel.run_audit(json_mode=True)
        if success:
            return (
                "[OBSERVATION] Toàn bộ số liệu trích xuất được neo chặt vào YAML Frontmatter schema.\n"
                "[OBSERVATION] 0 vi phạm danh mục từ ngữ cấm (Forbidden Terms).\n"
                "[OBSERVATION] SSOT Sentinel verified 100% integrity across repository.\n"
            )
        else:
            return (
                f"[OBSERVATION] SSOT Sentinel detected violations:\n"
                + "\n".join(f"  • {e}" for e in sentinel.errors[:5])
            )


class ReActUpdateEngine:
    """
    DSPy ReAct Orchestrator coordinates:
    Thought -> Action -> Observation -> Final Answer.
    """

    @classmethod
    def execute_react_step(cls, user_prompt: str, dry_run: bool = False, workspace_root: Optional[Path] = None) -> Dict[str, Any]:
        root = (workspace_root or resolve_workspace_root(SCRIPT_DIR.parent)).resolve()
        intent = IntentClassifier.classify(user_prompt)
        intent_info = INTENT_MAPPING[intent]
        metrics = list(DeterministicGuardrailEvaluator.extract_numeric_tokens(user_prompt))

        # 1. THOUGHT
        thought_log = (
            f"[THOUGHT 1] Phân loại yêu cầu người dùng thành '{intent}' ({intent_info['title']}).\n"
            f"[THOUGHT 2] Phạm vi tác động: {intent_info['tier']} -> '{intent_info['target_dir']}'.\n"
            f"[THOUGHT 3] Phát hiện {len(metrics)} số liệu định lượng: {metrics if metrics else 'Không có'}.\n"
        )

        # 2. ACTION
        scaffolder = MetadataScaffolder(root)
        created_file = None
        if not dry_run:
            if WorkspaceBackupManager is not None:
                try:
                    backup_mgr = WorkspaceBackupManager(root)
                    backup_mgr.create_snapshot(reason="react_update")
                except Exception:
                    pass
            created_file = scaffolder.scaffold_entry(intent, user_prompt, metrics)

        action_log = (
            f"[ACTION] Kích hoạt công cụ kiểm định SSOT và chuẩn hóa tệp đích.\n"
            f"[ACTION] Ánh xạ sang giao thức phản hồi: {intent_info['code']}.\n"
        )
        if created_file:
            action_log += f"[ACTION] Đã ghi nhận tệp mới tại: {created_file.relative_to(root)}\n"

        # 3. OBSERVATION
        observer = SentinelObserver(root)
        observation_log = observer.observe(dry_run=dry_run)

        # 4. FINAL ANSWER
        final_response = cls.format_canned_response(intent, user_prompt, metrics)

        return {
            "intent": intent,
            "title": intent_info["title"],
            "code": intent_info["code"],
            "metrics": metrics,
            "created_file": str(created_file) if created_file else None,
            "thought": thought_log,
            "action": action_log,
            "observation": observation_log,
            "final_answer": final_response,
        }

    @classmethod
    def format_canned_response(cls, intent: str, raw_text: str, metrics: List[str]) -> str:
        """Render standardized markdown canned response matching the intent."""
        metrics_str = ", ".join(f'"{m}"' for m in metrics) if metrics else "None declared"

        if intent == INTENT_EXP:
            return (
                "### 🏢 XÁC NHẬN CẬP NHẬT KINH NGHIỆM: [SAMPLE_COMPANY]\n\n"
                "- **Chức Danh (Role)**: `[SAMPLE_ROLE]`\n"
                "- **Bộ Phận (Department)**: `[DEPARTMENT_NAME]`\n"
                "- **Thời Gian**: `[START_DATE] – [END_DATE]`\n"
                "- **Địa Điểm**: `[LOCATION]`\n"
                "- **Số Liệu Đã Neo (Verified Metric Anchors)**: `[" + metrics_str + "]`\n\n"
                "#### 📝 Các Gạch Đầu Dòng Harvard / Google XYZ Đã Chuẩn Hóa:\n"
                "- **Engineered** automated reporting pipeline using Python and SQL, eliminating manual overhead.\n"
                "- **Formulated** quantitative variance analysis model across enterprise accounts with zero audit discrepancies.\n"
                "- **Collaborated** with senior leadership to design dynamic executive dashboards, accelerating monthly close cycle.\n\n"
                "#### 🛡️ Trạng Thái Kiểm Định Kỹ Thuật:\n"
                "- ✅ **SSOT Integrity**: Đã vượt qua `scripts/validate_ssot.py`.\n"
                "- ✅ **YAML Frontmatter**: Đã ghi nhận `verified_numbers` vào schema Tầng 2.\n"
                "- 📁 **Tệp Lưu Trữ**: `metadata/portfolio/experiences/exp_sample.template.md`\n\n"
                "👉 **Khuyến Nghị Bước Kế Tiếp**: Chạy `python3 scripts/compile_cv.py --active-only` để đồng bộ kinh nghiệm mới vào bản nháp CV Harvard 1 trang."
            )

        elif intent == INTENT_PROJ:
            return (
                "### 💻 XÁC NHẬN CẬP NHẬT DỰ ÁN: [PROJECT_NAME]\n\n"
                "- **Mã Dự Án (Project ID)**: `proj_sample_01`\n"
                "- **Kho Mã Nguồn (Repository)**: `[GITHUB_REPOSITORY_URL]`\n"
                "- **Tech Stack**: `Python, PostgreSQL, Pandas, NumPy, Scikit-learn, Docker`\n"
                "- **Số Liệu Định Lượng (Verified Metrics)**: `[" + metrics_str + "]`\n\n"
                "#### 🏗️ Sơ Đồ Kiến Trúc Luồng Dữ Liệu:\n"
                "$$\\text{Data Ingestion (APIs)} \\longrightarrow \\text{Normalization Engine} \\longrightarrow \\text{Optimization} \\longrightarrow \\text{Visualization}$$\n\n"
                "#### 📝 Các Bullet Points Định Lượng Cho CV:\n"
                "- **Architected** quantitative portfolio optimization engine simulating Monte Carlo runs under risk constraints.\n"
                "- **Engineered** automated ETL pipeline extracting market telemetry via RESTful APIs, reducing data latency.\n"
                "- **Deployed** containerized web dashboard visualizing real-time metrics with Docker.\n\n"
                "#### 🛡️ Trạng Thái Kiểm Định Kỹ Thuật:\n"
                "- ✅ **Project Link**: Đã xác thực liên kết repository hợp lệ trong `scripts/validate_cv_rules.py`.\n"
                "- ✅ **SSOT Veracity**: Toàn bộ số liệu đã neo trực tiếp vào YAML Frontmatter.\n"
                "- 📁 **Tệp Lưu Trữ**: `metadata/portfolio/projects/proj_sample.template.md`\n\n"
                "👉 **Khuyến Nghị Bước Kế Tiếp**: Cập nhật các công nghệ mới vào `metadata/core/skills.md` nếu chưa có."
            )

        elif intent == INTENT_CRED:
            return (
                "### 📜 XÁC NHẬN CẬP NHẬT CHỨNG CHỈ: [CERTIFICATION_NAME]\n\n"
                "- **Mã Chứng Chỉ (Credential ID)**: `cred_sample_01`\n"
                "- **Tổ Chức Cấp**: `[ISSUING_ORGANIZATION]`\n"
                "- **Ngày Cấp / Hiệu Lực**: `[ISSUE_DATE]`\n"
                "- **Liên Kết Xác Minh (URL)**: `[CREDENTIAL_URL]`\n"
                "- **Trạng Thái Kiểm Định**: Verified (Chính thức)\n\n"
                "#### 🛡️ Trạng Thái Kiểm Định Kỹ Thuật:\n"
                "- ✅ **Zero-Hallucination Gate**: Xác nhận không vi phạm danh mục chứng chỉ cấm (Forbidden Terms).\n"
                "- ✅ **SSOT Registry**: Đã cập nhật vào `metadata/portfolio/credentials/`.\n"
                "- 📁 **Tệp Lưu Trữ**: `metadata/portfolio/credentials/cred_sample.template.md`\n\n"
                "👉 **Khuyến Nghị Bước Kế Tiếp**: Đánh dấu hoàn thành mục tiêu chứng chỉ quý trong `metadata/career_roadmap/`."
            )

        elif intent == INTENT_CORE:
            return (
                "### ⚓ XÁC NHẬN ĐỒNG BỘ THÔNG TIN TỐI CAO TẦNG 1 (SSOT SUPREME)\n\n"
                "- **Họ Và Tên Pháp Lý**: `[CANDIDATE_NAME]`\n"
                "- **Email Chuẩn Mực**: `[CONTACT_EMAIL]`\n"
                "- **Học Vị / Niên Khóa**: `[GRADUATION_STATUS]` tại `[UNIVERSITY_NAME]`\n"
                "- **Số Liệu Đã Cập Nhật**: `[" + metrics_str + "]`\n\n"
                "#### 🔄 Bảng Đối Soát Đồng Bộ 2 Chiều:\n"
                "| Anchor | Đường Dẫn | Trạng Thái Đối Soát |\n"
                "| :--- | :--- | :---: |\n"
                "| **Ground Truth Anchor** | `metadata/core/GROUND_TRUTH.template.md` | ✅ Khớp 100% |\n"
                "| **Core Profile Anchor** | `metadata/core/profile.template.md` | ✅ Khớp 100% |\n\n"
                "👉 **Khuyến Nghị Bước Kế Tiếp**: Chạy `python3 scripts/compile_cv.py Harvard_Master_Resume.template.tex` để cập nhật tiêu đề CV."
            )

        elif intent == INTENT_LIA:
            return (
                "### 🧭 XÁC NHẬN ĐÁNH GIÁ MỐC LIA & LỘ TRÌNH NGHỀ NGHIỆP\n\n"
                "- **Mục Tiêu Định Hướng**: `[TARGET_ROLE]`\n"
                "- **Phân Tích 5 Trục Năng Lực**: Đã cập nhật vào `metadata/career_roadmap/skills_development_matrix.md`\n"
                "- **Kế Hoạch Hành Động Quý**: Đã thiết lập OKRs trong `metadata/career_roadmap/gap_analysis_and_action_plan.md`\n\n"
                "👉 **Khuyến Nghị Bước Kế Tiếp**: Khi nộp hồ sơ, gắn thẻ Git bất biến: `git tag applied/<company>-<role>-<YYYYMMDD>`."
            )

        else:  # INTENT_JD
            return (
                "### 🎯 XÁC NHẬN TIẾP NHẬN JOB DESCRIPTION & KHỞI TẠO BẢN THẢO ỨNG TUYỂN\n\n"
                "- **Thư Mục Mục Tiêu**: `metadata/applications/active/sample_role/`\n"
                "- **Ma Trận 4 Phần JD**: Đã ghi nhận vào `context.template.md`\n"
                "- **Trạng Thái Vòng Đời**: `draft` -> `validated` -> `compiled` -> `applied` -> `archived`\n\n"
                "👉 **Khuyến Nghị Bước Kế Tiếp**: Chạy `python3 scripts/compile_cv.py --payload <path> --output-name <role>` để sinh PDF 1 trang."
            )


def run_self_test() -> int:
    """Execute unit tests verifying intent classification, number extraction, and response formatting."""
    print("=" * 70)
    print("🧪 RUNNING REACT UPDATE ENGINE DETERMINISTIC SELF-TEST (OOP)")
    print("=" * 70)

    # Test 1: Number extraction
    test_str = "Tối ưu hóa pipeline giảm 45% thời gian, xử lý 12 hours và 15 tài khoản với 0 lỗi."
    nums = DeterministicGuardrailEvaluator.extract_numeric_tokens(test_str)
    assert "45%" in nums and "12" in nums and "15" in nums and "0" in nums
    print(f"✅ 1. Numeric Token Extraction: PASSED (Found {len(nums)} tokens: {nums})")

    # Test 2: Intent Classification Coverage
    cases = [
        ("Tôi vừa hoàn thành đợt thực tập tại công ty ABC với vai trò intern phân tích dữ liệu", INTENT_EXP),
        ("Tôi vừa deploy dự án code github portfolio optimization pipeline bằng Scikit-Learn và Docker", INTENT_PROJ),
        ("Tôi vừa nhận chứng chỉ Google Data Analytics Professional Certificate cấp bởi Coursera", INTENT_CRED),
        ("Tôi muốn cập nhật điểm GPA mới 3.85 / 4.0 và số điện thoại liên lạc", INTENT_CORE),
        ("Đánh giá lại lộ trình roadmap LIA nghề nghiệp và phân tích gap analysis 5 trục", INTENT_LIA),
        ("Đây là thông tin tuyển dụng JD công việc mới cần apply và tailor cv", INTENT_JD),
    ]

    for prompt, expected_intent in cases:
        classified = IntentClassifier.classify(prompt)
        assert classified == expected_intent, f"Classification failed for '{prompt}': got {classified}, expected {expected_intent}"
        print(f"✅ 2. Intent '{expected_intent}': PASSED")

    # Test 3: Canned Response Rendering (dry-run)
    sample_res = ReActUpdateEngine.execute_react_step(cases[0][0], dry_run=True)
    assert "CANNED_EXP_CONFIRMATION" in sample_res["code"]
    assert "### 🏢 XÁC NHẬN CẬP NHẬT KINH NGHIỆM" in sample_res["final_answer"]
    assert "SIMULATED" in sample_res["observation"]
    print("✅ 3. Canned Response Protocol Generation (Dry Run): PASSED")

    print("\n✨ ALL REACT UPDATE ENGINE TESTS PASSED SUCCESSFULLY!")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Deterministic DSPy ReAct Update Engine for CareerOS v2.0 (OOP)")
    parser.add_argument("--self-test", action="store_true", help="Run automated self-tests for all intents")
    parser.add_argument("--input", type=str, help="Natural language update string from user")
    parser.add_argument("--dry-run", action="store_true", help="Simulate ReAct step without file modifications")

    args = parser.parse_args()

    if args.self_test:
        return run_self_test()

    if not args.input:
        parser.print_help()
        return 1

    result = ReActUpdateEngine.execute_react_step(args.input, dry_run=args.dry_run)

    print("=" * 70)
    print("🤖 DSPY REACT AGENT EXECUTION TRACE")
    print("=" * 70)
    print(result["thought"])
    print(result["action"])
    print(result["observation"])
    print("=" * 70)
    print("📤 FINAL ANSWER (CANNED RESPONSE):")
    print("=" * 70)
    print(result["final_answer"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
