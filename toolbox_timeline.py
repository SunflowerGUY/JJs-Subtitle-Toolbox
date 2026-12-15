"""Advanced Timing Adjustments (Adrian, 2 Nov 2026): timing single lines by hand,
like DaVinci Resolve's subtitle track. Subtitles only: nothing here touches the film.

- waveform(): the film's sound as peaks, 100 a second, for drawing (FFmpeg, once
  per film; kept in the temp folder so the film opens at once the next time).
- speech_spans(): where the speech is, from toolbox_drift.speech_rhythm, for
  shading the waveform and snapping the lines' edges to.
- move(), set_start(), set_end(), split(), merge(): the edits, on the Toolbox's
  cue dicts (start, end, raw, words, italic; times as in the file), in place.
  No line is ever moved over its neighbours.
- CaptionTimeline: the canvas under the preview: a time ruler, the caption track
  (a block a line, showing its words) and the waveform, zoomed with the mouse
  wheel, with the playhead.
"""

import bisect
import hashlib
import math
import os
import re
import subprocess
import tempfile
import tkinter as tk
import tkinter.font as tkfont

import numpy as np

import toolbox_sound as ts

from jj_stylish_dashboard_ctk import BG, CARD_2, INSET, BORDER, MUTED, BLUE, AMBER, UI_FONT

PEAK_RATE = 100         # waveform values a second
MIN_LENGTH = 0.1        # the shortest a line can be made (s)
CPS_LIMIT = 20          # characters a second; more is hard to read in time
MAX_PPS = 600           # the closest zoom: pixels a second (a tenth of a second is 60 pixels)

PLAYHEAD = "#fb923c"    # the orange of CURRENT CAPTION under the preview
WAVE = "#4f7fd6"
WAVE_DIM = "#2b4577"     # the loudest moments, zoomed out
SPEECH_FILL = "#16352b"
BLOCK = "#2a4a86"
BLOCK_FAST = "#6b4a14"  # too many characters a second
BLOCK_MARKED = "#3566c4"   # one of several lines chosen (Ctrl or Shift+click), e.g. to delete them
MARKED_EDGE = "#9cc2ff"
BLOCK_TEXT = "#e6e9f5"
SNAP_LINE = "#fde047"


# ---------------------------------------------------------------- the sound

def _cache_path(film, track, kind):
    try:
        st = os.stat(film)
        key = f"{os.path.normcase(os.path.abspath(film))}|{st.st_size}|{int(st.st_mtime)}|{track}|{kind}|2"   # 2: read on the film's clock (toolbox_sound, 16 Dec 2026)
    except OSError:
        return None
    folder = os.path.join(tempfile.gettempdir(), "Subtitle Toolbox", "Waveforms")
    return os.path.join(folder, hashlib.sha1(key.encode("utf-8")).hexdigest()[:20] + f"_{kind}.npy")


def load_cached(film, track, kind):
    """A waveform ("peaks") or speech rhythm ("speech") kept from before, or None."""
    path = _cache_path(film, track, kind)
    try:
        return np.load(path).astype(np.float32) if path and os.path.isfile(path) else None
    except (OSError, ValueError):
        return None


def keep_cached(film, track, kind, values):
    path = _cache_path(film, track, kind)
    if path is None or values is None:
        return
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # the waveform is only drawn, so half precision does; the speech is measured with, so it isn't
        np.save(path, np.asarray(values, dtype=np.float16 if kind == "peaks" else np.float32))
    except OSError:
        pass


