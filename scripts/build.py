#!/usr/bin/env python3
"""
Compile all chapter markdown files into a single manuscript.
Outputs: build/manuscript.md
Optional: generates PDF, EPUB, HTML via pandoc.
"""

import re
import yaml
import sys
from pathlib import Path

CHAPTER_ORDER = [
    # Part 0: Invitation
    "00-introduction",
    
    # Part 1: Understanding the Infection
    "01-what-is-a-mind-virus",
    "02-how-mind-viruses-spread",
    "03-symptoms-of-infection",
    
    # Part 2: Building Mental Immunity
    "04-critical-thinking-as-antivirus",
    "05-emotional-awareness-and-detachment",
    "06-recognizing-ideological-fantasies",
    
    # Part 3: Navigating a Sick World (the system)
    "07-social-media-loop",
    "07b-spectacle",
    "08-attention-economy",
    "08b-the-machine-is-not-the-enemy",
    "08c-acceleration-and-resonance",
    "09-surveillance-apparatus",
    "10-economic-mind-viruses",
    "11-good-people-bad-ideas",
    "12-media-propaganda",
    
    # Part 4: Toward a Healthier Culture (the response)
    "07-media-literacy-in-the-digital-age",
    "08-escaping-tribalism",
    "09-reclaiming-individual-agency",
    "10-intellectual-humility",
    "11-open-dialogue-and-constructive-debate",
    "12-building-resilient-communities",
    
    # Part 5: The Beginning
    "13-conclusion",
    "14-appendices",
]

def load_chapter(chapters_dir, ch_id):
    """Load a chapter file, stripping frontmatter for the manuscript."""
    path = Path(chapters_dir) / f"{ch_id}.md"
    if not path.exists():
        print(f"⚠️  Missing: {ch_id}.md")
        return None, None
    
    text = path.read_text()
    
    # Parse frontmatter
    fm_match = re.match(r'^---\n(.*?)\n---\n\n', text, re.DOTALL)
    frontmatter = {}
    if fm_match:
        try:
            frontmatter = yaml.safe_load(fm_match.group(1))
        except:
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
    
    # Build combined markdown
    parts = {}
    for ch_id in CHAPTER_ORDER:
        fm, body = load_chapter(chapters_dir, ch_id)
        if fm is None:
            continue
        
        part = fm.get("part", 1)
        if part not in parts:
            parts[part] = []
        
        title = fm.get("title", ch_id)
        words = len(body.split())
        
        # Build chapter block with namespace-scoped footnotes
        chapter_block = f"\n\n---\n\n# {title}\n\n"
        chapter_block += f"> Part {part} · {words:,} words · {fm.get('status', 'draft')}\n\n"
        
        # Namespace footnotes: rewrite [^1] → [^ch01-1] to prevent cross-chapter collisions
        import re as _re
        prefix = _re.sub(r'[^a-z0-9]', '', ch_id.lower())[:8]
        def _replace_fn(m):
            num = m.group(1)
            return f"[^{prefix}-{num}]"
        chapter_block += _re.sub(r'\[\^(\d+)\]', _replace_fn, body)
        # Also fix footnote definitions: [^1]: → [^ch01-1]:
        chapter_block = _re.sub(r'\[\^(\d+)\]:', lambda m: f"[^{prefix}-{m.group(1)}]:", chapter_block)
        parts[part].append(chapter_block)
    
    # Assemble manuscript with part dividers
    manuscript_parts = [
        "# Mind Antivirus\n\n*Save Yourself, Then Save the Others*\n\nF.O. & Ikarus\n\n---\n\n## Table of Contents\n\n"
    ]
    
    # TOC
    for ch_id in CHAPTER_ORDER:
        fm, _ = load_chapter(chapters_dir, ch_id)
        if fm:
            manuscript_parts.append(f"- {fm.get('title', ch_id)}\n")
    
    manuscript_parts.append("\n\n---\n")
    
    for part_num in sorted(parts.keys()):
        manuscript_parts.append(f"\n## PART {part_num}\n")
        manuscript_parts.extend(parts[part_num])
    
    # Append bibliography
    manuscript_parts.append("\n\n---\n\n## Bibliography\n\n[Generated from sources/index.yaml]\n")
    
    manuscript = "".join(manuscript_parts)
    
    # Write markdown
    md_path = output_dir / "manuscript.md"
    md_path.write_text(manuscript)
    print(f"✅ Markdown built: {md_path} ({len(manuscript.split()):,} words)")
    
    # Build other formats if pandoc available
    import shutil
    if shutil.which("pandoc"):
        if "pdf" in formats:
            pdf_path = output_dir / "manuscript.pdf"
            import subprocess
            subprocess.run([
                "pandoc", str(md_path), "-o", str(pdf_path),
                "--pdf-engine=xelatex", "--standalone"
            ], capture_output=True)
            print(f"✅ PDF built: {pdf_path}")
        
        if "epub" in formats:
            epub_path = output_dir / "manuscript.epub"
            import subprocess
            subprocess.run([
                "pandoc", str(md_path), "-o", str(epub_path),
                "--standalone"
            ], capture_output=True)
            print(f"✅ EPUB built: {epub_path}")
        
        if "html" in formats:
            html_path = output_dir / "manuscript.html"
            import subprocess
            subprocess.run([
                "pandoc", str(md_path), "-o", str(html_path),
                "--standalone", "--self-contained"
            ], capture_output=True)
            print(f"✅ HTML built: {html_path}")
    else:
        print("⚠️  pandoc not found — skipping PDF/EPUB/HTML output.")
        print("   Install: brew install pandoc")

if __name__ == "__main__":
    formats = sys.argv[1:] if len(sys.argv) > 1 else ["md"]
    build_manuscript(formats=formats)
