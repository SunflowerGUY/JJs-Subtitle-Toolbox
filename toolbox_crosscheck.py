"""
Cross-check, for the Subtitle Toolbox's Cross-check Workspace.

Corrects the words of a transcribed SRT (made by Whisper from the film's own
sound) from an online copy of the film's subtitles. Adrian's rules:

- The transcribed time codes are always right. Never move one.
- Never add or remove lines.
- Only fix words: spelling and transcription mistakes ("Miss Goldstead" -> "Miss Gulch").
- Where the online copy has nothing to match a line, keep the transcribed words.
- Check at the end: every "-->" line must be identical to the transcribed file.

The matching is retext_srt.py from "Cross-check scripts (30 Oct 2026)", with
its helpers from fix_case.py and merge_srt.py, unchanged apart from being a
function that returns the lines (so the Toolbox can show them for review)
instead of writing a file. Don't use merge_srt.py's own main(): it retimes the
online file, which Adrian rejected.
"""

import re
import bisect
import difflib
import statistics
from collections import Counter

TS = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")
BIG_GAP = 6  # transcribed words with no online match: keep them if a run this long


# ---------------------------------------------------------------- reading (merge_srt.py)

def read_srt_text(text):
    """[[start, end, text], ...] and the "-->" line of each, exactly as written."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    cues, stamps = [], []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.split("\n")
        for i, line in enumerate(lines):
            m = TS.search(line)
            if m:
                g = [int(x) for x in m.groups()]
                s = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 10 ** len(m.group(4))
                e = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 10 ** len(m.group(8))
                cues.append([s, e, "\n".join(lines[i + 1:])])
                stamps.append(line.strip())
                break
    return cues, stamps


def speech(text):
    """Spoken words only: no [SOUND] tags, NAME: labels, tags or dashes."""
    t = re.sub(r"\[[^\]]*\]", " ", text)
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"\b[A-Z][A-Z0-9 .'-]*[A-Z0-9]:", " ", t)
    return t


def words(text):
    """(normalised word, position 0..1 through the cue text)."""
    t = speech(text)
    out = []
    for m in re.finditer(r"[A-Za-z0-9']+", t):
        w = m.group().lower().strip("'")
        if w:
            out.append((w, (m.start() + m.end()) / 2 / max(len(t), 1)))
    return out


def wrap(text, limit=42):
    """Split a single over-long line into two balanced lines."""
    if "\n" in text or len(text) <= limit:
        return text
    spaces = [i for i, ch in enumerate(text) if ch == " "]
    if not spaces:
        return text
    cut = min(spaces, key=lambda i: abs(i - len(text) / 2))
    return text[:cut] + "\n" + text[cut + 1:]


# ---------------------------------------------------------------- capitals (fix_case.py)

WORD = re.compile(r"[A-Za-z][A-Za-z']*")
ENDS = re.compile(r"""[.?!:]["')]*$""")
I_WORDS = {"i", "i'm", "i'll", "i've", "i'd"}


def learn_names(cues):
    """Words the transcription capitalises mid-sentence more often than not."""
    cap, low = Counter(), Counter()
    for _, _, txt in cues:
        prev = "."
        for m in re.finditer(r"\S+", txt.replace("\n", " ")):
            tok = m.group()
            w = WORD.search(tok)
            if w and not ENDS.search(prev) and w.start() == 0:
                word = w.group()
                (cap if word[0].isupper() else low)[word.lower()] += 1
            prev = tok
    # "miss" is only a title before a name; handled in fix_text.
    return {w for w in cap if cap[w] >= 2 and cap[w] > low[w] and w not in I_WORDS | {"miss"}}


# Tags such as <i>, </i>, <font ...> and {\an8}. The capital fixes skip them (Adrian,
# 31 Oct 2026): the "i" of "<i>" was made "I", so every italic line came out "corrected".
TAG = re.compile(r"<[^>]*>|\{[^}]*\}")
HIDDEN = ""   # stands in for a tag while the words are fixed


