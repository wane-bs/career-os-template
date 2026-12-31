#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Automated LaTeX CV Compiler & Page Count Sentinel (CareerOS Architecture v2.0)
Compiles LaTeX (.tex) files in cv/ and enforces:
1. Artifact Isolation:
   - PDF Output: dist/pdf/
   - Intermediate Aux Files: dist/aux/
   - cv/ remains 100% clean.
2. Single-Page Harvard Strictness:
   - Automated pdfinfo verification asserting Pages == 1.
3. Active-Only Targeting:
   - Reads .agents/hooks/applications_filter.json when --active-only is passed.
4. Deterministic Payload Rendering:
   - Automatically invokes tailor_pipeline.py when --payload is passed.
"""

import os
import re
import sys
import json
import shutil
import argparse
import subprocess
from pathlib import Path
from typing import Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from core.config import (
    TemplateConfig,
    resolve_active_profile_root,
    resolve_toolchain_binary,
    resolve_workspace_root,
)

WORKSPACE_ROOT = resolve_workspace_root(SCRIPT_DIR.parent)
CV_DIR = WORKSPACE_ROOT / "cv"
DIST_PDF_DIR = WORKSPACE_ROOT / "dist" / "pdf"
DIST_AUX_DIR = WORKSPACE_ROOT / "dist" / "aux"


def sanitize_output_stem(raw_stem: Optional[str], fallback: str = "cv_output") -> str:
    """Validate and sanitize a PDF/TeX output stem, rejecting path traversal characters."""
    if raw_stem is None:
        base = fallback
    else:
        if any(bad in raw_stem for bad in ("..", "/", "\\", ":", "\x00")):
            raise ValueError(f"Security Guardrail: Invalid output stem / path traversal detected in '{raw_stem}'.")
        base = raw_stem
    sanitized = re.sub(r"[^a-zA-Z0-9_-]+", "_", base.strip()).strip("_-")
    if sanitized:
        return sanitized
    fallback_clean = re.sub(r"[^a-zA-Z0-9_-]+", "_", fallback.strip()).strip("_-")
    return fallback_clean or "cv_output"


def confine_path_to_dir(target_path: Path, base_dir: Path) -> Path:
    """Ensure target_path resolves strictly inside base_dir."""
    resolved_base = Path(base_dir).resolve()
    resolved_target = Path(target_path).resolve()
    try:
        resolved_target.relative_to(resolved_base)
    except ValueError as exc:
        raise ValueError(
            f"Security Guardrail: Path '{resolved_target}' escapes allowed directory '{resolved_base}'."
        ) from exc
    return resolved_target


def _resolve_compiler_paths(
    workspace_root: Optional[Path] = None,
) -> Tuple[Path, Path, Path, Path, Path]:
    """Resolve (ws_root, active_root, cv_dir, dist_pdf_dir, dist_aux_dir) dynamically."""
    if workspace_root is not None:
        ws_root = Path(workspace_root).resolve()
        active_root = resolve_active_profile_root(ws_root)
        return (
            ws_root,
            active_root,
            active_root / "cv",
            ws_root / "dist" / "pdf",
            ws_root / "dist" / "aux",
        )

    ws_root = resolve_workspace_root(SCRIPT_DIR.parent).resolve()
    active_root = resolve_active_profile_root(ws_root)
    if ws_root != WORKSPACE_ROOT.resolve():
        return (
            ws_root,
            active_root,
            active_root / "cv",
            ws_root / "dist" / "pdf",
            ws_root / "dist" / "aux",
        )

    cv_dir = (active_root / "cv") if active_root != ws_root else CV_DIR
    return (ws_root, active_root, cv_dir, DIST_PDF_DIR, DIST_AUX_DIR)


def ensure_directories(workspace_root: Optional[Path] = None):
    _, _, _, dist_pdf_dir, dist_aux_dir = _resolve_compiler_paths(workspace_root)
    dist_pdf_dir.mkdir(parents=True, exist_ok=True)
    dist_aux_dir.mkdir(parents=True, exist_ok=True)


def move_auxiliary_files(tex_stem: str, workspace_root: Optional[Path] = None):
    _, _, cv_dir, dist_pdf_dir, dist_aux_dir = _resolve_compiler_paths(workspace_root)
    aux_extensions = ['.aux', '.log', '.out', '.fls', '.fdb_latexmk', '.synctex.gz', '.toc']
    for search_dir in [dist_pdf_dir, cv_dir, dist_aux_dir]:
        for ext in aux_extensions:
            aux_file = search_dir / f"{tex_stem}{ext}"
            if aux_file.exists():
                dest_file = dist_aux_dir / aux_file.name
                try:
                    if dest_file.exists() and dest_file != aux_file:
                        dest_file.unlink()
                    if dest_file != aux_file:
                        shutil.move(str(aux_file), str(dest_file))
                except Exception:
                    pass

def check_pdf_page_count(pdf_path):
    pdfinfo_bin = resolve_toolchain_binary("pdfinfo") or "pdfinfo"
    try:
        res = subprocess.run(
            [pdfinfo_bin, str(pdf_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=True,
        )
        for line in res.stdout.splitlines():
            if line.startswith("Pages:"):
                pages = int(line.split(":")[1].strip())
                return pages, pages == 1
        return -1, False
    except Exception as e:
        print(f"⚠️ Cannot check page count via pdfinfo ({Path(pdf_path).name}): {e}")
        return -1, False

def compile_tex_file(tex_path, output_stem=None, workspace_root: Optional[Path] = None):
    tex_path = Path(tex_path).resolve()
    if not tex_path.exists():
        print(f"❌ LaTeX file not found: {tex_path}")
        return False

    ws_root, _, _, dist_pdf_dir, _ = _resolve_compiler_paths(workspace_root)
    target_stem = sanitize_output_stem(output_stem, fallback=tex_path.stem) if output_stem is not None else sanitize_output_stem(tex_path.stem)
    pdf_output = confine_path_to_dir(dist_pdf_dir / f"{target_stem}.pdf", dist_pdf_dir)

    ensure_directories(workspace_root=workspace_root)
    # Remove any pre-existing stale PDF before compilation
    pdf_output.unlink(missing_ok=True)

    print(f"\n⚙️  COMPILING: {tex_path.name}")
    print(f"🎯 Output Target: {pdf_output}")

    pdflatex_bin = resolve_toolchain_binary("pdflatex") or "pdflatex"
    cmd = [
        pdflatex_bin,
        "-interaction=nonstopmode",
        f"-jobname={target_stem}",
        f"-output-directory={dist_pdf_dir}",
        str(tex_path)
    ]

    try:
        # 2 passes to resolve cross-references correctly
        res1 = subprocess.run(
            cmd,
            cwd=str(ws_root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
        )
        res2 = subprocess.run(
            cmd,
            cwd=str(ws_root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
        )

        move_auxiliary_files(target_stem, workspace_root=workspace_root)

        if res1.returncode != 0 or res2.returncode != 0:
            pdf_output.unlink(missing_ok=True)
            print(f"❌ Error compiling {tex_path.name} (pdflatex exit code: {res1.returncode}/{res2.returncode})")
            if res2.stdout:
                print(res2.stdout[-500:])
            if res2.stderr:
                print(res2.stderr[-500:])
            return False

        if not pdf_output.exists():
            print(f"❌ Error compiling {tex_path.name}")
            if res2.stdout:
                print(res2.stdout[-500:])
            return False

        pages, is_single = check_pdf_page_count(pdf_output)
        if not is_single or pages != 1:
            pdf_output.unlink(missing_ok=True)
            print(f"❌ PAGE OVERFLOW ERROR: {pdf_output.name} has {pages} pages! (Strict constraint: 1 page)")
            return False

        print(f"✅ COMPILATION SUCCESS: {pdf_output.name} (Length: {pages} page — Harvard Single-Page Standard)")
        print(f"📄 PDF Output: file:///{pdf_output.as_posix()}")
        print(f"🧹 Auxiliary files isolated to dist/aux/")
        return True

    except Exception as e:
        pdf_output.unlink(missing_ok=True)
        print(f"❌ Execution error: {str(e)}")
        return False

def compile_with_payload(payload_path, template_path=None, output_stem=None, workspace_root: Optional[Path] = None):
    """Integrates tailor_pipeline.py to render LaTeX safely prior to pdflatex."""
    ws_root, active_root, cv_dir, _, dist_aux_dir = _resolve_compiler_paths(workspace_root)
    payload_path = Path(payload_path).resolve()
    if not payload_path.exists():
        print(f"❌ Payload file not found: {payload_path}")
        return False

    if template_path:
        tmpl = Path(template_path)
    else:
        tmpl = cv_dir / "Harvard_Master_Resume.tex"
        if not tmpl.exists():
            tmpl = cv_dir / "Harvard_Master_Resume.template.tex"
        if not tmpl.exists() and active_root != ws_root:
            tmpl = ws_root / "cv" / "Harvard_Master_Resume.tex"
            if not tmpl.exists():
                tmpl = ws_root / "cv" / "Harvard_Master_Resume.template.tex"

    if not tmpl.exists():
        print(f"❌ Template file not found: {tmpl}")
        return False

    default_stem = f"{tmpl.stem}_tailored"
    rendered_stem = sanitize_output_stem(output_stem, fallback=default_stem) if output_stem is not None else sanitize_output_stem(default_stem)
    rendered_tex_path = confine_path_to_dir(dist_aux_dir / f"{rendered_stem}.tex", dist_aux_dir)

    ensure_directories(workspace_root=workspace_root)

    try:
        payload_data = json.loads(payload_path.read_text(encoding="utf-8"))
        from tailor_pipeline import TailorEngine
        cfg_path = ws_root / "template.config.json"
        cfg = TemplateConfig(cfg_path) if cfg_path.exists() else TemplateConfig()
        engine = TailorEngine(active_root, config=cfg)
        is_valid, rendered_tex, errors = engine.tailor_latex_template(tmpl, payload_data)
        if not is_valid:
            print("❌ Error in tailor_pipeline rendering:")
            for err in errors:
                print(f"  • {err}")
            return False
        rendered_tex_path.write_text(rendered_tex, encoding="utf-8")
    except Exception as exc:
        print(f"❌ Error in tailor_pipeline rendering: {exc}")
        return False

    print(f"✅ Tailored LaTeX generated successfully at {rendered_tex_path.name}")
    return compile_tex_file(rendered_tex_path, output_stem=rendered_stem, workspace_root=workspace_root)

def main():
    parser = argparse.ArgumentParser(
        description="Automated LaTeX CV Compiler & Page Count Sentinel (CareerOS v2.0)"
    )
    parser.add_argument(
        "targets",
        nargs="*",
        help="Specific .tex filenames or substrings to compile (defaults to all .tex in cv/)"
    )
    parser.add_argument(
        "--payload",
        type=Path,
        help="Path to tailored_payload.json for deterministic DSPy rendering"
    )
    parser.add_argument(
        "--output-name",
        type=str,
        help="Custom output PDF stem name when compiling with --payload"
    )
    parser.add_argument(
        "--active-only",
        action="store_true",
        help="Compile only active CVs defined in .agents/hooks/applications_filter.json"
    )

    args = parser.parse_args()

    print("=" * 75)
    print("🚀 AUTOMATED LATEX CV COMPILER & PAGE COUNT SENTINEL (ARCHITECTURE v2.0)")
    print("=" * 75)

    ws_root, active_root, cv_dir, _, _ = _resolve_compiler_paths(None)

    try:
        if args.payload:
            target_template = args.targets[0] if args.targets else None
            if target_template:
                if Path(target_template).exists():
                    target_template = Path(target_template)
                elif (cv_dir / target_template).exists():
                    target_template = cv_dir / target_template
                else:
                    target_template = ws_root / "cv" / target_template
            success = compile_with_payload(
                args.payload,
                template_path=target_template,
                output_stem=args.output_name,
                workspace_root=ws_root,
            )
            sys.exit(0 if success else 1)

        HOOK_FILE = active_root / ".agents" / "hooks" / "applications_filter.json"
        if not HOOK_FILE.exists():
            HOOK_FILE = ws_root / ".agents" / "hooks" / "applications_filter.json"
        target_files = []

        if args.active_only:
            print("🎯 Mode: Compiling active targets...")
            if HOOK_FILE.exists():
                try:
                    with open(HOOK_FILE, "r", encoding="utf-8") as f:
                        hook_data = json.load(f)
                    targets_list = hook_data.get("compilation_targets", {}).get("all_active_targets", [])
                    for t in targets_list:
                        p = active_root / t
                        if p.exists() and p not in target_files:
                            target_files.append(p)
                        elif (cv_dir / Path(t).name).exists():
                            p2 = cv_dir / Path(t).name
                            if p2 not in target_files:
                                target_files.append(p2)
                        elif (ws_root / t).exists():
                            p3 = ws_root / t
                            if p3 not in target_files:
                                target_files.append(p3)
                except Exception as e:
                    print(f"⚠️ Error reading hook file ({e}), falling back to default.")

            if not target_files:
                target_files = sorted(list(cv_dir.glob("*.tex")))
        elif args.targets:
            for arg in args.targets:
                if (cv_dir / arg).exists():
                    target_files.append(cv_dir / arg)
                elif (cv_dir / f"{arg}.tex").exists():
                    target_files.append(cv_dir / f"{arg}.tex")
                elif Path(arg).exists():
                    target_files.append(Path(arg))
                else:
                    matches = list(cv_dir.glob(f"*{arg}*.tex"))
                    if matches:
                        target_files.extend(matches)
                    else:
                        print(f"❌ No matching .tex file found for: '{arg}'")
                        sys.exit(1)
        else:
            target_files = sorted(list(cv_dir.glob("*.tex")))

        if not target_files:
            print("ℹ️ No .tex files found in cv/")
            sys.exit(0)

        success_count = 0
        for target in target_files:
            if compile_tex_file(target, workspace_root=ws_root):
                success_count += 1
    except ValueError as ve:
        print(f"❌ {ve}", file=sys.stderr)
        sys.exit(1)

    print("\n" + "=" * 75)
    print(f"📊 RESULTS: {success_count}/{len(target_files)} CVs compiled successfully.")
    print("=" * 75)

    if success_count < len(target_files):
        print(f"❌ FAILURE: {len(target_files) - success_count} CVs failed compilation or exceeded 1 page!")
        sys.exit(1)
    else:
        print("✨ ALL TARGET CVS COMPILED AND SATISFY HARVARD SINGLE-PAGE STRICTNESS!")
        sys.exit(0)

if __name__ == "__main__":
    main()
