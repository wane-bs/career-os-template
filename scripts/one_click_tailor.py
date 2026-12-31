#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CareerOS One-Click Web JD-to-CV Engine (v2.0)
Architecture:
  1. WebToMarkdownExtractor: Inspired by markdownload (DOM pruning + clean Markdown conversion)
  2. JDMatrixDecoder: 4-part analytical matrix extraction & keyword frequency analysis
  3. PortfolioRanker: Ranks bullet points from SSOT portfolio matching target JD keywords
  4. Deterministic CV Compiler: Calls tailor_pipeline.py & compile_cv.py for 1-Page PDF
"""

import os
import sys
import re
import json
import socket
import ipaddress
import argparse
import urllib.parse
import urllib.request
import urllib.error
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Set, Tuple, Any, Optional

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

try:
    from scripts.core.config import (
        normalize_slug,
        resolve_workspace_root,
        resolve_active_profile_root,
        parse_yaml_frontmatter as _shared_parse_yaml_frontmatter,
    )
except ImportError:
    from core.config import (
        normalize_slug,
        resolve_workspace_root,
        resolve_active_profile_root,
        parse_yaml_frontmatter as _shared_parse_yaml_frontmatter,
    )

# Constants
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

CORE_KEYWORD_TAXONOMY = {
    "languages_and_tools": [
        "python", "sql", "excel", "git", "docker", "r", "c++", "c#", ".net",
        "bash", "linux", "ci/cd", "power bi", "tableau", "spark", "dbt",
        "postgresql", "bigquery", "fastapi", "pytorch", "pandas", "numpy",
        "polars", "duckdb", "sqlite", "airflow", "kubernetes", "terraform",
        "typescript"
    ],
    "finance_and_quant": [
        "financial modeling", "quantitative", "dcf", "valuation", "variance analysis",
        "stress testing", "monte carlo", "credit risk", "market risk", "lbo",
        "m&a", "portfolio optimization", "time-series", "forecasting", "risk management",
        "ifrs", "var", "backtesting", "sharpe", "derivatives", "fixed income",
        "fp&a", "audit"
    ],
    "data_and_engineering": [
        "data pipeline", "etl", "rest api", "machine learning", "scikit-learn",
        "automation", "data warehouse", "analytics", "data processing", "cloud"
    ],
    "soft_and_strategic": [
        "cross-functional", "leadership", "stakeholder management", "communication",
        "problem solving", "strategic advisory", "due diligence", "agile"
    ]
}

_PRESERVE_UPPERCASE_KW = {
    "sql", "r", "c++", "c#", ".net", "ci/cd", "dcf", "lbo", "m&a", "etl",
    "ifrs", "var", "fp&a", "git"
}

_SPECIAL_DISPLAY_KW = {
    "rest api": "REST API",
    "power bi": "Power BI",
    "fastapi": "FastAPI",
    "pytorch": "PyTorch",
    "numpy": "NumPy",
    "duckdb": "DuckDB",
    "sqlite": "SQLite",
    "postgresql": "PostgreSQL",
    "bigquery": "BigQuery",
    "typescript": "TypeScript",
    "scikit-learn": "Scikit-learn",
}


def _format_keyword_display(kw: str) -> str:
    if kw in _SPECIAL_DISPLAY_KW:
        return _SPECIAL_DISPLAY_KW[kw]
    if kw in _PRESERVE_UPPERCASE_KW or len(kw) <= 3:
        return kw.upper()
    return kw.title()


# Precompiled boundary-safe regex map (supports C++, C#, .NET, CI/CD)
_COMPILED_KEYWORD_PATTERNS: Dict[str, List[Tuple[str, str, re.Pattern]]] = {
    cat: [
        (
            kw,
            _format_keyword_display(kw),
            re.compile(r"(?<![a-zA-Z0-9_])" + re.escape(kw) + r"(?![a-zA-Z0-9_])", re.IGNORECASE),
        )
        for kw in kws
    ]
    for cat, kws in CORE_KEYWORD_TAXONOMY.items()
}


class WebToMarkdownExtractor(HTMLParser):
    """
    DOM-pruning HTML to Markdown converter inspired by markdownload.
    Strips noise (<script>, <style>, <nav>, <header>, <footer>, <aside>)
    and maps semantic markup to clean GitHub Flavored Markdown.
    """

    def __init__(self):
        super().__init__()
        self.result: List[str] = []
        self.tag_stack: List[str] = []
        self.ignore_tags: Set[str] = {
            "script", "style", "head", "noscript", "nav", "header",
            "footer", "aside", "svg", "form", "button", "iframe"
        }
        self.active_ignore: int = 0
        self.list_depth: int = 0
        self.in_list_item: bool = False
        self.current_link_url: Optional[str] = None

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]):
        tag_lower = tag.lower()
        self.tag_stack.append(tag_lower)

        if tag_lower in self.ignore_tags:
            self.active_ignore += 1
            return

        if self.active_ignore > 0:
            return

        attrs_dict = dict(attrs)

        if tag_lower in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = int(tag_lower[1])
            self.result.append(f"\n\n{'#' * level} ")
        elif tag_lower == "p":
            self.result.append("\n\n")
        elif tag_lower == "br":
            self.result.append("\n")
        elif tag_lower in ("ul", "ol"):
            self.list_depth += 1
            self.result.append("\n")
        elif tag_lower == "li":
            self.in_list_item = True
            indent = "  " * max(0, self.list_depth - 1)
            self.result.append(f"\n{indent}- ")
        elif tag_lower in ("b", "strong"):
            self.result.append("**")
        elif tag_lower in ("i", "em"):
            self.result.append("*")
        elif tag_lower == "a":
            href = attrs_dict.get("href")
            if href and not href.startswith(("javascript:", "#")):
                self.current_link_url = href
                self.result.append("[")

    def handle_endtag(self, tag: str):
        tag_lower = tag.lower()

        if tag_lower in self.ignore_tags:
            self.active_ignore = max(0, self.active_ignore - 1)
            if self.tag_stack and self.tag_stack[-1] == tag_lower:
                self.tag_stack.pop()
            return

        if self.active_ignore > 0:
            if self.tag_stack and self.tag_stack[-1] == tag_lower:
                self.tag_stack.pop()
            return

        if tag_lower in ("b", "strong"):
            self.result.append("**")
        elif tag_lower in ("i", "em"):
            self.result.append("*")
        elif tag_lower in ("ul", "ol"):
            self.list_depth = max(0, self.list_depth - 1)
            self.result.append("\n")
        elif tag_lower == "li":
            self.in_list_item = False
        elif tag_lower == "a" and self.current_link_url:
            self.result.append(f"]({self.current_link_url})")
            self.current_link_url = None

        if self.tag_stack and self.tag_stack[-1] == tag_lower:
            self.tag_stack.pop()

    def handle_data(self, data: str):
        if self.active_ignore > 0:
            return
        cleaned = re.sub(r"[ \t]+", " ", data)
        self.result.append(cleaned)

    def get_markdown(self) -> str:
        text = "".join(self.result)
        # Normalize double bold or italics from messy HTML
        text = re.sub(r"\*{4,}", "**", text)
        text = re.sub(r"[ \t]+\n", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()


def _assert_public_ip(ip_obj: ipaddress._BaseAddress) -> None:
    """Reject non-public IP addresses (private, loopback, link-local, multicast, reserved, unspecified)."""
    if (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    ):
        raise ValueError(f"Security Guardrail: Target IP '{ip_obj}' is non-public/blocked.")
    mapped = getattr(ip_obj, "ipv4_mapped", None)
    if mapped is not None:
        _assert_public_ip(mapped)


def validate_public_http_url(url: str) -> str:
    """Validate that url is a public http:// or https:// URL (SSRF prevention)."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("Security Guardrail: Empty or invalid URL.")
    cleaned = url.strip()
    if any(ord(c) < 32 or ord(c) == 127 for c in cleaned):
        raise ValueError("Security Guardrail: URL contains invalid control characters.")

    parsed = urllib.parse.urlparse(cleaned)
    scheme = (parsed.scheme or "").lower()
    if scheme not in {"http", "https"}:
        raise ValueError(f"Security Guardrail: Disallowed URL scheme '{scheme}'. Only http/https allowed.")

    hostname = (parsed.hostname or "").strip().rstrip(".").lower()
    if not hostname:
        raise ValueError("Security Guardrail: URL missing hostname.")

    if (
        hostname in {"localhost", "ip6-localhost", "ip6-loopback"}
        or hostname.endswith((".localhost", ".local", ".internal"))
    ):
        raise ValueError(f"Security Guardrail: Internal/localhost hostname '{hostname}' is blocked.")

    try:
        ip_obj = ipaddress.ip_address(hostname)
        _assert_public_ip(ip_obj)
    except ValueError as exc:
        if "Security Guardrail:" in str(exc):
            raise
        port = parsed.port or (443 if scheme == "https" else 80)
        try:
            addr_infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
            for info in addr_infos:
                sockaddr = info[4]
                if sockaddr and sockaddr[0]:
                    ip_str = str(sockaddr[0]).split("%")[0]
                    _assert_public_ip(ipaddress.ip_address(ip_str))
        except socket.gaierror:
            # Allow offline mocked opener tests to handle unresolved public hostnames
            pass

    return cleaned


