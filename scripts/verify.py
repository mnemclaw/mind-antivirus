#!/usr/bin/env python3
"""
verify.py — Forensic citation verifier.

For every footnote in the compiled manuscript:
  1. Extract source reference and page number from the footnote
  2. Find the surrounding claim/sentence in the chapter body
  3. Locate the source file and navigate to the claimed page
  4. Attempt to match the claim against the source text
  5. Report: VERIFIED / FUZZY / MISSING / PARAPHRASED / SKIP

Usage: python scripts/verify.py [--strict] [--verbose]
"""

import os
import re
import sys
import yaml
from pathlib import Path
from difflib import SequenceMatcher

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MANUSCRIPT = PROJECT_ROOT / "build" / "manuscript.md"
EXTRACTED = PROJECT_ROOT / "sources" / "extracted"
INDEX_YAML = PROJECT_ROOT / "sources" / "index.yaml"

# ── Source name → directory mapping ──
# Built from index.yaml to handle "Zuboff" → "zuboff---age-of-surveillance-capitalism"

def build_source_map():
    """Build a mapping from author surnames / short names to source directories."""
    smap = {}
    if INDEX_YAML.exists():
        with open(INDEX_YAML) as f:
            idx = yaml.safe_load(f) or {}
            for d, info in idx.get("sources", {}).items():
                title = (info.get("title") or d).lower()
                author = (info.get("author") or "").lower()
                # Key by directory name
                smap[d.lower()] = d
                # Key by author surname
                if author and author != "unknown":
                    surname = author.split()[-1].strip(".,")
                    if len(surname) > 2:
                        smap[surname] = d
                # Key by important title words
                for word in ["zuboff", "chomsky", "herman", "haidt", "kahneman",
                            "dawkins", "jung", "debord", "baudrillard", "freud",
                            "tolle", "kropotkin", "arendt", "metzinger",
                            "luhmann", "rosa", "wu", "lanier", "odell",
                            "newport", "kurzweil", "zizek", "raworth",
                            "piketty", "sandel", "stiglitz", "friedman",
                            "rodrik", "mazzucato", "banerjee", "heschel",
                            "merton", "feuerbach", "easwaran", "hanh",
                            "malcolm", "gandhi", "tyson", "rohr", "rumi",
                            "shariati", "tolstoy", "nietzsche", "lao",
                            "kimmerer", "klein", "morozov", "chambers",
                            "robinson", "bennett", "aslan", "thapar",
                            "dalai", "pope", "francis", "patanjali",
                            "zhuangzi", "chang", "guti", "eckhart"]:
                    if word in title or word in d.lower():
                        smap[word] = d
    return smap


def find_source_dir(ref_text, smap):
    """Given a footnote reference like 'Zuboff, p.352', find the source directory."""
    ref_lower = ref_text.lower()
    
    # Try each key in the map
    for key, d in sorted(smap.items(), key=lambda x: -len(x[0])):
        if key in ref_lower:
            return d
    
    return None


def extract_pages(ref_text):
    """Extract page numbers from a reference. Returns list of (int|None, str)."""
    # Match patterns: p.352, pp.12-15, p. 42, p.ix
    patterns = [
        r'p\.\s*(\d+)',           # p.352
        r'pp?\.\s*(\d+)[–-]\s*(\d+)',  # pp.12-15
        r'\[p\.(\d+)\]',            # [p.352]
    ]
    results = []
    for pat in patterns:
        for m in re.finditer(pat, ref_text):
            if len(m.groups()) == 1:
                results.append(int(m.group(1)))
            else:
                results.extend(range(int(m.group(1)), int(m.group(2)) + 1))
    return results


