#!/usr/bin/env python3
"""
gen_bibliography.py — Generate references.bib from source metadata.

Reads individual metadata.yaml files (most reliable) and falls back to
index.yaml for word counts. Outputs a BibLaTeX file with unique citekeys
ready for pandoc --citeproc.

Usage: python scripts/gen_bibliography.py [--overwrite]
"""

import os
import re
import sys
import yaml
from pathlib import Path
from collections import defaultdict

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXTRACTED = PROJECT_ROOT / "sources" / "extracted"
INDEX_YAML = PROJECT_ROOT / "sources" / "index.yaml"
BIB_OUT = PROJECT_ROOT / "build" / "references.bib"

# ── Hardcoded corrections for sources where metadata is unreliable ──

KNOWN_TITLES = {
    # Directory name → (title, author, year)
    "alter-irresistible": ("Irresistible: The Rise of Addictive Technology and the Business of Keeping Us Hooked", "Adam Alter", 2017),
    "ambedkar-annihilation": ("Annihilation of Caste", "B.R. Ambedkar", 1936),
    "aslan-no-god-but-god": ("No god but God: The Origins, Evolution, and Future of Islam", "Reza Aslan", 2005),
    "baudrillard---simulacra-and-simulation": ("Simulacra and Simulation", "Jean Baudrillard", 1981),
    "black-elk-speaks": ("Black Elk Speaks", "John G. Neihardt", 1932),
    "chambers-psalm-wild-built": ("A Psalm for the Wild-Built", "Becky Chambers", 2021),
    "chang-kicking-away-ladder": ("Kicking Away the Ladder: Development Strategy in Historical Perspective", "Ha-Joon Chang", 2002),
    "chomsky-herman---manufacturing-consent": ("Manufacturing Consent: The Political Economy of the Mass Media", "Edward S. Herman and Noam Chomsky", 1988),
    "cloud-of-unknowing": ("The Cloud of Unknowing", "Anonymous", 1375),
    "dalai": ("The Art of Happiness", "Dalai Lama XIV", 1998),
    "dawkins---the-selfish-gene": ("The Selfish Gene", "Richard Dawkins", 1976),
    "easwaran-upanishads": ("Essence of the Upanishads", "Eknath Easwaran", 2010),
    "freud---future-of-an-illusion": ("The Future of an Illusion", "Sigmund Freud", 1927),
    "gandhi-experiments": ("The Story of My Experiments with Truth", "Mahatma Gandhi", 1927),
    "haidt---the-righteous-mind": ("The Righteous Mind: Why Good People Are Divided by Politics and Religion", "Jonathan Haidt", 2012),
    "hanh-living-buddha": ("Living Buddha, Living Christ", "Thich Nhat Hanh", 1995),
    "huxley---the-perennial-philosophy": ("The Perennial Philosophy", "Aldous Huxley", 1945),
    "jung-archetypes-collected-works": ("The Archetypes and the Collective Unconscious (Collected Works, Vol. 9)", "Carl Gustav Jung", 1959),
    "kahneman---thinking-fast-and-slow": ("Thinking, Fast and Slow", "Daniel Kahneman", 2011),
    "kimmerer---braiding-sweetgrass": ("Braiding Sweetgrass: Indigenous Wisdom, Scientific Knowledge, and the Teachings of Plants", "Robin Wall Kimmerer", 2013),
    "klein---the-shock-doctrine": ("The Shock Doctrine: The Rise of Disaster Capitalism", "Naomi Klein", 2007),
    "lao-tzu---tao-te-ching": ("Tao Te Ching", "Lao Tzu", -400),
    "malcolm-x-autobiography": ("The Autobiography of Malcolm X", "Malcolm X and Alex Haley", 1965),
    "morozov-net-delusion": ("The Net Delusion: The Dark Side of Internet Freedom", "Evgeny Morozov", 2011),
    "newport-digital-minimalism-scan": ("Digital Minimalism: Choosing a Focused Life in a Noisy World", "Cal Newport", 2019),
    "nietzsche---the-antichrist": ("The Antichrist", "Friedrich Nietzsche", 1895),
    "patanjali": ("The Yoga Sutras of Patanjali", "Patanjali", 400),
    "piketty-capital": ("Capital in the Twenty-First Century", "Thomas Piketty", 2013),
    "pope-francis---laudato-si": ("Laudato Si': On Care for Our Common Home", "Pope Francis", 2015),
    "project-2025---mandate-for-leadership": ("Mandate for Leadership: The Conservative Promise (Project 2025)", "The Heritage Foundation", 2023),
    "robinson-ministry-future": ("The Ministry for the Future", "Kim Stanley Robinson", 2020),
    "rohr": ("The Universal Christ: How a Forgotten Reality Can Change Everything We See, Hope For, and Believe", "Richard Rohr", 2019),
    "rohr-universal-christ": ("The Universal Christ: How a Forgotten Reality Can Change Everything We See, Hope For, and Believe", "Richard Rohr", 2019),
    "rumi": ("Selected Poems", "Jalal al-Din Rumi", 1273),
    "shariati": ("Religion vs. Religion", "Ali Shariati", 1970),
    "thapar-early-india": ("Early India: From the Origins to AD 1300", "Romila Thapar", 2002),
    "tolle---the-power-of-now": ("The Power of Now: A Guide to Spiritual Enlightenment", "Eckhart Tolle", 1997),
    "tolstoy---kingdom-of-god-is-within-you": ("The Kingdom of God Is Within You", "Leo Tolstoy", 1894),
    "wu-attention-merchants": ("The Attention Merchants: The Epic Scramble to Get Inside Our Heads", "Tim Wu", 2016),
    "zhuangzi---basic-writings-(watson)": ("Zhuangzi: Basic Writings", "Zhuangzi (trans. Burton Watson)", -300),
    "zizek-sublime-object": ("The Sublime Object of Ideology", "Slavoj Žižek", 1989),
    "frank-luxury-fever": ("Luxury Fever: Why Money Fails to Satisfy in an Era of Excess", "Robert H. Frank", 1999),
    "fromm-escape-from-freedom": ("Escape from Freedom", "Erich Fromm", 1941),
    "fromm-to-have-or-to-be": ("To Have or to Be?", "Erich Fromm", 1976),
    "han-psychopolitics": ("Psychopolitics: Neoliberalism and New Technologies of Power", "Byung-Chul Han", 2017),
    "huxley-brave-new-world-revised": ("Brave New World", "Aldous Huxley", 1932),
    "lippmann-public-opinion": ("Public Opinion", "Walter Lippmann", 1922),
    "orwell-1984": ("Nineteen Eighty-Four", "George Orwell", 1949),
    "rawls-theory-of-justice": ("A Theory of Justice", "John Rawls", 1971),
    "greenwald-no-place-to-hide": ("No Place to Hide: Edward Snowden, the NSA, and the U.S. Surveillance State", "Glenn Greenwald", 2014),
    "turkle-alone-together": ("Alone Together: Why We Expect More from Technology and Less from Each Other", "Sherry Turkle", 2011),
    "zuboff---age-of-surveillance-capitalism": ("The Age of Surveillance Capitalism", "Shoshana Zuboff", 2019),
}