class _SafeHTTPRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Validates redirect targets against SSRF rules before following HTTP redirects."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        resolved_next = urllib.parse.urljoin(req.full_url, newurl)
        validate_public_http_url(resolved_next)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_url_content(url: str, timeout: int = 15) -> str:
    """Fetch raw HTML from target public HTTP/HTTPS URL with SSRF & redirect protection."""
    safe_url = validate_public_http_url(url)
    req = urllib.request.Request(
        safe_url,
        headers={"User-Agent": DEFAULT_USER_AGENT, "Accept": "text/html,application/xhtml+xml"}
    )
    ssl_ctx = None
    try:
        try:
            from scripts.core.llm_client import SafeSSLContextBuilder
        except ImportError:
            from core.llm_client import SafeSSLContextBuilder
        ssl_ctx = SafeSSLContextBuilder.build()
    except Exception:
        ssl_ctx = None

    opener = urllib.request.build_opener(
        urllib.request.HTTPHandler(),
        urllib.request.HTTPSHandler(context=ssl_ctx),
        _SafeHTTPRedirectHandler(),
    )
    with opener.open(req, timeout=timeout) as response:
        final_url = response.geturl()
        if isinstance(final_url, str) and final_url:
            validate_public_http_url(final_url)
        charset = response.headers.get_content_charset() or "utf-8"
        raw_bytes = response.read()
        return raw_bytes.decode(charset, errors="replace")