def extract_claim_text(manuscript_lines, fn_line_idx):
    """Find the claim/sentence that the footnote attaches to."""
    # Search backward from the footnote for the nearest body paragraph
    claim = []
    for i in range(fn_line_idx - 1, max(0, fn_line_idx - 20), -1):
        line = manuscript_lines[i]
        # Stop at headers or footnote sections
        if line.startswith('#') or line.startswith('[^'):
            break
        # Collect non-empty, non-separator lines
        stripped = line.strip()
        if stripped and not stripped.startswith('>') and not stripped.startswith('---'):
            claim.insert(0, stripped)
    
    joined = ' '.join(claim)
    # If too long, try to find the sentence containing the footnote marker
    fn_marker = re.search(r'\[\^\d+\]', joined)
    if fn_marker:
        # Find sentence boundaries around the marker
        pos = fn_marker.start()
        sentences = re.split(r'(?<=[.!?])\s+', joined)
        for s in sentences:
            if re.search(r'\[\^\d+\]', s):
                joined = s
                break
    
    # Clean: remove footnote markers
    cleaned = re.sub(r'\[\^\d+\]', '', joined).strip()
    return cleaned[:500]  # Cap at 500 chars


def search_source(source_file, claim, claimed_pages, tolerance=5):
    """Search a source file for the claim text near the claimed pages."""
    if not source_file or not source_file.exists():
        return "MISSING_FILE", None, None
    
    with open(source_file) as f:
        text = f.read()
    
    # Normalize for comparison
    def norm(s):
        return re.sub(r'\s+', ' ', s.lower()).strip()
    
    claim_norm = norm(claim)
    
    # Strategy 1: Search near claimed pages
    if claimed_pages:
        lines = text.split('\n')
        for pg in claimed_pages:
            # Find [p.PG] marker
            page_start = None
            page_end = None
            marker = f'[p.{pg}]'
            
            for i, line in enumerate(lines):
                if line.strip() == marker:
                    page_start = i
                elif page_start is not None and line.strip().startswith('[p.') and line.strip() != marker:
                    page_end = i
                    break
            
            if page_start is not None:
                if page_end is None:
                    page_end = min(page_start + 200, len(lines))
                
                # Search within page range
                page_text = '\n'.join(lines[page_start:page_end])
                page_norm = norm(page_text)
                
                # Exact substring match
                if claim_norm[:50] in page_norm:
                    return "VERIFIED", pg, 1.0
                
                # Check for key phrases (5+ consecutive words)
                words = claim_norm.split()
                if len(words) >= 5:
                    for i in range(len(words) - 4):
                        phrase = ' '.join(words[i:i+5])
                        if len(phrase) > 20 and phrase in page_norm:
                            return "VERIFIED", pg, 0.9
                
                # Fuzzy match on the full page text
                ratio = SequenceMatcher(None, claim_norm[:200], page_norm).ratio()
                if ratio > 0.6:
                    return "FUZZY", pg, ratio
                
                # Check nearby pages (±tolerance)
                for offset in range(1, tolerance + 1):
                    for delta in [offset, -offset]:
                        nearby = pg + delta
                        nearby_marker = f'[p.{nearby}]'
                        for i, line in enumerate(lines):
                            if line.strip() == nearby_marker:
                                nearby_text = '\n'.join(lines[i:min(i+200, len(lines))])
                                nearby_norm = norm(nearby_text)
                                if claim_norm[:50] in nearby_norm:
                                    return "FUZZY_PAGE", nearby, 1.0
                                words = claim_norm.split()
                                if len(words) >= 5:
                                    for j in range(len(words) - 4):
                                        phrase = ' '.join(words[j:j+5])
                                        if len(phrase) > 20 and phrase in nearby_norm:
                                            return "FUZZY_PAGE", nearby, 0.9
    
    # Strategy 2: Global search (no page anchor)
    if claim_norm[:50] in norm(text):
        return "FOUND_NO_PAGE", None, 1.0
    
    # Strategy 3: Key phrase global search
    words = claim_norm.split()
    if len(words) >= 8:
        for i in range(len(words) - 7):
            phrase = ' '.join(words[i:i+8])
            if len(phrase) > 30 and phrase in norm(text):
                return "FOUND_NO_PAGE", None, 0.8
    
    # Strategy 4: Check if it's a paraphrase (look for author name and key terms)
    key_terms = [w for w in claim_norm.split() if len(w) > 5 and w not in 
                 ('should', 'would', 'could', 'their', 'there', 'these', 'those', 'which', 'about')]
    if key_terms:
        hits = sum(1 for t in key_terms if t in norm(text))
        if hits >= 3:
            return "PARAPHRASED", None, hits / len(key_terms)
    
    return "MISSING", None, 0.0


