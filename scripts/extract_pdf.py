#!/usr/bin/env python3
"""
Extract page-numbered text from PDF files using PyMuPDF.
Output: sources/extracted/<title>/full.txt with [p.N] markers.
"""

import fitz
import sys
import yaml
from pathlib import Path

def extract_pdf(pdf_path: str, output_base: str = "sources/extracted"):
    """Extract text from PDF, writing page-numbered output."""
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        print(f"❌ File not found: {pdf_path}")
        sys.exit(1)
    
    doc = fitz.open(str(pdf_path))
    
    # Derive output directory name from filename
    title_slug = pdf_path.stem.lower().replace(" ", "-")[:60]
    out_dir = Path(output_base) / title_slug
    out_dir.mkdir(parents=True, exist_ok=True)
    
    # Extract metadata
    meta = doc.metadata
    metadata = {
        "title": meta.get("title", pdf_path.stem),
        "author": meta.get("author", "Unknown"),
        "pages": doc.page_count,
        "source_file": str(pdf_path),
        "format": meta.get("format", "PDF"),
        "producer": meta.get("producer", ""),
        "creation_date": meta.get("creationDate", ""),
    }
    with open(out_dir / "metadata.yaml", "w") as f:
        yaml.dump(metadata, f, allow_unicode=True, default_flow_style=False)
    
    # Extract text with page markers
    full_text = []
    empty_pages = 0
    for i in range(doc.page_count):
        page = doc[i]
        text = page.get_text()
        if text.strip():
            full_text.append(f"\n⸻ [p.{i+1}] ⸻\n{text}")
        else:
            empty_pages += 1
    
    # Write full text
    text_content = "\n".join(full_text)
    with open(out_dir / "full.txt", "w") as f:
        f.write(text_content)
    
    # Stats
    chars = len(text_content)
    words = len(text_content.split())
    
    print(f"✅ {pdf_path.name}")
    print(f"   → {out_dir}/")
    print(f"   Pages: {doc.page_count} ({doc.page_count - empty_pages} with text, {empty_pages} empty)")
    print(f"   Text: {words:,} words, {chars:,} chars")
    
    doc.close()
    return out_dir


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python extract_pdf.py <path/to/file.pdf> [output_dir]")
        print("       python extract_pdf.py ~/stop-evil-sources/*.pdf  (process all)")
        sys.exit(1)
    
    output_dir = sys.argv[2] if len(sys.argv) > 2 else "sources/extracted"
    
    for path in sys.argv[1:]:
        try:
            extract_pdf(path, output_dir)
        except Exception as e:
            print(f"❌ Failed: {path} — {e}")
