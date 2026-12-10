"""
Sentence case for subtitles in capitals (Adrian, 8 Nov 2026: The Golden Voyage of Sinbad's
SRT was all in capitals, which is hard to read; road signs aren't in capitals for that reason).

Every line goes into lower case, then:
- the first word of each sentence gets a capital: at the start, after . ! ? (also across
  lines: a line that carries on a sentence keeps a small letter), after a dialogue dash
  ("- ") and at each row of a song (a row starting with a music note);
- "I" (and I'm, I'll, I've, I'd) is a capital;
- each word is written as it usually is in the middle of a sentence, from case_words.json:
  how often each word was seen in small letters, with a capital, or in capitals, in about
  390 properly written subtitle files (make_case_words.py). So London, Christmas, Mr, TV
  and OK come out right;
- names the list hasn't seen (Sinbad, Dione) can't be known: names() offers them, and
  the ones chosen keep their capital.
Tags (<i>, {\\an8}) are left as they are.
"""

import json
import os
import re
import sys
from collections import Counter

_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
# Before a name there's no "a" or "the" (a jackdaw, the anchorage).
_DETERMINERS = {"a", "an", "the", "my", "your", "his", "her", "its", "our", "their", "this", "that",
                "these", "those", "some", "any", "every", "each"}
ELLIPSIS_ENDS = False   # a row ending "..." carries on into the next (96.7% right against 96.4%: sentence_case_test.py)
_TAG = re.compile(r"<[^>]*>|\{[^}]*\}")
_ENDS = ".!?"
_NOTES = "♪♫#"
_I_FORMS = {"i", "i'm", "i'll", "i've", "i'd"}


def _table_path():
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "case_words.json")


_table = None


def table():
    """{word in small letters: [small, Capital, CAPITALS]}: how often each was seen mid-sentence."""
    global _table
    if _table is None:
        try:
            with open(_table_path(), encoding="utf-8") as fh:
                _table = json.load(fh)
        except (OSError, ValueError):
            _table = {}
    return _table


def capitals_share(raws):
    """How much of the lines' letters are capitals (0 to 1)."""
    letters = "".join(_TAG.sub("", r) for r in raws)
    up = sum(1 for ch in letters if ch.isupper())
    low = sum(1 for ch in letters if ch.islower())
    return up / (up + low) if up + low else 0.0


def _usual(word):
    """How the word is usually written mid-sentence: "london" -> "London", "tv" -> "TV",
    or None for small letters (or a word the list hasn't seen)."""
    counts = table().get(word)
    if not counts:
        return None
    small, cap, caps = counts
    total = small + cap + caps
    if total < 3:
        return None
    if caps > max(small, cap) and caps >= 0.6 * total and len(word) <= 5:
        return word.upper()
    if cap >= 0.75 * total:
        return word[0].upper() + word[1:]
    return None


def _base(word):
    """The word without 's (Sinbad's -> sinbad), in small letters."""
    w = word.lower()
    return w[:-2] if w.endswith("'s") else w


def names(raws, least=1):
    """Words in the lines that could be names: ones the list hasn't seen. Sound notes
    ([ Growls ]) are left out. [(word with a capital, count, example, likely)], the likely
    names first: used at least twice, never after "a" or "the", not a plural, and at least
    once on its own or by a comma or ! ? (Haroun!, my son, Haroun), as names are."""
    seen, example, alone, after_det = Counter(), {}, Counter(), Counter()
    known = table()
    for raw in raws:
        text = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", _TAG.sub("", raw))
        words = list(_WORD.finditer(text))
        for k, m in enumerate(words):
            w = _base(m.group())
            if len(w) < 2 or w in _I_FORMS:
                continue
            counts = known.get(w)
            if counts and sum(counts) >= 3:
                continue          # the list knows it: it's written as usual
            seen[w] += 1
            example.setdefault(w, _TAG.sub("", raw).replace("\n", " / ").strip())
            prev = words[k - 1].group().lower() if k else ""
            before = text[words[k - 1].end():m.start()] if k else text[:m.start()]
            after = text[m.end():m.end() + 1]
            if prev in _DETERMINERS and not any(ch in ",.!?" for ch in before):
                after_det[w] += 1
            if after in ",.!?-" and after or "," in before:
                alone[w] += 1
    out = []
    for w, n in seen.items():
        if n < least:
            continue
        likely = (n >= 2 and after_det[w] <= 0.1 * n and alone[w] > 0
                  and not (w.endswith("s") and not w.endswith("ss")))
        out.append((w[0].upper() + w[1:], n, example[w], likely))
    out.sort(key=lambda x: (not x[3], -x[1], x[0]))
    return out


