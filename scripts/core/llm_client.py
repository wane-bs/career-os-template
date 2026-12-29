#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Centralized Safe SSL & Multi-Provider LLM Client Adapter (CareerOS v2.1).
Implements OOP architecture:
- SafeSSLContextBuilder: Cross-platform CA bundle resolver (fixes macOS Python 3.12 SSL errors).
- LLMConfigManager: Reads dynamic model fallback chains & timeouts from template.config.json.
- LLMCallResult: Typed result contract with provider/model telemetry and redacted errors.
- LLMClientAdapter: Unified JSON extractor with Gemini -> OpenAI automatic fallback.
"""

import base64
import json
import os
import re
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import certifi
except ImportError:
    certifi = None  # type: ignore


class SafeSSLContextBuilder:
    """Builds a cross-platform SSL context that avoids macOS Python.org CA bundle failures."""

    MACOS_SYSTEM_CA = "/etc/ssl/cert.pem"

    @classmethod
    def build(cls) -> ssl.SSLContext:
        """Returns an SSLContext backed by certifi, macOS system cert bundle, or OS default."""
        if certifi is not None:
            try:
                ca_path = certifi.where()
                if ca_path and os.path.exists(ca_path):
                    return ssl.create_default_context(cafile=ca_path)
            except Exception:
                pass

        if os.path.exists(cls.MACOS_SYSTEM_CA):
            try:
                return ssl.create_default_context(cafile=cls.MACOS_SYSTEM_CA)
            except Exception:
                pass

        return ssl.create_default_context()


class LLMConfigManager:
    """Loads centralized LLM provider/model fallback chains from template.config.json."""

    DEFAULT_GEMINI_MODELS: List[str] = ["gemini-2.5-flash", "gemini-2.0-flash"]
    DEFAULT_OPENAI_MODELS: List[str] = ["gpt-4o-mini"]
    DEFAULT_TIMEOUT_SECONDS: int = 20

    def __init__(self, project_root: Optional[Path] = None):
        if project_root is not None:
            self.project_root = Path(project_root).resolve()
        else:
            self.project_root = Path(__file__).resolve().parents[2]
        self._config = self._load_llm_section()

    def _load_llm_section(self) -> Dict[str, Any]:
        cfg_path = self.project_root / "template.config.json"
        if cfg_path.exists():
            try:
                raw = json.loads(cfg_path.read_text(encoding="utf-8"))
                llm_cfg = raw.get("llm", {})
                if isinstance(llm_cfg, dict):
                    return llm_cfg
            except Exception:
                pass
        return {}

    def get_gemini_models(self) -> List[str]:
        models = self._config.get("gemini_models")
        if isinstance(models, list) and models:
            return [str(m).strip() for m in models if str(m).strip()]
        return list(self.DEFAULT_GEMINI_MODELS)

    def get_primary_gemini_model(self) -> str:
        return self.get_gemini_models()[0]

    def get_openai_models(self) -> List[str]:
        models = self._config.get("openai_models")
        if isinstance(models, list) and models:
            return [str(m).strip() for m in models if str(m).strip()]
        return list(self.DEFAULT_OPENAI_MODELS)

    def get_timeout_seconds(self) -> int:
        val = self._config.get("timeout_seconds")
        try:
            parsed = int(val)
            if parsed > 0:
                return parsed
        except (TypeError, ValueError):
            pass
        return self.DEFAULT_TIMEOUT_SECONDS


@dataclass
class LLMCallResult:
    """Structured result returned by LLMClientAdapter."""

    ok: bool
    data: Any = None
    provider: str = ""
    model: str = ""
    error: Optional[str] = None


class LLMClientAdapter:
    """
    Unified REST adapter for Gemini and OpenAI JSON extraction / generation.
    Guarantees zero secret leakage in error messages and cross-platform SSL safety.
    """

    GEMINI_ENDPOINT_TMPL = (
        "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    )
    OPENAI_ENDPOINT = "https://api.openai.com/v1/chat/completions"

    def __init__(self, config_mgr: Optional[LLMConfigManager] = None):
        self.config_mgr = config_mgr or LLMConfigManager()

    @staticmethod
    def _redact_secrets(message: str, secrets: List[Optional[str]]) -> str:
        redacted = str(message)
        for sec in secrets:
            if sec and len(sec) >= 6:
                redacted = redacted.replace(sec, "[REDACTED_KEY]")
        redacted = re.sub(r"AIza[0-9A-Za-z\-_]{20,}", "[REDACTED_KEY]", redacted)
        redacted = re.sub(r"sk-[A-Za-z0-9\-_]{16,}", "[REDACTED_KEY]", redacted)
        return redacted

    @staticmethod
    def _parse_json_payload(raw_text: str) -> Any:
        cleaned = raw_text.strip()
        # Strip optional markdown code fences
        fence_match = re.match(r"^```(?:json)?\s*\r?\n?(.*?)\r?\n?```$", cleaned, re.DOTALL)
        if fence_match:
            cleaned = fence_match.group(1).strip()
        return json.loads(cleaned)

    @staticmethod
    def _format_http_error(provider: str, model: str, err: urllib.error.HTTPError) -> str:
        code = getattr(err, "code", 0)
        reason = getattr(err, "reason", "")
        detail = ""
        try:
            body = err.read().decode("utf-8", errors="replace")
            parsed = json.loads(body)
            if isinstance(parsed, dict):
                err_obj = parsed.get("error", {})
                if isinstance(err_obj, dict) and err_obj.get("message"):
                    detail = str(err_obj["message"])[:160]
        except Exception:
            pass
        if code == 401 or code == 403:
            hint = "API Key không hợp lệ hoặc không có quyền truy cập"
        elif code == 404:
            hint = f"Model '{model}' không khả dụng"
        elif code == 429:
            hint = "Vượt giới hạn quota/rate-limit"
        else:
            hint = f"HTTP {code} {reason}".strip()
        return f"{provider} ({model}): {hint}" + (f" — {detail}" if detail else "")

    @staticmethod
    def _format_url_error(provider: str, model: str, err: Exception) -> str:
        err_str = str(err)
        if "CERTIFICATE_VERIFY_FAILED" in err_str or "SSL" in err_str.upper():
            return f"{provider} ({model}): Lỗi chứng chỉ SSL ({err_str[:120]})"
        if "timed out" in err_str.lower():
            return f"{provider} ({model}): Quá thời gian phản hồi (Timeout)"
        return f"{provider} ({model}): {err_str[:140]}"

    def _call_gemini(
        self,
        api_key: str,
        model: str,
        prompt_text: str,
        temperature: float = 0.1,
        max_output_tokens: int = 1024,
        expect_json: bool = True,
        timeout: Optional[int] = None,
    ) -> LLMCallResult:
        url = self.GEMINI_ENDPOINT_TMPL.format(model=model)
        gen_cfg: Dict[str, Any] = {
            "temperature": temperature,
            "maxOutputTokens": max_output_tokens,
        }
        if expect_json:
            gen_cfg["responseMimeType"] = "application/json"

        payload = {
            "contents": [{"parts": [{"text": prompt_text}]}],
            "generationConfig": gen_cfg,
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key.strip()},
            method="POST",
        )
        ssl_ctx = SafeSSLContextBuilder.build()
        req_timeout = timeout or self.config_mgr.get_timeout_seconds()

        try:
            with urllib.request.urlopen(req, timeout=req_timeout, context=ssl_ctx) as resp:
                resp_data = json.loads(resp.read().decode("utf-8"))
            candidates = resp_data.get("candidates", [])
            if not candidates:
                return LLMCallResult(
                    ok=False,
                    provider="gemini",
                    model=model,
                    error=f"Gemini ({model}): Phản hồi rỗng (không có candidates).",
                )
            parts = candidates[0].get("content", {}).get("parts", [])
            if not parts or not parts[0].get("text"):
                return LLMCallResult(
                    ok=False,
                    provider="gemini",
                    model=model,
                    error=f"Gemini ({model}): Phản hồi không chứa nội dung văn bản.",
                )
            parsed = self._parse_json_payload(parts[0]["text"])
            return LLMCallResult(ok=True, data=parsed, provider="gemini", model=model)
        except urllib.error.HTTPError as exc:
            err_msg = self._redact_secrets(self._format_http_error("Gemini", model, exc), [api_key])
            return LLMCallResult(ok=False, provider="gemini", model=model, error=err_msg)
        except Exception as exc:
            err_msg = self._redact_secrets(self._format_url_error("Gemini", model, exc), [api_key])
            return LLMCallResult(ok=False, provider="gemini", model=model, error=err_msg)

    def _call_openai(
        self,
        api_key: str,
        model: str,
        system_instruction: str,
        user_prompt: str,
        temperature: float = 0.1,
        max_output_tokens: int = 1024,
        expect_json_object: bool = True,
        timeout: Optional[int] = None,
    ) -> LLMCallResult:
        payload: Dict[str, Any] = {
            "model": model,
            "temperature": temperature,
            "max_tokens": max_output_tokens,
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": user_prompt},
            ],
        }
        if expect_json_object:
            payload["response_format"] = {"type": "json_object"}

        req = urllib.request.Request(
            self.OPENAI_ENDPOINT,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key.strip()}",
            },
            method="POST",
        )
        ssl_ctx = SafeSSLContextBuilder.build()
        req_timeout = timeout or self.config_mgr.get_timeout_seconds()

        try:
            with urllib.request.urlopen(req, timeout=req_timeout, context=ssl_ctx) as resp:
                resp_data = json.loads(resp.read().decode("utf-8"))
            choices = resp_data.get("choices", [])
            if not choices:
                return LLMCallResult(
                    ok=False,
                    provider="openai",
                    model=model,
                    error=f"OpenAI ({model}): Phản hồi rỗng.",
                )
            text_out = choices[0].get("message", {}).get("content", "")
            if not text_out:
                return LLMCallResult(
                    ok=False,
                    provider="openai",
                    model=model,
                    error=f"OpenAI ({model}): Phản hồi không chứa nội dung.",
                )
            parsed = self._parse_json_payload(text_out)
            return LLMCallResult(ok=True, data=parsed, provider="openai", model=model)
        except urllib.error.HTTPError as exc:
            err_msg = self._redact_secrets(self._format_http_error("OpenAI", model, exc), [api_key])
            return LLMCallResult(ok=False, provider="openai", model=model, error=err_msg)
        except Exception as exc:
            err_msg = self._redact_secrets(self._format_url_error("OpenAI", model, exc), [api_key])
            return LLMCallResult(ok=False, provider="openai", model=model, error=err_msg)

    @staticmethod
    def _is_valid_key(key: Optional[str]) -> bool:
        if not key or not isinstance(key, str):
            return False
        k = key.strip()
        if not k or k.startswith("your_") or k.startswith("placeholder") or k.startswith("["):
            return False
        return True

    def extract_json(
        self,
        prompt: str,
        target_schema: Dict[str, Any],
        system_instruction: str,
        gemini_api_key: Optional[str] = None,
        openai_api_key: Optional[str] = None,
        temperature: float = 0.1,
        max_output_tokens: int = 1024,
        timeout: Optional[int] = None,
    ) -> LLMCallResult:
        """
        Extracts a JSON object matching target_schema using Gemini (with model fallback)
        and automatically falling back to OpenAI when openai_api_key is provided.
        """
        schema_desc = json.dumps(target_schema, ensure_ascii=False, indent=2)
        user_body = (
            f"Hãy trích xuất thông tin từ đoạn văn bản dưới đây và trả về DUY NHẤT một đối tượng JSON "
            f"tuân thủ đúng cấu trúc schema sau (trường nào không có thông tin hãy để chuỗi rỗng \"\" hoặc mảng rỗng []):\n"
            f"```json\n{schema_desc}\n```\n\n"
            f"Văn bản người dùng:\n\"\"\"\n{prompt}\n\"\"\""
        )
        full_gemini_prompt = f"{system_instruction}\n\n{user_body}"

        errors: List[str] = []

        if self._is_valid_key(gemini_api_key):
            for model in self.config_mgr.get_gemini_models():
                res = self._call_gemini(
                    api_key=gemini_api_key or "",
                    model=model,
                    prompt_text=full_gemini_prompt,
                    temperature=temperature,
                    max_output_tokens=max_output_tokens,
                    expect_json=True,
                    timeout=timeout,
                )
                if res.ok and isinstance(res.data, dict):
                    return res
                if res.error:
                    errors.append(res.error)

        if self._is_valid_key(openai_api_key):
            for model in self.config_mgr.get_openai_models():
                res = self._call_openai(
                    api_key=openai_api_key or "",
                    model=model,
                    system_instruction=system_instruction,
                    user_prompt=user_body,
                    temperature=temperature,
                    max_output_tokens=max_output_tokens,
                    expect_json_object=True,
                    timeout=timeout,
                )
                if res.ok and isinstance(res.data, dict):
                    return res
                if res.error:
                    errors.append(res.error)

        combined_err = " | ".join(errors) if errors else "Chưa cấu hình GEMINI_API_KEY hoặc OPENAI_API_KEY."
        return LLMCallResult(ok=False, error=combined_err)

    def extract_markdown_from_media(
        self,
        file_bytes: bytes,
        mime_type: str,
        gemini_api_key: Optional[str] = None,
        openai_api_key: Optional[str] = None,
        timeout: Optional[int] = None,
    ) -> LLMCallResult:
        """
        Multimodal Vision OCR fallback for scanned PDFs and CV images.
        - Gemini supports both application/pdf and image/* via inline_data.
        - OpenAI supports image/* via image_url data URI.
        """
        if not file_bytes:
            return LLMCallResult(ok=False, error="Tệp đầu vào rỗng.")

        b64_payload = base64.b64encode(file_bytes).decode("ascii")
        ocr_instruction = (
            "You are a precision Document OCR engine specialized in Harvard-format CVs/Resumes. "
            "Transcribe ALL visible text faithfully into clean Markdown preserving reading order, "
            "section headings (EDUCATION, EXPERIENCE, PROJECTS, SKILLS, CERTIFICATIONS), dates, "
            "contact details, and exact numbers/percentages. Do NOT invent or summarize any text. "
            "Return ONLY the raw Markdown text without outer code fences."
        )
        errors: List[str] = []
        ssl_ctx = SafeSSLContextBuilder.build()
        req_timeout = max(30, timeout or self.config_mgr.get_timeout_seconds())

        if self._is_valid_key(gemini_api_key):
            for model in self.config_mgr.get_gemini_models():
                url = self.GEMINI_ENDPOINT_TMPL.format(model=model)
                payload = {
                    "contents": [
                        {
                            "parts": [
                                {"text": ocr_instruction},
                                {"inline_data": {"mime_type": mime_type, "data": b64_payload}},
                            ]
                        }
                    ],
                    "generationConfig": {"temperature": 0.0, "maxOutputTokens": 4096},
                }
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json", "x-goog-api-key": (gemini_api_key or "").strip()},
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req, timeout=req_timeout, context=ssl_ctx) as resp:
                        resp_data = json.loads(resp.read().decode("utf-8"))
                    candidates = resp_data.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        text_out = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
                        if text_out:
                            return LLMCallResult(ok=True, data=text_out, provider="gemini-vision", model=model)
                    errors.append(f"Gemini Vision ({model}): Phản hồi OCR rỗng.")
                except urllib.error.HTTPError as exc:
                    errors.append(self._redact_secrets(self._format_http_error("Gemini Vision", model, exc), [gemini_api_key]))
                except Exception as exc:
                    errors.append(self._redact_secrets(self._format_url_error("Gemini Vision", model, exc), [gemini_api_key]))

        if self._is_valid_key(openai_api_key) and mime_type.startswith("image/"):
            data_uri = f"data:{mime_type};base64,{b64_payload}"
            for model in self.config_mgr.get_openai_models():
                payload = {
                    "model": model,
                    "temperature": 0.0,
                    "max_tokens": 4096,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": ocr_instruction},
                                {"type": "image_url", "image_url": {"url": data_uri}},
                            ],
                        }
                    ],
                }
                req = urllib.request.Request(
                    self.OPENAI_ENDPOINT,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {(openai_api_key or '').strip()}",
                    },
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req, timeout=req_timeout, context=ssl_ctx) as resp:
                        resp_data = json.loads(resp.read().decode("utf-8"))
                    choices = resp_data.get("choices", [])
                    if choices:
                        text_out = str(choices[0].get("message", {}).get("content", "")).strip()
                        if text_out:
                            return LLMCallResult(ok=True, data=text_out, provider="openai-vision", model=model)
                    errors.append(f"OpenAI Vision ({model}): Phản hồi OCR rỗng.")
                except urllib.error.HTTPError as exc:
                    errors.append(self._redact_secrets(self._format_http_error("OpenAI Vision", model, exc), [openai_api_key]))
                except Exception as exc:
                    errors.append(self._redact_secrets(self._format_url_error("OpenAI Vision", model, exc), [openai_api_key]))

        combined_err = " | ".join(errors) if errors else "Không có engine Vision OCR khả dụng (cần GEMINI_API_KEY cho PDF/ảnh hoặc OPENAI_API_KEY cho ảnh)."
        return LLMCallResult(ok=False, error=combined_err)

    def generate_json_array(
        self,
        prompt_text: str,
        system_instruction: str = "Return strictly valid JSON.",
        gemini_api_key: Optional[str] = None,
        openai_api_key: Optional[str] = None,
        temperature: float = 0.7,
        max_output_tokens: int = 1024,
        timeout: Optional[int] = None,
    ) -> LLMCallResult:
        """
        Generates a JSON array (e.g., interview drill questions) using Gemini -> OpenAI fallback.
        """
        errors: List[str] = []

        if self._is_valid_key(gemini_api_key):
            for model in self.config_mgr.get_gemini_models():
                res = self._call_gemini(
                    api_key=gemini_api_key or "",
                    model=model,
                    prompt_text=prompt_text,
                    temperature=temperature,
                    max_output_tokens=max_output_tokens,
                    expect_json=True,
                    timeout=timeout,
                )
                if res.ok:
                    arr = res.data
                    if isinstance(arr, dict):
                        for v in arr.values():
                            if isinstance(v, list):
                                arr = v
                                break
                    if isinstance(arr, list):
                        return LLMCallResult(ok=True, data=arr, provider="gemini", model=model)
                if res.error:
                    errors.append(res.error)

        if self._is_valid_key(openai_api_key):
            for model in self.config_mgr.get_openai_models():
                res = self._call_openai(
                    api_key=openai_api_key or "",
                    model=model,
                    system_instruction=system_instruction,
                    user_prompt=prompt_text + '\nWrap the JSON array inside {"items": [...]}',
                    temperature=temperature,
                    max_output_tokens=max_output_tokens,
                    expect_json_object=True,
                    timeout=timeout,
                )
                if res.ok:
                    arr = res.data
                    if isinstance(arr, dict):
                        for v in arr.values():
                            if isinstance(v, list):
                                arr = v
                                break
                    if isinstance(arr, list):
                        return LLMCallResult(ok=True, data=arr, provider="openai", model=model)
                if res.error:
                    errors.append(res.error)

        combined_err = " | ".join(errors) if errors else "Chưa cấu hình GEMINI_API_KEY hoặc OPENAI_API_KEY."
        return LLMCallResult(ok=False, error=combined_err)

    def extract_markdown_from_media(
        self,
        file_bytes: bytes,
        mime_type: str,
        gemini_api_key: Optional[str] = None,
        openai_api_key: Optional[str] = None,
        timeout: Optional[int] = None,
    ) -> LLMCallResult:
        """
        Multimodal Vision OCR fallback for scanned PDFs and CV images.
        - Gemini supports both application/pdf and image/* via inline_data.
        - OpenAI supports image/* via image_url data URI.
        """
        if not file_bytes:
            return LLMCallResult(ok=False, error="Tệp đầu vào rỗng.")

        b64_payload = base64.b64encode(file_bytes).decode("ascii")
        ocr_instruction = (
            "You are a precision Document OCR engine specialized in Harvard-format CVs/Resumes. "
            "Transcribe ALL visible text faithfully into clean Markdown preserving reading order, "
            "section headings (EDUCATION, EXPERIENCE, PROJECTS, SKILLS, CERTIFICATIONS), dates, "
            "contact details, and exact numbers/percentages. Do NOT invent or summarize any text. "
            "Return ONLY the raw Markdown text without outer code fences."
        )
        errors: List[str] = []
        ssl_ctx = SafeSSLContextBuilder.build()
        req_timeout = max(30, timeout or self.config_mgr.get_timeout_seconds())

        if self._is_valid_key(gemini_api_key):
            for model in self.config_mgr.get_gemini_models():
                url = self.GEMINI_ENDPOINT_TMPL.format(model=model)
                payload = {
                    "contents": [
                        {
                            "parts": [
                                {"text": ocr_instruction},
                                {"inline_data": {"mime_type": mime_type, "data": b64_payload}},
                            ]
                        }
                    ],
                    "generationConfig": {"temperature": 0.0, "maxOutputTokens": 4096},
                }
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json", "x-goog-api-key": (gemini_api_key or "").strip()},
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req, timeout=req_timeout, context=ssl_ctx) as resp:
                        resp_data = json.loads(resp.read().decode("utf-8"))
                    candidates = resp_data.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        text_out = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
                        if text_out:
                            return LLMCallResult(ok=True, data=text_out, provider="gemini-vision", model=model)
                    errors.append(f"Gemini Vision ({model}): Phản hồi OCR rỗng.")
                except urllib.error.HTTPError as exc:
                    errors.append(self._redact_secrets(self._format_http_error("Gemini Vision", model, exc), [gemini_api_key]))
                except Exception as exc:
                    errors.append(self._redact_secrets(self._format_url_error("Gemini Vision", model, exc), [gemini_api_key]))

        if self._is_valid_key(openai_api_key) and mime_type.startswith("image/"):
            data_uri = f"data:{mime_type};base64,{b64_payload}"
            for model in self.config_mgr.get_openai_models():
                payload = {
                    "model": model,
                    "temperature": 0.0,
                    "max_tokens": 4096,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": ocr_instruction},
                                {"type": "image_url", "image_url": {"url": data_uri}},
                            ],
                        }
                    ],
                }
                req = urllib.request.Request(
                    self.OPENAI_ENDPOINT,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {(openai_api_key or '').strip()}",
                    },
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req, timeout=req_timeout, context=ssl_ctx) as resp:
                        resp_data = json.loads(resp.read().decode("utf-8"))
                    choices = resp_data.get("choices", [])
                    if choices:
                        text_out = str(choices[0].get("message", {}).get("content", "")).strip()
                        if text_out:
                            return LLMCallResult(ok=True, data=text_out, provider="openai-vision", model=model)
                    errors.append(f"OpenAI Vision ({model}): Phản hồi OCR rỗng.")
                except urllib.error.HTTPError as exc:
                    errors.append(self._redact_secrets(self._format_http_error("OpenAI Vision", model, exc), [openai_api_key]))
                except Exception as exc:
                    errors.append(self._redact_secrets(self._format_url_error("OpenAI Vision", model, exc), [openai_api_key]))

        combined_err = " | ".join(errors) if errors else "Không có engine Vision OCR khả dụng (cần GEMINI_API_KEY cho PDF/ảnh hoặc OPENAI_API_KEY cho ảnh)."
        return LLMCallResult(ok=False, error=combined_err)
