"""Fine Timing for the Subtitle Toolbox's Automatic Timing Adjustments (Adrian, 6 Nov 2026):
each line moved onto the moment its first word is spoken, from Whisper's word times.

Measure Drift puts the lines right on the whole (an offset, a stretch, a cut), but leaves
each one a few tenths out, which Adrian then fixed line by line in Advanced Timing
Adjustments. Tested on the 262 lines he had placed by hand in Charade, Serendipity and
Catch Me If You Can (DRIFT TESTING\\Test scripts\\fine_whisper_test.py):

    within 0.2 s of where he put them: 26% after Measure Drift, 67% after Fine Timing
    typical error 0.43 s -> 0.14 s; 10% of lines further out than before
    All 369 lines of his partial Charade (to 32:20): 43-50% -> 62% within 0.2 s, about 1 in 5
    further out than before.

- words_from_segments(): Whisper's words with their times, from toolbox_whisper.transcribe.
- plan(): where each line should start, and how that was found.
- apply(): the lines moved there, in place, each keeping its length; never over a neighbour.
"""

import difflib
import re

import numpy as np

# Adrian puts a line this long after Whisper's time for its first word: 0.21-0.28 s on the
# lines he dragged in three films; 0.17 s best fits all 369 lines of his partial Charade
# (to 32:20, 6 Nov 2026), whose lines he left alone too. 0.20 is between the two.
LEAD = 0.20
NEARBY = 8          # lines either side whose moves say where an unheard line goes
MIN_NEARBY = 3      # ... and how many of them must have been heard
MAX_MOVE = 2.0      # a line's first word further than this from it is another line's
MIN_SHARE = 0.5     # at least half a line's words must have been heard, in order
GAP = 0.083         # 2 frames between one line and the next
SHORTEST = 0.5      # a line cut short by the next one keeps at least this long

# what each kind of move is called (plan()'s "how")
HEARD, NEIGHBOURS, KEPT, SOUND = "heard", "neighbours", "kept", "sound"


def _norm(word):
    return re.sub(r"[^a-z0-9']+", "", word.lower()).strip("'")


def _words(text):
    return [w for w in (_norm(x) for x in re.sub(r"<[^>]*>|\{[^}]*\}", " ", text).split()) if w]


def is_sound(text):
    """A line that describes a sound or music, not words spoken: "[door slams]", "(LAUGHS)",
    "♪ ... ♪". Whisper has nothing to say about these, so they move with their neighbours."""
    t = re.sub(r"<[^>]*>|\{[^}]*\}", "", text).strip()
    return bool(re.fullmatch(r"[\[(].*[\])]", t, re.S) or re.fullmatch(r"[♪♫#\s]*", t)
                or (t.startswith(("♪", "♫")) and t.endswith(("♪", "♫"))))


def words_from_segments(segments):
    """[{"w", "s", "e"}]: every word Whisper heard, with its times, in order."""
    return [{"w": w["word"], "s": float(w["start"]), "e": float(w["end"])}
            for seg in segments for w in (seg.get("words") or [])]


def plan(cues, words, lead=LEAD):
    """Where each line should start: [(new start, how)], times as `cues` (dicts with start
    and words, in film time) and `words` (words_from_segments) are.

    The lines' words are matched, in order, to the words Whisper heard. A line whose first
    word was heard (and half its words) starts `lead` after it ("heard"). A line that wasn't
    moves as the heard lines around it did, on the median ("neighbours"), if enough of them
    were; otherwise it stays ("kept"). Sound descriptions only ever move with their neighbours."""
    owner, first_of, flat = [], {}, []
    for i, c in enumerate(cues):
        ws = _words(c["words"])
        if ws and not is_sound(c["words"]):
            first_of[len(flat)] = i
        for w in ws:
            flat.append(w)
            owner.append(i)
    heard_words = [_norm(w["w"]) for w in words]
    sm = difflib.SequenceMatcher(None, flat, heard_words, autojunk=False)
    count = np.zeros(len(cues))
    first = {}
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            a, b = blk.a + k, blk.b + k
            count[owner[a]] += 1
            if a in first_of:
                first[first_of[a]] = words[b]["s"]
    move = np.full(len(cues), np.nan)
    for i, c in enumerate(cues):
        if i in first and count[i] >= MIN_SHARE * max(1, len(_words(c["words"]))):
            m = first[i] + lead - c["start"]
            if abs(m) <= MAX_MOVE:
                move[i] = m
    out = []
    for i, c in enumerate(cues):
        if not np.isnan(move[i]):
            out.append((c["start"] + float(move[i]), HEARD))
            continue
        near = move[max(0, i - NEARBY):i + NEARBY + 1]
        near = near[~np.isnan(near)]
        how = SOUND if is_sound(c["words"]) else NEIGHBOURS
        if len(near) >= MIN_NEARBY:
            out.append((c["start"] + float(np.median(near)), how))
        else:
            out.append((c["start"], KEPT))
    return out


def apply(cues, starts, gap=GAP, shortest=SHORTEST):
    """Each line moved to its new start (`starts`, as the cues' own times), keeping its
    length, in place. A line never starts before the one in front of it (it stays put
    instead, or goes just after it), and a line that would run into the next one ends
    `gap` before it (keeping at least `shortest`). Returns how many lines moved."""
    moved = 0
    prev_start = -1e9
    for c, new in zip(cues, starts):
        if new < prev_start + shortest:
            new = c["start"] if c["start"] >= prev_start + shortest else prev_start + shortest
        if abs(new - c["start"]) > 1e-4:
            moved += 1
        length = c["end"] - c["start"]
        c["start"], c["end"] = new, new + length
        prev_start = new
    for c, nxt in zip(cues, cues[1:]):
        if c["end"] > nxt["start"] - gap:
            c["end"] = max(c["start"] + min(shortest, nxt["start"] - c["start"]), nxt["start"] - gap)
    return moved


def summary(how):
    """{"heard": n, "neighbours": n, "kept": n, "sound": n} from plan()'s hows."""
    out = {HEARD: 0, NEIGHBOURS: 0, KEPT: 0, SOUND: 0}
    for h in how:
        out[h] += 1
    return out