def convert(raws, keep=()):
    """The lines (raw SRT text, in film order) in sentence case. keep: words to write with a
    capital wherever they are (names), in any case."""
    keep = {k.lower() for k in keep}
    out = []
    start = True      # the next word begins a sentence
    for raw in raws:
        rows = raw.split("\n")
        new_rows = []
        for row in rows:
            bare = _TAG.sub("", row).lstrip()
            if bare[:1] in _NOTES or bare.startswith("-") or bare.startswith("["):
                start = True
            new_rows.append(_row(row, keep, start))
            start = _ends_sentence(_TAG.sub("", row), start)
        out.append("\n".join(new_rows))
    return out


def _ends_sentence(text, was):
    """Whether the next row starts a sentence, after this one."""
    t = text.rstrip(" \t♪♫#\"'")
    if not t:
        return was
    if t[-1] in ")]":
        return True       # after a sound note, [ Shouting ], a new sentence
    if t.endswith("...") or t.endswith("…"):
        return ELLIPSIS_ENDS
    return t[-1] in _ENDS


def _row(row, keep, start):
    """One row: the text between tags in sentence case, the tags as they were."""
    parts = re.split(r"(<[^>]*>|\{[^}]*\})", row)
    state = {"start": start}
    for k, part in enumerate(parts):
        if k % 2 == 0 and part:
            parts[k] = _titles(_text(part, keep, state))
    return "".join(parts)


def _titles(text):
    """A title gets a capital before a name (Captain Sinbad, Miss Bennet), and when someone
    is called by it (Thank you, Captain. Yes, Papa!): a word written with a capital at least
    a third of the time, before a word with one, or between a comma and . ! ? or a comma."""
    def titled(word):
        counts = table().get(word)
        return bool(counts) and sum(counts) >= 3 and counts[1] >= 0.3 * sum(counts)

    def before_name(m):
        return (m.group(1)[0].upper() + m.group(1)[1:] + m.group(2)) if titled(m.group(1)) else m.group(0)

    def called(m):
        return (m.group(1) + m.group(2)[0].upper() + m.group(2)[1:]) if titled(m.group(2)) else m.group(0)
    text = re.sub(r"\b([a-z]+)(\s+(?!I\b)[A-Z][a-z])", before_name, text)
    return re.sub(r"(,\s+)([a-z]+)(?=\s*[.!?,]|\s*$)", called, text)


def _text(text, keep, state):
    pieces, last = [], 0
    for m in _WORD.finditer(text):
        between = text[last:m.start()]
        pieces.append(between)
        if any(ch in _ENDS + "[]()" for ch in between) or re.search(r"(^|\s)-\s", between):
            state["start"] = True       # a new sentence, a second speaker's dash, or a sound note
        word = m.group()
        lower = word.lower()
        base = _base(word)
        tail = lower[len(base):]
        if lower in _I_FORMS:
            new = "I" + lower[1:]
        elif base in keep:
            new = base[0].upper() + base[1:] + tail
        else:
            usual = _usual(base)
            new = (usual + tail) if usual else lower
            if state["start"]:
                new = new[0].upper() + new[1:]
        if state["start"] and not new[0].isupper():
            new = new[0].upper() + new[1:]
        pieces.append(new)
        state["start"] = False
        last = m.end()
    tail_text = text[last:]
    pieces.append(tail_text)
    return "".join(pieces)