def verify():
    if not MANUSCRIPT.exists():
        print("❌ No manuscript found. Run scripts/build.py first.")
        return
    
    smap = build_source_map()
    
    with open(MANUSCRIPT) as f:
        manuscript = f.read()
    
    lines = manuscript.split('\n')
    
    # Extract all footnotes
    footnotes = {}  # fn_id → text
    fn_lines = {}   # fn_id → line index
    body_refs = []  # (fn_id, claim, line_idx)
    
    for i, line in enumerate(lines):
        # Match footnote definitions: [^1]: ...
        m = re.match(r'^\[(\^?\w+)\]:\s*(.+)', line)
        if m:
            fn_id = m.group(1)
            fn_text = m.group(2)
            footnotes[fn_id] = fn_text
            fn_lines[fn_id] = i
    
    # Find footnote references in body text
    for i, line in enumerate(lines):
        if line.startswith('[') or line.startswith('#'):
            continue
        if line.startswith('>'):
            continue
        
        refs = re.findall(r'\[(\^\w+)\]', line)
        for ref in refs:
            if ref in footnotes:
                body_refs.append((ref, i))
    
    # Verify each
    results = []
    for fn_id, line_idx in body_refs:
        fn_text = footnotes.get(fn_id, "")
        if not fn_text:
            continue
        
        # Extract source and pages
        source_dir = find_source_dir(fn_text, smap)
        pages = extract_pages(fn_text)
        claim = extract_claim_text(lines, line_idx)
        
        if not source_dir:
            results.append(("NO_SRC", fn_id, fn_text[:80], claim[:60], 0, 0.0))
            continue
        
        source_file = None
        for ext in ['full.txt', 'full.md']:
            p = EXTRACTED / source_dir / ext
            if p.exists() and p.stat().st_size > 500:
                source_file = p
                break
        
        status, found_page, confidence = search_source(source_file, claim, pages)
        results.append((status, fn_id, fn_text[:80], claim[:80], found_page, confidence))
    
    # Report
    counts = {}
    for status, _, _, _, _, _ in results:
        counts[status] = counts.get(status, 0) + 1
    
    print(f"\n{'='*70}")
    print(f"  CITATION VERIFICATION REPORT")
    print(f"  Total footnotes checked: {len(results)}")
    print(f"{'='*70}\n")
    
    for status, count in sorted(counts.items()):
        emoji = {"VERIFIED": "✅", "FUZZY": "⚠️", "FUZZY_PAGE": "🔶",
                 "FOUND_NO_PAGE": "🔍", "PARAPHRASED": "📝",
                 "MISSING": "🔴", "MISSING_FILE": "💀", "NO_SRC": "❓"}.get(status, "⬜")
        pct = count / len(results) * 100
        print(f"  {emoji} {status:15s} {count:>4} ({pct:5.1f}%)")
    
    verbose = '--verbose' in sys.argv
    if verbose:
        print(f"\n{'='*70}")
        print(f"  DETAILED RESULTS")
        print(f"{'='*70}\n")
        for status, fn_id, fn_text, claim, found_page, conf in results:
            if status == "VERIFIED":
                continue
            print(f"  [{status}] {fn_id} page={found_page} conf={conf:.2f}")
            print(f"    FN: {fn_text}")
            print(f"    TX: {claim}")
            print()
    
    print(f"\n  Report complete. Use --verbose for detailed mismatch output.")


if __name__ == "__main__":
    verify()
