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
import sys
import json
import shutil
import argparse
import subprocess
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from core.config import resolve_workspace_root, resolve_toolchain_binary

WORKSPACE_ROOT = resolve_workspace_root(SCRIPT_DIR.parent)
CV_DIR = WORKSPACE_ROOT / "cv"
DIST_PDF_DIR = WORKSPACE_ROOT / "dist" / "pdf"
DIST_AUX_DIR = WORKSPACE_ROOT / "dist" / "aux"

def ensure_directories():
    DIST_PDF_DIR.mkdir(parents=True, exist_ok=True)
    DIST_AUX_DIR.mkdir(parents=True, exist_ok=True)

def move_auxiliary_files(tex_stem):
    aux_extensions = ['.aux', '.log', '.out', '.fls', '.fdb_latexmk', '.synctex.gz', '.toc']
    for search_dir in [DIST_PDF_DIR, CV_DIR, DIST_AUX_DIR]:
        for ext in aux_extensions:
            aux_file = search_dir / f"{tex_stem}{ext}"
            if aux_file.exists():
                dest_file = DIST_AUX_DIR / aux_file.name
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

def compile_tex_file(tex_path, output_stem=None):
    tex_path = Path(tex_path).resolve()
    if not tex_path.exists():
        print(f"❌ LaTeX file not found: {tex_path}")
        return False

    ensure_directories()
    target_stem = output_stem or tex_path.stem
    print(f"\n⚙️  COMPILING: {tex_path.name}")
    print(f"🎯 Output Target: {DIST_PDF_DIR / f'{target_stem}.pdf'}")

    pdflatex_bin = resolve_toolchain_binary("pdflatex") or "pdflatex"
    cmd = [
        pdflatex_bin,
        "-interaction=nonstopmode",
        f"-jobname={target_stem}",
        f"-output-directory={DIST_PDF_DIR}",
        str(tex_path)
    ]

    try:
        # 2 passes to resolve cross-references correctly
        subprocess.run(
            cmd,
            cwd=str(WORKSPACE_ROOT),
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
            cwd=str(WORKSPACE_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
        )

        pdf_output = DIST_PDF_DIR / f"{target_stem}.pdf"
        move_auxiliary_files(target_stem)

        if pdf_output.exists():
            pages, is_single = check_pdf_page_count(pdf_output)
            if not is_single:
                print(f"❌ PAGE OVERFLOW ERROR: {pdf_output.name} has {pages} pages! (Strict constraint: 1 page)")
                return False

            print(f"✅ COMPILATION SUCCESS: {pdf_output.name} (Length: {pages} page — Harvard Single-Page Standard)")
            print(f"📄 PDF Output: file:///{pdf_output.as_posix()}")
            print(f"🧹 Auxiliary files isolated to dist/aux/")
            return True
        else:
            print(f"❌ Error compiling {tex_path.name}")
            print(res2.stdout[-500:])
            return False

    except Exception as e:
        print(f"❌ Execution error: {str(e)}")
        return False

def compile_with_payload(payload_path, template_path=None, output_stem=None):
    """Integrates tailor_pipeline.py to render LaTeX safely prior to pdflatex."""
    ensure_directories()
    payload_path = Path(payload_path).resolve()
    if not payload_path.exists():
        print(f"❌ Payload file not found: {payload_path}")
        return False

    if template_path:
        tmpl = Path(template_path)
    else:
        tmpl = CV_DIR / "Harvard_Master_Resume.tex"
        if not tmpl.exists():
            tmpl = CV_DIR / "Harvard_Master_Resume.template.tex"

    if not tmpl.exists():
        print(f"❌ Template file not found: {tmpl}")
        return False

    rendered_stem = output_stem or f"{tmpl.stem}_tailored"
    rendered_tex_path = DIST_AUX_DIR / f"{rendered_stem}.tex"

    try:
        payload_data = json.loads(payload_path.read_text(encoding="utf-8"))
        from tailor_pipeline import TailorEngine
        engine = TailorEngine(WORKSPACE_ROOT)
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
    return compile_tex_file(rendered_tex_path, output_stem=rendered_stem)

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

    if args.payload:
        target_template = args.targets[0] if args.targets else None
        if target_template:
            target_template = CV_DIR / target_template if not Path(target_template).exists() else Path(target_template)
        success = compile_with_payload(args.payload, template_path=target_template, output_stem=args.output_name)
        sys.exit(0 if success else 1)

    HOOK_FILE = WORKSPACE_ROOT / ".agents" / "hooks" / "applications_filter.json"
    target_files = []

    if args.active_only:
        print("🎯 Mode: Compiling active targets...")
        if HOOK_FILE.exists():
            try:
                with open(HOOK_FILE, "r", encoding="utf-8") as f:
                    hook_data = json.load(f)
                targets_list = hook_data.get("compilation_targets", {}).get("all_active_targets", [])
                for t in targets_list:
                    p = WORKSPACE_ROOT / t
                    if p.exists() and p not in target_files:
                        target_files.append(p)
                    elif (CV_DIR / Path(t).name).exists():
                        p2 = CV_DIR / Path(t).name
                        if p2 not in target_files:
                            target_files.append(p2)
            except Exception as e:
                print(f"⚠️ Error reading hook file ({e}), falling back to default.")

        if not target_files:
            target_files = sorted(list(CV_DIR.glob("*.tex")))
    elif args.targets:
        for arg in args.targets:
            if (CV_DIR / arg).exists():
                target_files.append(CV_DIR / arg)
            elif (CV_DIR / f"{arg}.tex").exists():
                target_files.append(CV_DIR / f"{arg}.tex")
            elif Path(arg).exists():
                target_files.append(Path(arg))
            else:
                matches = list(CV_DIR.glob(f"*{arg}*.tex"))
                if matches:
                    target_files.extend(matches)
                else:
                    print(f"❌ No matching .tex file found for: '{arg}'")
                    sys.exit(1)
    else:
        target_files = sorted(list(CV_DIR.glob("*.tex")))

    if not target_files:
        print("ℹ️ No .tex files found in cv/")
        sys.exit(0)

    success_count = 0
    for target in target_files:
        if compile_tex_file(target):
            success_count += 1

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
