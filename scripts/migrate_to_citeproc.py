#!/usr/bin/env python3
"""
Migrate inline [^N] footnotes to BibLaTeX [@citekey, p.X] citations.

Strategy:
1. Parse all footnote definitions [^N]: ... from each chapter
2. Match each definition to a citekey in references.bib
3. Extract location info (page, section, chapter)
4. Replace inline [^N] → [@citekey, p.X] in body
5. Remove all [^N]: ... definition blocks

Usage: python scripts/migrate_to_citeproc.py [--dry-run]
       python scripts/migrate_to_citeproc.py --commit   (actually edit files)
"""

import re
import sys
import yaml
from pathlib import Path
from collections import defaultdict

PROJECT = Path(__file__).resolve().parent.parent
CHAPTERS_DIR = PROJECT / "chapters"
BIB_PATH = PROJECT / "build" / "references.bib"

# ── Known author/title → citekey mapping (manually curated from references.bib) ──
# Format: (author_surname_lower, title_keyword_unique) → citekey
# These must be unique enough to avoid false matches.

CITEKEY_MAP = {
    # author → citekey (for short-form "Dawkins, *The Selfish Gene*" refs)
    ("alter", "irresistible"): "alter2017",
    ("ambedkar", "annihilation"): "ambedkar1936",
    ("arendt", "totalitarianism"): "arendt1951",
    ("arendt", "origins"): "arendt1951",
    ("aslan", "no god"): "aslan2005",
    ("baudrillard", "simulacra"): "baudrillard1981",
    ("borgmann", "technology"): "borgmann1984",
    ("chambers", "psalm"): "chambers2021",
    ("chang", "kicking"): "chang2002",
    ("herman", "manufacturing"): "herman1988",
    ("chomsky", "manufacturing"): "herman1988",
    ("dawkins", "selfish gene"): "dawkins1976",
    ("debord", "spectacle"): "debord1967",
    ("dalai", "beyond religion"): "xiv1998",
    ("dalai", "art of happiness"): "xiv1998",
    ("dalai lama", ""): "xiv1998",
    ("dennett", "intuition"): "dennett2013",
    ("easwaran", "upanishads"): "easwaran2010",
    ("eckhart", "complete works"): "eckhart",
    ("eckhart tolle", "power of now"): "tolle1997",
    ("tolle", "power of now"): "tolle1997",
    ("festinger", "cognitive dissonance"): "festinger1957",
    ("feuerbach", "essence"): "feuerbach2008",
    ("foucault", "discipline"): "foucault1975",
    ("frankl", "search for meaning"): "frankl1946",
    ("frank", "luxury fever"): "frank1999",
    ("freud", "future of an illusion"): "freud1927",
    ("fromm", "escape from freedom"): "fromm1941",
    ("fromm", "to have"): "fromm1976",
    ("gandhi", "experiments"): "gandhi1927",
    ("graeber", "debt"): "graeber2011",
    ("greenwald", "no place"): "greenwald2014",
    ("gutiérrez", "theology of liberation"): "gutierrez1971",
    ("haidt", "righteous mind"): "haidt2012",
    ("han", "psychopolitics"): "han2017",
    ("hanh", "living buddha"): "hanh1995",
    ("harris", "hijacking"): "harris2016",
    ("heschel", "prophets"): "heschel2001",
    ("huxley", "perennial philosophy"): "huxley1945",
    ("irvine", "guide to the good life"): "irvine2009",
    ("james", "principles of psychology"): "james1890",
    ("jappe", "debord"): "jappe1993",
    ("jung", "archetypes"): "jung1959",
    ("kahneman", "thinking"): "kahneman2011",
    ("kimmerer", "braiding sweetgrass"): "kimmerer2013",
    ("klein", "shock doctrine"): "klein2007",
    ("kunda", "motivated reasoning"): "kunda1990",
    ("kurzweil", "spiritual machines"): "kurzweil1999",
    ("laing", "politics of experience"): "laing1967",
    ("langdon winner", "whale"): "winner1986",
    ("lanier", "ten arguments"): "lanier2018",
    ("lao tzu", "tao te ching"): "tzu-400",
    ("laozi", ""): "tzu-400",
    ("lazzarato", "indebted man"): "lazzarato2011",
    ("lippmann", "public opinion"): "lippmann1922",
    ("luhmann", "reality"): "luhmann1996",
    ("lyotard", "postmodern"): "lyotard1979",
    ("mani", "poverty impedes"): "mani2013",
    ("mark", "attention span"): "mark2023",
    ("mazzucato", ""): "mazzucato2013",
    ("mcewen", "allostatic"): "mcewen2010",
    ("metzinger", "ego tunnel"): "metzinger2009",
    ("morozov", "net delusion"): "morozov2011",
    ("mullainathan", "scarcity"): "mullainathan2013",
    ("newport", "digital minimalism"): "newport2019",
    ("nietzsche", "antichrist"): "nietzsche1895",
    ("nietzsche", "ecce homo"): "nietzsche1908",
    ("odell", "how to do nothing"): "odell2019",
    ("orwell", "nineteen eighty"): "orwell1949",
    ("pariser", "filter bubble"): "pariser2011",
    ("patanjali", "yoga sutras"): "patanjali400",
    ("piketty", "capital in the twenty"): "piketty2013",
    ("piketty", "capital and ideology"): "piketty2020",
    ("pope francis", "laudato"): "francis2015",
    ("postman", "five things"): "postman1998",
    ("raichle", "default mode"): "raichle2015",
    ("rawls", "theory of justice"): "rawls1971",
    ("raworth", "doughnut"): "raworth2017",
    ("robinson", "ministry"): "robinson2020",
    ("rohr", "universal christ"): "rohr2019",
    ("rosa", "resonance"): "rosa2019",
    ("rumi", "selected poems"): "rumi1273",
    ("sagan", "demon-haunted"): "sagan1995",
    ("sandel", "tyranny of merit"): "sandel2020",
    ("seneca", "letters from a stoic"): "seneca",
    ("shariati", "religion"): "shariati1970",
    ("simon", "information-rich"): "simon1971",
    ("skinner", "schedules"): "skinner1957",
    ("tajfel", "intergroup"): "tajfel1970",
    ("thapar", "early india"): "thapar2002",
    ("thompson", "making"): "thompson1963",
    ("timsit", "manipulation"): "timsit2002",
    ("tolstoy", "kingdom of god"): "tolstoy1894",
    ("tufekci", "youtube"): "tufekci2018",
    ("aristotle", "nicomachean"): "aristotle",
    ("veblen", "leisure class"): "veblen1899",
    ("weil", "waiting for god"): "weil1951",
    ("wendell berry", "computer"): "berry1988",
    ("wilkinson", "spirit level"): "wilkinson2009",
    ("wu", "attention merchants"): "wu2016",
    ("Žižek", "sublime object"): "iek1989",
    ("žižek", "sublime object"): "iek1989",  # lowercase variant for fn_lower
    ("zizek", "sublime object"): "iek1989",  # ASCII fallback
    ("zuboff", "surveillance capitalism"): "zuboff2019",
    ("zuboff", "age of surveillance"): "zuboff2019",
    
    # Special cases
    ("heritage foundation", "project"): "foundation2023",
    ("heritage foundation", "mandate"): "foundation2023",
    ("pew research", ""): "pew2014",
    ("sean parker", ""): "parker2017",
    ("adapted from research", ""): None,  # self-reference, skip
    ("research notes for this book", ""): None,  # self-reference
    ("see chapter", "power of silence"): None,  # cross-reference within book
    ("malcolm x", "autobiography"): "malcolm1965",
    ("neihardt", "black elk"): "neihardt1932",
}

