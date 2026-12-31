#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Security-First Local-First SQLite Engine for CareerOS (Architecture v2.2 - OOP).

Priority Order:
1. Security & Data Safety:
   - Zero secrets in SQLite (hard-block secret keys and token regexes).
   - Zero absolute machine paths in SQLite (relative POSIX paths + anti-traversal).
   - POSIX 0o700 directory / 0o600 database permissions (db, -wal, -shm).
   - 100% parameterized SQL + strict PRAGMA whitelists + sanitized FTS5 queries.
   - Append-only SHA-256 hash-chained audit_log protected by SQLite ABORT triggers.
   - Two-phase ACID transactions with filesystem rollback compensation.
   - Non-destructive multi-profile isolation (root metadata/ and cv/ are never wiped).
2. Device Memory & Performance Optimization:
   - Pure Python stdlib sqlite3 (0 MB third-party footprint).
   - WAL mode, 8 MB page cache ceiling, 32 MB OS-managed mmap, incremental vacuum.
   - Lazy DB creation on first write/initialize (zero disk touch on import).
   - Incremental (mtime_ns, sha256) SSOT indexing + FTS5 BM25 search + keyset pagination.
   - Zero-BLOB file registry (stores metadata & hashes only).
"""

import os
import re
import json
import uuid
import shutil
import sqlite3
import hashlib
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple, Union

from .config import (
    TemplateConfig,
    normalize_slug,
    parse_yaml_frontmatter,
    resolve_workspace_root,
)
from .sentinels import AbstractSentinel

try:
    from .ssot_normalizer import SSOTNormalizer
except ImportError:
    SSOTNormalizer = None  # type: ignore


def _utc_now_iso() -> str:
    """Returns canonical UTC ISO-8601 timestamp with microsecond precision."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def _sanitize_slug_value(raw: str) -> str:
    return normalize_slug(raw, default="entry", max_length=80)


# =============================================================================
# LAYER 1: DatabaseConfigManager
# =============================================================================

class DatabaseConfigManager:
    """Encapsulates centralized database parameters and OS file permission hardening."""

    ALLOWED_JOURNAL_MODES = {"WAL", "DELETE", "TRUNCATE", "MEMORY"}
    ALLOWED_SYNCHRONOUS_MODES = {"NORMAL", "FULL", "EXTRA"}

    DEFAULT_CONFIG: Dict[str, Any] = {
        "rel_db_path": ".state/career_os.db",
        "journal_mode": "WAL",
        "synchronous": "NORMAL",
        "cache_size_kb": 8000,
        "mmap_size_bytes": 33554432,
        "busy_timeout_ms": 5000,
        "fts_max_terms": 16,
        "default_page_limit": 25,
        "max_page_limit": 100,
    }

    def __init__(
        self,
        workspace_dir: Optional[Path] = None,
        config: Optional[TemplateConfig] = None,
        rel_db_path: Optional[str] = None,
    ):
        self.workspace_dir: Path = (workspace_dir or resolve_workspace_root()).resolve()
        self.template_config: TemplateConfig = config or TemplateConfig(
            self.workspace_dir / "template.config.json"
        )
        merged = dict(self.DEFAULT_CONFIG)
        merged.update(self.template_config.database_config)

        raw_rel = rel_db_path if rel_db_path is not None else str(merged["rel_db_path"])
        self.rel_db_path: str = self._validate_rel_db_path(raw_rel)
        self.db_path: Path = (self.workspace_dir / self.rel_db_path).resolve()

        j_mode = str(merged["journal_mode"]).upper()
        self.journal_mode: str = j_mode if j_mode in self.ALLOWED_JOURNAL_MODES else "WAL"

        s_mode = str(merged["synchronous"]).upper()
        self.synchronous: str = s_mode if s_mode in self.ALLOWED_SYNCHRONOUS_MODES else "NORMAL"

        self.cache_size_kb: int = max(512, min(65536, int(merged["cache_size_kb"])))
        self.mmap_size_bytes: int = max(0, min(268435456, int(merged["mmap_size_bytes"])))
        self.busy_timeout_ms: int = max(1000, min(60000, int(merged["busy_timeout_ms"])))
        self.fts_max_terms: int = max(1, min(64, int(merged["fts_max_terms"])))
        self.default_page_limit: int = max(1, min(100, int(merged["default_page_limit"])))
        self.max_page_limit: int = max(self.default_page_limit, min(500, int(merged["max_page_limit"])))

    def _validate_rel_db_path(self, raw_rel: str) -> str:
        if not raw_rel or "\x00" in raw_rel or ":" in raw_rel:
            raise ValueError(f"Security Guardrail: Invalid database relative path '{raw_rel}'.")
        norm = raw_rel.replace("\\", "/")
        if norm.startswith("/"):
            raise ValueError(f"Security Guardrail: Absolute database path forbidden '{raw_rel}'.")
        parts = Path(norm).parts
        if ".." in parts:
            raise ValueError(f"Security Guardrail: Database path traversal forbidden '{raw_rel}'.")
        resolved = (self.workspace_dir / norm).resolve()
        try:
            resolved.relative_to(self.workspace_dir)
        except ValueError as exc:
            raise ValueError(
                f"Security Guardrail: Database path '{raw_rel}' escapes workspace root."
            ) from exc
        return Path(norm).as_posix()

    def harden_permissions(self) -> None:
        """Applies strict POSIX permissions (0o700 dir, 0o600 db/wal/shm)."""
        if os.name != "posix":
            return
        try:
            if self.db_path.parent.exists():
                os.chmod(self.db_path.parent, 0o700)
        except OSError:
            pass
        for suffix in ("", "-wal", "-shm"):
            candidate = Path(f"{self.db_path}{suffix}")
            if candidate.exists():
                try:
                    os.chmod(candidate, 0o600)
                except OSError:
                    pass


# =============================================================================
# LAYER 2: SafeSQLiteAdapter
# =============================================================================

