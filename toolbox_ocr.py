"""
Subtitle OCR -- JELLY-JAZZ SOFTWARE, for the Subtitle Toolbox (1 Nov 2026).

Reads Blu-ray PGS (.sup) subtitles, and DVD (VobSub) ones from 11 Nov 2026,
which are pictures, and turns them into text with Windows' own OCR (Windows.Media.Ocr, through pywinrt:
pip install winrt-Windows.Media.Ocr winrt-Windows.Graphics.Imaging
winrt-Windows.Storage.Streams winrt-Windows.Globalization).

- Each picture keeps its own start and end time, so the text lines up exactly
  as the pictures did.
- Pictures are only read. Writing SUP (or any picture format) was left out
  (Adrian, 31 Oct and 1 Nov 2026).
- The picture is redrawn as dark letters on white before it's read: the
  subtitle's white fill becomes black, its dark outline and the see-through
  background become white, which is what OCR reads best.
"""

import asyncio
import re
import struct

import numpy as np
import pysubs2

PCS, WDS, PDS, ODS, END = 0x16, 0x17, 0x14, 0x15, 0x80


class OcrError(Exception):
    """A .sup file that couldn't be read, or no OCR on this PC, with a message for the window."""


class Picture:
    """One subtitle picture: when it shows, and its pixels (greyscale, dark letters on white)."""
    __slots__ = ("start", "end", "image", "x", "y")

    def __init__(self, start, end, image, x, y):
        self.start, self.end, self.image, self.x, self.y = start, end, image, x, y


# ---- reading the .sup file ----

def _rle_decode(data, width, height):
    """PGS run-length pixels -> an array of palette numbers (height x width)."""
    out = np.zeros((height, width), dtype=np.uint8)
    row = col = 0
    i, n = 0, len(data)
    while i < n and row < height:
        b = data[i]
        i += 1
        if b:
            if col < width:
                out[row, col] = b
            col += 1
            continue
        f = data[i]
        i += 1
        if f == 0:                      # end of the line
            row += 1
            col = 0
            continue
        kind = f >> 6
        run = f & 0x3F
        if kind & 1:                    # a long run: 14 bits
            run = (run << 8) | data[i]
            i += 1
        colour = 0
        if kind & 2:                    # a run of a colour other than 0
            colour = data[i]
            i += 1
        if colour and col < width:
            out[row, col:col + run] = colour
        col += run
    return out


def _palette_levels(entries):
    """Palette number -> how dark that pixel should be drawn (0 = white, 255 = black).
    Bright, solid pixels are the letters; dark ones (the outline) and see-through
    ones (the background) are left white."""
    levels = np.zeros(256, dtype=np.float32)
    for pid, y, _cr, _cb, a in entries:
        bright = max(0.0, (y - 16) / 219.0)          # video-range brightness, 0..1
        levels[pid] = min(1.0, bright) * (a / 255.0) * 255.0
    return levels


