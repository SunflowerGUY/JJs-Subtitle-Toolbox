"""
Spell Check for the Subtitle Editor (Adrian, 12 Nov 2026: typos found by eye and fixed by hand).

check() reads every line's words (never the timing) and returns the words it doesn't know,
with where they are in the line and what they probably should be.

A word is known when it's in either of:
- pyspellchecker's English list (taken from film and TV subtitles, so "gonna", "ain't" and
  "milord" are in it), and
- case_words.json (words seen in about 390 properly written subtitle files: it brings in the
  British spellings the first list hasn't got, such as colour, realise and neighbour);
or in the user's own list (spelling_words.txt beside the app: "Add to Dictionary"), or
ignored for this film.

Only words that aren't real words are found: a typo that makes another word ("form" for
"from") isn't.
"""

import json
import os
import re
import sys

WORDS_FILE = "spelling_words.txt"

_TAG = re.compile(r"<[^>]*>|\{[^}]*\}")
# A word: letters, with apostrophes inside it (don't, o'clock). Hyphens split words.
_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")

_checker = None
_case_words = None


def _base_dir():
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def available():
    try:
        import spellchecker  # noqa: F401
        return True
    except ImportError:
        return False


def _load():
    global _checker, _case_words
    if _checker is None:
        from spellchecker import SpellChecker
        _checker = SpellChecker(language="en")
    if _case_words is None:
        try:
            with open(os.path.join(_base_dir(), "case_words.json"), encoding="utf-8") as fh:
                table = json.load(fh)
            # Seen at least twice, so a typo in one of the 390 files doesn't count as a word.
            _case_words = {w for w, counts in table.items() if sum(counts) >= 2}
        except (OSError, ValueError):
            _case_words = set()


def load_own(path):
    """The user's own words (one a line), in small letters."""
    try:
        with open(path, encoding="utf-8") as fh:
            return {ln.strip().lower() for ln in fh if ln.strip() and not ln.startswith("#")}
    except OSError:
        return set()


def add_own(path, word):
    """One word added to the user's own list (made if it isn't there yet)."""
    new = not os.path.exists(path)
    with open(path, "a", encoding="utf-8") as fh:
        if new:
            fh.write("# Subtitle Toolbox: words Spell Check knows (names and the like). One a line.\n")
        fh.write(word.strip() + "\n")


def _forms(word):
    """The ways a word may be in the lists: as it is, and without 's, a dropped g (goin') and so on."""
    w = word.lower().replace("’", "'")
    forms = [w]
    if w.endswith("'s"):
        forms.append(w[:-2])
    if w.endswith("s'"):
        forms.append(w[:-1])
    return forms


def known(word, own=(), ignore=()):
    _load()
    for w in _forms(word):
        if w in own or w in ignore or w in _case_words or w in _checker:
            return True
    return False


def words(raw):
    """(start, end, word) for each word in the line, leaving out tags such as <i> and {\\an8}."""
    found, pos = [], 0
    for m in _TAG.finditer(raw + "<>"):
        part = raw[pos:m.start()]
        for w in _WORD.finditer(part):
            found.append((pos + w.start(), pos + w.end(), w.group()))
        pos = m.end()
    return found


def _match_case(word, model):
    if model.isupper() and len(model) > 1:
        return word.upper()
    if model[:1].isupper():
        return word[:1].upper() + word[1:]
    return word


_all_words = None
_guessed = {}


def _candidates(w):
    """Words one letter-change away; if none, two. Done with set sums against every known
    word: about three times as quick as pyspellchecker's own candidates() (Adrian, 12 Nov 2026:
    Change took 6 s, with every word's suggestions worked out again each time)."""
    global _all_words
    if _all_words is None:
        _all_words = set(_checker.word_frequency.dictionary.keys()) | _case_words
    one = _checker.edit_distance_1(w)
    found = one & _all_words
    if found:
        return found
    two = set()
    for e in one:
        two |= _checker.edit_distance_1(e) & _all_words
    return two


def suggestions(word, most=6):
    """Likely right spellings, the most likely first, in the word's own capitals. Each word is
    worked out once: after that it's remembered."""
    _load()
    w = word.lower().replace("’", "'")
    if w not in _guessed:
        found = _candidates(w) if len(w) <= 20 else set()
        # No apostrophe made up for a word without one (Muchas isn't "Much's").
        found = {f for f in found if f != w and ("'" in w or "'" not in f)}
        _guessed[w] = sorted(found, key=lambda f: (-_checker.word_usage_frequency(f), f))[:most]
    return [_match_case(f, word) for f in _guessed[w]]


def guessed(word):
    """True when the word's suggestions are worked out already (so suggestions() is instant)."""
    return word.lower().replace("’", "'") in _guessed


def check(raws, own=(), ignore=()):
    """[{"line": n, "start", "end", "word"}] for each word not known, in line order."""
    _load()
    out = []
    for n, raw in enumerate(raws):
        for start, end, word in words(raw):
            if len(word) < 2:        # a single letter (I, a, an initial)
                continue
            if not known(word, own, ignore):
                out.append({"line": n, "start": start, "end": end, "word": word})
    return out