def fix_text(txt, names, cue_start_lower):
    lines = txt.split("\n")
    out = []
    plain = []   # the lines with their tags hidden, to tell where sentences end
    for li, line in enumerate(lines):
        tags = []
        line = TAG.sub(lambda m: tags.append(m.group()) or HIDDEN, line)

        def word_fix(m):
            word = m.group()
            low = word.lower()
            if low in names or low in I_WORDS:
                return word[0].upper() + word[1:]
            return word
        line = WORD.sub(word_fix, line)
        # First word of a line that carries on a sentence goes lower case.
        carries_on = cue_start_lower if li == 0 else not ENDS.search(plain[-1].replace(HIDDEN, "").rstrip())
        m = WORD.search(line)
        # A line that starts with a tag keeps its capital, as before tags were hidden:
        # sung lines in italics have no full stops, and each starts with a capital.
        if carries_on and m and m.start() <= 1 and not line.startswith(HIDDEN):
            low = m.group().lower()
            acronym = len(m.group()) > 1 and m.group().isupper()
            if low not in names and low not in I_WORDS and not acronym:
                line = line[:m.start()] + m.group()[0].lower() + line[m.start() + 1:]
        line = re.sub(r"\bmiss (?=[A-Z])", "Miss ", line)
        # A name after a title: "Colonel forsythe" -> "Colonel Forsythe".
        line = re.sub(r"\b((?:Mr\.|Mrs\.|Miss|Lady|Lord|Sir|Dr\.) )([a-z])",
                      lambda m: m.group(1) + m.group(2).upper(), line)
        plain.append(line)
        hidden = iter(tags)
        out.append(re.sub(HIDDEN, lambda _m: next(hidden), line))
    return "\n".join(out)


# ---------------------------------------------------------------- matching (retext_srt.py)

def tokens(cues):
    """Online text as (token, cue index, [normalised words]) in order."""
    out = []
    for ci, (_, _, txt) in enumerate(cues):
        for tok in txt.split():
            out.append((tok, ci, [w for w, _ in words(tok)]))
    return out


_sim = {}


def similar(a, b):
    """0..1 look-alike score; words with different first letters need 0.67."""
    if (a, b) not in _sim:
        r = difflib.SequenceMatcher(None, a, b).ratio()
        _sim[a, b] = r if a[:1] == b[:1] or r >= 0.67 else 0.0
    return _sim[a, b]


def fuzzy_pairs(a, b, threshold=0.5):
    """In-order pairs (i, j) of look-alike words, best total similarity."""
    n, m = len(a), len(b)
    if n * m > 4_000_000:
        return []
    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        row, up = dp[i], dp[i - 1]
        for j in range(1, m + 1):
            best = row[j - 1] if row[j - 1] > up[j] else up[j]
            s = similar(a[i - 1], b[j - 1])
            if s >= threshold and up[j - 1] + s > best:
                best = up[j - 1] + s
            row[j] = best
    out, i, j = [], n, m
    while i and j:
        s = similar(a[i - 1], b[j - 1])
        if s >= threshold and abs(dp[i][j] - (dp[i - 1][j - 1] + s)) < 1e-9:
            out.append((i - 1, j - 1)); i -= 1; j -= 1
        elif dp[i][j] == dp[i - 1][j]:
            i -= 1
        else:
            j -= 1
    return out[::-1]