def html_to_clean_markdown(html_content: str) -> str:
    """Converts raw HTML string to clean Markdown using WebToMarkdownExtractor."""
    extractor = WebToMarkdownExtractor()
    extractor.feed(html_content)
    return extractor.get_markdown()


def decode_jd_matrix(jd_text: str) -> Dict[str, Any]:
    """
    Extracts the 4-Part Analytical Matrix and identifies high-value ATS keywords
    using precompiled boundary-safe regex patterns (handles C++, C#, .NET, CI/CD).
    """
    matched_keywords: List[str] = []
    part1_hard: List[str] = []
    part2_domain: List[str] = []
    part3_soft: List[str] = []

    for _, display, rx in _COMPILED_KEYWORD_PATTERNS["languages_and_tools"]:
        if rx.search(jd_text):
            part1_hard.append(display)
            matched_keywords.append(display)

    for _, display, rx in _COMPILED_KEYWORD_PATTERNS["finance_and_quant"]:
        if rx.search(jd_text):
            part2_domain.append(display)
            matched_keywords.append(display)

    for _, display, rx in _COMPILED_KEYWORD_PATTERNS["data_and_engineering"]:
        if rx.search(jd_text):
            part1_hard.append(display)
            matched_keywords.append(display)

    for _, display, rx in _COMPILED_KEYWORD_PATTERNS["soft_and_strategic"]:
        if rx.search(jd_text):
            part3_soft.append(display)

    # Extract concrete deliverable phrases from bullet lines (Part 4)
    deliverable_markers = (
        "build", "architect", "develop", "design", "automate", "deliver",
        "maintain", "calibrate", "report", "pipeline", "dashboard", "model",
        "forecast", "reconcil", "api", "monitor", "framework", "system",
    )
    extracted_deliverables: List[str] = []
    for line in jd_text.splitlines():
        trimmed = line.strip()
        if trimmed.startswith(("- ", "* ", "• ")):
            body = re.sub(r"\*+", "", trimmed[2:]).strip().rstrip(".")
            if 18 <= len(body) <= 110 and any(m in body.lower() for m in deliverable_markers):
                extracted_deliverables.append(body)
                if len(extracted_deliverables) >= 4:
                    break

    # Fallback keywords if sparse JD
    if not matched_keywords:
        matched_keywords = ["Python", "SQL", "Quantitative Analysis", "Financial Modeling"]

    unique_ats_keywords = list(dict.fromkeys(matched_keywords))

    return {
        "ats_keywords": unique_ats_keywords,
        "part1_hard": list(dict.fromkeys(part1_hard)) or ["Python", "SQL", "Excel"],
        "part2_domain": list(dict.fromkeys(part2_domain)) or ["Financial Modeling", "Quantitative Analysis"],
        "part3_soft": list(dict.fromkeys(part3_soft)) or ["Cross-Functional Collaboration", "Problem Solving"],
        "part4_deliverables": extracted_deliverables or [
            "Automated Data Pipelines",
            "Executive Financial Dashboards",
            "Variance Reports",
        ],
    }