# ── Helper: match a footnote text to a citekey ──

def match_citekey(fn_text):
    """Given 'Richard Dawkins, *The Selfish Gene* (OUP, 1976), [p.171]', return citekey."""
    fn_lower = fn_text.lower().replace('“', '"').replace('”', '"').replace('‘', "'").replace('’', "'")
    
    # Try exact author+title combo
    for (author, title_frag), citekey in sorted(CITEKEY_MAP.items(), key=lambda x: -len(x[0][1])):
        if author and author not in fn_lower:
            continue
        if title_frag and title_frag not in fn_lower:
            continue
        # If both matched, we found it
        if author or title_frag:
            return citekey
    
    # Try with just author surname
    for (author, title_frag), citekey in CITEKEY_MAP.items():
        if author and author in fn_lower and not title_frag:
            return citekey
    
    return None

def extract_location(fn_text):
    """Extract page/chapter/section info from footnote text."""
    loc = ""
    
    # [p.171] or [p.171-172] or [p.171–172]
    m = re.search(r'\[p\.(\d+(?:[–\-\–]\d+)?)\]', fn_text)
    if m:
        loc = f"p. {m.group(1)}"
        return loc
    
    # Chapter N
    m = re.search(r'Chapter\s+(\d+[A-Za-z]?)', fn_text, re.IGNORECASE)
    if m:
        loc = f"ch. {m.group(1)}"
        return loc
    
    # Part N
    m = re.search(r'Part\s+(\d+[A-Za-z]?)', fn_text, re.IGNORECASE)
    if m:
        loc = f"pt. {m.group(1)}"
        return loc
    
    # Thesis N (Debord)
    m = re.search(r'Thesis\s+(\d+)', fn_text, re.IGNORECASE)
    if m:
        loc = f"thesis {m.group(1)}"
        return loc
    
    # pp. X-Y
    m = re.search(r'pp\.\s*(\d[\d\–\-\s]+)', fn_text)
    if m:
        loc = f"pp. {m.group(1).strip()}"
        return loc
    
    # §"Section Name"
    m = re.search(r'§\"([^\"]+)\"', fn_text)
    if m:
        loc = f"§{m.group(1)}"
        return loc
    
    return loc