def waveform(ffmpeg, film, track=0, pan=None, on_start=None, run_kwargs=None):
    """The film's sound as its loudest moment in each hundredth of a second (0 to 1,
    numpy float32), or None if it couldn't be read. Decoded at 4 kHz mono: plenty
    for a picture of the sound, and quick (about 20 s for a whole film)."""
    cmd = [ffmpeg, "-hide_banner", "-v", "error", "-i", film, "-map", f"0:a:{track}", "-vn", "-sn", "-dn"]
    cmd += ["-af", ts.KEEP_TIME + ("," + pan if pan else "")]
    cmd += ["-ac", "1", "-ar", "4000", "-f", "s16le", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            stdin=subprocess.DEVNULL, **(run_kwargs or {}))
    if on_start:
        on_start(proc)
    per = 4000 // PEAK_RATE
    parts, spare = [], b""
    while True:
        chunk = proc.stdout.read(4000 * 2 * 60)    # a minute at a time
        if not chunk:
            break
        data = spare + chunk
        whole = len(data) // (2 * per) * (2 * per)
        spare = data[whole:]
        if whole:
            samples = np.abs(np.frombuffer(data[:whole], dtype="<i2").astype(np.int32))
            parts.append(samples.reshape(-1, per).max(axis=1))
    proc.wait()
    if proc.returncode != 0 or not parts:
        return None
    return (np.concatenate(parts) / 32768.0).astype(np.float32)


def speech_spans(rhythm, step=0.1, level=0.5, shortest=0.3, gap=0.3):
    """[(start, end)] in seconds where the speech rhythm (toolbox_drift.speech_rhythm,
    10 values a second) is strong: talking, as against music, noise and quiet.
    Spans closer than `gap` are joined and ones shorter than `shortest` dropped."""
    if rhythm is None or len(rhythm) < 3:
        return []
    smooth = np.convolve(np.asarray(rhythm, dtype=np.float64), np.ones(3) / 3, "same")
    on = np.concatenate(([False], smooth > level, [False]))
    edges = np.flatnonzero(on[1:] != on[:-1])
    spans = []
    for a, b in zip(edges[::2], edges[1::2]):
        s, e = round(float(a * step), 2), round(float(b * step), 2)
        if spans and s - spans[-1][1] < gap:
            spans[-1] = (spans[-1][0], e)
        else:
            spans.append((s, e))
    return [(s, e) for s, e in spans if e - s >= shortest]


# ---------------------------------------------------------------- the edits
# Times here are as in the file (the cue dicts'); `floor` keeps a line from starting
# before the film does, once the nudges' offset is added.

def cps(cue):
    """Characters a second (spaces count, as Netflix counts them)."""
    chars = len(cue["words"].replace("\n", " "))
    return chars / max(cue["end"] - cue["start"], 0.001)


def bounds(cues, i):
    """(earliest start, latest end) line i can have without running into its neighbours.
    Lines that already overlap in the file are left as they are, not pushed apart."""
    cue = cues[i]
    lo = min(cues[i - 1]["end"], cue["start"]) if i > 0 else -math.inf
    hi = max(cues[i + 1]["start"], cue["end"]) if i + 1 < len(cues) else math.inf
    return lo, hi


def _shift(cue, delta):
    cue["start"] = round(cue["start"] + delta, 3)
    cue["end"] = round(cue["end"] + delta, 3)


def move(cues, i, delta, ripple=False, floor=0.0):
    """Line i (and, with ripple, every line after it) `delta` seconds later. Returns
    how far it really moved: no further than its neighbours allow."""
    lo, hi = bounds(cues, i)
    cue = cues[i]
    delta = max(delta, max(lo, floor) - cue["start"])
    if not ripple:
        delta = min(delta, hi - cue["end"])
    if abs(delta) < 0.0005:
        return 0.0
    for c in (cues[i:] if ripple else [cue]):
        _shift(c, delta)
    return delta


def set_start(cues, i, t, floor=0.0):
    """Line i starts at t (its end stays), as near as its neighbours allow. Returns the start."""
    lo, _hi = bounds(cues, i)
    cue = cues[i]
    top = cue["end"] - MIN_LENGTH
    if i + 1 < len(cues):
        top = min(top, cues[i + 1]["start"])    # the lines stay in order
    cue["start"] = round(min(max(t, lo, floor), max(top, cue["start"])), 3)
    return cue["start"]


