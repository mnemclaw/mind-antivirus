#!/usr/bin/env python3
"""
Build a master index of all extracted sources.
Reads sources/extracted/*/metadata.yaml and full.txt.
Outputs sources/index.yaml with key passage mapping.
"""

import yaml
from pathlib import Path

def build_index(sources_dir: str = "sources/extracted", output: str = "sources/index.yaml"):
    sources_dir = Path(sources_dir)
    index = {"sources": {}, "stats": {"total": 0, "total_pages": 0, "total_words": 0}}
    
    for meta_file in sorted(sources_dir.glob("*/metadata.yaml")):
        source_dir = meta_file.parent
        source_id = source_dir.name
        
        with open(meta_file) as f:
            meta = yaml.safe_load(f)
        
        full_text_path = source_dir / "full.txt"
        words = 0
        source_format = meta.get("format", "unknown")
        
        # Try full.txt first (PDFs), then full.md (EPUB conversions)
        if full_text_path.exists():
            full_text = full_text_path.read_text()
            words = len(full_text.split())
        else:
            md_path = source_dir / "full.md"
            if md_path.exists():
                full_text = md_path.read_text()
                words = len(full_text.split())
                source_format = source_format or "EPUB → Markdown"
        
        index["sources"][source_id] = {
            "title": meta.get("title", source_id),
            "author": meta.get("author", "Unknown"),
            "year": meta.get("year", None),
            "pages": meta.get("pages", 0),
            "words": words,
            "source_file": meta.get("source_file", ""),
            "format": meta.get("format", "unknown"),
            "key_passages": {},  # populated manually or by indexer agent
            "used_in_chapters": [],
        }
        
        index["stats"]["total"] += 1
        pages = meta.get("pages")
        if pages is None:
            pages = 0
        index["stats"]["total_pages"] += pages
        index["stats"]["total_words"] += words
    
    with open(output, "w") as f:
        yaml.dump(index, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
    
    print(f"✅ Index built: {index['stats']['total']} sources, "
          f"{index['stats']['total_pages']:,} pages, "
          f"{index['stats']['total_words']:,} words → {output}")

if __name__ == "__main__":
    build_index()
