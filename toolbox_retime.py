"""
Retime the online file, for the Subtitle Toolbox's Cross-check card (v0.12, 29 Nov 2026).

For a downloaded SRT made for a different edit of the film (The Sapphires): its words and
line breaks are kept, and its times come from a Whisper transcription of this copy.

1. Match: runs of words that appear once in each file, starting an online line, say how
   far that line is out.
2. Sections: neighbouring matches that agree make a stretch with one shift. Between
   stretches the film or the subtitles have something the other hasn't.
3. Place: every online line takes one stretch's shift (or is left out), choosing what
   puts its words where Whisper heard them, with as few changes of shift as will do and
   no line on top of another.
4. Fill: speech Whisper heard that no placed line covers gets Whisper's own line.

Nothing here saves a file: the Toolbox shows the lines for review first.
"""

import re
import math
import bisect
from statistics import median

import toolbox_crosscheck as cc
from toolbox_drift import FRAME_RATES

RUN = 4             # words in a matching run (3 if the files hardly agree at 4)
SAME = 1.2          # matches this close (s) belong to one stretch
MIN_STRETCH = 3     # matches that make a stretch
MIN_MATCHES = 12    # fewer matches in stretches than this, or...
MIN_SHARE = 0.08    # ...than this share of the online lines: refuse
SWITCH = 0.8        # what changing shift costs, against 1.0 for a line heard in full
PLACED = 0.3        # what placing a line at all is worth
NEAR = 1.5          # a word counts as heard this far (s) outside the line
OVERLAP = 0.5       # a line may start this long (s) before the one before ends, at a join
MAX_SKIP = 120      # the most lines left out in a row
STRAY_REACH = 45.0  # a lone match's shift is only offered this close (s) to it
AD = re.compile(r"www\.|https?:|\.(?:com|org|net)\b|opensubtitles|addic7ed|subscene|yify", re.I)


class RetimeError(ValueError):
    pass


def _words(text):
    """Spoken words, each with where it starts (0..1) through the line's text. A lone "j"
    is how OCR reads a music note."""
    t = cc.speech(text)
    out = []
    for m in re.finditer(r"[A-Za-z0-9']+", t):
        w = m.group().lower().strip("'")
        if w and w != "j":
            out.append((w, m.start() / max(len(t), 1)))
    return out


def _flat(cues):
    """(word, time, line, first word of its line?) for every word, in file order."""
    out = []
    for i, (s, e, text) in enumerate(cues):
        for n, (w, at) in enumerate(_words(text)):
            out.append((w, s if n == 0 else s + (e - s) * at, i, n == 0))
    return out


def _matches(online, trans, run):
    """[(online time, film time)] for runs of words found once in each, starting an online line."""
    def runs(flat):
        found = {}
        for i in range(len(flat) - run + 1):
            found.setdefault(tuple(x[0] for x in flat[i:i + run]), []).append(i)
        return found
    a, b = runs(online), runs(trans)
    out = []
    for key, at in a.items():
        there = b.get(key)
        if len(at) == 1 and there and len(there) == 1 and online[at[0]][3]:
            out.append((online[at[0]][1], trans[there[0]][1]))
    return sorted(out)


def _stretches(matches, rate):
    groups = []
    for s, f in matches:
        r = f - rate * s
        if groups and abs(r - median(groups[-1]["r"][-8:])) < SAME:
            groups[-1]["r"].append(r)
            groups[-1]["s"].append(s)
        else:
            groups.append({"r": [r], "s": [s]})
    merged = []
    for g in (g for g in groups if len(g["r"]) >= MIN_STRETCH):
        if merged and abs(median(g["r"]) - median(merged[-1]["r"])) < 0.7:
            merged[-1]["r"] += g["r"]
            merged[-1]["s"] += g["s"]
        else:
            merged.append(g)
    return merged


def _best_rate(matches):
    """1, or the frame-rate ratio that holds the stretches together best."""
    def worth(rate):
        found = _stretches(matches, rate)
        spread = sum(abs(r - median(g["r"])) for g in found for r in g["r"])
        return sum(len(g["r"]) for g in found) - 2 * len(found) - spread
    rates = [1.0] + [b for b, _ in FRAME_RATES]
    return max(rates, key=worth)