def make_citekey(author, year):
    """Generate a citekey like 'zuboff2019' from author name."""
    # Extract surname: last word of first author
    surname = author.split(",")[0].split(" and ")[0].split(" & ")[0].strip()
    surname = surname.split()[-1].lower()
    # Remove diacritics/non-ASCII
    surname = re.sub(r'[^\x00-\x7F]', '', surname)
    surname = re.sub(r'[^a-z]', '', surname)
    if len(surname) < 2:
        surname = re.sub(r'[^a-zA-Z]', '', author.split()[0].lower())
    try:
        yr = int(year)
    except (ValueError, TypeError):
        yr = 0
    return f"{surname}{yr}"


def find_real_file(dirpath):
    """Find the extracted text file in a source directory."""
    for name in ["full.txt", "full.md"]:
        p = dirpath / name
        if p.exists() and p.stat().st_size > 100:
            return p
    return None


def safe_int(val):
    try:
        return int(val)
    except (ValueError, TypeError):
        return 0


# ── Main ──

def generate():
    # Load index.yaml for word counts
    index = {}
    if INDEX_YAML.exists():
        with open(INDEX_YAML) as f:
            idx = yaml.safe_load(f) or {}
            index = idx.get("sources", {})

    citekeys = defaultdict(list)  # citekey → [(dirname, title)]
    entries = []

    for d in sorted(os.listdir(EXTRACTED)):
        dirpath = EXTRACTED / d
        if not dirpath.is_dir():
            continue

        # Check for real content
        real_file = find_real_file(dirpath)
        if not real_file:
            continue
        word_count = len(real_file.read_text(encoding='utf-8', errors='replace').split())
        if word_count < 500:
            continue

        # 1. Try hardcoded lookup
        if d in KNOWN_TITLES:
            title, author, year = KNOWN_TITLES[d]
            pages = index.get(d, {}).get("pages", 0)
        else:
            # 2. Try metadata.yaml
            meta_path = dirpath / "metadata.yaml"
            if meta_path.exists():
                with open(meta_path) as f:
                    meta = yaml.safe_load(f) or {}
                author = meta.get("author", "Unknown")
                year = meta.get("year") or index.get(d, {}).get("year")
                title = meta.get("title", d)
                pages = meta.get("pages", 0)
            else:
                # 3. Fallback to index.yaml
                idx_entry = index.get(d, {})
                title = idx_entry.get("title", d)
                author = "Unknown"
                year = idx_entry.get("year")
                pages = idx_entry.get("pages", 0)

        if not year:
            year = 0

        citekey = make_citekey(author, year)
        citekeys[citekey].append(d)

        # Build BibLaTeX entry
        bib_type = "book"
        entry = f"""@book{{{citekey},
  author    = {{{author}}},
  title     = {{{title}}},
  year      = {{{year}}},
  publisher = {{}},
  note      = {{Extracted source — {word_count:,} words, {pages} pages. Directory: {d}}}
}}"""
        entries.append(entry)

    # Resolve duplicate citekeys with a/b suffixes
    resolved = []
    used = {}
    for entry in entries:
        m = re.match(r'@book\{(\w+),', entry)
        if m:
            key = m.group(1)
            if key in used:
                suffix = chr(ord('a') + used[key])
                entry = entry.replace(f"@book{{{key},", f"@book{{{key}{suffix},")
                used[key] += 1
            else:
                used[key] = 1
        resolved.append(entry)

    # Write
    BIB_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(BIB_OUT, "w") as f:
        f.write("% Auto-generated by gen_bibliography.py\n")
        f.write(f"% {len(resolved)} sources\n\n")
        f.write("\n\n".join(resolved))
        f.write("\n")

    print(f"✅ references.bib: {len(resolved)} entries → {BIB_OUT}")


if __name__ == "__main__":
    generate()
