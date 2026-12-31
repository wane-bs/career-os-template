#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Interview Preparation & Technical Drills Module (Career OS Architecture v2.0)
Provides interactive STAR behavioral drill generation, tech stack deep-dives,
role deliverable planning, and persistent note taking.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import streamlit as st
except ImportError:
    st = None

_FALLBACK_ROOT: Path = Path(__file__).resolve().parent.parent.parent

try:
    from scripts.core.config import (
        resolve_workspace_root,
        resolve_active_profile_root,
        parse_yaml_frontmatter as _core_parse_yaml_frontmatter,
    )
except ImportError:
    try:
        from core.config import (
            resolve_workspace_root,
            resolve_active_profile_root,
            parse_yaml_frontmatter as _core_parse_yaml_frontmatter,
        )
    except ImportError:
        resolve_workspace_root = None  # type: ignore
        resolve_active_profile_root = None  # type: ignore
        _core_parse_yaml_frontmatter = None  # type: ignore

try:
    from scripts.ui.shared import (
        PROJECT_ROOT,
        UIConfigManager,
        SafeStorageAdapter,
        resolve_active_profile_root as _shared_resolve_active_profile_root,
        get_environment_telemetry,
        list_active_applications,
        safe_read_text,
        safe_write_text,
    )
except ImportError:
    from ui.shared import (
        PROJECT_ROOT,
        UIConfigManager,
        SafeStorageAdapter,
        resolve_active_profile_root as _shared_resolve_active_profile_root,
        get_environment_telemetry,
        list_active_applications,
        safe_read_text,
        safe_write_text,
    )

if resolve_workspace_root is None:
    def resolve_workspace_root(fallback_root: Optional[Path] = None) -> Path:  # type: ignore
        return (fallback_root or PROJECT_ROOT).resolve()

if resolve_active_profile_root is None:
    resolve_active_profile_root = _shared_resolve_active_profile_root  # type: ignore


@dataclass
class ParsedApplicationContext:
    """Holds parsed context metadata and payload attributes for interview preparation."""

    company: str = "Target Company"
    role: str = "Candidate Role"
    status: str = "draft"
    ats_keywords: List[str] = field(default_factory=list)
    professional_summary: str = ""
    experiences: List[Dict[str, Any]] = field(default_factory=list)
    projects: List[Dict[str, Any]] = field(default_factory=list)
    metrics: List[str] = field(default_factory=list)
    has_payload: bool = False
    payload_error: Optional[str] = None
    jd_deliverables: List[str] = field(default_factory=list)


