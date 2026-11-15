#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LaTeX Safe Adapter & Structural Item Formatter (OOP Adapter Pattern).
Handles LaTeX character escaping (including safe URLs with % and #)
and generates standardized Harvard/XYZ bullet blocks.
"""

import re
from typing import List, Any


class LaTeXSafeAdapter:
    """Escapes special characters and formats LaTeX tabular/list elements safely."""

    @staticmethod
    def escape_latex(text: str) -> str:
        """Escape LaTeX reserved characters while preserving safe math and punctuation."""
        if not text:
            return ""

        replacements = [
            ("&", r"\&"),
            ("%", r"\%"),
            ("$", r"\$"),
            ("#", r"\#"),
            ("_", r"\_"),
            ("{", r"\{"),
            ("}", r"\}"),
            ("~", r"\textasciitilde{}"),
            ("^", r"\textasciicircum{}"),
        ]

        escaped = text
        for char, repl in replacements:
            # Avoid double-escaping already escaped macros
            pattern = re.compile(r"(?<!\\)" + re.escape(char))
            escaped = pattern.sub(repl, escaped)

        return escaped

    @staticmethod
    def escape_url(url: str) -> str:
        """Specifically escape URL characters (# and %) to prevent pdflatex compilation crashes."""
        if not url:
            return ""
        # In hyperref \href{...}, % must be escaped as \% and # as \#
        safe_url = url.replace("%", r"\%").replace("#", r"\#")
        return safe_url

    @classmethod
    def format_bullet_list(cls, bullets: List[Any]) -> str:
        """Convert a list of bullet points into a clean itemize block."""
        if not bullets:
            return ""

        lines = [
            r"    \begin{itemize}[leftmargin=0.18in, itemsep=-2pt, topsep=0pt, parsep=0pt]",
            r"        \small{",
        ]
        for b in bullets:
            text = b.raw_text if hasattr(b, "raw_text") else str(b)
            safe_text = cls.escape_latex(text)
            lines.append(f"        \\item {safe_text}")
        lines.append(r"        }")
        lines.append(r"    \end{itemize}")
        return "\n".join(lines)

    @classmethod
    def format_experience_item(
        cls,
        company: str,
        role: str,
        duration: str,
        location: str,
        bullets: List[Any],
    ) -> str:
        """Format an experience entry with tabular header and itemized bullets."""
        safe_company = cls.escape_latex(company)
        safe_role = cls.escape_latex(role)
        safe_dur = cls.escape_latex(duration)
        safe_loc = cls.escape_latex(location)
        bullet_block = cls.format_bullet_list(bullets)

        return (
            r"    \item" + "\n"
            r"    \begin{tabularx}{\linewidth}{@{}L{0.75\linewidth} R{0.25\linewidth}@{}}" + "\n"
            f"      \\textbf{{{safe_company}}} & {safe_loc} \\\\\n"
            f"      \\textit{{{safe_role}}} & \\textit{{{safe_dur}}} \\\\\n"
            r"    \end{tabularx}" + "\n"
            r"    \vspace{-4pt}" + "\n"
            f"{bullet_block}"
        )

    @classmethod
    def format_project_item(
        cls,
        name: str,
        tech_stack: str,
        repo_url: str,
        bullets: List[Any],
    ) -> str:
        """Format a technical project entry with tabular header and itemized bullets."""
        safe_name = cls.escape_latex(name)
        safe_tech = cls.escape_latex(tech_stack)
        bullet_block = cls.format_bullet_list(bullets)

        if repo_url:
            safe_link = cls.escape_url(repo_url)
            repo_link = f"\\href{{{safe_link}}}{{\\small\\textbf{{[Code Repository]}}}}"
        else:
            repo_link = r"\textit{\small[Internal Project]}"

        return (
            r"    \item" + "\n"
            r"    \begin{tabularx}{\linewidth}{@{}L{0.75\linewidth} R{0.25\linewidth}@{}}" + "\n"
            f"      \\textbf{{{safe_name}}} $|$ \\small{{\\textit{{{safe_tech}}}}} & {repo_link} \\\\\n"
            r"    \end{tabularx}" + "\n"
            r"    \vspace{-4pt}" + "\n"
            f"{bullet_block}"
        )
