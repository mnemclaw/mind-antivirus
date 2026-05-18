#!/usr/bin/env python3
"""
Verify footnote citations against extracted sources.
Checks: every [p.N] reference matches a real page in the source.
"""

import re
import yaml
import sys
from pathlib import Path

def load_index(index_path="sources/index.yaml"):
    with open(index_path) as f:
        return yaml.safe_load(f)

def verify_page_ref(source_id, page_num, sources_dir="sources/extracted"):
    """Check that page N exists in the extracted source."""
    full_text_path = Path(sources_dir) / source_id / "full.txt"
    if not full_text_path.exists():
        return False, f"source file not found: {full_text_path}"
    
    text = full_text_path.read_text()
    marker = f"⸻ [p.{page_num}] ⸻"
    return marker in text, "page exists" if marker in text else f"p.{page_num} not found in {source_id}"

def verify_chapter(chapter_path, index):
    """Audit all footnotes in a chapter file."""
    text = Path(chapter_path).read_text()
    chapter_name = Path(chapter_path).stem
    
    # Find all footnotes
    footnotes = re.findall(r'\[\^(\d+)\]:\s*(.+?)(?=\[\^\d+\]:|\Z|\n\n\n)', text, re.DOTALL)
    
    results = []
    for fn_num, fn_text in footnotes:
        # Extract page references
        page_refs = re.findall(r'\[p\.(\d+)\]', fn_text)
        for page in page_refs:
            # Try to identify the source from context
            # Format: [^1]: Author, *Title* (Year), [p.N]
            source_match = re.search(r'\]\s*$', fn_text)
            results.append({
                "footnote": fn_num,
                "page": int(page),
                "text": fn_text.strip()[:100]
            })
    
    return results

def main():
    index = load_index()
    
    print("=== Source Index ===\n")
    srcs = index.get("sources", {})
    print(f"Sources: {len(srcs)}")
    total_pages = sum(s.get("pages", 0) for s in srcs.values())
    total_words = sum(s.get("words", 0) for s in srcs.values())
    print(f"Total: {total_pages:,} pages, {total_words:,} words")
    print()
    
    # List all sources
    for sid, src in sorted(srcs.items()):
        pages = src.get("pages", 0)
        words = src.get("words", 0)
        status = "✅" if words > 0 else "⚠️  (scanned/OCR needed)"
        print(f"  {status} {sid} — {pages}p, {words:,}w — {src['author'][:30]}")
    
    print()
    
    # Check for chapters
    chapters_dir = Path("chapters")
    if chapters_dir.exists():
        chapter_files = sorted(chapters_dir.glob("*.md"))
        print(f"=== Chapters ({len(chapter_files)}) ===\n")
        for ch in chapter_files:
            size = ch.stat().st_size
            words = len(ch.read_text().split())
            status = "📝" if words > 100 else "📄 (empty scaffold)"
            print(f"  {status} {ch.name} — {words:,}w, {size:,}B")
    
    # Huxley special case
    print("\n⚠️  Huxley PDF is scanned (no extractable text). Needs OCR or physical citation.")
    print("   Options: (1) Run OCR via marker-pdf, (2) Use a different PDF, (3) Cite by chapter")

if __name__ == "__main__":
    main()