def read_sup(path):
    """All the pictures in a .sup file, in order. Raises OcrError."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as exc:
        raise OcrError(f"It couldn't be opened: {exc}") from exc
    if raw[:2] != b"PG":
        raise OcrError("This isn't a Blu-ray (PGS) subtitle file.")

    pictures = []
    palettes = {}           # palette id -> {entry id: (id, Y, Cr, Cb, A)}
    objects = {}            # object id -> [width, height, bytearray]
    shown = []              # this display set's (object id, x, y, crop)
    palette_id = 0
    open_pic = None         # the picture on screen, waiting for its end time
    pos, size = 0, len(raw)
    while pos + 13 <= size:
        if raw[pos:pos + 2] != b"PG":
            raise OcrError(f"The file is damaged near byte {pos:,}.")
        pts = struct.unpack_from(">I", raw, pos + 2)[0]
        kind = raw[pos + 10]
        length = struct.unpack_from(">H", raw, pos + 11)[0]
        seg = raw[pos + 13:pos + 13 + length]
        pos += 13 + length
        ms = pts // 90

        if kind == PCS:
            state = seg[7]
            palette_id = seg[9]
            count = seg[10]
            if state & 0x80:            # a new epoch: start afresh
                objects.clear()
            shown = []
            off = 11
            for _ in range(count):
                oid = struct.unpack_from(">H", seg, off)[0]
                cropped = seg[off + 3] & 0x40
                x, y = struct.unpack_from(">HH", seg, off + 4)
                off += 8
                crop = None
                if cropped:
                    crop = struct.unpack_from(">HHHH", seg, off)
                    off += 8
                shown.append((oid, x, y, crop))
            # Whatever was on screen ends now, whether something new replaces it or not.
            if open_pic is not None:
                open_pic.end = ms
                pictures.append(open_pic)
                open_pic = None
            pcs_ms = ms
        elif kind == PDS:
            pal = palettes.setdefault(seg[0], {})
            for off in range(2, len(seg) - 4, 5):
                pal[seg[off]] = tuple(seg[off:off + 5])
        elif kind == ODS:
            oid = struct.unpack_from(">H", seg, 0)[0]
            flags = seg[3]
            if flags & 0x80:            # the first part: it carries the size
                w, h = struct.unpack_from(">HH", seg, 7)
                objects[oid] = [w, h, bytearray(seg[11:])]
            elif oid in objects:
                objects[oid][2] += seg[4:]
        elif kind == END:
            if shown:
                open_pic = _compose(shown, objects, palettes.get(palette_id, {}), pcs_ms)
                shown = []
    if open_pic is not None:            # the last one never got an end: give it 3 s
        open_pic.end = open_pic.start + 3000
        pictures.append(open_pic)
    if not pictures:
        raise OcrError("It has no subtitle pictures.")
    return pictures


def _compose(shown, objects, palette, start):
    """The display set's objects drawn together on one canvas (often two lines,
    each its own object), as dark letters on white."""
    parts = []
    levels = _palette_levels(palette.values())
    for oid, x, y, crop in shown:
        if oid not in objects:
            continue
        w, h, data = objects[oid]
        idx = _rle_decode(bytes(data), w, h)
        if crop:
            cx, cy, cw, ch = crop
            idx = idx[cy:cy + ch, cx:cx + cw]
            x, y = x + cx, y + cy      # the crop's corner, not the object's
        parts.append((x, y, levels[idx]))
    if not parts:
        return None
    left = min(p[0] for p in parts)
    top = min(p[1] for p in parts)
    right = max(p[0] + p[2].shape[1] for p in parts)
    bottom = max(p[1] + p[2].shape[0] for p in parts)
    ink = np.zeros((bottom - top, right - left), dtype=np.float32)
    for x, y, lv in parts:
        h, w = lv.shape
        region = ink[y - top:y - top + h, x - left:x - left + w]
        np.maximum(region, lv, out=region)
    image = (255 - ink).astype(np.uint8)
    return Picture(start, None, image, left, top)


# ---- OCR ----

def _prepare(image):
    """Padding round the letters, and small text made bigger: Windows OCR reads
    letters about 40 pixels tall best."""
    from PIL import Image
    pic = Image.fromarray(image, "L")
    rows = np.where((image < 128).any(axis=1))[0]
    if rows.size:   # cut away the empty edges, keep a margin
        cols = np.where((image < 128).any(axis=0))[0]
        pic = pic.crop((max(0, cols[0] - 4), max(0, rows[0] - 4),
                        min(image.shape[1], cols[-1] + 5), min(image.shape[0], rows[-1] + 5)))
    scale = 1.0
    if pic.height < 60:
        scale = 60 / max(1, pic.height)
    if scale > 1.0:
        pic = pic.resize((round(pic.width * scale), round(pic.height * scale)), Image.LANCZOS)
    canvas = Image.new("L", (pic.width + 40, pic.height + 40), 255)
    canvas.paste(pic, (20, 20))
    return canvas


def available_languages():
    """The OCR languages installed in Windows, as (tag, name). [] if there's no OCR."""
    try:
        from winrt.windows.media.ocr import OcrEngine
    except ImportError:
        return []
    return [(lang.language_tag, lang.display_name) for lang in OcrEngine.available_recognizer_languages]


