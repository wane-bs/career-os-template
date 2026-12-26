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
import argparse
import urllib.request
import urllib.error
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Set, Tuple, Any, Optional

# Constants
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

CORE_KEYWORD_TAXONOMY = {
    "languages_and_tools": [
        "python", "sql", "excel", "git", "docker", "r", "c++", "bash", "linux",
        "power bi", "tableau", "spark", "dbt", "postgresql", "bigquery"
    ],
    "finance_and_quant": [
        "financial modeling", "quantitative", "dcf", "valuation", "variance analysis",
        "stress testing", "monte carlo", "credit risk", "market risk", "lbo",
        "m&a", "portfolio optimization", "time-series", "forecasting", "risk management"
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


def fetch_url_content(url: str, timeout: int = 15) -> str:
    """Fetch raw HTML from target URL with standard browser User-Agent."""
    req = urllib.request.Request(
        url,
        headers={"User-Agent": DEFAULT_USER_AGENT, "Accept": "text/html,application/xhtml+xml"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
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
    Extracts the 4-Part Analytical Matrix and identifies high-value ATS keywords.
    """
    jd_lower = jd_text.lower()
    matched_keywords: List[str] = []

    # Category matching
    part1_hard: List[str] = []
    part2_domain: List[str] = []
    part3_soft: List[str] = []

    for kw in CORE_KEYWORD_TAXONOMY["languages_and_tools"]:
        pattern = r"\b" + re.escape(kw) + r"\b"
        if re.search(pattern, jd_lower):
            part1_hard.append(kw.title() if len(kw) > 3 else kw.upper())
            matched_keywords.append(kw.title() if len(kw) > 3 else kw.upper())

    for kw in CORE_KEYWORD_TAXONOMY["finance_and_quant"]:
        pattern = r"\b" + re.escape(kw) + r"\b"
        if re.search(pattern, jd_lower):
            part2_domain.append(kw.title())
            matched_keywords.append(kw.title())

    for kw in CORE_KEYWORD_TAXONOMY["data_and_engineering"]:
        pattern = r"\b" + re.escape(kw) + r"\b"
        if re.search(pattern, jd_lower):
            part1_hard.append(kw.title())
            matched_keywords.append(kw.title())

    for kw in CORE_KEYWORD_TAXONOMY["soft_and_strategic"]:
        pattern = r"\b" + re.escape(kw) + r"\b"
        if re.search(pattern, jd_lower):
            part3_soft.append(kw.title())

    # Fallback keywords if sparse JD
    if not matched_keywords:
        matched_keywords = ["Python", "SQL", "Quantitative Analysis", "Financial Modeling"]

    # Deduplicate preserving order
    unique_ats_keywords = list(dict.fromkeys(matched_keywords))

    return {
        "ats_keywords": unique_ats_keywords,
        "part1_hard": list(dict.fromkeys(part1_hard)) or ["Python", "SQL", "Excel"],
        "part2_domain": list(dict.fromkeys(part2_domain)) or ["Financial Modeling", "Quantitative Analysis"],
        "part3_soft": list(dict.fromkeys(part3_soft)) or ["Cross-Functional Collaboration", "Problem Solving"],
        "part4_deliverables": ["Automated Data Pipelines", "Executive Financial Dashboards", "Variance Reports"]
    }


def parse_yaml_frontmatter(content: str) -> Tuple[Dict[str, Any], str]:
    """Extracts frontmatter YAML dictionary and body markdown."""
    if not content.startswith("---"):
        return {}, content
    parts = content.split("---", 2)
    if len(parts) < 3:
        return {}, content
    frontmatter_raw = parts[1]
    body = parts[2].strip()

    metadata: Dict[str, Any] = {}
    current_key: Optional[str] = None
    in_bullet_pool = False
    current_bullet: Optional[Dict[str, Any]] = None

    for line in frontmatter_raw.splitlines():
        line_clean = line.strip()
        if not line_clean or line_clean.startswith("#"):
            continue

        if line_clean.startswith("bullet_pool:"):
            in_bullet_pool = True
            metadata["bullet_pool"] = []
            continue

        if in_bullet_pool:
            if line_clean.startswith("- id:"):
                current_bullet = {"id": line_clean.split(":", 1)[1].strip().strip('"')}
                metadata["bullet_pool"].append(current_bullet)
            elif current_bullet and line_clean.startswith("text:"):
                current_bullet["text"] = line_clean.split(":", 1)[1].strip().strip('"')
            elif current_bullet and line_clean.startswith("keywords:"):
                kw_str = line_clean.split(":", 1)[1].strip()
                try:
                    current_bullet["keywords"] = json.loads(kw_str)
                except Exception:
                    current_bullet["keywords"] = [k.strip().strip('"\'') for k in kw_str.strip("[]").split(",") if k.strip()]
            elif not line.startswith("  ") and not line.startswith("\t"):
                in_bullet_pool = False

        if not in_bullet_pool and ":" in line_clean:
            k, v = line_clean.split(":", 1)
            k = k.strip()
            v = v.strip().strip('"\'')
            if v.startswith("[") and v.endswith("]") and ("," in v or v == "[]"):
                try:
                    metadata[k] = json.loads(v)
                except Exception:
                    metadata[k] = [item.strip().strip('"\'') for item in v.strip("[]").split(",") if item.strip()]
            else:
                metadata[k] = v

    return metadata, body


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


def generate_tailored_payload(
    company: str,
    role: str,
    jd_matrix: Dict[str, Any],
    experiences: List[Dict[str, Any]],
    projects: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Constructs the structured tailored_payload.json by ranking and selecting
    the most relevant bullet points based on JD target keywords.
    """
    ats_keywords = set(k.lower() for k in jd_matrix["ats_keywords"])

    payload_exps: List[Dict[str, Any]] = []
    for exp in experiences:
        bullets = exp.get("bullet_pool", [])
        scored_bullets = []
        for b in bullets:
            b_text = b.get("text", "")
            b_kws = set(k.lower() for k in b.get("keywords", []))
            overlap = len(ats_keywords.intersection(b_kws))
            scored_bullets.append((overlap, b))

        # Sort descending by keyword overlap
        scored_bullets.sort(key=lambda x: x[0], reverse=True)
        selected = [item[1] for item in scored_bullets[:3]]
        if not selected and bullets:
            selected = bullets[:3]

        payload_exps.append({
            "id": exp.get("id", "exp_01"),
            "company": exp.get("company", company),
            "role": exp.get("role", role),
            "duration": exp.get("duration", "2024 – Present"),
            "location": exp.get("location", "Remote / On-site"),
            "bullets": selected
        })

    payload_projs: List[Dict[str, Any]] = []
    for proj in projects:
        bullets = proj.get("bullet_pool", [])
        scored_bullets = []
        for b in bullets:
            b_text = b.get("text", "")
            b_kws = set(k.lower() for k in b.get("keywords", []))
            overlap = len(ats_keywords.intersection(b_kws))
            scored_bullets.append((overlap, b))

        scored_bullets.sort(key=lambda x: x[0], reverse=True)
        selected = [item[1] for item in scored_bullets[:2]]
        if not selected and bullets:
            selected = bullets[:2]

        raw_tech = proj.get("tech_stack", "Python, SQL, SciPy")
        if isinstance(raw_tech, list):
            tech_str = ", ".join(raw_tech)
        else:
            tech_str = str(raw_tech)

        payload_projs.append({
            "id": proj.get("id", "proj_01"),
            "name": proj.get("name", "Flagship Quantitative Project"),
            "tech_stack": tech_str,
            "repository": proj.get("repository", "https://github.com/example/repo"),
            "bullets": selected
        })

    summary = (
        f"Results-oriented {role} candidate specializing in {', '.join(jd_matrix['part1_hard'][:3])} "
        f"and {', '.join(jd_matrix['part2_domain'][:2])}. Proven track record of architecting automated data pipelines, "
        f"delivering rigorous quantitative insights, and maintaining zero-defect audit records."
    )

    return {
        "target_role": role,
        "company": company,
        "professional_summary": summary,
        "experiences": payload_exps,
        "projects": payload_projs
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

    # 3. Scaffold active application directory
    slug = f"{re.sub(r'[^a-zA-Z0-9]+', '_', company.lower())}_{re.sub(r'[^a-zA-Z0-9]+', '_', role.lower())}".strip("_")
    app_dir = root_dir / "metadata" / "applications" / "active" / slug
    app_dir.mkdir(parents=True, exist_ok=True)

    jd_file = app_dir / "jd.md"
    with open(jd_file, "w", encoding="utf-8") as f:
        f.write(f"# JOB DESCRIPTION: {company} — {role}\n\n{raw_markdown}\n")

    context_file = app_dir / "context.md"
    context_content = f"""---
application_id: "app_{slug}"
company: "{company}"
role: "{role}"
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
    experiences, projects = scan_portfolio_items(root_dir)
    payload_data = generate_tailored_payload(company, role, jd_matrix, experiences, projects)

    payload_file = app_dir / "tailored_payload.json"
    with open(payload_file, "w", encoding="utf-8") as f:
        json.dump(payload_data, f, indent=2, ensure_ascii=False)
    print(f"   ✅ Saved deterministic payload: {payload_file.name}")

    # 5. Compile CV (Optional or Automatic)
    pdf_out = None
    if not skip_compile:
        print("\n🖨️ [Step 4/4] Executing Deterministic Compiler & Page Count Sentinel...")
        compiler_script = root_dir / "scripts" / "compile_cv.py"
        if compiler_script.exists():
            output_stem = f"{company}_{role}_Resume"
            if getattr(sys, "frozen", False):
                scripts_str = str(root_dir / "scripts")
                if scripts_str not in sys.path:
                    sys.path.insert(0, scripts_str)
                import compile_cv as compiler
                if compiler.compile_with_payload(payload_file, output_stem=output_stem):
                    print(f"   ✨ SUCCESS: Harvard 1-Page Resume compiled at dist/pdf/{output_stem}.pdf")
                    pdf_out = f"dist/pdf/{output_stem}.pdf"
                else:
                    print("   ⚠️ Compilation completed with notes (in-process mode).")
            else:
                import subprocess
                cmd = [
                    sys.executable,
                    str(compiler_script),
                    "--payload", str(payload_file),
                    "--output-name", output_stem
                ]
                res = subprocess.run(
                    cmd,
                    cwd=root_dir,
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

    root_dir = Path(__file__).resolve().parent.parent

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
