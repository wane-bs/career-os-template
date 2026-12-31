#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Compliant OS Secret Vault & PII Safeguard (CareerOS v2.0 - Zero-Leakage).
Manages sensitive credentials (GEMINI_API_KEY, OPENAI_API_KEY, STAGE_SIGNING_KEY)
directly inside the OS Credential Manager (keyring) with safe in-memory RAM fallback.
Never writes plaintext secrets to disk or .env files.
Provides Right-to-Erasure (wipe_all_secrets) and reversible PII masking for external LLM calls.
"""

import os
import re
from typing import Dict, List, Tuple, Any, Optional

try:
    import keyring
    import keyring.errors
except ImportError:
    keyring = None


class MaskedText(str):
    """String subclass that preserves the PII restoration mapping."""

    mapping: Dict[str, str]

    def __new__(cls, text: str, mapping: Optional[Dict[str, str]] = None):
        obj = super().__new__(cls, text)
        obj.mapping = dict(mapping or {})
        return obj


class CompliantSecretVault:
    """
    Zero-Trust Credential Vault interfacing with OS Keyring.
    Falls back to RAM (_ephemeral_store) in headless or unauthenticated environments.
    """

    SERVICE_NAME = "career-os-vault"
    KNOWN_KEYS = ["GEMINI_API_KEY", "OPENAI_API_KEY", "STITCH_API_KEY", "STAGE_SIGNING_KEY"]
    MAX_PII_CACHE_ENTRIES: int = 512

    _shared_ephemeral_store: Dict[str, str] = {}
    _shared_pii_vault: Dict[str, str] = {}
    _shared_reverse_pii_vault: Dict[str, str] = {}

    def __init__(self, service_name: Optional[str] = None, isolated: bool = False):
        self.service_name = service_name or self.SERVICE_NAME
        if isolated:
            self._ephemeral_store = {}
            self._pii_vault = {}
            self._reverse_pii_vault = {}
        else:
            self._ephemeral_store = self._shared_ephemeral_store
            self._pii_vault = self._shared_pii_vault
            self._reverse_pii_vault = self._shared_reverse_pii_vault
        self._use_ephemeral_only = False

        if keyring is None:
            self._use_ephemeral_only = True
        else:
            try:
                backend = keyring.get_keyring()
                b_name = backend.__class__.__name__.lower()
                if "fail" in b_name or "null" in b_name:
                    self._use_ephemeral_only = True
            except Exception:
                self._use_ephemeral_only = True

    def get_active_backend_name(self) -> str:
        """Returns the name of the active keyring backend or RAM fallback."""
        if self._use_ephemeral_only or keyring is None:
            return "RAM Ephemeral Store (Headless Fallback)"
        try:
            return keyring.get_keyring().__class__.__name__
        except Exception:
            return "RAM Ephemeral Store (Headless Fallback)"

    def set_secret(self, key_name: str, value: str) -> bool:
        """Stores a secret securely in the OS Keyring or RAM fallback."""
        if not key_name:
            return False

        if self._use_ephemeral_only:
            self._ephemeral_store[key_name] = value
            return True

        try:
            keyring.set_password(self.service_name, key_name, value)
            self._ephemeral_store.pop(key_name, None)
            return True
        except Exception:
            self._ephemeral_store[key_name] = value
            return True

    def get_secret(self, key_name: str) -> Optional[str]:
        """Retrieves a secret from RAM, OS Keyring, or environment fallback."""
        if key_name in self._ephemeral_store:
            return self._ephemeral_store[key_name]

        if not self._use_ephemeral_only and keyring is not None:
            try:
                val = keyring.get_password(self.service_name, key_name)
                if val is not None:
                    return val
            except Exception:
                pass

        # Environment variable fallback (read-only)
        return os.environ.get(key_name)

    def delete_secret(self, key_name: str) -> bool:
        """Deletes a secret from RAM, OS Keyring, and environment."""
        deleted = False
        if key_name in self._ephemeral_store:
            del self._ephemeral_store[key_name]
            deleted = True

        if key_name in os.environ:
            del os.environ[key_name]
            deleted = True

        if not self._use_ephemeral_only and keyring is not None:
            try:
                keyring.delete_password(self.service_name, key_name)
                deleted = True
            except Exception:
                pass

        return deleted

    def wipe_all_secrets(self) -> Dict[str, bool]:
        """
        Right to Erasure (GDPR / Zero-Retention):
        Wipes all known secrets, environment variables, and ephemeral storage.
        """
        status: Dict[str, bool] = {}
        target_keys = set(self.KNOWN_KEYS) | set(self._ephemeral_store.keys()) | {k for k in self.KNOWN_KEYS if k in os.environ}

        for k in target_keys:
            status[k] = self.delete_secret(k)

        self._ephemeral_store.clear()
        self._pii_vault.clear()
        self._reverse_pii_vault.clear()
        return status

    def _next_pii_index(self, prefix: str) -> int:
        """Returns the next monotonic placeholder index for the given prefix."""
        max_idx = 0
        for key in self._pii_vault:
            if key.startswith(prefix) and key.endswith("]"):
                suffix = key[len(prefix):-1]
                if suffix.isdigit():
                    max_idx = max(max_idx, int(suffix))
        return max_idx + 1

    def _store_pii_pair(self, placeholder: str, original: str) -> None:
        """Stores a reversible PII mapping while capping cache growth."""
        if placeholder not in self._pii_vault:
            while len(self._pii_vault) >= self.MAX_PII_CACHE_ENTRIES:
                oldest_placeholder = next(iter(self._pii_vault))
                oldest_original = self._pii_vault.pop(oldest_placeholder, None)
                if oldest_original is not None:
                    self._reverse_pii_vault.pop(oldest_original, None)
        self._pii_vault[placeholder] = original
        self._reverse_pii_vault[original] = placeholder

    def mask_pii_payload(
        self,
        text: str,
        custom_replacements: Optional[Dict[str, str]] = None,
    ) -> MaskedText:
        """
        Masks candidate PII (emails, phones, personal URLs, names)
        prior to sending prompts to external LLMs.
        Preserves an internal reversible mapping in the vault without cross-call collisions.
        """
        mapping: Dict[str, str] = {}
        masked = text

        # 1. Apply explicit custom replacements (e.g. candidate legal name)
        if custom_replacements:
            for original, placeholder in custom_replacements.items():
                if original and original in masked:
                    mapping[placeholder] = original
                    self._store_pii_pair(placeholder, original)
                    masked = masked.replace(original, placeholder)

        # 2. Email masking with collision prevention
        email_regex = re.compile(r'\b[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+\b')
        emails = email_regex.findall(masked)
        for em in sorted(set(emails), key=len, reverse=True):
            if em in self._reverse_pii_vault:
                placeholder = self._reverse_pii_vault[em]
            else:
                next_idx = self._next_pii_index("[MASKED_EMAIL_")
                placeholder = f"[MASKED_EMAIL_{next_idx}]"
                self._store_pii_pair(placeholder, em)

            mapping[placeholder] = em
            masked = masked.replace(em, placeholder)

        # 3. Phone masking with international support & false positive prevention
        phone_regex = re.compile(
            r'(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'
            r'|\(\+\d{1,3}\)[-.\s]?\d{2,4}[-.\s]?\d{3}[-.\s]?\d{3,4}'
            r'|\+\d{1,3}[-.\s]?\d{2,4}[-.\s]?\d{3}[-.\s]?\d{3,4}'
            r'|\b0[1-9]\d{8,9}\b'
        )
        phones = phone_regex.findall(masked)
        for ph in sorted(set(phones), key=len, reverse=True):
            if ph.strip():
                if ph in self._reverse_pii_vault:
                    placeholder = self._reverse_pii_vault[ph]
                else:
                    next_idx = self._next_pii_index("[MASKED_PHONE_")
                    placeholder = f"[MASKED_PHONE_{next_idx}]"
                    self._store_pii_pair(placeholder, ph)

                mapping[placeholder] = ph
                masked = masked.replace(ph, placeholder)

        return MaskedText(masked, mapping)

    def restore_pii_payload(
        self,
        text: str,
        mapping: Optional[Dict[str, str]] = None,
    ) -> str:
        """
        Reverses PII masking on LLM responses to recover production content.
        Uses supplied mapping or retrieves from the vault's internal registry.
        """
        active_map = mapping if mapping is not None else getattr(text, "mapping", self._pii_vault)
        restored = str(text)

        # Sort placeholders by length descending to prevent partial token collisions
        for placeholder, original in sorted(active_map.items(), key=lambda x: len(x[0]), reverse=True):
            restored = restored.replace(placeholder, original)

        return restored