class Reader:
    """Windows OCR for one language, used from a single thread."""

    def __init__(self, language="en-US"):
        try:
            from winrt.windows.globalization import Language
            from winrt.windows.media.ocr import OcrEngine
        except ImportError as exc:
            raise OcrError("Windows OCR isn't installed for Python. Run: pip install winrt-Windows.Media.Ocr "
                           "winrt-Windows.Graphics.Imaging winrt-Windows.Storage.Streams "
                           "winrt-Windows.Globalization") from exc
        lang = Language(language)
        if not OcrEngine.is_language_supported(lang):
            raise OcrError(f"Windows has no OCR for {language}. Add it in Settings, Time & language, "
                           "Language & region (the language's optional features).")
        self._engine = OcrEngine.try_create_from_language(lang)
        self._loop = asyncio.new_event_loop()

    def read(self, image):
        """The words in one picture, one line of text per line on screen.

        - Windows OCR often sees nothing in a very short picture ("No.", "Uh.."),
          so an empty reading is tried again smaller, on a wide white margin.
        - It also drops a short word now and then ("girl.", "I..", "- Oh!"), so
          every patch of letters it left uncovered is read again on its own.
        Tested on The Shop Around the Corner against an online converter's SRT."""
        pic = _prepare(image)
        words = self._words_retrying(pic)
        words += self._missed(pic, words)
        return _tidy("\n".join(_rows(words)))

    def _words_retrying(self, pic):
        """(text, x, y, w, h) for each word, in `pic`'s pixels; tried smaller if nothing's found."""
        from PIL import Image
        words = self._words(pic)
        for height in (30, 45, 22):
            if words:
                break
            k = height / pic.height
            small = pic.resize((max(1, round(pic.width * k)), height), Image.LANCZOS)
            wide = Image.new("L", (small.width + 120, small.height + 120), 255)
            wide.paste(small, (60, 60))
            words = [(t, (x - 60) / k, (y - 60) / k, w / k, h / k) for t, x, y, w, h in self._words(wide)]
        return words

    def _missed(self, pic, words):
        """Words for the patches of letters that no word's box covers."""
        import cv2
        ink = (np.asarray(pic) < 128).astype(np.uint8)
        covered = np.zeros_like(ink)
        for _t, x, y, w, h in words:
            covered[max(0, int(y) - 3):int(y + h) + 4, max(0, int(x) - 3):int(x + w) + 4] = 1
        count, _labels, stats, _c = cv2.connectedComponentsWithStats(ink & (1 - covered), connectivity=8)
        if count <= 1:
            return []
        tall = np.median([h for *_r, h in words]) if words else pic.height / 2
        blobs = [tuple(int(v) for v in stats[i][:4]) for i in range(1, count)]
        # Only letter-sized patches count; dots and specks near them go with them.
        seeds = [b for b in blobs if b[3] >= 0.45 * tall]
        found, used = [], set()
        for group in _cluster(seeds, blobs, tall):
            used.update(group)
            x0 = min(b[0] for b in group); y0 = min(b[1] for b in group)
            x1 = max(b[0] + b[2] for b in group); y1 = max(b[1] + b[3] for b in group)
            m = int(tall * 0.4) + 4
            crop = pic.crop((max(0, x0 - m), max(0, y0 - m), min(pic.width, x1 + m), min(pic.height, y1 + m)))
            got = self._words_retrying(crop)
            text = " ".join(t for t, *_r in sorted(got, key=lambda w: w[1])) if got else _marks(group, tall)
            if text:
                found.append((text, x0, y0, x1 - x0, y1 - y0))
        # Dots left just after a word ("Uh.." read as "Uh") are added to it.
        # Only the nearest word to the left: "tell me." keeps its dot on "me".
        for i, (t, x, y, w, h) in enumerate(words):
            dots = [b for b in blobs if b not in used and b[2] <= tall * 0.3 and b[3] <= tall * 0.3
                    and 0 <= b[0] - (x + w) <= tall * 0.9 and y + h * 0.6 <= b[1] + b[3] / 2 <= y + h + 4
                    and not any(x + w <= o[1] <= b[0] and abs((o[2] + o[4] / 2) - (y + h / 2)) < h * 0.6
                                for o in words if o[1] != x)]
            if dots and not t.endswith("."):
                words[i] = (t + "." * min(3, len(dots)), x, y, w, h)
                used.update(dots)
        return found

    def _words(self, pic):
        from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
        from winrt.windows.storage.streams import DataWriter
        pic = pic.convert("RGBA")
        b, g, r, a = (np.asarray(pic)[..., i] for i in (2, 1, 0, 3))
        writer = DataWriter()
        writer.write_bytes(np.dstack((b, g, r, a)).tobytes())
        bitmap = SoftwareBitmap.create_copy_from_buffer(writer.detach_buffer(), BitmapPixelFormat.BGRA8,
                                                        pic.width, pic.height)
        result = self._loop.run_until_complete(self._recognise(bitmap))
        words = []
        for line in result.lines:
            for word in line.words:
                box = word.bounding_rect
                if word.text.strip():
                    words.append((word.text, box.x, box.y, box.width, box.height))
        return words

    async def _recognise(self, bitmap):
        return await self._engine.recognize_async(bitmap)

    def close(self):
        self._loop.close()


