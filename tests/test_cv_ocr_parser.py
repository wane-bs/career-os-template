#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for Harvard CV OCR & Structural Parser Engine (scripts/core/cv_ocr_parser.py).
Verifies dynamic OCR config, multi-tier DocumentOCREngine fallback (Docling / pdftotext / Vision API),
offline Harvard CV section parsing with numeric grounding, and safe SSOT persistence.
"""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.core.cv_ocr_parser import (
    DocumentOCREngine,
    HarvardCVOCRService,
    HarvardCVStructureParser,
    OCRConfigManager,
)
from scripts.core.llm_client import LLMCallResult


SAMPLE_HARVARD_CV_MD = """# Jordan, Tran Minh
Data Engineer | ETL Specialist | Data Governance
jordan.candidate@example.com | (+84) 912-345-678 | Ho Chi Minh City

## EDUCATION
National University of Engineering | Ho Chi Minh City
Final-Year Student, B.S. in Data Science | GPA: 3.75/4.0

## WORK EXPERIENCE
**Apex Data Systems** | Data Engineer Intern | Ho Chi Minh City | 06/2024 – 12/2024
- Built automated Python & SQL ETL pipelines processing 50,000 events/sec with 99.9% uptime.
- Reduced warehouse query latency by 42% through partitioning and materialized views.

**QuantBridge Labs** | Junior Analytics Engineer | 01/2024 – 05/2024
- Engineered financial reconciliation checks covering 120 daily reporting tables.

## TECHNICAL PROJECTS
**Lakehouse Governance Platform** | Python, DuckDB, dbt | 2024
- Architected column-level data lineage tracker covering 85 tables and cutting audit prep time by 60%.

