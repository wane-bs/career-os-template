#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Stage Transition Information Token Manager (RFC 7519 HS256 Compliant).
Provides cryptographically signed JWT tokens for pipeline stage transitions
(S0_INIT -> S1_TAILOR -> S2_AUDIT -> S3_COMPILE -> S4_COMPLETE).
Enforces zero third-party dependencies: strictly uses Python standard library
(hmac, hashlib, base64, json, uuid, time, secrets).
"""

import hmac
import time
import json
import uuid
import base64
import hashlib
import secrets
from typing import Dict, Any, Optional, Union

from .secret_vault import CompliantSecretVault


def _b64url_encode(data: bytes) -> str:
    """Encodes bytes into URL-safe base64 string without trailing '=' padding."""
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64url_decode(s: str) -> bytes:
    """Decodes a URL-safe unpadded base64 string back into bytes."""
    rem = len(s) % 4
    if rem > 0:
        s += "=" * (4 - rem)
    return base64.urlsafe_b64decode(s.encode("ascii"))


class StageTokenManager:
    """
    Issues and verifies HS256 Stage Transition Tokens according to RFC 7519.
    Anchored to 256-bit cryptographic keys managed by CompliantSecretVault.
    """

    DEFAULT_TTL_SEC = 1800  # 30 minutes

    def __init__(
        self,
        secret_key: Optional[str] = None,
        vault: Optional[CompliantSecretVault] = None,
    ):
        if secret_key:
            self.secret_key: str = secret_key
            self.vault = vault
        else:
            self.vault = vault or CompliantSecretVault()
            stored_key = self.vault.get_secret("STAGE_SIGNING_KEY")
            if stored_key:
                self.secret_key = stored_key
            else:
                generated_key = secrets.token_hex(32)  # 256-bit random hex key
                self.vault.set_secret("STAGE_SIGNING_KEY", generated_key)
                self.secret_key = generated_key

    def issue_token(
        self,
        run_id: str,
        stage: str,
        payload_bytes: Union[bytes, bytearray, str],
        ai_mode: str,
        prev_jti: Optional[str] = None,
        ttl_sec: int = DEFAULT_TTL_SEC,
    ) -> str:
        """
        Constructs and signs an RFC 7519 HS256 token anchoring pipeline stage transitions.
        """
        now = int(time.time())
        raw_bytes = payload_bytes.encode("utf-8") if isinstance(payload_bytes, str) else bytes(payload_bytes or b"")
        payload_sha = hashlib.sha256(raw_bytes).hexdigest()

        header: Dict[str, str] = {
            "alg": "HS256",
            "typ": "JWT",
        }

        claims: Dict[str, Any] = {
            "jti": str(uuid.uuid4()),
            "iat": now,
            "exp": now + ttl_sec,
            "run_id": run_id,
            "stage": stage,
            "payload_sha256": payload_sha,
            "ai_mode": ai_mode,
        }

        if prev_jti is not None:
            claims["prev_jti"] = prev_jti

        header_json = json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8")
        payload_json = json.dumps(claims, separators=(",", ":"), sort_keys=True).encode("utf-8")

        encoded_header = _b64url_encode(header_json)
        encoded_payload = _b64url_encode(payload_json)

        signing_input = f"{encoded_header}.{encoded_payload}".encode("ascii")
        sig = hmac.new(self.secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
        encoded_sig = _b64url_encode(sig)

        return f"{encoded_header}.{encoded_payload}.{encoded_sig}"

    def verify_token(
        self,
        token: str,
        expected_stage: str,
        payload_bytes: Optional[Union[bytes, bytearray, str]] = None,
    ) -> Dict[str, Any]:
        """
        Validates token integrity, cryptographic signature, stage match, expiration,
        and optional payload SHA-256 grounding.
        Raises ValueError if any invariant fails.
        """
        if not token or not isinstance(token, str):
            raise ValueError("Token must be a non-empty string.")

        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Invalid JWT structure: token must contain exactly 3 dot-separated segments.")

        encoded_header, encoded_payload, encoded_sig = parts

        # 1. Cryptographic HMAC verification
        signing_input = f"{encoded_header}.{encoded_payload}".encode("ascii")
        expected_sig = hmac.new(self.secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
        expected_sig_b64 = _b64url_encode(expected_sig)

        if not hmac.compare_digest(expected_sig_b64, encoded_sig):
            raise ValueError("Invalid token signature: HMAC verification failed.")

        # 2. Decode header
        try:
            header = json.loads(_b64url_decode(encoded_header).decode("utf-8"))
        except Exception as e:
            raise ValueError(f"Malformed JWT header: {e}")

        if header.get("alg") != "HS256":
            raise ValueError(f"Unsupported algorithm '{header.get('alg')}': expected 'HS256'.")

        # 3. Decode payload
        try:
            claims = json.loads(_b64url_decode(encoded_payload).decode("utf-8"))
        except Exception as e:
            raise ValueError(f"Malformed JWT payload claims: {e}")

        # 4. Expiration check
        exp = claims.get("exp", 0)
        now = time.time()
        if exp < now:
            raise ValueError(f"Token expired at {exp} (current time is {int(now)}).")

        # 5. Stage check
        actual_stage = claims.get("stage")
        if actual_stage != expected_stage:
            raise ValueError(f"Stage mismatch: expected stage '{expected_stage}', got '{actual_stage}'.")

        # 6. Payload SHA-256 tampering check
        if payload_bytes is not None:
            raw_bytes = payload_bytes.encode("utf-8") if isinstance(payload_bytes, str) else bytes(payload_bytes or b"")
            expected_sha = hashlib.sha256(raw_bytes).hexdigest()
            actual_sha = claims.get("payload_sha256")
            if actual_sha != expected_sha:
                raise ValueError(
                    f"Payload SHA-256 digest mismatch: expected '{expected_sha}', got '{actual_sha}' (tampered payload)."
                )

        return claims
