#!/usr/bin/env python3
"""
Build a citation dependency graph for the Mind Antivirus book.
Scans chapter markdown, extracts footnotes, cross-references, and dependencies.
Output: sources/citation_graph.json
"""

import re
import json
import yaml
from pathlib import Path
from collections import defaultdict

def parse_footnotes(text):
    """Extract all footnotes with their page references."""
    # Match [^N]: text content up to next footnote or end
    pattern = r'\[\^(\d+)\]:\s*(.+?)(?=\[\^\d+\]:|\Z)'
    footnotes = {}
    for match in re.finditer(pattern, text, re.DOTALL):
        num = match.group(1)
        content = match.group(2).strip()
        
        # Extract source author/title from footnote
        # Format: Author, *Title* (Year), [p.N]
        author_match = re.search(r'([A-Z][a-z]+(?:\s+(?:&|and)\s+[A-Z][a-z]+)?)', content[:60])
        title_match = re.search(r'\*(.+?)\*', content)
        page_refs = re.findall(r'\[p\.(\d+)\]', content)
        
        footnotes[f"FN-{num}"] = {
            "number": int(num),
            "text": content[:200],
            "author": author_match.group(1) if author_match else None,
            "title": title_match.group(1) if title_match else None,
            "page_refs": [int(p) for p in page_refs],
            "verified": "verified" if page_refs else "unverified"
        }
    return footnotes

def parse_cross_refs(text):
    """Extract [[Chapter N]] cross-references."""
    pattern = r'\[\[(.+?)\]\]'
    return re.findall(pattern, text)

def parse_sections(text):
    """Extract section headers."""
    pattern = r'^(#{1,4})\s+(.+)$'
    sections = []
    for match in re.finditer(pattern, text, re.MULTILINE):
        level = len(match.group(1))
        title = match.group(2).strip()
        sections.append({"level": level, "title": title})
    return sections

def load_source_index(index_path="sources/index.yaml"):
    with open(index_path) as f:
        return yaml.safe_load(f)

def build_graph(chapters_dir="chapters", sources_dir="sources/extracted", output="sources/citation_graph.json"):
    chapters_dir = Path(chapters_dir)
    sources_dir = Path(sources_dir)
    
    graph = {
        "nodes": [],
        "edges": [],
        "stats": {"total_chapters": 0, "total_footnotes": 0, "verified_claims": 0, "unverified_claims": 0}
    }
    
    # Add source nodes
    for source_dir in sorted(sources_dir.iterdir()):
        if not source_dir.is_dir():
            continue
        meta_file = source_dir / "metadata.yaml"
        if not meta_file.exists():
            continue
        
        with open(meta_file) as f:
            meta = yaml.safe_load(f)
        
        source_id = source_dir.name
        graph["nodes"].append({
            "id": source_id,
            "type": "source",
            "label": meta.get("title", source_id),
            "author": meta.get("author", "Unknown"),
            "pages": meta.get("pages", 0),
            "words": 0  # computed below
        })
    
    # Add chapter nodes + parse content
    chapter_files = sorted(chapters_dir.glob("*.md"))
    for ch_file in chapter_files:
        text = ch_file.read_text()
        ch_id = ch_file.stem
        
        # Parse frontmatter
        fm_match = re.match(r'^---\n(.*?)\n---', text, re.DOTALL)
        frontmatter = {}
        if fm_match:
            try:
                frontmatter = yaml.safe_load(fm_match.group(1))
            except:
                pass
        
        # Count actual content words (exclude frontmatter)
        content_text = text[fm_match.end():] if fm_match else text
        words = len(content_text.split())
        graph["stats"]["total_chapters"] += 1 if words > 200 else 0  # only count real chapters
        
        # Parse structures
        footnotes = parse_footnotes(text)
        cross_refs = parse_cross_refs(text)
        sections = parse_sections(content_text)
        
        # Chapter node
        graph["nodes"].append({
            "id": ch_id,
            "type": "chapter",
            "label": frontmatter.get("title", ch_id),
            "part": frontmatter.get("part", 1),
            "status": frontmatter.get("status", "draft"),
            "description": frontmatter.get("description", ""),
            "words": words,
            "sections": len(sections),
            "footnotes": len(footnotes),
            "verified": footnotes and all(fn["verified"] == "verified" for fn in footnotes.values()),
            "dependencies": frontmatter.get("depends_on", [])
        })
        
        # Footnote → Source edges
        for fn_id, fn in footnotes.items():
            graph["stats"]["total_footnotes"] += 1
            if fn["verified"] == "verified":
                graph["stats"]["verified_claims"] += 1
            else:
                graph["stats"]["unverified_claims"] += 1
            
            # Try to resolve footnote to source node
            if fn["author"]:
                for node in graph["nodes"]:
                    if node["type"] == "source" and fn["author"] and fn["author"] in node.get("label", "") or fn["author"] in node.get("author", ""):
                        graph["edges"].append({
                            "from": ch_id,
                            "to": node["id"],
                            "type": "cites",
                            "footnote": fn_id,
                            "pages": fn["page_refs"],
                            "verified": fn["verified"]
                        })
                        break
        
        # Cross-reference edges
        for ref in cross_refs:
            graph["edges"].append({
                "from": ch_id,
                "to_ref": ref,
                "type": "references"
            })
        
        # Dependency edges
        for dep in frontmatter.get("depends_on", []):
            graph["edges"].append({
                "from": ch_id,
                "to": dep,
                "type": "depends_on"
            })
    
    # Write graph
    with open(output, "w") as f:
        json.dump(graph, f, indent=2, ensure_ascii=False)
    
    print(f"✅ Citation graph built: {len(graph['nodes'])} nodes, {len(graph['edges'])} edges → {output}")
    print(f"   {graph['stats']['total_chapters']} chapters, {graph['stats']['total_footnotes']} footnotes")
    print(f"   {graph['stats']['verified_claims']} verified, {graph['stats']['unverified_claims']} unverified")

if __name__ == "__main__":
    build_graph()