def _shifts(matches, stretches, rate):
    """The shifts on offer: [{"c", "s" (where it was seen), "stray"}]."""
    out = [{"c": median(g["r"]), "s": sorted(g["s"]), "stray": False} for g in stretches]
    held = {s for g in stretches for s in g["s"]}
    for s, f in matches:
        if s not in held:
            out.append({"c": f - rate * s, "s": [s], "stray": True})
    return out


def _distance(seen, s):
    i = bisect.bisect_left(seen, s)
    return min(abs(seen[j] - s) for j in (i - 1, i) if 0 <= j < len(seen))


def _place(online, trans_flat, shifts, rate):
    """{online line: shift number} for the lines that get a place."""
    heard = sorted((t, w) for w, t, _, _ in trans_flat)
    times = [t for t, _ in heard]
    solid = [k for k, c in enumerate(shifts) if not c["stray"]]
    options = []        # per line: {shift number: (value, start, end)}
    for s, e, text in online:
        words = {w for w, _ in _words(text)}
        offer = {k for k, c in enumerate(shifts) if _distance(c["s"], s) <= (STRAY_REACH if c["stray"] else 300)}
        before = [k for k in solid if shifts[k]["s"][0] <= s]
        after = [k for k in solid if shifts[k]["s"][-1] >= s]
        if before:
            offer.add(max(before, key=lambda k: shifts[k]["s"][-1]))
        if after:
            offer.add(min(after, key=lambda k: shifts[k]["s"][0]))
        row = {}
        for k in offer:
            c = shifts[k]
            start, end = rate * s + c["c"], rate * e + c["c"]
            if start < 0 or AD.search(text):
                continue
            share = 0.0
            if words:
                lo = bisect.bisect_left(times, start - NEAR)
                hi = bisect.bisect_right(times, end + NEAR)
                share = len(words & {w for _, w in heard[lo:hi]}) / len(words)
            # With nothing to hear (a song, a mumble), the shift seen nearest wins.
            bonus = -0.05 if c["stray"] else 0.05 * math.exp(-_distance(c["s"], s) / 60)
            row[k] = (PLACED + share + bonus, start, end)
        options.append(row)

    best = []           # per line: {shift: (total with this line placed last, (line, shift) before)}
    for i, row in enumerate(options):
        here = {}
        for k, (value, start, _end) in row.items():
            total, back = value, None
            for j in range(i - 1, max(-1, i - MAX_SKIP - 1), -1):
                for k2, (t2, _) in best[j].items():
                    _v, start2, end2 = options[j][k2]
                    same = abs(shifts[k]["c"] - shifts[k2]["c"]) < 0.05
                    if not same and (start < end2 - OVERLAP or start <= start2):
                        continue
                    got = t2 + value - (0 if same else SWITCH)
                    if got > total:
                        total, back = got, (j, k2)
            here[k] = (total, back)
        best.append(here)

    ends = [(t, i, k) for i, row in enumerate(best) for k, (t, _) in row.items()]
    if not ends:
        return {}
    _t, i, k = max(ends)
    chosen = {}
    at = (i, k)
    while at:
        chosen[at[0]] = at[1]
        at = best[at[0]][at[1]][1]
    return chosen


def _heard_between(trans_flat, times, start, end):
    lo = bisect.bisect_left(times, start - 0.3)
    hi = bisect.bisect_right(times, end + 0.3)
    return " ".join(w for w, _, _, _ in trans_flat[lo:hi])


def _fills(trans, placed):
    """Whisper's lines for speech no placed line covers: [(start, end, text)]."""
    placed = sorted(placed)
    starts = [p[0] for p in placed]
    out, last = [], None
    for s, e, text in trans:
        words = [w for w, _ in _words(text)]
        if len(words) < 2:
            continue
        i = bisect.bisect_right(starts, e)
        near = placed[max(0, i - 12): i + 4]
        covered = sum(max(0.0, min(e, b) - max(s, a)) for a, b, _ in near)
        if covered > 0.3 * max(e - s, 0.1):
            continue
        said = {w for a, b, t in near if a < e + 5 and b > s - 5 for w, _ in _words(t)}
        if sum(w in said for w in words) >= 0.6 * len(words):
            continue        # already there, a little early or late
        if words == last:
            continue        # Whisper repeating itself over music
        last = words
        # Kept clear of the placed lines either side.
        for a, b, _ in near:
            if a <= s < b:
                s = b + 0.04
            if s < a < e:
                e = a - 0.04
        if e - s >= 0.4:
            out.append((s, e, text))
    return out