class SafeSQLiteAdapter:
    """Manages lazy, permission-hardened, memory-bounded SQLite connections."""

    FTS5_RESERVED = {"AND", "OR", "NOT", "NEAR"}

    def __init__(self, config_mgr: DatabaseConfigManager):
        self.config_mgr = config_mgr
        self._fts5_supported: Optional[bool] = None

    def is_initialized(self) -> bool:
        """Returns True only if the SQLite database file already exists on disk."""
        return self.config_mgr.db_path.is_file()

    def _apply_pragmas(self, conn: sqlite3.Connection, is_new: bool) -> None:
        if is_new:
            conn.execute("PRAGMA auto_vacuum = INCREMENTAL;")
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute(f"PRAGMA busy_timeout = {int(self.config_mgr.busy_timeout_ms)};")
        # Whitelisted identifiers only
        journal_mode = self.config_mgr.journal_mode
        if journal_mode not in DatabaseConfigManager.ALLOWED_JOURNAL_MODES:
            journal_mode = "WAL"
        synchronous = self.config_mgr.synchronous
        if synchronous not in DatabaseConfigManager.ALLOWED_SYNCHRONOUS_MODES:
            synchronous = "NORMAL"
        conn.execute(f"PRAGMA journal_mode = {journal_mode};")
        conn.execute(f"PRAGMA synchronous = {synchronous};")
        conn.execute(f"PRAGMA cache_size = -{int(self.config_mgr.cache_size_kb)};")
        conn.execute("PRAGMA temp_store = MEMORY;")
        conn.execute(f"PRAGMA mmap_size = {int(self.config_mgr.mmap_size_bytes)};")

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """Opens a short-lived SQLite connection with hardened PRAGMAs and guaranteed close."""
        db_path = self.config_mgr.db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        is_new = not db_path.exists()
        conn = sqlite3.connect(
            str(db_path),
            timeout=self.config_mgr.busy_timeout_ms / 1000.0,
            isolation_level=None,
        )
        conn.row_factory = sqlite3.Row
        try:
            self._apply_pragmas(conn, is_new=is_new)
            self.config_mgr.harden_permissions()
            yield conn
        finally:
            try:
                conn.close()
            finally:
                self.config_mgr.harden_permissions()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Executes statements inside an atomic BEGIN IMMEDIATE / COMMIT / ROLLBACK block."""
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE;")
            try:
                yield conn
                conn.execute("COMMIT;")
            except Exception:
                try:
                    conn.execute("ROLLBACK;")
                except sqlite3.Error:
                    pass
                raise

    def supports_fts5(self, conn: sqlite3.Connection) -> bool:
        """Detects whether the active SQLite build supports FTS5."""
        if self._fts5_supported is not None:
            return self._fts5_supported
        try:
            opts = [str(row[0]).upper() for row in conn.execute("PRAGMA compile_options;").fetchall()]
            if any("FTS5" in o for o in opts):
                self._fts5_supported = True
                return True
            row = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='ssot_chunks_fts';"
            ).fetchone()
            self._fts5_supported = row is not None
        except sqlite3.Error:
            self._fts5_supported = False
        return self._fts5_supported

    @classmethod
    def sanitize_fts5_query(cls, raw_query: str, max_terms: int = 16) -> str:
        """Converts arbitrary user input into a safe, quoted FTS5 MATCH expression."""
        if not raw_query:
            return ""
        tokens = re.findall(r"\w+", raw_query, flags=re.UNICODE)
        seen = set()
        terms: List[str] = []
        for tok in tokens:
            if len(tok) < 2:
                continue
            upper_tok = tok.upper()
            if upper_tok in cls.FTS5_RESERVED:
                continue
            key = tok.casefold()
            if key in seen:
                continue
            seen.add(key)
            safe_tok = tok.replace('"', "")
            terms.append(f'"{safe_tok}"')
            if len(terms) >= max_terms:
                break
        return " OR ".join(terms)


# =============================================================================
# LAYER 3: DatabaseGuardrailEvaluator
# =============================================================================

class DatabaseGuardrailEvaluator:
    """Enforces zero-secret storage, anti-path-traversal, slug hygiene, and FSM invariants."""

    SECRET_KEY_REGEX = re.compile(
        r"(?i)(api[_-]?key|secret|password|passwd|access[_-]?token|refresh[_-]?token|private[_-]?key|signing[_-]?key)"
    )
    FALLBACK_SECRET_PATTERNS = [
        r"(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{36}",
        r"AIza[0-9A-Za-z-_]{35}",
        r"sk-[a-zA-Z0-9]{20,}",
        r"AQ\.[A-Za-z0-9_-]{30,}",
    ]
    SLUG_REGEX = re.compile(r"^[a-z0-9][a-z0-9_-]{0,80}$")

    ACTIVE_STATUSES = {
        "draft",
        "tailored",
        "validated",
        "compiled",
        "applied",
        "interviewing",
        "offered",
    }
    ARCHIVED_STATUSES = {"rejected", "archived"}

    VALID_TRANSITIONS: Dict[str, set] = {
        "draft": {"tailored", "validated", "compiled", "applied", "archived", "rejected"},
        "tailored": {"draft", "validated", "compiled", "applied", "archived", "rejected"},
        "validated": {"tailored", "compiled", "applied", "archived", "rejected"},
        "compiled": {"tailored", "validated", "applied", "interviewing", "archived", "rejected"},
        "applied": {"interviewing", "offered", "rejected", "archived", "compiled"},
        "interviewing": {"offered", "rejected", "archived", "applied"},
        "offered": {"archived", "interviewing"},
        "rejected": {"draft", "archived"},
        "archived": {"draft"},
    }

    def __init__(self, workspace_dir: Path, config: Optional[TemplateConfig] = None):
        self.workspace_dir = workspace_dir.resolve()
        self.config = config or TemplateConfig(self.workspace_dir / "template.config.json")
        raw_patterns = self.config.secret_patterns or self.FALLBACK_SECRET_PATTERNS
        self._secret_regexes = [re.compile(p) for p in raw_patterns]

    def assert_no_secrets(self, context_label: str, key: str, value: Any) -> None:
        """Hard-blocks any secret key name or credential token pattern from entering SQLite."""
        if key and self.SECRET_KEY_REGEX.search(str(key)):
            raise ValueError(
                f"Security Guardrail [{context_label}]: Secret key '{key}' is forbidden in SQLite. "
                "Store credentials exclusively in CompliantSecretVault (OS Keyring)."
            )
        serialized = (
            value
            if isinstance(value, str)
            else json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
        )
        for rx in self._secret_regexes:
            if rx.search(serialized):
                raise ValueError(
                    f"Security Guardrail [{context_label}]: Credential token pattern detected for '{key}'. "
                    "Refusing to persist secret value in SQLite."
                )

    def normalize_rel_path(self, path: Union[str, Path]) -> str:
        """Validates and normalizes a workspace-relative POSIX path, blocking traversal & absolutes."""
        raw = str(path).strip()
        if not raw or "\x00" in raw:
            raise ValueError(f"Security Guardrail: Invalid empty or NUL path '{raw}'.")
        if raw == ".":
            return "."
        if ":" in raw:
            raise ValueError(f"Security Guardrail: Drive letter path forbidden '{raw}'.")
        norm = raw.replace("\\", "/")
        if norm.startswith("/"):
            raise ValueError(f"Security Guardrail: Absolute path forbidden in database '{raw}'.")
        path_obj = Path(norm)
        if ".." in path_obj.parts:
            raise ValueError(f"Security Guardrail: Path traversal forbidden '{raw}'.")
        resolved = (self.workspace_dir / path_obj).resolve()
        try:
            resolved.relative_to(self.workspace_dir)
        except ValueError as exc:
            raise ValueError(
                f"Security Guardrail: Path '{raw}' escapes workspace root boundary."
            ) from exc
        return path_obj.as_posix()

    def validate_slug(self, slug: str) -> str:
        """Enforces safe lowercase alphanumeric/hyphen/underscore slug syntax."""
        candidate = slug.strip()
        if not self.SLUG_REGEX.fullmatch(candidate):
            raise ValueError(
                f"Security Guardrail: Invalid slug '{slug}'. Expected pattern '^[a-z0-9][a-z0-9_-]{{0,80}}$'."
            )
        return candidate

    def validate_status_transition(self, old_status: str, new_status: str) -> str:
        """Validates application lifecycle FSM transition and returns target storage zone."""
        old_s = (old_status or "").strip().lower()
        new_s = (new_status or "").strip().lower()
        all_valid = self.ACTIVE_STATUSES | self.ARCHIVED_STATUSES
        if new_s not in all_valid:
            raise ValueError(
                f"Invalid target status '{new_status}'. Allowed: {sorted(all_valid)}."
            )
        if old_s not in self.VALID_TRANSITIONS:
            raise ValueError(f"Unknown current application status '{old_status}'.")
        if old_s != new_s and new_s not in self.VALID_TRANSITIONS[old_s]:
            raise ValueError(
                f"Illegal status transition '{old_s}' -> '{new_s}'. "
                f"Allowed from '{old_s}': {sorted(self.VALID_TRANSITIONS[old_s])}."
            )
        return "active" if new_s in self.ACTIVE_STATUSES else "archived"


# =============================================================================
# SCHEMA DDL (17 Relational Tables + 1 FTS5 Virtual Table + Append-Only Triggers)
# =============================================================================

CORE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS profiles (
    id              TEXT PRIMARY KEY,
    slug            TEXT NOT NULL UNIQUE,
    display_name    TEXT NOT NULL,
    target_track    TEXT NOT NULL DEFAULT '',
    canonical_email TEXT NOT NULL DEFAULT '',
    rel_root        TEXT NOT NULL,
    is_default      INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
    is_active       INTEGER NOT NULL DEFAULT 0 CHECK (is_active IN (0, 1)),
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id           TEXT PRIMARY KEY,
    profile_id   TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    actor_mode   TEXT NOT NULL DEFAULT 'CLI',
    started_at   TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'closed'))
);

CREATE TABLE IF NOT EXISTS ssot_collections (
    id           TEXT PRIMARY KEY,
    profile_id   TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    slug         TEXT NOT NULL,
    tier_rank    INTEGER NOT NULL,
    rel_dir_path TEXT NOT NULL,
    UNIQUE(profile_id, slug)
);

CREATE TABLE IF NOT EXISTS ssot_documents (
    id                    TEXT PRIMARY KEY,
    profile_id            TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    collection_id         TEXT NOT NULL REFERENCES ssot_collections(id) ON DELETE CASCADE,
    entity_key            TEXT NOT NULL,
    title                 TEXT NOT NULL,
    rel_path              TEXT NOT NULL,
    content_sha256        TEXT NOT NULL,
    mtime_ns              INTEGER NOT NULL,
    verified_numbers_json TEXT NOT NULL DEFAULT '[]',
    frontmatter_json      TEXT NOT NULL DEFAULT '{}',
    updated_at            TEXT NOT NULL,
    UNIQUE(profile_id, rel_path)
);

CREATE TABLE IF NOT EXISTS ssot_chunks (
    id                    TEXT PRIMARY KEY,
    document_id           TEXT NOT NULL REFERENCES ssot_documents(id) ON DELETE CASCADE,
    profile_id            TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    chunk_index           INTEGER NOT NULL,
    bullet_key            TEXT NOT NULL,
    content_text          TEXT NOT NULL,
    keywords_json         TEXT NOT NULL DEFAULT '[]',
    verified_numbers_json TEXT NOT NULL DEFAULT '[]',
    content_sha256        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS templates (
    id         TEXT PRIMARY KEY,
    slug       TEXT NOT NULL UNIQUE,
    name       TEXT NOT NULL,
    rel_path   TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS template_versions (
    id            TEXT PRIMARY KEY,
    template_id   TEXT NOT NULL REFERENCES templates(id) ON DELETE CASCADE,
    version_label TEXT NOT NULL,
    tex_sha256    TEXT NOT NULL,
    created_at    TEXT NOT NULL,
    UNIQUE(template_id, tex_sha256)
);

CREATE TABLE IF NOT EXISTS applications (
    id                  TEXT PRIMARY KEY,
    profile_id          TEXT NOT NULL REFERENCES profiles(id) ON DELETE RESTRICT,
    slug                TEXT NOT NULL,
    company             TEXT NOT NULL,
    role_title          TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'draft',
    storage_zone        TEXT NOT NULL DEFAULT 'active' CHECK (storage_zone IN ('active', 'archived')),
    rel_dir_path        TEXT NOT NULL,
    template_version_id TEXT REFERENCES template_versions(id) ON DELETE SET NULL,
    ats_keywords_json   TEXT NOT NULL DEFAULT '[]',
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL,
    UNIQUE(profile_id, slug)
);

CREATE TABLE IF NOT EXISTS files (
    id              TEXT PRIMARY KEY,
    profile_id      TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    application_id  TEXT REFERENCES applications(id) ON DELETE SET NULL,
    storage_purpose TEXT NOT NULL CHECK (storage_purpose IN ('ssot_doc', 'jd_raw', 'context_md', 'compiled_cv', 'tailored_payload', 'interview_notes', 'backup', 'template')),
    rel_path        TEXT NOT NULL,
    byte_size       INTEGER NOT NULL DEFAULT 0,
    sha256          TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    UNIQUE(profile_id, rel_path)
);

CREATE TABLE IF NOT EXISTS runs (
    id             TEXT PRIMARY KEY,
    profile_id     TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    application_id TEXT REFERENCES applications(id) ON DELETE SET NULL,
    ai_mode        TEXT NOT NULL,
    current_stage  TEXT NOT NULL DEFAULT 'S0',
    status         TEXT NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'completed', 'failed', 'aborted')),
    started_at     TEXT NOT NULL,
    finished_at    TEXT
);

CREATE TABLE IF NOT EXISTS run_steps (
    id              TEXT PRIMARY KEY,
    run_id          TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    step_order      INTEGER NOT NULL,
    stage           TEXT NOT NULL,
    tool_name       TEXT NOT NULL,
    mcp_server_name TEXT NOT NULL DEFAULT 'career-os',
    token_jti       TEXT NOT NULL,
    prev_jti        TEXT,
    payload_sha256  TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'completed' CHECK (status IN ('pending', 'completed', 'failed')),
    created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS citations (
    id                   TEXT PRIMARY KEY,
    run_step_id          TEXT NOT NULL REFERENCES run_steps(id) ON DELETE CASCADE,
    chunk_id             TEXT NOT NULL REFERENCES ssot_chunks(id) ON DELETE RESTRICT,
    output_bullet_id     TEXT NOT NULL,
    matched_numbers_json TEXT NOT NULL DEFAULT '[]',
    relevance_score      REAL NOT NULL DEFAULT 1.0,
    created_at           TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS approvals (
    id           TEXT PRIMARY KEY,
    run_step_id  TEXT REFERENCES run_steps(id) ON DELETE SET NULL,
    profile_id   TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    scope        TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    reason       TEXT NOT NULL DEFAULT '',
    requested_at TEXT NOT NULL,
    decided_at   TEXT
);

CREATE TABLE IF NOT EXISTS feature_models (
    feature_name      TEXT PRIMARY KEY,
    provider_name     TEXT NOT NULL,
    model_name        TEXT NOT NULL,
    temperature       REAL NOT NULL DEFAULT 0.2,
    max_output_tokens INTEGER NOT NULL DEFAULT 1024,
    updated_at        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS memories (
    id             TEXT PRIMARY KEY,
    profile_id     TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    application_id TEXT REFERENCES applications(id) ON DELETE SET NULL,
    memory_type    TEXT NOT NULL CHECK (memory_type IN ('star_note', 'preference', 'feedback', 'interview_qa')),
    title          TEXT NOT NULL,
    content_text   TEXT NOT NULL,
    tags_json      TEXT NOT NULL DEFAULT '[]',
    updated_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at   TEXT NOT NULL,
    actor        TEXT NOT NULL,
    action       TEXT NOT NULL,
    entity_type  TEXT NOT NULL,
    entity_id    TEXT NOT NULL,
    details_json TEXT NOT NULL DEFAULT '{}',
    prev_hash    TEXT NOT NULL,
    entry_hash   TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS app_settings (
    key        TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TRIGGER IF NOT EXISTS trg_audit_log_no_update
BEFORE UPDATE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'Security Guardrail: audit_log is immutable');
END;

CREATE TRIGGER IF NOT EXISTS trg_audit_log_no_delete
BEFORE DELETE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'Security Guardrail: audit_log is append-only');
END;

CREATE INDEX IF NOT EXISTS idx_ssot_docs_profile ON ssot_documents(profile_id, collection_id);
CREATE INDEX IF NOT EXISTS idx_ssot_chunks_doc ON ssot_chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_ssot_chunks_profile ON ssot_chunks(profile_id);
CREATE INDEX IF NOT EXISTS idx_apps_profile_zone_updated ON applications(profile_id, storage_zone, updated_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_files_profile_app ON files(profile_id, application_id);
CREATE INDEX IF NOT EXISTS idx_runs_profile_app ON runs(profile_id, application_id);
CREATE INDEX IF NOT EXISTS idx_run_steps_run ON run_steps(run_id, step_order);
CREATE INDEX IF NOT EXISTS idx_citations_step ON citations(run_step_id);
CREATE INDEX IF NOT EXISTS idx_approvals_profile_status ON approvals(profile_id, status);
CREATE INDEX IF NOT EXISTS idx_memories_profile_updated ON memories(profile_id, updated_at DESC);
"""