def _cluster(seeds, blobs, tall):
    """Letter-sized patches that sit side by side (with the dots between and
    after them) grouped into words: "I.." is an I and two dots."""
    groups = []
    for s in sorted(seeds):
        cy = s[1] + s[3] / 2
        for g in groups:
            gx1 = max(b[0] + b[2] for b in g)
            gy = sum(b[1] + b[3] / 2 for b in g) / len(g)
            if abs(cy - gy) < tall * 0.6 and s[0] - gx1 < tall * 0.6:
                g.append(s)
                break
        else:
            groups.append([s])
    for g in groups:
        for b in blobs:
            if b in g:
                continue
            gx0 = min(c[0] for c in g); gx1 = max(c[0] + c[2] for c in g)
            gy0 = min(c[1] for c in g); gy1 = max(c[1] + c[3] for c in g)
            if gy0 - tall * 0.3 <= b[1] + b[3] / 2 <= gy1 + tall * 0.3 and gx0 - tall <= b[0] <= gx1 + tall:
                g.append(b)
    return groups


def _marks(group, tall):
    """A patch OCR can't read on its own that's only bars, dots and dashes:
    "I..", "- I..". None if it's anything else."""
    bottom = max(b[1] + b[3] for b in group)
    text = ""
    for x, y, w, h in sorted(group):
        if h >= 0.6 * tall and w <= 0.35 * h:
            text += "I"
        elif h <= 0.3 * tall and w <= 0.4 * tall and w <= 2 * h and bottom - (y + h) <= tall * 0.15:
            text += "."
        elif h <= 0.25 * tall and w >= 1.5 * h:
            text += "- "
        else:
            return None
    return text.strip() if "I" in text else None


def _rows(words):
    """Words put back into the lines they sit on, left to right."""
    rows = []
    for w in sorted(words, key=lambda w: w[2] + w[4] / 2):
        cy = w[2] + w[4] / 2
        if rows and abs(cy - rows[-1][0]) < max(w[4], rows[-1][1]) * 0.6:
            rows[-1][2].append(w)
        else:
            rows.append([cy, w[4], [w]])
    return [" ".join(t for t, *_r in sorted(r[2], key=lambda w: w[1])) for r in rows]


_SHOUTS = r"(Oh|Ah|Uh|Eh|Ha|Hey|Wow|Ow|My|No|Yes)"
# Common words starting with l, which OCR can read as a capital I in mid-sentence.
_L_WORDS = (r"(?:ow|ower|ook|ooks|ooked|ooking|ike|ikes|iked|ittle|ove|oves|oved|ovely|ong|onger|ast|ate|ater|"
            r"et|et's|eft|ife|ady|ess|ot|ots|ine|ive|ives|ived|iving|aw|ead|eave|eaving|ight|ights|ist|ose|ost|"
            r"uck|ucky|unch|ady|augh|aughing|etter|ie|ies|ied|ying|ook|ord|abor)")


