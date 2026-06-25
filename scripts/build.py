#!/usr/bin/env python3
"""
Build Mind Antivirus manuscript from chapter files.

Chapters use BibLaTeX citation syntax [@citekey, p.X].
Pandoc --citeproc auto-generates numbered footnotes and bibliography.

Usage:
    python scripts/build.py                    → manuscript.md only
    python scripts/build.py pdf               → manuscript.md + PDF
    python scripts/build.py pdf epub html     → all formats
"""

import re
import sys
import yaml
import shutil
import subprocess
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
CHAPTERS_DIR = PROJECT / "chapters"
BUILD_DIR = PROJECT / "build"
BIB_PATH = BUILD_DIR / "references.bib"

# ── YAML metadata for pandoc (title page) ──

YAML_HEADER = """---
title: "Mind Antivirus"
subtitle: "A User's Manual for Your Mind"
author:
  - F.O.
  - Ikarus
date: 2026
lang: en-US
bibliography: references.bib
csl: chicago-notes-bibliography.csl
link-citations: true
---"""

EPIGRAPH = """
> *He who blames others has a long way to go on his journey.*
> *He who blames himself is halfway there.*
> *He who blames no one has arrived.*
>
> — Chinese proverb

"""

CHAPTER_ORDER = [
    "00-introduction",
    "01-what-is-a-mind-virus", "02-how-mind-viruses-spread", "03-symptoms-of-infection",
    "04-critical-thinking-as-antivirus", "05-emotional-awareness-and-detachment",
    "06-recognizing-ideological-fantasies",
    "07-social-media-loop", "07b-spectacle", "08-attention-economy",
    "08b-the-machine-is-not-the-enemy", "08c-acceleration-and-resonance",
    "09-surveillance-apparatus", "10-economic-mind-viruses",
    "11-good-people-bad-ideas", "12-media-propaganda",
    "07-media-literacy-in-the-digital-age", "08-escaping-tribalism",
    "09-reclaiming-individual-agency", "10-intellectual-humility",
    "11-open-dialogue-and-constructive-debate", "12-building-resilient-communities",
    "13-conclusion", "14-appendices",
]


def load_chapter(chapters_dir, ch_id):
    path = Path(chapters_dir) / f"{ch_id}.md"
    if not path.exists():
        print(f"⚠️  Missing: {ch_id}.md")
        return None, None

    text = path.read_text()
    fm_match = re.match(r'^---\n(.*?)\n---\n\n', text, re.DOTALL)
    frontmatter = {}
    if fm_match:
        try:
            frontmatter = yaml.safe_load(fm_match.group(1))
        except Exception:
            pass
        body = text[fm_match.end():]
    else:
        body = text

    return frontmatter, body


def build_manuscript(chapters_dir="chapters", output_dir="build", formats=None):
    if formats is None:
        formats = ["md"]

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Collect chapters
    parts = {}
    for ch_id in CHAPTER_ORDER:
        fm, body = load_chapter(chapters_dir, ch_id)
        if fm is None:
            continue

        part = fm.get("part", 1) or 1
        if part not in parts:
            parts[part] = []

        title = fm.get("title", ch_id)
        words = len(body.split())

        chapter_block = f"\n\n# {title}\n\n"
        chapter_block += f"> Part {part} · {words:,} words · {fm.get('status', 'draft')}\n\n"
        chapter_block += body
        parts[part].append(chapter_block)

    # Build TOC
    toc = []
    for ch_id in CHAPTER_ORDER:
        fm, _ = load_chapter(chapters_dir, ch_id)
        if fm:
            toc.append(f"- {fm.get('title', ch_id)}\n")

    # Assemble manuscript with YAML header for pandoc
    manuscript_parts = [
        YAML_HEADER,
        "\n",
        EPIGRAPH,
        "\n",
        "# Mind Antivirus\n\n"
        "*A User's Manual for Your Mind*\n\n"
        "F.O. & Ikarus\n\n",
        "---\n\n",
        "## Table of Contents\n\n",
    ]
    manuscript_parts.extend(toc)
    manuscript_parts.append("\n\n---\n")

    for part_num in sorted(parts.keys()):
        manuscript_parts.append(f"\n## PART {part_num}\n")
        manuscript_parts.extend(parts[part_num])

    # Pandoc --citeproc auto-generates bibliography from references.bib
    manuscript_parts.append("\n\n# Bibliography\n")

    manuscript = "".join(manuscript_parts)

    # Write markdown
    md_path = output_dir / "manuscript.md"
    md_path.write_text(manuscript)
    word_count = len(manuscript.split())
    print(f"✅ Markdown: {md_path} ({word_count:,} words)")

    # Build via pandoc
    pandoc = shutil.which("pandoc")
    if not pandoc:
        print("⚠️  pandoc not found — skipping PDF/EPUB/HTML.")
        print("   Install: brew install pandoc")
        return

    # Change to build/ dir so --bibliography=references.bib resolves
    import os
    cwd = os.getcwd()
    os.chdir(output_dir)

    try:
        pandoc_base = [
            pandoc, "manuscript.md",
            "--citeproc",
            "--bibliography=references.bib",
            "--standalone",
            "--from=markdown+footnotes+inline_notes",
            "--number-sections",
        ]

        if "pdf" in formats:
            pdf_path = "anti-mindvirus.pdf"
            
            # Try weasyprint first, then tectonic (modern, no-sudo)
            import shutil as _shutil
            engines = []
            if _shutil.which("tectonic"):
                engines.append("tectonic")
            if _shutil.which("xelatex"):
                engines.append("xelatex")
            if _shutil.which("pdflatex"):
                engines.append("pdflatex")
            
            built = False
            for engine in engines:
                result = subprocess.run(
                    pandoc_base + ["-o", pdf_path, f"--pdf-engine={engine}"],
                    capture_output=True, text=True, timeout=120
                )
                if result.returncode == 0:
                    print(f"✅ PDF ({engine}): build/{pdf_path}")
                    built = True
                    break
                else:
                    if len(engines) > 1:
                        print(f"⚠️  {engine} failed, trying next...")
            
            if not built:
                print(f"❌ No PDF engine available. Install: brew install --cask basictex")

        if "epub" in formats:
            epub_path = "anti-mindvirus.epub"
            result = subprocess.run(
                pandoc_base + ["-o", epub_path],
                capture_output=True, text=True, timeout=60
            )
            if result.returncode == 0:
                print(f"✅ EPUB: build/{epub_path}")
            else:
                print(f"❌ EPUB failed:\n{result.stderr[:500]}")

        if "html" in formats:
            html_path = "anti-mindvirus.html"
            result = subprocess.run(
                pandoc_base + ["-o", html_path, "--self-contained"],
                capture_output=True, text=True, timeout=60
            )
            if result.returncode == 0:
                print(f"✅ HTML: build/{html_path}")
            else:
                print(f"❌ HTML failed:\n{result.stderr[:500]}")

    finally:
        os.chdir(cwd)


if __name__ == "__main__":
    formats = sys.argv[1:] if len(sys.argv) > 1 else ["md"]
    build_manuscript(formats=formats)