FTS5_SCHEMA_SQL = """
CREATE VIRTUAL TABLE IF NOT EXISTS ssot_chunks_fts USING fts5(
    chunk_id UNINDEXED,
    profile_id UNINDEXED,
    entity_key,
    content_text,
    keywords_text,
    tokenize='unicode61'
);
"""

RELATIONAL_TABLES: Tuple[str, ...] = (
    "profiles",
    "sessions",
    "ssot_collections",
    "ssot_documents",
    "ssot_chunks",
    "templates",
    "template_versions",
    "applications",
    "files",
    "runs",
    "run_steps",
    "citations",
    "approvals",
    "feature_models",
    "memories",
    "audit_log",
    "app_settings",
)


def _compute_audit_hash(
    prev_hash: str,
    created_at: str,
    actor: str,
    action: str,
    entity_type: str,
    entity_id: str,
    details_json: str,
) -> str:
    canonical = "|".join([prev_hash, created_at, actor, action, entity_type, entity_id, details_json])
    return _sha256_bytes(canonical.encode("utf-8"))


# =============================================================================
# LAYER 4: DatabaseIntegritySentinel (AbstractSentinel Subclass)
# =============================================================================

class DatabaseIntegritySentinel(AbstractSentinel):
    """Audits SQLite integrity, FK consistency, audit hash chain, zero-secrets, and relative paths."""

    def __init__(
        self,
        workspace_root: Path,
        config: Optional[TemplateConfig] = None,
        config_mgr: Optional[DatabaseConfigManager] = None,
    ):
        super().__init__(workspace_root, config=config)
        self.config_mgr = config_mgr or DatabaseConfigManager(self.workspace_root, config=self.config)
        self.adapter = SafeSQLiteAdapter(self.config_mgr)
        self.guardrail = DatabaseGuardrailEvaluator(self.workspace_root, config=self.config)

    def _verify_audit_chain(self, conn: sqlite3.Connection) -> None:
        expected_prev = "0" * 64
        rows = conn.execute(
            "SELECT id, created_at, actor, action, entity_type, entity_id, details_json, prev_hash, entry_hash "
            "FROM audit_log ORDER BY id ASC;"
        ).fetchall()
        for row in rows:
            if row["prev_hash"] != expected_prev:
                self.errors.append(
                    f"[AUDIT CHAIN BROKEN] Row id={row['id']} prev_hash mismatch."
                )
                return
            recomputed = _compute_audit_hash(
                prev_hash=row["prev_hash"],
                created_at=row["created_at"],
                actor=row["actor"],
                action=row["action"],
                entity_type=row["entity_type"],
                entity_id=row["entity_id"],
                details_json=row["details_json"],
            )
            if row["entry_hash"] != recomputed:
                self.errors.append(
                    f"[AUDIT TAMPER DETECTED] Row id={row['id']} entry_hash verification failed."
                )
                return
            expected_prev = row["entry_hash"]

    def _verify_paths(self, conn: sqlite3.Connection) -> None:
        checks = [
            ("profiles", "rel_root"),
            ("ssot_collections", "rel_dir_path"),
            ("ssot_documents", "rel_path"),
            ("templates", "rel_path"),
            ("applications", "rel_dir_path"),
            ("files", "rel_path"),
        ]
        for table_name, col_name in checks:
            rows = conn.execute(f"SELECT {col_name} FROM {table_name};").fetchall()
            for row in rows:
                try:
                    self.guardrail.normalize_rel_path(row[col_name])
                except ValueError as err:
                    self.errors.append(f"[PATH VIOLATION] {table_name}.{col_name}: {err}")

    def _verify_no_secrets(self, conn: sqlite3.Connection) -> None:
        for row in conn.execute("SELECT key, value_json FROM app_settings;").fetchall():
            try:
                self.guardrail.assert_no_secrets("app_settings", row["key"], row["value_json"])
            except ValueError as err:
                self.errors.append(str(err))

        for row in conn.execute(
            "SELECT feature_name, provider_name, model_name FROM feature_models;"
        ).fetchall():
            try:
                self.guardrail.assert_no_secrets(
                    "feature_models",
                    row["feature_name"],
                    f"{row['provider_name']}:{row['model_name']}",
                )
            except ValueError as err:
                self.errors.append(str(err))

        existing_tables = {
            str(r[0])
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
        }
        campaign_checks = [
            (
                "application_tracker_meta",
                "SELECT app_code, hr_contact_alias, next_action, offer_package_text, jd_keywords_json FROM application_tracker_meta;",
                ("hr_contact_alias", "next_action", "offer_package_text", "jd_keywords_json"),
            ),
            (
                "interview_rounds",
                "SELECT id, format_interviewer, notes FROM interview_rounds;",
                ("format_interviewer", "notes"),
            ),
            (
                "followup_logs",
                "SELECT id, summary_questions, key_learnings, next_step FROM followup_logs;",
                ("summary_questions", "key_learnings", "next_step"),
            ),
        ]
        for tbl_name, query_sql, cols in campaign_checks:
            if tbl_name not in existing_tables:
                continue
            for row in conn.execute(query_sql).fetchall():
                for col in cols:
                    try:
                        self.guardrail.assert_no_secrets(tbl_name, col, row[col])
                    except ValueError as err:
                        self.errors.append(str(err))

    def run_audit(self, json_mode: bool = False) -> bool:
        """Runs full SQLite security and integrity audit."""
        self.errors.clear()
        self.warnings.clear()

        if not self.adapter.is_initialized():
            if json_mode:
                print(json.dumps({
                    "status": "PASS",
                    "initialized": False,
                    "error_count": 0,
                    "errors": [],
                }, indent=2))
            else:
                print("[DB AUDIT] SQLite database is not initialized yet (clean uninitialized state).")
            return True

        try:
            with self.adapter.connect() as conn:
                qc = conn.execute("PRAGMA quick_check;").fetchone()
                if not qc or str(qc[0]).lower() != "ok":
                    self.errors.append(f"[SQLITE QUICK_CHECK] Failed: {qc[0] if qc else 'no result'}")

                fk_rows = conn.execute("PRAGMA foreign_key_check;").fetchall()
                if fk_rows:
                    self.errors.append(f"[FOREIGN KEY VIOLATION] Found {len(fk_rows)} broken FK reference(s).")

                existing_tables = {
                    str(r[0])
                    for r in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table';"
                    ).fetchall()
                }
                for req_table in RELATIONAL_TABLES:
                    if req_table not in existing_tables:
                        self.errors.append(f"[SCHEMA MISSING] Required table '{req_table}' not found.")

                if "audit_log" in existing_tables:
                    self._verify_audit_chain(conn)
                if not self.errors:
                    self._verify_paths(conn)
                    self._verify_no_secrets(conn)
        except Exception as exc:
            self.errors.append(f"[DB AUDIT EXCEPTION] {exc}")

        passed = len(self.errors) == 0
        if json_mode:
            print(json.dumps({
                "status": "PASS" if passed else "FAIL",
                "initialized": True,
                "error_count": len(self.errors),
                "errors": self.errors,
            }, indent=2, ensure_ascii=False))
        else:
            if passed:
                print("[DB AUDIT] PASSED: quick_check=ok, FK=0, audit_chain=valid, 0 secrets, 0 absolute paths.")
            else:
                print(f"[DB AUDIT] FAILED ({len(self.errors)} violations):")
                for err in self.errors:
                    print(f"  - {err}")
        return passed


# =============================================================================
# UNIFIED FACADE: CareerOSDatabase
# =============================================================================