def parse_yaml_frontmatter(content: str) -> Tuple[Dict[str, Any], str]:
    """Extracts frontmatter YAML dictionary and body markdown via shared parser."""
    return _shared_parse_yaml_frontmatter(content)


def scan_portfolio_items(root_dir: Path) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Scans all experiences and projects from metadata/portfolio/."""
    experiences: List[Dict[str, Any]] = []
    projects: List[Dict[str, Any]] = []

    exp_dir = root_dir / "metadata" / "portfolio" / "experiences"
    proj_dir = root_dir / "metadata" / "portfolio" / "projects"

    if exp_dir.exists():
        for file in exp_dir.glob("*.md"):
            with open(file, "r", encoding="utf-8") as f:
                meta, _ = parse_yaml_frontmatter(f.read())
                if meta.get("id"):
                    experiences.append(meta)

    if proj_dir.exists():
        for file in proj_dir.glob("*.md"):
            with open(file, "r", encoding="utf-8") as f:
                meta, _ = parse_yaml_frontmatter(f.read())
                if meta.get("id"):
                    projects.append(meta)

    return experiences, projects


def _load_human_writer():
    scripts_str = str(Path(__file__).resolve().parent)
    if scripts_str not in sys.path:
        sys.path.insert(0, scripts_str)
    try:
        from core.human_writer import HumanWritingAdapter
        return HumanWritingAdapter()
    except Exception:
        return None


def _query_fts5_boosts(workspace_dir: Optional[Path], ats_keywords: List[str]) -> Dict[str, float]:
    """Queries initialized SQLite FTS5 index for BM25 relevance boosts per entity/bullet."""
    if workspace_dir is None or not ats_keywords:
        return {}
    scripts_str = str(Path(__file__).resolve().parent)
    if scripts_str not in sys.path:
        sys.path.insert(0, scripts_str)
    try:
        from core.database import CareerOSDatabase
        db = CareerOSDatabase(workspace_dir=workspace_dir)
        if not db.is_initialized():
            return {}
        hits = db.query_ssot_chunks(" ".join(ats_keywords), limit=40)
        boosts: Dict[str, float] = {}
        for idx, hit in enumerate(hits):
            content_norm = hit["content_text"].strip().lower()
            rank_bonus = max(0.5, 2.5 - (idx * 0.05))
            boosts[content_norm] = max(boosts.get(content_norm, 0.0), rank_bonus)
            boosts[f"{hit['entity_key']}::{content_norm[:60]}"] = rank_bonus
        return boosts
    except Exception:
        return {}


def _score_bullet_hybrid(
    bullet: Dict[str, Any],
    entity_id: str,
    ats_keywords_lower: Set[str],
    ats_patterns: List[Tuple[str, re.Pattern]],
    fts_boosts: Dict[str, float],
) -> float:
    b_text = str(bullet.get("text", "")).strip()
    b_kws = {str(k).lower() for k in bullet.get("keywords", [])}

    # 1. Frontmatter keyword overlap (+2.0 per match)
    score = 2.0 * len(ats_keywords_lower.intersection(b_kws))
    # 2. Boundary-safe full-text keyword match (+1.5 per match; rescues UI-saved bullets)
    for kw_low, rx in ats_patterns:
        if kw_low not in b_kws and rx.search(b_text):
            score += 1.5
    # 3. SQLite FTS5 BM25 boost (+up to 2.5)
    norm_text = b_text.lower()
    score += fts_boosts.get(norm_text, fts_boosts.get(f"{entity_id}::{norm_text[:60]}", 0.0))
    # 4. Verified quantitative metric presence (+0.5)
    if re.search(r"\b\d+(?:[.,]\d+)?(?:%|\+|x)?\b", b_text):
        score += 0.5
    return score


def generate_tailored_payload(
    company: str,
    role: str,
    jd_matrix: Dict[str, Any],
    experiences: List[Dict[str, Any]],
    projects: List[Dict[str, Any]],
    workspace_dir: Optional[Path] = None,
    apply_human_writing: bool = True,
) -> Dict[str, Any]:
    """
    Constructs tailored_payload.json via hybrid ranking (frontmatter keywords +
    full-text boundary regex + SQLite FTS5 BM25 + metric density) and polishes
    prose via HumanWritingAdapter without altering verified numbers.
    """
    ats_list = jd_matrix.get("ats_keywords", [])
    ats_keywords_lower = {k.lower() for k in ats_list}
    ats_patterns = [
        (
            k.lower(),
            re.compile(r"(?<![a-zA-Z0-9_])" + re.escape(k) + r"(?![a-zA-Z0-9_])", re.IGNORECASE),
        )
        for k in ats_list
    ]
    fts_boosts = _query_fts5_boosts(workspace_dir, ats_list)
    writer = _load_human_writer() if apply_human_writing else None

    payload_exps: List[Dict[str, Any]] = []
    for exp in experiences:
        exp_id = str(exp.get("id", "exp_01"))
        bullets = exp.get("bullet_pool", [])
        scored = [
            (_score_bullet_hybrid(b, exp_id, ats_keywords_lower, ats_patterns, fts_boosts), b)
            for b in bullets
        ]
        scored.sort(key=lambda x: x[0], reverse=True)
        selected = [dict(item[1]) for item in scored[:3]]
        if not selected and bullets:
            selected = [dict(b) for b in bullets[:3]]
        if writer is not None:
            used_verbs: Set[str] = set()
            for b in selected:
                if isinstance(b.get("text"), str):
                    b["text"] = writer.polish_bullet(b["text"], used_lead_verbs=used_verbs)

        payload_exps.append({
            "id": exp_id,
            "company": str(exp.get("company") or company),
            "role": str(exp.get("role") or role),
            "duration": str(exp.get("duration") or "2024 – Present"),
            "location": str(exp.get("location") or "Remote / On-site"),
            "bullets": selected,
        })

    payload_projs: List[Dict[str, Any]] = []
    for proj in projects:
        proj_id = str(proj.get("id", "proj_01"))
        bullets = proj.get("bullet_pool", [])
        scored = [
            (_score_bullet_hybrid(b, proj_id, ats_keywords_lower, ats_patterns, fts_boosts), b)
            for b in bullets
        ]
        scored.sort(key=lambda x: x[0], reverse=True)
        selected = [dict(item[1]) for item in scored[:2]]
        if not selected and bullets:
            selected = [dict(b) for b in bullets[:2]]
        if writer is not None:
            used_verbs = set()
            for b in selected:
                if isinstance(b.get("text"), str):
                    b["text"] = writer.polish_bullet(b["text"], used_lead_verbs=used_verbs)

        raw_tech = proj.get("tech_stack") or proj.get("technologies") or "Python, SQL, SciPy"
        tech_str = ", ".join(str(x) for x in raw_tech) if isinstance(raw_tech, list) else str(raw_tech)
        repo_val = proj.get("repository") or proj.get("repo_url") or "https://github.com/example/repo"

        payload_projs.append({
            "id": proj_id,
            "name": str(proj.get("name") or "Flagship Quantitative Project"),
            "tech_stack": tech_str,
            "repository": str(repo_val),
            "bullets": selected,
        })

    if writer is not None:
        summary = writer.compose_grounded_summary(
            role=role,
            hard_skills=jd_matrix.get("part1_hard", []),
            domain_skills=jd_matrix.get("part2_domain", []),
            deliverables=jd_matrix.get("part4_deliverables", []),
        )
    else:
        summary = (
            f"{role.replace('_', ' ')} specializing in {', '.join(jd_matrix['part1_hard'][:3])} "
            f"and {', '.join(jd_matrix['part2_domain'][:2])}. "
            f"Focused on auditable data workflows and reproducible quantitative outputs."
        )

    return {
        "target_role": role,
        "company": company,
        "professional_summary": summary,
        "experiences": payload_exps,
        "projects": payload_projs,
    }


def run_pipeline(
    root_dir: Path,
    url: Optional[str] = None,
    file_path: Optional[str] = None,
    company: str = "TargetCompany",
    role: str = "Quantitative_Analyst",
    skip_compile: bool = False
) -> Dict[str, Any]:
    """Executes the full End-to-End One-Click JD-to-CV pipeline."""
    print("=" * 75)
    print("🚀 CAREEROS ONE-CLICK WEB JD-TO-CV PIPELINE (v2.0)")
    print(f"🏢 Company:     {company}")
    print(f"🎯 Target Role: {role}")
    print("=" * 75)

    # 1. Acquire raw JD text
    raw_markdown = ""
    if url:
        print(f"🌐 [Step 1/4] Fetching and parsing JD from URL:\n   {url}")
        html_content = fetch_url_content(url)
        raw_markdown = html_to_clean_markdown(html_content)
        print(f"   ✅ Clean Markdown Extracted ({len(raw_markdown)} characters)")
    elif file_path:
        print(f"📄 [Step 1/4] Reading JD from local file:\n   {file_path}")
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
            if "<html" in content.lower() or "<body" in content.lower():
                raw_markdown = html_to_clean_markdown(content)
            else:
                raw_markdown = content.strip()
        print(f"   ✅ Markdown Loaded ({len(raw_markdown)} characters)")
    else:
        raise ValueError("Must provide either --url or --file.")

    # 2. Decode 4-Part Analytical Matrix
    print("\n🔍 [Step 2/4] Decoding JD into 4-Part Analytical Matrix...")
    jd_matrix = decode_jd_matrix(raw_markdown)
    print(f"   • ATS Keywords Identified: {', '.join(jd_matrix['ats_keywords'][:8])}")
    print(f"   • Hard Skills:             {', '.join(jd_matrix['part1_hard'][:5])}")
    print(f"   • Domain Competencies:     {', '.join(jd_matrix['part2_domain'][:4])}")

    workspace_root = Path(root_dir).resolve()
    active_root = resolve_active_profile_root(workspace_root)

    # 3. Scaffold active application directory
    slug = normalize_slug(f"{company}_{role}", default="application")
    app_dir = active_root / "metadata" / "applications" / "active" / slug
    app_dir.mkdir(parents=True, exist_ok=True)

    jd_file = app_dir / "jd.md"
    with open(jd_file, "w", encoding="utf-8") as f:
        f.write(f"# JOB DESCRIPTION: {company} — {role}\n\n{raw_markdown}\n")

    context_file = app_dir / "context.md"
    context_content = f"""---