def set_end(cues, i, t, ripple=False):
    """Line i ends at t (its start stays); with ripple the lines after it move with its end."""
    _lo, hi = bounds(cues, i)
    cue = cues[i]
    t = max(t, cue["start"] + MIN_LENGTH)
    if not ripple:
        t = min(t, hi)
    t = round(t, 3)
    delta = t - cue["end"]
    cue["end"] = t
    if ripple and delta:
        for c in cues[i + 1:]:
            _shift(c, delta)
    return t


_WRAP = re.compile(r"^((?:<[^/>][^>]*>|\{[^}]*\})*)(.*?)((?:</[^>]+>)*)$", re.S)


def words_of(raw):
    """The words of an SRT line, tags taken out (as parse_srt does)."""
    return re.sub(r"<[^>]*>|\{[^}]*\}", "", raw).replace("\\N", "\n").strip()


def split(cues, i, at):
    """Line i in two at `at`: the first half of its words (its first line, if it has
    two) up to `at`, the rest after. Tags round the whole line (italics, a font) go
    on both halves. Returns False if it can't be split there (too short, or one word)."""
    cue = cues[i]
    if not cue["start"] + MIN_LENGTH <= at <= cue["end"] - MIN_LENGTH:
        return False
    head, inner, tail = _WRAP.match(cue["raw"]).groups()
    rows = [r for r in inner.split("\n") if r.strip()]
    if len(rows) >= 2:
        k = (len(rows) + 1) // 2
        first, second = "\n".join(rows[:k]), "\n".join(rows[k:])
    else:
        words = inner.split()
        if len(words) < 2:
            return False
        share = (at - cue["start"]) / (cue["end"] - cue["start"])
        k = min(len(words) - 1, max(1, round(len(words) * share)))
        first, second = " ".join(words[:k]), " ".join(words[k:])
    at = round(at, 3)
    a = dict(cue, end=at, raw=head + first + tail)
    b = dict(cue, start=at, raw=head + second + tail)
    if "src" in cue:     # its time in the file, before a drift correction
        b["src"] = cue["src"] + (at - cue["start"])
    for half in (a, b):
        half["words"] = words_of(half["raw"])
    cues[i:i + 1] = [a, b]
    return True


def halve(cues, i):
    """Line i as two copies of itself, each half as long, for a caption that's missing: the
    words get corrected by hand afterwards (Adrian, 10 Nov 2026). False if it's too short."""
    cue = cues[i]
    if cue["end"] - cue["start"] < 2 * MIN_LENGTH:
        return False
    at = round((cue["start"] + cue["end"]) / 2, 3)
    a = dict(cue, end=at)
    b = dict(cue, start=at)
    if "src" in cue:     # its time in the file, before a drift correction
        b["src"] = cue["src"] + (at - cue["start"])
    cues[i:i + 1] = [a, b]
    return True


def merge(cues, i):
    """Line i and the next as one line, from the first's start to the second's end."""
    if i + 1 >= len(cues):
        return False
    a, b = cues[i], cues[i + 1]
    joined = dict(a, end=max(a["end"], b["end"]), raw=a["raw"] + "\n" + b["raw"],
                  words=a["words"] + "\n" + b["words"], italic=a["italic"] and b["italic"])
    cues[i:i + 2] = [joined]
    return True


# ---------------------------------------------------------------- the timeline

def clock(seconds, tenths=True):
    """1:23:45.6 (or 23:45.6 under an hour)."""
    sign = "−" if seconds < 0 else ""
    t = abs(seconds)
    if tenths:
        n = round(t * 10)
        h, m, s, f = n // 36000, n // 600 % 60, n // 10 % 60, n % 10
        return f"{sign}{h}:{m:02d}:{s:02d}.{f}" if h else f"{sign}{m}:{s:02d}.{f}"
    n = round(t)
    h, m, s = n // 3600, n // 60 % 60, n % 60
    return f"{sign}{h}:{m:02d}:{s:02d}" if h else f"{sign}{m}:{s:02d}"