## SKILLS & CERTIFICATIONS
- Certifications: AWS Certified Data Engineer; Google Data Analytics Professional Certificate
"""


class TestHarvardCVOCRParser(unittest.TestCase):
    """Test suite for Harvard CV OCR & Parser engine."""

    def test_ocr_config_manager_reads_template_config(self):
        cfg = OCRConfigManager()
        engines = cfg.get_preferred_engines()
        self.assertIn("docling", engines)
        self.assertIn("vision_api", engines)
        self.assertGreaterEqual(cfg.get_docling_threads(), 1)
        self.assertGreaterEqual(cfg.get_min_text_layer_chars(), 20)
        self.assertGreater(cfg.get_max_upload_bytes(), 1024 * 1024)

    def test_offline_harvard_cv_structure_parsing(self):
        """Verifies deterministic offline parsing of a full Harvard CV into Profile, Experiences, Projects."""
        service = HarvardCVOCRService()
        res = service.analyze_cv_bytes(
            file_bytes=SAMPLE_HARVARD_CV_MD.encode("utf-8"),
            filename="sample_harvard_cv.md",
            gemini_api_key=None,
            openai_api_key=None,
        )
        self.assertTrue(res.ok)
        self.assertEqual(res.ocr_engine, "plain-text")
        self.assertEqual(res.parse_provider, "harvard-heuristic")

        # Profile checks
        self.assertEqual(res.profile.get("full_name"), "Jordan, Tran Minh")
        self.assertEqual(res.profile.get("email"), "jordan.candidate@example.com")
        self.assertIn("912-345-678", res.profile.get("phone", ""))
        self.assertIn("Data Engineer", res.profile.get("target_role", ""))
        self.assertIn("3.75/4.0", res.profile.get("gpa", ""))
        self.assertIn("National University of Engineering", res.profile.get("university", ""))
        self.assertTrue(any("AWS Certified" in c for c in res.profile.get("certifications", [])))

        # Experiences & grounded numbers
        self.assertEqual(len(res.experiences), 2)
        self.assertEqual(res.experiences[0]["company"], "Apex Data Systems")
        self.assertEqual(res.experiences[0]["role"], "Data Engineer Intern")
        self.assertIn("42%", res.experiences[0]["verified_numbers"])
        self.assertIn("99.9%", res.experiences[0]["verified_numbers"])

        # Projects & grounded numbers
        self.assertEqual(len(res.projects), 1)
        self.assertEqual(res.projects[0]["name"], "Lakehouse Governance Platform")
        self.assertIn("Python", res.projects[0]["tech_stack"])
        self.assertIn("60%", res.projects[0]["verified_numbers"])

    def test_pdf_vision_ocr_fallback_for_scanned_pdf(self):
        """Verifies scanned PDF falls back to Gemini Vision OCR when local extractors return insufficient text."""
        engine = DocumentOCREngine()
        fake_pdf_bytes = b"%PDF-1.4\n%fake-scanned-image-pdf\n%%EOF"

        with (
            patch.object(engine, "_is_module_available", return_value=False),
            patch.object(engine, "_extract_with_pdftotext", return_value=("", "no text layer")),
            patch.object(engine, "_extract_with_python_pdf", return_value=(None, "pypdf missing")),
            patch(
                "scripts.core.llm_client.LLMClientAdapter.extract_markdown_from_media",
                return_value=LLMCallResult(
                    ok=True,
                    data=SAMPLE_HARVARD_CV_MD,
                    provider="gemini-vision",
                    model="gemini-2.5-flash",
                ),
            ),
        ):
            res = engine.extract_markdown(
                file_bytes=fake_pdf_bytes,
                filename="scanned_harvard.pdf",
                force_ocr=True,
                gemini_api_key="AIzaSyFAKEKEY12345678901234567890123",
            )

        self.assertTrue(res.ok)
        self.assertIn("gemini-vision", res.engine)
        self.assertIn("Apex Data Systems", res.markdown)

    def test_image_cv_vision_ocr_with_openai_fallback(self):
        """Verifies PNG CV screenshot uses Vision API OCR."""
        engine = DocumentOCREngine()
        fake_png = b"\x89PNG\r\n\x1a\nfake-image-bytes"

        with patch(
            "scripts.core.llm_client.LLMClientAdapter.extract_markdown_from_media",
            return_value=LLMCallResult(
                ok=True,
                data=SAMPLE_HARVARD_CV_MD,
                provider="openai-vision",
                model="gpt-4o-mini",
            ),
        ):
            res = engine.extract_markdown(
                file_bytes=fake_png,
                filename="harvard_cv_page1.png",
                openai_api_key="sk-FAKEOPENAIKEY12345678901234567890",
            )

        self.assertTrue(res.ok)
        self.assertIn("openai-vision", res.engine)
        self.assertIn("Jordan, Tran Minh", res.markdown)

    def test_persist_to_ssot_writes_valid_markdown_files(self):
        """Verifies persist_to_ssot creates canonical GROUND_TRUTH, profile, experience, and project files."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_root = Path(tmp_dir)
            service = HarvardCVOCRService(project_root=tmp_root)
            parsed = service.analyze_cv_bytes(
                file_bytes=SAMPLE_HARVARD_CV_MD.encode("utf-8"),
                filename="harvard.md",
            )
            written = service.persist_to_ssot(parsed)

            self.assertGreaterEqual(len(written), 5)  # GROUND_TRUTH + profile + 2 exp + 1 proj
            gt_file = tmp_root / "metadata" / "core" / "GROUND_TRUTH.md"
            prof_file = tmp_root / "metadata" / "core" / "profile.md"
            self.assertTrue(gt_file.exists())
            self.assertTrue(prof_file.exists())
            self.assertIn("Jordan, Tran Minh", gt_file.read_text(encoding="utf-8"))
            self.assertIn("jordan.candidate@example.com", prof_file.read_text(encoding="utf-8"))

            exp_files = list((tmp_root / "metadata" / "portfolio" / "experiences").glob("*.md"))
            proj_files = list((tmp_root / "metadata" / "portfolio" / "projects").glob("*.md"))
            self.assertEqual(len(exp_files), 2)
            self.assertEqual(len(proj_files), 1)
            self.assertIn("verified_numbers:", exp_files[0].read_text(encoding="utf-8"))

    def test_scrambled_out_of_order_cv_layout(self):
        """Stress test: sections out of order (Projects -> Skills -> Experience -> Education -> Languages -> Contact at footer)."""
        scrambled_cv = """## TECHNICAL PROJECTS
**Streaming Fraud Detector** | Python, Kafka, Flink | 2024
- Detected 98.4% of anomalous transactions under 120ms latency.

## SKILLS & CERTIFICATIONS
- Certifications: Google Data Analytics Professional Certificate; AWS Solutions Architect

## WORK EXPERIENCE
**FinCore Analytics** | Data Engineer | 03/2023 – 08/2024
- Built automated reconciliation pipeline reducing close cycle by 35%.

## EDUCATION
Tech State University | Da Nang
Final-Year Student | GPA: 3.68/4.0

## LANGUAGES
- English (IELTS 7.5), Vietnamese (Native)

## CONTACT
Name: Morgan Le Quang
Target Role: Staff Data Engineer
Email: morgan.quang@example.com
Phone: (+84) 909-111-222
LinkedIn: https://linkedin.com/in/morgan-quang
GitHub: https://github.com/morgan-dev
"""
        service = HarvardCVOCRService()
        res = service.analyze_cv_bytes(scrambled_cv.encode("utf-8"), "scrambled_cv.md")

        self.assertTrue(res.ok)
        # Contact & identity recovered even though located at the very bottom
        self.assertEqual(res.profile.get("full_name"), "Morgan Le Quang")
        self.assertEqual(res.profile.get("email"), "morgan.quang@example.com")
        self.assertIn("909-111-222", res.profile.get("phone", ""))
        self.assertEqual(res.profile.get("target_role"), "Staff Data Engineer")
        self.assertIn("linkedin.com/in/morgan-quang", res.profile.get("linkedin", ""))
        self.assertIn("github.com/morgan-dev", res.profile.get("github", ""))
        self.assertIn("3.68/4.0", res.profile.get("gpa", ""))
        self.assertIn("Tech State University", res.profile.get("university", ""))

        # Out-of-order sections parsed cleanly without bleeding Languages/Contact into Education or Experience
        self.assertEqual(len(res.projects), 1)
        self.assertEqual(res.projects[0]["name"], "Streaming Fraud Detector")
        self.assertIn("98.4%", res.projects[0]["verified_numbers"])
        self.assertEqual(len(res.experiences), 1)
        self.assertEqual(res.experiences[0]["company"], "FinCore Analytics")
        self.assertIn("35%", res.experiences[0]["verified_numbers"])
        # Ensure Languages bullets did not pollute experience bullets
        self.assertFalse(any("IELTS" in b for b in res.experiences[0]["bullets"]))

    def test_fancy_fonts_ligatures_spaced_headings_and_exotic_bullets(self):
        """Stress test: Mathematical Unicode bold glyphs, PDF ligatures (fi/fl/ffi), letter-spaced headings, and exotic bullets."""
        fancy_font_cv = (
            "𝐉𝐨𝐫𝐝𝐚𝐧 𝐓𝐫𝐚𝐧 𝐌𝐢𝐧𝐡\n"
            "Data Engineer | ETL Specialist\n"
            "jordan.font\u200b@example.com | (+84) 988\u00a0777\u00a0666\n\n"
            "W O R K   E X P E R I E N C E\n"
            "Quant\u00adBridge Corp | Data Analyst | 01/2024 – Present\n"
            "➢ Automated ﬁnancial workﬂows improving reporting eﬃciency by 55%.\n"
            "❖ Reconciled 10,000 daily ledgers with 0 discrepancies.\n\n"
            "E D U C A T I O N\n"
            "Metro Tech University | GPA: 3.80/4.0\n\n"
            "P R O J E C T S\n"
            "Risk Engine | Python, SQL | 2024\n"
            "➤ Simulated 5,000 Monte Carlo paths cutting VaR runtime by 48%.\n"
        )
        service = HarvardCVOCRService()
        res = service.analyze_cv_bytes(fancy_font_cv.encode("utf-8"), "fancy_fonts.txt")

        self.assertTrue(res.ok)
        # NFKC converts mathematical bold to standard ASCII name
        self.assertEqual(res.profile.get("full_name"), "Jordan Tran Minh")
        # Zero-width space stripped so email is valid
        self.assertEqual(res.profile.get("email"), "jordan.font@example.com")
        self.assertIn("3.80/4.0", res.profile.get("gpa", ""))

        # Letter-spaced headings collapsed & exotic bullets normalized
        self.assertEqual(len(res.experiences), 1)
        self.assertEqual(res.experiences[0]["company"], "QuantBridge Corp")
        self.assertEqual(len(res.experiences[0]["bullets"]), 2)
        self.assertIn("financial workflows", res.experiences[0]["bullets"][0])
        self.assertIn("efficiency", res.experiences[0]["bullets"][0])
        self.assertIn("55%", res.experiences[0]["verified_numbers"])

        self.assertEqual(len(res.projects), 1)
        self.assertEqual(res.projects[0]["name"], "Risk Engine")
        self.assertIn("48%", res.projects[0]["verified_numbers"])

    def test_pdf_with_embedded_uri_annotations_and_hidden_links(self):
        """Stress test: binary PDF containing embedded /URI (...) link annotations not present in visible text."""
        # Build a minimal valid PDF 1.4 binary with visible text + hidden /URI link annotations
        stream_text = (
            "BT /F1 12 Tf 50 750 Td "
            "(Jordan Tran Minh) Tj 0 -18 Td "
            "(Data Engineer | ETL Specialist) Tj 0 -18 Td "
            "(Email | LinkedIn | GitHub) Tj 0 -24 Td "
            "(WORK EXPERIENCE) Tj 0 -16 Td "
            "(Apex Data | Data Engineer | 06/2024 - 12/2024) Tj 0 -16 Td "
            "(- Built ETL pipelines reducing latency by 40%.) Tj 0 -24 Td "
            "(PROJECTS) Tj 0 -16 Td "
            "(Lakehouse Governance | Python, SQL | 2024) Tj 0 -16 Td "
            "(- Built lineage tracker covering 85 tables.) Tj "
            "ET"
        ).encode("latin-1")

        pdf_objects = [
            b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
            b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R /Annots [6 0 R 7 0 R 8 0 R] >> endobj\n",
            b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
            f"5 0 obj << /Length {len(stream_text)} >> stream\n".encode("latin-1") + stream_text + b"\nendstream endobj\n",
            b"6 0 obj << /Type /Annot /Subtype /Link /Rect [50 700 100 720] /A << /S /URI /URI (mailto:jordan.hidden@example.com) >> >> endobj\n",
            b"7 0 obj << /Type /Annot /Subtype /Link /Rect [110 700 180 720] /A << /S /URI /URI (https://linkedin.com/in/jordan-hidden) >> >> endobj\n",
            b"8 0 obj << /Type /Annot /Subtype /Link /Rect [190 700 260 720] /A << /S /URI /URI (https://github.com/candidate-dev/lakehouse-governance) >> >> endobj\n",
        ]
        body = b"%PDF-1.4\n"
        offsets = []
        for obj in pdf_objects:
            offsets.append(len(body))
            body += obj
        xref_pos = len(body)
        xref = f"xref\n0 {len(pdf_objects) + 1}\n0000000000 65535 f \n".encode("latin-1")
        for off in offsets:
            xref += f"{off:010d} 00000 n \n".encode("latin-1")
        trailer = (
            f"trailer << /Size {len(pdf_objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("latin-1")
        pdf_bytes = body + xref + trailer

        # 1. Verify raw URI annotation extraction directly
        uris = DocumentOCREngine.extract_pdf_embedded_uris(pdf_bytes)
        self.assertIn("mailto:jordan.hidden@example.com", uris)
        self.assertIn("https://linkedin.com/in/jordan-hidden", uris)
        self.assertIn("https://github.com/candidate-dev/lakehouse-governance", uris)

        # 2. Verify full end-to-end PDF analysis recovers hidden email, LinkedIn, GitHub, and attaches repo to matching project
        service = HarvardCVOCRService()
        res = service.analyze_cv_bytes(pdf_bytes, "linked_harvard_cv.pdf")
        self.assertTrue(res.ok, f"Expected PDF parse success, got error: {res.error}")
        self.assertEqual(res.profile.get("full_name"), "Jordan Tran Minh")
        self.assertEqual(res.profile.get("email"), "jordan.hidden@example.com")
        self.assertEqual(res.profile.get("linkedin"), "https://linkedin.com/in/jordan-hidden")
        self.assertEqual(res.profile.get("github"), "https://github.com/candidate-dev")
        self.assertEqual(len(res.projects), 1)
        self.assertEqual(res.projects[0].get("repository"), "https://github.com/candidate-dev/lakehouse-governance")
        self.assertIn("85", res.projects[0].get("verified_numbers", []))

    def test_sentinel_allows_recruiter_email_and_bachelor_in_jd_and_graduated_profile(self):
        """Regression test: JD with recruiter email + 'Bachelor of Science' and graduated profile must PASS SSOTSentinel."""
        from scripts.core.config import TemplateConfig
        from scripts.core.sentinels import SSOTSentinel

        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            (root / "metadata" / "core").mkdir(parents=True)
            (root / "metadata" / "applications" / "active" / "acme_data").mkdir(parents=True)

            (root / "metadata" / "core" / "GROUND_TRUTH.md").write_text(
                "| Field | Canonical Value |\n"
                "| :--- | :--- |\n"
                "| **Legal Full Name** | Jordan Tran Minh |\n"
                "| **Canonical Email** | jordan@example.com |\n"
                "| **Degree & Academic Status** | Bachelor of Science — Tech University |\n",
                encoding="utf-8",
            )
            (root / "metadata" / "core" / "profile.md").write_text(
                "- **Full Name**: Jordan Tran Minh\n"
                "- **Email**: jordan@example.com\n"
                "- **Degree Status**: Bachelor of Science\n",
                encoding="utf-8",
            )
            (root / "metadata" / "applications" / "active" / "acme_data" / "jd.md").write_text(
                "# Data Engineer at Acme\n"
                "- Requirement: Bachelor of Science in Computer Science or equivalent.\n"
                "- Apply to: careers@acme-recruiting.com\n",
                encoding="utf-8",
            )

            cfg = TemplateConfig()
            sentinel = SSOTSentinel(root, config=cfg)
            ok = sentinel.run_audit(json_mode=True)
            self.assertTrue(ok, f"Expected SSOTSentinel PASS, got errors: {sentinel.errors}")

    def test_persist_to_ssot_never_overwrites_template_files(self):
        """Regression test: saving parsed CV creates concrete GROUND_TRUTH.md/profile.md and preserves *.template.md."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            core_dir = root / "metadata" / "core"
            core_dir.mkdir(parents=True)
            gt_tpl = core_dir / "GROUND_TRUTH.template.md"
            prof_tpl = core_dir / "profile.template.md"
            gt_tpl.write_text("TEMPLATE_GT_ORIGINAL", encoding="utf-8")
            prof_tpl.write_text("TEMPLATE_PROF_ORIGINAL", encoding="utf-8")

            service = HarvardCVOCRService(project_root=root)
            parsed = service.analyze_cv_bytes(SAMPLE_HARVARD_CV_MD.encode("utf-8"), "cv.md")
            service.persist_to_ssot(parsed)

            self.assertEqual(gt_tpl.read_text(encoding="utf-8"), "TEMPLATE_GT_ORIGINAL")
            self.assertEqual(prof_tpl.read_text(encoding="utf-8"), "TEMPLATE_PROF_ORIGINAL")
            self.assertTrue((core_dir / "GROUND_TRUTH.md").exists())
            self.assertTrue((core_dir / "profile.md").exists())

    def test_resolve_active_profile_root_switches_with_sqlite_profile(self):
        """Regression test: resolve_active_profile_root returns isolated profiles/<slug> when activated."""
        from scripts.core.database import CareerOSDatabase
        from scripts.ui.shared import resolve_active_profile_root

        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            (root / "metadata" / "core").mkdir(parents=True)
            db = CareerOSDatabase(root)
            db.initialize()
            self.assertEqual(resolve_active_profile_root(root), root.resolve())

            created = db.create_profile(slug="quant_track", display_name="Quant Track", target_track="Quant")
            db.switch_profile(created["slug"])
            resolved = resolve_active_profile_root(root)
            self.assertEqual(resolved, (root / "profiles" / "quant_track").resolve())


if __name__ == "__main__":
    unittest.main()