class ApplicationContextParser:
    """Parses application metadata, JD matrix, and tailored payload safely."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or resolve_workspace_root(_FALLBACK_ROOT)).resolve()
        self.active_root = resolve_active_profile_root(self.project_root)
        self.storage = SafeStorageAdapter(self.project_root)

    @staticmethod
    def _strip_yaml_inline_comment(raw_val: str) -> str:
        """Removes unquoted trailing YAML comments (# ...) while preserving quoted '#' chars."""
        in_quote: Optional[str] = None
        escaped = False
        for idx, ch in enumerate(raw_val):
            if escaped:
                escaped = False
                continue
            if ch == "\\" and in_quote == '"':
                escaped = True
                continue
            if ch in ('"', "'"):
                if in_quote is None:
                    in_quote = ch
                elif in_quote == ch:
                    in_quote = None
            elif ch == "#" and in_quote is None:
                if idx == 0 or raw_val[idx - 1].isspace():
                    return raw_val[:idx].strip()
        return raw_val.strip()

    @classmethod
    def parse_yaml_frontmatter(cls, content: str) -> Tuple[Dict[str, Any], str]:
        """Extracts YAML frontmatter metadata and body text via shared parser."""
        if _core_parse_yaml_frontmatter is not None:
            meta, body = _core_parse_yaml_frontmatter(content)
            return meta, body.strip() if body else ""

        if not content.startswith("---"):
            return {}, content
        parts = content.split("---", 2)
        if len(parts) < 3:
            return {}, content
        fm_text = parts[1]
        body = parts[2].strip()

        metadata: Dict[str, Any] = {}
        for line in fm_text.splitlines():
            clean = line.strip()
            if not clean or clean.startswith("#"):
                continue
            if ":" in clean:
                key, val = clean.split(":", 1)
                k = key.strip()
                cleaned_val = cls._strip_yaml_inline_comment(val.strip())
                is_quoted = (
                    len(cleaned_val) >= 2
                    and cleaned_val[0] in ('"', "'")
                    and cleaned_val[-1] == cleaned_val[0]
                )
                v = cleaned_val[1:-1] if is_quoted else cleaned_val
                if not is_quoted and v.startswith("[") and v.endswith("]"):
                    try:
                        metadata[k] = json.loads(v)
                    except Exception:
                        items = [x.strip().strip('"\'') for x in v.strip("[]").split(",") if x.strip()]
                        metadata[k] = items
                else:
                    metadata[k] = v
        return metadata, body

    @staticmethod
    def _normalize_tech_stack(raw_tech: Any) -> str:
        """Normalizes tech_stack scalar or list into a comma-separated string."""
        if isinstance(raw_tech, list):
            return ", ".join(str(x).strip() for x in raw_tech if x is not None and str(x).strip())
        if raw_tech is None:
            return ""
        return str(raw_tech).strip()

    @staticmethod
    def _normalize_bullet_entry(bullet: Any) -> Optional[Dict[str, Any]]:
        """Normalizes dict or string bullet items into a consistent dict structure."""
        if isinstance(bullet, dict):
            text = str(bullet.get("text", "") or "").strip()
            if not text:
                return None
            out = dict(bullet)
            out["text"] = text
            kw = bullet.get("keywords")
            if isinstance(kw, list):
                out["keywords"] = [str(k) for k in kw if k is not None]
            elif kw is None:
                out["keywords"] = []
            else:
                out["keywords"] = [str(kw)]
            return out
        if isinstance(bullet, str):
            text = bullet.strip()
            if not text:
                return None
            return {"text": text, "keywords": []}
        return None

    @classmethod
    def extract_metrics_from_text(cls, text: str) -> List[str]:
        """Extracts quantifiable metrics, percentages, multipliers, and durations."""
        clean = re.sub(r"\[.*?\]", "", text)
        matches = re.findall(
            r"\b\d+(?:[.,]\d+)?(?:\s*(?:%|\+|x|hours?|days?|runs?|accounts?|discrepancies|cycle|enterprise accounts?))?(?!\w)",
            clean,
            flags=re.IGNORECASE,
        )
        res: List[str] = []
        for m in matches:
            t = m.strip()
            if not t:
                continue
            if re.fullmatch(r"(?:19|20)\d\d", t):
                continue
            if t not in res:
                res.append(t)
        return res

    def load_context(self, app_dir: Path) -> ParsedApplicationContext:
        """Loads and parses context.md and tailored_payload.json from application directory."""
        result = ParsedApplicationContext()

        # 1. Parse context.md or context.template.md
        context_file = app_dir / "context.md"
        if not context_file.exists():
            context_file = app_dir / "context.template.md"

        if context_file.exists():
            try:
                raw_text = self.storage.read_text(context_file)
                meta, body = self.parse_yaml_frontmatter(raw_text)
                if meta.get("company") is not None:
                    result.company = str(meta["company"])
                if meta.get("role") is not None:
                    result.role = str(meta["role"])
                if meta.get("status") is not None:
                    result.status = str(meta["status"])
                raw_kw = meta.get("ats_target_keywords", [])
                if isinstance(raw_kw, list):
                    result.ats_keywords = [str(k) for k in raw_kw if k is not None]
                elif raw_kw:
                    result.ats_keywords = [str(raw_kw)]

                for line in body.splitlines():
                    if "Part 4" in line and ":" in line:
                        deliv_str = line.split(":", 1)[1]
                        result.jd_deliverables = [d.strip() for d in deliv_str.split(",") if d.strip()]
            except Exception:
                pass

        # 2. Parse tailored_payload.json defensively
        payload_file = app_dir / "tailored_payload.json"
        if not payload_file.exists():
            result.has_payload = False
            result.payload_error = "File does not exist"
            return result

        try:
            payload_str = self.storage.read_text(payload_file)
            payload_data = json.loads(payload_str)
            result.has_payload = True
            if payload_data.get("company"):
                result.company = str(payload_data["company"])
            if payload_data.get("target_role"):
                result.role = str(payload_data["target_role"])
            raw_summary = payload_data.get("professional_summary")
            if raw_summary is None:
                raw_summary = payload_data.get("summary", "")
            result.professional_summary = str(raw_summary or "")

            experiences: List[Dict[str, Any]] = []
            exp_by_id: Dict[str, Dict[str, Any]] = {}
            for exp in payload_data.get("experiences", []) or []:
                if not isinstance(exp, dict):
                    continue
                norm_exp = dict(exp)
                norm_bullets = []
                for b in exp.get("bullets", []) or []:
                    nb = self._normalize_bullet_entry(b)
                    if nb is not None:
                        norm_bullets.append(nb)
                norm_exp["bullets"] = norm_bullets
                experiences.append(norm_exp)
                if norm_exp.get("id"):
                    exp_by_id[str(norm_exp["id"])] = norm_exp

            projects: List[Dict[str, Any]] = []
            proj_by_id: Dict[str, Dict[str, Any]] = {}
            for proj in payload_data.get("projects", []) or []:
                if not isinstance(proj, dict):
                    continue
                norm_proj = dict(proj)
                norm_proj["tech_stack"] = self._normalize_tech_stack(proj.get("tech_stack"))
                norm_bullets = []
                for b in proj.get("bullets", []) or []:
                    nb = self._normalize_bullet_entry(b)
                    if nb is not None:
                        norm_bullets.append(nb)
                norm_proj["bullets"] = norm_bullets
                projects.append(norm_proj)
                if norm_proj.get("id"):
                    proj_by_id[str(norm_proj["id"])] = norm_proj

            # Parse tailored_bullets (supports dict and str bullets; groups proj* under projects)
            for tb in payload_data.get("tailored_bullets", []) or []:
                nb = self._normalize_bullet_entry(tb)
                if nb is None:
                    continue
                src_id = (
                    str(tb.get("source_entity_id") or "").strip()
                    if isinstance(tb, dict)
                    else ""
                ) or "exp_tailored"

                if src_id.lower().startswith("proj"):
                    target_proj = proj_by_id.get(src_id)
                    if target_proj is None:
                        proj_name = (
                            str(tb.get("name") or "").strip()
                            if isinstance(tb, dict)
                            else ""
                        ) or src_id
                        tech_str = (
                            self._normalize_tech_stack(tb.get("tech_stack"))
                            if isinstance(tb, dict)
                            else ""
                        )
                        target_proj = {
                            "id": src_id,
                            "name": proj_name,
                            "tech_stack": tech_str,
                            "bullets": [],
                        }
                        projects.append(target_proj)
                        proj_by_id[src_id] = target_proj
                    elif isinstance(tb, dict) and tb.get("tech_stack") and not target_proj.get("tech_stack"):
                        target_proj["tech_stack"] = self._normalize_tech_stack(tb.get("tech_stack"))

                    if not any(b.get("text") == nb["text"] for b in target_proj["bullets"]):
                        target_proj["bullets"].append(nb)
                else:
                    target_exp = exp_by_id.get(src_id)
                    if target_exp is None:
                        exp_comp = (
                            str(tb.get("company") or "").strip()
                            if isinstance(tb, dict)
                            else ""
                        ) or result.company
                        exp_role = (
                            str(tb.get("role") or "").strip()
                            if isinstance(tb, dict)
                            else ""
                        ) or result.role
                        target_exp = {
                            "id": src_id,
                            "company": exp_comp,
                            "role": exp_role,
                            "bullets": [],
                        }
                        experiences.append(target_exp)
                        exp_by_id[src_id] = target_exp

                    if not any(b.get("text") == nb["text"] for b in target_exp["bullets"]):
                        target_exp["bullets"].append(nb)

            result.experiences = experiences
            result.projects = projects

            extracted_metrics: List[str] = []
            for exp in result.experiences:
                for b in exp.get("bullets", []):
                    b_text = b.get("text", "") if isinstance(b, dict) else str(b)
                    extracted_metrics.extend(self.extract_metrics_from_text(b_text))
            for proj in result.projects:
                for b in proj.get("bullets", []):
                    b_text = b.get("text", "") if isinstance(b, dict) else str(b)
                    extracted_metrics.extend(self.extract_metrics_from_text(b_text))

            seen = set()
            for m in extracted_metrics:
                if m.lower() not in seen:
                    seen.add(m.lower())
                    result.metrics.append(m)

        except json.JSONDecodeError as jde:
            result.has_payload = False
            result.payload_error = f"JSON decode error: {str(jde)}"
        except Exception as ex:
            result.has_payload = False
            result.payload_error = str(ex)

        return result


class QuestionGenerator:
    """Smart deterministic offline question generator with optional Gemini AI expansion."""

    def generate_star_behavioral_questions(self, ctx: ParsedApplicationContext) -> List[Dict[str, Any]]:
        """Generates STAR Behavioral Questions focused on candidate CV metrics and experiences."""
        questions: List[Dict[str, Any]] = []

        # 1. Generate questions grounded in candidate experience bullets & metrics
        for exp_idx, exp in enumerate(ctx.experiences, start=1):
            exp_company = exp.get("company", ctx.company)
            exp_role = exp.get("role", ctx.role)
            for b_idx, bullet in enumerate(exp.get("bullets", []), start=1):
                b_text = bullet.get("text", "") if isinstance(bullet, dict) else str(bullet)
                b_keywords = bullet.get("keywords", []) if isinstance(bullet, dict) else []
                metrics = ApplicationContextParser.extract_metrics_from_text(b_text)
                metric_highlight = metrics[0] if metrics else "chỉ số then chốt"

                q_title = f"STAR: Tối ưu quy trình & Đo lường '{metric_highlight}' ({exp_company})"
                q_text = (
                    f"Trong hồ sơ tại {exp_company} ({exp_role}), bạn có nêu thành tích: '{b_text}'. "
                    f"Bạn đã thiết lập baseline như thế nào trước khi tối ưu? "
                    f"Hãy mô tả chi tiết theo khung STAR (Tình huống, Nhiệm vụ, Hành động, Kết quả) "
                    f"về phương pháp kỹ thuật bạn đã ứng dụng để đạt được kết quả này?"
                )
                tips = (
                    f"- **[S] Tình huống**: Bối cảnh tại {exp_company}, khối lượng dữ liệu và nút thắt thủ công.\n"
                    f"- **[T] Nhiệm vụ**: Mục tiêu cải tiến hiệu năng hoặc độ chính xác, tiêu chí thành công.\n"
                    f"- **[A] Hành động**: Kỹ thuật phân tích, công cụ ({', '.join(b_keywords) if b_keywords else 'Python/SQL'}), cơ chế kiểm thử.\n"
                    f"- **[R] Kết quả**: Xác thực con số {metric_highlight}, tính audit-ready và phản hồi từ các bên liên quan."
                )
                questions.append({
                    "id": f"star_exp_{exp_idx}_{b_idx}",
                    "category": "STAR Behavioral",
                    "title": q_title,
                    "question": q_text,
                    "tips": tips,
                    "tags": b_keywords or ["STAR", "Metrics", exp_role],
                })

        # 2. Generate questions grounded in candidate projects
        for proj_idx, proj in enumerate(ctx.projects, start=1):
            proj_name = proj.get("name", f"Dự án {proj_idx}")
            raw_tech = proj.get("tech_stack", "Python, SQL")
            tech_stack = ", ".join(str(x) for x in raw_tech) if isinstance(raw_tech, list) else str(raw_tech or "Python, SQL")
            proj_bullets = proj.get("bullets", [])
            first_b = proj_bullets[0] if proj_bullets else ""
            sample_bullet = first_b.get("text", "") if isinstance(first_b, dict) else str(first_b)

            q_title = f"STAR: Quyết định Đánh đổi Kiến trúc ({proj_name})"
            q_text = (
                f"Khi thực hiện dự án '{proj_name}' với công nghệ '{tech_stack}' ({sample_bullet}), "
                f"bạn đã đối mặt với những thách thức kiến trúc hoặc giới hạn hiệu năng nào? "
                f"Hãy phân tích các quyết định đánh đổi (trade-offs) bạn đã đưa ra để cân bằng giữa độ trễ, độ chính xác và tính mở rộng."
            )
            tips = (
                f"- **[S] Tình huống**: Quy mô bài toán trong '{proj_name}', yêu cầu về throughput/latency.\n"
                f"- **[T] Nhiệm vụ**: Kiến trúc hệ thống giải quyết trọn vẹn bài toán với tài nguyên tối thiểu.\n"
                f"- **[A] Hành động**: Lựa chọn giải pháp kỹ thuật ({tech_stack}), cấu trúc dữ liệu, thuật toán tối ưu.\n"
                f"- **[R] Kết quả**: Đánh giá hiệu năng thực nghiệm, độ ổn định khi mở rộng quy mô."
            )
            tags = [t.strip() for t in tech_stack.split(",") if t.strip()]
            questions.append({
                "id": f"star_proj_{proj_idx}",
                "category": "STAR Behavioral",
                "title": q_title,
                "question": q_text,
                "tips": tips,
                "tags": tags or ["Architecture", "Trade-offs"],
            })

        # 3. Fallback STAR questions if no experiences or projects parsed
        if not questions:
            questions.append({
                "id": "star_fallback_1",
                "category": "STAR Behavioral",
                "title": f"STAR: Giải quyết Xung đột Kỹ thuật ({ctx.role})",
                "question": (
                    f"Hãy chia sẻ về một tình huống bạn phải thuyết phục cấp quản lý hoặc thành viên trong nhóm "
                    f"về một giải pháp kỹ thuật/dữ liệu tối ưu cho vị trí {ctx.role}. "
                    f"Bạn đã sử dụng bằng chứng định lượng nào để đạt được sự đồng thuận?"
                ),
                "tips": "- **[S]**: Bối cảnh bất đồng quan điểm.\n- **[T]**: Yêu cầu đạt được mục tiêu chung.\n- **[A]**: Dẫn chứng số liệu thực nghiệm.\n- **[R]**: Quyết định được thông qua và kết quả đo lường được.",
                "tags": ["Stakeholder", "Conflict Resolution", ctx.role],
            })
            questions.append({
                "id": "star_fallback_2",
                "category": "STAR Behavioral",
                "title": "STAR: Xử lý Sự cố Dữ liệu Dưới Áp lực Thời gian",
                "question": (
                    "Mô tả tình huống bạn phát hiện sai lệch dữ liệu hoặc sự cố pipeline ngay trước hạn chót bàn giao báo cáo. "
                    "Bạn đã phân lập nguyên nhân gốc rễ (Root Cause) và khắc phục ra sao để không ảnh hưởng đến quyết định điều hành?"
                ),
                "tips": "- **[S]**: Áp lực deadline và mức độ nghiêm trọng.\n- **[T]**: Cách ly lỗi nhanh chóng.\n- **[A]**: Debug, fix và đối soát.\n- **[R]**: Khắc phục thành công và bổ sung cơ chế kiểm thử hồi quy.",
                "tags": ["Incident Management", "Root Cause Analysis"],
            })

        return questions

    def generate_technical_drill_questions(self, ctx: ParsedApplicationContext) -> List[Dict[str, Any]]:
        """Generates deep-dive technical challenge questions tailored to candidate tech stack."""
        questions: List[Dict[str, Any]] = []

        all_text = " ".join(
            [str(k) for k in ctx.ats_keywords]
            + [b.get("text", "") if isinstance(b, dict) else str(b) for exp in ctx.experiences for b in exp.get("bullets", [])]
            + [b.get("text", "") if isinstance(b, dict) else str(b) for proj in ctx.projects for b in proj.get("bullets", [])]
            + [", ".join(str(x) for x in proj.get("tech_stack", [])) if isinstance(proj.get("tech_stack"), list) else str(proj.get("tech_stack", "")) for proj in ctx.projects]
        ).lower()

        # 1. Python Drills
        if "python" in all_text or "numpy" in all_text or "scipy" in all_text or not all_text.strip():
            questions.append({
                "id": "tech_py_1",
                "category": "Technical Drills",
                "title": "Python: Tối ưu Bộ nhớ, Generators & Vectorization",
                "question": (
                    "Phân tích sự khác biệt về cơ chế quản lý bộ nhớ giữa Generator Expressions và List Comprehensions "
                    "khi xử lý tập dữ liệu lớn trong Python? Khi nào nên chuyển đổi vòng lặp sang NumPy vectorization hoặc Polars, "
                    "và cơ chế `__slots__` trong class giúp giảm memory footprint như thế nào?"
                ),
                "tips": (
                    "- Phân tích lazy evaluation của Iterator/Generator vs eager allocation của List.\n"
                    "- Hiệu quả của SIMD instructions trong vectorization so với dynamic type checking của Python bytecode.\n"
                    "- `__slots__` thay thế dynamic `__dict__` bằng mảng cố định các pointer, tiết kiệm đáng kể bộ nhớ trên hàng triệu instance."
                ),
                "tags": ["Python", "Memory Optimization", "Vectorization"],
            })
            questions.append({
                "id": "tech_py_2",
                "category": "Technical Drills",
                "title": "Python: Concurrency, Threading vs AsyncIO & GIL",
                "question": (
                    "Khi xây dựng các pipeline trích xuất telemetry và tích hợp API trong Python, bạn lựa chọn kiến trúc nào giữa "
                    "`ThreadPoolExecutor`, `ProcessPoolExecutor`, và `asyncio`? "
                    "Phân tích tác động của Global Interpreter Lock (GIL) lên các tác vụ I/O-bound và CPU-bound."
                ),
                "tips": (
                    "- I/O-bound: Threading và AsyncIO giải phóng GIL trong các lệnh syscall mạng/đĩa, tối ưu chi phí context switch.\n"
                    "- CPU-bound: Cần ProcessPoolExecutor để tận dụng đa nhân thực thụ, tránh GIL lock contention.\n"
                    "- Quản lý vòng đời Event Loop và cấu trúc xử lý ngoại lệ trong asyncio task group."
                ),
                "tags": ["Python", "Concurrency", "AsyncIO", "GIL"],
            })

        # 2. SQL & Relational Database Drills
        if "sql" in all_text or "etl" in all_text or "database" in all_text or not all_text.strip():
            questions.append({
                "id": "tech_sql_1",
                "category": "Technical Drills",
                "title": "SQL: Đọc Execution Plan & Tối ưu Composite Index",
                "question": (
                    "Khi một truy vấn SQL phân tích bị nghẽn (query bottleneck), bạn tiếp cận đọc `EXPLAIN ANALYZE` theo những bước nào? "
                    "Nêu các tình huống Index Scan bị chuyển thành Sequential Scan ngoài ý muốn và cách tối ưu Composite Index "
                    "dựa trên Cardinality và thứ tự các cột điều kiện (SARGable predicates)."
                ),
                "tips": (
                    "- Nhận diện chênh lệch giữa estimated cost và actual execution time, kích thước work_mem.\n"
                    "- Nguyên nhân mất index: ép kiểu ngầm định (implicit cast), sử dụng hàm trên cột indexed, tỷ lệ dữ liệu cần đọc quá lớn (>20%).\n"
                    "- Quy tắc thiết kế Composite Index: Cột equality trước, cột range/sort sau, tận dụng Index-Only Scan."
                ),
                "tags": ["SQL", "Query Optimization", "Indexing", "Execution Plan"],
            })
            questions.append({
                "id": "tech_sql_2",
                "category": "Technical Drills",
                "title": "SQL: Phân tích Dữ liệu Chuỗi Thời gian bằng Window Functions",
                "question": (
                    "Phân tích sự khác biệt và chi phí tính toán giữa `ROW_NUMBER()`, `RANK()`, và `DENSE_RANK()`. "
                    "Trình bày một trường hợp thực tế bạn áp dụng `LEAD()` hoặc `LAG()` kết hợp `PARTITION BY` "
                    "để tính toán mức biến động kỳ trước hoặc phát hiện các khoảng trống dữ liệu (Gaps & Islands)."
                ),
                "tips": (
                    "- Cách thức database engine phân vùng và sắp xếp buffer trong bộ nhớ cho Window Functions.\n"
                    "- Kỹ thuật giải quyết bài toán Gaps & Islands bằng hiệu số giữa `ROW_NUMBER()` tổng và `ROW_NUMBER()` phân nhóm.\n"
                    "- Định nghĩa Frame clause (`ROWS BETWEEN ... PRECEDING AND CURRENT ROW`) để kiểm soát chính xác vùng tính toán."
                ),
                "tags": ["SQL", "Window Functions", "Time Series", "Analytics"],
            })

        # 3. Quantitative, Financial Modeling & Audit Drills
        if (
            "financial" in all_text
            or "quantitative" in all_text
            or "variance" in all_text
            or "model" in all_text
            or "monte carlo" in all_text
        ):
            questions.append({
                "id": "tech_quant_1",
                "category": "Technical Drills",
                "title": "Quant: Mô phỏng Monte Carlo & Kiểm định Độ nhạy",
                "question": (
                    "Trình bày quy trình thiết lập mô phỏng Monte Carlo để đánh giá rủi ro danh mục hoặc dự báo tài chính. "
                    "Làm sao để hiệu chỉnh phân phối xác suất đầu vào (Fat-tail distribution vs Normal distribution) "
                    "và phòng ngừa hiện tượng Overfitting / Data Snooping khi backtest?"
                ),
                "tips": (
                    "- Xác định ma trận hiệp phương sai (Covariance Matrix) và kiểm tra tính xác định dương (Positive Semi-Definite).\n"
                    "- Ứng dụng Cholesky Decomposition để sinh các biến ngẫu nhiên có tương quan.\n"
                    "- Kiểm định Walk-Forward và Out-of-Sample testing để đánh giá tính bền bỉ của mô hình."
                ),
                "tags": ["Quantitative", "Monte Carlo", "Risk Management", "Backtesting"],
            })
            questions.append({
                "id": "tech_quant_2",
                "category": "Technical Drills",
                "title": "Finance: Phân tích Phương sai (Variance Analysis) & Đối soát Sẵn sàng Kiểm toán",
                "question": (
                    "Giải thích phương pháp bóc tách phương sai (Price vs Volume vs Mix variance) trong phân tích tài chính doanh nghiệp. "
                    "Làm thế nào để thiết lập cơ chế kiểm soát đối soát (Automated Reconciliation) trong pipeline dữ liệu "
                    "nhằm đảm bảo số liệu báo cáo luôn nhất quán với sổ cái (General Ledger) và sẵn sàng cho kiểm toán?"
                ),
                "tips": (
                    "- Công thức bóc tách: Price Variance = (Actual Price - Budget Price) * Actual Volume; Volume Variance = (Actual Volume - Budget Volume) * Budget Price.\n"
                    "- Cơ chế tie-out: Đối soát 3 chiều giữa Source Transaction, Data Warehouse, và Báo cáo tài chính.\n"
                    "- Thiết kế bảng kê bất biến (Immutable Audit Trail) ghi lại timestamp, source snapshot ID và hash dữ liệu."
                ),
                "tags": ["Financial Modeling", "Variance Analysis", "Audit", "Reconciliation"],
            })

        # 4. Pipeline Resilience & System Architecture (Always relevant)
        questions.append({
            "id": "tech_arch_1",
            "category": "Technical Drills",
            "title": "System Design: Tính Bất biến (Idempotency) & Cơ chế Xử lý Lỗi trong Pipeline",
            "question": (
                "Làm thế nào để thiết kế một data pipeline đảm bảo tính Idempotent (chạy lại an toàn mà không sinh trùng lặp bản ghi)? "
                "Trình bày cơ chế xử lý lỗi với Exponential Backoff Retry và định tuyến Dead-Letter Queue (DLQ) "
                "để đạt tiêu chuẩn Zero-Data-Loss."
            ),
            "tips": (
                "- Sử dụng lệnh `MERGE` / `UPSERT` dựa trên Composite Primary Key hoặc Content Hash.\n"
                "- Tách biệt rõ ràng giữa lỗi tạm thời (Transient error: network timeout) và lỗi vĩnh viễn (Permanent error: schema mismatch).\n"
                "- Cơ chế Circuit Breaker ngăn chặn việc làm tê liệt hệ thống nguồn khi có sự cố hàng loạt."
            ),
            "tags": ["System Architecture", "Idempotency", "Data Pipelines", "Fault Tolerance"],
        })

        return questions

    def generate_role_deliverables_questions(self, ctx: ParsedApplicationContext) -> List[Dict[str, Any]]:
        """Generates strategic questions focused on 60-day roadmaps, trade-offs, and stakeholder alignment."""
        target_role = ctx.role
        target_company = ctx.company
        deliverables = ctx.jd_deliverables or ["Báo cáo phân tích tự động", "Mô hình dự báo định lượng", "Quy trình đối soát dữ liệu"]

        questions: List[Dict[str, Any]] = [
            {
                "id": "deliv_roadmap_1",
                "category": "Role Deliverables",
                "title": f"Deliverables: Lộ trình 60 ngày đầu tiên ({target_role})",
                "question": (
                    f"Trong 60 ngày đầu tiên nhận vị trí {target_role} tại {target_company}, "
                    f"bạn sẽ cấu trúc lộ trình làm quen, đánh giá hiện trạng kiến trúc/dữ liệu và bàn giao các kết quả ban đầu (Quick Wins) "
                    f"theo những cột mốc cụ thể nào (30 - 60 ngày)?"
                ),
                "tips": (
                    f"- **30 ngày đầu**: Thấu hiểu business objectives tại {target_company}, rà soát Data Lineage, nắm bắt pain points của team.\n"
                    f"- **60 ngày tiếp theo**: Triển khai 1-2 Quick Wins (ví dụ: {deliverables[0]}), chuẩn hóa tài liệu kỹ thuật và thiết lập baseline kiểm thử tự động.\n"
                    f"- Xây dựng lòng tin với các bên liên quan thông qua sự minh bạch và cam kết chất lượng."
                ),
                "tags": ["Roadmap", "Quick Wins", "Strategy", target_role],
            },
            {
                "id": "deliv_tradeoff_2",
                "category": "Role Deliverables",
                "title": "Deliverables: Cân bằng Tốc độ Bàn giao & Nợ Kỹ thuật (Technical Debt)",
                "question": (
                    "Khi nhận được yêu cầu khẩn cấp từ Ban Điều hành cần số liệu phân tích trong vòng 24 giờ "
                    "nhưng dữ liệu nguồn chưa được làm sạch toàn diện, bạn quản lý sự đánh đổi giữa Tốc độ bàn giao (Speed) "
                    "và Độ tin cậy / Nợ kỹ thuật (Quality & Technical Debt) như thế nào?"
                ),
                "tips": (
                    "- Thiết lập phạm vi tối thiểu khả thi (MVP) và ghi nhận rõ ràng các giả định (Explicit Assumptions/Caveats) trong báo cáo.\n"
                    "- Giám sát sai số chấp nhận được (Error Margin) và thông báo mức độ tin cậy của số liệu cho lãnh đạo.\n"
                    "- Lập kế hoạch refactor và tích hợp kiểm tra tự động ngay sau khi hoàn thành giai đoạn khẩn cấp."
                ),
                "tags": ["Trade-offs", "Technical Debt", "Decision Making"],
            },
            {
                "id": "deliv_stakeholder_3",
                "category": "Role Deliverables",
                "title": "Deliverables: Truyền thông Kỹ thuật tới Lãnh đạo Phi Kỹ thuật (C-Level)",
                "question": (
                    "Làm thế nào để bạn giải thích một phát hiện phân tích định lượng phức tạp hoặc một rủi ro kiến trúc hệ thống "
                    "cho các bên liên quan phi kỹ thuật (Non-technical / C-level stakeholders) để nhận được sự đồng thuận và phê duyệt tài nguyên?"
                ),
                "tips": (
                    "- Áp dụng nguyên lý Kim tự tháp (Pyramid Principle): Đưa thông điệp chính và tác động tài chính/kinh doanh lên đầu.\n"
                    "- Chuyển đổi các thuật ngữ kỹ thuật phức tạp thành các chỉ số rủi ro hoặc cơ hội doanh thu cụ thể.\n"
                    "- Chuẩn bị sẵn phụ lục số liệu chi tiết để bảo vệ luận điểm khi được chất vấn sâu."
                ),
                "tags": ["Stakeholder Management", "Executive Communication", "Influence"],
            },
        ]
        return questions

    def generate_all_questions(self, ctx: ParsedApplicationContext) -> Dict[str, List[Dict[str, Any]]]:
        """Synthesizes all questions across behavioral, technical, and deliverables categories."""
        return {
            "STAR Behavioral": self.generate_star_behavioral_questions(ctx),
            "Technical Drills": self.generate_technical_drill_questions(ctx),
            "Role Deliverables": self.generate_role_deliverables_questions(ctx),
        }

    def expand_questions_with_ai_meta(
        self,
        ctx: ParsedApplicationContext,
        api_key: Optional[str] = None,
        openai_api_key: Optional[str] = None,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Invokes centralized LLMClientAdapter (Gemini -> OpenAI fallback) to generate interview drills."""
        if not api_key and not openai_api_key:
            return [], {"provider": "none", "model": "", "error": "Chưa cấu hình API Key."}

        prompt_text = (
            f"You are a Principal Technical Interviewer and Hiring Director for the role '{ctx.role}' at '{ctx.company}'. "
            f"Generate 3 highly rigorous, deep-dive interview questions tailored to the candidate's profile.\n\n"
            f"Profile Context:\n"
            f"- Target Role: {ctx.role}\n"
            f"- Company: {ctx.company}\n"
            f"- ATS Target Keywords: {', '.join(ctx.ats_keywords)}\n"
            f"- Key Metrics / Highlights: {', '.join(ctx.metrics[:5])}\n"
            f"- Summary: {ctx.professional_summary[:300]}\n\n"
            f"Output requirements:\n"
            f"Return strictly a valid JSON array of 3 objects with keys:\n"
            f"- 'title': short descriptive title (e.g. 'AI Drill: ...')\n"
            f"- 'category': 'AI Expanded Questions'\n"
            f"- 'question': the comprehensive, challenging question text\n"
            f"- 'tips': bullet points on how to answer effectively with STAR or technical depth\n"
            f"- 'tags': list of 2-4 keyword tags\n"
            f"Do not include any Markdown fences like ```json, only return raw JSON."
        )

        try:
            try:
                from scripts.core.llm_client import LLMClientAdapter
            except ImportError:
                from core.llm_client import LLMClientAdapter
            adapter = LLMClientAdapter()
            llm_res = adapter.generate_json_array(
                prompt_text=prompt_text,
                system_instruction="You are a Principal Technical Interviewer. Return strictly valid JSON.",
                gemini_api_key=api_key,
                openai_api_key=openai_api_key,
                temperature=0.7,
                max_output_tokens=1024,
            )
            if llm_res.ok and isinstance(llm_res.data, list):
                questions: List[Dict[str, Any]] = []
                for idx, q in enumerate(llm_res.data, start=1):
                    if isinstance(q, dict):
                        q["id"] = f"ai_drill_{idx}"
                        q["category"] = "AI Expanded Questions"
                        questions.append(q)
                return questions, {"provider": llm_res.provider, "model": llm_res.model, "error": None}
            return [], {"provider": llm_res.provider or "none", "model": llm_res.model or "", "error": llm_res.error}
        except Exception as exc:
            return [], {"provider": "none", "model": "", "error": str(exc)[:160]}

    def expand_questions_with_gemini(
        self,
        ctx: ParsedApplicationContext,
        api_key: str,
        openai_api_key: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Backward-compatible wrapper returning generated interview drill questions."""
        questions, _ = self.expand_questions_with_ai_meta(
            ctx=ctx,
            api_key=api_key,
            openai_api_key=openai_api_key,
        )
        return questions


class _HybridNotesMethod:
    """Allows InterviewNotesManager methods to work on both instances and the class."""

    def __init__(self, func: Any):
        self.func = func

    def __get__(self, instance: Any, owner: Any = None) -> Any:
        target = instance if instance is not None else owner()
        return self.func.__get__(target, type(target))


class InterviewNotesManager:
    """Handles persistent storage of interview notes and answers."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or resolve_workspace_root(_FALLBACK_ROOT)).resolve()
        self.active_root = resolve_active_profile_root(self.project_root)
        self.storage = SafeStorageAdapter(self.project_root)

    @staticmethod
    def get_notes_path(app_dir: Path) -> Path:
        """Returns standard path to interview_notes.md within target application folder."""
        return app_dir / "interview_notes.md"

    def _load_notes_impl(self, app_dir: Path) -> str:
        """Loads existing notes text or returns empty string if not yet created."""
        notes_path = self.get_notes_path(app_dir)
        if not notes_path.exists():
            return ""
        try:
            return self.storage.read_text(notes_path)
        except Exception:
            return ""

    def _save_notes_impl(self, app_dir: Path, content: str) -> bool:
        """Saves notes text safely to interview_notes.md using SafeStorageAdapter."""
        notes_path = self.get_notes_path(app_dir)
        try:
            return self.storage.write_text(notes_path, content)
        except Exception:
            return False

    load_notes = _HybridNotesMethod(_load_notes_impl)
    save_notes = _HybridNotesMethod(_save_notes_impl)


class InterviewTabController:
    """Coordinates UI layout and interaction workflows for the Interview Prep tab."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or resolve_workspace_root(_FALLBACK_ROOT)).resolve()
        self.active_root = resolve_active_profile_root(self.project_root)
        self.ui_config = UIConfigManager(self.project_root)
        self.parser = ApplicationContextParser(project_root=self.project_root)
        self.generator = QuestionGenerator()
        self.notes_mgr = InterviewNotesManager(project_root=self.project_root)

    def _resolve_api_key(self, key_name: str) -> Optional[str]:
        """Resolves an API key from OS Secret Vault, environment, or .env without exposing secrets."""
        try:
            try:
                from scripts.core.secret_vault import CompliantSecretVault
            except ImportError:
                from core.secret_vault import CompliantSecretVault
            vault_key = CompliantSecretVault().get_secret(key_name)
            if vault_key and not vault_key.startswith("your_") and not vault_key.startswith("placeholder"):
                return vault_key.strip()
        except Exception:
            pass
        key = os.environ.get(key_name)
        if key and not key.startswith("your_") and not key.startswith("placeholder"):
            return key.strip()
        env_file = self.project_root / ".env"
        if env_file.exists():
            try:
                env_text = env_file.read_text(encoding="utf-8")
                match = re.search(rf"^{re.escape(key_name)}=(?!\s*your_|\s*placeholder|\s*$)(.+)$", env_text, re.MULTILINE)
                if match and match.group(1).strip():
                    return match.group(1).strip()
            except Exception:
                pass
        return None

    def _resolve_gemini_api_key(self) -> Optional[str]:
        """Resolves GEMINI_API_KEY from OS Secret Vault, environment, or .env without exposing secrets."""
        return self._resolve_api_key("GEMINI_API_KEY")

    def render(self) -> None:
        """Main rendering entry point for the Interview Prep tab."""
        if st is None:
            raise ImportError(
                "Streamlit is required to render the interview tab. "
                "Please install it via 'pip install streamlit'."
            )

        st.markdown("## 🎯 Luyện Tập Phỏng Vấn Chiến Lược (Interview Prep)")
        st.caption(
            "Khung luyện tập phỏng vấn STAR & Technical Drills cá nhân hóa dựa trên CV đã tinh chỉnh "
            "và phân tích ma trận JD của từng vị trí ứng tuyển."
        )

        apps = self.ui_config.list_active_applications()
        if not apps:
            st.warning(
                "⚠️ Chưa tìm thấy hồ sơ ứng tuyển nào trong thư mục active applications. "
                "Vui lòng tạo hồ sơ mới tại tab 'Auto CV Compiler'."
            )
            return

        app_names = [a.name for a in apps]
        selected_app_name = st.selectbox(
            "📂 Chọn hồ sơ ứng tuyển mục tiêu:",
            options=app_names,
            key="iv_app_select",
            help="Danh sách các đợt ứng tuyển trong metadata/applications/active/",
        )
        selected_app_dir = next(a for a in apps if a.name == selected_app_name)

        ctx = self.parser.load_context(selected_app_dir)

        # Defensive handling if payload does not exist yet or has JSON decode error
        if not ctx.has_payload:
            st.info(
                "ℹ️ Chưa có payload ứng tuyển. Vui lòng chạy biên dịch tại tab 'Auto CV Compiler' "
                "hoặc sử dụng template mặc định."
            )

        # Application Overview Summary Cards
        with st.container():
            col1, col2, col3 = st.columns([1.5, 2.5, 1.2])
            with col1:
                st.markdown(f"**🏢 Doanh nghiệp:** `{ctx.company}`")
                st.markdown(f"**💼 Vị trí:** `{ctx.role}`")
                st.markdown(f"**📌 Trạng thái:** `{ctx.status}`")
            with col2:
                if ctx.ats_keywords:
                    st.markdown("**🎯 Từ khóa ATS trọng tâm:**")
                    st.write(", ".join([f"`{k}`" for k in ctx.ats_keywords[:8]]))
                else:
                    st.markdown("**🎯 Từ khóa ATS:** *(Chưa cấu hình)*")
            with col3:
                st.metric("Kinh nghiệm", f"{len(ctx.experiences)} mục")
                st.metric("Dự án CV", f"{len(ctx.projects)} dự án")

        if ctx.professional_summary:
            with st.expander("📄 Tóm tắt Năng lực Cốt lõi (Professional Summary)", expanded=False):
                st.markdown(f"*{ctx.professional_summary}*")

        st.divider()

        # Telemetry & AI Expansion Section
        telemetry = get_environment_telemetry(self.project_root)
        api_status = telemetry.get("api_keys_status", {})
        has_gemini = api_status.get("GEMINI_API_KEY", False)
        has_openai = api_status.get("OPENAI_API_KEY", False)
        gemini_key = self._resolve_api_key("GEMINI_API_KEY") if has_gemini else None
        openai_key = self._resolve_api_key("OPENAI_API_KEY") if has_openai else None
        has_any_ai = bool(gemini_key or openai_key)

        ai_cache_key = f"iv_ai_q_{selected_app_name}"
        if ai_cache_key not in st.session_state:
            st.session_state[ai_cache_key] = []

        c_ai1, c_ai2 = st.columns([2.5, 1])
        with c_ai1:
            if has_any_ai:
                st.success("✨ AI đã kết nối (Gemini / OpenAI). Bạn có thể mở rộng sinh các câu hỏi phỏng vấn chuyên sâu theo ngữ cảnh thực tế.")
            else:
                st.info(
                    "💡 Chế độ Ngoại tuyến Thông minh (Smart Offline Mode) đang hoạt động với 0 phụ thuộc Cloud. "
                    "Thêm GEMINI_API_KEY hoặc OPENAI_API_KEY vào Secret Vault (OS Keyring) ở thanh bên để mở rộng sinh câu hỏi AI."
                )
        with c_ai2:
            if has_any_ai:
                if st.button("✨ Mở rộng với AI", key="iv_expand_ai_btn", type="secondary"):
                    with st.spinner("Đang kết nối AI để phân tích và mở rộng câu hỏi..."):
                        ai_results, ai_meta = self.generator.expand_questions_with_ai_meta(
                            ctx, api_key=gemini_key, openai_api_key=openai_key
                        )
                        if ai_results:
                            st.session_state[ai_cache_key] = ai_results
                            st.success(f"Đã tạo thêm {len(ai_results)} câu hỏi từ {ai_meta.get('provider', 'AI').upper()} (`{ai_meta.get('model', '')}`)!")
                        else:
                            err_detail = ai_meta.get("error") or "Không có phản hồi hợp lệ"
                            st.warning(f"Không thể tạo câu hỏi qua AI API ({err_detail}). Đang sử dụng câu hỏi offline mặc định.")

        # Question Bank Generation
        question_dict = self.generator.generate_all_questions(ctx)
        ai_questions = st.session_state.get(ai_cache_key, [])
        if ai_questions:
            question_dict["AI Expanded Questions"] = ai_questions

        categories = ["Tất cả (All)", "STAR Behavioral", "Technical Drills", "Role Deliverables"]
        if ai_questions:
            categories.append("AI Expanded Questions")

        st.markdown("### 📚 Ngân Hàng Câu Hỏi Phỏng Vấn (Question Bank)")
        chosen_cat = st.radio(
            "Lọc phân loại câu hỏi:",
            options=categories,
            horizontal=True,
            key="iv_question_category",
        )

        # Filter questions based on category
        displayed_questions: List[Dict[str, Any]] = []
        if chosen_cat == "Tất cả (All)":
            for cat_list in question_dict.values():
                displayed_questions.extend(cat_list)
        else:
            displayed_questions = question_dict.get(chosen_cat, [])

        st.caption(f"Đang hiển thị {len(displayed_questions)} câu hỏi phỏng vấn chuẩn hóa.")

        # Render questions in expanders
        for idx, q in enumerate(displayed_questions, start=1):
            with st.expander(f"Q{idx}. [{q.get('category', 'General')}] {q.get('title', 'Câu hỏi')}", expanded=(idx == 1)):
                st.markdown(f"**❓ Đề bài:** {q.get('question', '')}")
                if q.get("tips"):
                    st.markdown("**💡 Hướng dẫn trả lời & Luận điểm:**")
                    st.markdown(q.get("tips"))
                if q.get("tags"):
                    st.markdown(f"🏷️ *Từ khóa liên quan:* {', '.join([f'`{t}`' for t in q.get('tags', [])])}")

        st.divider()

        # Practice Workstation & Notes Persistence
        st.markdown("### ✍️ Phòng Luyện Tập & Ghi Chú Phỏng Vấn (Practice Workstation)")
        st.caption(
            "Chọn một câu hỏi bên trên để luyện tập trả lời theo phương pháp STAR "
            "và lưu trữ ghi chú bền vững vào `interview_notes.md`."
        )

        all_questions_flat: List[Dict[str, Any]] = []
        for cat_list in question_dict.values():
            all_questions_flat.extend(cat_list)

        q_titles = [f"[{q['category']}] {q['title']}" for q in all_questions_flat]
        selected_q_label = st.selectbox(
            "🎯 Chọn câu hỏi để luyện tập và ghi chép:",
            options=q_titles,
            key="iv_practice_q_select",
        )

        selected_q = next(
            (q for q in all_questions_flat if f"[{q['category']}] {q['title']}" == selected_q_label),
            all_questions_flat[0] if all_questions_flat else None,
        )

        if selected_q:
            st.info(f"**Đang thực hành:** {selected_q['question']}")

        # Track loaded notes per application using a per-app bound widget key (fixes Streamlit key shadowing)
        loaded_notes = self.notes_mgr.load_notes(selected_app_dir)
        notes_widget_key = f"iv_notes_area_{selected_app_name}"
        if notes_widget_key not in st.session_state:
            st.session_state[notes_widget_key] = loaded_notes

        col_act1, col_act2 = st.columns([1.5, 2.5])
        with col_act1:
            if st.button("📋 Chèn Khung Mẫu STAR vào Ghi Chú", key="iv_insert_template_btn"):
                star_template = (
                    f"\n\n### Phỏng vấn: {selected_q['title'] if selected_q else 'Câu hỏi'}\n"
                    f"**Câu hỏi:** {selected_q['question'] if selected_q else ''}\n"
                    f"- **[S] Tình huống (Situation)**: Mô tả bối cảnh, quy mô dự án và thách thức ban đầu...\n"
                    f"- **[T] Nhiệm vụ (Task)**: Trách nhiệm cụ thể và mục tiêu định lượng cần hoàn thành...\n"
                    f"- **[A] Hành động (Action)**: Các bước kỹ thuật đã thực hiện, công nghệ sử dụng, giải pháp khắc phục rào cản...\n"
                    f"- **[R] Kết quả (Result)**: Số liệu đo lường cụ thể (%, thời gian, chi phí), tác động đến tổ chức...\n"
                )
                current_text = st.session_state.get(notes_widget_key, "")
                st.session_state[notes_widget_key] = current_text + star_template

        notes_input = st.text_area(
            "Nội dung ghi chú & Câu trả lời (Markdown):",
            height=280,
            key=notes_widget_key,
            help="Ghi chú được lưu trữ trực tiếp vào tệp interview_notes.md trong thư mục ứng tuyển.",
        )

        if st.button("💾 Lưu ghi chú (Save Notes)", key="iv_save_notes_btn", type="primary"):
            success = self.notes_mgr.save_notes(selected_app_dir, notes_input)
            if success:
                # Mirror STAR interview notes into SQLite memories table when DB is initialized
                try:
                    try:
                        from scripts.core.database import CareerOSDatabase
                    except ImportError:
                        from core.database import CareerOSDatabase
                    db = CareerOSDatabase(self.project_root)
                    if db.is_initialized():
                        db.save_memory(
                            memory_type="star_note",
                            title=f"Interview Notes: {selected_app_name}",
                            content_text=notes_input,
                            tags=["interview", selected_app_name],
                        )
                except Exception:
                    pass
                st.success(f"✅ Đã lưu ghi chú phỏng vấn vào '{selected_app_name}/interview_notes.md' thành công!")
            else:
                st.error("❌ Không thể lưu ghi chú vào tệp. Vui lòng kiểm tra quyền truy cập thư mục.")


def render_interview_tab() -> None:
    """Public export contract to render the Interview Prep tab in Streamlit."""
    controller = InterviewTabController()
    controller.render()
