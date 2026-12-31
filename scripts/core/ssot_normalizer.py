#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SSOT Normalizer & Bi-directional Form Engine (CareerOS v2.1).
Provides:
- In-Form AI Auto-fill: Scans natural language declarations (Vietnamese / English)
  and maps them to structured form entities.
- Bi-directional Serialization: Parses existing SSOT Markdown into Form fields,
  and compiles Form fields into strictly validated SSOT Markdown files with
  YAML Frontmatter and verified numerical anchoring.
"""

import os
import re
import json
import urllib.request
import urllib.error
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional

try:
    from scripts.core.config import parse_yaml_frontmatter
except ImportError:
    from core.config import parse_yaml_frontmatter

try:
    from scripts.core.guardrails import DeterministicGuardrailEvaluator
except ImportError:
    try:
        from core.guardrails import DeterministicGuardrailEvaluator
    except ImportError:
        DeterministicGuardrailEvaluator = None  # type: ignore

try:
    from scripts.core.llm_client import LLMClientAdapter
except ImportError:
    try:
        from core.llm_client import LLMClientAdapter
    except ImportError:
        LLMClientAdapter = None  # type: ignore


class SSOTNormalizer:
    """Core normalization, entity extraction, and markdown serialization engine."""

    @classmethod
    def _extract_numbers(cls, text: str) -> List[str]:
        if DeterministicGuardrailEvaluator is not None:
            return DeterministicGuardrailEvaluator.extract_numeric_tokens(text)
        return re.findall(r"\b\d+(?:[\.,]\d+)?%?\b", text)

    # -------------------------------------------------------------------------
    # 1. PARSING: MARKDOWN -> FORM FIELDS
    # -------------------------------------------------------------------------

    @classmethod
    def parse_ground_truth(cls, content: str) -> Dict[str, Any]:
        """Parses GROUND_TRUTH.md or GROUND_TRUTH.template.md table into form fields."""
        fields = {
            "full_name": "",
            "email": "",
            "phone": "",
            "degree_status": "",
            "university": "",
            "gpa": "",
            "target_role": "",
            "certifications": [],
        }

        # Extract table rows: | **Field** | Value |
        for line in content.splitlines():
            line = line.strip()
            if not line.startswith("|") or line.startswith("| :---"):
                continue
            parts = [p.strip() for p in line.split("|") if p.strip()]
            if len(parts) >= 2:
                key_raw = parts[0].replace("*", "").strip().lower()
                val = parts[1].strip()

                if "full name" in key_raw:
                    fields["full_name"] = val
                elif "email" in key_raw:
                    fields["email"] = val
                elif "phone" in key_raw:
                    fields["phone"] = val
                elif "degree" in key_raw or "academic" in key_raw:
                    if "—" in val:
                        deg_parts = val.split("—", 1)
                        fields["degree_status"] = deg_parts[0].strip()
                        fields["university"] = deg_parts[1].strip()
                    elif "-" in val:
                        deg_parts = val.split("-", 1)
                        fields["degree_status"] = deg_parts[0].strip()
                        fields["university"] = deg_parts[1].strip()
                    else:
                        fields["degree_status"] = val
                elif "gpa" in key_raw:
                    fields["gpa"] = val
                elif "target" in key_raw or "track" in key_raw:
                    fields["target_role"] = val
                    fields["target_track"] = val

        # Extract certifications list under Verified Certifications Registry
        in_cert_section = False
        certs = []
        for line in content.splitlines():
            line_str = line.strip()
            if "Verified Certifications Registry" in line_str:
                in_cert_section = True
                continue
            if in_cert_section:
                if line_str.startswith("###") or (line_str.startswith("|") and certs):
                    break
                m = re.match(r"^\d+\.\s+(.+)$", line_str)
                if m:
                    certs.append(m.group(1).strip())
                elif line_str.startswith("- ") and len(line_str) > 2:
                    certs.append(line_str[2:].strip())

        fields["certifications"] = certs
        return fields

    @classmethod
    def parse_profile(cls, content: str) -> Dict[str, Any]:
        """Parses profile.md into form fields."""
        fields = {
            "full_name": "",
            "email": "",
            "phone": "",
            "location": "",
            "linkedin": "",
            "github": "",
            "portfolio": "",
            "university": "",
            "major": "",
            "degree_status": "",
            "expected_graduation": "",
            "gpa": "",
            "target_role": "",
            "core_competencies": "",
            "target_industries": "",
        }

        pattern = r"-\s*\*\*([^*]+)\*\*:\s*(.*)"
        for line in content.splitlines():
            m = re.match(pattern, line.strip())
            if m:
                k = m.group(1).strip().lower()
                v = m.group(2).strip()
                if "full name" in k:
                    fields["full_name"] = v
                elif "email" in k:
                    fields["email"] = v
                elif "phone" in k:
                    fields["phone"] = v
                elif "location" in k:
                    fields["location"] = v
                elif "linkedin" in k:
                    fields["linkedin"] = v
                elif "github" in k:
                    fields["github"] = v
                elif "portfolio" in k:
                    fields["portfolio"] = v
                elif "institution" in k:
                    fields["university"] = v
                elif "major" in k:
                    fields["major"] = v
                elif "degree status" in k:
                    fields["degree_status"] = v
                elif "expected" in k:
                    fields["expected_graduation"] = v
                elif "gpa" in k:
                    fields["gpa"] = v
                elif "primary track" in k:
                    fields["target_role"] = v
                elif "competencies" in k:
                    fields["core_competencies"] = v
                elif "industries" in k:
                    fields["target_industries"] = v

        return fields

    @classmethod
    def parse_experience(cls, content: str) -> Dict[str, Any]:
        """Parses experience markdown file into form fields."""
        data = {
            "id": "",
            "company": "",
            "role": "",
            "duration": "",
            "location": "",
            "department": "",
            "verified_numbers": [],
            "bullets": [],
            "star_situation": "",
            "star_task": "",
            "star_action": "",
            "star_result": "",
        }

        meta, body = parse_yaml_frontmatter(content)
        if meta:
            for field in ("id", "company", "role", "duration", "location", "department"):
                val = meta.get(field)
                if val is not None:
                    data[field] = str(val)
            raw_nums = meta.get("verified_numbers")
            if isinstance(raw_nums, list):
                data["verified_numbers"] = [str(x) for x in raw_nums if x is not None]
            elif raw_nums is not None and str(raw_nums).strip():
                data["verified_numbers"] = [str(raw_nums).strip()]

        # Extract bullets under Harvard Bullet Points section or general bullet list
        bullets = []
        for line in body.splitlines():
            line_str = line.strip()
            if line_str.startswith("- ") and len(line_str) > 5 and not line_str.startswith("- **Company**"):
                # Clean leading bold markdown if present
                clean_bullet = line_str[2:].strip()
                bullets.append(clean_bullet)

        data["bullets"] = bullets
        return data

    @classmethod
    def parse_project(cls, content: str) -> Dict[str, Any]:
        """Parses project markdown file into form fields."""
        data = {
            "id": "",
            "name": "",
            "repository": "",
            "tech_stack": "",
            "timeline": "",
            "verified_numbers": [],
            "bullets": [],
            "problem_statement": "",
        }

        meta, body = parse_yaml_frontmatter(content)
        if meta:
            if meta.get("id") is not None:
                data["id"] = str(meta.get("id"))
            raw_name = meta.get("name") if meta.get("name") is not None else meta.get("title")
            if raw_name is not None:
                data["name"] = str(raw_name)
            raw_repo = meta.get("repository") if meta.get("repository") is not None else meta.get("repo_url")
            if raw_repo is not None:
                data["repository"] = str(raw_repo)
            if meta.get("timeline") is not None:
                data["timeline"] = str(meta.get("timeline"))
            raw_stack = meta.get("tech_stack") if meta.get("tech_stack") is not None else meta.get("technologies")
            if isinstance(raw_stack, list):
                data["tech_stack"] = ", ".join(str(x) for x in raw_stack if x is not None)
            elif raw_stack is not None:
                data["tech_stack"] = str(raw_stack)
            raw_nums = meta.get("verified_numbers")
            if isinstance(raw_nums, list):
                data["verified_numbers"] = [str(x) for x in raw_nums if x is not None]
            elif raw_nums is not None and str(raw_nums).strip():
                data["verified_numbers"] = [str(raw_nums).strip()]

        bullets = []
        for line in body.splitlines():
            line_str = line.strip()
            if line_str.startswith("- ") and len(line_str) > 5 and not line_str.startswith("- **Project"):
                bullets.append(line_str[2:].strip())

        data["bullets"] = bullets
        return data

    # -------------------------------------------------------------------------
    # 2. IN-FORM AI AUTO-FILL / ENTITY EXTRACTION
    # -------------------------------------------------------------------------

    @staticmethod
    def _is_placeholder_string(val: Any) -> bool:
        if not isinstance(val, str):
            return False
        s = val.strip()
        return bool(re.fullmatch(r"\[[A-Z0-9_]+\](?:\s*\(.*\))?", s))

    @classmethod
    def _sanitize_extracted_value(cls, key: str, val: Any) -> Any:
        if val is None:
            return None
        if key == "certifications":
            if isinstance(val, str):
                items = [c.strip() for c in re.split(r"[\n,;]+", val) if c.strip()]
            elif isinstance(val, list):
                items = [str(c).strip() for c in val if str(c).strip()]
            else:
                items = []
            items = [c for c in items if not cls._is_placeholder_string(c) and "[SAMPLE_VERIFIED_CERTIFICATION" not in c]
            return items or None
        if isinstance(val, list):
            cleaned_list = [str(x).strip() for x in val if str(x).strip() and not cls._is_placeholder_string(str(x))]
            return cleaned_list or None
        s = str(val).strip()
        if not s or cls._is_placeholder_string(s) or s.lower() in {"null", "none", "n/a", "unknown"}:
            return None
        return s

    @staticmethod
    def _compute_changed_fields(before: Dict[str, Any], after: Dict[str, Any], ignore_keys: Tuple[str, ...] = ("target_track",)) -> List[str]:
        changed: List[str] = []
        for k, v in after.items():
            if k in ignore_keys:
                continue
            if before.get(k) != v and v not in ("", [], None):
                changed.append(k)
        return changed

    @classmethod
    def scan_and_autofill_profile_with_meta(
        cls,
        raw_text: str,
        current_data: Optional[Dict[str, Any]] = None,
        api_key: Optional[str] = None,
        openai_api_key: Optional[str] = None,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """
        Scans natural language declaration and fills Core Profile fields.
        Returns (updated_data, meta) where meta reports provider, model, changed_fields, and error.
        """
        before = dict(current_data or {})
        res = dict(before)
        cleaned_text = raw_text.strip()
        if not cleaned_text:
            return res, {"provider": "none", "model": "", "changed_fields": [], "error": "Văn bản đầu vào trống."}

        api_error: Optional[str] = None
        if (api_key or openai_api_key) and LLMClientAdapter is not None:
            adapter = LLMClientAdapter()
            llm_res = adapter.extract_json(
                prompt=cleaned_text,
                target_schema={
                    "full_name": "string (Họ và tên đầy đủ)",
                    "email": "string (Địa chỉ email chính)",
                    "phone": "string (Số điện thoại liên hệ)",
                    "location": "string (Tỉnh/Thành phố/Quốc gia)",
                    "university": "string (Tên trường đại học)",
                    "major": "string (Chuyên ngành học)",
                    "degree_status": "string (Học vị ví dụ Final-Year Student / Graduate)",
                    "gpa": "string (Điểm số ví dụ 3.05/4.0 hoặc 7.53/10)",
                    "target_role": "string (Vị trí nghề nghiệp mục tiêu / Headline chuyên môn)",
                    "certifications": ["array of strings (Danh sách chứng chỉ đã đạt được)"],
                },
                system_instruction="Bạn là AI chuyên gia bóc tách hồ sơ nhân sự. Hãy trích xuất thông tin định danh từ văn bản tiếng Việt hoặc tiếng Anh sang JSON chuẩn xác. Chỉ điền các trường có trong văn bản; trường không có để chuỗi rỗng hoặc mảng rỗng.",
                gemini_api_key=api_key,
                openai_api_key=openai_api_key,
            )
            if llm_res.ok and isinstance(llm_res.data, dict):
                for k, v in llm_res.data.items():
                    clean_v = cls._sanitize_extracted_value(k, v)
                    if clean_v is not None:
                        res[k] = clean_v
                        if k == "target_role":
                            res["target_track"] = clean_v
                changed = cls._compute_changed_fields(before, res)
                return res, {
                    "provider": llm_res.provider,
                    "model": llm_res.model,
                    "changed_fields": changed,
                    "error": None,
                }
            api_error = llm_res.error

        # Fallback: Deterministic Heuristic Regex Parser (EN + VI)
        heuristic_out = cls._heuristic_autofill_profile(cleaned_text, res)
        changed = cls._compute_changed_fields(before, heuristic_out)
        return heuristic_out, {
            "provider": "heuristic",
            "model": "offline-regex",
            "changed_fields": changed,
            "error": api_error,
        }

    @classmethod
    def scan_and_autofill_profile(
        cls,
        raw_text: str,
        current_data: Optional[Dict[str, Any]] = None,
        api_key: Optional[str] = None,
        openai_api_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Backward-compatible wrapper returning only the updated profile dict."""
        updated, _ = cls.scan_and_autofill_profile_with_meta(
            raw_text=raw_text,
            current_data=current_data,
            api_key=api_key,
            openai_api_key=openai_api_key,
        )
        return updated

    @classmethod
    def scan_and_autofill_experience_with_meta(
        cls,
        raw_text: str,
        current_data: Optional[Dict[str, Any]] = None,
        api_key: Optional[str] = None,
        openai_api_key: Optional[str] = None,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """
        Scans natural language declaration for Work Experience.
        Returns (updated_data, meta).
        """
        before = dict(current_data or {})
        res = dict(before)
        cleaned_text = raw_text.strip()
        if not cleaned_text:
            return res, {"provider": "none", "model": "", "changed_fields": [], "error": "Văn bản đầu vào trống."}

        api_error: Optional[str] = None
        if (api_key or openai_api_key) and LLMClientAdapter is not None:
            adapter = LLMClientAdapter()
            llm_res = adapter.extract_json(
                prompt=cleaned_text,
                target_schema={
                    "company": "string (Tên công ty / tổ chức)",
                    "role": "string (Chức danh / vị trí công tác)",
                    "duration": "string (Thời gian công tác ví dụ 03/2023 – 08/2024)",
                    "location": "string (Địa điểm làm việc)",
                    "department": "string (Phòng ban / bộ phận nếu có)",
                    "bullets": ["array of strings (3-4 bullet points chuẩn Google XYZ: Action verb + Context + Measurable Result)"],
                    "verified_numbers": ["array of strings (toàn bộ số liệu % hoặc định lượng xuất hiện trong bullets)"],
                },
                system_instruction="Bạn là chuyên gia cố vấn CV Harvard. Hãy chuẩn hóa lời kể kinh nghiệm làm việc thành các bullet points định lượng mạnh mẽ theo chuẩn Action Verb + Google XYZ.",
                gemini_api_key=api_key,
                openai_api_key=openai_api_key,
            )
            if llm_res.ok and isinstance(llm_res.data, dict):
                for k, v in llm_res.data.items():
                    clean_v = cls._sanitize_extracted_value(k, v)
                    if clean_v is not None:
                        res[k] = clean_v
                all_bullet_text = " ".join(res.get("bullets", []))
                extracted_nums = cls._extract_numbers(all_bullet_text)
                clean_nums = sorted(list({n for n in extracted_nums if not n.startswith("[")}))
                res["verified_numbers"] = clean_nums or res.get("verified_numbers", [])
                changed = cls._compute_changed_fields(before, res)
                return res, {
                    "provider": llm_res.provider,
                    "model": llm_res.model,
                    "changed_fields": changed,
                    "error": None,
                }
            api_error = llm_res.error

        heuristic_out = cls._heuristic_autofill_experience(cleaned_text, res)
        changed = cls._compute_changed_fields(before, heuristic_out)
        return heuristic_out, {
            "provider": "heuristic",
            "model": "offline-regex",
            "changed_fields": changed,
            "error": api_error,
        }

    @classmethod
    def scan_and_autofill_experience(
        cls,
        raw_text: str,
        current_data: Optional[Dict[str, Any]] = None,
        api_key: Optional[str] = None,
        openai_api_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Backward-compatible wrapper returning only the updated experience dict."""
        updated, _ = cls.scan_and_autofill_experience_with_meta(
            raw_text=raw_text,
            current_data=current_data,
            api_key=api_key,
            openai_api_key=openai_api_key,
        )
        return updated

    @classmethod
    def scan_and_autofill_project_with_meta(
        cls,
        raw_text: str,
        current_data: Optional[Dict[str, Any]] = None,
        api_key: Optional[str] = None,
        openai_api_key: Optional[str] = None,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Scans natural language declaration for Technical Project and returns (updated_data, meta)."""
        before = dict(current_data or {})
        res = dict(before)
        cleaned_text = raw_text.strip()
        if not cleaned_text:
            return res, {"provider": "none", "model": "", "changed_fields": [], "error": "Văn bản đầu vào trống."}

        api_error: Optional[str] = None
        if (api_key or openai_api_key) and LLMClientAdapter is not None:
            adapter = LLMClientAdapter()
            llm_res = adapter.extract_json(
                prompt=cleaned_text,
                target_schema={
                    "name": "string (Tên dự án)",
                    "repository": "string (Đường dẫn GitHub / Git URL nếu có)",
                    "tech_stack": "string (Danh sách công nghệ / ngôn ngữ phân tách bởi dấu phẩy)",
                    "timeline": "string (Thời gian thực hiện dự án)",
                    "bullets": ["array of strings (Các bullet points kỹ thuật chuẩn Harvard)"],
                    "verified_numbers": ["array of strings (toàn bộ số liệu định lượng xuất hiện trong dự án)"],
                },
                system_instruction="Bạn là Technical Architect chuyên gia đánh giá dự án công nghệ. Hãy chuẩn hóa mô tả dự án thành các thành tựu kỹ thuật định lượng cao.",
                gemini_api_key=api_key,
                openai_api_key=openai_api_key,
            )
            if llm_res.ok and isinstance(llm_res.data, dict):
                for k, v in llm_res.data.items():
                    clean_v = cls._sanitize_extracted_value(k, v)
                    if clean_v is not None:
                        res[k] = clean_v
                all_bullet_text = " ".join(res.get("bullets", []))
                extracted_nums = cls._extract_numbers(all_bullet_text)
                res["verified_numbers"] = sorted(list({n for n in extracted_nums if not n.startswith("[")}))
                changed = cls._compute_changed_fields(before, res)
                return res, {
                    "provider": llm_res.provider,
                    "model": llm_res.model,
                    "changed_fields": changed,
                    "error": None,
                }
            api_error = llm_res.error

        heuristic_out = cls._heuristic_autofill_project(cleaned_text, res)
        changed = cls._compute_changed_fields(before, heuristic_out)
        return heuristic_out, {
            "provider": "heuristic",
            "model": "offline-regex",
            "changed_fields": changed,
            "error": api_error,
        }

    @classmethod
    def scan_and_autofill_project(
        cls,
        raw_text: str,
        current_data: Optional[Dict[str, Any]] = None,
        api_key: Optional[str] = None,
        openai_api_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Backward-compatible wrapper returning only the updated project dict."""
        updated, _ = cls.scan_and_autofill_project_with_meta(
            raw_text=raw_text,
            current_data=current_data,
            api_key=api_key,
            openai_api_key=openai_api_key,
        )
        return updated

    # -------------------------------------------------------------------------
    # 3. DETERMINISTIC HEURISTIC PARSERS (OFFLINE ENGINE)
    # -------------------------------------------------------------------------

    @classmethod
    def _heuristic_autofill_profile(cls, text: str, existing: Dict[str, Any]) -> Dict[str, Any]:
        out = dict(existing)

        # Email
        email_match = re.search(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", text)
        if email_match:
            out["email"] = email_match.group(0)

        # Phone
        phone_match = re.search(r"(?:\(?\+?84\)?|0)[\s.-]*\d{2,3}[\s.-]*\d{3}[\s.-]*\d{3,4}", text)
        if phone_match:
            out["phone"] = phone_match.group(0).strip()

        # GPA
        gpa_match = re.search(r"GPA\s*[:=]?\s*(\d+(?:\.\d+)?(?:\s*\/\s*\d+(?:\.\d+)?)?)", text, re.IGNORECASE)
        if gpa_match:
            out["gpa"] = gpa_match.group(1).replace(" ", "")

        # Full Name heuristic (Vietnamese prefix -> English prefix -> CV header line 1)
        name_match = re.search(
            r"(?:tôi là|họ và tên[:\s]+|họ tên[:\s]+|tên[:\s]+|full\s*name\s*[:\-]\s*|name\s*[:\-]\s*)"
            r"([A-ZÀ-Ỹa-zà-ỹ,\s]{3,40})(?:,|\.|\n|sinh viên|học tại|tốt nghiệp|$)",
            text,
            re.IGNORECASE,
        )
        if name_match:
            out["full_name"] = name_match.group(1).strip().strip(",")
        else:
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            if lines:
                first_line = lines[0]
                section_headers = {
                    "summary", "profile", "about", "bio", "experience", "education",
                    "skills", "objective", "contact", "resume", "curriculum vitae", "cv",
                }
                tokens = [t for t in re.split(r"[\s,]+", first_line) if t]
                if (
                    2 <= len(tokens) <= 5
                    and len(first_line) <= 50
                    and first_line.lower() not in section_headers
                    and not re.search(r"[@:|/\\0-9]", first_line)
                    and re.fullmatch(r"[A-ZÀ-Ỹa-zà-ỹ,\.\-\s]+", first_line)
                    and all(tok[0].isupper() for tok in tokens)
                ):
                    out["full_name"] = first_line

        # University heuristic (VI + EN)
        uni_match = re.search(
            r"(?:đại học|trường đại học|đh|học tại|tốt nghiệp tại|university\s*[:\-]?|education\s*[:\-]?)\s+"
            r"([A-ZÀ-Ỹa-zà-ỹ0-9\s\-&]{3,50})(?:,|\.|\n|chuyên ngành|khoa|gpa|$)",
            text,
            re.IGNORECASE,
        )
        if uni_match:
            out["university"] = uni_match.group(1).strip()

        # Target Role (VI + EN prefixes -> CV pipe-separated headline)
        role_match = re.search(
            r"(?:ứng tuyển|mục tiêu|nhắm đến|vị trí|định hướng|chức danh|target\s*role|role|title|position)"
            r"[:\s]+(?:vào\s+)?(?:vị trí\s+)?([A-Za-z0-9\s\-/&|]{3,65}?)(?:,|\.|\n|$)",
            text,
            re.IGNORECASE,
        )
        if role_match:
            role_val = role_match.group(1).strip()
            out["target_role"] = role_val
            out["target_track"] = role_val
        else:
            role_keywords = (
                "engineer", "analyst", "developer", "scientist", "specialist", "architect",
                "manager", "consultant", "director", "lead", "intern", "researcher",
                "designer", "officer", "controller", "quant", "auditor", "governance",
                "kỹ sư", "chuyên viên", "phân tích", "quản lý",
            )
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            for ln in lines[:4]:
                if ln == out.get("full_name"):
                    continue
                if len(ln) <= 90 and ("|" in ln or any(kw in ln.lower() for kw in role_keywords)):
                    if not ln.lower().startswith(("summary", "experience", "education", "skills")):
                        out["target_role"] = ln
                        out["target_track"] = ln
                        break

        # Location heuristic (VI + EN)
        loc_match = re.search(
            r"(?:ở|sống tại|địa chỉ|location\s*[:\-]|based\s+in)\s*[:\s]*([A-ZÀ-Ỹa-zà-ỹ\s,]{3,40})(?:\.|\n|$)",
            text,
            re.IGNORECASE,
        )
        if loc_match:
            out["location"] = loc_match.group(1).strip().strip(",")

        # Certifications heuristic
        cert_match = re.search(r"(?:chứng chỉ|certifications?|certificates?|cert)[:\s]+([^\n\.]+)", text, re.IGNORECASE)
        if cert_match:
            raw_c = cert_match.group(1).strip()
            c_list = re.split(r",|\bvà\b|\band\b", raw_c)
            out["certifications"] = [c.strip() for c in c_list if c.strip()]

        return out

    @classmethod
    def _heuristic_autofill_experience(cls, text: str, existing: Dict[str, Any]) -> Dict[str, Any]:
        out = dict(existing)

        # Company
        comp_match = re.search(r"(?:công ty|tại công ty|làm việc tại|tại doanh nghiệp|tại)\s+([A-Z0-9][A-Za-z0-9\s&.-]{2,30})(?:,|\.|\n|với|từ|vào)", text, re.IGNORECASE)
        if comp_match:
            out["company"] = comp_match.group(1).strip()

        # Role
        role_match = re.search(r"(?:vị trí|chức vụ|vai trò|làm|role)[:\s]+([A-Za-z0-9\s\-/]{3,35})(?:,|\.|\n|tại|từ)", text, re.IGNORECASE)
        if role_match:
            out["role"] = role_match.group(1).strip()

        # Duration
        dur_match = re.search(r"(?:từ\s+)?(\d{1,2}\/\d{4})\s*(?:đến|-|–|to)\s*(\d{1,2}\/\d{4}|hiện tại|present)", text, re.IGNORECASE)
        if dur_match:
            out["duration"] = f"{dur_match.group(1)} – {dur_match.group(2)}"

        # Numbers
        raw_nums = cls._extract_numbers(text)
        out["verified_numbers"] = sorted(list({n for n in raw_nums if not n.startswith("[")}))

        # Generate bullets if missing
        if not out.get("bullets"):
            sentences = [s.strip() for s in re.split(r"[.\n]", text) if len(s.strip()) > 15]
            clean_bullets = []
            for s in sentences[:4]:
                if any(w in s.lower() for w in ["tôi", "làm", "phát triển", "xây dựng", "tối ưu", "đạt"]):
                    clean_bullets.append(s.capitalize() + ".")
            out["bullets"] = clean_bullets or [text[:120] + "..."]

        return out

    @classmethod
    def _heuristic_autofill_project(cls, text: str, existing: Dict[str, Any]) -> Dict[str, Any]:
        out = dict(existing)

        # Project name
        name_match = re.search(r"(?:dự án|tên dự án|project)[:\s]+([A-Za-z0-9\s_-]{3,40})(?:,|\.|\n|sử dụng|tech)", text, re.IGNORECASE)
        if name_match:
            out["name"] = name_match.group(1).strip()

        # Repo URL
        url_match = re.search(r"https?://(?:www\.)?github\.com/[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+", text)
        if url_match:
            out["repository"] = url_match.group(0)

        # Tech stack
        tech_match = re.search(r"(?:tech stack|công nghệ|ngôn ngữ|sử dụng)[:\s]+([A-Za-z0-9\s,./#+-]{3,50})(?:,|\.|\n|$)", text, re.IGNORECASE)
        if tech_match:
            out["tech_stack"] = tech_match.group(1).strip()

        raw_nums = cls._extract_numbers(text)
        out["verified_numbers"] = sorted(list({n for n in raw_nums if not n.startswith("[")}))

        if not out.get("bullets"):
            sentences = [s.strip() for s in re.split(r"[.\n]", text) if len(s.strip()) > 15]
            out["bullets"] = [s.capitalize() + "." for s in sentences[:3]] or [text[:120] + "..."]

        return out

    # -------------------------------------------------------------------------
    # 4. SERIALIZATION: FORM DATA -> VALID SSOT MARKDOWN
    # -------------------------------------------------------------------------

    @classmethod
    def serialize_ground_truth(cls, data: Dict[str, Any]) -> str:
        """Serializes form data into canonical GROUND_TRUTH.md table format."""
        full_name = data.get("full_name") or "[CANDIDATE_NAME]"
        email = data.get("email") or "[CONTACT_EMAIL]"
        phone = data.get("phone") or "[PHONE_NUMBER]"
        degree = data.get("degree_status") or "[GRADUATION_STATUS]"
        uni = data.get("university") or "[UNIVERSITY_NAME]"
        deg_str = f"{degree} — {uni}" if uni != "[UNIVERSITY_NAME]" else degree
        gpa = data.get("gpa") or "[GPA]"
        role = data.get("target_role") or "[TARGET_ROLE]"

        lines = [
            f"# GROUND TRUTH ANCHOR: IMMUTABLE CONSTANTS",
            f"<!-- Canonical Baseline Reference for {full_name} -->",
            "",
            "> [!IMPORTANT]",
            "> This file is the supreme anchor for zero-hallucination validation. AI agents and scripts must never alter these canonical values without explicit candidate consent.",
            "",
            "| Field | Canonical Value |",
            "| :--- | :--- |",
            f"| **Legal Full Name** | {full_name} |",
            f"| **Canonical Email** | {email} |",
            f"| **Phone Number** | {phone} |",
            f"| **Degree & Academic Status** | {deg_str} |",
            f"| **Official GPA** | {gpa} |",
            f"| **Target Track** | {role} |",
            f"| **Forbidden Term 1** | Senior Student (Use {degree} instead) |",
            f"| **Forbidden Term 2** | Unverified / Unearned Credentials |",
            "",
            "### Verified Certifications Registry",
        ]

        certs = data.get("certifications", [])
        if isinstance(certs, str):
            clean_certs = []
            for c_line in certs.splitlines():
                c_stripped = c_line.strip()
                if not c_stripped:
                    continue
                clean_c = re.sub(r"^(\d+\.|\-)\s*", "", c_stripped).strip()
                if clean_c:
                    clean_certs.append(clean_c)
            certs = clean_certs

        if certs:
            for idx, c in enumerate(certs, start=1):
                lines.append(f"{idx}. {c}")
        else:
            lines.append("1. [SAMPLE_VERIFIED_CERTIFICATION_1] (Issuing Body / Date)")
            lines.append("2. [SAMPLE_VERIFIED_CERTIFICATION_2] (Issuing Body / Date)")

        lines.append("")
        return "\n".join(lines)

    @classmethod
    def serialize_profile(cls, data: Dict[str, Any]) -> str:
        """Serializes form data into canonical profile.md format."""
        full_name = data.get("full_name") or "[CANDIDATE_NAME]"
        email = data.get("email") or "[CONTACT_EMAIL]"
        phone = data.get("phone") or "[PHONE_NUMBER]"
        location = data.get("location") or "[LOCATION]"
        linkedin = data.get("linkedin") or "[LINKEDIN_URL]"
        github = data.get("github") or "[GITHUB_USERNAME]"
        portfolio = data.get("portfolio") or "[PORTFOLIO_URL]"
        uni = data.get("university") or "[UNIVERSITY_NAME]"
        major = data.get("major") or "[DEGREE_MAJOR]"
        degree = data.get("degree_status") or "[GRADUATION_STATUS]"
        grad_date = data.get("expected_graduation") or "[EXPECTED_GRADUATION_DATE]"
        gpa = data.get("gpa") or "[GPA]"
        role = data.get("target_role") or "[TARGET_ROLE]"
        comp = data.get("core_competencies") or "[CORE_COMPETENCIES_LIST]"
        ind = data.get("target_industries") or "[TARGET_INDUSTRIES_LIST]"

        lines = [
            "# PERSONAL PROFILE & CANONICAL IDENTITY",
            f"<!-- Supreme SSOT Anchor for {full_name} -->",
            "",
            "## 1. Contact & Identification",
            f"- **Full Name**: {full_name}",
            f"- **Email**: {email}",
            f"- **Phone Number**: {phone}",
            f"- **Location**: {location}",
            f"- **LinkedIn**: {linkedin}",
            f"- **GitHub**: {github}",
            f"- **Portfolio Website**: {portfolio}",
            "",
            "## 2. Academic Background",
            f"- **Institution**: {uni}",
            f"- **Major / Field of Study**: {major}",
            f"- **Degree Status**: {degree}",
            f"- **Expected Graduation**: {grad_date}",
            f"- **Cumulative GPA**: {gpa}",
            "",
            "## 3. Career Positioning",
            f"- **Primary Track**: {role}",
            f"- **Core Competencies**: {comp}",
            f"- **Target Industries**: {ind}",
            "",
        ]
        return "\n".join(lines)

    @classmethod
    def _extract_bullet_keywords(cls, text: str, seeds: List[str]) -> List[str]:
        known_terms = (
            "Python", "SQL", "Excel", "Git", "Docker", "C++", "C#", ".NET", "CI/CD",
            "Linux", "Spark", "dbt", "PostgreSQL", "BigQuery", "FastAPI", "PyTorch",
            "Pandas", "NumPy", "Polars", "DuckDB", "SQLite", "Airflow", "Kubernetes",
            "Monte Carlo", "DCF", "Variance Analysis", "IFRS", "VaR", "Backtesting",
            "ETL", "REST API", "Machine Learning", "Scikit-learn", "Automation",
            "Reconciliation", "Dashboard", "Analytics", "Pipeline", "Audit",
        )
        kws: List[str] = [s.strip() for s in seeds if s and s.strip()]
        seen = {k.lower() for k in kws}
        for term in known_terms:
            if term.lower() in seen:
                continue
            pat = r"(?<![a-zA-Z0-9_])" + re.escape(term) + r"(?![a-zA-Z0-9_])"
            if re.search(pat, text, re.IGNORECASE):
                kws.append(term)
                seen.add(term.lower())
            if len(kws) >= 8:
                break
        return kws

    @classmethod
    def serialize_experience(cls, data: Dict[str, Any]) -> str:
        """Serializes form data into standardized Experience entry with YAML Frontmatter."""
        entry_id = str(data.get("id") or "exp_entry_01")
        company = str(data.get("company") or "[SAMPLE_COMPANY]")
        role = str(data.get("role") or "[SAMPLE_ROLE]")
        duration = str(data.get("duration") or "[START_DATE] – [END_DATE]")
        location = str(data.get("location") or "[LOCATION]")
        dept = str(data.get("department") or "[DEPARTMENT_NAME]")

        # Collect verified numbers
        bullets = [str(b) for b in (data.get("bullets") or [])]
        all_bullet_str = " ".join(bullets)
        auto_nums = cls._extract_numbers(all_bullet_str)
        declared_nums = [str(n) for n in (data.get("verified_numbers") or []) if n is not None]
        combined_nums = sorted(list({n for n in (list(auto_nums) + declared_nums) if not n.startswith("[")}))

        nums_yaml = json.dumps(combined_nums, ensure_ascii=False)

        lines = [
            "---",
            f"id: {json.dumps(entry_id, ensure_ascii=False)}",
            f"company: {json.dumps(company, ensure_ascii=False)}",
            f"role: {json.dumps(role, ensure_ascii=False)}",
            f"duration: {json.dumps(duration, ensure_ascii=False)}",
            f"location: {json.dumps(location, ensure_ascii=False)}",
            f"department: {json.dumps(dept, ensure_ascii=False)}",
            f"verified_numbers: {nums_yaml}",
            "bullet_pool:",
        ]

        for idx, b in enumerate(bullets, start=1):
            b_kws = cls._extract_bullet_keywords(b, [company, role])
            lines.append(f'  - id: {json.dumps(f"b{idx}", ensure_ascii=False)}')
            lines.append(f'    text: {json.dumps(b, ensure_ascii=False)}')
            lines.append(f"    keywords: {json.dumps(b_kws, ensure_ascii=False)}")

        lines.extend([
            "---",
            "",
            f"# WORK EXPERIENCE: {company} — {role}",
            "",
            "## 1. Role Metadata",
            f"- **Company**: {company}",
            f"- **Role Title**: {role}",
            f"- **Duration**: {duration}",
            f"- **Location**: {location}",
            f"- **Department**: {dept}",
            "",
            "## 2. Harvard Bullet Points for CV",
        ])

        for b in bullets:
            lines.append(f"- {b}")

        lines.append("")
        return "\n".join(lines)

    @classmethod
    def serialize_project(cls, data: Dict[str, Any]) -> str:
        """Serializes form data into standardized Project entry with YAML Frontmatter."""
        entry_id = str(data.get("id") or "proj_entry_01")
        name = str(data.get("name") or "[PROJECT_NAME]")
        repo = str(data.get("repository") or data.get("repo_url") or "[GITHUB_REPOSITORY_URL]")
        timeline = str(data.get("timeline") or "[PROJECT_TIMELINE]")
        tech_raw = data.get("tech_stack", "")
        if isinstance(tech_raw, list):
            tech_items = [str(t).strip() for t in tech_raw if t is not None and str(t).strip()]
        else:
            tech_items = [t.strip() for t in str(tech_raw).split(",") if t.strip()]

        bullets = [str(b) for b in (data.get("bullets") or [])]
        all_bullet_str = " ".join(bullets)
        auto_nums = cls._extract_numbers(all_bullet_str)
        declared_nums = [str(n) for n in (data.get("verified_numbers") or []) if n is not None]
        combined_nums = sorted(list({n for n in (list(auto_nums) + declared_nums) if not n.startswith("[")}))

        nums_yaml = json.dumps(combined_nums, ensure_ascii=False)
        tech_yaml = json.dumps(tech_items, ensure_ascii=False)

        lines = [
            "---",
            f"id: {json.dumps(entry_id, ensure_ascii=False)}",
            f"name: {json.dumps(name, ensure_ascii=False)}",
            f"repository: {json.dumps(repo, ensure_ascii=False)}",
            f"tech_stack: {tech_yaml}",
            f"timeline: {json.dumps(timeline, ensure_ascii=False)}",
            f"verified_numbers: {nums_yaml}",
            "bullet_pool:",
        ]

        for idx, b in enumerate(bullets, start=1):
            b_kws = cls._extract_bullet_keywords(b, [name] + tech_items[:3])
            lines.append(f'  - id: {json.dumps(f"p{idx}", ensure_ascii=False)}')
            lines.append(f'    text: {json.dumps(b, ensure_ascii=False)}')
            lines.append(f"    keywords: {json.dumps(b_kws, ensure_ascii=False)}")

        lines.extend([
            "---",
            "",
            f"# TECHNICAL PROJECT: {name}",
            "",
            "## 1. Project Overview",
            f"- **Project Name**: {name}",
            f"- **Repository**: {repo}",
            f"- **Tech Stack**: {', '.join(tech_items)}",
            f"- **Timeline**: {timeline}",
            "",
            "## 2. Harvard Bullet Points for CV",
        ])

        for b in bullets:
            lines.append(f"- {b}")

        lines.append("")
        return "\n".join(lines)

    # -------------------------------------------------------------------------
    # 5. GEMINI / OPENAI JSON EXTRACTOR (DELEGATED TO LLMClientAdapter)
    # -------------------------------------------------------------------------

    @classmethod
    def _call_gemini_json_extractor(
        cls,
        api_key: str,
        prompt: str,
        target_schema: Dict[str, Any],
        system_instruction: str,
        openai_api_key: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Invokes centralized LLMClientAdapter to extract structured JSON."""
        if LLMClientAdapter is None:
            return None
        adapter = LLMClientAdapter()
        result = adapter.extract_json(
            prompt=prompt,
            target_schema=target_schema,
            system_instruction=system_instruction,
            gemini_api_key=api_key,
            openai_api_key=openai_api_key,
        )
        return result.data if (result.ok and isinstance(result.data, dict)) else None