class CareerOSDatabase:
    """
    Security-first Local-First SQLite Engine orchestrating:
    - Multi-Profile isolation & atomic switching.
    - Incremental hash-based SSOT indexing & FTS5 BM25 bullet search.
    - Atomic Two-Phase Application creation & lifecycle transitions (active <-> archived).
    - Cryptographic Run/Step provenance, grounded Citations, Approvals & Memories.
    - Immutable SHA-256 hash-chained audit_log & device storage telemetry.
    """

    def __init__(
        self,
        workspace_dir: Optional[Path] = None,
        config: Optional[TemplateConfig] = None,
        rel_db_path: Optional[str] = None,
    ):
        self.workspace_dir: Path = (workspace_dir or resolve_workspace_root()).resolve()
        self.config: TemplateConfig = config or TemplateConfig(
            self.workspace_dir / "template.config.json"
        )
        self.config_mgr = DatabaseConfigManager(
            workspace_dir=self.workspace_dir,
            config=self.config,
            rel_db_path=rel_db_path,
        )
        self.adapter = SafeSQLiteAdapter(self.config_mgr)
        self.guardrail = DatabaseGuardrailEvaluator(self.workspace_dir, config=self.config)

    def is_initialized(self) -> bool:
        return self.adapter.is_initialized()

    def _append_audit(
        self,
        conn: sqlite3.Connection,
        actor: str,
        action: str,
        entity_type: str,
        entity_id: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> str:
        details_dict = details or {}
        for k, v in details_dict.items():
            self.guardrail.assert_no_secrets("audit_log", str(k), v)
        details_json = json.dumps(details_dict, sort_keys=True, ensure_ascii=False)
        last_row = conn.execute(
            "SELECT entry_hash FROM audit_log ORDER BY id DESC LIMIT 1;"
        ).fetchone()
        prev_hash = str(last_row["entry_hash"]) if last_row else "0" * 64
        created_at = _utc_now_iso()
        entry_hash = _compute_audit_hash(
            prev_hash=prev_hash,
            created_at=created_at,
            actor=actor,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details_json=details_json,
        )
        conn.execute(
            "INSERT INTO audit_log (created_at, actor, action, entity_type, entity_id, details_json, prev_hash, entry_hash) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?);",
            (created_at, actor, action, entity_type, entity_id, details_json, prev_hash, entry_hash),
        )
        return entry_hash

    def initialize(self) -> None:
        """Idempotently creates full schema, seeds default profile, models, and settings."""
        with self.adapter.connect() as conn:
            conn.executescript(CORE_SCHEMA_SQL)
            # Re-apply hardened PRAGMAs after executescript
            self.adapter._apply_pragmas(conn, is_new=False)
            if self.adapter.supports_fts5(conn):
                conn.execute(FTS5_SCHEMA_SQL)

        with self.adapter.transaction() as conn:
            now = _utc_now_iso()
            existing_default = conn.execute(
                "SELECT id FROM profiles WHERE slug = ?;", ("default",)
            ).fetchone()
            if existing_default is None:
                default_id = str(uuid.uuid4())
                conn.execute(
                    "INSERT INTO profiles (id, slug, display_name, target_track, canonical_email, rel_root, is_default, is_active, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, 1, 1, ?, ?);",
                    (default_id, "default", "Default Career Profile", "", "", ".", now, now),
                )
                conn.execute(
                    "INSERT OR REPLACE INTO app_settings (key, value_json, updated_at) VALUES (?, ?, ?);",
                    ("active_profile_id", json.dumps(default_id), now),
                )
                self._append_audit(
                    conn,
                    actor="system",
                    action="INIT_DATABASE",
                    entity_type="profile",
                    entity_id=default_id,
                    details={"schema_tables": len(RELATIONAL_TABLES)},
                )
            else:
                default_id = str(existing_default["id"])
                if conn.execute(
                    "SELECT 1 FROM app_settings WHERE key = 'active_profile_id';"
                ).fetchone() is None:
                    conn.execute(
                        "INSERT INTO app_settings (key, value_json, updated_at) VALUES (?, ?, ?);",
                        ("active_profile_id", json.dumps(default_id), now),
                    )

            primary_model = "gemini-2.5-flash"
            try:
                from .llm_client import LLMConfigManager
                primary_model = LLMConfigManager(self.workspace_dir).get_primary_gemini_model()
            except Exception:
                pass
            default_models = [
                ("ssot_autofill", "google", primary_model, 0.1, 1024),
                ("cv_tailor", "google", primary_model, 0.2, 2048),
                ("interview_drill", "google", primary_model, 0.6, 1024),
            ]
            for feat, prov, mod, temp, max_tok in default_models:
                conn.execute(
                    "INSERT OR IGNORE INTO feature_models (feature_name, provider_name, model_name, temperature, max_output_tokens, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?);",
                    (feat, prov, mod, temp, max_tok, now),
                )

    def _get_profile_row(self, conn: sqlite3.Connection, profile_id: Optional[str] = None) -> sqlite3.Row:
        if profile_id:
            row = conn.execute(
                "SELECT * FROM profiles WHERE id = ? OR slug = ?;", (profile_id, profile_id)
            ).fetchone()
            if not row:
                raise ValueError(f"Profile '{profile_id}' not found.")
            return row
        row = conn.execute("SELECT * FROM profiles WHERE is_active = 1 LIMIT 1;").fetchone()
        if not row:
            row = conn.execute("SELECT * FROM profiles WHERE is_default = 1 LIMIT 1;").fetchone()
        if not row:
            raise RuntimeError("No active or default profile found. Call initialize() first.")
        return row

    def resolve_profile_root(self, profile_row: Union[Dict[str, Any], sqlite3.Row]) -> Path:
        rel_root = str(profile_row["rel_root"])
        safe_rel = self.guardrail.normalize_rel_path(rel_root)
        if safe_rel == ".":
            return self.workspace_dir
        return (self.workspace_dir / safe_rel).resolve()

    # -------------------------------------------------------------------------
    # MULTI-PROFILE MANAGEMENT
    # -------------------------------------------------------------------------

    def list_profiles(self) -> List[Dict[str, Any]]:
        with self.adapter.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM profiles ORDER BY is_default DESC, created_at ASC;"
            ).fetchall()
            return [dict(r) for r in rows]

    def get_active_profile(self) -> Dict[str, Any]:
        with self.adapter.connect() as conn:
            return dict(self._get_profile_row(conn))

    def create_profile(
        self,
        slug: str,
        display_name: str,
        target_track: str = "",
        canonical_email: str = "",
        activate: bool = False,
        actor: str = "user",
    ) -> Dict[str, Any]:
        """Creates an isolated profile under profiles/<slug>/ without touching root metadata/."""
        safe_slug = self.guardrail.validate_slug(slug)
        if safe_slug == "default":
            raise ValueError("Slug 'default' is reserved for the root workspace profile.")
        self.guardrail.assert_no_secrets("create_profile", "display_name", display_name)
        self.guardrail.assert_no_secrets("create_profile", "target_track", target_track)
        self.guardrail.assert_no_secrets("create_profile", "canonical_email", canonical_email)

        rel_root = self.guardrail.normalize_rel_path(f"profiles/{safe_slug}")
        profile_root = (self.workspace_dir / rel_root).resolve()
        if profile_root.exists():
            raise FileExistsError(f"Profile directory already exists: {rel_root}")

        created_dir = False
        try:
            # Scaffold isolated profile directories from root templates only
            for sub in (
                "metadata/core",
                "metadata/portfolio/experiences",
                "metadata/portfolio/projects",
                "metadata/portfolio/credentials",
                "metadata/career_roadmap",
                "metadata/applications/active",
                "metadata/applications/archived",
                "cv",
                "dist/aux",
                "dist/pdf",
            ):
                (profile_root / sub).mkdir(parents=True, exist_ok=True)
            created_dir = True

            overrides: Dict[str, str] = {}
            if display_name.strip():
                overrides["[CANDIDATE_NAME]"] = display_name.strip()
            if target_track.strip():
                overrides["[TARGET_ROLE]"] = target_track.strip()
            if canonical_email.strip():
                overrides["[CONTACT_EMAIL]"] = canonical_email.strip()

            for src_zone in ("metadata", "cv"):
                src_base = self.workspace_dir / src_zone
                if not src_base.exists():
                    continue
                for src_file in sorted(src_base.rglob("*")):
                    if not src_file.is_file() or ".template." not in src_file.name:
                        continue
                    rel_from_ws = src_file.relative_to(self.workspace_dir)
                    dst_name = src_file.name.replace(".template", "")
                    dst_file = profile_root / rel_from_ws.parent / dst_name
                    dst_file.parent.mkdir(parents=True, exist_ok=True)
                    text = src_file.read_text(encoding="utf-8")
                    if overrides:
                        for token, val in overrides.items():
                            text = text.replace(token, val)
                    dst_file.write_text(text, encoding="utf-8")

            profile_id = str(uuid.uuid4())
            now = _utc_now_iso()
            with self.adapter.transaction() as conn:
                if activate:
                    conn.execute("UPDATE profiles SET is_active = 0;")
                conn.execute(
                    "INSERT INTO profiles (id, slug, display_name, target_track, canonical_email, rel_root, is_default, is_active, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, ?);",
                    (
                        profile_id,
                        safe_slug,
                        display_name.strip(),
                        target_track.strip(),
                        canonical_email.strip(),
                        rel_root,
                        1 if activate else 0,
                        now,
                        now,
                    ),
                )
                if activate:
                    conn.execute(
                        "INSERT OR REPLACE INTO app_settings (key, value_json, updated_at) VALUES (?, ?, ?);",
                        ("active_profile_id", json.dumps(profile_id), now),
                    )
                self._append_audit(
                    conn,
                    actor=actor,
                    action="CREATE_PROFILE",
                    entity_type="profile",
                    entity_id=profile_id,
                    details={"slug": safe_slug, "rel_root": rel_root, "activated": bool(activate)},
                )
                row = conn.execute("SELECT * FROM profiles WHERE id = ?;", (profile_id,)).fetchone()
                return dict(row)
        except Exception:
            if created_dir and profile_root.exists():
                shutil.rmtree(profile_root, ignore_errors=True)
            raise

    def switch_profile(self, slug_or_id: str, actor: str = "user") -> Dict[str, Any]:
        """Atomically switches the active profile in O(1) SQL time without copying files."""
        now = _utc_now_iso()
        with self.adapter.transaction() as conn:
            target = conn.execute(
                "SELECT * FROM profiles WHERE id = ? OR slug = ?;", (slug_or_id, slug_or_id)
            ).fetchone()
            if not target:
                raise ValueError(f"Profile '{slug_or_id}' not found.")
            target_id = str(target["id"])
            conn.execute(
                "UPDATE profiles SET is_active = CASE WHEN id = ? THEN 1 ELSE 0 END, updated_at = ?;",
                (target_id, now),
            )
            conn.execute(
                "INSERT OR REPLACE INTO app_settings (key, value_json, updated_at) VALUES (?, ?, ?);",
                ("active_profile_id", json.dumps(target_id), now),
            )
            self._append_audit(
                conn,
                actor=actor,
                action="SWITCH_PROFILE",
                entity_type="profile",
                entity_id=target_id,
                details={"slug": str(target["slug"])},
            )
            updated = conn.execute("SELECT * FROM profiles WHERE id = ?;", (target_id,)).fetchone()
            return dict(updated)

    # -------------------------------------------------------------------------
    # INCREMENTAL SSOT INDEXING & FTS5 BM25 SEARCH
    # -------------------------------------------------------------------------

    @staticmethod
    def _parse_frontmatter_and_body(content: str) -> Tuple[Dict[str, Any], str]:
        raw_meta, body = parse_yaml_frontmatter(content)
        if not raw_meta:
            return {}, body
        meta: Dict[str, Any] = {}
        for k, v in raw_meta.items():
            key = str(k).strip()
            if key == "bullet_pool":
                continue
            if key == "verified_numbers":
                if isinstance(v, list):
                    meta[key] = [str(x) for x in v if x is not None]
                elif v is not None and str(v).strip():
                    meta[key] = [str(v).strip()]
                else:
                    meta[key] = []
            elif key in ("tech_stack", "technologies", "keywords"):
                if isinstance(v, list):
                    meta[key] = [str(x) for x in v if x is not None]
                elif isinstance(v, str):
                    meta[key] = [x.strip() for x in v.strip("[]\"'").split(",") if x.strip()]
                elif v is not None:
                    meta[key] = [str(v)]
                else:
                    meta[key] = []
            elif isinstance(v, (dict, list)):
                meta[key] = v
            elif v is None:
                meta[key] = ""
            else:
                meta[key] = str(v)
        return meta, body

    @staticmethod
    def _extract_chunks_from_doc(
        entity_key: str,
        meta: Dict[str, Any],
        body: str,
    ) -> List[Dict[str, Any]]:
        chunks: List[Dict[str, Any]] = []
        raw_nums = list(meta.get("verified_numbers") or [])
        base_kws: List[str] = []
        for field in ("company", "role", "name", "tech_stack", "technologies", "keywords"):
            val = meta.get(field)
            if isinstance(val, list):
                base_kws.extend(str(x) for x in val)
            elif val:
                base_kws.append(str(val))

        bullet_lines: List[str] = []
        for line in body.splitlines():
            trimmed = line.strip()
            if trimmed.startswith(("- ", "* ", "• ")):
                bullet_text = trimmed[2:].strip()
                if len(bullet_text) >= 12:
                    bullet_lines.append(bullet_text)

        if not bullet_lines:
            cleaned = re.sub(r"\s+", " ", body).strip()
            if cleaned:
                bullet_lines.append(cleaned[:500])

        for idx, b_text in enumerate(bullet_lines, start=1):
            found_nums = sorted(set(re.findall(r"\b\d+(?:[.,]\d+)?(?:%|\+|x)?\b", b_text)))
            combined_nums = sorted(set([str(n) for n in raw_nums] + found_nums))
            chunks.append({
                "chunk_index": idx,
                "bullet_key": f"b{idx}",
                "content_text": b_text,
                "keywords": base_kws,
                "verified_numbers": combined_nums,
                "content_sha256": _sha256_bytes(b_text.encode("utf-8")),
            })
        return chunks

    def sync_ssot_index(self, profile_id: Optional[str] = None) -> Dict[str, int]:
        """Incrementally indexes SSOT markdown files and LaTeX templates using (mtime_ns, sha256)."""
        stats = {
            "indexed_docs": 0,
            "skipped_unchanged": 0,
            "pruned_docs": 0,
            "indexed_chunks": 0,
            "indexed_templates": 0,
        }
        collection_defs = [
            ("core", 1, "metadata/core"),
            ("career_roadmap", 2, "metadata/career_roadmap"),
            ("experiences", 3, "metadata/portfolio/experiences"),
            ("projects", 4, "metadata/portfolio/projects"),
            ("credentials", 5, "metadata/portfolio/credentials"),
        ]
        now = _utc_now_iso()

        with self.adapter.transaction() as conn:
            profile_row = self._get_profile_row(conn, profile_id=profile_id)
            p_id = str(profile_row["id"])
            profile_root = self.resolve_profile_root(profile_row)
            has_fts = self.adapter.supports_fts5(conn)

            seen_rel_paths: set = set()

            for c_slug, tier_rank, sub_rel in collection_defs:
                col_dir = profile_root / sub_rel
                if not col_dir.exists():
                    continue
                ws_rel_dir = self.guardrail.normalize_rel_path(col_dir.relative_to(self.workspace_dir))
                col_row = conn.execute(
                    "SELECT id FROM ssot_collections WHERE profile_id = ? AND slug = ?;",
                    (p_id, c_slug),
                ).fetchone()
                if col_row:
                    col_id = str(col_row["id"])
                else:
                    col_id = str(uuid.uuid4())
                    conn.execute(
                        "INSERT INTO ssot_collections (id, profile_id, slug, tier_rank, rel_dir_path) VALUES (?, ?, ?, ?, ?);",
                        (col_id, p_id, c_slug, tier_rank, ws_rel_dir),
                    )

                for md_file in sorted(col_dir.glob("*.md")):
                    if md_file.name == "AGENTS.md" or not md_file.is_file():
                        continue
                    ws_rel_path = self.guardrail.normalize_rel_path(md_file.relative_to(self.workspace_dir))
                    seen_rel_paths.add(ws_rel_path)

                    st = md_file.stat()
                    mtime_ns = int(getattr(st, "st_mtime_ns", int(st.st_mtime * 1e9)))
                    existing_doc = conn.execute(
                        "SELECT id, mtime_ns, content_sha256 FROM ssot_documents WHERE profile_id = ? AND rel_path = ?;",
                        (p_id, ws_rel_path),
                    ).fetchone()
                    if existing_doc and int(existing_doc["mtime_ns"]) == mtime_ns:
                        stats["skipped_unchanged"] += 1
                        continue

                    raw_bytes = md_file.read_bytes()
                    digest = _sha256_bytes(raw_bytes)
                    if existing_doc and str(existing_doc["content_sha256"]) == digest:
                        conn.execute(
                            "UPDATE ssot_documents SET mtime_ns = ?, updated_at = ? WHERE id = ?;",
                            (mtime_ns, now, str(existing_doc["id"])),
                        )
                        stats["skipped_unchanged"] += 1
                        continue

                    text = raw_bytes.decode("utf-8", errors="replace")
                    meta, body = self._parse_frontmatter_and_body(text)
                    entity_key = str(meta.get("id") or md_file.stem)
                    title = str(meta.get("name") or meta.get("company") or meta.get("title") or md_file.stem)
                    verified_nums = meta.get("verified_numbers") or []

                    if existing_doc:
                        doc_id = str(existing_doc["id"])
                        conn.execute(
                            "UPDATE ssot_documents SET collection_id=?, entity_key=?, title=?, content_sha256=?, "
                            "mtime_ns=?, verified_numbers_json=?, frontmatter_json=?, updated_at=? WHERE id=?;",
                            (
                                col_id,
                                entity_key,
                                title,
                                digest,
                                mtime_ns,
                                json.dumps(verified_nums, ensure_ascii=False, default=str),
                                json.dumps(meta, ensure_ascii=False, default=str),
                                now,
                                doc_id,
                            ),
                        )
                        if has_fts:
                            conn.execute(
                                "DELETE FROM ssot_chunks_fts WHERE chunk_id IN (SELECT id FROM ssot_chunks WHERE document_id = ?);",
                                (doc_id,),
                            )
                        conn.execute("DELETE FROM ssot_chunks WHERE document_id = ?;", (doc_id,))
                    else:
                        doc_id = str(uuid.uuid4())
                        conn.execute(
                            "INSERT INTO ssot_documents (id, profile_id, collection_id, entity_key, title, rel_path, content_sha256, mtime_ns, verified_numbers_json, frontmatter_json, updated_at) "
                            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                            (
                                doc_id,
                                p_id,
                                col_id,
                                entity_key,
                                title,
                                ws_rel_path,
                                digest,
                                mtime_ns,
                                json.dumps(verified_nums, ensure_ascii=False, default=str),
                                json.dumps(meta, ensure_ascii=False, default=str),
                                now,
                            ),
                        )

                    chunks = self._extract_chunks_from_doc(entity_key, meta, body)
                    for ch in chunks:
                        chunk_id = str(uuid.uuid4())
                        kw_text = " ".join(ch["keywords"])
                        conn.execute(
                            "INSERT INTO ssot_chunks (id, document_id, profile_id, chunk_index, bullet_key, content_text, keywords_json, verified_numbers_json, content_sha256) "
                            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);",
                            (
                                chunk_id,
                                doc_id,
                                p_id,
                                ch["chunk_index"],
                                ch["bullet_key"],
                                ch["content_text"],
                                json.dumps(ch["keywords"], ensure_ascii=False),
                                json.dumps(ch["verified_numbers"], ensure_ascii=False),
                                ch["content_sha256"],
                            ),
                        )
                        if has_fts:
                            conn.execute(
                                "INSERT INTO ssot_chunks_fts (chunk_id, profile_id, entity_key, content_text, keywords_text) "
                                "VALUES (?, ?, ?, ?, ?);",
                                (chunk_id, p_id, entity_key, ch["content_text"], kw_text),
                            )
                        stats["indexed_chunks"] += 1

                    conn.execute(
                        "INSERT INTO files (id, profile_id, application_id, storage_purpose, rel_path, byte_size, sha256, updated_at) "
                        "VALUES (?, ?, NULL, 'ssot_doc', ?, ?, ?, ?) "
                        "ON CONFLICT(profile_id, rel_path) DO UPDATE SET byte_size=excluded.byte_size, sha256=excluded.sha256, updated_at=excluded.updated_at;",
                        (str(uuid.uuid4()), p_id, ws_rel_path, len(raw_bytes), digest, now),
                    )
                    stats["indexed_docs"] += 1

            # Prune deleted SSOT docs
            existing_all = conn.execute(
                "SELECT id, rel_path FROM ssot_documents WHERE profile_id = ?;", (p_id,)
            ).fetchall()
            for row in existing_all:
                if str(row["rel_path"]) not in seen_rel_paths:
                    doc_id = str(row["id"])
                    if has_fts:
                        conn.execute(
                            "DELETE FROM ssot_chunks_fts WHERE chunk_id IN (SELECT id FROM ssot_chunks WHERE document_id = ?);",
                            (doc_id,),
                        )
                    conn.execute("DELETE FROM ssot_documents WHERE id = ?;", (doc_id,))
                    stats["pruned_docs"] += 1

            # Index LaTeX templates and versions
            cv_dir = profile_root / "cv"
            if cv_dir.exists():
                for tex_file in sorted(cv_dir.glob("*.tex")):
                    ws_rel_tex = self.guardrail.normalize_rel_path(tex_file.relative_to(self.workspace_dir))
                    tex_bytes = tex_file.read_bytes()
                    tex_sha = _sha256_bytes(tex_bytes)
                    t_slug = _sanitize_slug_value(tex_file.stem)
                    t_row = conn.execute("SELECT id FROM templates WHERE slug = ?;", (t_slug,)).fetchone()
                    if t_row:
                        t_id = str(t_row["id"])
                    else:
                        t_id = str(uuid.uuid4())
                        conn.execute(
                            "INSERT INTO templates (id, slug, name, rel_path, created_at) VALUES (?, ?, ?, ?, ?);",
                            (t_id, t_slug, tex_file.name, ws_rel_tex, now),
                        )
                    conn.execute(
                        "INSERT OR IGNORE INTO template_versions (id, template_id, version_label, tex_sha256, created_at) "
                        "VALUES (?, ?, ?, ?, ?);",
                        (str(uuid.uuid4()), t_id, f"sha-{tex_sha[:8]}", tex_sha, now),
                    )
                    conn.execute(
                        "INSERT INTO files (id, profile_id, application_id, storage_purpose, rel_path, byte_size, sha256, updated_at) "
                        "VALUES (?, ?, NULL, 'template', ?, ?, ?, ?) "
                        "ON CONFLICT(profile_id, rel_path) DO UPDATE SET byte_size=excluded.byte_size, sha256=excluded.sha256, updated_at=excluded.updated_at;",
                        (str(uuid.uuid4()), p_id, ws_rel_tex, len(tex_bytes), tex_sha, now),
                    )
                    stats["indexed_templates"] += 1

            self._append_audit(
                conn,
                actor="system",
                action="SYNC_SSOT_INDEX",
                entity_type="profile",
                entity_id=p_id,
                details=stats,
            )
        return stats

    def query_ssot_chunks(
        self,
        query_text: str,
        profile_id: Optional[str] = None,
        collection_slug: Optional[str] = None,
        limit: int = 15,
    ) -> List[Dict[str, Any]]:
        """Searches grounded SSOT chunks via FTS5 BM25 (with safe LIKE fallback)."""
        bounded_limit = max(1, min(self.config_mgr.max_page_limit, int(limit)))
        with self.adapter.connect() as conn:
            profile_row = self._get_profile_row(conn, profile_id=profile_id)
            p_id = str(profile_row["id"])

            if self.adapter.supports_fts5(conn):
                fts_expr = self.adapter.sanitize_fts5_query(
                    query_text, max_terms=self.config_mgr.fts_max_terms
                )
                if not fts_expr:
                    return []
                sql = (
                    "SELECT c.id AS chunk_id, c.document_id, d.entity_key, d.title, d.rel_path, "
                    "col.slug AS collection_slug, c.bullet_key, c.content_text, "
                    "c.keywords_json, c.verified_numbers_json, bm25(ssot_chunks_fts) AS rank_score "
                    "FROM ssot_chunks_fts "
                    "JOIN ssot_chunks c ON c.id = ssot_chunks_fts.chunk_id "
                    "JOIN ssot_documents d ON d.id = c.document_id "
                    "JOIN ssot_collections col ON col.id = d.collection_id "
                    "WHERE ssot_chunks_fts MATCH ? AND c.profile_id = ?"
                )
                params: List[Any] = [fts_expr, p_id]
                if collection_slug:
                    sql += " AND col.slug = ?"
                    params.append(collection_slug)
                sql += " ORDER BY rank_score ASC LIMIT ?;"
                params.append(bounded_limit)
                rows = conn.execute(sql, params).fetchall()
            else:
                tokens = [t.lower() for t in re.findall(r"\w+", query_text) if len(t) >= 2]
                if not tokens:
                    return []
                like_clauses = " OR ".join("LOWER(c.content_text) LIKE ?" for _ in tokens[:8])
                sql = (
                    "SELECT c.id AS chunk_id, c.document_id, d.entity_key, d.title, d.rel_path, "
                    "col.slug AS collection_slug, c.bullet_key, c.content_text, "
                    "c.keywords_json, c.verified_numbers_json, 0.0 AS rank_score "
                    "FROM ssot_chunks c "
                    "JOIN ssot_documents d ON d.id = c.document_id "
                    "JOIN ssot_collections col ON col.id = d.collection_id "
                    f"WHERE c.profile_id = ? AND ({like_clauses})"
                )
                params = [p_id] + [f"%{tok}%" for tok in tokens[:8]]
                if collection_slug:
                    sql += " AND col.slug = ?"
                    params.append(collection_slug)
                sql += " LIMIT ?;"
                params.append(bounded_limit)
                rows = conn.execute(sql, params).fetchall()

            results: List[Dict[str, Any]] = []
            for r in rows:
                results.append({
                    "chunk_id": str(r["chunk_id"]),
                    "document_id": str(r["document_id"]),
                    "entity_key": str(r["entity_key"]),
                    "title": str(r["title"]),
                    "rel_path": str(r["rel_path"]),
                    "collection_slug": str(r["collection_slug"]),
                    "bullet_key": str(r["bullet_key"]),
                    "content_text": str(r["content_text"]),
                    "keywords": json.loads(r["keywords_json"]),
                    "verified_numbers": json.loads(r["verified_numbers_json"]),
                    "rank_score": float(r["rank_score"]),
                })
            return results

    # -------------------------------------------------------------------------
    # APPLICATION LIFECYCLE (ACID + FILESYSTEM ROLLBACK + HOOK SYNC)
    # -------------------------------------------------------------------------

    def _sync_hooks_filter_file(self, conn: sqlite3.Connection, profile_row: sqlite3.Row) -> None:
        """Atomically regenerates .agents/hooks/applications_filter.json for the default profile."""
        if not int(profile_row["is_default"]):
            return
        hook_path = self.workspace_dir / ".agents" / "hooks" / "applications_filter.json"
        if not hook_path.parent.exists():
            return
        p_id = str(profile_row["id"])
        rows = conn.execute(
            "SELECT * FROM applications WHERE profile_id = ? ORDER BY updated_at DESC, slug ASC;",
            (p_id,),
        ).fetchall()

        active_list: List[Dict[str, Any]] = []
        completed_list: List[str] = []
        rejected_list: List[str] = []
        archived_list: List[str] = []
        for r in rows:
            zone = str(r["storage_zone"])
            status = str(r["status"])
            rel_dir = str(r["rel_dir_path"])
            if zone == "active":
                active_list.append({
                    "id": str(r["slug"]),
                    "company": str(r["company"]),
                    "role": str(r["role_title"]),
                    "status": status,
                    "path": rel_dir,
                    "cv_tex": "cv/Harvard_Master_Resume.tex",
                    "skip_agent_react": False,
                    "stage": f"Status: {status}",
                })
            elif status == "rejected":
                rejected_list.append(rel_dir)
            else:
                archived_list.append(rel_dir)

        payload = {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "version": "2.2.0",
            "candidate": "[CANDIDATE_NAME]",
            "summary": {
                "total_applications": len(rows),
                "active_count": len(active_list),
                "completed_count": len(completed_list),
                "rejected_count": len(rejected_list),
                "archived_count": len(archived_list),
            },
            "filter_policy": {
                "default_action": "bypass_inactive",
                "rule": "Agents MUST automatically bypass completed, rejected, and archived folders unless explicitly targeting an exact path or requested by the user.",
                "active_only_flag": "--active-only",
            },
            "compilation_targets": {
                "master_cv": "cv/Harvard_Master_Resume.tex",
                "active_cvs": ["cv/Harvard_Master_Resume.tex"],
                "all_active_targets": ["cv/Harvard_Master_Resume.tex"],
            },
            "active_whitelist": active_list,
            "auto_skip_completed": completed_list,
            "auto_skip_rejected": rejected_list,
            "auto_skip_archived": archived_list,
        }

        fd, tmp_name = tempfile.mkstemp(prefix=".apps_filter_", suffix=".tmp", dir=str(hook_path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2, ensure_ascii=False)
                fh.write("\n")
            os.replace(tmp_name, hook_path)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    def sync_filesystem_applications(self, profile_id: Optional[str] = None) -> int:
        """Idempotently imports existing active/ and archived/ application folders into SQLite."""
        imported = 0
        now = _utc_now_iso()
        with self.adapter.transaction() as conn:
            profile_row = self._get_profile_row(conn, profile_id=profile_id)
            p_id = str(profile_row["id"])
            profile_root = self.resolve_profile_root(profile_row)

            for zone in ("active", "archived"):
                zone_dir = profile_root / "metadata" / "applications" / zone
                if not zone_dir.exists():
                    continue
                for app_dir in sorted(zone_dir.iterdir()):
                    if not app_dir.is_dir() or app_dir.name.startswith("."):
                        continue
                    slug = _sanitize_slug_value(app_dir.name)
                    if conn.execute(
                        "SELECT 1 FROM applications WHERE profile_id = ? AND slug = ?;",
                        (p_id, slug),
                    ).fetchone():
                        continue
                    company = app_dir.name.replace("_", " ").title()
                    role_title = "Target Role"
                    status = "draft" if zone == "active" else "archived"
                    ctx_file = app_dir / "context.md"
                    if not ctx_file.exists():
                        ctx_file = app_dir / "context.template.md"
                    if ctx_file.exists():
                        meta, _ = self._parse_frontmatter_and_body(
                            ctx_file.read_text(encoding="utf-8", errors="replace")
                        )
                        c_val = str(meta.get("company", "")).strip()
                        r_val = str(meta.get("role", "")).strip()
                        s_val = str(meta.get("status", "")).strip().lower()
                        if c_val and not c_val.startswith("["):
                            company = c_val
                        if r_val and not r_val.startswith("["):
                            role_title = r_val
                        if s_val in (self.guardrail.ACTIVE_STATUSES | self.guardrail.ARCHIVED_STATUSES):
                            status = s_val if zone == "active" else (
                                s_val if s_val in self.guardrail.ARCHIVED_STATUSES else "archived"
                            )
                    rel_dir = self.guardrail.normalize_rel_path(app_dir.relative_to(self.workspace_dir))
                    app_id = str(uuid.uuid4())
                    conn.execute(
                        "INSERT INTO applications (id, profile_id, slug, company, role_title, status, storage_zone, rel_dir_path, template_version_id, ats_keywords_json, created_at, updated_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, '[]', ?, ?);",
                        (app_id, p_id, slug, company, role_title, status, zone, rel_dir, now, now),
                    )
                    imported += 1
        return imported

    def create_application(
        self,
        company: str,
        role_title: str,
        jd_content: str = "",
        profile_id: Optional[str] = None,
        actor: str = "user",
    ) -> Dict[str, Any]:
        """Atomically creates an application directory, records files & audit entry, and syncs hook."""
        clean_company = company.strip()
        clean_role = role_title.strip()
        if not clean_company or not clean_role:
            raise ValueError("Both company and role_title are required.")
        self.guardrail.assert_no_secrets("create_application", "company", clean_company)
        self.guardrail.assert_no_secrets("create_application", "role_title", clean_role)
        self.guardrail.assert_no_secrets("create_application", "jd_content", jd_content)

        slug = self.guardrail.validate_slug(_sanitize_slug_value(f"{clean_company}_{clean_role}"))
        now = _utc_now_iso()
        created_dir = False
        target_dir: Optional[Path] = None

        try:
            with self.adapter.transaction() as conn:
                profile_row = self._get_profile_row(conn, profile_id=profile_id)
                p_id = str(profile_row["id"])
                profile_root = self.resolve_profile_root(profile_row)

                existing = conn.execute(
                    "SELECT * FROM applications WHERE profile_id = ? AND slug = ?;",
                    (p_id, slug),
                ).fetchone()
                if existing:
                    return dict(existing)

                target_dir = profile_root / "metadata" / "applications" / "active" / slug
                if not target_dir.exists():
                    target_dir.mkdir(parents=True, exist_ok=True)
                    created_dir = True

                rel_dir = self.guardrail.normalize_rel_path(target_dir.relative_to(self.workspace_dir))
                context_text = (
                    f"---\n"
                    f"application_id: {json.dumps(f'app_{slug}', ensure_ascii=False)}\n"
                    f"company: {json.dumps(clean_company, ensure_ascii=False)}\n"
                    f"role: {json.dumps(clean_role, ensure_ascii=False)}\n"
                    f'status: "draft"\n'
                    f"ats_target_keywords: []\n"
                    f"---\n\n"
                    f"# APPLICATION CONTEXT: {clean_company} — {clean_role}\n\n"
                    f"## 1. Role Overview\n"
                    f"- **Company**: {clean_company}\n"
                    f"- **Target Role**: {clean_role}\n"
                    f"- **Application Status**: draft\n"
                )
                jd_text = (
                    f"# JOB DESCRIPTION: {clean_company} — {clean_role}\n\n"
                    f"{jd_content.strip() or '(Paste Job Description here)'}\n"
                )

                ctx_file = target_dir / "context.md"
                jd_file = target_dir / "jd.md"
                ctx_file.write_text(context_text, encoding="utf-8")
                jd_file.write_text(jd_text, encoding="utf-8")

                app_id = str(uuid.uuid4())
                conn.execute(
                    "INSERT INTO applications (id, profile_id, slug, company, role_title, status, storage_zone, rel_dir_path, template_version_id, ats_keywords_json, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, 'draft', 'active', ?, NULL, '[]', ?, ?);",
                    (app_id, p_id, slug, clean_company, clean_role, rel_dir, now, now),
                )

                for purpose, f_path in (("context_md", ctx_file), ("jd_raw", jd_file)):
                    f_bytes = f_path.read_bytes()
                    rel_file = self.guardrail.normalize_rel_path(f_path.relative_to(self.workspace_dir))
                    conn.execute(
                        "INSERT INTO files (id, profile_id, application_id, storage_purpose, rel_path, byte_size, sha256, updated_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?);",
                        (str(uuid.uuid4()), p_id, app_id, purpose, rel_file, len(f_bytes), _sha256_bytes(f_bytes), now),
                    )

                self._append_audit(
                    conn,
                    actor=actor,
                    action="CREATE_APPLICATION",
                    entity_type="application",
                    entity_id=app_id,
                    details={"slug": slug, "company": clean_company, "role_title": clean_role},
                )
                self._sync_hooks_filter_file(conn, profile_row)
                row = conn.execute("SELECT * FROM applications WHERE id = ?;", (app_id,)).fetchone()
                return dict(row)
        except Exception:
            if created_dir and target_dir is not None and target_dir.exists():
                shutil.rmtree(target_dir, ignore_errors=True)
            raise

    def transition_application(
        self,
        slug_or_id: str,
        new_status: str,
        actor: str = "user",
        profile_id: Optional[str] = None,
        require_approval_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Moves application across FSM states and active/archived directories atomically."""
        moved_from: Optional[Path] = None
        moved_to: Optional[Path] = None
        clean_target_status = new_status.strip().lower()
        now = _utc_now_iso()
        should_vacuum = False

        with self.adapter.transaction() as conn:
            profile_row = self._get_profile_row(conn, profile_id=profile_id)
            p_id = str(profile_row["id"])
            profile_root = self.resolve_profile_root(profile_row)

            app_row = conn.execute(
                "SELECT * FROM applications WHERE profile_id = ? AND (id = ? OR slug = ?);",
                (p_id, slug_or_id, slug_or_id),
            ).fetchone()
            if not app_row:
                raise ValueError(f"Application '{slug_or_id}' not found in active profile.")

            if require_approval_id:
                ap_row = conn.execute(
                    "SELECT status FROM approvals WHERE id = ? AND profile_id = ?;",
                    (require_approval_id, p_id),
                ).fetchone()
                if not ap_row or str(ap_row["status"]) != "approved":
                    raise ValueError(
                        f"Security Gate: Approval '{require_approval_id}' is not approved."
                    )

            app_id = str(app_row["id"])
            slug = str(app_row["slug"])
            old_status = str(app_row["status"])
            old_zone = str(app_row["storage_zone"])
            target_zone = self.guardrail.validate_status_transition(old_status, clean_target_status)

            old_rel_dir = self.guardrail.normalize_rel_path(str(app_row["rel_dir_path"]))
            old_abs_dir = (self.workspace_dir / old_rel_dir).resolve()
            new_abs_dir = (profile_root / "metadata" / "applications" / target_zone / slug).resolve()
            new_rel_dir = self.guardrail.normalize_rel_path(new_abs_dir.relative_to(self.workspace_dir))

            try:
                if old_zone != target_zone and old_abs_dir.exists():
                    new_abs_dir.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(old_abs_dir), str(new_abs_dir))
                    moved_from, moved_to = old_abs_dir, new_abs_dir

                conn.execute(
                    "UPDATE applications SET status = ?, storage_zone = ?, rel_dir_path = ?, updated_at = ? WHERE id = ?;",
                    (clean_target_status, target_zone, new_rel_dir, now, app_id),
                )

                # Keep file registry paths aligned with moved folder
                if old_rel_dir != new_rel_dir:
                    file_rows = conn.execute(
                        "SELECT id, rel_path FROM files WHERE application_id = ?;", (app_id,)
                    ).fetchall()
                    old_prefix = f"{old_rel_dir}/"
                    for f_row in file_rows:
                        cur_rel = str(f_row["rel_path"])
                        if cur_rel.startswith(old_prefix):
                            updated_rel = f"{new_rel_dir}/{cur_rel[len(old_prefix):]}"
                            conn.execute(
                                "UPDATE files SET rel_path = ?, updated_at = ? WHERE id = ?;",
                                (updated_rel, now, str(f_row["id"])),
                            )

                self._append_audit(
                    conn,
                    actor=actor,
                    action="TRANSITION_APPLICATION",
                    entity_type="application",
                    entity_id=app_id,
                    details={
                        "slug": slug,
                        "old_status": old_status,
                        "new_status": clean_target_status,
                        "old_zone": old_zone,
                        "new_zone": target_zone,
                    },
                )
                self._sync_hooks_filter_file(conn, profile_row)
            except Exception:
                # Compensating rollback on filesystem if move succeeded before DB/hook failed
                if moved_from is not None and moved_to is not None and moved_to.exists() and not moved_from.exists():
                    try:
                        shutil.move(str(moved_to), str(moved_from))
                    except OSError:
                        pass
                raise

            if target_zone == "archived":
                should_vacuum = True
                aux_dir = profile_root / "dist" / "aux"
                if aux_dir.exists():
                    for aux_file in aux_dir.glob(f"{slug}*"):
                        if aux_file.is_file():
                            try:
                                aux_file.unlink(missing_ok=True)
                            except OSError:
                                pass

            updated = conn.execute("SELECT * FROM applications WHERE id = ?;", (app_id,)).fetchone()
            result = dict(updated)

        if should_vacuum:
            try:
                with self.adapter.connect() as conn:
                    conn.execute("PRAGMA incremental_vacuum(32);")
            except sqlite3.Error:
                pass

        return result

    def list_applications(
        self,
        storage_zone: Optional[str] = "active",
        status: Optional[str] = None,
        profile_id: Optional[str] = None,
        limit: Optional[int] = None,
        after_updated_at: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Keyset-paginated application listing (low RAM footprint)."""
        page_limit = max(
            1,
            min(
                self.config_mgr.max_page_limit,
                int(limit if limit is not None else self.config_mgr.default_page_limit),
            ),
        )
        with self.adapter.connect() as conn:
            profile_row = self._get_profile_row(conn, profile_id=profile_id)
            p_id = str(profile_row["id"])
            clauses = ["profile_id = ?"]
            params: List[Any] = [p_id]
            if storage_zone is not None:
                clauses.append("storage_zone = ?")
                params.append(storage_zone)
            if status is not None:
                clauses.append("status = ?")
                params.append(status)
            if after_updated_at is not None:
                clauses.append("updated_at < ?")
                params.append(after_updated_at)
            where_sql = " AND ".join(clauses)
            params.append(page_limit)
            rows = conn.execute(
                f"SELECT * FROM applications WHERE {where_sql} ORDER BY updated_at DESC, id DESC LIMIT ?;",
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    # -------------------------------------------------------------------------
    # PROVENANCE: SESSIONS, RUNS, RUN_STEPS, CITATIONS & APPROVALS
    # -------------------------------------------------------------------------

    def start_session(self, actor_mode: str = "CLI", profile_id: Optional[str] = None) -> str:
        session_id = str(uuid.uuid4())
        now = _utc_now_iso()
        with self.adapter.transaction() as conn:
            p_id = str(self._get_profile_row(conn, profile_id=profile_id)["id"])
            conn.execute(
                "INSERT INTO sessions (id, profile_id, actor_mode, started_at, last_seen_at, status) "
                "VALUES (?, ?, ?, ?, ?, 'active');",
                (session_id, p_id, actor_mode, now, now),
            )
        return session_id

    def start_run(
        self,
        ai_mode: str,
        run_id: Optional[str] = None,
        application_id: Optional[str] = None,
        profile_id: Optional[str] = None,
    ) -> str:
        r_id = run_id or str(uuid.uuid4())
        now = _utc_now_iso()
        with self.adapter.transaction() as conn:
            p_id = str(self._get_profile_row(conn, profile_id=profile_id)["id"])
            conn.execute(
                "INSERT INTO runs (id, profile_id, application_id, ai_mode, current_stage, status, started_at) "
                "VALUES (?, ?, ?, ?, 'S0', 'running', ?);",
                (r_id, p_id, application_id, ai_mode, now),
            )
            self._append_audit(
                conn,
                actor="agent",
                action="START_RUN",
                entity_type="run",
                entity_id=r_id,
                details={"ai_mode": ai_mode},
            )
        return r_id

    def record_run_step(
        self,
        run_id: str,
        stage: str,
        tool_name: str,
        token_jti: str,
        payload_sha256: str,
        prev_jti: Optional[str] = None,
        mcp_server_name: str = "career-os",
        status: str = "completed",
    ) -> str:
        step_id = str(uuid.uuid4())
        now = _utc_now_iso()
        with self.adapter.transaction() as conn:
            max_row = conn.execute(
                "SELECT COALESCE(MAX(step_order), 0) AS max_ord FROM run_steps WHERE run_id = ?;",
                (run_id,),
            ).fetchone()
            next_order = int(max_row["max_ord"]) + 1
            conn.execute(
                "INSERT INTO run_steps (id, run_id, step_order, stage, tool_name, mcp_server_name, token_jti, prev_jti, payload_sha256, status, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                (step_id, run_id, next_order, stage, tool_name, mcp_server_name, token_jti, prev_jti, payload_sha256, status, now),
            )
            final_status = "completed" if stage == "S4_COMPLETE" and status == "completed" else (
                "failed" if status == "failed" else "running"
            )
            finished_at = now if final_status in ("completed", "failed") else None
            conn.execute(
                "UPDATE runs SET current_stage = ?, status = ?, finished_at = ? WHERE id = ?;",
                (stage, final_status, finished_at, run_id),
            )
        return step_id

    def record_citation(
        self,
        run_step_id: str,
        chunk_id: str,
        output_bullet_id: str,
        matched_numbers: List[str],
        relevance_score: float = 1.0,
    ) -> str:
        cit_id = str(uuid.uuid4())
        now = _utc_now_iso()
        with self.adapter.transaction() as conn:
            conn.execute(
                "INSERT INTO citations (id, run_step_id, chunk_id, output_bullet_id, matched_numbers_json, relevance_score, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?);",
                (
                    cit_id,
                    run_step_id,
                    chunk_id,
                    output_bullet_id,
                    json.dumps(list(matched_numbers), ensure_ascii=False),
                    float(relevance_score),
                    now,
                ),
            )
        return cit_id

    def list_run_citations(self, run_id: str) -> List[Dict[str, Any]]:
        with self.adapter.connect() as conn:
            rows = conn.execute(
                "SELECT cit.id, cit.run_step_id, rs.stage, cit.output_bullet_id, cit.chunk_id, "
                "cit.matched_numbers_json, cit.relevance_score, ch.content_text, d.entity_key, d.rel_path "
                "FROM citations cit "
                "JOIN run_steps rs ON rs.id = cit.run_step_id "
                "JOIN ssot_chunks ch ON ch.id = cit.chunk_id "
                "JOIN ssot_documents d ON d.id = ch.document_id "
                "WHERE rs.run_id = ? "
                "ORDER BY rs.step_order ASC, cit.output_bullet_id ASC;",
                (run_id,),
            ).fetchall()
            return [
                {
                    "id": str(r["id"]),
                    "run_step_id": str(r["run_step_id"]),
                    "stage": str(r["stage"]),
                    "output_bullet_id": str(r["output_bullet_id"]),
                    "chunk_id": str(r["chunk_id"]),
                    "entity_key": str(r["entity_key"]),
                    "rel_path": str(r["rel_path"]),
                    "content_text": str(r["content_text"]),
                    "matched_numbers": json.loads(r["matched_numbers_json"]),
                    "relevance_score": float(r["relevance_score"]),
                }
                for r in rows
            ]

    def request_approval(
        self,
        scope: str,
        reason: str,
        run_step_id: Optional[str] = None,
        profile_id: Optional[str] = None,
    ) -> str:
        approval_id = str(uuid.uuid4())
        now = _utc_now_iso()
        self.guardrail.assert_no_secrets("approvals", "reason", reason)
        with self.adapter.transaction() as conn:
            p_id = str(self._get_profile_row(conn, profile_id=profile_id)["id"])
            conn.execute(
                "INSERT INTO approvals (id, run_step_id, profile_id, scope, status, reason, requested_at) "
                "VALUES (?, ?, ?, ?, 'pending', ?, ?);",
                (approval_id, run_step_id, p_id, scope, reason, now),
            )
            self._append_audit(
                conn,
                actor="system",
                action="REQUEST_APPROVAL",
                entity_type="approval",
                entity_id=approval_id,
                details={"scope": scope},
            )
        return approval_id

    def decide_approval(self, approval_id: str, approved: bool, actor: str = "user") -> Dict[str, Any]:
        new_status = "approved" if approved else "rejected"
        now = _utc_now_iso()
        with self.adapter.transaction() as conn:
            row = conn.execute("SELECT * FROM approvals WHERE id = ?;", (approval_id,)).fetchone()
            if not row:
                raise ValueError(f"Approval '{approval_id}' not found.")
            conn.execute(
                "UPDATE approvals SET status = ?, decided_at = ? WHERE id = ?;",
                (new_status, now, approval_id),
            )
            self._append_audit(
                conn,
                actor=actor,
                action="DECIDE_APPROVAL",
                entity_type="approval",
                entity_id=approval_id,
                details={"decision": new_status},
            )
            return dict(conn.execute("SELECT * FROM approvals WHERE id = ?;", (approval_id,)).fetchone())

    # -------------------------------------------------------------------------
    # MEMORIES, SETTINGS, FEATURE MODELS & DEVICE TELEMETRY
    # -------------------------------------------------------------------------

    def save_memory(
        self,
        memory_type: str,
        title: str,
        content_text: str,
        tags: Optional[List[str]] = None,
        application_id: Optional[str] = None,
        profile_id: Optional[str] = None,
    ) -> str:
        self.guardrail.assert_no_secrets("memories", "title", title)
        self.guardrail.assert_no_secrets("memories", "content_text", content_text)
        mem_id = str(uuid.uuid4())
        now = _utc_now_iso()
        with self.adapter.transaction() as conn:
            p_id = str(self._get_profile_row(conn, profile_id=profile_id)["id"])
            conn.execute(
                "INSERT INTO memories (id, profile_id, application_id, memory_type, title, content_text, tags_json, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?);",
                (mem_id, p_id, application_id, memory_type, title, content_text, json.dumps(tags or [], ensure_ascii=False), now),
            )
        return mem_id

    def list_memories(
        self,
        profile_id: Optional[str] = None,
        application_id: Optional[str] = None,
        limit: int = 25,
    ) -> List[Dict[str, Any]]:
        bounded_limit = max(1, min(self.config_mgr.max_page_limit, int(limit)))
        with self.adapter.connect() as conn:
            p_id = str(self._get_profile_row(conn, profile_id=profile_id)["id"])
            if application_id:
                rows = conn.execute(
                    "SELECT * FROM memories WHERE profile_id = ? AND application_id = ? ORDER BY updated_at DESC LIMIT ?;",
                    (p_id, application_id, bounded_limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM memories WHERE profile_id = ? ORDER BY updated_at DESC LIMIT ?;",
                    (p_id, bounded_limit),
                ).fetchall()
            return [dict(r) for r in rows]

    def set_setting(self, key: str, value: Any, actor: str = "user") -> None:
        self.guardrail.assert_no_secrets("app_settings", key, value)
        now = _utc_now_iso()
        with self.adapter.transaction() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO app_settings (key, value_json, updated_at) VALUES (?, ?, ?);",
                (key, json.dumps(value, ensure_ascii=False), now),
            )
            self._append_audit(
                conn,
                actor=actor,
                action="SET_SETTING",
                entity_type="app_setting",
                entity_id=key,
                details={"key": key},
            )

    def get_setting(self, key: str, default: Any = None) -> Any:
        with self.adapter.connect() as conn:
            row = conn.execute("SELECT value_json FROM app_settings WHERE key = ?;", (key,)).fetchone()
            return json.loads(row["value_json"]) if row else default

    def configure_feature_model(
        self,
        feature_name: str,
        provider_name: str,
        model_name: str,
        temperature: float = 0.2,
        max_output_tokens: int = 1024,
        actor: str = "user",
    ) -> None:
        self.guardrail.assert_no_secrets("feature_models", "provider_name", provider_name)
        self.guardrail.assert_no_secrets("feature_models", "model_name", model_name)
        self.guardrail.assert_no_secrets("feature_models", feature_name, model_name)
        now = _utc_now_iso()
        with self.adapter.transaction() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO feature_models (feature_name, provider_name, model_name, temperature, max_output_tokens, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?);",
                (feature_name, provider_name, model_name, float(temperature), int(max_output_tokens), now),
            )
            self._append_audit(
                conn,
                actor=actor,
                action="CONFIGURE_FEATURE_MODEL",
                entity_type="feature_model",
                entity_id=feature_name,
                details={"provider": provider_name, "model": model_name},
            )

    def get_device_storage_telemetry(self) -> Dict[str, Any]:
        """Reports bounded SQLite storage footprint, memory ceilings, table counts, and audit validity."""
        if not self.adapter.is_initialized():
            return {
                "initialized": False,
                "db_size_kb": 0.0,
                "wal_size_kb": 0.0,
                "cache_ceiling_kb": self.config_mgr.cache_size_kb,
                "mmap_ceiling_mb": round(self.config_mgr.mmap_size_bytes / (1024 * 1024), 1),
                "journal_mode": self.config_mgr.journal_mode,
                "page_count": 0,
                "freelist_count": 0,
                "table_counts": {},
                "audit_chain_valid": True,
            }

        db_path = self.config_mgr.db_path
        wal_path = Path(f"{db_path}-wal")
        db_size_kb = round(db_path.stat().st_size / 1024.0, 2) if db_path.exists() else 0.0
        wal_size_kb = round(wal_path.stat().st_size / 1024.0, 2) if wal_path.exists() else 0.0

        with self.adapter.connect() as conn:
            journal_mode = str(conn.execute("PRAGMA journal_mode;").fetchone()[0])
            page_count = int(conn.execute("PRAGMA page_count;").fetchone()[0])
            freelist_count = int(conn.execute("PRAGMA freelist_count;").fetchone()[0])
            counts: Dict[str, int] = {}
            for tbl in RELATIONAL_TABLES:
                try:
                    counts[tbl] = int(conn.execute(f"SELECT COUNT(*) FROM {tbl};").fetchone()[0])
                except sqlite3.Error:
                    counts[tbl] = -1

        chain_valid = self._quick_audit_chain_valid()
        return {
            "initialized": True,
            "db_size_kb": db_size_kb,
            "wal_size_kb": wal_size_kb,
            "cache_ceiling_kb": self.config_mgr.cache_size_kb,
            "mmap_ceiling_mb": round(self.config_mgr.mmap_size_bytes / (1024 * 1024), 1),
            "journal_mode": journal_mode,
            "page_count": page_count,
            "freelist_count": freelist_count,
            "table_counts": counts,
            "audit_chain_valid": chain_valid,
        }

    def _quick_audit_chain_valid(self) -> bool:
        sentinel = DatabaseIntegritySentinel(
            self.workspace_dir, config=self.config, config_mgr=self.config_mgr
        )
        try:
            with self.adapter.connect() as conn:
                sentinel._verify_audit_chain(conn)
            return len(sentinel.errors) == 0
        except Exception:
            return False