def retime(online_text, trans_text, fill=True):
    """Retime the online SRT text to the film, using the transcribed SRT text.

    Returns a dict:
      lines: in film order: {"start", "end", "new" (the words), "trans" (what Whisper heard
             then), "status": "retimed", "filled" (Whisper's line) or "dropped" (no place
             found: not saved; its "start" is roughly where it would have been), "was" (the
             online file's start, None for a filled line), "shift"}.
      rate: the frame-rate ratio used (1.0 for none).
      sections: [(film time it starts, shift in s, lines)], in film order.
      matches, online_lines.
    """
    online, _ = cc.read_srt_text(online_text)
    trans, _ = cc.read_srt_text(trans_text)
    if not trans:
        raise RetimeError("No lines were found in the transcribed SRT.")
    if not online:
        raise RetimeError("No lines were found in the online SRT.")
    for c in online:    # no blank or padded rows, or an untouched line reads as edited
        c[2] = "\n".join(row.strip() for row in c[2].split("\n") if row.strip())
    online = [c for c in online if c[2]]
    online.sort(key=lambda c: c[0])
    trans.sort(key=lambda c: c[0])
    a, b = _flat(online), _flat(trans)
    matches = _matches(a, b, RUN)
    if len(matches) < 3 * MIN_MATCHES:
        matches = max(matches, _matches(a, b, RUN - 1), key=len)
    rate = _best_rate(matches)
    stretches = _stretches(matches, rate)
    held = sum(len(g["r"]) for g in stretches)
    if held < max(MIN_MATCHES, MIN_SHARE * len(online)):
        raise RetimeError(f"Too few words match to place the lines ({held} places agree, in {len(online):,} "
                          "lines). Are the two files for the same film, in the same language? "
                          "Correct Whisper's Words may still help.")
    shifts = _shifts(matches, stretches, rate)
    chosen = _place(online, b, shifts, rate)

    times = [x[1] for x in b]
    lines, placed, shift_before = [], [], 0.0
    for i, (s, e, text) in enumerate(online):
        k = chosen.get(i)
        if k is None:
            lines.append({"start": max(0.0, rate * s + shift_before), "end": max(0.0, rate * e + shift_before),
                          "new": text, "trans": "", "status": "dropped", "was": s, "shift": None})
            continue
        shift_before = shift = shifts[k]["c"]
        start, end = rate * s + shift, rate * e + shift
        placed.append((start, end, text))
        lines.append({"start": start, "end": end, "new": text, "trans": _heard_between(b, times, start, end),
                      "status": "retimed", "was": s, "shift": shift})
    if fill:
        for s, e, text in _fills(trans, placed):
            lines.append({"start": s, "end": e, "new": text, "trans": " ".join(w for w, _ in _words(text)),
                          "status": "filled", "was": None, "shift": None})
    lines.sort(key=lambda x: (x["start"], x["status"] == "dropped"))

    sections = []
    for line in lines:
        if line["status"] != "retimed":
            continue
        if sections and abs(sections[-1][1] - line["shift"]) < 0.05:
            sections[-1][2] += 1
        else:
            sections.append([line["start"], line["shift"], 1])
    return {"lines": lines, "rate": rate, "sections": [tuple(x) for x in sections],
            "matches": held, "online_lines": len(online)}


def _stamp(seconds):
    ms = max(0, int(round(seconds * 1000)))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def build_retimed(lines, deleted=()):
    """The retimed SRT's text, without the left-out lines or those at the positions in
    `deleted`. A line stops before the next one starts. CRLF line ends."""
    kept = [x for i, x in enumerate(lines) if i not in deleted and x["status"] != "dropped"]
    blocks = []
    for n, line in enumerate(kept):
        start, end = line["start"], line["end"]
        if n + 1 < len(kept):
            end = max(start + 0.2, min(end, kept[n + 1]["start"] - 0.04))
        words = line["new"].replace("\n", "\r\n")
        blocks.append(f"{n + 1}\r\n{_stamp(start)} --> {_stamp(end)}\r\n{words}")
    return "\r\n\r\n".join(blocks) + "\r\n\r\n"