def cross_check(online_text, trans_text):
    """Cross-check the transcribed SRT text against the online SRT text.

    Returns a dict:
      lines: one per transcribed line, in order: {"stamp" (its "-->" line, as
             written), "start", "end", "trans" (its words), "new" (the corrected
             words), "status": "corrected", "same" or "kept"}. "kept" is a line the
             online copy had nothing to match, so its transcribed words stay.
      online_words, left_out: the online words, and how many were left out (no
             transcribed line near them: the transcriber never heard them).
    """
    online, _ = read_srt_text(online_text)
    trans, stamps = read_srt_text(trans_text)
    if not trans:
        raise ValueError("No lines were found in the transcribed SRT.")
    if not online:
        raise ValueError("No lines were found in the online SRT.")

    # Speech only: drop [SOUND] tags, NAME: labels, music notes and dialogue dashes.
    # Font and other formatting tags go too, keeping only italic, bold and underline
    # (Adrian, 2 Nov 2026: Autumn Leaves' <font face="Open Sans" size="72"> was split at
    # its spaces into "words", and a corrected line began 'Sans" size="72">Picked up').
    for c in online:
        t = re.sub(r"<(?!/?[ibu]>)[^>]*>|\{[^}]*\}", "", c[2], flags=re.I)
        t = re.sub(r"\[[^\]]*\]|\([A-Z ]+\)|♪", " ", t)
        t = re.sub(r"\b[A-Z][A-Z0-9 .'-]*[A-Z0-9]:", " ", t)
        t = re.sub(r"(?m)^\s*-\s*", "", t)
        c[2] = "\n".join(re.sub(r"\s+", " ", ln).strip() for ln in t.split("\n") if ln.strip())

    # Tidy the online text first: lost pound sign, line-start capitals, names.
    names, prev = learn_names(trans), "."
    # A word that follows a rank twice or more is a surname ("colonel forsythe").
    flat = " ".join(c[2] for c in online).lower()
    after = Counter(re.findall(r"\b(?:colonel|major|captain|general|admiral)\s+([a-z']+)", flat))
    plain = set(re.findall(r"\b[a-z][a-z']*", " ".join(c[2] for c in trans)))
    names |= {w for w, n in after.items() if n >= 2 and w not in plain}
    for c in online:
        # A pound sign lost in a download shows as the "?" character before money
        # (the Dover file's "�75"; generalised to any amount).
        txt = re.sub("�(?=\\d)", "£", c[2])
        c[2] = fix_text(txt, names, bool(re.search(r"[,\-—]$|[a-z]$", TAG.sub("", prev).rstrip())))
        prev = c[2]

    toks = tokens(online)
    ow, otok = [], []          # online words and the token each belongs to
    for ti, (_, _, ws) in enumerate(toks):
        for w in ws:
            ow.append(w); otok.append(ti)
    tw, tcue = [], []          # transcribed words and the cue each belongs to
    for ci, (_, _, txt) in enumerate(trans):
        for w, _ in words(txt):
            tw.append(w); tcue.append(ci)

    word_cue = [None] * len(ow)       # transcribed cue for each online word
    keep = [False] * len(tw)          # transcribed words to keep as they are
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, tw, ow, autojunk=False).get_opcodes():
        if op == "equal":
            for k in range(i2 - i1):
                word_cue[j1 + k] = tcue[i1 + k]
        elif op == "replace":
            # Pair up sound-alike words ("m"/"em", "and"/"aunt") inside the block.
            for i, j in fuzzy_pairs(tw[i1:i2], ow[j1:j2]):
                word_cue[j1 + j] = tcue[i1 + i]
        elif op == "delete" and i2 - i1 >= BIG_GAP:
            for i in range(i1, i2):
                keep[i] = True

    # Rough time of every word, to tell where unmatched online words belong.
    def word_times(cue_list, owner):
        counts = Counter(owner)
        seen, out = Counter(), []
        for c in owner:
            s, e, _ = cue_list[c]
            out.append(s + (e - s) * (seen[c] + 0.5) / counts[c])
            seen[c] += 1
        return out
    ot = word_times(online, [toks[t][1] for t in otok])
    pairs = []
    for j, c in enumerate(word_cue):
        if c is not None:
            pairs.append((ot[j], trans[c][0] + (trans[c][1] - trans[c][0]) / 2))
    if not pairs:
        raise ValueError("No words matched between the two files. Are they for the same film?")
    px = [p[0] for p in pairs]

    def to_trans_time(t):
        i = bisect.bisect_left(px, t)
        window = pairs[max(0, i - 20): i + 20]
        return t + statistics.median(b - a for a, b in window)

    # Unmatched online words join the previous or next matched cue: the next one
    # when the previous word ended a sentence. If that cue is not near the
    # word's time, the transcriber never heard it, and it is left out.
    assigned = [j for j, c in enumerate(word_cue) if c is not None]
    online_cue = lambda j: toks[otok[j]][1]
    missing, pc, pj = {}, None, None
    for j in range(len(ow)):
        if word_cue[j] is not None:
            pc, pj = word_cue[j], j
            continue
        k = bisect.bisect_left(assigned, j)
        nj = assigned[k] if k < len(assigned) else None
        nc = word_cue[nj] if nj is not None else None
        same_prev = pj is not None and online_cue(pj) == online_cue(j)
        same_next = nj is not None and online_cue(nj) == online_cue(j)
        t = to_trans_time(ot[j])
        if pc is not None and nc is not None and nc - pc >= 2:
            # Cues in between had no matching words (badly misheard): go by time.
            dist = lambda ci: max(trans[ci][0] - t, t - trans[ci][1], 0)
            c = min(range(pc, nc + 1), key=lambda ci: (dist(ci), ci in (pc, nc)))
        elif same_prev != same_next:    # stay with the words of its own online line
            c = pc if same_prev else nc
        else:
            prev_tok = toks[otok[j] - 1][0] if otok[j] else "."
            ends = re.search(r"[.!?]['\"]?$", prev_tok) and otok[j] != otok[j - 1]
            c = nc if (pc is None or (ends and nc is not None)) else pc
        if c is not None and trans[c][0] - 1.5 <= t <= trans[c][1] + 1.5:
            word_cue[j] = pc = c
            pj = j
        else:
            missing.setdefault(toks[otok[j]][1], []).append(j)

    # Build each transcribed cue's new text from its online tokens.
    first_word = {}
    for j, ti in enumerate(otok):
        first_word.setdefault(ti, j)
    cue_tokens, last_cue = {}, None
    for ti, (tok, oc, ws) in enumerate(toks):
        if ti in first_word:
            c = word_cue[first_word[ti]]
            if c is not None:
                cue_tokens.setdefault(c, []).append(ti)
            last_cue = c
        elif last_cue is not None:  # punctuation-only token: follow the previous one
            cue_tokens[last_cue].append(ti)

    # A cue ending in a stray word or two that start the next sentence
    # ("...you know? Which" / "one?") hands them on to the next cue.
    stop = re.compile(r"[.!?,;:—-]['\")]*$")
    for ci in sorted(cue_tokens):
        nxt = cue_tokens.get(ci + 1)
        tis = cue_tokens[ci]
        if not nxt or trans[ci + 1][0] - trans[ci][1] > 1.0 or stop.search(toks[tis[-1]][0]):
            continue
        cut = max((k for k, t in enumerate(tis) if stop.search(toks[t][0])), default=None)
        if cut is not None and 1 <= len(tis) - cut - 1 <= 2:
            cue_tokens[ci + 1] = tis[cut + 1:] + nxt
            cue_tokens[ci] = tis[:cut + 1]

    kept_words = {tcue[i] for i, k in enumerate(keep) if k}
    lines = []
    for ci, (s, e, txt) in enumerate(trans):
        tis = cue_tokens.get(ci)
        if not tis or ci in kept_words:
            new, status = txt, "kept"
        else:
            new = wrap(" ".join(toks[t][0] for t in sorted(tis)))
            status = "same" if re.sub(r"\s+", " ", new) == re.sub(r"\s+", " ", txt) else "corrected"
        lines.append({"stamp": stamps[ci], "start": s, "end": e, "trans": txt, "new": new, "status": status})
    return {"lines": lines, "online_words": len(ow), "left_out": sum(len(v) for v in missing.values())}


