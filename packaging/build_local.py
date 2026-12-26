#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Local Standalone Packaging & Verification Sentinel (CareerOS Architecture v2.1).
Executes PyInstaller build process locally, performs post-build security and PII audit,
and executes binary smoke test in an isolated runtime environment.
"""

import os
import re
import sys
import shutil
import subprocess
from pathlib import Path
from typing import List, Optional, Tuple


class BuildConfig:
    """Manages project paths and build output directories."""

    def __init__(self, root: Optional[Path] = None):
        self.project_root = (root or Path(__file__).resolve().parent.parent).resolve()
        self.spec_file = self.project_root / "packaging" / "career_os.spec"
        self.dist_dir = self.project_root / "dist"
        self.output_bundle = self.dist_dir / "CareerOS"
        self.binary_name = "CareerOS.exe" if sys.platform == "win32" else "CareerOS"
        self.binary_path = self.output_bundle / self.binary_name


class ArtifactSecurityGuardrail:
    """Audits packaged artifact directory for security violations, leaks, and credentials."""

    FORBIDDEN_FILENAMES = {".env", ".env.local", ".env.production", ".env.staging"}
    ALLOWED_EMAIL_DOMAINS = {"example.com", "example.org", "example.net"}
    EMAIL_REGEX = re.compile(r"[a-zA-Z0-9_.+-]+@([a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)")
    PROHIBITED_PHONE_PATTERNS = [
        re.compile(r"\+84[0-9\s.-]{8,12}"),
        re.compile(r"\b0[1-9][0-9]{1,2}[\s.-]?[0-9]{3}[\s.-]?[0-9]{3,4}\b"),
    ]
    PROHIBITED_PATHS = [
        re.compile(r"/media/[a-zA-Z0-9_-]+/"),
        re.compile(r"/home/[a-zA-Z0-9_-]+/"),
        re.compile(r"[A-Z]:\\Users\\[a-zA-Z0-9_.-]+"),
    ]

    def __init__(self, bundle_dir: Path):
        self.bundle_dir = bundle_dir.resolve()

    def audit(self) -> Tuple[bool, List[str]]:
        """Scans all packaged files. Returns (passed: bool, violations: list)."""
        violations: List[str] = []
        if not self.bundle_dir.exists():
            return False, [f"Bundle directory does not exist: {self.bundle_dir}"]

        for root, _, files in os.walk(self.bundle_dir):
            for file in files:
                f_path = Path(root) / file
                rel_path = f_path.relative_to(self.bundle_dir)

                # 1. Prohibit .env and secret files across entire bundle (including _internal)
                is_forbidden = (
                    file in self.FORBIDDEN_FILENAMES
                    or (file.startswith(".env") and not file.endswith(".example") and file != ".env.example")
                )
                if is_forbidden:
                    violations.append(f"Forbidden credential file packaged: {rel_path}")

                # 2. Text-based audit for templates and configs inside application bundle
                # Exclude PyInstaller internal runtime dependency directory (_internal)
                if "_internal" not in f_path.parts and f_path.suffix in {".json", ".md", ".txt", ".tex", ".yaml", ".yml"}:
                    try:
                        content = f_path.read_text(encoding="utf-8", errors="ignore")
                        for pat in self.PROHIBITED_PATHS:
                            if pat.search(content):
                                violations.append(f"Prohibited local path pattern found in: {rel_path}")
                        for pat in self.PROHIBITED_PHONE_PATTERNS:
                            if pat.search(content):
                                violations.append(f"Concrete personal phone pattern found in: {rel_path}")
                        for match in self.EMAIL_REGEX.finditer(content):
                            domain = match.group(1).lower()
                            if domain not in self.ALLOWED_EMAIL_DOMAINS:
                                violations.append(f"Non-template email '{match.group(0)}' found in: {rel_path}")
                    except Exception as err:
                        violations.append(f"Failed to scan {rel_path}: {err}")

        return len(violations) == 0, violations


class SmokeTestRunner:
    """Executes Packaging Smoke Test on newly built standalone binary."""

    def __init__(self, binary_path: Path):
        self.binary_path = binary_path.resolve()

    def run(self) -> Tuple[bool, str]:
        """Runs binary with --smoke-test and asserts CAREER_OS_SMOKE_TEST_OK."""
        if not self.binary_path.exists():
            return False, f"Binary not found at: {self.binary_path}"

        if not os.access(self.binary_path, os.X_OK) and sys.platform != "win32":
            os.chmod(self.binary_path, 0o755)

        try:
            res = subprocess.run(
                [str(self.binary_path), "--smoke-test"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
                check=False,
            )
            stdout = res.stdout or ""
            stderr = res.stderr or ""
            if res.returncode == 0 and "CAREER_OS_SMOKE_TEST_OK" in stdout:
                return True, "Packaging Smoke Test succeeded (exit 0, marker confirmed)."
            else:
                return False, f"Smoke test failed (code {res.returncode}):\nSTDOUT: {stdout}\nSTDERR: {stderr}"
        except Exception as exc:
            return False, f"Exception while executing binary smoke test: {exc}"


class LocalBuildOrchestrator:
    """Orchestrates end-to-end local packaging and verification pipeline."""

    def __init__(self, config: BuildConfig):
        self.config = config

    def check_prerequisites(self) -> bool:
        """Verifies PyInstaller is installed in runtime environment."""
        try:
            import PyInstaller  # noqa: F401
            return True
        except ImportError:
            return shutil.which("pyinstaller") is not None

    def execute_build(self) -> bool:
        """Invokes PyInstaller compiler."""
        print("=======================================================================")
        print("📦 CAREEROS LOCAL PACKAGING SENTINEL (v2.1)")
        print(f"📁 Project Root: {self.config.project_root}")
        print(f"📄 Spec File:    {self.config.spec_file}")
        print("=======================================================================")

        if not self.check_prerequisites():
            print("[ERROR] PyInstaller is not installed in the active environment.")
            print("To build locally: pip install pyinstaller")
            print("Alternatively, trigger the automated GitHub Actions Release Pipeline.")
            return False

        cmd = [
            sys.executable,
            "-m",
            "PyInstaller",
            str(self.config.spec_file),
            "--noconfirm",
            "--clean",
        ]
        print(f"⚙️ Running: {' '.join(cmd)}")
        result = subprocess.run(cmd, cwd=str(self.config.project_root))
        if result.returncode != 0:
            print(f"[FAIL] PyInstaller compilation failed with code {result.returncode}")
            return False

        # 2. Security & Zero-Leakage Audit
        print("\n🔒 [1/2] Auditing Artifact Security & Zero-Leakage...")
        scanner = ArtifactSecurityGuardrail(self.config.output_bundle)
        passed, violations = scanner.audit()
        if not passed:
            print("[FAIL] Security violations detected in output bundle:")
            for v in violations:
                print(f"   ❌ {v}")
            return False
        print("   ✅ Artifact security audit passed (0 credential files, 0 PII leaks).")

        # 3. Binary Smoke Test
        print("\n🧪 [2/2] Running Packaging Smoke Test on standalone binary...")
        runner = SmokeTestRunner(self.config.binary_path)
        smoke_passed, smoke_msg = runner.run()
        if not smoke_passed:
            print(f"   ❌ {smoke_msg}")
            return False
        print(f"   ✅ {smoke_msg}")

        print("\n🎉 LOCAL BUILD & VERIFICATION COMPLETED SUCCESSFULLY!")
        print(f"📂 Output Location: {self.config.output_bundle}")
        return True


def main() -> None:
    config = BuildConfig()
    orchestrator = LocalBuildOrchestrator(config)
    success = orchestrator.execute_build()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
