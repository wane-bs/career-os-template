#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Workspace Backup & Snapshot Rollback Manager (CareerOS Architecture v2.1 - OOP)
Provides automated snapshot generation, zip-based compression, retention policy
enforcement (maximum 5 snapshots), and safe restoration with strict anti-Zip Slip,
anti-symlink-traversal, and boundary guardrails.
"""

import os
import shutil
import stat
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Dict, List, Any, Optional, Set, Tuple


class WorkspaceBackupManager:
    """
    Manages automated snapshots and rollbacks for the CareerOS workspace metadata.
    Enforces a strict 5-snapshot retention policy and anti-Zip Slip security checks.
    """

    def __init__(self, workspace_dir: Path, max_backups: int = 5):
        self.workspace_dir = Path(workspace_dir).resolve()
        self.max_backups = max(1, int(max_backups))
        self.backup_dir = (self.workspace_dir / ".backups").resolve()

    def _safe_sort_key(self, path: Path) -> Tuple[int, str]:
        """Safely returns (mtime_ns, name) for sorting, resilient to missing files."""
        try:
            st = path.stat()
            mtime_ns = getattr(st, "st_mtime_ns", int(st.st_mtime * 1e9))
            return (mtime_ns, path.name)
        except Exception:
            return (0, path.name)

    def create_snapshot(self, reason: str = "auto") -> Path:
        """
        Compresses the entire metadata/ directory into workspace_dir / '.backups' / ssot_{timestamp}_{reason}.zip.
        Automatically enforces retention policy keeping at most max_backups newest archives.
        Safely ignores external symlinks and removes partial files on I/O failure.
        """
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        sanitized_reason = "".join(c for c in reason if c.isalnum() or c in ("-", "_")) or "auto"
        filename = f"ssot_{timestamp}_{sanitized_reason}.zip"
        snapshot_path = self.backup_dir / filename

        # Avoid collision if multiple snapshots are created in rapid succession
        counter = 1
        while snapshot_path.exists():
            timestamp_ms = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            snapshot_path = self.backup_dir / f"ssot_{timestamp_ms}_{sanitized_reason}_{counter}.zip"
            counter += 1

        source_meta = (self.workspace_dir / "metadata").resolve()
        if not source_meta.exists():
            source_meta.mkdir(parents=True, exist_ok=True)

        ws_resolved = self.workspace_dir.resolve()

        try:
            with zipfile.ZipFile(snapshot_path, "w", zipfile.ZIP_DEFLATED) as zf:
                for root, dirs, files in os.walk(source_meta):
                    # Filter out directories that are symlinks escaping workspace
                    safe_dirs = []
                    for d in dirs:
                        dir_path = Path(root) / d
                        if dir_path.is_symlink():
                            try:
                                dir_path.resolve().relative_to(ws_resolved)
                                safe_dirs.append(d)
                            except ValueError:
                                continue
                        else:
                            safe_dirs.append(d)
                            arcname = dir_path.relative_to(self.workspace_dir)
                            zf.write(dir_path, arcname=arcname.as_posix())
                    dirs[:] = safe_dirs

                    for f in files:
                        file_path = Path(root) / f
                        if file_path.is_symlink():
                            try:
                                file_path.resolve().relative_to(ws_resolved)
                            except ValueError:
                                # Skip symlink escaping workspace boundary
                                continue
                        arcname = file_path.relative_to(self.workspace_dir)
                        zf.write(file_path, arcname=arcname.as_posix())
        except Exception as err:
            if snapshot_path.exists():
                try:
                    snapshot_path.unlink()
                except Exception:
                    pass
            raise IOError(f"Failed to create workspace snapshot: {err}") from err

        self._apply_retention_policy()
        return snapshot_path

    def _apply_retention_policy(self) -> None:
        """Enforces retention policy keeping at most max_backups newest snapshots."""
        if not self.backup_dir.exists():
            return
        try:
            snapshots = sorted(
                [f for f in self.backup_dir.glob("ssot_*.zip") if f.is_file()],
                key=self._safe_sort_key,
            )
            while len(snapshots) > self.max_backups:
                oldest = snapshots.pop(0)
                try:
                    oldest.unlink(missing_ok=True)
                except Exception:
                    pass
        except Exception:
            pass

    def list_snapshots(self) -> List[Dict[str, Any]]:
        """
        Returns list of at most max_backups snapshots sorted from newest to oldest.
        Each entry contains filename, created_at, size_kb, and absolute path string.
        """
        if not self.backup_dir.exists():
            return []
        try:
            snapshots = sorted(
                [f for f in self.backup_dir.glob("ssot_*.zip") if f.is_file()],
                key=self._safe_sort_key,
                reverse=True,
            )
        except Exception:
            return []

        result: List[Dict[str, Any]] = []
        for f in snapshots[: self.max_backups]:
            try:
                stat = f.stat()
                size_kb = round(stat.st_size / 1024, 2)
                iso_time = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
                result.append({
                    "filename": f.name,
                    "name": f.name,
                    "created_at": iso_time,
                    "timestamp": iso_time,
                    "size_kb": size_kb,
                    "size": f"{size_kb} KB",
                    "path": str(f),
                })
            except Exception:
                continue
        return result

    def restore_snapshot(self, snapshot_name: str) -> bool:
        """
        Restores metadata/ directory from specified snapshot zip.
        Validates every archive member against Zip Slip, drive letter injection,
        and Path Traversal attacks. Confines all restored files strictly to metadata/.
        Raises ValueError if malicious entry (e.g., '../../evil.txt') is detected.
        Returns True on successful restore, False if file not found or unreadable.
        """
        raw_snap = Path(snapshot_name)
        if (
            raw_snap.is_absolute()
            or ".." in raw_snap.parts
            or snapshot_name.startswith(("/", "\\"))
            or ":" in snapshot_name
        ):
            raise ValueError(f"Snapshot path traversal detected: '{snapshot_name}'")

        snap_path = (self.backup_dir / raw_snap.name).resolve()

        # Anti-traversal check on snapshot_name itself
        try:
            snap_path.relative_to(self.backup_dir.resolve())
        except ValueError:
            raise ValueError(f"Snapshot path traversal detected: '{snapshot_name}'")

        if not snap_path.exists() or not snap_path.is_file():
            return False

        ws_resolved = self.workspace_dir.resolve()
        meta_resolved = (self.workspace_dir / "metadata").resolve()

        try:
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(snap_path, "r") as zf:
                # 1. Validation pass: check all members before modifying any file
                members_to_extract: List[Tuple[zipfile.ZipInfo, Path]] = []
                for member in zf.infolist():
                    member_path = member.filename
                    # Normalize backslashes for cross-platform Zip Slip defense
                    norm_path = member_path.replace("\\", "/")
                    norm_obj = PurePosixPath(norm_path)

                    # Reject leading slashes, explicit parent references, drive letters, NULs, or symlink entries
                    if (
                        "\x00" in member_path
                        or norm_obj.is_absolute()
                        or norm_path.startswith(("/", "\\"))
                        or ".." in norm_obj.parts
                        or ":" in member_path
                    ):
                        raise ValueError(f"Zip slip security violation: malicious path '{member_path}'")

                    if stat.S_ISLNK((member.external_attr or 0) >> 16):
                        raise ValueError(
                            f"Zip slip security violation: symlink entry forbidden '{member_path}'"
                        )

                    clean_parts = [p for p in norm_obj.parts if p not in ("", ".")]
                    if not clean_parts or clean_parts[0] != "metadata":
                        # Verify lexical/resolved boundary to report consistent Zip slip error
                        target_path = (self.workspace_dir / norm_path).resolve()
                        try:
                            target_path.relative_to(ws_resolved)
                        except ValueError:
                            raise ValueError(
                                f"Zip slip security violation: entry '{member_path}' escapes workspace boundary"
                            )
                        raise ValueError(
                            f"Zip slip security violation: entry '{member_path}' escapes metadata boundary"
                        )

                    rel_in_meta = Path(*clean_parts[1:]) if len(clean_parts) > 1 else Path(".")
                    members_to_extract.append((member, rel_in_meta))

                # 2. Safe staging extraction inside self.backup_dir
                restored_files: Set[Path] = set()
                restored_dirs: Set[Path] = {meta_resolved}
                staged_files: List[Tuple[Path, Path]] = []

                with tempfile.TemporaryDirectory(
                    prefix=".restore_stage_", dir=str(self.backup_dir)
                ) as stage_dir_str:
                    stage_root = Path(stage_dir_str).resolve()
                    for member, rel_in_meta in members_to_extract:
                        if rel_in_meta == Path("."):
                            continue
                        staged_target = stage_root / rel_in_meta
                        dest_target = meta_resolved / rel_in_meta

                        if member.is_dir() or member.filename.endswith("/"):
                            staged_target.mkdir(parents=True, exist_ok=True)
                            cur = dest_target
                            while cur != meta_resolved:
                                restored_dirs.add(cur)
                                cur = cur.parent
                        else:
                            staged_target.parent.mkdir(parents=True, exist_ok=True)
                            with zf.open(member) as src, open(staged_target, "wb") as dst:
                                shutil.copyfileobj(src, dst)
                            restored_files.add(dest_target.parent / dest_target.name)
                            cur = dest_target.parent
                            while cur != meta_resolved:
                                restored_dirs.add(cur)
                                cur = cur.parent
                            staged_files.append((staged_target, dest_target))

                    # 3. Materialize directories & copy staged files into metadata/
                    meta_resolved.mkdir(parents=True, exist_ok=True)
                    for dir_path in sorted(restored_dirs, key=lambda p: len(p.parts)):
                        if dir_path == meta_resolved:
                            continue
                        if dir_path.is_symlink():
                            dir_path.unlink()
                        elif dir_path.is_file():
                            dir_path.unlink()
                        dir_path.mkdir(parents=True, exist_ok=True)

                    for staged_file, dest_file in staged_files:
                        # Ensure parent chain has no file-vs-dir or symlink collisions
                        ancestors = []
                        cur = dest_file.parent
                        while cur != meta_resolved:
                            ancestors.append(cur)
                            cur = cur.parent
                        for anc in reversed(ancestors):
                            if anc.is_symlink() or anc.is_file():
                                anc.unlink()
                            anc.mkdir(parents=True, exist_ok=True)

                        if dest_file.is_symlink():
                            dest_file.unlink()
                        elif dest_file.is_dir():
                            shutil.rmtree(dest_file)
                        shutil.copy2(staged_file, dest_file)

                # 4. Prune post-snapshot files, symlinks, and unexpected directories bottom-up
                for root, dirs, files in os.walk(meta_resolved, topdown=False, followlinks=False):
                    root_path = Path(root)
                    for f_name in files:
                        f_path = root_path / f_name
                        if f_path.is_symlink() or (f_path.parent.resolve() / f_path.name) not in restored_files:
                            f_path.unlink(missing_ok=True)
                    for d_name in dirs:
                        d_path = root_path / d_name
                        if d_path.is_symlink():
                            d_path.unlink(missing_ok=True)
                        elif d_path.resolve() not in restored_dirs:
                            shutil.rmtree(d_path, ignore_errors=True)

            return True
        except ValueError:
            raise
        except Exception:
            return False