def build_corrected(lines, use, deleted=()):
    """The corrected SRT's text: every transcribed time code exactly as written,
    numbered from 1, with the corrected words where use(i) is True, else the
    transcribed words. The lines at the positions in `deleted` are left out (bogus
    captions, 9 Nov 2026). CRLF line ends, as the cross-check scripts wrote them."""
    kept = [i for i in range(len(lines)) if i not in deleted]
    blocks = [f"{n}\r\n{lines[i]['stamp']}\r\n{(lines[i]['new'] if use(i) else lines[i]['trans']).replace(chr(10), chr(13) + chr(10))}"
              for n, i in enumerate(kept, 1)]
    return "\r\n\r\n".join(blocks) + "\r\n\r\n"


def check_time_codes(trans_text, corrected_text, deleted=()):
    """Adrian's check: every "-->" line of the corrected file is identical to the
    transcribed file's, and there are as many, less the lines deleted on purpose (their
    positions in `deleted`). Returns "" if so, else what's wrong."""
    a = [ln.strip() for ln in trans_text.replace("\r\n", "\n").split("\n") if "-->" in ln]
    a = [x for n, x in enumerate(a) if n not in deleted]
    b = [ln.strip() for ln in corrected_text.replace("\r\n", "\n").split("\n") if "-->" in ln]
    if len(a) != len(b):
        return f"The corrected file has {len(b)} time codes; the transcribed file has {len(a)}."
    for n, (x, y) in enumerate(zip(a, b), 1):
        if x != y:
            return f"Line {n}'s time code differs: {x}  /  {y}"
    return ""
