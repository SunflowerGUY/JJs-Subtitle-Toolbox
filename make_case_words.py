"""
Makes case_words.json for toolbox_case.py (Adrian, 8 Nov 2026): how each word is written in
the middle of a sentence (small letters, a Capital, or CAPITALS), counted over properly
written subtitle files. Files mostly in capitals are left out. Only counts are kept: no text.

    python make_case_words.py            (from the project folder)

Sources: the Developer Log's subtitle copies, the test subtitles, and Adrian's SRT folders.
"""

import glob
import json
import os
import re
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCES = [
    os.path.join(HERE, "DRIFT TESTING", "Developer Log", "Subtitles", "*.srt"),
    os.path.join(HERE, "DRIFT TESTING", "Test subtitles", "*.srt"),
    r"M:\VIDEOS\V-TEMP\Vid DOWNLOADS\_Movies for Conversion\_SUBTITLE FILES\*.srt",
    r"M:\VIDEOS\CINEMA MOVIES\*.srt",
]
OUT = os.path.join(HERE, "case_words.json")

_TIME = re.compile(r"^\s*\d+:\d\d:\d\d[,.]\d+\s*-->")
_TAG = re.compile(r"<[^>]*>|\{[^}]*\}")
_WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)*")


def rows_of(path):
    try:
        text = open(path, encoding="utf-8-sig", errors="replace").read()
    except OSError:
        return []
    out = []
    for line in text.replace("\r", "").split("\n"):
        line = line.strip()
        if not line or line.isdigit() or _TIME.match(line):
            continue
        out.append(_TAG.sub("", line))
    return out


def count(leave_out=()):
    """{word: [small, Capital, CAPITALS]} over the sources; leave_out: file names to skip (tests)."""
    counts = defaultdict(lambda: [0, 0, 0])
    used = skipped = 0
    seen = set()
    for pattern in SOURCES:
        for path in sorted(glob.glob(pattern)):
            if any(os.path.basename(path).lower().startswith(x.lower()) for x in leave_out):
                continue
            rows = rows_of(path)
            letters = "".join(rows)
            up = sum(ch.isupper() for ch in letters)
            low = sum(ch.islower() for ch in letters)
            if not rows or up + low == 0 or up / (up + low) > 0.4:
                skipped += 1
                continue
            key = (len(rows), rows[0] if rows else "", rows[-1] if rows else "")
            if key in seen:         # the same file kept twice
                continue
            seen.add(key)
            used += 1
            for row in rows:
                words = list(_WORD.finditer(row))
                for k, m in enumerate(words):
                    if k == 0:
                        continue    # a row's first word: a capital tells nothing
                    before = row[words[k - 1].end():m.start()]
                    if any(ch in ".!?:-\"" for ch in before):
                        continue    # a sentence's first word, or after a dash or a quote
                    w = m.group()
                    base = w[:-2] if w.lower().endswith("'s") else w
                    if base.isupper() and len(base) > 1:
                        kind = 2
                    elif base[0].isupper():
                        kind = 1
                    else:
                        kind = 0
                    counts[base.lower()][kind] += 1
    return {w: c for w, c in counts.items() if sum(c) >= 2}, used, skipped


def main():
    table, used, skipped = count()
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(table, fh, separators=(",", ":"), sort_keys=True)
    print(f"{used} files used, {skipped} left out (mostly capitals, or empty); "
          f"{len(table):,} words -> {OUT} ({os.path.getsize(OUT) // 1024} KB)")


if __name__ == "__main__":
    main()