class CaptionTimeline(tk.Canvas):
    """The caption track over the film's waveform. Everything it shows comes from
    `host` (the Toolbox), and everything done here goes back to it:

    host.timeline_state() -> dict: cues, offset (s), duration, playhead, selected,
        peaks (or None), speech [(s, e)], fps, snap, ripple, message
    host.timeline_select(i)                 a line was clicked
    host.timeline_mark(i, extend)           Ctrl+click (extend False: add or take it away) or
                                            Shift+click (extend True: every line from the chosen one);
                                            state "marked" is the set of lines chosen that way
    host.timeline_seek(t, final)            the ruler or the waveform was clicked or dragged
    host.timeline_edit(kind, i, value)      a drag: kind "move" (value: seconds later),
                                            "start" or "end" (value: the new time, film time);
                                            returns what was applied
    host.timeline_edit_done(kind, i)        the drag was let go
    host.timeline_zoomed()                  the zoom changed (for the slider)
    host.timeline_halve(i)                  a line was right-clicked
    """

    RULER = 22          # the time ruler's height
    TRACK = 54          # the caption track's height
    GAP = 6
    EDGE = 6            # how near an edge (px) grabs the edge, not the line
    SNAP = 8            # how near (px) an edge snaps

    def __init__(self, parent, host, **kw):
        super().__init__(parent, bg=INSET, highlightthickness=1, highlightbackground=BORDER, bd=0,
                         takefocus=1, **kw)
        self.host = host
        self.view = 0.0     # film time at the left edge
        self.pps = 0.0      # pixels a second; 0 until it's first fitted
        self._drag = None
        self._mouse = None      # where the mouse is over the timeline (x, y); None when it's elsewhere
        self._scroll = None     # set_scrollbar(): the scrollbar to keep in step
        self._font = tkfont.Font(family=UI_FONT, size=9)
        self._char = max(1, self._font.measure("abcdefghijklmnopqrstuvwxyz") / 26)
        self._redraw_job = None
        self.bind("<Configure>", lambda _e: self.redraw())
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._motion)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Motion>", self._hover)
        self.bind("<Leave>", self._left)
        self.bind("<ButtonPress-3>", self._right_press)
        self.bind("<MouseWheel>", self._wheel)
        self.bind("<Button-4>", lambda e: self._wheel(e, 120))     # Linux
        self.bind("<Button-5>", lambda e: self._wheel(e, -120))

    # ---- the view ----

    def set_scrollbar(self, bar):
        self._scroll = bar

    def _width(self):
        return max(10, self.winfo_width())

    def min_pps(self):
        duration = self.host.timeline_state()["duration"] or 60.0
        return max(0.01, (self._width() - 4) / duration)

    def span(self):
        """Seconds across the view."""
        return self._width() / max(self.pps, 1e-6)

    def x_of(self, t):
        return (t - self.view) * self.pps

    def t_of(self, x):
        return self.view + x / max(self.pps, 1e-6)

    def set_zoom(self, pps, about=None):
        """Pixels a second, keeping the time under x=`about` (the middle) where it is."""
        if about is None:
            about = self._width() / 2
        t = self.t_of(about)
        self.pps = min(MAX_PPS, max(self.min_pps(), pps))
        self.view = t - about / self.pps
        self._clamp()
        self.redraw()
        self.host.timeline_zoomed()

    def zoom_fraction(self):
        """The zoom as 0 (the whole film) to 1 (closest), on a log scale, for a slider."""
        lo, hi = math.log(self.min_pps()), math.log(MAX_PPS)
        return 0.0 if hi <= lo else (math.log(max(self.pps, 1e-6)) - lo) / (hi - lo)

    def set_zoom_fraction(self, f):
        lo, hi = math.log(self.min_pps()), math.log(MAX_PPS)
        self.set_zoom(math.exp(lo + (hi - lo) * max(0.0, min(1.0, f))), about=self.x_of(
            self.host.timeline_state()["playhead"]) if 0 <= self.x_of(self.host.timeline_state()["playhead"])
            <= self._width() else None)

    def fit(self):
        self.pps = self.min_pps()
        self.view = 0.0
        self.redraw()
        self.host.timeline_zoomed()

    def _clamp(self):
        duration = self.host.timeline_state()["duration"] or 0.0
        self.view = max(0.0, min(self.view, max(0.0, duration - self.span() * 0.5)))

    def scroll_to(self, t0):
        self.view = t0
        self._clamp()
        self.redraw()

    def show(self, start, end=None, centre=False):
        """Scroll so start..end is in view (in the middle if centre, or it isn't already)."""
        end = start if end is None else end
        span = self.span()
        if centre or start < self.view or end > self.view + span:
            self.scroll_to((start + end) / 2 - span / 2)

    def scrollbar_command(self, *args):
        """For the scrollbar: moveto f / scroll n units|pages."""
        duration = self.host.timeline_state()["duration"] or 1.0
        if args[0] == "moveto":
            self.scroll_to(float(args[1]) * duration)
        elif args[0] == "scroll":
            n = int(args[1])
            self.scroll_to(self.view + n * self.span() * (0.9 if args[2] == "pages" else 0.1))

    def follow(self, t):
        """While the film plays: turn the page when the playhead nears the right edge."""
        x = self.x_of(t)
        if x < 0 or x > self._width() * 0.95:
            self.scroll_to(t - self.span() * 0.1)
        else:
            self.move_playhead()

    # ---- drawing ----

    def redraw(self, soon=False):
        if soon:
            if self._redraw_job is None:
                self._redraw_job = self.after_idle(self.redraw)
            return
        if self._redraw_job is not None:
            self.after_cancel(self._redraw_job)
            self._redraw_job = None
        self.delete("all")
        st = self.host.timeline_state()
        w, h = self._width(), max(10, self.winfo_height())
        duration = st["duration"]
        if not duration:
            self.create_text(w / 2, h / 2, text=st.get("message") or "Open a film and its subtitles.",
                             fill=MUTED, font=(UI_FONT, 12))
            self._update_scrollbar(st)
            return
        if self.pps <= 0:
            self.pps = self.min_pps()
        self.pps = max(self.pps, self.min_pps())
        self._clamp()
        t0, t1 = self.view, self.view + self.span()
        ruler, track_top = self.RULER, self.RULER + 2
        track_bottom = track_top + self.TRACK
        wave_top, wave_bottom = track_bottom + self.GAP, h - 2
        # the film's end: nothing after it
        if self.x_of(duration) < w:
            self.create_rectangle(self.x_of(duration), 0, w, h, fill=BG, outline="")
        self.create_rectangle(0, 0, w, ruler, fill=CARD_2, outline="")
        self.create_line(0, track_bottom + self.GAP / 2, w, track_bottom + self.GAP / 2, fill=BORDER)
        # speech, shaded behind the waveform
        for s, e in st["speech"]:
            if e >= t0 and s <= t1:
                self.create_rectangle(self.x_of(s), wave_top, self.x_of(e), wave_bottom, fill=SPEECH_FILL,
                                      outline="")
        self._draw_ruler(t0, t1, ruler)
        self._draw_wave(st, t0, t1, wave_top, wave_bottom)
        if st["peaks"] is None and st.get("message"):
            self.create_text(w / 2, (wave_top + wave_bottom) / 2, text=st["message"], fill=MUTED,
                             font=(UI_FONT, 11))
        self._draw_blocks(st, t0, t1, track_top, track_bottom)
        self.create_line(0, 0, 0, h, fill=PLAYHEAD, width=2, tags="playhead")
        self.create_polygon(0, 0, 0, 0, 0, 0, fill=PLAYHEAD, outline="", tags="playhead_head")
        self.move_playhead(st)
        self._update_scrollbar(st)

    def _draw_ruler(self, t0, t1, ruler):
        step = next((s for s in (0.1, 0.2, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600)
                     if s * self.pps >= 70), 7200)
        minor = step / (5 if str(step)[0] in "15" else 4)
        k = math.floor(t0 / minor)
        while k * minor <= t1:
            t = k * minor
            x = self.x_of(t)
            major = abs(t / step - round(t / step)) < 1e-6
            self.create_line(x, ruler - (9 if major else 4), x, ruler, fill=MUTED if major else BORDER)
            if major and t >= 0:
                self.create_text(x + 3, 2, anchor="nw", text=clock(t, tenths=step < 1), fill=MUTED,
                                 font=(UI_FONT, 8))
            k += 1

    def _draw_wave(self, st, t0, t1, top, bottom):
        peaks = st["peaks"]
        if peaks is None or not len(peaks):
            return
        mid, half = (top + bottom) / 2, (bottom - top) / 2 - 1
        self.create_line(0, mid, self._width(), mid, fill=BORDER)
        a = max(0, int(t0 * PEAK_RATE))
        b = min(len(peaks), int(math.ceil(t1 * PEAK_RATE)) + 1)
        if b - a < 2:
            return
        values = peaks[a:b]
        per_px = PEAK_RATE / self.pps          # waveform values a pixel
        scale = st.get("peak_top") or 1.0
        if per_px > 1:
            # Zoomed out: the loudest in each pixel, darker, round the average (or it's a solid block).
            edges = np.arange(0, len(values), per_px).astype(np.int64)
            xs = self.x_of((a + edges) / PEAK_RATE)
            loudest = np.maximum.reduceat(values, edges)
            average = np.add.reduceat(values, edges) / np.diff(np.append(edges, len(values)))
            self._wave_shape(xs, loudest, scale, mid, half, WAVE_DIM, 1.0)
            self._wave_shape(xs, average, scale, mid, half, WAVE, 1.0)
        else:
            self._wave_shape(self.x_of((a + np.arange(len(values))) / PEAK_RATE), values, scale, mid, half, WAVE)

    def _wave_shape(self, xs, values, scale, mid, half, colour, power=0.5):
        # close up, the square root, so quiet speech still shows; zoomed out, as it is
        heights = np.clip(values / scale, 0, 1) ** power * half
        top_pts = np.column_stack((xs, mid - heights)).ravel()
        bottom_pts = np.column_stack((xs[::-1], (mid + heights)[::-1])).ravel()
        self.create_polygon(*top_pts.tolist(), *bottom_pts.tolist(), fill=colour, outline=colour)

    def _draw_blocks(self, st, t0, t1, top, bottom):
        cues, off, sel, play = st["cues"], st["offset"], st["selected"], st["playhead"]
        marked = st.get("marked") or ()
        if not cues:
            return
        starts = st["starts"]
        i = max(0, bisect.bisect_left(starts, t0 - off) - 3)
        while i < len(cues):
            cue = cues[i]
            s, e = cue["start"] + off, cue["end"] + off
            if s > t1:
                break
            if e >= t0:
                x0, x1 = self.x_of(s), self.x_of(e)
                fast = cps(cue) > CPS_LIMIT
                chosen = i == sel
                mark = not chosen and i in marked
                fill = BLUE if chosen else BLOCK_MARKED if mark else BLOCK_FAST if fast else BLOCK
                outline = ("#ffffff" if chosen else PLAYHEAD if s <= play < e else MARKED_EDGE if mark
                           else BORDER)
                self.create_rectangle(x0, top + 2, max(x1, x0 + 1), bottom - 2, fill=fill, outline=outline,
                                      width=2 if chosen or mark or s <= play < e else 1)
                # the words where the block is in view (a long line zoomed in starts off the left)
                left, right = max(x0, 0.0), min(x1, float(self._width()))
                room = right - left - 8
                if room > 14:
                    words = cue["words"].replace("\n", " / ")
                    most = int(room / self._char)
                    if len(words) > most:
                        words = words[:max(1, most - 1)] + "…"
                    self.create_text(left + 4, top + 6, anchor="nw", text=words, fill=BLOCK_TEXT,
                                     font=self._font)
                    if room > 60:
                        self.create_text(left + 4, bottom - 6, anchor="sw", text=f"{i + 1}",
                                         fill="#c9d6f5" if chosen else MUTED, font=(UI_FONT, 8))
                    if fast and room > 90:
                        self.create_text(right - 4, bottom - 6, anchor="se", text=f"{cps(cue):.0f} cps",
                                         fill="#ffffff" if chosen else AMBER, font=(UI_FONT, 8))
            i += 1
        if self._drag and self._drag.get("snapped") is not None:
            x = self.x_of(self._drag["snapped"])
            self.create_line(x, 0, x, self.winfo_height(), fill=SNAP_LINE, dash=(3, 3))

    def move_playhead(self, st=None):
        st = st or self.host.timeline_state()
        x = self.x_of(st["playhead"])
        h = max(10, self.winfo_height())
        self.coords("playhead", x, 0, x, h)
        self.coords("playhead_head", x - 6, 0, x + 6, 0, x, 9)
        state = "normal" if st["duration"] else "hidden"
        self.itemconfigure("playhead", state=state)
        self.itemconfigure("playhead_head", state=state)

    def _update_scrollbar(self, st):
        if self._scroll is None:
            return
        duration = st["duration"]
        if not duration:
            self._scroll.set(0, 1)
            return
        self._scroll.set(max(0.0, self.view / duration), min(1.0, (self.view + self.span()) / duration))

    # ---- the mouse ----

    def _hit(self, x, y):
        """(line index, "move" / "start" / "end") under the mouse, or None."""
        top = self.RULER + 2
        if not top <= y <= top + self.TRACK:
            return None
        st = self.host.timeline_state()
        t = self.t_of(x)
        off, cues = st["offset"], st["cues"]

        i = bisect.bisect_right(st["starts"], t - off + self.EDGE / self.pps) - 1
        best = None
        for j in range(max(0, i - 2), min(len(cues), i + 2)):
            x0, x1 = self.x_of(cues[j]["start"] + off), self.x_of(cues[j]["end"] + off)
            if x0 - self.EDGE <= x <= x1 + self.EDGE:
                wide = x1 - x0 > 3 * self.EDGE
                if abs(x - x0) <= self.EDGE and (wide or x < (x0 + x1) / 2):
                    kind = "start"
                elif abs(x - x1) <= self.EDGE and (wide or x >= (x0 + x1) / 2):
                    kind = "end"
                elif x0 <= x <= x1:
                    kind = "move"
                else:
                    continue
                if best is None or kind != "move":
                    best = (j, kind)
        return best

    def line_under_mouse(self):
        """The index of the line the mouse is over, or None."""
        if self._mouse is None or not self.pps or not self.host.timeline_state()["duration"]:
            return None
        hit = self._hit(*self._mouse)
        return None if hit is None else hit[0]

    def _left(self, _event):
        self._mouse = None

    def _right_press(self, event):
        self.focus_set()
        self._mouse = (event.x, event.y)
        i = None if self._drag else self.line_under_mouse()
        if i is not None:
            self.host.timeline_halve(i)

    def _hover(self, event):
        self._mouse = (event.x, event.y)
        hit = self._hit(event.x, event.y)
        cursor = ("sb_h_double_arrow" if hit and hit[1] != "move" else "fleur" if hit else
                  "hand2" if event.y > self.RULER + 2 + self.TRACK or event.y < self.RULER else "")
        if self.cget("cursor") != cursor:
            self.configure(cursor=cursor)

    def _press(self, event):
        self.focus_set()
        st = self.host.timeline_state()
        if not st["duration"]:
            return
        hit = self._hit(event.x, event.y)
        if hit is None:
            self._drag = {"kind": "scrub"}
            self.host.timeline_seek(max(0.0, self.t_of(event.x)), final=False)
            return
        i, kind = hit
        if event.state & 0x0005:        # Ctrl or Shift: choose several lines, no drag
            self._drag = None
            self.host.timeline_mark(i, extend=bool(event.state & 0x0001))
            return
        cue = st["cues"][i]
        self._drag = {"kind": kind, "i": i, "x": event.x, "moved": False, "applied": 0.0,
                      "start": cue["start"] + st["offset"], "end": cue["end"] + st["offset"], "snapped": None}
        self.host.timeline_select(i, seek=False)

    def _snap(self, st, times):
        """The nearest speech edge, line edge or playhead to any of `times`, within SNAP
        pixels: (target, which of times), or None."""
        if not st["snap"]:
            return None
        reach = self.SNAP / self.pps
        targets = [st["playhead"]]
        for s, e in st["snap_to"]:
            if e >= self.view - reach and s <= self.view + self.span() + reach:
                targets += [s, e]
        best = None
        for k, t in enumerate(times):
            for target in targets:
                d = abs(target - t)
                if d <= reach and (best is None or d < best[0]):
                    best = (d, target, k)
        return None if best is None else best[1:]

    def _motion(self, event):
        self._mouse = (event.x, event.y)
        d = self._drag
        if not d:
            return
        st = self.host.timeline_state()
        if d["kind"] == "scrub":
            self.host.timeline_seek(min(max(0.0, self.t_of(event.x)), st["duration"]), final=False)
            self.move_playhead()
            return
        if not d["moved"] and abs(event.x - d["x"]) < 3:
            return          # a click, not a drag
        d["moved"] = True
        dt = (event.x - d["x"]) / self.pps
        d["snapped"] = None
        if d["kind"] == "move":
            want = dt
            snap = self._snap(st, [d["start"] + dt, d["end"] + dt])
            if snap is not None:
                target, k = snap
                want = target - (d["start"] if k == 0 else d["end"])
                d["snapped"] = target
            got = self.host.timeline_edit("move", d["i"], want - d["applied"])
            d["applied"] += got
        else:
            t = (d["start"] if d["kind"] == "start" else d["end"]) + dt
            snap = self._snap(st, [t])
            if snap is not None:
                t = d["snapped"] = snap[0]
            self.host.timeline_edit(d["kind"], d["i"], t)
        # carry on scrolling when dragged past an edge
        if event.x > self._width() - 10:
            self.view += self.span() * 0.02
        elif event.x < 10:
            self.view -= self.span() * 0.02
        self.redraw(soon=True)

    def _release(self, event):
        d, self._drag = self._drag, None
        if not d:
            return
        if d["kind"] == "scrub":
            st = self.host.timeline_state()
            self.host.timeline_seek(min(max(0.0, self.t_of(event.x)), st["duration"]), final=True)
        elif d["moved"]:
            self.host.timeline_edit_done(d["kind"], d["i"])
        else:
            self.host.timeline_select(d["i"], seek=True)
        self.redraw()

    def _wheel(self, event, delta=None):
        delta = event.delta if delta is None else delta
        if not self.host.timeline_state()["duration"]:
            return "break"
        if event.state & 0x0001:        # Shift: scroll
            self.scroll_to(self.view - (1 if delta > 0 else -1) * self.span() * 0.1)
        else:                           # zoom about the mouse
            self.set_zoom(self.pps * (1.25 if delta > 0 else 0.8), about=event.x)
        return "break"