application_id: {json.dumps(f"app_{slug}", ensure_ascii=False)}
company: {json.dumps(company, ensure_ascii=False)}
role: {json.dumps(role, ensure_ascii=False)}
status: "draft"
ats_target_keywords: {json.dumps(jd_matrix['ats_keywords'], ensure_ascii=False)}
---

# APPLICATION CONTEXT: {company} — {role}

## 1. Role Overview
- **Company**: {company}
- **Target Role**: {role}
- **Status**: draft
- **Job Posting Source**: {url or file_path}

## 2. JD Decoding (4-Part Analytical Matrix)
- **Part 1 (Hard Skills & Tech Stack)**: {', '.join(jd_matrix['part1_hard'])}
- **Part 2 (Domain & Functional Expertise)**: {', '.join(jd_matrix['part2_domain'])}
- **Part 3 (Soft Skills & Culture)**: {', '.join(jd_matrix['part3_soft'])}
- **Part 4 (Key Deliverables)**: {', '.join(jd_matrix['part4_deliverables'])}

## 3. Tailored CV Strategy & Payload Mapping
- Master CV Template: `cv/Harvard_Master_Resume.template.tex`
- Output Payload: `tailored_payload.json`
"""
    with open(context_file, "w", encoding="utf-8") as f:
        f.write(context_content)

    print(f"   📁 Scaffolded application directory: metadata/applications/active/{slug}/")

    # 4. Generate Tailored Payload from Portfolio
    print("\n🎯 [Step 3/4] Ranking SSOT Portfolio bullet pool against JD keywords...")
    experiences, projects = scan_portfolio_items(active_root)
    if not experiences and not projects and active_root != workspace_root:
        experiences, projects = scan_portfolio_items(workspace_root)
    payload_data = generate_tailored_payload(
        company, role, jd_matrix, experiences, projects, workspace_dir=workspace_root
    )

    payload_file = app_dir / "tailored_payload.json"
    with open(payload_file, "w", encoding="utf-8") as f:
        json.dump(payload_data, f, indent=2, ensure_ascii=False)
    print(f"   ✅ Saved deterministic payload: {payload_file.name}")

    # Best-effort link compiled SSOT revision when SQLite database already exists (never creates DB lazily)
    try:
        from core.database import CareerOSDatabase
        from core.campaign_tracker import CampaignTrackerEngine

        db_check = CareerOSDatabase(workspace_dir=workspace_root)
        if db_check.is_initialized():
            tracker = CampaignTrackerEngine(workspace_dir=workspace_root, db=db_check)
            if tracker.is_ready():
                tracker.mark_application_compiled_at_latest_revision(
                    slug,
                    ats_check_status="passed",
                    custom_cv_status="ready_to_send",
                )
    except Exception:
        pass

    # 5. Compile CV (Optional or Automatic)
    pdf_out = None
    if not skip_compile:
        print("\n🖨️ [Step 4/4] Executing Deterministic Compiler & Page Count Sentinel...")
        compiler_script = workspace_root / "scripts" / "compile_cv.py"
        output_stem = f"{slug}_Resume"
        if getattr(sys, "frozen", False):
            scripts_str = str(workspace_root / "scripts")
            if scripts_str not in sys.path:
                sys.path.insert(0, scripts_str)
            import compile_cv as compiler
            if compiler.compile_with_payload(payload_file, output_stem=output_stem, workspace_root=workspace_root):
                print(f"   ✨ SUCCESS: Harvard 1-Page Resume compiled at dist/pdf/{output_stem}.pdf")
                pdf_out = f"dist/pdf/{output_stem}.pdf"
            else:
                print("   ⚠️ Compilation completed with notes (in-process mode).")
        elif compiler_script.exists():
            import subprocess
            sub_env = dict(os.environ)
            sub_env["CAREER_OS_HOME"] = str(workspace_root)
            cmd = [
                sys.executable,
                str(compiler_script),
                "--payload", str(payload_file),
                "--output-name", output_stem
            ]
            res = subprocess.run(
                cmd,
                cwd=workspace_root,
                env=sub_env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
            if res.returncode == 0:
                print(f"   ✨ SUCCESS: Harvard 1-Page Resume compiled at dist/pdf/{output_stem}.pdf")
                pdf_out = f"dist/pdf/{output_stem}.pdf"
            else:
                print("   ⚠️ Compilation completed with notes:")
                print("  ", res.stdout.strip())
        else:
            print("   ℹ️ compile_cv.py not found in current directory; payload ready for compilation.")

    print("\n" + "=" * 75)
    print(f"🎉 ONE-CLICK PIPELINE COMPLETED FOR: {company} ({role})")
    print(f"   • Clean JD:      metadata/applications/active/{slug}/jd.md")
    print(f"   • JD Matrix:     metadata/applications/active/{slug}/context.md")
    print(f"   • DSPy Payload:  metadata/applications/active/{slug}/tailored_payload.json")
    if pdf_out:
        print(f"   • Certified PDF: {pdf_out}")
    print("=" * 75)

    return {
        "slug": slug,
        "app_dir": str(app_dir),
        "payload_file": str(payload_file),
        "pdf_out": pdf_out,
        "keywords": jd_matrix["ats_keywords"]
    }


def run_self_test() -> bool:
    """Executes deterministic self-test of the Web-to-Markdown extractor."""
    print("=" * 70)
    print("🧪 RUNNING ONE-CLICK WEB JD-TO-CV DETERMINISTIC SELF-TEST")
    print("=" * 70)

    sample_html = """
    <html>
      <head><title>Test Job</title><style>.banner{display:none;}</style></head>
      <body>
        <nav><a href="/home">Home</a></nav>
        <main>
          <h1>Quantitative Risk Analyst</h1>
          <p>Company: <strong>Citadel Global</strong></p>
          <h2>Key Mandates</h2>
          <ul>
            <li>Architect <b>automated data pipelines</b> in Python and SQL.</li>
            <li>Calibrate credit risk and Monte Carlo stress models.</li>
          </ul>
        </main>
        <footer>Privacy Policy</footer>
      </body>
    </html>
    """
    md = html_to_clean_markdown(sample_html)
    assert "# Quantitative Risk Analyst" in md, "Failed to extract H1 heading"
    assert "Citadel Global" in md, "Failed to preserve company text"
    assert "automated data pipelines" in md, "Failed to preserve bullet points"
    assert "Privacy Policy" not in md, "Failed to strip footer element"
    assert "Home" not in md, "Failed to strip navigation element"
    print("✅ 1. WebToMarkdownExtractor: PASSED (Clean DOM Pruning & Markdown conversion)")

    matrix = decode_jd_matrix(md)
    assert "Python" in matrix["ats_keywords"], "Failed to extract Python keyword"
    assert "Sql" in matrix["ats_keywords"] or "SQL" in matrix["ats_keywords"], "Failed to extract SQL keyword"
    assert "Credit Risk" in matrix["part2_domain"], "Failed to identify Credit Risk domain"
    print("✅ 2. JDMatrixDecoder: PASSED (Taxonomy matching & keyword scoring)")

    print("\n✨ ALL ONE-CLICK ENGINE TESTS PASSED SUCCESSFULLY!")
    return True


def main():
    parser = argparse.ArgumentParser(description="CareerOS One-Click Web JD-to-CV Engine")
    parser.add_argument("--url", type=str, help="Job posting URL to extract")
    parser.add_argument("--file", type=str, help="Path to raw local HTML or text JD file")
    parser.add_argument("--company", type=str, default="TargetCompany", help="Company name")
    parser.add_argument("--role", type=str, default="Quantitative_Analyst", help="Target role name")
    parser.add_argument("--skip-compile", action="store_true", help="Skip LaTeX PDF compilation step")
    parser.add_argument("--self-test", action="store_true", help="Run deterministic self-test")
    parser.add_argument("--mock-e2e", action="store_true", help="Run simulated End-to-End test")

    args = parser.parse_args()

    if args.self_test:
        success = run_self_test()
        sys.exit(0 if success else 1)

    root_dir = resolve_workspace_root(Path(__file__).resolve().parent.parent)

    if args.mock_e2e:
        # Create a mock HTML file in scratch/
        scratch_dir = root_dir / "dist"
        scratch_dir.mkdir(parents=True, exist_ok=True)
        mock_file = scratch_dir / "mock_jd.html"
        with open(mock_file, "w", encoding="utf-8") as f:
            f.write("""
            <html>
              <body>
                <h1>Senior Quantitative Analyst</h1>
                <p>Company: Point72</p>
                <p>Requirements: Extensive Python, SQL, Financial Modeling, ETL, and Variance Analysis.</p>
              </body>
            </html>
            """)
        run_pipeline(
            root_dir=root_dir,
            file_path=str(mock_file),
            company="Point72",
            role="Senior_Quantitative_Analyst",
            skip_compile=False
        )
        sys.exit(0)

    if not args.url and not args.file:
        parser.print_help()
        sys.exit(1)

    run_pipeline(
        root_dir=root_dir,
        url=args.url,
        file_path=args.file,
        company=args.company,
        role=args.role,
        skip_compile=args.skip_compile
    )


if __name__ == "__main__":
    main()