def _tidy(text):
    """Common OCR slips in subtitles (each seen on The Shop Around the Corner)."""
    text = text.replace("’", "'").replace("‘", "'").replace("�", "'")
    text = re.sub("•(?=[A-Za-z])", "'", text)                   # "•yes?'" for "'Yes?'"
    text = re.sub(r"\b(Oh|Ah|Uh|Eh)n(?=\s|$)", r"\1.", text)        # "Ohn" for "Oh."
    text = re.sub(r"(?<![A-Za-z])\|(?![A-Za-z])", "I", text)          # | for I
    text = re.sub(r"(?<![A-Za-z0-9'])l(?![A-Za-z0-9'])", "I", text)  # "l.." and "l--" for I
    text = re.sub(r"(?<![\d,.])1(?=\.{2,})|(?<=\.\.\.)1(?=\s)", "I", text)  # "1...1 really" for I...I
    text = re.sub(rf"(?<=[a-z,] )I(?={_L_WORDS}\b)", "l", text)       # "pretty Iow" for "pretty low"
    # The music note in a sound note, which OCR reads as $, #, 9, J or .P (A Passage to India's
    # DVD: "($ military band plays)", "(9 \"Roses of Picardy\")", "(.P \"In a Monastery Garden\")").
    # A 9 only before a quote or a music word, so "(9 men)" stays.
    music = r"(?:band|orchestra|music|choir|piano|organ|singing|sings|song|plays|playing|humming|whistling)\b"
    text = re.sub(rf"(?<=[(\[])(?:\$|#|\.?P|\.?J|♫)\s(?=[a-z\"'])|(?<=[(\[])9\s(?=[\"']|{music})", "♪ ", text)
    text = re.sub(r"(?m)^_(?= )", "-", text)                          # "_ Yes?" for "- Yes?"
    text = re.sub(r"(?m)^-(?=[A-Za-z\"'\[(])", "- ", text)            # "-I don't!" for "- I don't!"
    text = re.sub(r"(?<= )-(?=I\b)", "- ", text)
    text = re.sub(rf"\b{_SHOUTS}l(?=\s|$)", r"\1!", text)            # "Ohl" for "Oh!"
    text = re.sub(r"(\[[^\]\n]*?)[l1I]$", r"\1]", text, flags=re.M)  # "[music"l" for "[music"]"
    text = re.sub(r"\s+([,!?;:])", r"\1", text)
    text = re.sub(r"(?<=[A-Za-z])\s+\.(?!\.)", ".", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return "\n".join(line.strip() for line in text.split("\n")).strip()


# Lowercase letters that look the same as their capitals, so OCR mixes them up
# ("well?" for "Well?", "so.." for "So..", "pepi." for "Pepi.").
_LOOKALIKE = "cospuvwxz"


def _capitals(texts):
    """A subtitle (or a "- " speaker line) that starts a sentence gets its capital
    back, when its first letter is one OCR can't tell from its capital."""
    out, ended = [], True
    for text in texts:
        if text:
            lines = text.split("\n")
            for n, line in enumerate(lines):
                # Each sentence start: the line's start (after the last line ended
                # one, or after "- " or a "[note]"), and after ". " in the line.
                # "..." carries the sentence on, so no capital after it.
                starts = [m.start(1) for m in re.finditer(r"(?:(?<!\.)\.\.?|[!?]) [\"']?([a-z])", line)]
                m = re.match(r"^(- |\[[^\]]*\] |\([^)]*\) )?[\"']?([a-z])", line)
                if m and (m.group(1) or ended):
                    starts.append(m.start(2))
                for i in starts:
                    # A new speaker's "- " line always starts with a capital.
                    if line[i] in _LOOKALIKE or (m and i == m.start(2) and m.group(1) == "- "):
                        line = line[:i] + line[i].upper() + line[i + 1:]
                lines[n] = line
                ended = bool(re.search(r"([!?\]]|(?<!\.)\.\.?)[\"')]?$", line))
            text = "\n".join(lines)
        out.append(text)
    return out


def _brackets(texts):
    """OCR can read [sighs] as (sighs). When the film's lowercase sound notes are
    nearly all square, the round ones are made square too. Round brackets round
    capitals, such as a speaker's name "(Kralik)", and a note with words after
    it on its line ("(all) Good morning."), are left alone."""
    note = r"[a-z][a-z ,'-]*"
    square = sum(len(re.findall(rf"\[{note}\]", t)) for t in texts if t)
    round_ = sum(len(re.findall(rf"(?m)^\({note}\)$", t)) for t in texts if t)
    if square < 5 * round_ or not round_:
        return texts
    return [re.sub(rf"(?m)^\(({note})\)$", r"[\1]", t) if t else t for t in texts]


def to_subs(pictures, texts):
    """The pictures' times and their read text as a pysubs2 SSAFile (empty readings left out)."""
    texts = _brackets(_capitals(list(texts)))
    subs = pysubs2.SSAFile()
    for pic, text in zip(pictures, texts):
        if text and text.strip():
            subs.events.append(pysubs2.SSAEvent(start=pic.start, end=pic.end, text=text.replace("\n", r"\N")))
    return subs


def ocr_file(path, language="en-US", progress=None, stop=None):
    """A .sup file read into text: a pysubs2 SSAFile with each picture's own times.
    progress(done, total) is called as it goes; it gives up (returns None) as soon
    as stop() is true. Raises OcrError."""
    pictures = read_sup(path)
    reader = Reader(language)
    texts = []
    try:
        for n, pic in enumerate(pictures):
            if stop and stop():
                return None
            texts.append(reader.read(pic.image))
            if progress and (n % 10 == 9 or n + 1 == len(pictures)):
                progress(n + 1, len(pictures))
    finally:
        reader.close()
    subs = to_subs(pictures, texts)
    if not subs.events:
        raise OcrError("No words could be read in its pictures.")
    return subs


# ---- DVD (VobSub) pictures (11 Nov 2026) ----
# A DVD subtitle is a small picture of four colours (background, letters, outline,
# and a fourth for smoothing), drawn in two interlaced halves. Its packets are read
# out of the film (or a .idx/.sub pair) by ffprobe, with their times; each one is
# decoded here. A VOB has no colour table (that's in the disc's IFO files), so the
# letters are found by their shape instead (see _fill_colour). First tried on
# A Passage to India (1984), a joined VOB: 1,421 lines in 14 s, and next to an
# online SRT hand-timed to the film, starts a median 0.1 s apart.

def _spu_rle(data, offset, width, rows):
    """One field's lines of DVD run-length pixels (colour numbers 0-3), from `offset`."""
    out = np.zeros((rows, width), dtype=np.uint8)
    pos = offset * 2                    # counted in nibbles
    end = len(data) * 2

    def nibble():
        nonlocal pos
        if pos >= end:
            return 0
        b = data[pos >> 1]
        pos += 1
        return (b >> 4) if (pos & 1) else (b & 0x0F)

    for row in range(rows):
        col = 0
        while col < width:
            v = nibble()
            if v < 0x4:
                v = (v << 4) | nibble()
                if v < 0x10:
                    v = (v << 4) | nibble()
                    if v < 0x40:
                        v = (v << 4) | nibble()
            run, colour = v >> 2, v & 3
            if run == 0 or col + run > width:     # 0: to the end of the line
                run = width - col
            if colour:
                out[row, col:col + run] = colour
            col += run
            if pos >= end:
                return out
        if pos & 1:                     # each line starts on a whole byte
            pos += 1
    return out


def _spu_decode(spu):
    """One DVD subtitle packet -> (start ms, end ms or None, colour numbers, alpha per colour, x, y),
    times counted from the packet's own time. None if it holds no picture."""
    if len(spu) < 4:
        return None
    size, ctrl = struct.unpack_from(">HH", spu, 0)
    spu = spu[:size] if size <= len(spu) else spu
    start = end = None
    alpha = [0, 15, 15, 15]             # until the packet sets its own
    seen_alpha = False
    area = fields = None
    seq, seen = ctrl, set()
    while seq + 4 <= len(spu) and seq not in seen:
        seen.add(seq)
        date, nxt = struct.unpack_from(">HH", spu, seq)
        ms = date * 1024 // 90           # the delay is counted in 1024/90000 s
        i = seq + 4
        while i < len(spu):
            cmd = spu[i]
            i += 1
            if cmd in (0x00, 0x01):
                start = ms if start is None else start
            elif cmd == 0x02:
                end = ms
            elif cmd == 0x03:
                i += 2                   # colours: there's no table to look them up in
            elif cmd == 0x04 and i + 2 <= len(spu):
                # Some discs fade a subtitle in and out in steps (A Passage to India ends
                # each one fully see-through): each colour's strongest step counts.
                a, b = spu[i], spu[i + 1]
                step = [b & 0x0F, b >> 4, a & 0x0F, a >> 4]
                alpha = step if not seen_alpha else [max(p, q) for p, q in zip(alpha, step)]
                seen_alpha = True
                i += 2
            elif cmd == 0x05 and i + 6 <= len(spu):
                d = spu[i:i + 6]
                x1 = (d[0] << 4) | (d[1] >> 4)
                x2 = ((d[1] & 0x0F) << 8) | d[2]
                y1 = (d[3] << 4) | (d[4] >> 4)
                y2 = ((d[4] & 0x0F) << 8) | d[5]
                area = (x1, y1, x2 - x1 + 1, y2 - y1 + 1)
                i += 6
            elif cmd == 0x06 and i + 4 <= len(spu):
                fields = struct.unpack_from(">HH", spu, i)
                i += 4
            elif cmd == 0x07 and i + 2 <= len(spu):
                i += struct.unpack_from(">H", spu, i)[0]
            else:                        # 0xFF ends the list (or something unknown)
                break
        if nxt == seq:
            break
        seq = nxt
    if area is None or fields is None or area[2] <= 0 or area[3] <= 0:
        return None
    x, y, w, h = area
    top = _spu_rle(spu, fields[0], w, (h + 1) // 2)
    bottom = _spu_rle(spu, fields[1], w, h // 2)
    pixels = np.zeros((h, w), dtype=np.uint8)
    pixels[0::2] = top
    pixels[1::2] = bottom
    return start or 0, end, pixels, alpha, x, y


def _fill_colour(decoded):
    """(fill, soft): which of colours 1-3 are the letters, from the track's first pictures.
    The outline is the colour that touches the see-through background most; of the
    other two, the one with more pixels is the fill and the other its soft edge
    (A Passage to India: 2 the letters, 1 a ring between them and the outline 3).
    soft is None when the third colour isn't used."""
    touch = np.zeros(4)
    count = np.zeros(4)
    for _s, _e, px, alpha, _x, _y in decoded[:80]:
        seen = np.array([alpha[c] > 0 for c in range(4)])[px]
        bg = np.pad(~seen, 1, constant_values=True)
        near = bg[:-2, 1:-1] | bg[2:, 1:-1] | bg[1:-1, :-2] | bg[1:-1, 2:]
        for c in (1, 2, 3):
            mine = (px == c) & seen
            n = int(mine.sum())
            count[c] += n
            touch[c] += int((mine & near).sum())
    used = [c for c in (1, 2, 3) if count[c]]
    if not used:
        return 1, None
    if len(used) == 1:
        return used[0], None
    outline = max(used, key=lambda c: touch[c] / count[c])
    rest = sorted((c for c in used if c != outline), key=lambda c: -count[c])
    if len(rest) == 1 or touch[outline] / count[outline] < 0.2:
        # No clear outline (letters with no border): the biggest colour is the letters.
        rest = sorted(used, key=lambda c: -count[c])
        return rest[0], None
    return rest[0], rest[1]


def _dvd_packets(ffprobe, source, number, deep=(), run_kwargs=None, stop=None):
    """[(time in ms, packet bytes)] for subtitle track `number` (0:s:N) of a film or .idx."""
    import json
    import subprocess
    cmd = [ffprobe, "-v", "error", *deep, "-select_streams", f"s:{number}", "-show_packets", "-show_data",
           "-show_entries", "packet=pts_time,data", "-of", "json", source]
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                stdin=subprocess.DEVNULL, **(run_kwargs or {}))
    except OSError as exc:
        raise OcrError(f"The DVD subtitles couldn't be read: {exc}") from exc
    chunks = []
    while True:
        part = proc.stdout.read(1 << 20)
        if not part:
            break
        chunks.append(part)
        if stop and stop():
            proc.kill()
            return None
    proc.wait()
    try:
        rows = json.loads(b"".join(chunks).decode("utf-8", "replace") or "{}").get("packets", [])
    except ValueError as exc:
        raise OcrError("The DVD subtitles couldn't be read.") from exc
    packets = []
    for row in rows:
        if "data" not in row or row.get("pts_time") in (None, "N/A"):
            continue
        hexed = "".join(line[10:].split("  ")[0] for line in row["data"].split("\n") if line.strip())
        try:
            packets.append((round(float(row["pts_time"]) * 1000), bytes.fromhex(hexed.replace(" ", ""))))
        except ValueError:
            continue
    return packets


def read_dvd(ffprobe, source, number=0, deep=(), run_kwargs=None, stop=None):
    """All the pictures in a DVD subtitle track, in order, as dark letters on white.
    source: a film (number = its 0:s:N) or a .idx file. None if stopped. Raises OcrError."""
    packets = _dvd_packets(ffprobe, source, number, deep, run_kwargs, stop)
    if packets is None:
        return None
    decoded, times = [], []
    for ms, spu in packets:
        try:
            got = _spu_decode(spu)
        except (IndexError, struct.error, ValueError):
            got = None
        if got is not None:
            decoded.append(got)
            times.append(ms)
    if not decoded:
        raise OcrError("It has no subtitle pictures.")
    fill, soft = _fill_colour(decoded)
    pictures = []
    for k, ((start, end, px, alpha, x, y), ms) in enumerate(zip(decoded, times)):
        ink = (px == fill) & (alpha[fill] > 0)
        edge = (px == soft) & (alpha[soft] > 0) if soft else None
        if not ink.any():
            continue                     # a blank one, that only clears the screen
        on = ms + start
        if end is not None and end > start:
            off = ms + end
        else:                            # no end of its own: until the next, at most 6 s
            nxt = times[k + 1] + decoded[k + 1][0] if k + 1 < len(times) else on + 3000
            off = min(nxt, on + 6000)
        if pictures and pictures[-1].end > on:
            pictures[-1].end = on        # never two at once
        image = np.where(ink, 0, 255).astype(np.uint8)
        if edge is not None:
            image[edge] = 150            # the soft edge, light enough not to join letters up
        pictures.append(Picture(on, off, image, x, y))
    if not pictures:
        raise OcrError("No letters were found in its pictures.")
    return pictures


def ocr_dvd(ffprobe, source, number=0, language="en-US", progress=None, stop=None, deep=(), run_kwargs=None):
    """A DVD subtitle track read into text, as ocr_file does for a .sup. None if stopped."""
    pictures = read_dvd(ffprobe, source, number, deep, run_kwargs, stop)
    if pictures is None:
        return None
    return _ocr_pictures(pictures, language, progress, stop)


def _ocr_pictures(pictures, language, progress, stop):
    reader = Reader(language)
    texts = []
    try:
        for n, pic in enumerate(pictures):
            if stop and stop():
                return None
            texts.append(reader.read(pic.image))
            if progress and (n % 10 == 9 or n + 1 == len(pictures)):
                progress(n + 1, len(pictures))
    finally:
        reader.close()
    subs = to_subs(pictures, texts)
    if not subs.events:
        raise OcrError("No words could be read in its pictures.")
    return subs


def extract_track(ffmpeg, film, number, out, run_kwargs=None):
    """A Blu-ray (PGS) subtitle track inside a film copied out to a .sup file, unchanged."""
    import subprocess
    try:
        done = subprocess.run([ffmpeg, "-hide_banner", "-v", "error", "-y", "-i", film, "-map", f"0:s:{number}",
                               "-c", "copy", "-f", "sup", out], capture_output=True, timeout=600,
                              **(run_kwargs or {}))
    except (OSError, subprocess.SubprocessError) as exc:
        raise OcrError(f"The film's track couldn't be read: {exc}") from exc
    if done.returncode != 0:
        raise OcrError("The film's track couldn't be read: " +
                       (done.stderr.decode("utf-8", "replace").strip().splitlines() or ["FFmpeg failed"])[-1])
