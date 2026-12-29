#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Harvard CV OCR & Structural Parser Engine (CareerOS v2.1).
Architecture referenced from doc-intelligence-plugin (IBM Docling + Marker v2 fast-mode principles):
- OCRConfigManager: Loads OCR engine cascade and limits from template.config.json.
- DocumentOCREngine: 4-tier cross-platform extractor:
    1. IBM Docling (PdfPipelineOptions: use_reading_order_separators=True, do_table_structure=True, CPU threads)
    2. Fast Text-Layer Extractors (pdftotext -layout / pypdf / PyMuPDF / pdfplumber — Marker fast-mode philosophy)
    3. Multimodal Vision OCR via LLMClientAdapter (Gemini inline_data for PDF & images, OpenAI Vision for images)
    4. Local Tesseract OCR (pytesseract / tesseract CLI) for offline scanned images
- HarvardCVStructureParser: Parses Harvard CV Markdown into structured SSOT entities
  (profile, experiences, projects, certifications) with verified numeric anchoring.
- HarvardCVOCRService: End-to-end facade for bytes/file analysis and safe SSOT persistence.
"""

import json
import mimetypes
import re
import shutil
import subprocess
import tempfile
import unicodedata
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from scripts.core.llm_client import LLMClientAdapter
    from scripts.core.ssot_normalizer import SSOTNormalizer
except ImportError:
    try:
        from core.llm_client import LLMClientAdapter
        from core.ssot_normalizer import SSOTNormalizer
    except ImportError:
        LLMClientAdapter = None  # type: ignore
        SSOTNormalizer = None  # type: ignore


class OCRConfigManager:
    """Loads dynamic OCR settings from template.config.json."""

    DEFAULT_ENGINES = ["docling", "pdftotext", "pypdf", "vision_api", "tesseract"]
    DEFAULT_DOCLING_THREADS = 4
    DEFAULT_MIN_TEXT_CHARS = 80
    DEFAULT_MAX_UPLOAD_MB = 15

    def __init__(self, project_root: Optional[Path] = None):
        if project_root is not None:
            self.project_root = Path(project_root).resolve()
        else:
            self.project_root = Path(__file__).resolve().parents[2]
        self._cfg = self._load_section()

    def _load_section(self) -> Dict[str, Any]:
        cfg_path = self.project_root / "template.config.json"
        if cfg_path.exists():
            try:
                raw = json.loads(cfg_path.read_text(encoding="utf-8"))
                sec = raw.get("ocr", {})
                if isinstance(sec, dict):
                    return sec
            except Exception:
                pass
        return {}

    def get_preferred_engines(self) -> List[str]:
        val = self._cfg.get("preferred_engines")
        if isinstance(val, list) and val:
            return [str(x).strip().lower() for x in val if str(x).strip()]
        return list(self.DEFAULT_ENGINES)

    def get_docling_threads(self) -> int:
        try:
            n = int(self._cfg.get("docling_num_threads", self.DEFAULT_DOCLING_THREADS))
            return max(1, min(16, n))
        except (TypeError, ValueError):
            return self.DEFAULT_DOCLING_THREADS

    def get_min_text_layer_chars(self) -> int:
        try:
            n = int(self._cfg.get("min_text_layer_chars", self.DEFAULT_MIN_TEXT_CHARS))
            return max(20, n)
        except (TypeError, ValueError):
            return self.DEFAULT_MIN_TEXT_CHARS

    def get_max_upload_bytes(self) -> int:
        try:
            mb = float(self._cfg.get("max_upload_mb", self.DEFAULT_MAX_UPLOAD_MB))
            return int(max(1.0, mb) * 1024 * 1024)
        except (TypeError, ValueError):
            return self.DEFAULT_MAX_UPLOAD_MB * 1024 * 1024


@dataclass
class OCRExtractionResult:
    """Result of raw document-to-markdown extraction."""

    ok: bool
    markdown: str = ""
    engine: str = "none"
    warnings: List[str] = field(default_factory=list)
    error: Optional[str] = None


@dataclass
class HarvardCVParseResult:
    """Structured SSOT output extracted from an existing Harvard CV."""

    ok: bool
    profile: Dict[str, Any] = field(default_factory=dict)
    experiences: List[Dict[str, Any]] = field(default_factory=list)
    projects: List[Dict[str, Any]] = field(default_factory=list)
    raw_markdown: str = ""
    ocr_engine: str = "none"
    parse_provider: str = "none"
    parse_model: str = ""
    warnings: List[str] = field(default_factory=list)
    error: Optional[str] = None


class DocumentOCREngine:
    """
    SafeAdapter implementing multi-tier PDF/Image to Markdown extraction.
    Mirrors doc-intelligence-plugin's Docling pipeline (reading order + table structure)
    and Marker v2's fast text-layer preservation, with Vision API & Tesseract fallbacks.
    """

    IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
    TEXT_EXTENSIONS = {".md", ".txt"}

    def __init__(self, config_mgr: Optional[OCRConfigManager] = None):
        self.config_mgr = config_mgr or OCRConfigManager()

    @staticmethod
    def _is_module_available(module_name: str) -> bool:
        try:
            __import__(module_name)
            return True
        except Exception:
            return False

    def get_available_backends(
        self,
        has_gemini_key: bool = False,
        has_openai_key: bool = False,
    ) -> Dict[str, bool]:
        """Returns runtime availability map of local and cloud OCR backends."""
        return {
            "docling": self._is_module_available("docling"),
            "pdftotext": shutil.which("pdftotext") is not None,
            "pypdf": self._is_module_available("pypdf") or self._is_module_available("fitz") or self._is_module_available("pdfplumber"),
            "gemini_vision": bool(has_gemini_key),
            "openai_vision": bool(has_openai_key),
            "tesseract": self._is_module_available("pytesseract") or (shutil.which("tesseract") is not None),
        }

    def _extract_with_docling(self, pdf_path: Path, do_ocr: bool = False) -> Tuple[Optional[str], Optional[str]]:
        """
        IBM Docling converter configured per doc-intelligence-plugin/skills/docling-parser/scripts/Run-Docling.py.
        Preserves reading order and tables without heading drift.
        """
        try:
            from docling.datamodel.base_models import InputFormat
            from docling.datamodel.pipeline_options import (
                AcceleratorDevice,
                AcceleratorOptions,
                PdfPipelineOptions,
            )
            from docling.document_converter import DocumentConverter, PdfFormatOption

            pipeline_options = PdfPipelineOptions()
            pipeline_options.do_ocr = do_ocr
            pipeline_options.do_table_structure = True
            pipeline_options.use_reading_order_separators = True
            pipeline_options.accelerator_options = AcceleratorOptions(
                num_threads=self.config_mgr.get_docling_threads(),
                device=AcceleratorDevice.CPU,
            )

            converter = DocumentConverter(
                format_options={
                    InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
                }
            )
            conv_result = converter.convert(pdf_path)
            md_content = conv_result.document.export_to_markdown()
            return (md_content.strip() if md_content else ""), None
        except ImportError:
            return None, "docling chưa được cài đặt"
        except Exception as exc:
            return None, f"docling lỗi: {str(exc)[:140]}"

    def _extract_with_pdftotext(self, pdf_path: Path) -> Tuple[Optional[str], Optional[str]]:
        """Fast native text-layer extraction via Poppler pdftotext -layout (UTF-8 safe)."""
        binary = shutil.which("pdftotext")
        if not binary:
            return None, "pdftotext chưa có trong PATH"
        try:
            proc = subprocess.run(
                [binary, "-layout", "-enc", "UTF-8", str(pdf_path), "-"],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout:
                return proc.stdout.strip(), None
            return None, f"pdftotext trả mã {proc.returncode}: {(proc.stderr or '')[:100]}"
        except Exception as exc:
            return None, f"pdftotext lỗi: {str(exc)[:120]}"

    @staticmethod
    def extract_pdf_embedded_uris(pdf_bytes: bytes) -> List[str]:
        """
        Extracts embedded hyperlink URIs (e.g. \\href{https://...}{label}) from PDF bytes
        using pypdf/fitz when available, with a deterministic raw PDF /URI annotation fallback.
        """
        uris: List[str] = []
        seen = set()

        def _add(raw_u: str) -> None:
            u = raw_u.strip().rstrip(".,;)>")
            if not u:
                return
            if u.startswith(("http://", "https://", "mailto:", "tel:")) and u not in seen:
                seen.add(u)
                uris.append(u)

        # Lightweight deterministic PDF annotation scanner for /URI (...)
        try:
            for match in re.finditer(rb"/URI\s*\(([^()\\]*(?:\\.[^()\\]*)*)\)", pdf_bytes):
                raw_str = match.group(1).decode("latin-1", errors="ignore")
                raw_str = raw_str.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
                _add(raw_str)
        except Exception:
            pass

        # Also scan hex-encoded /URI <...>
        try:
            for match in re.finditer(rb"/URI\s*<([0-9A-Fa-f\s]+)>", pdf_bytes):
                hex_clean = re.sub(rb"\s+", b"", match.group(1))
                if len(hex_clean) % 2 == 0:
                    decoded = bytes.fromhex(hex_clean.decode("ascii")).decode("utf-8", errors="ignore")
                    _add(decoded)
        except Exception:
            pass

        return uris

    @classmethod
    def _append_missing_uris(cls, markdown: str, uris: List[str]) -> str:
        """Appends embedded PDF URIs not already visible in extracted text so parsers never lose hidden links."""
        missing = [u for u in uris if u not in markdown]
        if not missing:
            return markdown
        lines = [markdown.rstrip(), "", "## EXTRACTED PDF LINKS"]
        for u in missing:
            lines.append(f"- {u}")
        return "\n".join(lines)

    def _extract_with_python_pdf(self, pdf_path: Path) -> Tuple[Optional[str], Optional[str]]:
        """Fast Python text-layer extraction via pypdf, PyMuPDF (fitz), or pdfplumber."""
        # 1. pypdf
        try:
            import pypdf  # type: ignore

            reader = pypdf.PdfReader(str(pdf_path))
            pages = [(p.extract_text() or "") for p in reader.pages]
            text = "\n\n".join(pages).strip()
            if text:
                return text, None
        except ImportError:
            pass
        except Exception as exc:
            return None, f"pypdf lỗi: {str(exc)[:120]}"

        # 2. PyMuPDF (fitz)
        try:
            import fitz  # type: ignore

            with fitz.open(str(pdf_path)) as doc:
                text = "\n\n".join(page.get_text("text") for page in doc).strip()
            if text:
                return text, None
        except ImportError:
            pass
        except Exception as exc:
            return None, f"PyMuPDF lỗi: {str(exc)[:120]}"

        # 3. pdfplumber
        try:
            import pdfplumber  # type: ignore

            with pdfplumber.open(str(pdf_path)) as pdf:
                text = "\n\n".join((p.extract_text() or "") for p in pdf.pages).strip()
            if text:
                return text, None
        except ImportError:
            pass
        except Exception as exc:
            return None, f"pdfplumber lỗi: {str(exc)[:120]}"

        return None, "chưa cài đặt pypdf/PyMuPDF/pdfplumber"

    def _extract_with_tesseract(self, image_path: Path) -> Tuple[Optional[str], Optional[str]]:
        """Offline image OCR via pytesseract or tesseract CLI."""
        try:
            import pytesseract  # type: ignore
            from PIL import Image  # type: ignore

            with Image.open(image_path) as img:
                text = pytesseract.image_to_string(img)
            return (text.strip() if text else ""), None
        except ImportError:
            pass
        except Exception as exc:
            return None, f"pytesseract lỗi: {str(exc)[:120]}"

        binary = shutil.which("tesseract")
        if binary:
            try:
                proc = subprocess.run(
                    [binary, str(image_path), "stdout"],
                    capture_output=True,
                    text=True,
                    timeout=25,
                    check=False,
                )
                if proc.returncode == 0 and proc.stdout:
                    return proc.stdout.strip(), None
                return None, f"tesseract CLI trả mã {proc.returncode}"
            except Exception as exc:
                return None, f"tesseract CLI lỗi: {str(exc)[:120]}"
        return None, "tesseract chưa được cài đặt"

    def extract_markdown(
        self,
        file_bytes: bytes,
        filename: str,
        force_ocr: bool = False,
        gemini_api_key: Optional[str] = None,
        openai_api_key: Optional[str] = None,
    ) -> OCRExtractionResult:
        """Extracts clean Markdown from PDF, Image, or Text/Markdown CV bytes."""
        if not file_bytes:
            return OCRExtractionResult(ok=False, error="Tệp CV tải lên bị rỗng.")
        if len(file_bytes) > self.config_mgr.get_max_upload_bytes():
            limit_mb = self.config_mgr.get_max_upload_bytes() // (1024 * 1024)
            return OCRExtractionResult(ok=False, error=f"Tệp vượt quá giới hạn dung lượng cho phép ({limit_mb} MB).")

        ext = Path(filename).suffix.lower()
        warnings: List[str] = []
        min_chars = self.config_mgr.get_min_text_layer_chars()

        # Plain text / Markdown passthrough
        if ext in self.TEXT_EXTENSIONS:
            try:
                text = file_bytes.decode("utf-8-sig", errors="replace").strip()
                if text:
                    return OCRExtractionResult(ok=True, markdown=text, engine="plain-text")
                return OCRExtractionResult(ok=False, error="Tệp văn bản không có nội dung.")
            except Exception as exc:
                return OCRExtractionResult(ok=False, error=f"Không thể đọc tệp văn bản: {exc}")

        mime_type = mimetypes.guess_type(filename)[0]
        if not mime_type:
            mime_type = "application/pdf" if ext == ".pdf" else "image/png"

        # Image CV workflow: Vision API -> Docling -> Tesseract
        if ext in self.IMAGE_EXTENSIONS:
            if (gemini_api_key or openai_api_key) and LLMClientAdapter is not None:
                res = LLMClientAdapter().extract_markdown_from_media(
                    file_bytes=file_bytes,
                    mime_type=mime_type,
                    gemini_api_key=gemini_api_key,
                    openai_api_key=openai_api_key,
                )
                if res.ok and isinstance(res.data, str) and len(res.data.strip()) >= 20:
                    return OCRExtractionResult(ok=True, markdown=res.data.strip(), engine=f"{res.provider} ({res.model})")
                if res.error:
                    warnings.append(res.error)

            with tempfile.TemporaryDirectory(prefix="career_os_ocr_") as tmp_dir:
                tmp_file = Path(tmp_dir) / f"cv_input{ext}"
                tmp_file.write_bytes(file_bytes)
                tess_text, tess_err = self._extract_with_tesseract(tmp_file)
                if tess_text and len(tess_text) >= 20:
                    return OCRExtractionResult(ok=True, markdown=tess_text, engine="tesseract", warnings=warnings)
                if tess_err:
                    warnings.append(tess_err)

            return OCRExtractionResult(
                ok=False,
                warnings=warnings,
                error="Không thể OCR tệp ảnh CV. Hãy thêm GEMINI_API_KEY / OPENAI_API_KEY vào Secret Vault hoặc cài đặt tesseract.",
            )

        # PDF CV workflow: Docling -> Fast text layer (pdftotext / pypdf) -> Vision API
        if ext == ".pdf":
            embedded_uris = self.extract_pdf_embedded_uris(file_bytes)
            with tempfile.TemporaryDirectory(prefix="career_os_pdf_") as tmp_dir:
                tmp_pdf = Path(tmp_dir) / "cv_input.pdf"
                tmp_pdf.write_bytes(file_bytes)

                # Tier 1: IBM Docling (ref doc-intelligence-plugin)
                if self._is_module_available("docling"):
                    md_text, doc_err = self._extract_with_docling(tmp_pdf, do_ocr=force_ocr)
                    if md_text and len(md_text) >= min_chars:
                        mode_tag = "docling-ocr" if force_ocr else "docling"
                        return OCRExtractionResult(
                            ok=True,
                            markdown=self._append_missing_uris(md_text, embedded_uris),
                            engine=mode_tag,
                            warnings=warnings,
                        )
                    if not force_ocr and (not md_text or len(md_text) < min_chars):
                        # Auto-retry with OCR enabled if PDF appears scanned
                        md_ocr, doc_ocr_err = self._extract_with_docling(tmp_pdf, do_ocr=True)
                        if md_ocr and len(md_ocr) >= 30:
                            return OCRExtractionResult(
                                ok=True,
                                markdown=self._append_missing_uris(md_ocr, embedded_uris),
                                engine="docling-ocr",
                                warnings=warnings,
                            )
                        if doc_ocr_err:
                            warnings.append(doc_ocr_err)
                    elif doc_err:
                        warnings.append(doc_err)

                # Tier 2: Fast text-layer extraction (skip if force_ocr=True and Vision key is available)
                if not force_ocr:
                    for fn, eng_name in (
                        (self._extract_with_pdftotext, "pdftotext"),
                        (self._extract_with_python_pdf, "pypdf"),
                    ):
                        txt, err = fn(tmp_pdf)
                        if txt and len(txt) >= min_chars:
                            return OCRExtractionResult(
                                ok=True,
                                markdown=self._append_missing_uris(txt, embedded_uris),
                                engine=eng_name,
                                warnings=warnings,
                            )
                        if err:
                            warnings.append(err)

                # Tier 3: Multimodal Vision OCR via Gemini inline_data (supports scanned PDFs natively)
                if gemini_api_key and LLMClientAdapter is not None:
                    res = LLMClientAdapter().extract_markdown_from_media(
                        file_bytes=file_bytes,
                        mime_type="application/pdf",
                        gemini_api_key=gemini_api_key,
                        openai_api_key=None,
                    )
                    if res.ok and isinstance(res.data, str) and len(res.data.strip()) >= 20:
                        return OCRExtractionResult(
                            ok=True,
                            markdown=self._append_missing_uris(res.data.strip(), embedded_uris),
                            engine=f"{res.provider} ({res.model})",
                            warnings=warnings,
                        )
                    if res.error:
                        warnings.append(res.error)

                # Final fallback: if force_ocr=True failed Vision/Docling, still try text layer
                if force_ocr:
                    for fn, eng_name in (
                        (self._extract_with_pdftotext, "pdftotext"),
                        (self._extract_with_python_pdf, "pypdf"),
                    ):
                        txt, err = fn(tmp_pdf)
                        if txt and len(txt) >= 20:
                            warnings.append("Chuyển sang trích xuất text layer do OCR sâu chưa khả dụng.")
                            return OCRExtractionResult(
                                ok=True,
                                markdown=self._append_missing_uris(txt, embedded_uris),
                                engine=eng_name,
                                warnings=warnings,
                            )

            return OCRExtractionResult(
                ok=False,
                warnings=warnings,
                error="Không thể bóc tách nội dung PDF. Nếu là PDF scan ảnh, hãy cấu hình GEMINI_API_KEY (Vision OCR) hoặc cài đặt `docling`.",
            )

        return OCRExtractionResult(ok=False, error=f"Định dạng tệp '{ext}' chưa được hỗ trợ (hỗ trợ: PDF, PNG, JPG, WEBP, MD, TXT).")


class HarvardCVStructureParser:
    """
    Parses Harvard-format CV Markdown into canonical SSOT entities
    (profile, experiences, projects) with verified numeric grounding.
    Uses LLMClientAdapter (Gemini -> OpenAI) with a deterministic offline Harvard parser fallback.
    """

    SECTION_PATTERNS = {
        "education": re.compile(r"^(?:#{1,4}\s*)?(?:\*\*)?(education|học vấn|academic background)(?:\*\*)?\s*:?$", re.IGNORECASE),
        "experience": re.compile(r"^(?:#{1,4}\s*)?(?:\*\*)?(?:work\s+|professional\s+|relevant\s+)?(experience|employment|kinh nghiệm(?:\s+làm việc)?)(?:\*\*)?\s*:?$", re.IGNORECASE),
        "projects": re.compile(r"^(?:#{1,4}\s*)?(?:\*\*)?(?:technical\s+|selected\s+|key\s+|academic\s+)?(projects?|dự án(?:\s+kỹ thuật)?)(?:\*\*)?\s*:?$", re.IGNORECASE),
        "skills": re.compile(r"^(?:#{1,4}\s*)?(?:\*\*)?(skills?(?:\s*[&,]\s*certifications?)?|certifications?|honors?(?:\s*[&,]\s*awards?)?|kỹ năng|chứng chỉ|technical\s+skills)(?:\*\*)?\s*:?$", re.IGNORECASE),
        "summary": re.compile(r"^(?:#{1,4}\s*)?(?:\*\*)?(summary|professional\s+summary|profile|objective|about\s+me|tóm tắt)(?:\*\*)?\s*:?$", re.IGNORECASE),
        "contact": re.compile(r"^(?:#{1,4}\s*)?(?:\*\*)?(contact(?:\s+info(?:rmation)?)?|links?|extracted\s+pdf\s+links|thông tin liên hệ)(?:\*\*)?\s*:?$", re.IGNORECASE),
        "other": re.compile(r"^(?:#{1,4}\s*)?(?:\*\*)?(languages?|references?|activities|volunteer(?:ing)?|interests?|hobbies|publications?)(?:\*\*)?\s*:?$", re.IGNORECASE),
    }

    BULLET_PREFIX_RE = re.compile(r"^(?:[-*•▪◦➢❖➤▸►✓→●○■□–—]|\d+\.)\s+")

    @classmethod
    def normalize_cv_text(cls, text: str) -> str:
        """
        Normalizes non-standard PDF font artifacts before structural parsing:
        - NFKC normalization (converts mathematical bold/italic/sans glyphs & ligatures fi/fl/ffi to standard text).
        - Strips zero-width spaces, soft hyphens, BOM, and non-breaking spaces.
        - Collapses letter-spaced headings (e.g. 'W O R K  E X P E R I E N C E' -> 'WORK EXPERIENCE').
        - Normalizes exotic bullet symbols (➢, ❖, ➤, ▸, ●) into standard '- '.
        """
        normalized = unicodedata.normalize("NFKC", text)
        normalized = re.sub(r"[\u200b-\u200d\ufeff\u00ad]", "", normalized)
        normalized = normalized.replace("\u00a0", " ")

        out_lines: List[str] = []
        for raw_line in normalized.splitlines():
            line = raw_line.strip()
            if not line:
                out_lines.append("")
                continue

            # Collapse letter-spaced headings: e.g. "E D U C A T I O N" or "W O R K   E X P E R I E N C E"
            heading_candidate = re.sub(r"^#{1,4}\s*|\*\*|__", "", line).strip()
            if re.fullmatch(r"(?:[A-Za-z]\s+){3,}[A-Za-z](?:\s{2,}(?:[A-Za-z]\s+)*[A-Za-z])*", heading_candidate):
                words = re.split(r"\s{2,}", heading_candidate)
                collapsed = " ".join(re.sub(r"\s+", "", w) for w in words)
                line = collapsed

            # Normalize exotic bullet symbols to standard markdown bullet
            if cls.BULLET_PREFIX_RE.match(line):
                line = "- " + cls.BULLET_PREFIX_RE.sub("", line).strip()

            out_lines.append(line)

        return "\n".join(out_lines)

    DATE_RANGE_RE = re.compile(
        r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{1,2}/\d{4}|\b20\d{2}\b)"
        r"\s*(?:[-–—]|to|đến)\s*"
        r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{1,2}/\d{4}|\b20\d{2}\b|Present|Current|Now|Hiện tại)",
        re.IGNORECASE,
    )

    @classmethod
    def _extract_verified_numbers(cls, bullets: List[str]) -> List[str]:
        if SSOTNormalizer is not None:
            nums = SSOTNormalizer._extract_numbers(" ".join(bullets))
        else:
            nums = re.findall(r"\b\d+(?:[\.,]\d+)?%?\b", " ".join(bullets))
        return sorted(list({n for n in nums if not str(n).startswith("[")}))

    @classmethod
    def _slug_id(cls, prefix: str, *parts: str) -> str:
        raw = "_".join(p for p in parts if p).lower()
        slug = re.sub(r"[^a-z0-9]+", "_", raw).strip("_")[:32]
        return f"{prefix}_{slug}" if slug else f"{prefix}_{uuid.uuid4().hex[:6]}"

    @classmethod
    def parse_with_llm(
        cls,
        markdown_text: str,
        gemini_api_key: Optional[str] = None,
        openai_api_key: Optional[str] = None,
    ) -> Tuple[Optional[Dict[str, Any]], str, str, Optional[str]]:
        """Uses LLMClientAdapter to extract full Harvard CV structure into JSON."""
        if not (gemini_api_key or openai_api_key) or LLMClientAdapter is None:
            return None, "none", "", None

        schema = {
            "profile": {
                "full_name": "string",
                "email": "string",
                "phone": "string",
                "location": "string",
                "university": "string",
                "degree_status": "string (e.g. Final-Year Student, B.S. in Computer Science)",
                "gpa": "string (exact GPA if present, else empty)",
                "target_role": "string (headline or primary role title)",
                "certifications": ["array of strings (verified certifications / awards)"],
            },
            "experiences": [
                {
                    "company": "string",
                    "role": "string",
                    "duration": "string",
                    "location": "string",
                    "department": "string",
                    "bullets": ["array of exact achievement bullets preserving all numbers"],
                }
            ],
            "projects": [
                {
                    "name": "string",
                    "repository": "string (GitHub URL if present)",
                    "tech_stack": "string (comma-separated technologies)",
                    "timeline": "string",
                    "bullets": ["array of exact technical bullets preserving all numbers"],
                }
            ],
        }

        system_instruction = (
            "You are a Zero-Hallucination Harvard CV Parser. Extract structured profile, work experiences, "
            "and technical projects faithfully from the provided CV Markdown. NEVER fabricate metrics, "
            "degrees, dates, or certifications that do not appear in the text. Preserve exact numbers."
        )
        res = LLMClientAdapter().extract_json(
            prompt=markdown_text[:14000],
            target_schema=schema,
            system_instruction=system_instruction,
            gemini_api_key=gemini_api_key,
            openai_api_key=openai_api_key,
            temperature=0.05,
            max_output_tokens=2048,
        )
        if res.ok and isinstance(res.data, dict):
            return res.data, res.provider, res.model, None
        return None, "none", "", res.error

    @classmethod
    def parse_offline_harvard(cls, markdown_text: str) -> Dict[str, Any]:
        """
        Deterministic offline parser resilient to non-standard CV layouts:
        - Handles scrambled/out-of-order sections (e.g., Projects/Experience before Education, Contact at footer).
        - Normalizes fancy fonts, Unicode ligatures, letter-spaced headings, and exotic bullet symbols.
        - Extracts embedded Markdown & PDF hyperlinks (mailto:, tel:, github.com, linkedin.com, portfolio).
        """
        clean_md = cls.normalize_cv_text(markdown_text)

        sections: Dict[str, List[str]] = {
            "header": [],
            "summary": [],
            "education": [],
            "experience": [],
            "projects": [],
            "skills": [],
            "contact": [],
            "other": [],
        }
        current_sec = "header"

        for raw_line in clean_md.splitlines():
            stripped = raw_line.strip()
            if not stripped:
                continue
            matched_sec = None
            for sec_name, rx in cls.SECTION_PATTERNS.items():
                if rx.match(stripped):
                    matched_sec = sec_name
                    break
            if matched_sec:
                current_sec = matched_sec
                continue
            sections[current_sec].append(stripped)

        # 1. Profile from header + summary + contact (resilient when contact is at bottom/sidebar)
        header_block = "\n".join(sections["header"] + sections["summary"] + sections["contact"])
        profile: Dict[str, Any] = {}
        if SSOTNormalizer is not None:
            profile = SSOTNormalizer._heuristic_autofill_profile(header_block, {})
        else:
            profile = {}

        # Clean markdown heading prefix (# Name) from header or contact lines if needed
        if not profile.get("full_name"):
            for candidate_line in (sections["header"] + sections["contact"]):
                first_clean = re.sub(r"^#{1,4}\s*|\*\*|__|\[([^\]]+)\]\([^)]+\)", r"\1", candidate_line).strip()
                first_clean = re.sub(r"^(?:name|full\s*name)\s*[:\-]\s*", "", first_clean, flags=re.IGNORECASE).strip()
                tokens = [t for t in re.split(r"[\s,]+", first_clean) if t]
                if 2 <= len(tokens) <= 5 and "@" not in first_clean and "http" not in first_clean.lower() and not re.search(r"\d", first_clean):
                    profile["full_name"] = first_clean
                    break

        # Full-document contact & link sweep (handles contact block anywhere in scrambled layout)
        if not profile.get("email"):
            mailto_m = re.search(r"mailto:([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)", clean_md, re.IGNORECASE)
            if mailto_m:
                profile["email"] = mailto_m.group(1)
            else:
                m = re.search(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", clean_md)
                if m:
                    profile["email"] = m.group(0)

        if not profile.get("phone"):
            tel_m = re.search(r"tel:([+\d\s().\-]{7,20})", clean_md, re.IGNORECASE)
            if tel_m:
                profile["phone"] = tel_m.group(1).strip()
            else:
                m = re.search(r"(?:\+?\d{1,3}[\s.-]?)?\(?\d{2,4}\)?[\s.-]?\d{3}[\s.-]?\d{3,4}", header_block or clean_md)
                if m:
                    profile["phone"] = m.group(0).strip()

        # Extract embedded social / portfolio URLs across the entire CV
        linkedin_m = re.search(r"https?://(?:www\.)?linkedin\.com/in/[A-Za-z0-9_.\-%]+", clean_md, re.IGNORECASE)
        if linkedin_m:
            profile["linkedin"] = linkedin_m.group(0).rstrip(").,]")

        github_urls = re.findall(r"https?://(?:www\.)?github\.com/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)?", clean_md, re.IGNORECASE)
        github_profile_url = next((u.rstrip(").,]") for u in github_urls if u.rstrip("/").count("/") == 3), None)
        github_repo_urls = [u.rstrip(").,]") for u in github_urls if u.rstrip("/").count("/") >= 4]
        if github_profile_url:
            profile["github"] = github_profile_url
        elif github_repo_urls:
            # Derive profile root from first repo URL
            parts = github_repo_urls[0].split("/")
            if len(parts) >= 4:
                profile["github"] = "/".join(parts[:4])

        # Parse Education section for university, degree_status, GPA
        edu_text = "\n".join(sections["education"])
        if edu_text:
            gpa_m = re.search(r"GPA\s*[:=]?\s*(\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?)", edu_text, re.IGNORECASE)
            if gpa_m:
                profile["gpa"] = gpa_m.group(1).replace(" ", "")
            for line in sections["education"]:
                clean_l = re.sub(r"^[-*•]\s*|\*\*", "", line).strip()
                if not profile.get("university") and re.search(r"(university|institute|college|học viện|đại học|huit|hust)", clean_l, re.IGNORECASE):
                    uni_part = re.split(r"\s*\|\s*|\s{2,}|—|--", clean_l)[0].strip()
                    profile["university"] = uni_part
                if not profile.get("degree_status") and re.search(r"(bachelor|b\.s\.|b\.a\.|m\.s\.|master|final-year|candidate|student|sinh viên|cử nhân|kỹ sư)", clean_l, re.IGNORECASE):
                    deg_part = re.split(r"\s*\|\s*|\s{2,}|GPA", clean_l)[0].strip().rstrip(",;-")
                    profile["degree_status"] = deg_part

        # Parse Certifications from skills/certifications section
        certs = list(profile.get("certifications") or [])
        for line in sections["skills"]:
            clean_l = re.sub(r"^[-*•]\s*|\*\*", "", line).strip()
            if re.search(r"(certif|aws|google data|cfa|mos|ielts|toeic|top \d+|award|chứng chỉ)", clean_l, re.IGNORECASE):
                val = re.sub(r"^(?:certifications?|awards?|chứng chỉ)\s*[:\-]\s*", "", clean_l, flags=re.IGNORECASE).strip()
                for item in re.split(r";|\|", val):
                    c = item.strip()
                    if c and c not in certs:
                        certs.append(c)
        if certs:
            profile["certifications"] = certs

        # 2. Parse Experience entries
        experiences = cls._parse_entry_blocks(sections["experience"], kind="experience")

        # 3. Parse Project entries & attach discovered GitHub repo URLs when matched
        projects = cls._parse_entry_blocks(sections["projects"], kind="project")
        for proj in projects:
            if not proj.get("repository") and github_repo_urls:
                proj_tokens = [t for t in re.split(r"[^a-z0-9]+", proj.get("name", "").lower()) if len(t) >= 3]
                for repo_u in github_repo_urls:
                    repo_lower = repo_u.lower()
                    if any(tok in repo_lower for tok in proj_tokens):
                        proj["repository"] = repo_u
                        break

        return {
            "profile": profile,
            "experiences": experiences,
            "projects": projects,
        }

    @classmethod
    def _parse_entry_blocks(cls, lines: List[str], kind: str) -> List[Dict[str, Any]]:
        """Groups Harvard section lines into structured experience or project blocks."""
        entries: List[Dict[str, Any]] = []
        current: Optional[Dict[str, Any]] = None

        def _flush() -> None:
            nonlocal current
            if current and (current.get("company") or current.get("name") or current.get("bullets")):
                current["verified_numbers"] = cls._extract_verified_numbers(current.get("bullets", []))
                entries.append(current)
            current = None

        for raw in lines:
            is_bullet = bool(re.match(r"^(?:[-*•▪◦]|\d+\.)\s+", raw))
            clean = re.sub(r"^(?:[-*•▪◦]|\d+\.)\s+", "", raw).strip()
            clean_no_md = re.sub(r"\*\*|__", "", clean).strip()

            if is_bullet:
                if current is None:
                    current = cls._new_empty_entry(kind)
                if len(clean_no_md) > 4:
                    current["bullets"].append(clean_no_md)
                continue

            # Non-bullet line: either a new entry header or a role/subtitle line
            date_m = cls.DATE_RANGE_RE.search(clean_no_md)
            date_str = date_m.group(0).strip() if date_m else ""
            head_without_date = cls.DATE_RANGE_RE.sub("", clean_no_md).strip(" |—–-,")

            # If we already have an entry with bullets, a new non-bullet line starts a new entry
            if current is None or current.get("bullets"):
                _flush()
                current = cls._new_empty_entry(kind)
                if kind == "experience":
                    parts = [p.strip() for p in re.split(r"\s*\|\s*|\s+[—–-]\s+", head_without_date) if p.strip()]
                    current["company"] = parts[0] if parts else head_without_date
                    if len(parts) >= 2:
                        current["role"] = parts[1]
                    if len(parts) >= 3:
                        current["location"] = parts[2]
                    if date_str:
                        current["duration"] = date_str
                    current["id"] = cls._slug_id("exp", current["company"], current.get("role", ""))
                else:
                    parts = [p.strip() for p in re.split(r"\s*\|\s*", head_without_date) if p.strip()]
                    current["name"] = parts[0] if parts else head_without_date
                    if len(parts) >= 2:
                        current["tech_stack"] = ", ".join(parts[1:])
                    url_m = re.search(r"https?://github\.com/\S+", clean_no_md)
                    if url_m:
                        current["repository"] = url_m.group(0).rstrip(")")
                    if date_str:
                        current["timeline"] = date_str
                    current["id"] = cls._slug_id("proj", current["name"])
            else:
                # Second header line (e.g. italic role title + dates in Harvard template)
                if kind == "experience":
                    if date_str and not current.get("duration"):
                        current["duration"] = date_str
                    if head_without_date:
                        if not current.get("role"):
                            current["role"] = head_without_date
                        elif not current.get("location"):
                            current["location"] = head_without_date
                    current["id"] = cls._slug_id("exp", current.get("company", ""), current.get("role", ""))
                else:
                    if date_str and not current.get("timeline"):
                        current["timeline"] = date_str
                    if head_without_date and not current.get("tech_stack"):
                        current["tech_stack"] = head_without_date

        _flush()
        return entries

    @staticmethod
    def _new_empty_entry(kind: str) -> Dict[str, Any]:
        if kind == "experience":
            return {
                "id": f"exp_{uuid.uuid4().hex[:6]}",
                "company": "",
                "role": "",
                "duration": "",
                "location": "",
                "department": "",
                "verified_numbers": [],
                "bullets": [],
            }
        return {
            "id": f"proj_{uuid.uuid4().hex[:6]}",
            "name": "",
            "repository": "",
            "tech_stack": "",
            "timeline": "",
            "verified_numbers": [],
            "bullets": [],
        }

    @classmethod
    def normalize_structured_output(cls, raw_data: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Sanitizes LLM or heuristic output and enforces verified numeric anchoring."""
        prof_raw = raw_data.get("profile") or {}
        profile: Dict[str, Any] = {}
        for k in ("full_name", "email", "phone", "location", "linkedin", "github", "portfolio", "university", "degree_status", "gpa", "target_role", "certifications"):
            val = prof_raw.get(k)
            if SSOTNormalizer is not None:
                clean = SSOTNormalizer._sanitize_extracted_value(k, val)
            else:
                clean = val
            if clean is not None:
                profile[k] = clean
        if profile.get("target_role"):
            profile["target_track"] = profile["target_role"]

        experiences: List[Dict[str, Any]] = []
        for idx, exp in enumerate(raw_data.get("experiences") or [], start=1):
            if not isinstance(exp, dict):
                continue
            bullets = [str(b).strip() for b in (exp.get("bullets") or []) if str(b).strip()]
            company = str(exp.get("company") or "").strip()
            role = str(exp.get("role") or "").strip()
            if not (company or role or bullets):
                continue
            experiences.append({
                "id": str(exp.get("id") or cls._slug_id("exp", company or f"entry_{idx}", role)),
                "company": company or f"Organization {idx}",
                "role": role or "Contributor",
                "duration": str(exp.get("duration") or "").strip(),
                "location": str(exp.get("location") or "").strip(),
                "department": str(exp.get("department") or "").strip(),
                "bullets": bullets,
                "verified_numbers": cls._extract_verified_numbers(bullets),
            })

        projects: List[Dict[str, Any]] = []
        for idx, proj in enumerate(raw_data.get("projects") or [], start=1):
            if not isinstance(proj, dict):
                continue
            bullets = [str(b).strip() for b in (proj.get("bullets") or []) if str(b).strip()]
            name = str(proj.get("name") or "").strip()
            if not (name or bullets):
                continue
            tech = proj.get("tech_stack") or ""
            if isinstance(tech, list):
                tech = ", ".join(str(t).strip() for t in tech if str(t).strip())
            projects.append({
                "id": str(proj.get("id") or cls._slug_id("proj", name or f"entry_{idx}")),
                "name": name or f"Project {idx}",
                "repository": str(proj.get("repository") or "").strip(),
                "tech_stack": str(tech).strip(),
                "timeline": str(proj.get("timeline") or "").strip(),
                "bullets": bullets,
                "verified_numbers": cls._extract_verified_numbers(bullets),
            })

        return profile, experiences, projects


class HarvardCVOCRService:
    """High-level facade coordinating Document OCR, Harvard CV parsing, and safe SSOT persistence."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = Path(project_root).resolve() if project_root else Path(__file__).resolve().parents[2]
        self.config_mgr = OCRConfigManager(self.project_root)
        self.ocr_engine = DocumentOCREngine(self.config_mgr)

    def analyze_cv_bytes(
        self,
        file_bytes: bytes,
        filename: str,
        force_ocr: bool = False,
        gemini_api_key: Optional[str] = None,
        openai_api_key: Optional[str] = None,
    ) -> HarvardCVParseResult:
        """Runs OCR extraction + Harvard CV structural parsing on uploaded file bytes."""
        ocr_res = self.ocr_engine.extract_markdown(
            file_bytes=file_bytes,
            filename=filename,
            force_ocr=force_ocr,
            gemini_api_key=gemini_api_key,
            openai_api_key=openai_api_key,
        )
        if not ocr_res.ok or not ocr_res.markdown.strip():
            return HarvardCVParseResult(
                ok=False,
                ocr_engine=ocr_res.engine,
                warnings=ocr_res.warnings,
                error=ocr_res.error or "Không thể trích xuất văn bản từ tệp CV.",
            )

        warnings = list(ocr_res.warnings)
        llm_data, provider, model, llm_err = HarvardCVStructureParser.parse_with_llm(
            markdown_text=ocr_res.markdown,
            gemini_api_key=gemini_api_key,
            openai_api_key=openai_api_key,
        )

        if llm_data is not None:
            profile, experiences, projects = HarvardCVStructureParser.normalize_structured_output(llm_data)
            return HarvardCVParseResult(
                ok=True,
                profile=profile,
                experiences=experiences,
                projects=projects,
                raw_markdown=ocr_res.markdown,
                ocr_engine=ocr_res.engine,
                parse_provider=provider,
                parse_model=model,
                warnings=warnings,
            )

        if llm_err:
            warnings.append(f"AI Parser không khả dụng ({llm_err}); đã dùng bộ phân tích Harvard Offline.")

        offline_data = HarvardCVStructureParser.parse_offline_harvard(ocr_res.markdown)
        profile, experiences, projects = HarvardCVStructureParser.normalize_structured_output(offline_data)
        return HarvardCVParseResult(
            ok=True,
            profile=profile,
            experiences=experiences,
            projects=projects,
            raw_markdown=ocr_res.markdown,
            ocr_engine=ocr_res.engine,
            parse_provider="harvard-heuristic",
            parse_model="offline-parser",
            warnings=warnings,
        )

    def persist_to_ssot(
        self,
        parse_result: HarvardCVParseResult,
        file_writer: Optional[Any] = None,
    ) -> List[Path]:
        """
        Writes parsed Profile, Experiences, and Projects into SSOT Markdown files.
        Returns list of relative paths written.
        """
        if not parse_result.ok or SSOTNormalizer is None:
            return []

        written: List[Path] = []

        def _write(rel_path: Path, content: str) -> None:
            if file_writer is not None:
                file_writer(rel_path, content)
            else:
                abs_path = self.project_root / rel_path
                abs_path.parent.mkdir(parents=True, exist_ok=True)
                abs_path.write_text(content, encoding="utf-8")
            written.append(rel_path)

        # 1. Profile + Ground Truth
        if parse_result.profile:
            gt_rel = Path("metadata/core/GROUND_TRUTH.md")
            prof_rel = Path("metadata/core/profile.md")
            if not (self.project_root / gt_rel).exists() and (self.project_root / "metadata/core/GROUND_TRUTH.template.md").exists():
                gt_rel = Path("metadata/core/GROUND_TRUTH.template.md")
            if not (self.project_root / prof_rel).exists() and (self.project_root / "metadata/core/profile.template.md").exists():
                prof_rel = Path("metadata/core/profile.template.md")
            _write(gt_rel, SSOTNormalizer.serialize_ground_truth(parse_result.profile))
            _write(prof_rel, SSOTNormalizer.serialize_profile(parse_result.profile))

        # 2. Experiences
        for idx, exp in enumerate(parse_result.experiences, start=1):
            slug = re.sub(r"[^a-zA-Z0-9_]+", "_", f"exp_{exp.get('company', '')}_{exp.get('role', '')}").lower().strip("_")
            slug = slug[:48] or f"exp_ocr_{idx}"
            rel = Path(f"metadata/portfolio/experiences/{slug}.md")
            _write(rel, SSOTNormalizer.serialize_experience(exp))

        # 3. Projects
        for idx, proj in enumerate(parse_result.projects, start=1):
            slug = re.sub(r"[^a-zA-Z0-9_]+", "_", f"proj_{proj.get('name', '')}").lower().strip("_")
            slug = slug[:48] or f"proj_ocr_{idx}"
            rel = Path(f"metadata/portfolio/projects/{slug}.md")
            _write(rel, SSOTNormalizer.serialize_project(proj))

        return written