def migrate_chapter(filepath, dry_run=True):
    """Migrate a single chapter file."""
    text = filepath.read_text()
    
    # Parse: find all [^N]: ... definitions
    fn_defs = {}
    for m in re.finditer(r'^\[(\^\d+)\]:\s*(.*?)(?=\n\[|\n\n|\Z)', text, re.MULTILINE | re.DOTALL):
        key = m.group(1)
        content = m.group(2).strip().replace('\n', ' ')
        # Clean up extra spaces
        content = re.sub(r'\s+', ' ', content)
        fn_defs[key] = content
    
    if not fn_defs:
        return None  # no footnotes
    
    # Build replacement map: [^1] → [@citekey, p.X]
    replacements = {}
    unmatched = []
    
    for key, content in fn_defs.items():
        citekey = match_citekey(content)
        if citekey is None:
            unmatched.append((key, content))
            continue
        loc = extract_location(content)
        if loc:
            replacements[key] = f"[@{citekey}, {loc}]"
        else:
            replacements[key] = f"[@{citekey}]"
    
    if dry_run:
        print(f"\n{'='*60}")
        print(f"  {filepath.name}")
        print(f"{'='*60}")
        for key, content in fn_defs.items():
            citekey = match_citekey(content)
            loc = extract_location(content)
            new = replacements.get(key, "???")
            status = "✓" if citekey else "✗"
            print(f"  {status} [^{key}] → {new}")
            print(f"     orig: {content[:100]}")
        if unmatched:
            print(f"\n  ⚠️  {len(unmatched)} UNMATCHED:")
            for key, content in unmatched:
                print(f"     [^{key}]: {content[:120]}")
    else:
        # Perform replacements in body
        original = text
        
        # First: replace inline [^N] in body with [@citekey, p.X]
        # We need to be careful: replace [^1] but NOT [^1]: definitions
        def replace_inline(m):
            fn_key = m.group(0)  # "[^1]"
            inner = m.group(1)   # "1"
            lookup = f"^{inner}"
            if lookup in replacements:
                return replacements[lookup]
            return fn_key
        
        # Replace inline footnotes in body (not the definitions)
        # Match [^N] that is NOT followed by ":"
        body = re.sub(r'\[\^(\d+)\](?!:)', replace_inline, original)
        
        # Remove all footnote definition blocks
        body = re.sub(r'\n\[\^\d+\]:.*?(?=\n\[\^|\n\n|\Z)', '', body, flags=re.DOTALL)
        
        # Remove trailing blank lines left by removal
        body = re.sub(r'\n{3,}', '\n\n', body)
        
        if body != original:
            filepath.write_text(body)
            print(f"  ✅ Migrated: {filepath.name} ({len(fn_defs)} footnotes)")
        
        return {
            "file": filepath.name,
            "total": len(fn_defs),
            "matched": len(replacements),
            "unmatched": len(unmatched),
            "unmatched_list": unmatched,
        }
    
    return {"file": filepath.name, "total": len(fn_defs), "matched": len(replacements), "unmatched": len(unmatched)}


def main():
    dry_run = "--commit" not in sys.argv
    mode = "DRY RUN" if dry_run else "MIGRATING"
    print(f"📋 Citeproc Migration — {mode}\n")
    
    chapter_files = sorted(CHAPTERS_DIR.glob("*.md"))
    results = []
    
    for fp in chapter_files:
        r = migrate_chapter(fp, dry_run=dry_run)
        if r:
            results.append(r)
    
    # Summary
    total_fn = sum(r["total"] for r in results)
    total_matched = sum(r["matched"] for r in results)
    total_unmatched = sum(r.get("unmatched", 0) for r in results)
    
    print(f"\n{'='*60}")
    print(f"  SUMMARY: {len(results)} files, {total_fn} footnotes")
    print(f"  Matched: {total_matched} | Unmatched: {total_unmatched}")
    
    if total_unmatched > 0:
        print(f"\n  ⚠️  Unmatched footnotes need manual attention")
    
    if not dry_run:
        print(f"\n  ✅ Migration complete. Run build to verify.")


if __name__ == "__main__":
    main()
