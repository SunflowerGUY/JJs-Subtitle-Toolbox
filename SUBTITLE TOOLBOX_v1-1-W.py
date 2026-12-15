"""
JJ's Subtitle Toolbox -- JELLY-JAZZ SOFTWARE.

A film preview for working on subtitles only: no video editing at all.
Version 0.1 (30 Oct 2026): the preview and the timing tools.

- Open a film and an SRT file; the lines are shown over the picture as it
  plays or steps through.
- Timing: move every line -2 s, -1 s, -100 ms, +100 ms, +1 s, +2 s;
  Reset to zero; Find timing (matches the lines to the film's speech).
- Save SRT writes the lines with the timing applied.
- The Whisper & Cross-check workspace makes an SRT from the film's speech, as
  JJ's Transcriber does (toolbox_whisper.py), and fixes its words from an
  online copy (toolbox_crosscheck.py). Version 0.2 (4 Nov 2026) put the two together.
  Version 0.12 (29 Nov 2026) can instead retime the online file to this copy of the film,
  for one made for a different edit (toolbox_retime.py).
  Version 0.13 (29 Nov 2026) puts back music marks that OCR read as J' or J"
  (toolbox_music.py).
  Version 0.15 (29 Nov 2026) says when the graphics card can't be used with the Whisper
  Pack, and which pack to get (toolbox_whisper.py).
  Version 0.14 (29 Nov 2026) adds the Subtitles Online menu: links to subtitle websites.
  Version 0.16 (29 Nov 2026) drops the big name under the menu bar and shows the
  workspaces as rainbow tabs (toolbox_tabs.py).
  Version 0.17 (1 Dec 2026) gives each tab its own solid colour, muted unless open.
- The Subtitle Editor (version 0.3, 5 Nov 2026) edits the open subtitles' words and
  times beside the film preview, with checks, find and replace, and saving in any
  text format.

The preview, Play, the sound and Find timing come from Little Freddy 2.1
(LITTLE FREDDY_v2-1-W.py). The look is the JJ Stylish Dashboard
(jj_stylish_dashboard_ctk.py, copied into this folder).

Requires: pip install customtkinter Pillow   (tkinterdnd2 optional, for drops)
"""

import os
import sys
import io
import re
import math
import time
import datetime
import json
import array
import bisect
import queue
import shutil
import tempfile
import textwrap
import threading
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image as PilImage, ImageTk

import jj_stylish_dashboard_ctk as jj
import jj_about_coffee_ctk as about   # Help > About with the coffee support (4 Nov 2026)
import jj_ffmpeg_info_ctk as ffinfo   # Help > FFmpeg Info
import jj_problem_report_ctk as problems   # Help > Save a Problem Report
import toolbox_getting_started as started   # Help > Getting Started, and at startup
import toolbox_whisper as tw
import toolbox_packmaker as packmaker   # Get the Whisper Pack: downloads it (0.18, 10 Dec 2026)
import toolbox_crosscheck as cc
import toolbox_retime as rt
import toolbox_music as tm
import toolbox_convert as tc
import toolbox_ocr as tocr
import toolbox_drift as td
import toolbox_sound as ts   # the sound on the film's clock, and damaged files (1.1)
from toolbox_tabs import RainbowTabs
# v0.4 (Adrian, 6 Nov 2026): Measure Drift settles each correction on the lines' first second,
# not their whole length, which left them 0.29 s early against Adrian's hand timing.
td.REFINE_HEAD = 1.0
import toolbox_finetime as ft
import toolbox_devlog as dev
import toolbox_recovery as rec
import toolbox_timeline as tl
import toolbox_case as tcase   # Sentence Case, for subtitles in capitals (8 Nov 2026)
import toolbox_spell as tspell  # Spell Check in the Subtitle Editor (12 Nov 2026)
from tkinter import ttk
from jj_stylish_dashboard_ctk import (BG, CARD, CARD_2, INSET, BORDER, TEXT, MUTED, DISABLED, BLUE,
                                      GREEN, AMBER, RED, LINK, UI_FONT, MONO_FONT)

# Drag and drop (a film or an SRT dropped on the preview opens it) needs the
# tkinterdnd2 add-on; without it everything else works, just without drops.
try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
except ImportError:
    TkinterDnD = DND_FILES = None


APP_NAME = "JJ's Subtitle Toolbox"   # "JJ's" added (Adrian, 5 Nov 2026)
APP_VERSION = "1.1.W"
def _build_date():
    """The EXE's own date (or the script's, run as a script), so it never needs typing in
    (Adrian, 2 Nov 2026: the title still said 30 October after later builds)."""
    path = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)
    try:
        stamp = time.localtime(os.path.getmtime(path))
    except OSError:
        return "unknown"
    return f"{stamp.tm_mday} {time.strftime('%B %Y', stamp)}"


BUILD_DATE = _build_date()

SELECTED_ROW = "#223b6c"  # the selected row of a list (the style's SELECTED)
TIP_BG = "#fde68a"      # hover tooltips: soft yellow with black text, easy to read (as in Freddy)
TIP_TEXT = "#000000"
FIELD_BG = "#ffffff"        # the Files card's film and subtitle names: white boxes (Adrian, 3 Nov 2026),
FIELD_TEXT = "#111827"      # with near-black names,
FIELD_EMPTY = "#6b7280"     # and a grey "(none)"
TIP_BORDER = "#d4a017"
LINE_HEAD = "#fb923c"   # the line under the picture: CURRENT CAPTION in orange (Adrian, 31 Oct 2026),
LINE_TIMES = GREEN      # its times in green,
LINE_WORDS = "#fde047"  # and its words in yellow
STEP_GREEN = "#15803d"  # the step numbers' green on the yellow (deeper than GREEN, so it reads)
STEP_DIM = "#a16207"    # the step to do next pulses between the yellow and this
APPLY_ORANGE = ("#e8730c", "#ff8c2a")    # Apply Correction, until it's applied (fill, hover)
WHISPER_ORANGE = APPLY_ORANGE[1]         # the words while a Whisper model downloads or Whisper listens
APPLIED_GREEN = ("#15803d", "#1f9d4c")   # ... and once it is, with a tick
FINE_DOT = "#5eead4"       # the chart's dots for the lines Fine Timing moved (a soft teal)
MENU_SIZE, MENU_BAR_SIZE = 11, 14   # the drop-downs and the bar (Adrian, 6 Nov 2026: one up from the style's)
AFTER_GREEN = "#001c0c"     # the drift chart's background in "After correction": a very deep green (Adrian's)
# The big save buttons follow the same rule (Adrian, 2 Nov 2026): orange until this timing
# (or these corrections) is saved that way, then green with a tick.
SAVE_SRT_LABELS = ("Save as a New SRT", "✓  Saved as a New SRT")
WHISPER_EDIT_LABELS = ("Save into Whisper's SRT", "✓  Saved into Whisper's SRT")   # Edit the Words (8 Nov 2026)
SAVE_FILM_LABELS = ("Save Video with Embedded SRT", "✓  Video Saved with Embedded SRT")
WHISPER_SAVE_LABELS = ("Save Transcribed SRT", "✓  Transcribed SRT Saved")

FFMPEG_BINARY_NAME = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
FFPROBE_BINARY_NAME = "ffprobe.exe" if sys.platform == "win32" else "ffprobe"
# Freddy's own FFmpeg (it has the Whisper filter built in), used until the
# Toolbox has its own copy beside it.
FREDDY_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "LITTLE FREDDY")

# .vob, .mpg and .mpeg (11 Nov 2026): old DVD home movies (Nero etc.). Copied into MKV their
# missing timestamps need +genpts, which Save Film already has. Commercial discs: MakeMKV.
VIDEO_EXTS = (".mp4", ".mov", ".mkv", ".avi", ".mxf", ".m4v", ".wmv", ".webm", ".ts", ".m2ts",
              ".vob", ".mpg", ".mpeg")
VIDEO_FILTERS = [("Video files", " ".join("*" + e for e in VIDEO_EXTS)), ("All files", "*.*")]

# DVD files (11 Nov 2026): their subtitle tracks often start minutes in (A Passage to India:
# 2:50), past the ~1.5 minutes FFmpeg looks at by default, so they went unseen
# (and the Toolbox didn't say the film has subtitles). Reading up to
# 400 MB / 10 minutes finds them, about half a second more when the film opens.
DVD_EXTS = (".vob", ".mpg", ".mpeg")


def deep_look(path):
    """FFmpeg / ffprobe options, before -i, so a DVD file's late subtitle tracks are found."""
    if os.path.splitext(str(path))[1].lower() in DVD_EXTS:
        return ["-probesize", "400M", "-analyzeduration", "600M"]
    return []

SRT_FILTERS = [("SRT subtitles", "*.srt"), ("All files", "*.*")]
# Any text subtitle file opens (5 Nov 2026): SRT as it is, the others through the converter.
SUBTITLE_FILTERS = [("Subtitle files", " ".join("*" + e for e in tc.READ_EXTS)), ("SRT subtitles", "*.srt"),
                    ("All files", "*.*")]

# Standard window-suppression flags for Windows compiled GUI EXEs (e.g. PyInstaller --noconsole)
SUBPROCESS_WINDOW_KWARGS = {}
if sys.platform == "win32":
    _startupinfo = subprocess.STARTUPINFO()
    _startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    _startupinfo.wShowWindow = 0  # SW_HIDE
    SUBPROCESS_WINDOW_KWARGS = {
        "startupinfo": _startupinfo,
        "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
    }


def full_speed(proc):
    """Windows 11 can treat a hidden FFmpeg as background work ("power
    throttling" / EcoQoS) and keep it on the slow efficiency cores. This
    tells Windows not to. Does nothing elsewhere, or if Windows refuses.
    (From Little Freddy.)"""
    if sys.platform != "win32" or proc is None:
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class PowerThrottlingState(ctypes.Structure):
            _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG),
                        ("StateMask", wintypes.ULONG)]

        kernel32 = ctypes.windll.kernel32
        kernel32.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                                   wintypes.DWORD]
        state = PowerThrottlingState(1, 0x1, 0x0)  # PROCESS_POWER_THROTTLING_EXECUTION_SPEED, off
        return bool(kernel32.SetProcessInformation(wintypes.HANDLE(int(proc._handle)), 4,  # ProcessPowerThrottling
                                                   ctypes.byref(state), ctypes.sizeof(state)))
    except Exception:
        return False


# ---------------------------------------------------------------- SRT files

SRT_TIME = re.compile(r"(\d+):(\d\d):(\d\d)[,.](\d+)\s*-->\s*(\d+):(\d\d):(\d\d)[,.](\d+)")


def read_srt_file(path):
    """An SRT file's text, whatever its character set: UTF-8 (with or without
    a BOM), UTF-16 if it says so, otherwise Windows' own (CP1252)."""
    with open(path, "rb") as fh:
        raw = fh.read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", "replace")


def parse_srt(text):
    """The lines of an SRT, in time order, as dicts: start and end (seconds),
    raw (the text as written, tags and all, for saving), words (tags taken
    out, for showing) and italic."""
    cues = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n").replace("\r", "\n")):
        lines = block.strip("\n").split("\n")
        for n, line in enumerate(lines[:2]):
            m = SRT_TIME.search(line)
            if not m:
                continue
            g = [int(v) for v in m.groups()]
            start = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 10 ** len(m.group(4))
            end = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 10 ** len(m.group(8))
            raw = "\n".join(lines[n + 1:]).strip("\n")
            words = re.sub(r"<[^>]*>|\{[^}]*\}", "", raw).replace("\\N", "\n").strip()
            if words:
                cues.append({"start": start, "end": end, "raw": raw, "words": words,
                             "italic": "<i>" in raw.lower()})
            break
    cues.sort(key=lambda cue: cue["start"])
    return cues


def srt_stamp(seconds):
    ms = max(0, round(seconds * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def build_srt(cues, shift):
    """SRT text of `cues` with every line moved `shift` seconds (+ later),
    numbered from 1. Lines that would end before 0:00 are left out, and ones
    that would start before it start at 0:00 (as in Freddy)."""
    blocks = []
    for cue in cues:
        start, end = cue["start"] + shift, cue["end"] + shift
        if end <= 0:
            continue
        blocks.append(f"{len(blocks) + 1}\n{srt_stamp(max(0.0, start))} --> {srt_stamp(end)}\n{cue['raw']}")
    return "\n\n".join(blocks) + "\n"


# ---------------------------------------------------------------- Find timing

def match_speech(ffmpeg, film, track, cues, reach=60.0, on_start=None, pan=None):
    """(shift, sure) moving `cues` [(start, end)] to line up best with the
    speech in the film's sound track `track`, within +-reach seconds, or
    None if there's no clear best. From Little Freddy (_match_speech):

    Speech is told from music and noise by its syllable rhythm: the loudness
    of the 300-3000 Hz band (voices) rising and falling 3-8 times a second.
    FFmpeg gives that band's power 100 times a second; the rhythm is picked
    out of it (a band-pass filter), taken every 0.1 s, and each shift scored
    by how much rhythm falls inside the lines. On A Farewell to Arms this
    found +10.0 s, the same in every 20 minutes of the film.

    on_start(proc) is handed the FFmpeg process, so it can be stopped (Abort).
    pan: an FFmpeg 'pan' filter for surround sound (toolbox_whisper.build_downmix),
    so the speech in the centre channel isn't buried by music and effects from
    the other five (Back to the Future in 5.1 gave no clear match without it)."""
    cmd = [ffmpeg, "-hide_banner", "-v", "error", "-i", film, "-map", f"0:a:{track}", "-vn",
           "-ac", "1", "-af", ts.KEEP_TIME + "," + (pan + "," if pan else "") + "highpass=f=300,lowpass=f=3000,aresample=8000,"
           "aeval=val(0)*val(0),lowpass=f=40,aresample=100", "-f", "f32le", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            stdin=subprocess.DEVNULL, **SUBPROCESS_WINDOW_KWARGS)
    full_speed(proc)
    if on_start:
        on_start(proc)
    out, _err = proc.communicate(timeout=1800)
    if proc.returncode != 0 or len(out) < 4 * 6000:
        return None
    power = array.array("f")
    power.frombytes(out[:len(out) // 4 * 4])
    # The 3-8 Hz rhythm of the log power: a band-pass biquad (RBJ, 100 samples a second).
    w0 = 2 * math.pi * math.sqrt(3 * 8) / 100
    alpha = math.sin(w0) / (2 * (math.sqrt(3 * 8) / 5))
    a0 = 1 + alpha
    b0, b2, a1, a2 = alpha / a0, -alpha / a0, -2 * math.cos(w0) / a0, (1 - alpha) / a0
    x1 = x2 = y1 = y2 = 0.0
    rhythm, total, count = [], 0.0, 0
    log = math.log
    for p in power:
        x = log(max(p, 0.0) + 1e-12)
        y = b0 * x + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, x, y1, y
        total += y * y
        count += 1
        if count == 10:  # every 0.1 s
            rhythm.append(log(math.sqrt(total / 10) + 1e-6))
            total, count = 0.0, 0
    if len(rhythm) < 600 or not cues:
        return None
    middle = sorted(rhythm)[len(rhythm) // 2]
    rhythm = [max(-3.0, min(3.0, r - middle)) for r in rhythm]
    mean = sum(rhythm) / len(rhythm)
    prefix = [0.0]
    for r in rhythm:
        prefix.append(prefix[-1] + r - mean)
    n = len(rhythm)
    spans = [(int(s * 10), int(e * 10)) for s, e in cues if e > s]
    covered = sum(b - a for a, b in spans) or 1
    steps = int(reach * 10)
    scores = []
    for lag in range(-steps, steps + 1):
        score = 0.0
        for a, b in spans:
            a2_, b2_ = min(n, max(0, a + lag)), min(n, max(0, b + lag))
            score += prefix[b2_] - prefix[a2_]
        scores.append(score / covered)
    best = max(range(len(scores)), key=scores.__getitem__)
    avg = sum(scores) / len(scores)
    spread = math.sqrt(sum((s - avg) ** 2 for s in scores) / len(scores)) or 1e-9
    # Sure: the best stands well clear of the rest, away from its own peak (+-1 s).
    rest = [s for k, s in enumerate(scores) if abs(k - best) > 10]
    clear = (scores[best] - max(rest)) / spread if rest else 0
    if (scores[best] - avg) / spread < 3 or clear < 0.3:
        return None
    return round((best - steps) / 10, 1), clear >= 1.0


# ---------------------------------------------------------------- the busy spinner


def _swap_in(part, out):
    """Put a finished copy in place of the film it was made from (Save Film over a
    [SBT] copy). Something may still be reading the film for a moment (a still
    frame, the speech), so it tries for a few seconds. If it still can't, the new copy is
    kept as "<name> (new)" and the old one is left as it was. Returns (ok, error)."""
    last = None
    for _try in range(20):
        try:
            os.replace(part, out)
            return True, ""
        except PermissionError as exc:
            last = exc
            time.sleep(0.25)
    stem, ext = os.path.splitext(out)
    keep = stem + " (new)" + ext
    try:
        os.replace(part, keep)
    except OSError as exc:
        return False, f"Couldn't replace the film ({last}), nor keep the new copy: {exc}"
    return False, (f"The film is in use, so it wasn't replaced. "
                   f"The new copy is saved as {os.path.basename(keep)}.")

def is_whisper_progress(text):
    """Whisper's status words while a model downloads or Whisper listens (Adrian, 9 Nov 2026).
    Not Measure Drift's "Listening to the film's speech...", which isn't Whisper."""
    return text.startswith(("Downloading the", "Listening:", "Listening (", "Listening to the speech"))


class BusyOverlay:
    """A large spinning ring in a dark panel, centred over the whole window, while a long
    job runs (Adrian, 2 Nov 2026: Save Film's progress wasn't evident enough). It sits on
    top of every workspace and doesn't stop the window being used. show(title, detail),
    set_detail(detail), hide(); the time taken so far counts up under the title (from
    started, a time.monotonic(), if given). Measure Drift has it too (Adrian, 3 Nov 2026)."""

    SIZE = 150          # the ring's box, in pixels
    WIDTH = 14          # the ring's thickness

    def __init__(self, app):
        self._app = app
        self._panel = None
        self._job = None
        self._angle = 0
        self._started = 0.0
        self._on_abort = None

    def _build(self):
        p = ctk.CTkFrame(self._app, fg_color=CARD_2, corner_radius=8, border_width=2, border_color=BLUE)
        size = self.SIZE
        self._ring = tk.Canvas(p, width=size, height=size, bg=CARD_2, highlightthickness=0, bd=0)
        self._ring.pack(padx=60, pady=(34, 14))
        inset = self.WIDTH
        self._ring.create_oval(inset, inset, size - inset, size - inset, outline=BORDER, width=self.WIDTH)
        self._arc = self._ring.create_arc(inset, inset, size - inset, size - inset, start=90, extent=-100,
                                          style="arc", outline=BLUE, width=self.WIDTH)
        self._title = ctk.CTkLabel(p, text="", font=ctk.CTkFont(size=24, weight="bold"), text_color=TEXT)
        self._title.pack(padx=40)
        self._detail_fonts = (ctk.CTkFont(size=14), ctk.CTkFont(size=17, weight="bold"))    # plain, downloading
        self._detail = ctk.CTkLabel(p, text="", font=self._detail_fonts[0], text_color=MUTED, wraplength=520)
        self._detail.pack(padx=40, pady=(6, 0))
        self._clock = ctk.CTkLabel(p, text="", font=ctk.CTkFont(family=MONO_FONT, size=18, weight="bold"),
                                   text_color=BLUE)
        self._clock.pack(padx=40, pady=(10, 30))
        # Only for a job long enough to need it: see show(abort=...)
        self._abort_btn = ArtButton(p, "ABORT", text="Abort", kind="danger", height=32, width=90,
                                    command=lambda: self._on_abort and self._on_abort())
        self._panel = p

    def show(self, title, detail="", started=None, abort=None):
        if self._panel is None:
            self._build()
        self._title.configure(text=title)
        self._paint_detail(detail)
        self._on_abort = abort
        if abort is not None:
            self._abort_btn.pack(pady=(0, 26))
        else:
            self._abort_btn.pack_forget()
        self._started = time.monotonic() if started is None else started
        self._panel.place(relx=0.5, rely=0.5, anchor="center")
        self._panel.lift()
        if self._job is None:
            self._spin()

    def _paint_detail(self, detail):
        progress = is_whisper_progress(detail)
        self._detail.configure(text=detail, text_color=WHISPER_ORANGE if progress else MUTED,
                               font=self._detail_fonts[progress])

    def set_detail(self, detail):
        if self._panel is not None:
            self._paint_detail(detail)

    def hide(self):
        if self._job is not None:
            self._app.after_cancel(self._job)
            self._job = None
        if self._panel is not None:
            self._panel.place_forget()

    def _spin(self):
        self._angle = (self._angle - 9) % 360
        # the arc grows and shrinks as it turns, so it's plainly moving
        sweep = 60 + 60 * (1 + math.sin(math.radians(self._angle * 2))) / 2
        self._ring.itemconfigure(self._arc, start=self._angle, extent=-sweep)
        took = int(time.monotonic() - self._started)
        self._clock.configure(text=f"{took // 60}:{took % 60:02d}")
        self._panel.lift()
        self._job = self._app.after(30, self._spin)


class NoticeOverlay:
    """Something worth stopping for, in a panel like BusyOverlay's but with no spinner and an
    amber border, over the middle of the window (Adrian, 28 Nov 2026: "This film has
    subtitles" was a plain Windows information box, too easy to pass over). OK, Enter or Esc
    puts it away, as does opening another film or Close Project. It doesn't stop the window
    being used. show(title, name, highlight, text, picture), hide(). highlight (large, boxed) or picture
    (an image file, shown at half its size) can be left out."""

    def __init__(self, app):
        self._app = app
        self._panel = None
        for key in ("<Return>", "<Escape>"):
            app.bind(key, lambda _e: self.hide(), add="+")

    def _build(self):
        p = ctk.CTkFrame(self._app, fg_color=CARD_2, corner_radius=8, border_width=3, border_color=AMBER)
        self._title = ctk.CTkLabel(p, text="", font=ctk.CTkFont(size=24, weight="bold"), text_color=AMBER)
        self._title.pack(padx=50, pady=(34, 10))
        self._name = ctk.CTkLabel(p, text="", font=ctk.CTkFont(size=15), text_color=TEXT, wraplength=560)
        self._name.pack(padx=50)
        box = self._box = ctk.CTkFrame(p, fg_color=INSET, corner_radius=8)
        self._highlight = ctk.CTkLabel(box, text="", font=ctk.CTkFont(size=18, weight="bold"), text_color=TEXT,
                                       wraplength=520, justify="left")
        self._highlight.pack(padx=20, pady=12)
        self._picture = ctk.CTkLabel(p, text="")
        self._art = {}      # image file -> CTkImage
        self._text = ctk.CTkLabel(p, text="", font=ctk.CTkFont(size=14), text_color=TEXT, wraplength=560,
                                  justify="center")
        self._text.pack(padx=50, pady=(16, 0))
        jj.AccentButton(p, text="OK", width=150, height=36, command=self.hide).pack(pady=(22, 28))
        self._panel = p

    def show(self, title, name, highlight="", text="", picture=None):
        if self._panel is None:
            self._build()
        self._title.configure(text=title)
        self._name.configure(text=name)
        self._highlight.configure(text=highlight)
        self._text.configure(text=text)
        self._box.pack_forget()
        self._picture.pack_forget()
        if highlight:
            self._box.pack(padx=50, pady=(14, 0), fill="x", before=self._text)
        if picture:
            if picture not in self._art:
                image = PilImage.open(picture)
                self._art[picture] = ctk.CTkImage(image, size=(image.width // 2, image.height // 2))
            self._picture.configure(image=self._art[picture])
            self._picture.pack(padx=30, pady=(14, 0), before=self._text)
        self._panel.place(relx=0.5, rely=0.5, anchor="center")
        self._panel.lift()
        self._app.bell()

    def hide(self):
        if self._panel is not None:
            self._panel.place_forget()


# ---------------------------------------------------------------- 3D buttons

class Button3D(tk.Canvas):
    """A raised key (Adrian, 31 Oct 2026): a shaded face with a bright top
    edge, sitting on a darker base; pressed, it sinks onto the base.
    kind="plain" (slate), "primary" (blue) or "danger" (crimson). Disabled,
    it's flat and dark, so it never looks clickable when it isn't (as the JJ
    AccentButton). configure(state=, text=, command=) and cget work as on a
    CTkButton."""

    # (top of face, bottom of face, base)
    _KINDS = {"plain": ("#3a4c80", "#222f58", "#121a33"),
              "primary": ("#64a8ff", "#2b6fe0", "#173f86"),
              "danger": ("#dc4570", "#9c1c42", "#5a0f26")}
    _DISABLED = ("#232b4a", "#1f2742", "#151b31")
    _BASE = 3        # how far the face stands above its base, in pixels
    _cache = {}

    def __init__(self, parent, text="", command=None, kind="plain", height=30, width=60,
                 font_size=12, state="normal", bg=CARD):
        super().__init__(parent, width=width, height=height + self._BASE, bg=bg, highlightthickness=0, bd=0)
        self._text, self._command, self._kind = text, command, kind
        self._state, self._look = state, "normal"
        self._font = (UI_FONT, font_size, "bold")
        self._photo = None
        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<Enter>", lambda _e: self._set_look("hover"))
        self.bind("<Leave>", lambda _e: self._set_look("normal"))
        self.bind("<ButtonPress-1>", lambda _e: self._set_look("down"))
        self.bind("<ButtonRelease-1>", self._release)

    def set_size(self, height, font_size):
        """Taller or shorter, with bigger or smaller lettering."""
        self._font = (UI_FONT, font_size, "bold")
        super().configure(height=height + self._BASE)
        self._draw()

    def configure(self, cnf=None, **kw):
        changed = False
        for key, attr in (("state", "_state"), ("text", "_text"), ("command", "_command")):
            if key in kw:
                setattr(self, attr, kw.pop(key))
                changed = True
        if kw or cnf:
            super().configure(cnf, **kw)
        if changed:
            self._draw()

    config = configure

    def cget(self, key):
        if key in ("state", "text", "command"):
            return getattr(self, "_" + key)
        return super().cget(key)

    def _set_look(self, look):
        self._look = look
        self._draw()

    def _release(self, event):
        inside = 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height()
        self._set_look("hover" if inside else "normal")
        if inside and self._state != "disabled" and self._command:
            self._command()

    def _draw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 8 or h < 8:
            return
        disabled = self._state == "disabled"
        look = "disabled" if disabled else self._look
        self._photo = ImageTk.PhotoImage(self._face(w, h, self._kind, look, self.cget("bg")))
        self.delete("all")
        self.create_image(0, 0, image=self._photo, anchor="nw")
        sink = self._BASE if look == "down" else 0
        face_h = h - self._BASE
        self.create_text(w / 2, sink + face_h / 2, text=self._text, font=self._font,
                         fill=DISABLED if disabled else "#ffffff")

    @classmethod
    def _face(cls, w, h, kind, look, bg):
        key = (w, h, kind, look, bg)
        if key in cls._cache:
            return cls._cache[key]
        from PIL import ImageDraw
        s = 3                                  # drawn 3x size, then shrunk: smooth corners
        W, H, base = w * s, h * s, cls._BASE * s
        top, bottom, under = cls._DISABLED if look == "disabled" else cls._KINDS[kind]
        if look == "hover":
            top, bottom = _blend(top, "#ffffff", 0.12), _blend(bottom, "#ffffff", 0.08)
        elif look == "down":
            top, bottom = _blend(bottom, "#000000", 0.1), top   # lit from below: pushed in
        radius = 7 * s
        face_h = H - base
        sink = base if look == "down" else 0
        img = PilImage.new("RGB", (W, H), bg)
        draw = ImageDraw.Draw(img)
        if look != "down":                     # the base the key stands on
            draw.rounded_rectangle((0, base, W - 1, H - 1), radius, fill=under)
        mask = PilImage.new("L", (W, face_h), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, W - 1, face_h - 1), radius, fill=255)
        shade = PilImage.linear_gradient("L").resize((W, face_h))
        face = PilImage.composite(PilImage.new("RGB", (W, face_h), bottom),
                                  PilImage.new("RGB", (W, face_h), top), shade)
        img.paste(face, (0, sink), mask)
        if look != "disabled":                 # a bright edge along the top
            edge = PilImage.new("L", (W, face_h), 0)
            ImageDraw.Draw(edge).rounded_rectangle((s, s, W - 1 - s, face_h - 1 - s), radius - s,
                                                   outline=255, width=s)
            fade = PilImage.linear_gradient("L").resize((W, face_h)).point(lambda v: max(0, 110 - v))
            edge = PilImage.composite(fade, PilImage.new("L", (W, face_h), 0), edge)
            light = PilImage.new("RGB", (W, face_h), "#ffffff")
            img.paste(light, (0, sink), edge)
        result = img.resize((w, h), PilImage.LANCZOS)
        if len(cls._cache) > 200:
            cls._cache.clear()
        cls._cache[key] = result
        return result


# ---------------------------------------------------------------- picture buttons

# Adrian's Pale Blue Buttons (31 Oct 2026): the timing buttons, drawn in Photoshop
# with their words on them. Beside the script in ARTWORK, or inside the EXE.
BUTTON_ART = (os.path.join(sys._MEIPASS, "Pale Blue Buttons") if hasattr(sys, "_MEIPASS") else
              os.path.join(os.path.dirname(os.path.abspath(__file__)), "ARTWORK", "Pale Blue Buttons"))
# The band under the picture that holds the subtitles (make_carbon_band.py draws it).
BAND_ART = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "carbon_band.png")
# DVD or Blu-ray picture subtitles -> OCR -> SRT, in NoticeOverlay (make_picture_subs.py draws it).
PICTURE_SUBS_ART = os.path.join(os.path.dirname(BAND_ART), "picture_subs.png")


class ArtButton(Button3D):
    """A Button3D that shows one of Adrian's button pictures instead of drawing
    its own: brighter under the mouse, darker and lower while pressed, grey and
    dim while disabled. Its height follows its width, keeping the picture's
    shape. Without the picture it falls back to a drawn Button3D."""

    _art = {}   # file name -> the picture, trimmed to what's drawn

    def __init__(self, parent, art, text="", **kw):
        self._image = self._load_art(art)
        kw.pop("font_size", None)
        width = kw.pop("width", 60)
        super().__init__(parent, text=text, width=width, **kw)
        if self._image is not None:
            self._aspect = self._image.width / self._image.height
            tk.Canvas.configure(self, height=round(width / self._aspect))
            self.bind("<Configure>", self._fit, add="+")

    @classmethod
    def _load_art(cls, name):
        if name not in cls._art:
            try:
                img = PilImage.open(os.path.join(BUTTON_ART, f"{name} (Pale Blue Button).png")).convert("RGBA")
                cls._art[name] = img.crop(img.getbbox())
            except (OSError, ValueError, TypeError):
                cls._art[name] = None
        return cls._art[name]

    def _fit(self, event):
        height = max(8, round(event.width / self._aspect))
        if abs(height - event.height) > 1:
            tk.Canvas.configure(self, height=height)

    def set_size(self, height, font_size):
        """Fixed-width buttons (Reset) grow with the column; the others follow it."""
        if self._image is None:
            return super().set_size(height, font_size)
        if not self.winfo_manager() == "grid" and not self.pack_info().get("expand"):
            tk.Canvas.configure(self, width=round(height * self._aspect))

    def _draw(self):
        if self._image is None:
            return super()._draw()
        w, h = self.winfo_width(), self.winfo_height()
        if w < 8 or h < 8:
            return
        look = "disabled" if self._state == "disabled" else self._look
        sink = max(1, round(h * 0.04)) if look == "down" else 0
        self._photo = ImageTk.PhotoImage(self._look_of(self._image, w, h - sink, look))
        self.delete("all")
        self.create_image(w // 2, sink, image=self._photo, anchor="n")

    _looks = {}

    @classmethod
    def _look_of(cls, image, w, h, look):
        key = (id(image), w, h, look)
        if key not in cls._looks:
            from PIL import ImageEnhance
            scale = min(w / image.width, h / image.height)
            img = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))),
                               PilImage.LANCZOS)
            alpha = img.getchannel("A")
            if look == "hover":
                img = ImageEnhance.Brightness(img).enhance(1.12)
            elif look == "down":
                img = ImageEnhance.Brightness(img).enhance(0.82)
            elif look == "disabled":   # flat and dark, so it never looks clickable
                img = ImageEnhance.Brightness(img.convert("L").convert("RGBA")).enhance(0.38)
            img.putalpha(alpha)
            if len(cls._looks) > 300:
                cls._looks.clear()
            cls._looks[key] = img
        return cls._looks[key]


# ---------------------------------------------------------------- jog wheel

class JogWheel(tk.Canvas):
    """A notched wheel, seen side on, like a colour grader's: drag it left or
    right and it turns under the mouse, calling `on_turn(ms)` as it goes.
    10 ms per pixel; Shift is fine (1 ms), Ctrl is fast (100 ms). The mouse
    wheel over it turns 100 ms a click (10 ms with Shift)."""

    _STEP = math.radians(3)    # angle between notches (twice as many, Adrian, 31 Oct 2026)
    _MS_PER_PX = {"fine": 1, "normal": 10, "fast": 100}

    def __init__(self, parent, on_turn, height=30):
        super().__init__(parent, height=height, bg=CARD, highlightthickness=0, bd=0, cursor="sb_h_double_arrow")
        self._on_turn = on_turn
        self._angle = 0.0
        self._enabled = True
        self._last_x = None
        self._spare_ms = 0.0
        self._spin_job = None
        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<MouseWheel>", self._wheel)
        self.bind("<Enter>", lambda _e: self._draw(hover=True))
        self.bind("<Leave>", lambda _e: self._draw())

    def set_enabled(self, enabled):
        self._enabled = enabled
        self.configure(cursor="sb_h_double_arrow" if enabled else "arrow")
        self._draw()

    def _radius(self):
        return max(1, self.winfo_width() / 2 - 10)

    def _draw(self, hover=False):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 30:
            return
        r = h / 2
        # the slot the wheel sits in: a dark pill
        self.create_oval(0, 0, h, h, fill=INSET, outline="")
        self.create_oval(w - h, 0, w, h, fill=INSET, outline="")
        self.create_rectangle(r, 0, w - r, h, fill=INSET, outline="")
        cx, radius = w / 2, self._radius()
        lit = "#cfd6ee" if hover and self._enabled else "#aab3d4"
        k0 = math.floor((-math.pi / 2 - self._angle) / self._STEP)
        for k in range(k0, k0 + int(math.pi / self._STEP) + 2):
            theta = self._angle + k * self._STEP
            if abs(theta) >= math.pi / 2:
                continue
            depth = math.cos(theta)          # 1 facing us, 0 at the edges
            x = cx + radius * math.sin(theta)
            if not self._enabled:
                shade = 0.25 * depth
            else:
                shade = 0.15 + 0.85 * depth ** 1.5
            colour = _blend(INSET, lit, shade)
            inset = 4 + (1 - depth) * 4
            self.create_line(x, inset, x, h - inset, fill=colour, width=max(1, round(2 * depth)))
        # a small marker at the middle, so you can see it turn past
        self.create_line(cx, 1, cx, 4, fill=BLUE if self._enabled else DISABLED, width=2)

    def _press(self, event):
        if self._enabled:
            self._last_x = event.x
            self._spare_ms = 0.0

    def _drag(self, event):
        if not self._enabled or self._last_x is None:
            return
        dx, self._last_x = event.x - self._last_x, event.x
        speed = "fine" if event.state & 0x0001 else "fast" if event.state & 0x0004 else "normal"
        self._turn(dx, self._MS_PER_PX[speed])

    def _release(self, _event):
        self._last_x = None

    def _wheel(self, event):
        if not self._enabled:
            return
        clicks = 1 if event.delta > 0 else -1
        ms = 10 if event.state & 0x0001 else 100
        self._turn(clicks * 6, ms / 6)

    def _turn(self, dx, ms_per_px):
        self._angle = (self._angle + dx / self._radius()) % self._STEP
        self._spare_ms += dx * ms_per_px
        whole = int(self._spare_ms)
        self._spare_ms -= whole
        self._draw(hover=True)
        if whole:
            self._on_turn(whole)

    def spin(self, ms):
        """Turn the wheel to show a change made some other way (a nudge button)."""
        if self._spin_job:
            self.after_cancel(self._spin_job)
        px = max(-80, min(80, ms / 12))
        frames = 10

        def step(n):
            self._angle = (self._angle + px / frames / self._radius()) % self._STEP
            self._draw()
            self._spin_job = self.after(16, step, n - 1) if n > 1 else None
        if px:
            step(frames)


def _blend(a, b, t):
    """The colour `t` of the way from `a` to `b` (both "#rrggbb")."""
    t = max(0.0, min(1.0, t))
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb))


# ---------------------------------------------------------------- tooltips and sound (from Freddy)

class CTkToolTip:
    """Small hover tooltip -- a borderless Toplevel shown above `widget`
    after a short delay."""

    def __init__(self, widget, text, delay_ms=400):
        self.widget = widget
        self.text = text
        self.delay_ms = delay_ms
        self._after_id = None
        self._tip_window = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")
        # A widget's own "<ButtonPress-1>" (the jog wheel's) would win over "<ButtonPress>".
        widget.bind("<ButtonPress-1>", self._hide, add="+")

    def _schedule(self, event=None):
        self._cancel()
        if event is not None and event.state & 0x0700:   # a mouse button is held (dragging): no tip
            return
        self._after_id = self.widget.after(self.delay_ms, self._show)

    def _cancel(self):
        if self._after_id is not None:
            try:
                self.widget.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _show(self):
        if self._tip_window is not None or not self.text:
            return
        x = self.widget.winfo_rootx() + self.widget.winfo_width() // 2
        widget_top = self.widget.winfo_rooty()
        tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        try:
            tw.attributes("-topmost", True)
        except Exception:
            pass
        tk.Label(tw, text=self.text, justify="left", background=TIP_BG, foreground=TIP_TEXT,
                 relief="flat", borderwidth=0, highlightthickness=1, highlightbackground=TIP_BORDER,
                 highlightcolor=TIP_BORDER, font=(UI_FONT, 9), padx=8, pady=4).pack()
        tw.update_idletasks()
        x -= tw.winfo_width() // 2
        # Above the widget, so the cursor over it doesn't hide the tip.
        y = widget_top - tw.winfo_height() - 6
        tw.wm_geometry(f"+{max(0, x)}+{max(0, y)}")
        self._tip_window = tw

    def _hide(self, _event=None):
        self._cancel()
        if self._tip_window is not None:
            self._tip_window.destroy()
            self._tip_window = None


class SoundStream:
    """Plays the sound of the preview's Play (from Little Freddy): ffmpeg
    decodes it to 48 kHz stereo 16-bit PCM on a pipe, and it's fed to the
    speakers as it arrives. Windows uses the system's waveOut calls (no extra
    packages); Linux pipes it into paplay or aplay. Nothing is heard until
    go(), so the sound can start with the first frame. position() is how much
    has been heard, in seconds (None where that can't be told), so the
    picture can follow it."""

    RATE = 48000
    BYTES_PER_SECOND = RATE * 4
    CHUNK = 9600        # 50 ms per buffer
    BUFFERS = 8

    def __init__(self, cmd):
        self._stopped = False
        self._finished = False
        self._go = threading.Event()
        self._player = None
        self._handle = None
        self._proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL, **SUBPROCESS_WINDOW_KWARGS)
        if sys.platform == "win32":
            threading.Thread(target=self._wave_out, daemon=True).start()
        else:
            threading.Thread(target=self._pipe_to_player, daemon=True).start()

    def go(self):
        self._go.set()

    def position(self):
        handle = self._handle
        if handle is None or self._finished:
            return None
        import ctypes
        mmtime = (ctypes.c_uint * 3)(2, 0, 0)  # wType = TIME_SAMPLES
        try:
            if self._winmm.waveOutGetPosition(handle, ctypes.byref(mmtime), ctypes.sizeof(mmtime)) \
                    or mmtime[0] != 2:
                return None
        except Exception:
            return None
        return mmtime[1] / self.RATE

    def stop(self):
        self._stopped = True
        self._go.set()
        for proc in (self._proc, self._player):
            if proc is not None:
                try:
                    proc.kill()
                except Exception:
                    pass

    def _pipe_to_player(self):
        self._go.wait()
        if self._stopped:
            return
        if shutil.which("paplay"):
            cmd = ["paplay", "--raw", "--format=s16le", f"--rate={self.RATE}", "--channels=2"]
        elif shutil.which("aplay"):
            cmd = ["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-r", str(self.RATE), "-c", "2"]
        else:
            self.stop()
            return
        try:
            self._player = subprocess.Popen(cmd, stdin=self._proc.stdout, stdout=subprocess.DEVNULL,
                                            stderr=subprocess.DEVNULL)
            if self._stopped:
                self._player.kill()
            self._player.wait()
        except Exception:
            pass
        self._finished = True

    def _wave_out(self):
        import ctypes
        from ctypes import wintypes

        class WAVEFORMATEX(ctypes.Structure):
            _fields_ = [("wFormatTag", wintypes.WORD), ("nChannels", wintypes.WORD),
                        ("nSamplesPerSec", wintypes.DWORD), ("nAvgBytesPerSec", wintypes.DWORD),
                        ("nBlockAlign", wintypes.WORD), ("wBitsPerSample", wintypes.WORD),
                        ("cbSize", wintypes.WORD)]

        class WAVEHDR(ctypes.Structure):
            _fields_ = [("lpData", ctypes.c_void_p), ("dwBufferLength", wintypes.DWORD),
                        ("dwBytesRecorded", wintypes.DWORD), ("dwUser", ctypes.c_size_t),
                        ("dwFlags", wintypes.DWORD), ("dwLoops", wintypes.DWORD),
                        ("lpNext", ctypes.c_void_p), ("reserved", ctypes.c_size_t)]

        WHDR_DONE, WAVE_MAPPER = 1, 0xFFFFFFFF
        try:
            winmm = ctypes.WinDLL("winmm")
            for name in ("waveOutPrepareHeader", "waveOutUnprepareHeader", "waveOutWrite"):
                getattr(winmm, name).argtypes = [ctypes.c_void_p, ctypes.POINTER(WAVEHDR), ctypes.c_uint]
            for name in ("waveOutPause", "waveOutRestart", "waveOutReset", "waveOutClose"):
                getattr(winmm, name).argtypes = [ctypes.c_void_p]
            winmm.waveOutGetPosition.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
            winmm.waveOutOpen.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_uint,
                                          ctypes.POINTER(WAVEFORMATEX), ctypes.c_size_t, ctypes.c_size_t,
                                          wintypes.DWORD]
            fmt = WAVEFORMATEX(1, 2, self.RATE, self.BYTES_PER_SECOND, 4, 16, 0)
            handle = ctypes.c_void_p()
            if winmm.waveOutOpen(ctypes.byref(handle), WAVE_MAPPER, ctypes.byref(fmt), 0, 0, 0):
                self._finished = True
                return  # no sound device: the picture plays on its own
        except Exception:
            self._finished = True
            return
        self._winmm = winmm
        winmm.waveOutPause(handle)  # filled now, heard from go()
        size = ctypes.sizeof(WAVEHDR)
        slots = [(WAVEHDR(), ctypes.create_string_buffer(self.CHUNK)) for _ in range(self.BUFFERS)]
        busy = [False] * self.BUFFERS
        started = eof = False
        try:
            while not self._stopped:
                if not started and (self._go.is_set() or (eof and not any(busy))):
                    self._go.wait()
                    winmm.waveOutRestart(handle)
                    self._handle = handle  # position() is meaningful from here
                    started = True
                progressed = False
                for i, (hdr, data) in enumerate(slots):
                    if busy[i]:
                        if not hdr.dwFlags & WHDR_DONE:
                            continue
                        winmm.waveOutUnprepareHeader(handle, hdr, size)
                        busy[i] = False
                    if eof:
                        continue
                    chunk = self._proc.stdout.read(self.CHUNK)
                    if not chunk:
                        eof = True
                        continue
                    ctypes.memmove(data, chunk, len(chunk))
                    hdr.lpData = ctypes.cast(data, ctypes.c_void_p)
                    hdr.dwBufferLength = len(chunk)
                    hdr.dwFlags = 0
                    winmm.waveOutPrepareHeader(handle, hdr, size)
                    winmm.waveOutWrite(handle, hdr, size)
                    busy[i] = progressed = True
                    if not started and all(busy):
                        break  # full: wait for go()
                if eof and not any(busy) and started:
                    break
                if not progressed:
                    time.sleep(0.01)
        finally:
            self._finished = True
            self._handle = None
            winmm.waveOutReset(handle)
            for i, (hdr, _data) in enumerate(slots):
                if busy[i]:
                    winmm.waveOutUnprepareHeader(handle, hdr, size)
            winmm.waveOutClose(handle)


# ---------------------------------------------------------------- the app

class SubtitleToolbox(ctk.CTk, *((TkinterDnD.DnDWrapper,) if TkinterDnD else ())):

    _GRAB_MAX_WIDTH = 1920      # preview frames are grabbed no wider than this
    _PLAY_MAX_WIDTH = 1280      # frames decoded for Play are no wider than this
    _PLAY_PREBUFFER = 6         # frames read before the clock and the sound start
    _SHIFT_LIMIT_MS = 600_000   # timing moves at most 10 minutes either way
    # ±2 s swapped for ±50 ms (Adrian, 31 Oct 2026). Each button's picture is found from
    # its words: "−50 ms" -> "-50ms (Pale Blue Button).png".
    _NUDGES = (("−1 s", -1000), ("−100 ms", -100), ("−50 ms", -50),
               ("+50 ms", 50), ("+100 ms", 100), ("+1 s", 1000))
    # The Drift Workspace first, with the Files card (Adrian, 2 Nov 2026: most of the work is
    # open a film, measure the drift, save; the Timing Workspace, renamed "Manual Timing
    # Adjustments", is for nudging by hand). Ctrl+1 to Ctrl+6 follow this order.
    # The Drift Workspace is shown as "Automatic Timing Adjustments" (Adrian, 2 Nov 2026).
    # "Advanced Timing Adjustments" (2 Nov 2026) times single lines on a caption timeline.
    # Whisper and the Cross-check share one workspace (Adrian, 4 Nov 2026: the Whisper one was
    # mostly an empty log).
    # The Subtitle Editor (Adrian, 5 Nov 2026) was added last; the Subtitle Converter moved
    # after it (8 Nov 2026), so the Editor is Ctrl+5 and the Converter Ctrl+6.
    _DRIFT, _TIMING, _ADVANCED, _WHISPER, _CONVERT, _EDITOR = (
        "Automatic Timing Adjustments", "Manual Timing Adjustments", "Advanced Timing Adjustments",
        "Whisper & Cross-check", "Subtitle Converter", "Subtitle Editor")
    _WORKSPACES = (_DRIFT, _TIMING, _ADVANCED, _WHISPER, _EDITOR, _CONVERT)
    # The workspaces that show the film preview (they share it: Play carries on between them).
    _PREVIEW_WORKSPACES = (_DRIFT, _TIMING, _ADVANCED, _EDITOR)
    # The empty preview's message (at startup, and after Close Project).
    _START_MESSAGE = "Open a film to begin.\n\nFile > Open Video, or drop it here."

    def __init__(self):
        jj.apply_theme()
        super().__init__()
        self._dnd_ok = False
        if TkinterDnD is not None:
            try:
                TkinterDnD._require(self)  # loads tkdnd into this window's Tcl
                self._dnd_ok = True
            except Exception:
                pass  # no drops, everything else as normal
        self._set_title()
        # The icon: bundled inside the EXE, or beside this script (made by generate_ico.py).
        icon = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))),
                            "subtitle_toolbox.ico")
        if sys.platform == "win32" and os.path.isfile(icon):
            self.after(250, lambda: self.iconbitmap(icon))  # after CustomTkinter has set its own
        # 1360 x 820, or less to fit the screen above the taskbar (on a 1376 x 860
        # screen the bottom buttons were hidden behind it, 30 Oct 2026).
        width = min(1360, self.winfo_screenwidth() - 40)
        height = min(820, self.winfo_screenheight() - 110)
        self.geometry(f"{width}x{height}+{max(0, (self.winfo_screenwidth() - width) // 2)}+10")
        self.minsize(min(1100, width), min(680, height))
        # It opens maximised, as Little Freddy does (Adrian, 31 Oct 2026); the size
        # above is for when it's un-maximised. CTk finishes setting up just after this.
        self.after(50, self._maximise)

        self._app_dir = (os.path.dirname(sys.executable) if getattr(sys, "frozen", False)
                         else os.path.dirname(os.path.abspath(__file__)))
        self._settings_path = os.path.join(self._app_dir, "settings.json")
        # The last FFmpeg saves and any errors, for Help > Save a Problem Report (1 Dec 2026).
        self._recorder = problems.Recorder(self._app_dir)
        self._recorder.install(self)
        self._settings = self._load_settings()
        # Unsaved timing is kept here as it changes (see _start_recovery); off until started.
        self._recovery_dir = os.path.join(self._app_dir, rec.FOLDER_NAME)
        self._recovery = {"on": False, "lock": None, "key": None, "refs": None}
        self._ffmpeg_path = self._find_tool(FFMPEG_BINARY_NAME, "ffmpeg_path", ("FFMPEG.exe", FFMPEG_BINARY_NAME))
        self._ffprobe_path = self._find_tool(FFPROBE_BINARY_NAME, "ffprobe_path", (FFPROBE_BINARY_NAME,))

        self._ui_queue = queue.Queue()
        self._files_cards = []      # the Files card in the Drift and the Manual Timing columns
        self._busy = BusyOverlay(self)
        self._notice = NoticeOverlay(self)
        # Developer Mode (Adrian, 2 Nov 2026): every subtitle operation is logged for Claude to
        # evaluate, in DRIFT TESTING\Developer Log. Since 1 Dec 2026 only on Adrian's own copy
        # (see dev.developer_mode); users get a short list for the problem report.
        self._developer = dev.developer_mode(self._app_dir, self._settings)
        self._devlog = dev.DevLog(dev.find_folder(self._app_dir) if self._developer else self._recorder.folder,
                                  APP_VERSION, full=self._developer, clean=problems.clean_log_entry)
        self._devlog.on = True
        self._vid = {"path": None, "duration": 0.0, "fps": 25.0, "audio": 0}
        self._band_view = {"film": None, "box": None}   # the picture's place, for the preview
        self._band_image = None     # carbon_band.png, read once
        self._band_photo = None     # ... at the size it's showing: ((w, h), PhotoImage)
        self._subs = {"path": None, "cues": [], "starts": [], "offset_ms": 0, "saved_ms": 0}
        self._frame = None
        self._photo = None
        self._frame_time = 0.0
        self._grab_id = 0
        self._grab_job = None
        self._render_job = None
        self._play = None
        self._find = None   # {"proc": ..., "aborted": bool} while Find timing runs
        self._film_job = None   # the same while Save Film runs
        self._whisper_job = None    # {"film", "out", "stop", "proc", ...} while Whisper runs
        self._pack_job = None       # {"cancel", "queue", "variant"} while the Whisper Pack is downloaded (0.18)
        self._whisper_models = {}   # Whisper models loaded so far (loading one takes a while)
        # What the last transcription heard, until it's saved and after: {"text", "count", "film",
        # "out", "saved"} ("saved": where it went, or None). Whisper doesn't save by itself (4 Nov 2026).
        self._whisper_pending = None
        self._wsteps = {}           # Whisper & Cross-check's step numbers 1-3: (circle, number)
        self._whisper_last = None   # the SRT the last transcription made (once it's saved)
        self._whisper_film = None   # and the film it came from
        # Cross-check: the two SRTs, the result, which corrections not to use, where it goes.
        self._cc = {"mode": "correct", "trans": None, "online": None, "result": None, "rejected": set(), "deleted": set(), "out": None,
                    "saved": None, "running": False, "filter": "corrected"}
        self._line_sound = None     # the SoundStream of "Listen to This Line"
        # The Drift Workspace: the film's speech (kept for the film), the reference points,
        # the fit, and the measuring job while it runs. "key" says which film and lines
        # they belong to; other subtitles start it afresh.
        self._drift = {"key": None, "speech": None, "speech_film": None, "points": [], "model": None,
                       "job": None, "view": "before", "selected": None, "plot": None, "gaps": [],
                       "base": None, "follow": False}
        self._drift_shown = False
        self._steps = {}            # Automatic Timing's step numbers 1-7: (circle, number)
        self._step_due_now = None   # the one pulsing (8: all done)
        # Fine Timing with Whisper (v0.4): the job while it runs, and Whisper's words for the
        # film last listened to (another run on the same film needs no listening).
        self._fine = {"job": None, "words": None, "words_key": None}
        self._step_pulse = None     # its after() while it pulses
        # Advanced Timing Adjustments: the film's waveform and speech (kept for the film), the
        # chosen line, and the job reading the sound. The edits' undo lists live in self._subs.
        self._adv = {"film": None, "peaks": None, "peak_top": 1.0, "speech": [], "speech_film": None,
                     "job": None, "message": "", "sel": None, "key": None, "drag_before": None,
                     "last_play": None}
        self._adv_shown = False
        # The Subtitle Editor: the chosen line, where Play Line stops, and the box laid over the
        # list while a line is typed in ("cell").
        self._ed = {"sel": None, "key": None, "lines": None, "last_t": None, "stop_at": None, "cell": None}
        self._ed_shown = False
        self._layout = None
        self._preview_message = self._START_MESSAGE

        self._build_ui()
        self._bind_keys()
        self._refresh_all()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(30, self._pump_ui_queue)
        self.after(300, self._open_from_command_line)
        # The Getting Started tour (2 Dec 2026): at every startup until "Show at Startup" is unticked.
        if self._settings.get("show_getting_started", True):
            self.after(700, self._show_getting_started)

    def _show_getting_started(self):
        """Help > Getting Started, and at startup: a short tour of the six workspaces in a floating
        window (toolbox_getting_started.py)."""
        window = getattr(self, "_getting_started_win", None)
        try:
            if window is not None and window.winfo_exists():
                window.deiconify()
                window.lift()
                return
        except tk.TclError:
            pass

        def startup_changed(value):
            self._settings["show_getting_started"] = bool(value)
            self._save_settings()

        self._getting_started_win = started.show_getting_started(
            self, on_close=lambda: setattr(self, "_getting_started_win", None),
            show_at_startup=self._settings.get("show_getting_started", True), on_startup_change=startup_changed)

    def _open_from_command_line(self):
        """A film or an SRT given to the app (e.g. dropped on the EXE's icon) opens."""
        for arg in sys.argv[1:]:
            ext = os.path.splitext(arg)[1].lower()
            if os.path.isfile(arg) and ext in VIDEO_EXTS:
                self._open_video(os.path.normpath(os.path.abspath(arg)))
        for arg in sys.argv[1:]:
            if os.path.isfile(arg) and arg.lower().endswith(".srt"):
                self._open_subtitles(os.path.normpath(os.path.abspath(arg)))
                break

    # ---- recovery (Adrian, 3 Nov 2026) ----
    # Fine-tuning in Advanced Timing Adjustments is slow work, and until it's saved it's only in
    # memory. While the timing isn't saved, a copy of the lines as Save as a New SRT would write
    # them is kept in Recovery\ beside the app (toolbox_recovery.py); the next start offers it
    # back. Started from __main__ only, so test copies driven from scripts leave it alone.

    _RECOVERY_EVERY_MS = 2000

    def _start_recovery(self):
        r = self._recovery
        r["lock"] = rec.take_lock(self._recovery_dir)
        if r["lock"] is None:       # another Toolbox is open and keeping its own copy
            self._dev("recovery off", reason="another Toolbox has the Recovery folder")
            return
        found = rec.load(self._recovery_dir)
        if found is not None:
            self._offer_recovery(*found)
        r["on"] = True
        self._recovery_tick()

    def _recovery_tick(self):
        if not self._recovery["on"]:
            return
        try:
            self._recovery_keep()
        except Exception as exc:    # the safety copy must never get in the way of the work
            self._dev("recovery failed", error=str(exc))
        self.after(self._RECOVERY_EVERY_MS, self._recovery_tick)

    def _recovery_keep(self):
        """A fresh copy whenever the timing changes and isn't saved; none once it's in a file."""
        r, s = self._recovery, self._subs
        if not s["cues"] or self._timing_saved():
            if r["key"] is not None:
                rec.clear(self._recovery_dir)
                r["key"] = r["refs"] = None
            return
        # The lines are edited in place, but every edit, undo or correction gives fine_token,
        # the list or the drift model anew; refs keeps them alive so their ids aren't reused.
        key = (id(s), id(s["cues"]), len(s["cues"]), s.get("fine_token"), s["offset_ms"], id(s.get("drift")))
        if key == r["key"]:
            return
        drift = s.get("drift") is not None or bool(s.get("recovered_drift"))
        info = {"film": self._vid["path"], "subtitles": s["path"], "lines": len(s["cues"]),
                "changes": s.get("fine_edits", 0), "offset_ms": s["offset_ms"], "drift": drift,
                "version": APP_VERSION}
        rec.save(self._recovery_dir, build_srt(s["cues"], s["offset_ms"] / 1000), info)
        r["key"], r["refs"] = key, (s, s["cues"], s.get("drift"))

    def _recovery_drop(self):
        """The unsaved timing was let go on purpose (Close, Close Project): no copy to offer."""
        r = self._recovery
        if r["on"]:
            rec.clear(self._recovery_dir)
            r["key"] = r["refs"] = None

    def _offer_recovery(self, text, info):
        cues = parse_srt(text)
        if not cues:
            rec.clear(self._recovery_dir)
            return
        film, subs = info.get("film"), info.get("subtitles")
        film_gone = bool(film) and not os.path.isfile(film)
        try:
            saved = datetime.datetime.fromisoformat(info["saved"])
            when = (f"{saved.day} {saved:%b %Y}, {saved.hour % 12 or 12}:{saved:%M} "
                    f"{'am' if saved.hour < 12 else 'pm'}")
        except (KeyError, TypeError, ValueError):
            when = "before the app closed"
        changes = int(info.get("changes") or 0)
        what = (f"{changes:,} change{'s' if changes != 1 else ''} to single lines" if changes else
                "a drift correction" if info.get("drift") else "the timing")
        words = (f"The Toolbox didn't close properly last time. Timing work that hadn't been saved was kept:\n\n"
                 f"{os.path.basename(subs or film or 'Subtitles')}\n"
                 + (f"for {os.path.basename(film)}\n" if film and film != subs else "")
                 + f"\n{len(cues):,} lines, with {what}, kept {when}.\n\nRestore it?")
        if film_gone:
            words += "\n\n(The film isn't where it was, so only the subtitles will open.)"
        if not messagebox.askyesno("Recover Unsaved Work", words, parent=self):
            aside = rec.set_aside(self._recovery_dir)
            self._dev("recovery declined", kept=aside)
            if aside:
                messagebox.showinfo("Recover Unsaved Work", "It's been put aside, in case it's needed:\n\n"
                                    f"{aside}", parent=self)
            return
        # The lines come back timed as they were: the offset and any correction are in their times.
        # The undo steps don't come back. fine_token is new, so the work shows as unsaved.
        self._subs = {"path": subs or film, "cues": cues, "starts": [c["start"] for c in cues],
                      "offset_ms": 0, "saved_ms": 0, "film": None, "fine_edits": changes,
                      "fine_token": object(), "recovered_drift": bool(info.get("drift"))}
        if film and not film_gone:
            self._open_video(film)
        self._refresh_all()
        self._schedule_render(delay=1)
        self._timing_note.configure(text="Recovered after the app closed unexpectedly: check it, then "
                                         "Save as a New SRT.", text_color=AMBER)
        self._dev("recovery restored", lines=len(cues), changes=changes, film_found=not film_gone,
                  saved=info.get("saved"))

    # ---- settings, tools, threads ----

    def _load_settings(self):
        try:
            with open(self._settings_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save_settings(self):
        try:
            with open(self._settings_path, "w", encoding="utf-8") as fh:
                json.dump(self._settings, fh, indent=2)
        except OSError:
            pass

    def _find_tool(self, name, setting, freddy_names):
        """FFmpeg or ffprobe: beside the app, then where the settings say, then
        Little Freddy's copy, then on the PATH."""
        candidates = [os.path.join(self._app_dir, name), self._settings.get(setting, "")]
        candidates += [os.path.normpath(os.path.join(FREDDY_FOLDER, n)) for n in freddy_names]
        for candidate in candidates:
            if candidate and os.path.isfile(candidate):
                return candidate
        return shutil.which(os.path.splitext(name)[0])

    def _run_on_main(self, fn):
        self._ui_queue.put(fn)

    def _pump_ui_queue(self):
        for _ in range(200):
            try:
                fn = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            try:
                fn()
            except Exception as exc:
                self._recorder.exception()
                print(f"UI callback error: {exc}", file=sys.stderr)
        self.after(30, self._pump_ui_queue)

    def _maximise(self):
        try:
            if sys.platform == "win32":
                self.state("zoomed")
            else:
                self.attributes("-zoomed", True)
        except tk.TclError:
            pass

    # ---- File > Open Recent (Adrian, 7 Nov 2026) ----
    # The last ten projects: a film and the SRT that went with it. The SRT follows the newest
    # one saved (Adrian deletes the downloaded SRT once a film is done, and moves the finished
    # one to an archive folder), and a saved [SBT] film is a project of its own, with
    # its subtitles inside. Kept in settings.json as "recent".
    _RECENT_MAX = 10

    def _recent_add(self, film, srt=None, clear_srt=False):
        items = [r for r in self._settings.get("recent", []) if isinstance(r, dict)]
        same = (lambda a, b: bool(a) and bool(b) and os.path.normcase(os.path.abspath(a)) ==
                os.path.normcase(os.path.abspath(b)))
        if film:
            old = next((r for r in items if same(r.get("film"), film)), None)
        else:   # an SRT opened with no film yet
            old = next((r for r in items if not r.get("film") and same(r.get("srt"), srt)), None)
        entry = dict(old or {})
        entry["film"] = film or None
        if srt:
            entry["srt"] = srt
        elif clear_srt:
            entry["srt"] = None
        entry["when"] = time.strftime("%Y-%m-%d %H:%M")
        items = [entry] + [r for r in items if r is not old]
        self._settings["recent"] = items[:self._RECENT_MAX]
        self._save_settings()

    def _recent_find_srt(self, srt, film):
        """An SRT that isn't where it was: the same name beside the film, in the folder of any
        other recent SRT (the archive folder, say) or in the last folder used."""
        name = os.path.basename(srt)
        folders = [os.path.dirname(film)] if film else []
        folders += [os.path.dirname(r["srt"]) for r in self._settings.get("recent", [])
                    if isinstance(r, dict) and r.get("srt")]
        folders.append(self._settings.get("last_folder") or "")
        seen = set()
        for folder in folders:
            key = os.path.normcase(folder)
            if not folder or key in seen:
                continue
            seen.add(key)
            candidate = os.path.join(folder, name)
            if os.path.isfile(candidate):
                return candidate
        return None

    def _fill_recent_menu(self, m):
        m.delete(0, "end")
        items = [r for r in self._settings.get("recent", []) if isinstance(r, dict)]
        if not items:
            m.add_command(label="(nothing opened yet)", state="disabled")
            return

        def short(text, size=60):
            return text if len(text) <= size else text[:size - 1] + "…"

        for n, r in enumerate(items, 1):
            film, srt = r.get("film"), r.get("srt")
            label = f"{n}.  " + (short(os.path.splitext(os.path.basename(film))[0]) if film else "(no film)")
            if srt:
                label += "   +   " + short(os.path.basename(srt), 50)
            gone = [what for what, path in (("film", film), ("SRT", srt))
                    if path and not os.path.isfile(path)]
            if gone:
                label += f"   ({' and '.join(gone)} not found)"
            m.add_command(label=label, command=lambda r=r: self.after(10, lambda: self._open_recent(r)))
        m.add_separator()
        m.add_command(label="Clear the List", command=self._clear_recent)

    def _clear_recent(self):
        self._settings["recent"] = []
        self._save_settings()

    def _open_recent(self, entry):
        film, srt = entry.get("film"), entry.get("srt")
        film_ok = bool(film) and os.path.isfile(film)
        srt_ok = bool(srt) and os.path.isfile(srt)
        moved = None
        if srt and not srt_ok:
            moved = self._recent_find_srt(srt, film)
            srt_ok = moved is not None
        if not film_ok and not srt_ok:
            if messagebox.askyesno("Open Recent", "Neither file can be found now:\n\n"
                                   + "\n".join(p for p in (film, srt) if p)
                                   + "\n\nThey may have been moved, renamed or deleted. Take it off the list?",
                                   parent=self):
                self._settings["recent"] = [r for r in self._settings.get("recent", []) if r is not entry]
                self._save_settings()
            return
        if film_ok:
            self._quiet_tell = film if srt else None   # one message at most: no "this film has subtitles" too
            self._open_video(film)
            self.after(1500, lambda: setattr(self, "_quiet_tell", None))   # the message waits 400 ms
            if self._vid["path"] != film:
                return      # not opened (or the user said no)
        if srt_ok:
            self._open_subtitles(moved or srt)
            if moved:
                self._recent_add(self._vid["path"] if film_ok else None, moved)
        if film and not film_ok:
            messagebox.showinfo("Open Recent", f"The film can't be found now, so only the subtitles were opened:"
                                f"\n\n{film}\n\nOpen it again with File > Open Video if it's been moved.",
                                parent=self)
        elif srt and not srt_ok:
            inside = ("\n\nThe film's own subtitles are showing for now." if self._subs.get("embedded") else "")
            if messagebox.askyesno("Open Recent", f"The film is open, but its SRT can't be found now:\n\n{srt}"
                                   "\n\nIt may have been moved or deleted (a finished SRT moved to an archive "
                                   f"folder, say).{inside}\n\nFind it now?", parent=self):
                self._browse_subtitles()

    def _remember_folder(self, path):
        self._settings["last_folder"] = os.path.dirname(path)
        self._save_settings()

    def _initial_dir(self):
        for path in (self._vid["path"], self._subs["path"]):
            if path:
                return os.path.dirname(path)
        folder = self._settings.get("last_folder", "")
        return folder if os.path.isdir(folder) else os.path.expanduser("~")

    # ---- the window ----

    def _build_ui(self):
        self._build_menus()

        # No name or version here: the title bar has them (Adrian, 29 Nov 2026).
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(8, 0))
        chips = ctk.CTkFrame(header, fg_color="transparent")
        self._header_chips = chips
        chips.pack(side="right")
        for path, name in ((self._ffmpeg_path, "ffmpeg"), (self._ffprobe_path, "ffprobe")):
            dot, label = jj.status_chip(chips, f"{name} found" if path else f"{name} missing")
            dot.configure(text_color=GREEN if path else RED)
            CTkToolTip(label, path or f"{name} wasn't found beside the app, in Little Freddy's folder or on the PATH")
        if self._developer:
            dot, label = jj.status_chip(chips, "developer log")
            dot.configure(text_color=AMBER)
            CTkToolTip(label, "Developer Mode is on: every subtitle operation is logged for Claude to evaluate,\n"
                              f"with a copy of each SRT used, in:\n{self._devlog.folder}\n\n"
                              "Help > Add a Note to the Developer Log (Ctrl+D) to say how it looked.")

        # Two workspaces (Adrian, 30 Oct 2026): Timing (the preview) and Whisper. Switching
        # stops Play but not a transcription, so the timing can be worked on meanwhile.
        tips = {}
        for name, tip in ((self._DRIFT, "Start here: open a film and its subtitles, measure the timing and correct it"),
                          (self._TIMING, "Nudge the timing by hand, or Find Timing: the film with its subtitles"),
                          (self._ADVANCED, "Time single lines on a caption timeline over the film's sound"),
                          (self._WHISPER, "Make an SRT from the film's speech with Whisper, and fix its "
                                          "words from an online copy"),
                          (self._CONVERT, "Convert subtitles from one format to another"),
                          (self._EDITOR, "Edit the open subtitles' words and times beside the film")):
            tips[name] = f"{tip}  (Ctrl+{self._WORKSPACES.index(name) + 1})"
        # Rainbow-coloured tabs over a strip of the open one's colour (Adrian, 29 Nov 2026).
        line = tk.Frame(self, height=max(3, round(5 * header._get_widget_scaling())), bg=BORDER, bd=0,
                        highlightthickness=0)
        line.pack(fill="x", padx=16, pady=(0, 8))
        self._workspace_btn = RainbowTabs(header, self._WORKSPACES, self._SHORT_TABS, self._set_workspace,
                                          line, BG, tooltip=CTkToolTip, tips=tips)
        self._workspace_btn.pack(side="left", anchor="s")
        header.bind("<Configure>", lambda e: self._fit_header(e.width), add="+")

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        timing = ctk.CTkFrame(body, fg_color="transparent")
        side = ctk.CTkFrame(timing, fg_color="transparent", width=360)
        side.pack(side="right", fill="y", padx=(10, 0))
        side.pack_propagate(False)
        self._side, self._side_big = side, None
        # The Drift Workspace shows this same preview, smaller, with its own column in place
        # of this one and the error chart under the picture (Adrian, 2 Nov 2026: the tools
        # come first, the picture gets what's left).
        self._drift_side = ctk.CTkFrame(timing, fg_color="transparent", width=520)
        self._drift_side.pack_propagate(False)
        # Advanced Timing Adjustments: the caption list beside it and the caption timeline under it.
        self._adv_side = ctk.CTkFrame(timing, fg_color="transparent", width=560)
        self._adv_side.pack_propagate(False)
        # The Subtitle Editor: the chosen line beside it and every line under it.
        self._ed_side = ctk.CTkFrame(timing, fg_color="transparent", width=500)
        self._ed_side.pack_propagate(False)
        timing.bind("<Configure>", self._fit_side, add="+")
        self._preview_column = ctk.CTkFrame(timing, fg_color="transparent")
        self._preview_column.pack(side="left", fill="both", expand=True)
        self._preview_card, preview_body = jj.card(self._preview_column, None, fill="both", expand=True)
        self._build_preview(preview_body)
        self._drift_chart_card = self._build_drift_chart(self._preview_column)
        self._build_drift_side(self._drift_side)
        self._adv_timeline_card = self._build_adv_timeline(self._preview_column)
        self._build_adv_side(self._adv_side)
        self._ed_list_card = self._build_ed_list(self._preview_column)
        self._build_ed_side(self._ed_side)
        # Save is packed first, at the bottom, so it always gets its room; on a short screen
        # the Timing card gives way instead (Adrian, 31 Oct 2026: Save was squeezed out).
        self._build_save_card(side)
        self._build_files_card(side)
        self._build_timing_card(side)
        whisper = ctk.CTkFrame(body, fg_color="transparent")
        self._build_whisper_workspace(whisper)   # the Cross-check is built into it
        convert = ctk.CTkFrame(body, fg_color="transparent")
        self._build_convert_workspace(convert)
        self._workspace_frames = {self._TIMING: timing, self._DRIFT: timing, self._ADVANCED: timing,
                                  self._WHISPER: whisper, self._CONVERT: convert, self._EDITOR: timing}
        self._workspace = None
        self._set_workspace(self._DRIFT)
        self._show_subs_var.trace_add("write", lambda *_: self._menu_subs_var.set(self._show_subs_var.get()))
        self._ed_only_problems.trace_add("write", lambda *_: self._menu_problems_var.set(self._ed_only_problems.get()))

    # ---- the menu bar (Adrian, 5 Nov 2026: every function and its key, in one place) ----
    # Each item is greyed while it can't be used; that's worked out as its menu opens. Items for
    # one workspace take you there first (Measure Drift goes to Automatic Timing, and so on).

    def _build_menus(self):
        bar = jj.MenuBar(self)
        film = lambda: bool(self._vid["path"])
        subs = lambda: bool(self._subs["cues"])
        preview = film     # from any workspace: the film's one comes up first (see film_view)
        always = lambda: True
        self._last_preview = self._TIMING     # the workspace with the film that was showing last

        def on(get):
            """Enabled while that button is (the button knows best when its action can run)."""
            return lambda: str(get().cget("state")) == "normal"

        def go(name, then=None):
            def run():
                self._set_workspace(name)
                if then is not None:
                    self.after(60, then)     # once the workspace is showing
            return run

        def film_view(fn):
            """Play items: in the workspace with the film that's showing, or else the one shown last."""
            def run():
                if self._workspace in self._PREVIEW_WORKSPACES:
                    fn()
                else:
                    self._set_workspace(self._last_preview)
                    self.after(60, fn)
            return run

        def timing(fn):
            """Moving every line: shown in Manual Timing (with its offset), unless a timing workspace is showing."""
            def run():
                if self._workspace in (self._DRIFT, self._TIMING):
                    fn()
                else:
                    self._set_workspace(self._TIMING)
                    self.after(60, fn)
            return run

        def lines(adv_fn, ed_fn):
            """A line edit: in Advanced Timing if it's showing, else in the Subtitle Editor."""
            def run():
                if self._workspace == self._ADVANCED and adv_fn is not None:
                    adv_fn()
                    return
                if self._workspace != self._EDITOR:
                    self._set_workspace(self._EDITOR)
                ed_fn()
            return run

        def menu(label, key, items, parent=None):
            m = bar.add_menu(label, key) if parent is None else jj.dark_menu(self)
            # A point larger than the style's (Adrian, 6 Nov 2026: at 10 the drop-downs looked
            # fuzzy): the drop-downs 10 -> 11, the bar's own names 13 -> 14.
            m.configure(font=(UI_FONT, MENU_SIZE))
            if parent is None:
                bar.winfo_children()[-1].configure(font=ctk.CTkFont(size=MENU_BAR_SIZE))
            checks = []
            for item in items:
                if item is None:
                    m.add_separator()
                    continue
                kind = item[0]
                if kind == "cascade":
                    _k, text, sub, enabled = item
                    m.add_cascade(label=text, menu=menu(None, None, sub, parent=m))
                elif kind == "filled":      # a cascade filled each time it opens (Open Recent)
                    _k, text, fill = item
                    sub_m = jj.dark_menu(self)
                    sub_m.configure(font=(UI_FONT, MENU_SIZE), postcommand=lambda s_=sub_m, f_=fill: f_(s_))
                    m.add_cascade(label=text, menu=sub_m)
                    enabled = always
                elif kind == "check":
                    _k, text, var, command, enabled = item
                    m.add_checkbutton(label=text, variable=var, command=command, selectcolor=TEXT)
                elif kind == "radio":
                    _k, text, var, value, command, accel = item
                    m.add_radiobutton(label=text, variable=var, value=value, command=command,
                                      accelerator=accel, selectcolor=TEXT)
                    enabled = always
                else:
                    text, accel, command, enabled = item
                    m.add_command(label=text, accelerator=accel,
                                  command=lambda c=command: self.after(10, c))   # the menu closes first
                checks.append((m.index("end"), enabled))

            def refresh():
                for index, enabled in checks:
                    try:
                        state = "normal" if enabled() else "disabled"
                    except Exception:
                        state = "disabled"
                    m.entryconfigure(index, state=state)
            m.configure(postcommand=refresh)
            return m

        self._ws_var = tk.StringVar(value=self._DRIFT)
        menu("File", "f", [
            ("Open Video...", "Ctrl+O", self._browse_video, always),
            ("Open Subtitles...", "Ctrl+L", self._browse_subtitles, always),
            ("filled", "Open Recent", self._fill_recent_menu),
            ("Close Project", "Ctrl+W", self._close_project, always),
            None,
            ("Save SRT", "Ctrl+S", self._save_srt_again, subs),
            ("Save as a New SRT...", "Ctrl+Shift+S", self._save_subtitles, subs),
            ("cascade", "Save in Another Format", [
                (name.replace("  ", " ") + "...", "", lambda n=name: self._ed_save_as(n), subs)
                for name in tc.WRITE_FORMATS if not name.startswith("SRT")], subs),
            ("Save Video with Embedded SRT...", "", self._save_film,
             lambda: subs() and film() and self._film_job is None and bool(self._ffmpeg_path)),
            None,
            ("Exit", "Alt+F4", self._on_close, always),
        ])
        menu("Edit", "e", [
            ("Undo", "Ctrl+Z", lines(self._adv_undo, self._ed_undo), lambda: bool(self._subs.get("fine_undo"))),
            ("Redo", "Ctrl+Y", lines(self._adv_redo, lambda: self._ed_undo(redo=True)),
             lambda: bool(self._subs.get("fine_redo"))),
            None,
            ("Find and Replace...", "Ctrl+F", self._ed_focus_find, subs),
            ("Sentence Case...", "", lines(None, self._ed_sentence_case), subs),
            ("Spell Check...", "F7", lines(None, self._ed_spell_check), subs),
            ("Fix Music Marks", "", lines(None, self._ed_fix_music), subs),
            None,
            ("Split the Line", "Ctrl+B", lines(self._adv_split, self._ed_split), subs),
            ("Split the Line (Same Words)", "S", self._adv_halve,
             lambda: subs() and self._workspace == self._ADVANCED),
            ("Merge with the Next Line", "Ctrl+M", lines(self._adv_merge, self._ed_merge), subs),
            ("Delete the Line", "Delete", lines(self._adv_delete, self._ed_delete), subs),
            ("Italic On / Off", "Ctrl+I", lines(None, self._ed_italic), subs),
            ("Add a Line Before", "Insert", lines(None, lambda: self._ed_new_line(before=True)), subs),
            ("Add a Line After", "", lines(None, lambda: self._ed_new_line(False)), subs),
            ("Add a Line at the Playhead", "", lines(None, lambda: self._ed_new_line(True)),
             lambda: subs() and film()),
            None,
            ("Next Problem", "", lines(None, lambda: self._ed_next_problem(1)), subs),
            ("Previous Problem", "", lines(None, lambda: self._ed_next_problem(-1)), subs),
            ("Delete Broken Lines", "", lines(None, self._ed_delete_broken),
             lambda: any(self._ed_broken(c) for c in self._subs["cues"])),
        ])
        menu("View", "v", [
            ("radio", name, self._ws_var, name, lambda n=name: self._set_workspace(n), f"Ctrl+{n_}")
            for n_, name in enumerate(self._WORKSPACES, 1)] + [
            None,
            ("check", "Show Subtitles in the Preview", self._show_subs_var_menu, self._menu_show_subs, always),
            ("check", "Problems Only (Subtitle Editor)", self._ed_problems_var_menu, self._menu_problems_only, subs),
        ])
        menu("Play", "p", [
            ("Play / Pause", "Space", film_view(self._toggle_playback), preview),
            None,
            ("Go to the Start", "Home", film_view(lambda: self._go_to_time(0)), preview),
            ("Back 1 Second", "←", film_view(lambda: self._step_time(-1)), preview),
            ("Forward 1 Second", "→", film_view(lambda: self._step_time(1)), preview),
            ("Back 10 Seconds", "", film_view(lambda: self._step_time(-10)), preview),
            ("Forward 10 Seconds", "", film_view(lambda: self._step_time(10)), preview),
            ("Back 1 Frame", "", film_view(lambda: self._step_time(0, -1)), preview),
            ("Forward 1 Frame", "", film_view(lambda: self._step_time(0, 1)), preview),
            None,
            ("Previous Line", "[", film_view(lambda: self._jump_line(-1)), lambda: preview() and subs()),
            ("Next Line", "]", film_view(lambda: self._jump_line(1)), lambda: preview() and subs()),
            ("Go to a Time...", "", film_view(self._menu_go_to_time), preview),
            None,
            ("Play the Chosen Line", "Ctrl+Enter", lines(None, self._ed_play_line), lambda: film() and subs()),
        ])
        menu("Timing", "t", [
            ("cascade", "Move Every Line", [
                (f"{'Earlier' if ms < 0 else 'Later'} by {abs(ms) // 1000 if abs(ms) >= 1000 else abs(ms)}"
                 f"{' s' if abs(ms) >= 1000 else ' ms'}", "", timing(lambda ms=ms: self._nudge(ms)), subs)
                for ms in (-1000, -100, -50, 50, 100, 1000)], subs),
            ("Reset the Timing to Zero", "", timing(lambda: self._set_offset(0, "")),
             lambda: subs() and self._subs["offset_ms"] != 0),
            ("Find Timing", "", go(self._TIMING, self._find_timing), on(lambda: self._find_btn)),
            None,
            ("Measure Drift", "", go(self._DRIFT, self._measure_drift), on(lambda: self._dw["measure"])),
            ("Apply Correction", "", go(self._DRIFT, self._apply_drift), on(lambda: self._dw["apply"])),
            ("Undo Correction", "", go(self._DRIFT, self._undo_drift), on(lambda: self._dw["undo"])),
            ("Fine Timing (Whisper)", "", go(self._DRIFT, self._fine_whisper), on(lambda: self._dw["fine"])),
            ("Undo Fine Timing", "", go(self._DRIFT, self._undo_fine_whisper), on(lambda: self._dw["fine_undo"])),
            None,
            ("Start the Line at the Playhead", "I",
             lines(lambda: self._adv_at_playhead("start"), lambda: self._ed_at_playhead("start")),
             lambda: subs() and film()),
            ("End the Line at the Playhead", "O",
             lines(lambda: self._adv_at_playhead("end"), lambda: self._ed_at_playhead("end")),
             lambda: subs() and film()),
            ("Ripple On / Off (Advanced Timing)", "R", go(self._ADVANCED, self._adv_toggle_ripple), always),
        ])
        menu("Tools", "o", [
            ("Transcribe with Whisper", "F5", go(self._WHISPER, self._start_whisper), on(lambda: self._wh["run"])),
            ("Save Transcribed SRT", "", go(self._WHISPER, self._save_whisper), on(lambda: self._wh["save"])),
            ("Edit the Words...", "", go(self._WHISPER, self._edit_whisper_words), on(lambda: self._wh["edit"])),
            None,
            ("Cross-check", "", go(self._WHISPER, self._run_check), on(lambda: self._ccw["run"])),
            ("Save Corrected SRT", "", go(self._WHISPER, self._save_check), on(lambda: self._ccw["save"])),
            None,
            ("Add Files to Convert...", "", go(self._CONVERT, self._browse_convert_files), always),
            ("Convert", "", go(self._CONVERT, self._run_convert), on(lambda: self._cvw["run"])),
        ])
        # Adrian's list of places to download subtitles (29 Nov 2026).
        menu("Subtitles Online", "s", [
            (name, "", lambda url=url: self._open_web(url), always) for name, url in self._WEB_RESOURCES])
        menu("Help", "h", [
            ("Getting Started", "", self._show_getting_started, always),
            ("Help Contents", "F1", self._open_help, always),
            ("Keyboard Shortcuts", "", self._show_shortcuts, always),
            None,
            *([("Add a Note to the Developer Log...", "Ctrl+D", self._dev_note, always),
               ("Open the Developer Log Folder", "", self._open_dev_folder,
                lambda: os.path.isdir(self._devlog.folder)),
               None] if self._developer else []),
            ("FFmpeg Info...", "", self._show_ffmpeg_info, always),
            ("Save a Problem Report...", "", self._show_problem_report, always),
            None,
            # About and the coffee support are one window (Adrian, 4 Nov 2026).
            (f"About {APP_NAME}  ☕…", "", self._show_about, always),
        ])

    # The View menu's two ticks are the same settings as the boxes they stand for. The boxes are
    # built after the menus, so the menus have their own variables, kept in step both ways.
    @property
    def _show_subs_var_menu(self):
        if not hasattr(self, "_menu_subs_var"):
            self._menu_subs_var = tk.BooleanVar(value=bool(self._settings.get("show_subtitles", True)))
        return self._menu_subs_var

    @property
    def _ed_problems_var_menu(self):
        if not hasattr(self, "_menu_problems_var"):
            self._menu_problems_var = tk.BooleanVar(value=False)
        return self._menu_problems_var

    def _menu_show_subs(self):
        if self._workspace not in self._PREVIEW_WORKSPACES:
            self._set_workspace(self._last_preview)
        self._show_subs_var.set(self._menu_subs_var.get())
        self._toggle_show_subs()

    def _menu_problems_only(self):
        if self._workspace != self._EDITOR:
            self._set_workspace(self._EDITOR)
        self._ed_only_problems.set(self._menu_problems_var.get())
        self._ed_sync(force=True)

    def _menu_go_to_time(self):
        entry = self._time_entry
        entry.focus_set()
        entry.select_range(0, "end")

    def _open_dev_folder(self):
        folder = self._devlog.folder
        try:
            if sys.platform == "win32":
                os.startfile(folder)
            else:
                subprocess.Popen(["xdg-open", folder])
        except OSError as exc:
            messagebox.showerror("Developer Log", f"Couldn't open the folder:\n\n{exc}", parent=self)

    def _ed_save_as(self, name):
        """File > Save in Another Format > (a format): the Subtitle Editor's Save in This Format, in it."""
        if self._workspace != self._EDITOR:
            self._set_workspace(self._EDITOR)
        self._ew["format"].set(name)
        self._settings["editor_format"] = name
        self._save_settings()
        self._ed_save_format()

    # Shorter tab names for a narrow window (4 Nov 2026: on Adrian's 1376-wide screen the full
    # names were cut off). Only what the tabs show changes; the workspaces keep their names.
    _SHORT_TABS = {_DRIFT: "Automatic Timing", _TIMING: "Manual Timing", _ADVANCED: "Advanced Timing",
                   _WHISPER: "Whisper & Cross-check", _CONVERT: "Converter", _EDITOR: "Editor"}

    def _fit_header(self, width):
        """The tabs get the room left of the chips. If the full names don't fit, they show
        short ones, and on a very narrow window smaller letters."""
        self._workspace_btn.fit(width - self._header_chips.winfo_reqwidth() - 12,
                                self._header_chips.master._get_widget_scaling())

    def _fit_side(self, event):
        """The Timing Workspace's right-hand column grows with the window (a
        quarter of it, 360 to 520 pixels), and on a big screen its buttons, jog
        wheel and offset grow too (Adrian, 31 Oct 2026)."""
        scaling = self._side._get_widget_scaling()   # CTk widths are before Windows' display scaling
        # The Drift Workspace's column: well over a third of the window; its chart, two fifths of the height.
        drift_width = max(460, min(680, round(event.width / scaling * 0.38)))
        if abs(drift_width - self._drift_side.cget("width")) > 2:
            self._drift_side.configure(width=drift_width)
            for label in (self._dw["detail"], self._dw["status"], self._dw["applied"]):
                label.configure(wraplength=drift_width - 50)
        chart_height = max(170, round(event.height * 0.40))
        if abs(chart_height - int(self._dw["chart"].cget("height"))) > 2:
            self._dw["chart"].configure(height=chart_height)
        # Advanced Timing Adjustments: the caption list, a little over a third; the timeline, under a third.
        adv_width = max(480, min(680, round(event.width / scaling * 0.36)))
        if abs(adv_width - self._adv_side.cget("width")) > 2:
            self._adv_side.configure(width=adv_width)
            for key in ("words", "note", "saved", "result"):
                self._aw[key].configure(wraplength=adv_width - 50)
        timeline_height = max(150, round(event.height * 0.27))
        if abs(timeline_height - int(self._aw["timeline"].cget("height"))) > 2:
            self._aw["timeline"].configure(height=timeline_height)
        # The Subtitle Editor: the chosen line, about a third; the list of lines, a little over a third high.
        ed_width = max(460, min(620, round(event.width / scaling * 0.33)))
        if abs(ed_width - self._ed_side.cget("width")) > 2:
            self._ed_side.configure(width=ed_width)
            for key in ("note", "saved", "result"):
                self._ew[key].configure(wraplength=ed_width - 50)
        # (taller since the words are typed in the list, 5 Nov 2026)
        rows = max(4, int((event.height * 0.55 - 110 * scaling) / (28 * scaling)))
        if rows != int(self._ew["tree"].cget("height")):
            self._ew["tree"].configure(height=rows)
        width = max(360, min(520, round(event.width / scaling * 0.26)))
        if abs(width - self._side.cget("width")) > 2:
            self._side.configure(width=width)
            for label in (self._timing_note, self._saved_note, self._save_result, *self._timing_help_labels,
                          self._linear_note, self._advanced_note):
                label.configure(wraplength=width - 50)
        big = width >= 440
        if big == self._side_big:
            return
        self._side_big = big
        for btn in self._nudge_buttons:
            btn.set_size(34 if big else 28, 12 if big else 10)
        self._reset_btn.set_size(40 if big else 34, 12 if big else 10)
        for btn in (self._find_btn, self._abort_btn):
            btn.set_size(40 if big else 32, 14 if big else 12)
        self._jog.configure(height=42 if big else 30)
        self._offset_label.configure(font=ctk.CTkFont(family=MONO_FONT, size=36 if big else 28, weight="bold"))

    def _set_workspace(self, name):
        if name not in self._workspace_frames or name == self._workspace:
            return
        frame = self._workspace_frames[name]
        if self._workspace is not None:
            old = self._workspace_frames[self._workspace]
            if old is not frame:   # the workspaces with the preview share it: Play carries on between them
                self._stop_playback()
                old.pack_forget()
        self._workspace = name
        self._workspace_btn.set(name)
        self._ws_var.set(name)      # the View menu's dot
        if name in self._PREVIEW_WORKSPACES:
            self._last_preview = name
        frame.pack(fill="both", expand=True)
        self._show_layout(name)
        if name == self._CONVERT:
            self._refresh_convert()
        if name != self._WHISPER:
            self._stop_line_sound()
        else:
            self._check_find_files()
            self._refresh_check()
            self._refresh_whisper()

    def _build_preview(self, body):
        canvas = tk.Canvas(body, bg=INSET, highlightthickness=1, highlightbackground=BORDER, bd=0, takefocus=1,
                           height=120)
        canvas.pack(fill="both", expand=True)
        self._canvas = canvas
        canvas.bind("<Configure>", lambda _e: self._schedule_render())
        canvas.bind("<Button-1>", lambda _e: canvas.focus_set())
        if self._dnd_ok:
            canvas.drop_target_register(DND_FILES)
            canvas.dnd_bind("<<Drop>>", self._on_drop)

        # The line at the playhead (or the next one), so a nudge can be judged.
        self._line_info = ctk.CTkFrame(body, fg_color="transparent", height=28)
        self._line_info.pack(fill="x", pady=(6, 4))
        mono = self._line_mono = ctk.CTkFont(family=MONO_FONT, size=15)
        self._line_head = ctk.CTkLabel(self._line_info, text="", anchor="w", text_color=LINE_HEAD,
                                       font=ctk.CTkFont(family=MONO_FONT, size=15, weight="bold"))
        self._line_times = ctk.CTkLabel(self._line_info, text="", anchor="w", text_color=LINE_TIMES, font=mono)
        self._line_words = ctk.CTkLabel(self._line_info, text="", anchor="w", text_color=LINE_WORDS, font=mono)
        for part, gap in ((self._line_head, 0), (self._line_times, 18), (self._line_words, 18)):
            part.pack(side="left", padx=(gap, 0))

        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x")
        row.grid_columnconfigure(4, weight=1)
        # Greyed until a film is open (Adrian, 5 Nov 2026: often only subtitles are open).
        self._film_controls = []

        def nav(text, seconds, frames, tip, column):
            btn = ctk.CTkButton(row, text=text, width=46, height=26, font=ctk.CTkFont(size=12),
                                command=lambda: self._step_time(seconds, frames))
            btn.grid(row=0, column=column, padx=2)
            CTkToolTip(btn, tip)
            self._film_controls.append(btn)

        self._play_btn = jj.AccentButton(row, text="▶  Play", width=86, height=26,
                                         font=ctk.CTkFont(size=12, weight="bold"), command=self._toggle_playback)
        self._play_btn.grid(row=0, column=0, padx=(0, 8))
        CTkToolTip(self._play_btn, "Play from here, with sound  (key: Space)")
        nav("-10s", -10, 0, "Back 10 seconds", 1)
        nav("-1s", -1, 0, "Back 1 second  (key: left arrow  ←)", 2)
        nav("-1f", 0, -1, "Back one frame", 3)
        nav("+1f", 0, 1, "Forward one frame", 5)
        nav("+1s", 1, 0, "Forward 1 second  (key: right arrow  →)", 6)
        nav("+10s", 10, 0, "Forward 10 seconds", 7)
        self._time_entry = ctk.CTkEntry(row, width=100, justify="center")
        self._time_entry.insert(0, "--:--:--")
        self._time_entry.grid(row=0, column=8, padx=(6, 0))
        self._time_entry.bind("<Return>", self._on_time_typed)
        CTkToolTip(self._time_entry, "Type a time (e.g. 1:23 or 83.5) and press Enter")
        self._time_slider = ctk.CTkSlider(row, from_=0, to=1, number_of_steps=1000,
                                          command=lambda value: self._on_time_slide(float(value)))
        self._time_slider.set(0)
        self._time_slider.grid(row=0, column=4, sticky="ew", padx=6)
        self._film_controls += [self._play_btn, self._time_entry, self._time_slider]

        lines = ctk.CTkFrame(body, fg_color="transparent")
        lines.pack(fill="x", pady=(8, 0))
        for text, direction, tip in (("◀  Previous Line", -1, "Go to the start of the line before  (key: open bracket  [)"),
                                     ("Next Line  ▶", 1, "Go to the start of the next line  (key: close bracket  ])")):
            btn = ctk.CTkButton(lines, text=text, width=130, height=26, font=ctk.CTkFont(size=12),
                                command=lambda d=direction: self._jump_line(d))
            btn.pack(side="left", padx=(0, 6))
            CTkToolTip(btn, tip)
            self._film_controls.append(btn)
        self._show_subs_var = tk.BooleanVar(value=bool(self._settings.get("show_subtitles", True)))
        ctk.CTkCheckBox(lines, text="Show subtitles in the preview", variable=self._show_subs_var,
                        checkbox_width=18, checkbox_height=18, font=ctk.CTkFont(size=12),
                        command=self._toggle_show_subs).pack(side="right")
        self._show_band_var = tk.BooleanVar(value=bool(self._settings.get("show_band", False)))
        band_tick = ctk.CTkCheckBox(lines, text="Show Subtitle Band", variable=self._show_band_var,
                                    checkbox_width=18, checkbox_height=18, font=ctk.CTkFont(size=12),
                                    command=self._toggle_show_band)
        band_tick.pack(side="right", padx=(0, 12))
        # The Hearing Impaired flag (Adrian, 14 Nov 2026, as in Little Freddy 2.5): Plex and
        # Jellyfin show an SDH badge for it. It follows the subtitles that are open (_refresh_all).
        self._sdh_var = tk.BooleanVar(value=False)
        self._sdh_tick = ctk.CTkCheckBox(lines, text="Hearing impaired (SDH)", variable=self._sdh_var,
                                         checkbox_width=18, checkbox_height=18, font=ctk.CTkFont(size=12),
                                         command=self._toggle_sdh)
        self._sdh_tick.pack(side="right", padx=(0, 12))
        CTkToolTip(self._sdh_tick, "Subtitles for the deaf and hard of hearing: they describe sounds too,\n"
                                   "e.g. [DOOR CREAKS]. Ticked, Save Video gives the track the Hearing Impaired\n"
                                   "flag, so Plex and Jellyfin show an SDH badge, and names it \"English (SDH)\"\n"
                                   "for players that don't read the flag. Ticked for you when the file's name\n"
                                   "says SDH or CC, or its lines describe sounds in [brackets].")
        CTkToolTip(band_tick, "Show the film as it will look with its Subtitle Band:\n"
                              "any black bars gone, the picture at the top, the subtitles in the band below it.\n"
                              "While this is ticked, Save Video adds the band too. It asks first, as that\n"
                              "re-encodes the picture. Untick it for a quick save with no band.")

    def _step_number(self, parent, n, steps=None):
        """A green step number in a yellow circle beside a button, so the workflow reads 1, 2, 3...
        (Adrian, 3 Nov 2026). A deeper green than GREEN, so it reads on the yellow. `steps`: the
        list it belongs to (Automatic Timing Adjustments' unless another is given)."""
        circle = ctk.CTkFrame(parent, width=30, height=30, corner_radius=15, fg_color=LINE_WORDS)
        circle.pack_propagate(False)   # a label alone widens itself into an oval
        number = ctk.CTkLabel(circle, text=str(n), width=20, height=20, fg_color="transparent",
                              text_color=STEP_GREEN, font=ctk.CTkFont(size=18, weight="bold"))
        number.place(relx=0.5, rely=0.5, anchor="center")
        CTkToolTip(circle, f"Step {n}")
        CTkToolTip(number, f"Step {n}")
        (self._steps if steps is None else steps)[n] = (circle, number)
        return circle

    # The steps in order (Adrian, 3 Nov 2026): the one to do next pulses, those done stay yellow,
    # and those still to come are greyed. Worked out afresh from what's open, measured, applied
    # and saved, so going back (other subtitles, Undo, a nudge after saving) moves it back too.

    _STEP_PULSE_MS = 40         # a frame of the pulse
    _STEP_PULSE_CYCLE = 1.0     # seconds from bright to dim and back

    def _step_due(self):
        """1 open the film, 2 the SRT, 3 Measure Drift, 4 Apply Correction, 5 Fine Timing,
        6 Save SRT, 7 Save Video; 8 once all are done. A fit with nothing to correct skips 4;
        Fine Timing is skipped without Whisper, or once the SRT is saved without it."""
        s, model = self._subs, self._drift["model"]
        if not self._vid["path"]:
            return 1
        if not s["cues"]:
            return 2
        if model is None:
            return 3
        if s.get("drift") is not model and (model.kind != "none" or model.breaks):
            return 4
        now = self._timing_state()
        if not s.get("fine_whisper") and s.get("srt_saved") != now and tw.whisper_installed():
            return 5
        if s.get("srt_saved") != now:
            return 6
        if s.get("film_saved") != now:
            return 7
        return 8

    def _paint_steps(self):
        due = self._step_due()
        if due == self._step_due_now:
            return
        self._step_due_now = due
        for n, (circle, number) in self._steps.items():
            circle.configure(fg_color=LINE_WORDS if n <= due else BORDER)
            number.configure(text_color=STEP_GREEN if n <= due else DISABLED)
        if due in self._steps and self._step_pulse is None:
            self._pulse_step()

    def _pulse_step(self):
        self._step_pulse = None
        due = self._step_due_now
        if due not in self._steps:
            return      # all done: nothing pulses
        if self._drift_shown:
            glow = (1 + math.cos(2 * math.pi * time.monotonic() / self._STEP_PULSE_CYCLE)) / 2
            self._steps[due][0].configure(fg_color=_blend(STEP_DIM, LINE_WORDS, glow))
        self._step_pulse = self.after(self._STEP_PULSE_MS, self._pulse_step)

    def _file_row(self, parent, label, command, tip, step=None):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=(0, 4))
        # Left to right (Adrian, 3 Nov 2026): the step number, in line with steps 3 to 6 below; the Browse
        # button beside it, blue (the style's primary colour: opening the files is where the work starts);
        # then the name in a white box. The FILM and SUBTITLES captions went (Adrian, 3 Nov 2026):
        # the buttons say which is which.
        if step:
            self._step_number(row, step).pack(side="left", padx=(0, 8))
        # Both the same width, so the name boxes line up (labels: Adrian, 3 Nov 2026).
        btn = jj.AccentButton(row, text=label, width=176, height=26, font=ctk.CTkFont(size=12), command=command)
        btn.pack(side="left", padx=(0, 10))
        CTkToolTip(btn, tip)
        name = ctk.CTkLabel(row, text="(none)", anchor="w", height=26, corner_radius=6, fg_color=FIELD_BG,
                            text_color=FIELD_EMPTY, font=ctk.CTkFont(size=12))
        name.pack(side="left", fill="x", expand=True)
        return name

    def _build_files_card(self, parent, steps=False):
        """The film and subtitles, each with a Browse button: one in each column that has the preview.
        steps: number them 1 and 2 (the Automatic Timing Adjustments workflow)."""
        _card, body = jj.card(parent, "Files")
        card = {"video": self._file_row(body, "Browse Video File", self._browse_video, "Open a film  (Ctrl+O)",
                                        step=1 if steps else None),
                "subs": self._file_row(body, "Browse SRT Subtitle File", self._browse_subtitles,
                                       "Open an SRT file for this film  (Ctrl+L)", step=2 if steps else None)}
        card["video_tip"] = CTkToolTip(card["video"], "")
        card["subs_tip"] = CTkToolTip(card["subs"], "")
        card["count"] = ctk.CTkLabel(body, text="", anchor="w", text_color=MUTED, font=ctk.CTkFont(size=12))
        card["count"].pack(fill="x")
        self._files_cards.append(card)

    def _build_timing_card(self, parent):
        _card, body = jj.card(parent, "Timing", fill="both", expand=True)
        # What these do, named as in Little Freddy (Adrian, 4 Nov 2026).
        # On a short screen the description gives way, so Find Timing stays in view; the
        # heading then shows it on hover (see _fit_timing_help).
        linear = ("Moves every line earlier or later by the same amount for subtitles made for another "
                  "copy of the film. In most cases, the Automatic Timing Adjustment feature should be sufficient")
        head_row = ctk.CTkFrame(body, fg_color="transparent")
        head_row.pack(fill="x", padx=3)
        head = ctk.CTkLabel(head_row, text="Basic Linear Time Shift", anchor="w", text_color=TEXT,
                            font=ctk.CTkFont(size=13, weight="bold"))
        head.pack(side="left")
        CTkToolTip(head, textwrap.fill(linear, 60))
        # The short pointer to Advanced Timing, beside the heading, for a short screen.
        self._advanced_short = ctk.CTkLabel(head_row, text="Complex? Advanced Timing ▸", text_color=LINE_HEAD,
                                            cursor="hand2", font=ctk.CTkFont(size=11, weight="bold"))
        self._advanced_short.bind("<Button-1>", lambda _e: self._set_workspace(self._ADVANCED))
        CTkToolTip(self._advanced_short, "For more complex timing operations, use Advanced Timing Adjustments  "
                                         f"(Ctrl+{self._WORKSPACES.index(self._ADVANCED) + 1})")
        self._linear_note = ctk.CTkLabel(body, text=linear, anchor="w", justify="left", wraplength=310,
                                         text_color=MUTED, font=ctk.CTkFont(size=12))
        self._linear_note.pack(fill="x", padx=3)
        # Pointing to Advanced Timing for the rest, as Freddy points to the Toolbox; directly under
        # the description, bold and orange (Adrian, 4 Nov 2026). A click goes there.
        self._advanced_note = ctk.CTkLabel(
            body, anchor="w", justify="left", wraplength=310, text_color=LINE_HEAD,
            font=ctk.CTkFont(size=12, weight="bold"),
            cursor="hand2", text="For more complex timing operations, use Advanced Timing Adjustments")
        self._advanced_note.pack(fill="x", padx=3, pady=(4, 8))
        self._advanced_note.bind("<Button-1>", lambda _e: self._set_workspace(self._ADVANCED))
        CTkToolTip(self._advanced_note, "Time single lines on a caption timeline over the film's sound  "
                                        f"(Ctrl+{self._WORKSPACES.index(self._ADVANCED) + 1})")
        self._offset_label = ctk.CTkLabel(body, text="+0.000 s", font=ctk.CTkFont(family=MONO_FONT, size=28,
                                                                                   weight="bold"))
        self._offset_label.pack(pady=(0, 4))
        CTkToolTip(self._offset_label, "How far every line is moved:  + later,  − earlier")

        self._jog = JogWheel(body, self._jog_turn)
        self._jog.pack(fill="x", padx=3)
        CTkToolTip(self._jog, "Drag left for earlier, right for later.\n"
                              "Shift: fine (1 ms a pixel).  Ctrl: fast (100 ms a pixel).\n"
                              "The mouse wheel turns it 100 ms a click.")
        ctk.CTkLabel(body, text="◀ earlier     drag the wheel     later ▶", text_color=MUTED,
                     font=ctk.CTkFont(size=10)).pack(pady=(2, 6))

        grid = ctk.CTkFrame(body, fg_color="transparent")
        grid.pack(fill="x")
        for col in range(len(self._NUDGES)):
            grid.grid_columnconfigure(col, weight=1, uniform="nudge")
        self._nudge_buttons = []
        for k, (text, ms) in enumerate(self._NUDGES):
            # all six on one row (Adrian, 31 Oct 2026), so "−100 ms" is shown as "−100ms"
            btn = ArtButton(grid, text.replace("−", "-").replace(" ms", "ms").replace(" s", ""),
                            text=text.replace(" ms", "ms"), height=28, width=48,
                            command=lambda m=ms: self._nudge(m))
            btn.grid(row=0, column=k, sticky="ew", padx=2, pady=2)
            when = "earlier" if ms < 0 else "later"
            amount = f"{abs(ms) // 1000} second{'s' if abs(ms) > 1000 else ''}" if abs(ms) >= 1000 else f"{abs(ms)} ms"
            CTkToolTip(btn, f"Show every line {amount} {when}")
            self._nudge_buttons.append(btn)
        self._reset_btn = ArtButton(body, "Reset to Zero", text="Reset to Zero", height=26, width=150,
                                    command=lambda: self._set_offset(0, ""))
        self._reset_btn.pack(pady=(6, 0))
        CTkToolTip(self._reset_btn, "Back to the times in the file, unmoved")

        ctk.CTkFrame(body, height=1, fg_color=BORDER, corner_radius=0).pack(fill="x", pady=(10, 8))
        buttons = ctk.CTkFrame(body, fg_color="transparent")
        buttons.pack(fill="x")
        buttons.grid_columnconfigure((0, 1), weight=1, uniform="find")
        self._find_btn = ArtButton(buttons, "Find Timing", text="Find Timing", kind="primary", height=32,
                                   command=self._find_timing)
        self._find_btn.grid(row=0, column=0, sticky="ew", padx=(3, 4))
        CTkToolTip(self._find_btn, "Listens to the film's speech and moves the lines to match it\n"
                                   "(up to a minute either way). About 20-60 s for a whole film.")
        self._abort_btn = ArtButton(buttons, "ABORT", text="Abort", kind="danger", height=32, width=90,
                                    state="disabled", command=self._abort_find)
        self._abort_btn.grid(row=0, column=1, sticky="ew", padx=(4, 3))
        self._find_bar = jj.ActivityBar(body, mode="indeterminate")
        self._find_bar.pack(fill="x", padx=3, pady=(6, 2))
        self._timing_note = ctk.CTkLabel(body, text="", anchor="w", justify="left", wraplength=310,
                                         font=ctk.CTkFont(size=12))
        self._timing_note.pack(fill="x", padx=3)
        # Adrian's guide to the two kinds of timing problem (31 Oct 2026), in the space below.
        # Where there isn't room for it all, a one-line heading shows it as a hover tip.
        help_head = "When importing a subtitle file, there are two scenarios to consider."  # in bold
        help_text = ("•  1: The subtitle fits the movie, but the time references are simply offset by a "
                     "constant value.\n"
                     "•  2: The subtitle fits the movie at the beginning, but the time synchronization drifts.\n\n"
                     "Scenario 1 is easily fixed by finding the timing offset.\n\n"
                     "Scenario 2: If a subtitle cannot be found, the video can be sent to the Whisper & Cross-check "
                     "workspace, where the timing and speech will be extracted.\n\n"
                     "After that exercise, the cross-check beside it compares it against a "
                     "known subtitle (even if the timing is different). The cross-check will check for "
                     "transcription or spelling errors, whilst leaving the Whisper timestamps intact.")
        self._timing_help = ctk.CTkFrame(body, fg_color="transparent")
        self._timing_help_labels = [
            ctk.CTkLabel(self._timing_help, text=help, anchor="nw", justify="left", wraplength=310,
                         text_color=TEXT if bold else MUTED, font=ctk.CTkFont(size=11, weight="bold" if bold else "normal"))
            for help, bold in ((help_head, True), (help_text, False))]
        for label in self._timing_help_labels:
            label.pack(fill="x")
        self._timing_help_short = ctk.CTkLabel(body, text="ⓘ  Two kinds of timing problem: hover to read",
                                               anchor="w", text_color=LINK, font=ctk.CTkFont(size=11))
        CTkToolTip(self._timing_help_short, "\n".join(textwrap.fill(line, 72, subsequent_indent="    " if
                                                                    line.startswith("•") else "")
                                                      for line in (help_head + "\n" + help_text).split("\n")))
        self._timing_help_shown = None
        for widget in (body, self._timing_note):   # the card's size, or a longer note above it
            widget.bind("<Configure>", lambda _e: self.after_idle(self._fit_timing_help), add="+")
        self._timing_body = body

    def _fit_timing_help(self):
        """The whole guide below Find Timing if there's room for it, else its one-line heading.
        First, the Basic Linear Time Shift description at the top and the pointer to Advanced
        Timing under Find Timing: only if Find Timing, its note and the guide's heading still fit
        with them (4 Nov 2026). If not, a short pointer beside the heading stands in for both."""
        # Measured from what each part asks for, not where it is: on a short screen the parts
        # below the card's edge aren't drawn, and measure as nothing.
        body, full, short, desc = self._timing_body, self._timing_help, self._timing_help_short, self._linear_note
        shown = bool(desc.winfo_manager())
        extra = desc.winfo_reqheight() + self._advanced_note.winfo_reqheight() + 12
        guide = sum(w.winfo_reqheight() + 10 for w in (full, short) if w.winfo_manager())
        base = body.winfo_reqheight() - guide - (extra if shown else 0)   # the card without them
        room = body.winfo_height() - base >= extra + short.winfo_reqheight() + 10
        if room != shown:
            if room:
                self._advanced_short.pack_forget()
                desc.pack(fill="x", padx=3, before=self._offset_label)
                self._advanced_note.pack(fill="x", padx=3, pady=(4, 8), before=self._offset_label)
            else:
                desc.pack_forget()
                self._advanced_note.pack_forget()
                self._advanced_short.pack(side="right")
            self._timing_help_shown = None      # measure the guide again once it has moved
            self.after_idle(self._fit_timing_help)
            return
        fits = body.winfo_height() - base - (extra if shown else 0) - 10 >= full.winfo_reqheight()
        if fits == self._timing_help_shown:
            return
        self._timing_help_shown = fits
        (self._timing_help_short if fits else full).pack_forget()
        (full if fits else self._timing_help_short).pack(fill="x", padx=3, pady=(10, 0))

    def _build_save_card(self, parent):
        _card, body = jj.card(parent, "Save", side="bottom", fill="x", pady=(10, 0))
        self._saved_note = ctk.CTkLabel(body, text="", anchor="w", justify="left", wraplength=310,
                                        text_color=MUTED, font=ctk.CTkFont(size=11))
        self._saved_note.pack(fill="x", padx=3)
        # What was saved (or is being saved), here by the Save buttons in big green letters
        # (Adrian, 2 Nov 2026: it was under Find Timing, in the Timing card's small note).
        self._save_result = ctk.CTkLabel(body, text="", anchor="w", justify="left", wraplength=310,
                                         font=ctk.CTkFont(size=24, weight="bold"))
        self._save_bar = jj.ActivityBar(body, mode="indeterminate")
        self._save_bar.pack(fill="x", padx=3, pady=(4, 0))
        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", pady=(4, 0))
        row.grid_columnconfigure(0, weight=1)
        # one above the other: the labels are long (Adrian, 2 Nov 2026)
        self._save_btn = jj.AccentButton(row, text=SAVE_SRT_LABELS[0], command=self._save_subtitles)
        self._save_btn.grid(row=0, column=0, sticky="ew", padx=3)
        CTkToolTip(self._save_btn, "Save the subtitles with this timing as a new SRT file  (Ctrl+Shift+S).\n"
                              "After that, Ctrl+S saves into the same file.")
        self._film_btn = jj.AccentButton(row, text=SAVE_FILM_LABELS[0], command=self._save_film)
        self._film_btn.grid(row=1, column=0, sticky="ew", padx=3, pady=(6, 0))
        CTkToolTip(self._film_btn, self._SAVE_FILM_TIP)

    _SAVE_FILM_TIP = ("Save a copy of the film with these subtitles (and this timing) inside it.\n"
                      "The film itself isn't touched. The picture and sound are copied as they are,\n"
                      "unless Show Subtitle Band is ticked: then the band is added, which re-encodes\n"
                      "the picture and takes longer, so it asks first.")

    # ---- Developer Mode's log (Adrian, 2 Nov 2026; toolbox_devlog.py) ----

    def _dev_context(self):
        """The film and subtitles as they are now, for a log entry."""
        v, s = self._vid, self._subs
        film = {"path": v["path"], "duration": v["duration"], "fps": v["fps"], "audio": v["audio"]} if v["path"] else None
        subs = None
        if s["cues"]:
            cues = self._drift_cues()
            subs = {"path": s["path"], "embedded": s.get("embedded"), "lines": len(cues),
                    "first": cues[0]["start"], "last": cues[-1]["end"], "offset_ms": s["offset_ms"],
                    "drift_applied": s.get("drift") is not None, "fine_edits": s.get("fine_edits", 0),
                    "copy": None if s.get("embedded") else self._devlog.keep_subtitles(s["path"])}
        return {"film": film, "subtitles": subs, "workspace": self._workspace}

    def _dev(self, event, **data):
        self._devlog.write(event, **self._dev_context(), **data)

    def _dev_drift(self, event, **data):
        """A Drift Workspace entry: the context, the points and the fit."""
        d = self._drift
        model = d["model"]
        self._dev(event, points=dev.points_summary(d["points"]), follow_points=d["follow"],
                  fit=dev.model_summary(model, td.describe(model, self._vid["duration"]) if model else None), **data)

    def _dev_note(self):
        if not self._developer:     # Ctrl+D
            return
        """Adrian's own word on how it looked: the part that can't be measured."""
        dialog = ctk.CTkInputDialog(title="Developer Log", text="A note for the developer log\n"
                                    "(e.g. \"looked right when watched\", \"4:41 to 5:04 out\"):")
        note = dialog.get_input()
        if note and note.strip():
            self._dev("note", note=note.strip(), playhead=self._frame_time)

    # ---- the Drift Workspace (Adrian, 2 Nov 2026) ----
    # From "Correcting frame-rate mismatch on Subtitle Files" in DOCS: subtitles that start in
    # time but drift further out need stretching, not only moving. The maths is in
    # toolbox_drift.py. It shares the Timing Workspace's preview (smaller), so the fit can be
    # checked by eye and hand-made points come from the playhead.

    _DRIFT_COLUMNS = (("on", "On", 40, False, "center"), ("film", "In the film", 92, False, "center"),
                      ("file", "In the file", 92, False, "center"), ("error", "Error", 78, False, "e"),
                      ("source", "From", 96, True, "w"), ("fit", "Off the fit", 82, False, "e"))

    def _build_drift_chart(self, parent):
        """The timing error across the film, under the picture. Packed only in the Drift Workspace."""
        card, body = jj.card(parent, None, side="bottom", fill="x", pady=(10, 0))
        top = ctk.CTkFrame(body, fg_color="transparent")
        top.pack(fill="x", pady=(0, 6))
        ctk.CTkLabel(top, text="Timing error across the film", font=ctk.CTkFont(size=14, weight="bold"),
                     anchor="w").pack(side="left")
        # What the chart's shape says (Adrian, 2 Nov 2026; the README has it in full).
        shapes = ctk.CTkLabel(top, text="ⓘ  What the shape means", text_color=LINK, font=ctk.CTkFont(size=11))
        shapes.pack(side="left", padx=(14, 0))
        CTkToolTip(shapes, "Most drift makes a STRAIGHT LINE: flat for a constant offset, sloping for a\n"
                           "frame-rate or speed difference. That's normal: The drift is Steady.\n\n"
                           "Anything else means look more closely:\n"
                           "•  A STEP (red dashed line): a scene cut in one release. Each part is fitted\n"
                           "    on its own; check the lines next to the jump in the preview.\n"
                           "•  POINTS THAT WANDER (Irregular): timed by hand or badly converted.\n"
                           "    Try The drift is Uneven.\n"
                           "•  A LINE THAT STOPS (amber 'no lines'): the file is cut short or is the\n"
                           "    first of two parts. No timing fix can add the missing lines.\n"
                           "•  A CURVE: rare (parts timed at different speeds). Shows as Irregular;\n"
                           "    Uneven bends with it.\n\n"
                           "Lines missing, out of order or from a different cut can't be fixed by timing:\n"
                           "transcribe with Whisper and use the Cross-check beside it for the wording.")
        view = ctk.CTkSegmentedButton(top, values=["Before correction", "After correction"],
                                      command=self._set_drift_view, font=ctk.CTkFont(size=12))
        view.set("Before correction")
        view.pack(side="right")
        CTkToolTip(view._buttons_dict["Before correction"],
                   "How late (+) or early (−) the lines in the file are, and the fit")
        CTkToolTip(view._buttons_dict["After correction"],
                   "How far each point is from the fit: what the correction leaves.\n"
                   "With The drift is Uneven every point sits on zero by design, so this\n"
                   "can't show what's left: check the preview between points.")
        legend = ctk.CTkLabel(top, text="●  speech     ●  yours     ○  off", text_color=MUTED,
                              font=ctk.CTkFont(size=11))
        legend.pack(side="right", padx=(0, 14))
        chart = tk.Canvas(body, bg=INSET, highlightthickness=1, highlightbackground=BORDER, bd=0, height=220)
        chart.pack(fill="x")
        chart.bind("<Configure>", lambda _e: self._draw_drift_chart())
        chart.bind("<Button-1>", self._drift_chart_click)
        CTkToolTip(chart, "Click a point to go to it in the film, or anywhere else to go to that time.")
        self._dw = {"chart": chart, "view": view}
        # What to do next (Adrian, 7 Nov 2026), under the chart: wide and short, so the side column
        # keeps its height for the reference points. Packed in _refresh_drift once there's a fit.
        nxt = self._dw["next"] = ctk.CTkFrame(body, fg_color=INSET, corner_radius=10, border_width=1,
                                              border_color=BLUE)
        self._dw["next_head"] = ctk.CTkLabel(nxt, text="", anchor="nw", font=ctk.CTkFont(size=15, weight="bold"))
        self._dw["next_head"].pack(side="left", anchor="n", padx=(14, 16), pady=8)
        self._dw["next_text"] = ctk.CTkLabel(nxt, text="", anchor="w", justify="left", wraplength=700,
                                             font=ctk.CTkFont(size=13))
        self._dw["next_text"].pack(side="left", fill="x", expand=True, padx=(0, 14), pady=8)
        def wrap_next(_e=None):
            # Also when the heading changes width (Adrian, 20 Nov 2026: "Next: save (6 or 7)" is wider than
            # the empty label the width was last worked out with, so the text ran past the box's edge).
            self._dw["next_text"].configure(wraplength=max(300, int(
                (nxt.winfo_width() - self._dw["next_head"].winfo_reqwidth()) / nxt._get_widget_scaling()) - 60))
        nxt.bind("<Configure>", wrap_next)
        self._dw["next_head"].bind("<Configure>", wrap_next, add="+")
        card.pack_forget()
        return card

    @staticmethod
    def _card_info(body, text):
        """An ⓘ beside a jj.card's title, with `text` on hover (Adrian, 7 Nov 2026)."""
        title = body.winfo_children()[0]
        head = ctk.CTkFrame(body, fg_color="transparent")
        head.pack(fill="x", pady=(0, 6), before=title)
        ctk.CTkLabel(head, text=title.cget("text"), font=title.cget("font"), anchor="w").pack(side="left")
        title.destroy()
        info = ctk.CTkLabel(head, text="ⓘ", text_color=LINK, font=ctk.CTkFont(size=15), cursor="hand2")
        info.pack(side="left", padx=(8, 0))
        CTkToolTip(info, text)
        return info

    def _build_drift_side(self, parent):
        d = self._dw
        self._build_files_card(parent, steps=True)
        _card, body = jj.card(parent, "Drift Correction")
        # The intro and the own-point hint are in this ⓘ now (Adrian, 7 Nov 2026), to leave the
        # height to the points list.
        self._card_info(body, "For subtitles that start in time but drift further out as the film goes on\n"
                              "(often a frame-rate mismatch), or that jump partway. Measure Drift listens to\n"
                              "the speech in each stretch of the film and marks where the lines really belong;\n"
                              "the best fit is worked out from those points, and the likely cause named.")
        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x")
        row.grid_columnconfigure(1, weight=1)
        self._step_number(row, 3).grid(row=0, column=0, padx=(0, 4))
        d["measure"] = jj.AccentButton(row, text="Measure Drift", command=self._measure_drift)
        d["measure"].grid(row=0, column=1, sticky="ew", padx=(0, 6))
        CTkToolTip(d["measure"], "For subtitles that start in time but drift further out as the film goes on\n"
                                 "(often a frame-rate mismatch), or that jump partway. The best fit is worked\n"
                                 "out from the points, and the likely cause named.\n\n"
                                 "Listen to the film's speech and match the lines to it, a stretch at a time.\n"
                                 "About 20-60 s for a whole film the first time; the speech is kept for this film.\n"
                                 "Your own points are kept.\n\n"
                                 "Greyed out once Fine Timing is on the lines: it measures the lines as they are in\n"
                                 "the file, not your fine-timed ones. Undo Fine Timing to measure again.")
        d["abort"] = jj.AccentButton(row, text="Abort", width=110, kind="danger", state="disabled",
                                     command=self._abort_drift)
        d["abort"].grid(row=0, column=2)
        d["bar"] = jj.ActivityBar(body, mode="indeterminate")
        d["bar"].pack(fill="x", pady=(6, 2))
        d["status"] = ctk.CTkLabel(body, text="", anchor="w", justify="left", wraplength=470,
                                   font=ctk.CTkFont(size=12))
        d["status"].pack(fill="x")

        # Between Measure Drift and the reference points (Adrian, 14 Nov 2026): the steps read 3 to 7 down the column.
        _card, body = jj.card(parent, "Correction")
        self._card_info(body, "Steps 4 to 7: put the subtitles onto the measured fit, then keep the result.\n\n"
                              "4  Apply Correction moves every line onto the fit: Steady (one straight line)\n"
                              "    or Uneven (bending to meet each point). Lines move in whole stretches.\n"
                              "    The file isn't changed until you save.\n"
                              "5  Fine Timing (Whisper) goes deeper, line by line: each line is moved onto\n"
                              "    the moment its first word is spoken.\n"
                              "6  Save as a New SRT keeps the subtitles with this timing.\n"
                              "7  Save Video with Embedded SRT puts them inside a copy of the film.\n\n"
                              "Apply Correction and Fine Timing can each be undone.")
        d["head"] = ctk.CTkLabel(body, text="", anchor="w", font=ctk.CTkFont(size=15, weight="bold"))
        d["head"].pack(fill="x")
        d["detail"] = ctk.CTkLabel(body, text="", anchor="w", justify="left", wraplength=470,
                                   font=ctk.CTkFont(size=12))
        d["detail"].pack(fill="x", pady=(2, 0))
        # Steady or Uneven (Adrian, 2 Nov 2026: Autumn Leaves drifts unevenly). Named after the drift,
        # not the method (8 Nov 2026: "Follow the points" was taken for an alternative to Fine Timing).
        shape = ctk.CTkFrame(body, fg_color="transparent")
        shape.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(shape, text="The drift is:", anchor="w", font=ctk.CTkFont(size=12)).pack(side="left")
        d["shape"] = ctk.CTkSegmentedButton(shape, values=["Steady", "Uneven"],
                                            command=self._set_drift_shape, font=ctk.CTkFont(size=12))
        d["shape"].set("Steady")
        d["shape"].pack(side="left", padx=(8, 0))
        CTkToolTip(d["shape"]._buttons_dict["Steady"],
                   "The whole film is out by the same amount, or by an amount that grows evenly\n"
                   "(a frame-rate or speed difference). One straight line through all the points\n"
                   "(in parts, if the timing jumps), so a small error in any one point averages out.\n"
                   "Use this unless the chart says Irregular.")
        CTkToolTip(d["shape"]._buttons_dict["Uneven"],
                   "The error wanders up and down across the film (timed by hand, or badly converted).\n"
                   "The correction bends to pass through every point, so one bad point bends its\n"
                   "whole stretch with it. The After chart is flat by design, whether or not it's\n"
                   "right: check the preview between points.\n\n"
                   "This isn't Fine Timing: lines still move in whole stretches. Fine Timing (5)\n"
                   "times each line to its first spoken word.")
        # Which one suits this film (Adrian, 8 Nov 2026): most people go by the marker.
        d["shape_tip"] = ctk.CTkLabel(shape, text="", anchor="w", text_color=GREEN, font=ctk.CTkFont(size=12))
        d["shape_tip"].pack(side="left", padx=(10, 0))
        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", pady=(8, 0))
        row.grid_columnconfigure((1, 2), weight=1, uniform="drift")
        self._step_number(row, 4).grid(row=0, column=0, padx=(0, 4))
        d["apply"] = jj.AccentButton(row, text="Apply Correction", height=34, command=self._apply_drift)
        d["apply"].grid(row=0, column=1, sticky="ew", padx=(0, 4))
        CTkToolTip(d["apply"], "Move every line onto the fit. The file isn't changed: check it here,\n"
                               "then Save as a New SRT. The nudges' offset goes back to zero (the fit includes it).")
        d["undo"] = ctk.CTkButton(row, text="Undo Correction", height=34, command=self._undo_drift)
        d["undo"].grid(row=0, column=2, sticky="ew", padx=(4, 0))
        CTkToolTip(d["undo"], "Back to the times in the file")
        # Fine Timing (v0.4, Adrian, 6 Nov 2026): the deeper level. Whisper hears each line's
        # first word and the line is moved onto it.
        self._step_number(row, 5).grid(row=1, column=0, padx=(0, 4), pady=(6, 0))
        d["fine"] = jj.AccentButton(row, text="Fine Timing (Whisper)", height=34, command=self._fine_whisper)
        d["fine"].grid(row=1, column=1, sticky="ew", padx=(0, 4), pady=(6, 0))
        CTkToolTip(d["fine"], "A deeper analysis, line by line: Whisper listens to the film and each line is\n"
                              "moved onto the moment its first word is spoken. Lines it doesn't hear move\n"
                              "with their neighbours. A few minutes for a whole film with a graphics card.\n"
                              "Uses the model, language and sound settings of the Whisper Workspace.\n\n"
                              "Use this when caption alignment is varied & inconsistent")
        d["fine_undo"] = ctk.CTkButton(row, text="Undo Fine Timing", height=34, command=self._undo_fine_whisper)
        d["fine_undo"].grid(row=1, column=2, sticky="ew", padx=(4, 0), pady=(6, 0))
        CTkToolTip(d["fine_undo"], "Put the lines back where they were before Fine Timing  (or Ctrl+Z)")
        # Both saves here too (Adrian, 2 Nov 2026): measure, apply and save without going back to Timing.
        # Steps 6 and 7 side by side (Adrian, 7 Nov 2026: the reference points list was down to one row).
        saves = ctk.CTkFrame(row, fg_color="transparent")
        saves.grid(row=2, column=1, columnspan=2, sticky="ew", pady=(6, 0))
        saves.grid_columnconfigure((0, 2), weight=1, uniform="saves")
        d["save"] = jj.AccentButton(saves, text=SAVE_SRT_LABELS[0], height=34, command=self._save_subtitles)
        self._step_number(row, 6).grid(row=2, column=0, padx=(0, 4), pady=(6, 0))
        d["save"].grid(row=0, column=0, sticky="ew", padx=(0, 4))
        CTkToolTip(d["save"], "Save the subtitles with this timing as a new SRT file  (Ctrl+Shift+S).\n"
                              "After that, Ctrl+S saves into the same file.")
        d["film"] = jj.AccentButton(saves, text=SAVE_FILM_LABELS[0], height=34, command=self._save_film)
        self._step_number(saves, 7).grid(row=0, column=1, padx=(4, 4))
        d["film"].grid(row=0, column=2, sticky="ew", padx=(4, 0))
        CTkToolTip(d["film"], self._SAVE_FILM_TIP)
        d["applied"] = ctk.CTkLabel(body, text="", anchor="w", justify="left", wraplength=470,
                                    font=ctk.CTkFont(size=11))
        d["applied"].pack(fill="x", pady=(4, 0))

        # Its own card at the bottom (Adrian, 14 Nov 2026), so the list takes the height that is left.
        _card, body = jj.card(parent, "Reference Points", fill="both", expand=True, pady=(0, 0))
        self._card_info(body, "The points the fit is worked out from: Measure Drift's, and your own (amber).\n\n"
                              "Your own point: go to a line, nudge it until it's in time, then click Add Point.\n"
                              "The playhead's line and the offset make the point.")
        top = ctk.CTkFrame(body, fg_color="transparent")
        top.pack(fill="x", pady=(0, 2))
        d["count"] = ctk.CTkLabel(top, text="", anchor="w", text_color=MUTED, font=ctk.CTkFont(size=11))
        d["count"].pack(side="left")
        d["delete"] = ctk.CTkButton(top, text="Delete", width=70, height=26, command=self._delete_drift_point)
        d["delete"].pack(side="right")
        CTkToolTip(d["delete"], "Delete the chosen point  (Delete)")
        d["toggle"] = ctk.CTkButton(top, text="On / Off", width=80, height=26, command=self._toggle_drift_point)
        d["toggle"].pack(side="right", padx=(0, 6))
        CTkToolTip(d["toggle"], "Leave the chosen point out of the fit, or put it back  (double-click or Space)")

        # Your own point: below the list, so the list gives way on a short screen.
        own = ctk.CTkFrame(body, fg_color="transparent")
        own.pack(side="bottom", fill="x", pady=(8, 0))
        nudges = ctk.CTkFrame(own, fg_color="transparent")
        nudges.pack(fill="x")
        for text, ms in (("−1 s", -1000), ("−100 ms", -100), ("+100 ms", 100), ("+1 s", 1000)):
            btn = ctk.CTkButton(nudges, text=text, width=64, height=28, font=ctk.CTkFont(size=12),
                                command=lambda m=ms: self._nudge(m))
            btn.pack(side="left", padx=(0, 4))
            CTkToolTip(btn, f"Show every line {abs(ms) / 1000:g} s {'earlier' if ms < 0 else 'later'}"
                            if abs(ms) >= 1000 else f"Show every line {abs(ms)} ms {'earlier' if ms < 0 else 'later'}")
            d.setdefault("nudges", []).append(btn)
        d["offset"] = ctk.CTkLabel(nudges, text="+0.000 s", font=ctk.CTkFont(family=MONO_FONT, size=16,
                                                                               weight="bold"))
        d["offset"].pack(side="left", padx=(6, 0))
        CTkToolTip(d["offset"], "The nudges' offset, as in Manual Timing Adjustments")
        d["add"] = ctk.CTkButton(nudges, text="Add Point at the Playhead", height=30, command=self._add_drift_point)
        d["add"].pack(side="right")
        CTkToolTip(d["add"], "Your own point: go to a line, nudge it until it's in time, then click here.\n"
                             "The line at the playhead (or the next one) belongs where it shows now,\n"
                             "with the offset beside the nudges. Your points count twice as much as the speech's.")

        table = ctk.CTkFrame(body, fg_color=INSET, corner_radius=8, border_width=1, border_color=BORDER)
        table.pack(fill="both", expand=True)
        tree = ttk.Treeview(table, columns=[c[0] for c in self._DRIFT_COLUMNS], show="headings",
                            style="Review.Treeview", selectmode="browse", height=6)
        for col, text, width, stretch, anchor in self._DRIFT_COLUMNS:
            tree.heading(col, text=text, anchor=anchor)
            tree.column(col, width=width, minwidth=width if not stretch else 70, stretch=stretch, anchor=anchor)
        tree.tag_configure("off", foreground=MUTED)
        tree.tag_configure("hand", foreground=AMBER)
        tree.tag_configure("odd", background="#121a31")
        scroll = ctk.CTkScrollbar(table, command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y", padx=(0, 2), pady=2)
        tree.pack(side="left", fill="both", expand=True, padx=(2, 0), pady=2)
        tree.bind("<<TreeviewSelect>>", lambda _e: self._drift_point_chosen())
        tree.bind("<Double-Button-1>", lambda _e: (self._toggle_drift_point(), "break")[1])
        tree.bind("<space>", lambda _e: (self._toggle_drift_point(), "break")[1])
        tree.bind("<Delete>", lambda _e: (self._delete_drift_point(), "break")[1])
        d["tree"] = tree

    def _show_layout(self, workspace):
        """The preview with the Timing column; with the Drift column and the chart; or with
        the caption list and the caption timeline (Advanced Timing Adjustments)."""
        layout = {self._DRIFT: "drift", self._ADVANCED: "advanced", self._EDITOR: "editor"}.get(workspace, "timing")
        if layout == self._layout:
            return
        self._layout = layout
        self._drift_shown, self._adv_shown = layout == "drift", layout == "advanced"
        self._ed_shown = layout == "editor"
        for side in (self._side, self._drift_side, self._adv_side, self._ed_side):
            side.pack_forget()
        for card in (self._drift_chart_card, self._adv_timeline_card, self._ed_list_card):
            card.pack_forget()
        side = {"drift": self._drift_side, "advanced": self._adv_side, "editor": self._ed_side}.get(layout, self._side)
        side.pack(side="right", fill="y", padx=(10, 0), before=self._preview_column)
        card = {"drift": self._drift_chart_card, "advanced": self._adv_timeline_card,
                "editor": self._ed_list_card}.get(layout)
        if card is not None:
            card.pack(side="bottom", fill="x", pady=(10, 0), before=self._preview_card)
        if self._drift_shown:
            self._refresh_drift()
        if self._adv_shown:
            self._refresh_adv()
        if self._ed_shown:
            self._ed["key"] = None
            self._refresh_editor()
        self._schedule_render(delay=1)

    def _drift_cues(self):
        """The lines as they are in the file (before any drift correction)."""
        s = self._subs
        return s.get("orig") or s["cues"]

    def _drift_sync(self):
        """Points and the fit belong to one film and one set of lines: others start afresh."""
        d = self._drift
        key = (self._vid["path"], id(self._drift_cues()) if self._subs["cues"] else None)
        if key != d["key"] and d["job"] is None:
            d.update(key=key, points=[], model=None, base=None, selected=None)
            self._dw["status"].configure(text="", text_color=TEXT)

    def _refresh_drift(self):
        d, w, s = self._drift, self._dw, self._subs
        self._drift_sync()
        self._paint_steps()     # points added or taken away change the fit
        has_film, has_subs = bool(self._vid["path"]), bool(s["cues"])
        fining = self._fine["job"] is not None
        running = d["job"] is not None or fining
        busy = running or self._find is not None or self._film_job is not None
        w["fine"].configure(state="normal" if has_film and has_subs and self._vid["audio"] and self._ffmpeg_path
                            and not busy and self._whisper_job is None else "disabled")
        self._paint_done(w["fine"], bool(s.get("fine_whisper")), ("Fine Timing (Whisper)", "✓  Fine Timed"))
        w["fine_undo"].configure(state="normal" if self._fine_undoable() and not running else "disabled")
        # Off once Whisper Fine Timing is on the lines (Adrian, 20 Nov 2026): Measure Drift always measures the
        # lines as they are in the file, so after the correction and Fine Timing it showed the first chart again
        # and "Next: Apply Correction", which looked as if the work was lost. Undo Fine Timing turns it back on.
        w["measure"].configure(state="normal" if has_film and has_subs and self._vid["audio"]
                               and self._ffmpeg_path and not busy and not s.get("fine_whisper") else "disabled")
        w["abort"].configure(state="normal" if running else "disabled")
        both = "normal" if has_film and has_subs else "disabled"
        for btn in [w["add"]] + w["nudges"]:
            btn.configure(state=both)
        chosen = "normal" if d["selected"] is not None else "disabled"
        w["toggle"].configure(state=chosen)
        w["delete"].configure(state=chosen)
        model = d["model"]
        w["apply"].configure(state="normal" if model is not None and has_subs and not running
                             and not model.unsure   # too few points to trust (8 Nov 2026)
                             and (model.kind != "none" or model.breaks) else "disabled")
        # Orange until the correction is on the lines, then green with a tick (Adrian, 2 Nov 2026).
        # Back to orange with other subtitles, after Close Project or Undo, or once the fit changes.
        applied = model is not None and s.get("drift") is model
        self._paint_done(w["apply"], applied, ("Apply Correction", "✓  Correction Applied"))
        w["undo"].configure(state="normal" if s.get("orig") is not None and not running else "disabled")
        w["save"].configure(state="normal" if has_subs else "disabled")
        w["film"].configure(state="normal" if has_subs and has_film and self._film_job is None
                            and self._ffmpeg_path else "disabled")
        if not running and not w["status"].cget("text"):
            if not (has_film and has_subs):
                w["status"].configure(text="Open a film and its subtitles first (File > Open Video, "
                                           "File > Open Subtitles).", text_color=MUTED)
            elif not self._vid["audio"]:
                w["status"].configure(text="The film has no sound, so add your own points.", text_color=AMBER)
        head, detail = td.describe(model, self._vid["duration"])
        if model is None:
            head, detail = "", ["Measure Drift found no match with the speech: nothing to correct from. This subtitle "
                                "file doesn't suit this film. Please try to locate a better-suited subtitle file, or "
                                "make one here with the built-in Whisper transcription (the Whisper & Cross-check workspace)."
                                if d.get("unmatched") == d["key"] and not d["points"] else
                                "Measure Drift, or add points of your own, to see what's wrong with the timing."]
        # Lines missing from part of the film (Adrian, 2 Nov 2026: an Abbott and Costello SRT
        # was in time but stopped 17 minutes early), shown as soon as both are open.
        gaps = (td.coverage([(c["start"], c["end"]) for c in self._drift_cues()], self._vid["duration"], model)
                if has_film and has_subs else [])
        self._drift["gaps"] = [(lo, hi) for _text, lo, hi in gaps]   # shaded on the chart
        colour = (GREEN if model is not None and model.kind == "none" and not model.breaks
                  else AMBER if model is not None and model.irregular else TEXT)
        if gaps:
            head = (head + ", but part of the film has no lines") if head else "Part of the film has no lines"
            head = head.replace("In sync: nothing to correct, but", "In time, but")
            detail = [text for text, _lo, _hi in gaps] + detail
            colour = AMBER
        # No points at the start or end (Adrian, 2 Nov 2026: Dr Jekyll's flat line hid a cut scene).
        unchecked = (td.unmeasured(self._drift["points"], [(c["start"], c["end"]) for c in self._drift_cues()],
                                   model, self._vid["duration"]) if model is not None and has_subs else [])
        if unchecked:
            detail = unchecked + detail
            colour = AMBER
        if model is not None and model.cuts:
            colour = AMBER
        damage = ts.known(self._vid["path"]) if has_film else None
        if damage:     # its own result (16 Dec 2026), whatever the timing shows
            head = (head + ", and the video file is damaged") if head else "The video file is incomplete or damaged"
            detail = [ts.describe(damage)] + detail
            colour = AMBER
        w["head"].configure(text=head, text_color=colour)
        w["detail"].configure(text="\n".join(detail), text_color=TEXT if model is not None else MUTED)
        # Uneven suits it only when the points really wander; judged on the straight-line fit.
        base = d.get("base")
        w["shape_tip"].configure(text="" if base is None or base.unsure or (base.kind == "none" and not base.breaks) else
                                 "← Uneven suits this film" if td.uneven_suits(base) else
                                 "← Steady suits this film",
                                 text_color=AMBER if td.uneven_suits(base) else GREEN)
        drift = s.get("drift")
        fine_note = ("  Fine Timing is on the lines too: Save as a New SRT to keep it."
                     if s.get("fine_whisper") else "")
        if drift is not None:
            same = drift is model
            if not same and s.get("fine_whisper"):
                w["applied"].configure(text="A correction and Fine Timing are on the lines. This fit was measured "
                                            "from the times in the file, so don't apply it: Save as a New SRT.",
                                       text_color=GREEN)
            else:
                w["applied"].configure(text=("Applied: this correction is on the lines now." if same else
                                             "A correction is applied; the fit has changed since. Apply again to use it.")
                                       + fine_note, text_color=GREEN if same else AMBER)
        elif fine_note:
            w["applied"].configure(text="Fine Timing is on the lines now: Save as a New SRT to keep it.",
                                   text_color=GREEN)
        else:
            w["applied"].configure(text="")
        tip = td.advice(model, d["points"], drift is not None and drift is model, bool(s.get("fine_whisper")),
                        tw.whisper_installed(), drift is not None) if has_subs and not running else None
        if tip:
            head_, reason, level = tip
            if unchecked and "Apply Correction" not in head_ and not model.unsure and "little to go on" not in reason:
                reason += "  Also play a little of the part with no points (in the Correction panel): it wasn't measured."
            edge = {"ok": GREEN, "tip": BLUE, "look": AMBER}[level]
            w["next"].configure(border_color=edge)
            w["next_head"].configure(text=head_, text_color=edge)
            w["next_text"].configure(text=reason)
            if not w["next"].winfo_ismapped():
                w["next"].pack(fill="x", pady=(8, 0), after=w["chart"])
        else:
            w["next"].pack_forget()
        self._fill_drift_tree()
        self._draw_drift_chart()

    # The points: {"s": time in the file, "f": where it belongs in the film, "source":
    # "speech" or "hand", "sure", "on", "lines"}.

    def _fill_drift_tree(self):
        d, tree = self._drift, self._dw["tree"]
        tree.delete(*tree.get_children())
        model = d["model"]
        out = set(model.outliers) if model is not None else set()
        for n, p in enumerate(d["points"]):
            error = p["s"] - p["f"]
            if not p["on"]:
                fit = "—"
            elif n in out:
                fit = "left out"
            elif model is not None:
                fit = f"{model.at(p['s']) - p['f']:+.2f} s"
            else:
                fit = ""
            source = "You" if p["source"] == "hand" else "Speech" if p["sure"] else "Speech (weak)"
            if p["source"] == "speech":
                source += f", {p['lines']} lines"
            tags = ["odd"] if n % 2 else []
            if not p["on"] or n in out:
                tags.append("off")
            elif p["source"] == "hand":
                tags.append("hand")
            tree.insert("", "end", iid=str(n), tags=tags,
                        values=("✓" if p["on"] else "–", self._drift_clock(p["f"]), self._drift_clock(p["s"]),
                                f"{error:+.2f} s", source, fit))
        if d["selected"] in d["points"]:
            iid = str(d["points"].index(d["selected"]))
            tree.selection_set(iid)
            tree.see(iid)
        on = sum(1 for p in d["points"] if p["on"])
        self._dw["count"].configure(text=f"{len(d['points'])} point{'s' if len(d['points']) != 1 else ''}"
                                         + (f", {on} used" if on != len(d["points"]) else "")
                                    if d["points"] else "")

    @staticmethod
    def _drift_clock(seconds):
        tenths = max(0, round(seconds * 10))
        return f"{tenths // 36000}:{tenths // 600 % 60:02d}:{tenths // 10 % 60:02d}.{tenths % 10}"

    def _drift_refit(self):
        d = self._drift
        d["points"].sort(key=lambda p: p["s"])
        speech = d["speech"] if d["speech_film"] == self._vid["path"] else None
        cues = [(c["start"], c["end"]) for c in self._drift_cues()]
        d["base"] = td.fit(d["points"], self._vid["duration"], speech, cues) if d["points"] else None
        d["model"] = (td.following(d["base"], d["points"]) if d["follow"] and d["base"] is not None
                      else d["base"])
        self._refresh_drift()

    def _set_drift_shape(self, choice):
        self._drift["follow"] = choice == "Uneven"
        self._drift_refit()
        self._dev_drift("drift shape", shape=choice)

    def _drift_point_chosen(self):
        d = self._drift
        sel = self._dw["tree"].selection()
        point = d["points"][int(sel[0])] if sel else None
        if point is d["selected"]:
            return
        d["selected"] = point
        self._refresh_drift()
        if point is not None:
            self._go_to_drift_point(point)

    def _go_to_drift_point(self, point):
        """To the line nearest the point, as it's timed now (a speech point is the middle of a stretch)."""
        s = self._subs
        if not s["cues"] or not self._vid["duration"]:
            return
        shift = s["offset_ms"] / 1000
        cue = min(s["cues"], key=lambda c: abs(c.get("src", c["start"]) - point["s"]))
        self._go_to_time(cue["start"] + shift)

    def _toggle_drift_point(self):
        point = self._drift["selected"]
        if point is not None:
            point["on"] = not point["on"]
            self._drift_refit()
            self._dev_drift("drift point on/off", point=dev.points_summary([point])[0])

    def _delete_drift_point(self):
        d = self._drift
        if d["selected"] in d["points"]:
            gone = dev.points_summary([d["selected"]])[0]
            d["points"].remove(d["selected"])
            d["selected"] = None
            self._drift_refit()
            self._dev_drift("drift point deleted", point=gone)

    def _add_drift_point(self):
        """The line at the playhead (or the next) belongs where it shows now, with the offset."""
        s, d = self._subs, self._drift
        if not s["cues"] or not self._vid["path"]:
            return
        self._drift_sync()
        shift = s["offset_ms"] / 1000
        t = self._frame_time - shift
        i = bisect.bisect_right(s["starts"], t) - 1
        if i < 0 or s["cues"][i]["end"] <= t:
            i += 1
        if i >= len(s["cues"]):
            self._dw["status"].configure(text="There's no line at or after the playhead.", text_color=AMBER)
            return
        cue = s["cues"][i]
        point = {"s": cue.get("src", cue["start"]), "f": cue["start"] + shift, "sure": True, "on": True,
                 "lines": 1, "source": "hand"}
        # one point of yours a line: a second on the same line replaces the first
        d["points"] = [p for p in d["points"] if not (p["source"] == "hand" and abs(p["s"] - point["s"]) < 1e-3)]
        d["points"].append(point)
        d["selected"] = point
        self._dw["status"].configure(text=f"Point added: the line at {self._drift_clock(point['s'])} in the file "
                                          f"belongs at {self._drift_clock(point['f'])} in the film.", text_color=TEXT)
        self._drift_refit()
        self._dev_drift("drift point added", point=dev.points_summary([point])[0])

    def _measure_drift(self):
        d, s = self._drift, self._subs
        film = self._vid["path"]
        if (d["job"] is not None or self._find is not None or self._film_job is not None or not film
                or not s["cues"] or not self._vid["audio"] or not self._ffmpeg_path
                or s.get("fine_whisper")):    # Fine Timing is on the lines: see _refresh_drift
            return
        self._drift_sync()
        key, duration = d["key"], self._vid["duration"]
        cues = [(c["start"], c["end"]) for c in self._drift_cues()]
        speech = d["speech"] if d["speech_film"] == film else None
        started = time.monotonic()
        job = {"proc": None, "stop": False, "started": started,
               "detail": "Listening to the film's speech...\n\nAbout 20-60 s for a whole film the first time."
                         if speech is None else "Matching the lines to the speech..."}
        d["job"] = job
        self._dw["bar"].start()
        self._dw["status"].configure(text="Listening to the film's speech... (about 20-60 s for a whole film)"
                                     if speech is None else "Matching the lines to the speech...", text_color=TEXT)
        self._show_drift_busy()
        self._refresh_all()

        def keep(proc):
            job["proc"] = proc
            full_speed(proc)
            if job["stop"]:
                proc.kill()

        def progress(text, _fraction):
            def show():
                if d["job"] is job:
                    self._dw["status"].configure(text=text)
                    job["detail"] = text
                    if self._film_job is None:      # Save Video has the spinner while it runs
                        self._busy.set_detail(text)
            self._run_on_main(show)

        def worker():
            sp = speech
            try:
                if sp is None:
                    pan = None   # surround sound: listen mostly to the centre channel, as Find Timing does
                    if self._ffprobe_path:
                        _count, names = tw.probe_channels(self._ffmpeg_path, self._ffprobe_path, film, 0,
                                                          SUBPROCESS_WINDOW_KWARGS)
                        pan = tw.build_downmix("dialogue", names)
                    errors = []
                    rhythm = td.speech_rhythm(self._ffmpeg_path, film, 0, keep, pan, SUBPROCESS_WINDOW_KWARGS,
                                              errors.append)
                    if job["stop"]:
                        rhythm = None
                    elif rhythm is None:
                        raise td.DriftError("The film's sound couldn't be read, or is too short to measure.")
                    sp = td.Speech(rhythm) if rhythm is not None else None
                    if rhythm is not None:
                        ts.remember(film, ts.check(self._ffprobe_path, film, "".join(errors),
                                                   run_kwargs=SUBPROCESS_WINDOW_KWARGS))
                points, retried = (None, "") if sp is None else td.measure_best(sp, cues, duration, progress, lambda: job["stop"])
                result = (sp, points, retried)
            except (OSError, subprocess.SubprocessError, ValueError, td.DriftError) as exc:
                result = exc

            def finish():
                d["job"] = None
                self._dw["bar"].stop()
                if self._film_job is None:
                    self._busy.hide()
                if job["stop"] or d["key"] != key:
                    self._dw["status"].configure(text="Stopped. Nothing was changed.", text_color=MUTED)
                    self._refresh_all()
                    return
                if isinstance(result, Exception):
                    self._dw["status"].configure(text=f"Couldn't measure: {result}", text_color=RED)
                    self._refresh_all()
                    return
                sp_done, points, retried = result
                d["speech"], d["speech_film"] = sp_done, film
                took = time.monotonic() - started
                d["points"] = [p for p in d["points"] if p["source"] == "hand"]
                for p in points or []:
                    d["points"].append(dict(p, on=True))
                d["unmatched"] = None if points else d["key"]   # for the empty chart's message
                if points:
                    self._dw["status"].configure(text=f"Matched {len(points)} stretches of the film to the speech "
                                                      f"({took:.0f} s)." + (" " + retried if retried else ""),
                                                 text_color=TEXT)
                else:
                    self._dw["status"].configure(text="No stretch of the film matched the speech clearly. "
                                                      "Add points of your own instead.", text_color=AMBER)
                self._drift_refit()
                self._show_drift_view("Before correction")
                self._refresh_all()
                speech = td.np.diff(sp_done.prefix) if sp_done is not None else None
                self._dev_drift("measure drift", seconds=took, speech=self._devlog.keep_speech(film, speech),
                                retried=retried or None, damaged=ts.known(film))
            self._run_on_main(finish)
        threading.Thread(target=worker, daemon=True).start()

    def _show_drift_busy(self):
        """The big spinner for Measure Drift, as Save Video has (Adrian, 3 Nov 2026)."""
        job = self._drift["job"]
        if job is not None:
            self._busy.show("Measuring the drift...", job["detail"], job["started"])

    def _abort_drift(self):
        job = self._drift["job"] or self._fine["job"]
        if job is None:
            return
        job["stop"] = True
        if job["proc"] is not None:
            try:
                job["proc"].kill()
            except Exception:
                pass
        self._dw["status"].configure(text="Stopping...", text_color=MUTED)

    def _apply_drift(self):
        """Every line onto the fit (copies of the file's lines; the file isn't touched)."""
        s, model = self._subs, self._drift["model"]
        # Never a fit with too few points to trust, however this was reached (9 Nov 2026).
        if model is None or model.unsure or not s["cues"] or not self._ok_after_fine_timing(model):
            return
        if not s.get("fine_whisper") and not self._ok_to_drop_fine("Apply Correction"):
            return
        if s.get("orig") is None:
            s["fine_orig"] = s.get("fine_edits", 0)    # lines timed by hand before it go through it
        orig = self._drift_cues()
        s["orig"] = orig
        s["cues"] = model.apply(orig)
        s["starts"] = [c["start"] for c in s["cues"]]
        s["drift"] = model
        self._fine_reset()
        self._dev_drift("apply drift correction", lines_after=len(s["cues"]),
                        left_out=[{"start": a, "end": b} for a, b in model.dropped])
        gone = len(model.dropped)
        self._set_offset(0, "Drift corrected in Automatic Timing Adjustments: check it, then Save as a New SRT."
                         + (f" {gone} line{'s' if gone != 1 else ''} from a scene missing from this film "
                            f"{'were' if gone != 1 else 'was'} left out." if gone else ""))
        self._show_drift_view("After correction")
        self._refresh_all()

    def _ok_after_fine_timing(self, model):
        """Apply Correction once Fine Timing is on the lines (Adrian, 7 Nov 2026: on Charade the
        fit, measured before Fine Timing, was applied after it and moved every line 0.2 s late,
        with no question). Fine Timing has put each line on its first word already, so the fit
        would move them all again: say so, and only go on if asked to (No is the default)."""
        s = self._subs
        if not s.get("fine_whisper"):
            return True
        base = self._drift_cues()
        shift = [model.at(c["start"]) - c["start"] for c in base[:: max(1, len(base) // 50)]]
        typical = sorted(abs(x) for x in shift)[len(shift) // 2] if shift else 0.0
        later = sum(shift) / len(shift) > 0 if shift else True
        return messagebox.askyesno(
            "Apply Correction after Fine Timing?",
            "Fine Timing has already put every line onto its first spoken word.\n\n"
            "This correction was measured before Fine Timing, so applying it now would move every "
            f"line again (typically {typical:.2f} s {'later' if later else 'earlier'}), and they "
            "would no longer start with the words.\n\n"
            "You don't need it: Fine Timing has done the job. Save as a New SRT instead.\n\n"
            "Apply the correction anyway?", icon="warning", default="no", parent=self)

    def _drift_ready_to_save(self, title="Save SRT"):
        """Save SRT, Ctrl+S or Save Film in the Drift Workspace with a fit that isn't on the lines:
        ask first (Adrian, 2 Nov 2026: The Way was saved straight after Measure Drift, so
        its file came out with the old times). True to go on saving. Not after Fine Timing: it
        has timed the lines itself, and the fit would only move them off the words (Charade)."""
        model, s = self._drift["model"], self._subs
        if model is None or s.get("drift") is model or s.get("fine_whisper"):
            return True
        if model.unsure:
            # Don't offer a fit that can't be trusted (9 Nov 2026: Yes here applied the Spellbound
            # SRTs' fits, moving the lines by 92 to 188 s, though Apply Correction was greyed out).
            # With nothing applied the lines just keep the file's times; with an earlier correction
            # on them, say so rather than saving it without a word.
            if s.get("drift") is None:
                return True
            return messagebox.askokcancel(
                title, "A correction is on the lines, but the latest fit can't be trusted, so it won't be "
                       "used.\n\nSave the lines with the correction that's on them?\n\n"
                       "OK: save them.\nCancel: don't save.", icon="warning", parent=self)
        if model.kind == "none" and not model.breaks:
            return True
        what = ("A different correction is on the lines; the latest fit isn't applied."
                if s.get("drift") is not None else
                "The correction hasn't been applied, so the lines would be saved with the times in the file.")
        answer = messagebox.askyesnocancel(
            title, f"{what}\n\nApply the correction, then save?\n\n"
                        "Yes: apply it and save.\nNo: save without it.\nCancel: don't save.",
            icon="warning", parent=self)
        if answer is None:
            return False
        if answer:
            self._apply_drift()
        return True

    def _undo_drift(self):
        s = self._subs
        if s.get("orig") is None or not self._ok_to_drop_fine("Undo Correction"):
            return
        s["cues"] = s.pop("orig")
        s["starts"] = [c["start"] for c in s["cues"]]
        s.pop("drift", None)
        self._fine_reset()
        self._dev("undo drift correction")
        self._set_offset(0, "Back to the times in the file.")
        self._refresh_all()

    # ---------------------------------------------------------- Fine Timing (Whisper), v0.4
    # The deeper level after Measure Drift (Adrian, 6 Nov 2026): the drift correction puts the
    # lines right on the whole but leaves each a few tenths out, which he was fixing line by
    # line. Whisper hears each line's first word, and toolbox_finetime moves the line onto it.
    # One undo step (Undo Fine Timing, or Ctrl+Z like any single-line edit).

    def _fine_settings(self):
        """The Whisper Workspace's choices: model, language (None: detect), sound, clean-up, CPU."""
        w = self._wh
        return {"model": w["model"].get(), "language": tw.LANGUAGES.get(w["language"].get()),
                "language_name": w["language"].get(), "channels": tw.CHANNEL_MODES[w["surround"].get()],
                "surround": w["surround"].get(), "cleanup": w["cleanup"].get(),
                "cpu": tw.CPU_SHARES[w["cpu"].get()], "gentle": bool(w["gentle"].get())}

    def _fine_whisper(self):
        s, f, d = self._subs, self._fine, self._drift
        film = self._vid["path"]
        if (f["job"] is not None or d["job"] is not None or self._find is not None or self._film_job is not None
                or self._whisper_job is not None or not film or not s["cues"] or not self._ffmpeg_path):
            return
        if not self._vid["audio"]:
            messagebox.showinfo("Fine Timing", "This film has no sound track to listen to.", parent=self)
            return
        if not tw.whisper_installed():
            if sys.platform != "win32":      # the Get Whisper button makes a Windows pack: Linux uses pip
                messagebox.showinfo("Fine Timing", "Fine Timing needs Whisper, and it isn't on this computer yet.\n\n"
                                    + tw.pack_advice(), parent=self)
                return
            if messagebox.askyesno("Fine Timing", "Fine Timing needs Whisper, and it isn't on this PC yet.\n\n"
                                   + tw.pack_advice(button=True) + "\n\nGet it now?", parent=self):
                self._get_whisper_pack()
            return
        opts = self._fine_settings()
        key = (film, opts["model"], opts["language"], opts["channels"], opts["cleanup"])
        if f["words_key"] != key:
            # The second-level dialogue (Adrian, 6 Nov 2026): say it's a deeper analysis, and how long.
            # Charade (1 h 53 min, 'small', GTX 1070): 5 to 11 minutes (6 Nov 2026)
            minutes = max(1, round((self._vid["duration"] or 0) / 60 / 10))
            download = ("" if tw.model_downloaded(opts["model"]) else
                        f"\n\nThe '{opts['model']}' model isn't downloaded yet ({tw.MODEL_INFO[opts['model']][1]}); "
                        "it will be downloaded first and kept for next time.")
            if not messagebox.askokcancel(
                    "Fine Timing: a deeper analysis",
                    "Fine Timing goes line by line. Whisper listens to the whole film, and each line is moved "
                    "onto the moment its first word is spoken. Lines it doesn't hear move with the lines "
                    "around them; descriptions of sounds stay with their neighbours.\n\n"
                    f"This is a deeper analysis than Measure Drift: about {minutes} minute{'s' if minutes != 1 else ''} "
                    "for this film with a graphics card, and much longer on the processor alone. "
                    "Abort stops it, and nothing changes until it's finished.\n\n"
                    f"Whisper: the '{opts['model']}' model, {opts['language_name']}, {opts['surround']} "
                    "(as set in the Whisper Workspace)." + download, parent=self):
                return
        started = time.monotonic()
        job = {"proc": None, "stop": False, "started": started, "detail": "Starting Whisper..."}
        f["job"] = job
        # No bar under Measure Drift while Fine Timing runs (Adrian, 21 Nov 2026): the spinner panel is
        # showing, and two animations at once were confusing. The status line still reports progress.
        self._dw["status"].configure(text="Fine Timing: starting Whisper...", text_color=TEXT)
        self._busy.show("Fine Timing: a deeper analysis...", job["detail"], started)
        self._refresh_all()

        def keep(proc):
            job["proc"] = proc
            if job["stop"]:
                proc.kill()

        def report(kind, value):
            def show():
                if f["job"] is not job:
                    return
                if kind == "phase":
                    text = value
                elif kind == "download":
                    text = f"Downloading the model: {value:.0%}"
                else:
                    text = f"Listening to the speech, line by line: {value:.0%}"
                    took = time.monotonic() - started
                    if 0.05 < value < 1 and took > 30:
                        left = took * (1 - value) / value
                        text += f"  (about {left / 60:.0f} min left)" if left >= 90 else f"  (about {left:.0f} s left)"
                job["detail"] = text
                self._whisper_status(self._dw["status"], text)
                self._busy.set_detail(text)
            self._run_on_main(show)

        def worker():
            try:
                if f["words_key"] == key:
                    result = f["words"]
                else:
                    segments, info = tw.transcribe(
                        film, 0, self._ffmpeg_path, self._ffprobe_path, opts["model"], opts["language"],
                        opts["channels"], opts["cleanup"], [], report, lambda: job["stop"], self._whisper_models,
                        SUBPROCESS_WINDOW_KWARGS, keep, cpu_share=opts["cpu"], gentle=opts["gentle"],
                        for_timing=True)
                    result = ft.words_from_segments(segments)
                    job["advice"] = info.get("advice", "")
                    if not result:
                        raise RuntimeError("Whisper didn't hear any speech in this film.")
            except tw.Aborted:
                result = None
            except Exception as exc:  # shown in the status line
                result = exc
            self._run_on_main(lambda: self._fine_finished(job, key, opts, result))
        threading.Thread(target=worker, daemon=True).start()

    def _fine_finished(self, job, key, opts, result):
        f, s = self._fine, self._subs
        if f["job"] is not job:
            return
        f["job"] = None
        self._dw["bar"].stop()
        self._busy.hide()
        self._whisper_status(self._dw["status"], "")     # back to the plain style, if it stopped mid-download
        took = time.monotonic() - job["started"]
        if result is None or job["stop"]:
            self._dw["status"].configure(text="Fine Timing stopped. Nothing was changed.", text_color=MUTED)
            self._refresh_all()
            return
        if isinstance(result, Exception):
            self._dw["status"].configure(text=f"Fine Timing didn't work: {result}", text_color=RED)
            self._dev("whisper fine timing", error=str(result), seconds=took)
            self._refresh_all()
            return
        f["words"], f["words_key"] = result, key
        if self._vid["path"] != key[0] or not s["cues"]:
            self._dw["status"].configure(text="The film or subtitles changed while Whisper listened: "
                                              "nothing was changed.", text_color=AMBER)
            self._refresh_all()
            return
        off = s["offset_ms"] / 1000
        plan = ft.plan([{"start": c["start"] + off, "words": c["words"]} for c in s["cues"]], result)
        counts = ft.summary([how for _start, how in plan])
        before = [c["start"] for c in s["cues"]]
        moved = self._adv_edit("fine timing (Whisper)", None,
                               lambda: ft.apply(s["cues"], [start - off for start, _how in plan]))
        s["fine_whisper"] = True
        s["fine_whisper_token"] = s.get("fine_token")
        # for the chart: how far each line was out (+ late), where Whisper heard it
        s["fine_moves"] = [(old + off, old - c["start"]) for old, c, (_st, how) in zip(before, s["cues"], plan)
                           if how == ft.HEARD]
        shifts = [abs(m) for _t, m in s["fine_moves"]]
        typical = float(td.np.median(shifts)) if shifts else 0.0
        took_words = f"{took / 60:.1f} min" if took >= 90 else f"{took:.0f} s"
        self._dw["status"].configure(
            text=f"Fine Timing moved {moved:,} of {len(s['cues']):,} lines ({took_words}): {counts[ft.HEARD]:,} onto "
                 f"their first word (typically {typical:.2f} s), {counts[ft.NEIGHBOURS] + counts[ft.SOUND]:,} "
                 f"with the lines around them; {counts[ft.KEPT]:,} left as they were. "
                 "Check a few in the preview; Undo Fine Timing puts them back.", text_color=TEXT)
        self._dev("whisper fine timing", seconds=took, model=opts["model"], language=opts["language"],
                  channels=opts["channels"], cleanup=opts["cleanup"], words=len(result), moved=moved,
                  lines=len(s["cues"]), counts=counts, typical_move=round(typical, 3), lead=ft.LEAD)
        self._show_drift_view("After correction")
        self._refresh_all()
        if job.get("advice"):
            messagebox.showwarning("Whisper ran on the processor", job["advice"], parent=self)

    def _fine_undoable(self):
        """Undo Fine Timing works while it's the last change to the lines (later ones: Ctrl+Z first)."""
        s = self._subs
        return bool(s.get("fine_whisper") and s.get("fine_undo")
                    and s.get("fine_token") is s.get("fine_whisper_token"))

    def _undo_fine_whisper(self):
        s = self._subs
        if not self._fine_undoable() or self._fine["job"] is not None:
            return
        self._adv_undo()
        s.pop("fine_whisper", None)
        s.pop("fine_moves", None)
        self._dw["status"].configure(text="Fine Timing undone: the lines are back where they were.", text_color=MUTED)
        self._refresh_all()

    def _ok_to_drop_fine(self, action):
        """Applying or undoing a drift correction replaces the corrected lines, and with them any
        timed one by one in Advanced Timing Adjustments since it was applied: ask first."""
        s = self._subs
        lost = s.get("fine_edits", 0) - s.get("fine_orig", 0)
        if s.get("orig") is None or lost <= 0:
            return True
        return messagebox.askyesno(action, f"{lost} change{'s' if lost != 1 else ''} to single lines, made in "
                                   "Advanced Timing Adjustments since the correction was applied, would be "
                                   f"lost.\n\n{action} anyway?", icon="warning", parent=self)

    def _fine_reset(self):
        """After a drift correction is applied or undone: the lines are new, so the single-line
        edits' undo steps go (edits made before the correction stay in the lines)."""
        s = self._subs
        s["fine_edits"] = s.get("fine_orig", 0)
        s["fine_undo"], s["fine_redo"] = [], []
        s.pop("fine_whisper", None)
        s.pop("fine_moves", None)
        if s.get("fine_token") is not None:
            s["fine_token"] = object()

    def _set_drift_view(self, choice):
        self._drift["view"] = "after" if choice.startswith("After") else "before"
        # After correction: the chart's background turns a very deep green, so a switch to it is
        # seen (Adrian, 4 Nov 2026). Before: the usual deep blue.
        self._dw["chart"].configure(bg=AFTER_GREEN if self._drift["view"] == "after" else INSET)
        self._draw_drift_chart()

    def _show_drift_view(self, choice):
        """Turn the chart to "Before correction" or "After correction", the button with it
        (Adrian, 4 Nov 2026: Before once Measure Drift is done, After once it's applied)."""
        self._dw["view"].set(choice)
        self._set_drift_view(choice)

    def _draw_drift_chart(self):
        """Film time across; the error up (+ the lines are late). Before: the points and the fit;
        after: how far each point is from the fit."""
        d, c = self._drift, self._dw["chart"]
        c.delete("all")
        d["plot"] = None
        if not self._drift_shown:
            return
        width, height = c.winfo_width(), c.winfo_height()
        if width < 50 or height < 50:
            return
        points, model = d["points"], d["model"]
        # After Fine Timing (v0.4): each line Whisper heard, as far out as it was before it was
        # moved onto its first word (+ late), as small dots, ±2 s at most; shown in "After
        # correction", with or without a drift correction (a film in sync can still be fine-timed).
        fine = ([(t, max(-2.0, min(2.0, m))) for t, m in self._subs.get("fine_moves") or []]
                if d["view"] == "after" else [])
        if not points and not fine:
            # Measured, and nothing matched (Adrian, 2 Nov 2026: April Love's empty chart looked as
            # if it hadn't drawn): say so, rather than ask for a measurement that has been made.
            if d.get("unmatched") == d["key"]:
                c.create_text(width / 2, height / 2, fill=AMBER, font=(UI_FONT, 12), justify="center",
                              text="Measure Drift found nowhere in the film where these lines match the speech,\n"
                                   "so there's nothing to draw.\n\n"
                                   "These subtitles don't suit this film: they may be for another cut or release, or damaged.\n"
                                   "(Or the film is mostly music.)\n\n"
                                   "Please try to locate a better-suited subtitle file, or make one here\n"
                                   "with the built-in Whisper transcription (the Whisper & Cross-check workspace).")
            else:
                c.create_text(width / 2, height / 2, fill=MUTED, font=(UI_FONT, 12), justify="center",
                              text="Measure Drift, or add points of your own,\nto see the timing error here.")
            return
        after = d["view"] == "after" and model is not None
        out = set(model.outliers) if model is not None else set()

        def value(p):
            return model.at(p["s"]) - p["f"] if after else p["s"] - p["f"]

        end = max(self._vid["duration"] or 0.0, max((p["f"] for p in points), default=0.0), 1.0)
        lines = []   # the fit: [(film time, error)] for each part
        if model is not None and not after:
            last = max(c_["start"] for c_ in self._drift_cues())
            edges = [0.0] + [b for b in model.breaks] + [max(last, (end - model.intercepts[-1]) / model.b)]
            cut_at = {round(first, 3) for first, _last, _n in model.cuts}
            for k in range(len(edges) - 1):
                # After a missing scene the line starts at the join: the lines before that, on this
                # part's timing, are the ones left out (9 Nov 2026: Chalk N Duster's overlapped 3 minutes).
                start = edges[k]
                if k and round(start, 3) in cut_at:
                    start = min((model.at(start - 1e-6) - model.intercepts[k]) / model.b, edges[k + 1] - 1e-6)
                # straight, or bending at each point when following them
                xs = [start, edges[k + 1] - 1e-6]
                if model.follow is not None:
                    xs = sorted(xs + [x for x in model.follow[0] if start < x < edges[k + 1] - 1e-6])
                lines.append([(model.at(x), x - model.at(x)) for x in xs])
        # The scale comes from the points the fit uses (Adrian, 7 Nov 2026: on Sister Act one stray
        # point 115 s out made the chart 0 to +120 s and squashed the twelve good ones flat).
        # A point left out that falls outside is pinned at the edge, with an arrow and its value.
        used_pts = [p for n, p in enumerate(points) if p["on"] and n not in out] or points
        values = ([value(p) for p in used_pts] + [v for part in lines for _f, v in part] + [0.0]
                  + [m for _t, m in fine])
        lo, hi = min(values), max(values)
        # Never closer than 2 s top to bottom, so a small drift looks small (Adrian, 2 Nov
        # 2026: The Sting #1's 0.6 s over the film filled the chart and looked steep).
        if hi - lo < 2.0:
            mid = (hi + lo) / 2
            lo, hi = mid - 1.0, mid + 1.0
        pad = (hi - lo) * 0.08
        lo, hi = lo - pad, hi + pad
        x0, x1, y0, y1 = 64, width - 16, 12, height - 26

        def X(f):
            return x0 + (x1 - x0) * f / end

        def Y(v):
            return y1 - (y1 - y0) * (v - lo) / (hi - lo)

        # stretches of the film with no lines, shaded amber
        for lo_f, hi_f in d["gaps"]:
            c.create_rectangle(X(max(0.0, lo_f)), y0, X(min(end, hi_f)), y1, fill="#3a2a12", outline="")
            c.create_text(X(max(0.0, lo_f)) + 6, y1 - 4, anchor="sw", fill=AMBER, font=(UI_FONT, 9),
                          text="no lines")
        # the grid: seconds up the side, film time along the bottom
        step = next(s for s in (0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 30, 60, 120, 300, 600, 1e9) if (hi - lo) / s <= 6)
        v = math.ceil(lo / step) * step
        while v <= hi:
            c.create_line(x0, Y(v), x1, Y(v), fill=BORDER)
            c.create_text(x0 - 6, Y(v), anchor="e", fill=MUTED, font=(UI_FONT, 9),
                          text=(f"{v:+.1f} s" if step < 1 else f"{v:+.0f} s").replace("-", "−"))
            v += step
        c.create_line(x0, Y(0), x1, Y(0), fill=GREEN if after else MUTED, width=2 if after else 1)
        minutes = next(m for m in (1, 2, 5, 10, 15, 20, 30, 60, 1e9) if end / 60 / m <= 12)
        m = 0
        while m * 60 <= end:
            c.create_line(X(m * 60), y1, X(m * 60), y1 + 4, fill=MUTED)
            c.create_text(X(m * 60), y1 + 6, anchor="n", fill=MUTED, font=(UI_FONT, 9),
                          text=f"{int(m) // 60}:{int(m) % 60:02d}")
            m += minutes
        if model is not None:
            scenes = {round(first, 3) for first, _last, _n in model.cuts}
            for at in model.breaks:
                # A missing scene is where the part before it ends (9 Nov 2026: Chalk N Duster's marker
                # was at 0:12:12, on the later part's timing; the film joins at 0:15:21).
                x = X(model.at(at - 1e-6 if round(at, 3) in scenes else at))
                c.create_line(x, y0, x, y1, fill=RED, dash=(4, 3))
                c.create_text(x + 4, y0 + (66 if fine else 2), anchor="nw", fill=RED, font=(UI_FONT, 9),
                              text="missing scene" if round(at, 3) in scenes else "jump")   # below Fine Timing's caption
        for part in lines:
            c.create_line(*[q for f, v in part for q in (X(f), Y(v))], fill=GREEN, width=2)
        for t, m in fine:
            x, y = X(t), Y(m)
            c.create_oval(x - 1.5, y - 1.5, x + 1.5, y + 1.5, fill=FINE_DOT, outline="")
        if fine:
            # Big and plain that it's done (Adrian, 7 Nov 2026: in 9 pt it was easy to miss, and
            # with Before/After beside it, it looked like something still to apply).
            c.create_text(x1 - 16, y0 + 10, anchor="ne", fill=FINE_DOT, font=(UI_FONT, 14, "bold"), tags="caption",
                          text=f"✓  Fine Timing applied: {len(fine):,} lines moved onto their first word")
            c.create_text(x1 - 16, y0 + 34, anchor="ne", fill=TEXT, font=(UI_FONT, 11), tags="caption",
                          text="Each dot: how far out that line was before.  Undo Fine Timing puts them back.")
            bx0, by0, bx1, by1 = c.bbox("caption")
            c.create_rectangle(bx0 - 10, by0 - 6, bx1 + 10, by1 + 6, fill=c.cget("bg"), outline=FINE_DOT,
                               tags="caption_box")
        spots = []
        for n, p in enumerate(points):
            x, y = X(p["f"]), Y(value(p))
            used = p["on"] and n not in out
            colour = AMBER if p["source"] == "hand" else BLUE
            r = 5
            if not y0 + r <= y <= y1 - r:
                # Off the scale: pinned at the edge it's beyond, pointing the way, with its value.
                up = y < y0 + r
                y = y0 + r + 1 if up else y1 - r - 1
                c.create_text(x + 9, y, anchor="w", fill=MUTED, font=(UI_FONT, 9),
                              text=f"{'↑' if up else '↓'} {value(p):+.1f} s".replace("-", "−"))
            if used:
                c.create_oval(x - r, y - r, x + r, y + r, fill=colour, outline=colour)
            else:
                c.create_oval(x - r, y - r, x + r, y + r, fill="", outline=MUTED, width=2)
            if p is d["selected"]:
                c.create_oval(x - 9, y - 9, x + 9, y + 9, outline="#ffffff", width=2)
            spots.append((x, y, p))
        c.tag_raise("caption_box")      # Fine Timing's caption over the dots and labels
        c.tag_raise("caption")
        c.create_line(0, y0, 0, y1, fill=LINE_HEAD, width=2, tags="playhead", state="hidden")
        d["plot"] = {"x0": x0, "x1": x1, "y0": y0, "y1": y1, "end": end, "spots": spots}
        self._drift_playhead()

    def _drift_playhead(self):
        plot = self._drift["plot"]
        if not plot:
            return
        x = plot["x0"] + (plot["x1"] - plot["x0"]) * self._frame_time / plot["end"]
        chart = self._dw["chart"]
        chart.coords("playhead", x, plot["y0"], x, plot["y1"])
        chart.itemconfigure("playhead", state="normal" if self._vid["path"] else "hidden")

    def _drift_chart_click(self, event):
        plot = self._drift["plot"]
        if not plot or not self._vid["duration"]:
            return
        near = min(plot["spots"], key=lambda q: (q[0] - event.x) ** 2 + (q[1] - event.y) ** 2, default=None)
        if near is not None and (near[0] - event.x) ** 2 + (near[1] - event.y) ** 2 <= 12 ** 2:
            point = near[2]
            self._drift["selected"] = point
            self._refresh_drift()
            self._go_to_drift_point(point)
            return
        if plot["x0"] <= event.x <= plot["x1"]:
            self._go_to_time((event.x - plot["x0"]) / (plot["x1"] - plot["x0"]) * plot["end"])

    # ---- Advanced Timing Adjustments (Adrian, 2 Nov 2026) ----
    # Single lines timed by hand, like DaVinci Resolve's subtitle track: the caption timeline
    # (toolbox_timeline.py) under the shared preview, over the film's waveform, and a caption
    # list with the chosen line beside it. The edits change self._subs["cues"] in place, so the
    # other timing workspaces, Save SRT and Save Film all see them; each can be undone.
    # Times on screen are film times: the line's time in the file plus the nudges' offset.

    _ADV_COLUMNS = (("n", "#", 50, False, "e"), ("in", "In", 106, False, "center"),
                    ("out", "Out", 106, False, "center"), ("dur", "Dur", 50, False, "e"),
                    ("cps", "CPS", 46, False, "e"), ("words", "Words", 120, True, "w"))
    _ADV_UNDO = 300     # edits that can be undone

    def _build_adv_timeline(self, parent):
        """The caption timeline, under the picture. Packed only in Advanced Timing Adjustments."""
        a = self._aw = {}
        card, body = jj.card(parent, None, side="bottom", fill="x", pady=(10, 0))
        top = ctk.CTkFrame(body, fg_color="transparent")
        top.pack(fill="x", pady=(0, 6))
        ctk.CTkLabel(top, text="Caption timeline", font=ctk.CTkFont(size=14, weight="bold"),
                     anchor="w").pack(side="left")
        self._adv_snap = tk.BooleanVar(value=bool(self._settings.get("timeline_snap", True)))
        self._adv_ripple = tk.BooleanVar(value=False)
        self._adv_show_speech = tk.BooleanVar(value=bool(self._settings.get("timeline_speech", True)))
        for text, var, tip, setting in (
                ("Snap", self._adv_snap, "Edges snap to where speech starts and stops, and to the playhead,\n"
                                         "when dragged near them", "timeline_snap"),
                ("Ripple", self._adv_ripple, "Moving a line (or its end) moves every line after it too,\n"
                                             "keeping the gaps between them  (R turns it on and off)", None),
                ("Show speech", self._adv_show_speech, "Shade where the film's speech is, in green, behind the "
                                                       "waveform", "timeline_speech")):
            box = ctk.CTkCheckBox(top, text=text, variable=var, checkbox_width=18, checkbox_height=18,
                                  font=ctk.CTkFont(size=12),
                                  command=lambda s=setting, v=var: self._adv_option(s, v))
            box.pack(side="left", padx=(16, 0))
            CTkToolTip(box, tip)
        whole = ctk.CTkButton(top, text="Whole Film", width=90, height=26, font=ctk.CTkFont(size=12),
                              command=lambda: a["timeline"].fit())
        whole.pack(side="right")
        CTkToolTip(whole, "Zoom out to see the whole film")
        a["zoom"] = ctk.CTkSlider(top, from_=0, to=1, number_of_steps=200, width=170,
                                  command=lambda v: a["timeline"].set_zoom_fraction(float(v)))
        a["zoom"].pack(side="right", padx=(6, 10))
        CTkToolTip(a["zoom"], "Zoom: from the whole film to a tenth of a second\n"
                              "(or the mouse wheel over the timeline)")
        ctk.CTkLabel(top, text="Zoom", text_color=MUTED, font=ctk.CTkFont(size=12)).pack(side="right")
        a["wave_note"] = ctk.CTkLabel(top, text="", text_color=MUTED, font=ctk.CTkFont(size=11))
        a["wave_note"].pack(side="right", padx=(0, 14))
        hint = ctk.CTkLabel(body, text="Drag a line to move it, or its edges to change its start or end.  "
                                       "Right-click a line to split it in half.  Wheel: zoom.  Shift+wheel: scroll.  "
                                       "Click the ruler or the sound to move the playhead.", text_color=MUTED, font=ctk.CTkFont(size=11),
                            anchor="w")
        hint.pack(side="bottom", fill="x", pady=(4, 0))
        timeline = tl.CaptionTimeline(body, self, height=200)
        scroll = ctk.CTkScrollbar(body, orientation="horizontal", command=timeline.scrollbar_command, height=14)
        scroll.pack(side="bottom", fill="x", pady=(2, 0))
        timeline.set_scrollbar(scroll)
        timeline.pack(fill="x")
        a["timeline"] = timeline
        card.pack_forget()
        return card

    def _build_adv_side(self, parent):
        a = self._aw
        small = ctk.CTkFont(size=11)
        # Save first, at the bottom, so it always gets its room; the chosen line above it.
        _card, body = jj.card(parent, "Save", side="bottom", fill="x", pady=(10, 0))
        a["saved"] = ctk.CTkLabel(body, text="", anchor="w", justify="left", wraplength=470, text_color=MUTED,
                                  font=small)
        a["saved"].pack(fill="x")
        a["result"] = ctk.CTkLabel(body, text="", anchor="w", justify="left", wraplength=470,
                                   font=ctk.CTkFont(size=13, weight="bold"))
        a["result"].pack(fill="x")
        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", pady=(4, 0))
        row.grid_columnconfigure(0, weight=1)
        a["save"] = jj.AccentButton(row, text=SAVE_SRT_LABELS[0], height=32, command=self._save_subtitles)
        a["save"].grid(row=0, column=0, sticky="ew")
        CTkToolTip(a["save"], "Save the subtitles with this timing as a new SRT file  (Ctrl+Shift+S).\n"
                              "After that, Ctrl+S saves into the same file.")
        a["film"] = jj.AccentButton(row, text=SAVE_FILM_LABELS[0], height=32, command=self._save_film)
        a["film"].grid(row=1, column=0, sticky="ew", pady=(6, 0))
        CTkToolTip(a["film"], self._SAVE_FILM_TIP)

        _card, body = jj.card(parent, "Chosen Line", side="bottom", fill="x", pady=(10, 0))
        head = ctk.CTkFrame(body, fg_color="transparent")
        head.pack(fill="x")
        a["head"] = ctk.CTkLabel(head, text="", anchor="w", text_color=LINE_HEAD,
                                 font=ctk.CTkFont(family=MONO_FONT, size=13, weight="bold"))
        a["head"].pack(side="left")
        a["cps"] = ctk.CTkLabel(head, text="", anchor="e", font=ctk.CTkFont(size=12, weight="bold"))
        a["cps"].pack(side="right")
        CTkToolTip(a["cps"], f"Characters a second. Over {tl.CPS_LIMIT} is hard to read in time:\n"
                             "make the line longer, or split it.")
        times = ctk.CTkFrame(body, fg_color="transparent")
        times.pack(fill="x", pady=(4, 0))
        for key, text, tip in (("in", "In", "When the line starts. Type a time (e.g. 1:02:03,450) and press Enter."),
                               ("out", "Out", "When the line ends. Type a time and press Enter.")):
            ctk.CTkLabel(times, text=text, text_color=MUTED, font=ctk.CTkFont(size=12)).pack(side="left",
                                                                                         padx=(0, 4))
            entry = ctk.CTkEntry(times, width=118, justify="center", font=ctk.CTkFont(family=MONO_FONT, size=12))
            entry.pack(side="left", padx=(0, 12))
            entry.bind("<Return>", lambda _e, k=key: self._adv_typed(k))
            entry.bind("<KP_Enter>", lambda _e, k=key: self._adv_typed(k))
            entry.bind("<Escape>", lambda _e: (self._adv_show_chosen(), self._aw["timeline"].focus_set()))
            entry.bind("<FocusOut>", lambda _e: self._adv_show_chosen())
            CTkToolTip(entry, tip)
            a[key] = entry
        a["dur"] = ctk.CTkLabel(times, text="", text_color=MUTED, font=ctk.CTkFont(family=MONO_FONT, size=12))
        a["dur"].pack(side="left")
        a["words"] = ctk.CTkLabel(body, text="", anchor="w", justify="left", wraplength=470, text_color=LINE_WORDS,
                                  font=ctk.CTkFont(size=12))
        a["words"].pack(fill="x", pady=(4, 2))

        grid = ctk.CTkFrame(body, fg_color="transparent")
        grid.pack(fill="x", pady=(2, 0))
        for col in range(1, 5):
            grid.grid_columnconfigure(col, weight=1, uniform="adv")
        a["buttons"] = []

        def button(r, c, text, command, tip, span=1):
            btn = ctk.CTkButton(grid, text=text, height=24, width=40, font=small, command=command)
            btn.grid(row=r, column=c, columnspan=span, sticky="ew", padx=2, pady=2)
            CTkToolTip(btn, tip)
            a["buttons"].append(btn)
            return btn

        for r, label in enumerate(("Move", "Start", "End")):
            ctk.CTkLabel(grid, text=label, text_color=MUTED, font=small, anchor="w", width=44).grid(
                row=r, column=0, sticky="w")
        for c, (text, step, frames) in enumerate((("−100 ms", -0.1, 0), ("−1 frame", -1, 1),
                                                  ("+1 frame", 1, 1), ("+100 ms", 0.1, 0)), 1):
            keys = ("Shift+←" if step < 0 else "Shift+→") if not frames else ("Ctrl+←" if step < 0 else "Ctrl+→")
            button(0, c, text, lambda s=step, f=frames: self._adv_nudge("move", s, f),
                   f"Move the line {'earlier' if step < 0 else 'later'} by {text[1:]}  ({keys})")
        for r, edge, key in ((1, "start", "I"), (2, "end", "O")):
            button(r, 1, "−1 frame", lambda e=edge: self._adv_nudge(e, -1, 1), f"The line {edge}s a frame earlier")
            button(r, 2, "+1 frame", lambda e=edge: self._adv_nudge(e, 1, 1), f"The line {edge}s a frame later")
            button(r, 3, f"At Playhead  ({key})", lambda e=edge: self._adv_at_playhead(e),
                   f"The line {edge}s where the playhead is  (key: {key})", span=2)
        tools = ctk.CTkFrame(body, fg_color="transparent")
        tools.pack(fill="x", pady=(6, 0))
        tools.grid_columnconfigure((0, 1, 2, 3, 4, 5), weight=1, uniform="tools")
        for c, (key, text, command, tip) in enumerate((
                ("halve", "Split", self._adv_halve, "Make the chosen line into two copies of itself, each half as "
                                                    "long  (S or Insert,\nor right-click a line on the timeline).\n"
                                                    "For a caption that's missing: correct the words afterwards "
                                                    "in the Subtitle Editor."),
                ("split", "Split Words", self._adv_split, "Split the line in two at the playhead (or in the middle),\n"
                                                          "sharing its words out between the two  (Ctrl+B)"),
                ("merge", "Merge Next", self._adv_merge, "Join the line and the next into one  (Ctrl+M)"),
                ("delete", "Delete", self._adv_delete, "Delete the chosen line, or every line chosen  (Delete)\n"
                                                       "Delete pulls the lines after it up into the gap;\n"
                                                       "Backspace deletes it and leaves the others' times alone.\n"
                                                       "Ctrl+click lines to choose several, Shift+click for a run of them,\n"
                                                       "in the list or on the timeline. Undo brings them back."),
                ("undo", "Undo", self._adv_undo, "Undo the last change to the lines  (Ctrl+Z)"),
                ("redo", "Redo", self._adv_redo, "Redo it  (Ctrl+Y)"))):
            a[key] = ctk.CTkButton(tools, text=text, height=28, width=60, font=ctk.CTkFont(size=12),
                                   command=command)
            a[key].grid(row=0, column=c, sticky="ew", padx=2)
            CTkToolTip(a[key], tip)
        a["note"] = ctk.CTkLabel(body, text="", anchor="w", justify="left", wraplength=470, font=small)
        a["note"].pack(fill="x", pady=(4, 0))

        self._build_files_card(parent)
        _card, body = jj.card(parent, "Captions", fill="both", expand=True)
        top = ctk.CTkFrame(body, fg_color="transparent")
        top.pack(fill="x", pady=(0, 6))
        a["count"] = ctk.CTkLabel(top, text="", anchor="w", text_color=MUTED, font=ctk.CTkFont(size=12))
        a["count"].pack(side="left")
        for text, step, tip in (("Next  ▶", 1, "Choose the next line  (key: close bracket  ])"),
                                ("◀  Prev", -1, "Choose the line before  (key: open bracket  [)")):
            btn = ctk.CTkButton(top, text=text, width=74, height=26, font=ctk.CTkFont(size=12),
                                command=lambda s=step: self._adv_step(s))
            btn.pack(side="right", padx=(6, 0))
            CTkToolTip(btn, tip)
        table = ctk.CTkFrame(body, fg_color=INSET, corner_radius=8, border_width=1, border_color=BORDER)
        table.pack(fill="both", expand=True)
        # Several lines can be chosen, to delete them together (Adrian, 3 Nov 2026).
        tree = ttk.Treeview(table, columns=[c[0] for c in self._ADV_COLUMNS], show="headings",
                            style="Review.Treeview", selectmode="extended")
        for col, text, width, stretch, anchor in self._ADV_COLUMNS:
            tree.heading(col, text=text, anchor=anchor)
            tree.column(col, width=width, minwidth=width if not stretch else 80, stretch=stretch, anchor=anchor)
        tree.tag_configure("fast", foreground=AMBER)
        tree.tag_configure("odd", background="#121a31")
        scroll = ctk.CTkScrollbar(table, command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y", padx=(0, 2), pady=2)
        tree.pack(side="left", fill="both", expand=True, padx=(2, 0), pady=2)
        tree.bind("<<TreeviewSelect>>", lambda _e: self._adv_tree_chosen())
        tree.bind("<Double-Button-1>", self._adv_tree_double)
        CTkToolTip(tree, f"CPS: characters a second; over {tl.CPS_LIMIT} (amber) is hard to read in time.\n"
                         "Double-click In or Out to type a time.\n"
                         "Ctrl+click to choose several lines, Shift+click for a run of them; Delete deletes them.")
        a["tree"] = tree

    def _adv_option(self, setting, var):
        if setting:
            self._settings[setting] = bool(var.get())
            self._save_settings()
        self._aw["timeline"].redraw()

    # what the timeline asks for (toolbox_timeline.CaptionTimeline)

    def timeline_state(self):
        s, a, film = self._subs, self._adv, self._vid["path"]
        here = a["film"] == film and film is not None
        speech = a["speech"] if a["speech_film"] == film and film is not None else []
        return {"cues": s["cues"], "starts": s["starts"], "offset": s["offset_ms"] / 1000,
                "duration": self._vid["duration"], "playhead": self._frame_time, "selected": a["sel"],
                "peaks": a["peaks"] if here else None, "peak_top": a["peak_top"],
                "speech": speech if self._adv_show_speech.get() else [], "snap_to": speech,
                "snap": self._adv_snap.get(), "fps": self._vid["fps"] or 25.0, "marked": self._adv_marked(),
                "message": a["message"] if film else self._START_MESSAGE.split("\n")[0]}

    def timeline_halve(self, i):
        self._adv_halve(i)

    def timeline_select(self, i, seek):
        self._adv_select(i, seek=seek, centre=False)

    def timeline_mark(self, i, extend):
        """Ctrl+click on the timeline adds the line to the lines chosen (or takes it away);
        Shift+click chooses every line from the chosen one to it. As in the list."""
        tree, a = self._aw["tree"], self._adv
        if not tree.exists(str(i)):
            return
        if extend and a["sel"] is not None:
            lo, hi = sorted((a["sel"], i))
            tree.selection_set([str(n) for n in range(lo, hi + 1)])
        else:
            tree.selection_toggle(str(i))
        tree.focus(str(i))
        tree.see(str(i))
        self._adv_tree_chosen()

    def _adv_marked(self):
        """The lines chosen in the list, when more than one is."""
        sel = self._aw["tree"].selection()
        return {int(n) for n in sel} if len(sel) > 1 else set()

    def timeline_seek(self, t, final):
        if final or self._play is not None:
            self._go_to_time(t)
        else:
            self._time_slider.set(t)
            self._on_time_slide(t)     # the line moves at once, the picture follows
        self._adv["last_play"] = self._frame_time

    def timeline_edit(self, kind, i, value):
        """A drag on the timeline, as it goes: the lines change live; the undo step is
        made when it's let go (timeline_edit_done)."""
        s, a = self._subs, self._adv
        if a["drag_before"] is None:
            a["drag_before"] = (s.get("fine_token"), [dict(c) for c in s["cues"]])
        off = s["offset_ms"] / 1000
        ripple = self._adv_ripple.get()
        if kind == "move":
            got = tl.move(s["cues"], i, value, ripple, floor=-off)
        elif kind == "start":
            got = tl.set_start(s["cues"], i, value - off, floor=-off)
        else:
            got = tl.set_end(s["cues"], i, value - off, ripple)
        s["starts"] = [c["start"] for c in s["cues"]]
        self._adv_fill_rows([i])
        self._adv_show_chosen()
        self._schedule_render(delay=1)
        return got

    def timeline_edit_done(self, kind, i):
        s, a = self._subs, self._adv
        before, a["drag_before"] = a["drag_before"], None
        if before is None or s["cues"] == before[1]:
            return
        what = {"move": "drag line", "start": "drag start", "end": "drag end"}[kind]
        self._adv_changed(what, i, before[1][i], before)
        self._adv_note("")

    def timeline_zoomed(self):
        self._aw["zoom"].set(self._aw["timeline"].zoom_fraction())

    # the edits

    def _adv_floor(self):
        return -self._subs["offset_ms"] / 1000

    def _adv_line(self):
        """The chosen line, or else the line at the playhead (which is then chosen); None if neither."""
        a, s = self._adv, self._subs
        if not s["cues"]:
            return None
        if a["sel"] is not None and a["sel"] < len(s["cues"]):
            return a["sel"]
        i = self._adv_line_at(self._frame_time)
        if i is not None:
            self._adv_select(i, seek=False)
        return i

    def _adv_line_at(self, t, following=False):
        """The line showing at film time t (or with following, the next one), or None."""
        s = self._subs
        t -= s["offset_ms"] / 1000
        i = bisect.bisect_right(s["starts"], t) - 1
        if i >= 0 and s["cues"][i]["end"] > t:
            return i
        if following and i + 1 < len(s["cues"]):
            return i + 1
        return None

    def _adv_edit(self, what, i, fn):
        """One change to the lines: fn() changes them in place. Made an undo step if it changed anything."""
        s = self._subs
        before = (s.get("fine_token"), [dict(c) for c in s["cues"]])
        result = fn()
        if s["cues"] != before[1]:
            self._adv_changed(what, i, before[1][i] if i is not None and i < len(before[1]) else None, before)
        return result

    def _adv_changed(self, what, i, old, before):
        """After an edit: the undo step, everything that shows the lines, and the log."""
        s = self._subs
        undo = s.setdefault("fine_undo", [])
        undo.append(before + (s.get("fine_edits", 0),))
        del undo[:-self._ADV_UNDO]
        s["fine_redo"] = []
        s["fine_token"] = object()
        s["fine_edits"] = s.get("fine_edits", 0) + 1
        s["starts"] = [c["start"] for c in s["cues"]]
        self._adv_redraw_all()
        self._show_offset()
        off = s["offset_ms"] / 1000
        new = s["cues"][i] if i is not None and i < len(s["cues"]) else None
        self._dev("fine timing", edit=what, line=None if i is None else i + 1, ripple=self._adv_ripple.get(),
                  before=None if old is None else {"start": old["start"] + off, "end": old["end"] + off},
                  after=None if new is None else {"start": new["start"] + off, "end": new["end"] + off},
                  lines=len(s["cues"]), fine_edits=s["fine_edits"])

    def _adv_redraw_all(self):
        """The list, the chosen line, the timeline and the preview, after the lines changed;
        and the rest, such as the Files card's count of lines (split, merge and delete change it)."""
        self._adv["key"] = None
        self._adv_sync()
        self._refresh_all()
        self._schedule_render(delay=1)

    def _adv_note(self, text, colour=TEXT):
        self._aw["note"].configure(text=text, text_color=colour)

    def _adv_nudge(self, what, step, frames=0):
        """The chosen line moved, or its start or end, by `step` frames (frames=1) or seconds."""
        i = self._adv_line()
        if i is None:
            self._adv_note("Choose a line first: click it, or put the playhead on it.", AMBER)
            return
        s = self._subs
        delta = step / (self._vid["fps"] or 25.0) if frames else step
        cue = s["cues"][i]
        floor, ripple = self._adv_floor(), self._adv_ripple.get()
        if what == "move":
            self._adv_edit("move", i, lambda: tl.move(s["cues"], i, delta, ripple, floor))
        elif what == "start":
            self._adv_edit("start", i, lambda: tl.set_start(s["cues"], i, cue["start"] + delta, floor))
        else:
            self._adv_edit("end", i, lambda: tl.set_end(s["cues"], i, cue["end"] + delta, ripple))
        self._adv_note("")

    def _adv_at_playhead(self, edge):
        """The chosen line starts (or ends) at the playhead: the way to time a line by ear."""
        i = self._adv_line()
        if i is None:
            self._adv_note("Choose a line first: click it, or put the playhead on it.", AMBER)
            return
        s = self._subs
        t = self._frame_time - s["offset_ms"] / 1000
        if edge == "start":
            got = self._adv_edit("start at playhead", i, lambda: tl.set_start(s["cues"], i, t, self._adv_floor()))
        else:
            got = self._adv_edit("end at playhead", i, lambda: tl.set_end(s["cues"], i, t, self._adv_ripple.get()))
        if abs(got - t) > 0.0015:
            self._adv_note(f"The line {edge}s as near the playhead as its neighbours allow.", AMBER)
        else:
            self._adv_note("")

    def _adv_typed(self, key):
        """In or Out typed in and Enter pressed."""
        i = self._adv_line()
        entry = self._aw[key]
        text = entry.get().strip().replace(",", ".")
        t = self._parse_timecode(text)
        if i is None or t is None:
            self._adv_note("Type a time such as 1:02:03,450 or 83.5, then press Enter." if i is not None
                           else "Choose a line first.", AMBER)
            return "break"
        s = self._subs
        t -= s["offset_ms"] / 1000
        if key == "in":
            got = self._adv_edit("typed in", i, lambda: tl.set_start(s["cues"], i, t, self._adv_floor()))
        else:
            got = self._adv_edit("typed out", i, lambda: tl.set_end(s["cues"], i, t, self._adv_ripple.get()))
        self._adv_note("" if abs(got - t) <= 0.0015 else
                       "Set as near that time as the lines either side (and its length) allow.",
                       TEXT if abs(got - t) <= 0.0015 else AMBER)
        self._adv_show_chosen()
        self._aw["timeline"].show(s["cues"][i]["start"] + s["offset_ms"] / 1000,
                                  s["cues"][i]["end"] + s["offset_ms"] / 1000)
        return "break"

    def _adv_split(self):
        """The line at the playhead in two there; or the chosen line, in the middle."""
        s = self._subs
        if not s["cues"]:
            return
        t = self._frame_time - s["offset_ms"] / 1000
        i = self._adv_line_at(self._frame_time)
        if i is None:
            i = self._adv_line()
            if i is None:
                return
            cue = s["cues"][i]
            t = (cue["start"] + cue["end"]) / 2
        ok = self._adv_edit("split", i, lambda: tl.split(s["cues"], i, t))
        if ok:
            self._adv_select(i, seek=False)
            self._adv_note(f"Line {i + 1} split in two (lines {i + 1} and {i + 2}).")
        else:
            self._adv_note("It can't be split there: each part needs a word and a tenth of a second.", AMBER)

    def _adv_halve(self, i=None):
        """A line made into two copies of itself, each half as long, for a caption that's missing:
        the words are then corrected by hand (Adrian, 10 Nov 2026). The line given (right-clicked),
        else the one under the mouse on the timeline, else the chosen one."""
        s = self._subs
        if i is None:
            i = self._aw["timeline"].line_under_mouse()
        if i is None:
            i = self._adv_line()
        if i is None:
            self._adv_note("Choose a line first: click it, or put the playhead on it.", AMBER)
            return
        if self._adv_edit("halve", i, lambda: tl.halve(s["cues"], i)):
            self._adv_select(i, seek=False)
            self._adv_note(f"Line {i + 1} split in half: lines {i + 1} and {i + 2} have the same words for now. "
                           "Correct them in the Subtitle Editor.")
        else:
            self._adv_note("That line is too short to split: each half needs a tenth of a second.", AMBER)

    def _adv_merge(self):
        i = self._adv_line()
        s = self._subs
        if i is None or i + 1 >= len(s["cues"]):
            self._adv_note("There's no line after this one to join it to." if i is not None
                           else "Choose a line first.", AMBER)
            return
        self._adv_edit("merge", i, lambda: tl.merge(s["cues"], i))
        self._adv_select(i, seek=False)
        self._adv_note(f"Lines {i + 1} and {i + 2} joined as line {i + 1}.")

    def _adv_toggle_ripple(self):
        """R: Ripple on or off (Adrian, 4 Nov 2026)."""
        self._adv_ripple.set(not self._adv_ripple.get())
        self._adv_option(None, self._adv_ripple)
        self._adv_note("Ripple on: moving a line moves every line after it too  (R to turn it off)."
                       if self._adv_ripple.get() else "Ripple off: a move changes only that line  (R to turn it on).")

    def _adv_delete(self, ripple=True):
        """The chosen line deleted, or every line chosen (Adrian, 3 Nov 2026: lines for a scene
        cut from the film go, so the rest can be lined up). Undo brings them back.
        Delete (ripple): the lines after each deleted run are pulled earlier, so the next one
        starts where the first deleted one started. Backspace: nothing else moves (4 Nov 2026)."""
        s, tree = self._subs, self._aw["tree"]
        if not s["cues"]:
            return
        rows = sorted(int(n) for n in tree.selection())
        if not rows:
            i = self._adv_line()
            if i is None:
                self._adv_note("Choose a line first: click it, or put the playhead on it.", AMBER)
                return
            rows = [i]
        if len(rows) >= len(s["cues"]):
            self._adv_note("Every line is chosen: at least one has to stay.", AMBER)
            return
        runs = []       # e.g. "12-16, 20"
        for n in rows:
            if runs and runs[-1][1] == n - 1:
                runs[-1][1] = n
            else:
                runs.append([n, n])
        which = ", ".join(f"{a + 1}" if a == b else f"{a + 1}-{b + 1}" for a, b in runs)
        count = f"{len(rows)} line{'s' if len(rows) != 1 else ''}"

        pulled = []     # how far the lines after each run were pulled earlier

        def cut():
            cues = s["cues"]    # changed in place: the same list, as Undo keeps it
            for a, b in reversed(runs):
                if ripple and b + 1 < len(cues):
                    shift = cues[b + 1]["start"] - cues[a]["start"]
                    for c in cues[b + 1:]:
                        c["start"] -= shift
                        c["end"] -= shift
                    pulled.append(shift)
                del cues[a:b + 1]
        self._adv_edit(f"{'ripple ' if ripple else ''}delete {count} ({which})", rows[0], cut)
        self._adv_select(min(rows[0], len(s["cues"]) - 1), seek=False)
        moved = (f" The lines after {'them' if len(rows) != 1 else 'it'} moved up "
                 f"{sum(pulled):.2f} s to fill the gap." if pulled else
                 " The other lines kept their times." if not ripple else "")
        self._adv_note(f"{count[0].upper()}{count[1:]} deleted ({which}).{moved} Undo (Ctrl+Z) brings "
                       f"{'them' if len(rows) != 1 else 'it'} back.")

    def _adv_undo(self, redo=False):
        s = self._subs
        source, target = (s.get("fine_redo"), "fine_undo") if redo else (s.get("fine_undo"), "fine_redo")
        if not source:
            return
        token, cues, edits = source.pop()
        s.setdefault(target, []).append((s.get("fine_token"), [dict(c) for c in s["cues"]],
                                         s.get("fine_edits", 0)))
        s["cues"][:] = cues      # the same list: the Drift Workspace's points stay with it
        s["fine_token"], s["fine_edits"] = token, edits
        s["starts"] = [c["start"] for c in s["cues"]]
        if self._adv["sel"] is not None and self._adv["sel"] >= len(s["cues"]):
            self._adv["sel"] = len(s["cues"]) - 1
        self._adv_redraw_all()
        self._show_offset()
        self._adv_note("Redone." if redo else "Undone.", MUTED)
        self._dev("fine timing", edit="redo" if redo else "undo", lines=len(s["cues"]), fine_edits=edits)

    def _adv_redo(self):
        self._adv_undo(redo=True)

    # choosing a line

    def _adv_select(self, i, seek=True, centre=True):
        """Line i chosen: in the list, on the timeline and below; with seek, the playhead goes
        to its start (unless it's on the line already)."""
        a, s = self._adv, self._subs
        if i is None or not 0 <= i < len(s["cues"]):
            return
        a["sel"] = i
        tree = self._aw["tree"]
        if tree.exists(str(i)) and tree.selection() != (str(i),):
            tree.selection_set(str(i))
        if tree.exists(str(i)):
            tree.see(str(i))
        self._adv_show_chosen()
        off = s["offset_ms"] / 1000
        cue = s["cues"][i]
        timeline = self._aw["timeline"]
        if seek:
            timeline.show(cue["start"] + off, cue["end"] + off, centre=centre and not
                          timeline.view <= cue["start"] + off <= timeline.view + timeline.span())
            if not cue["start"] + off <= self._frame_time < cue["end"] + off:
                self._go_to_time(cue["start"] + off)
                a["last_play"] = self._frame_time
        timeline.redraw()

    def _adv_step(self, step):
        s = self._subs
        if not s["cues"]:
            return
        i = self._adv["sel"]
        if i is None:   # nothing chosen: from the playhead (the line at it, or the next)
            j = self._adv_line_at(self._frame_time, following=True)
            target = (j if j is not None else None) if step > 0 else \
                (j - 1 if j is not None else len(s["cues"]) - 1)
        else:
            target = i + step
        if target is not None and 0 <= target < len(s["cues"]):
            self._adv_select(target)

    def _adv_tree_chosen(self):
        tree = self._aw["tree"]
        sel = tree.selection()
        if len(sel) > 1:    # several chosen: the one clicked last is the chosen line, and nothing moves
            focus = tree.focus()
            self._adv["sel"] = int(focus) if focus in sel else int(sel[-1])
            self._adv_show_chosen()
            self._aw["timeline"].redraw()
        elif sel and int(sel[0]) != self._adv["sel"]:
            self._adv_select(int(sel[0]))
        else:
            self._adv_show_chosen()
            self._aw["timeline"].redraw()   # back to one line: the others' marks go

    def _adv_tree_double(self, event):
        """Double-click on In or Out: type that time in the Chosen Line card."""
        column = self._aw["tree"].identify_column(event.x)
        names = [c[0] for c in self._ADV_COLUMNS]
        index = int(column[1:]) - 1 if column.startswith("#") and column[1:].isdigit() else -1
        key = names[index] if 0 <= index < len(names) else None
        if key in ("in", "out"):
            entry = self._aw[key]
            entry.focus_set()
            entry.select_range(0, "end")
            return "break"
        return None

    # showing the lines

    def _adv_row(self, n, cue, off):
        rate = tl.cps(cue)
        tags = (["odd"] if n % 2 else []) + (["fast"] if rate > tl.CPS_LIMIT else [])
        values = (f"{n + 1:,}", srt_stamp(cue["start"] + off), srt_stamp(cue["end"] + off),
                  f"{cue['end'] - cue['start']:.2f}", f"{rate:.0f}", cue["words"].replace("\n", " / "))
        return values, tags

    def _adv_fill_rows(self, rows):
        s, tree = self._subs, self._aw["tree"]
        off = s["offset_ms"] / 1000
        for n in rows:
            if 0 <= n < len(s["cues"]) and tree.exists(str(n)):
                values, tags = self._adv_row(n, s["cues"][n], off)
                tree.item(str(n), values=values, tags=tags)

    def _adv_sync(self):
        """Bring the list and the timeline up to date if the lines (or the offset) changed
        since they were last shown. True if they were redrawn."""
        a, s = self._adv, self._subs
        key = (id(s["cues"]), len(s["cues"]), s.get("fine_token"), s["offset_ms"], self._vid["path"])
        if key == a["key"]:
            return False
        a["key"] = key
        if a.get("lines") is not s["cues"]:     # other subtitles (or a drift correction): nothing chosen
            a["lines"], a["sel"] = s["cues"], None
        elif a["sel"] is not None and a["sel"] >= len(s["cues"]):
            a["sel"] = len(s["cues"]) - 1 if s["cues"] else None
        tree = self._aw["tree"]
        off = s["offset_ms"] / 1000
        if len(tree.get_children()) != len(s["cues"]):
            tree.delete(*tree.get_children())
            for n, cue in enumerate(s["cues"]):
                values, tags = self._adv_row(n, cue, off)
                tree.insert("", "end", iid=str(n), values=values, tags=tags)
        else:
            self._adv_fill_rows(range(len(s["cues"])))
        if a["sel"] is not None and tree.exists(str(a["sel"])):
            if tree.selection() != (str(a["sel"]),):
                tree.selection_set(str(a["sel"]))
        elif tree.selection():
            tree.selection_remove(*tree.selection())
        fast = sum(1 for c in s["cues"] if tl.cps(c) > tl.CPS_LIMIT)
        self._aw["count"].configure(text=(f"{len(s['cues']):,} lines" + (f",  {fast:,} over {tl.CPS_LIMIT} cps"
                                                                         if fast else "")) if s["cues"] else "")
        self._adv_show_chosen()
        self._aw["timeline"].redraw()
        self.timeline_zoomed()
        return True

    def _adv_show_chosen(self):
        a, w, s = self._adv, self._aw, self._subs
        i = a["sel"]
        for key in ("in", "out"):
            if self.focus_get() is not w[key]._entry or i is None:
                w[key].delete(0, "end")
        if i is None or i >= len(s["cues"]):
            w["head"].configure(text="No line chosen" if s["cues"] else "")
            w["cps"].configure(text="")
            w["dur"].configure(text="")
            w["words"].configure(text="Click a line on the timeline or in the list." if s["cues"] else
                                 "Open a film and its subtitles first (File > Open Video, File > Open Subtitles).")
            return
        cue, off = s["cues"][i], s["offset_ms"] / 1000
        rate = tl.cps(cue)
        several = len(w["tree"].selection())
        w["head"].configure(text=f"LINE {i + 1:,} OF {len(s['cues']):,}"
                                 + (f"   ·   {several:,} CHOSEN" if several > 1 else ""))
        w["cps"].configure(text=f"{rate:.1f} cps", text_color=AMBER if rate > tl.CPS_LIMIT else GREEN)
        for key, t in (("in", cue["start"] + off), ("out", cue["end"] + off)):
            if self.focus_get() is not w[key]._entry:
                w[key].insert(0, srt_stamp(t))
        w["dur"].configure(text=f"{cue['end'] - cue['start']:.3f} s")
        w["words"].configure(text=cue["words"])

    def _refresh_adv(self):
        """Buttons on or off, the sound read for a new film, and the lines shown."""
        if not hasattr(self, "_aw"):
            return
        s, w = self._subs, self._aw
        has_subs = bool(s["cues"])
        for btn in w["buttons"] + [w["split"], w["merge"], w["delete"]]:
            btn.configure(state="normal" if has_subs else "disabled")
        w["undo"].configure(state="normal" if s.get("fine_undo") else "disabled")
        w["redo"].configure(state="normal" if s.get("fine_redo") else "disabled")
        w["save"].configure(state="normal" if has_subs else "disabled")
        w["film"].configure(state="normal" if has_subs and self._vid["path"] and self._film_job is None
                            and self._ffmpeg_path else "disabled")
        if self._adv_shown:
            self._adv_load_sound()
            self._adv_sync()

    def _adv_follow(self):
        """The preview moved (or plays): the timeline's playhead follows, and the view with it."""
        if self._adv_sync():
            self._adv["last_play"] = self._frame_time
            return
        a, timeline = self._adv, self._aw["timeline"]
        if self._play is not None:
            timeline.follow(self._frame_time)
        elif a["last_play"] != self._frame_time and timeline.view <= self._frame_time \
                <= timeline.view + timeline.span():
            timeline.redraw()      # the line at the playhead is outlined
        elif a["last_play"] != self._frame_time:
            timeline.show(self._frame_time, centre=True)
        else:
            timeline.move_playhead()
        a["last_play"] = self._frame_time

    # the film's sound, for the waveform and the speech

    def _adv_load_sound(self):
        """The waveform and the speech for the film open now: from the cache, or read with
        FFmpeg in the background (once a film; about 5 to 20 s, then speech another 20 s)."""
        a, film = self._adv, self._vid["path"]
        if not film or a["film"] == film:
            return
        if a["job"] is not None:
            if a["job"]["film"] == film:
                return
            self._adv_stop_sound()
        a.update(film=film, peaks=None, speech=[], speech_film=None)
        if not self._vid["audio"]:
            a["message"] = "This film has no sound."
            return
        if not self._ffmpeg_path:
            a["message"] = "FFmpeg wasn't found, so the sound can't be shown."
            return
        peaks = tl.load_cached(film, 0, "peaks")
        rhythm = None
        d = self._drift
        if d["speech_film"] == film and d["speech"] is not None:
            rhythm = td.np.diff(d["speech"].prefix)      # Measure Drift has heard it already
        if rhythm is None:
            rhythm = tl.load_cached(film, 0, "speech")
        if peaks is not None:
            self._adv_take_sound(film, peaks, None)
        if rhythm is not None:
            self._adv_take_sound(film, None, rhythm)
            if d["speech_film"] != film and d["job"] is None:   # kept from before: Measure Drift can use it
                d["speech"], d["speech_film"] = td.Speech(rhythm.astype(td.np.float64)), film
        if peaks is not None and rhythm is not None:
            return
        job = {"film": film, "proc": None, "stop": False}
        a["job"] = job
        a["message"] = "Reading the film's sound..."
        self._aw["wave_note"].configure(text="Reading the film's sound...")
        started = time.monotonic()

        def keep(proc):
            job["proc"] = proc
            full_speed(proc)
            if job["stop"]:
                proc.kill()

        def worker():
            got_peaks = got_rhythm = None
            try:
                pan = None   # surround sound: mostly the centre channel, where the talking is
                if self._ffprobe_path:
                    _count, names = tw.probe_channels(self._ffmpeg_path, self._ffprobe_path, film, 0,
                                                      SUBPROCESS_WINDOW_KWARGS)
                    pan = tw.build_downmix("dialogue", names)
                if peaks is None and not job["stop"]:
                    got_peaks = tl.waveform(self._ffmpeg_path, film, 0, pan, keep, SUBPROCESS_WINDOW_KWARGS)
                    tl.keep_cached(film, 0, "peaks", got_peaks)
                    self._run_on_main(lambda: self._adv_take_sound(film, got_peaks, None,
                                                                   "Reading the speech..."))
                if rhythm is None and not job["stop"]:
                    errors = []
                    got_rhythm = td.speech_rhythm(self._ffmpeg_path, film, 0, keep, pan, SUBPROCESS_WINDOW_KWARGS,
                                                  errors.append)
                    tl.keep_cached(film, 0, "speech", got_rhythm)
                    if got_rhythm is not None and not job["stop"]:
                        ts.remember(film, ts.check(self._ffprobe_path, film, "".join(errors),
                                                   run_kwargs=SUBPROCESS_WINDOW_KWARGS))
            except (OSError, subprocess.SubprocessError, ValueError) as exc:
                print(f"timeline sound: {exc}", file=sys.stderr)

            def finish():
                if a["job"] is job:
                    a["job"] = None
                if job["stop"]:
                    return
                self._adv_take_sound(film, None, got_rhythm, "")
                if got_rhythm is not None and self._drift["speech_film"] != film and self._drift["job"] is None:
                    # Measure Drift can use it too, without listening again
                    self._drift["speech"], self._drift["speech_film"] = td.Speech(got_rhythm), film
                self._dev("timeline sound read", seconds=time.monotonic() - started,
                          waveform=got_peaks is not None or peaks is not None,
                          speech=got_rhythm is not None or rhythm is not None)
            self._run_on_main(finish)
        threading.Thread(target=worker, daemon=True).start()

    def _adv_take_sound(self, film, peaks, rhythm, note=None):
        a = self._adv
        if a["film"] != film:
            return
        if peaks is not None:
            a["peaks"] = peaks
            a["peak_top"] = float(td.np.percentile(peaks, 99.5)) or 1.0
            a["message"] = ""
        elif a["peaks"] is None and note == "":
            a["message"] = "The film's sound couldn't be read."
        if rhythm is not None:
            a["speech"], a["speech_film"] = tl.speech_spans(rhythm), film
        if note is not None:
            self._aw["wave_note"].configure(text=note)
        self._aw["timeline"].redraw()

    def _adv_stop_sound(self):
        job = self._adv["job"]
        if job is None:
            return
        job["stop"] = True
        if job["proc"] is not None:
            try:
                job["proc"].kill()
            except Exception:
                pass
        self._adv["job"] = None

    # ---- the Subtitle Editor (Adrian, 5 Nov 2026) ----
    # A fourth workspace on the shared film preview: every line in a list under the picture,
    # the chosen line's words and times beside it. It edits the open subtitles, the same lines
    # the timing workspaces use, so its changes share their Undo, the preview and Save SRT.
    # Clicking a line takes the film there; playing or scrubbing the film chooses the line at
    # the playhead. Each line is checked as it changes (the Check column).

    _ED_COLUMNS = (("n", "#", 56, False, "e"), ("in", "Start", 106, False, "center"),
                   ("out", "End", 106, False, "center"), ("dur", "Dur", 50, False, "e"),
                   ("cps", "CPS", 46, False, "e"), ("words", "Words", 300, True, "w"),
                   ("problem", "Check", 180, False, "w"))
    _ED_MIN_DUR = 5 / 6     # shorter than this is hard to read in time (Netflix's 5/6 s)
    _ED_MAX_DUR = 7.0       # longer than this stays up too long
    _ED_ROW_MAX = 42        # characters in one row
    _ED_ROWS_MAX = 2        # rows in one line
    _ED_NEW_LENGTH = 2.0    # a new line's length (s)
    _ED_CHECKS = (f"The checks (the Check column):\n"
                  f"broken: no letters or numbers, or a tag left half-written (e.g. <font color=\")\n"
                  f"overlaps: starts before the line before it ends\n"
                  f"too fast: over {tl.CPS_LIMIT} characters a second\n"
                  f"too short: under {5 / 6:.2f} s;  too long: over {7.0:.0f} s\n"
                  f"rows: more than {2} rows, or a row over {42} characters")

    @staticmethod
    def _ed_broken(cue):
        """A bogus line, usually from a transcription or conversion error: no letters or
        numbers in it, or a tag left half-written, such as  <font color="  (Adrian, 5 Nov 2026)."""
        words = cue["words"]
        return not re.search(r"[\w♪♫?!]", words) or bool(re.search(r"<\s*/?\s*(font|i|b|u)\b|\{\\", words, re.I))

    def _ed_problems(self, cues, i):
        cue = cues[i]
        found = []
        if self._ed_broken(cue):
            found.append("broken")
        if i > 0 and cue["start"] < cues[i - 1]["end"] - 0.0005:
            found.append("overlaps")
        dur = cue["end"] - cue["start"]
        if tl.cps(cue) > tl.CPS_LIMIT:
            found.append("too fast")
        if dur < self._ED_MIN_DUR:
            found.append("too short")
        elif dur > self._ED_MAX_DUR:
            found.append("too long")
        rows = cue["words"].split("\n")
        if len(rows) > self._ED_ROWS_MAX:
            found.append(f"{len(rows)} rows")
        if any(len(r) > self._ED_ROW_MAX for r in rows):
            found.append(f"row over {self._ED_ROW_MAX}")
        return found

    def _build_ed_list(self, parent):
        """Every line, under the picture. Packed only in the Subtitle Editor."""
        e = self._ew = {}
        small = ctk.CTkFont(size=12)
        card, body = jj.card(parent, None, side="bottom", fill="x", pady=(10, 0))
        top = ctk.CTkFrame(body, fg_color="transparent")
        top.pack(fill="x", pady=(0, 6))
        ctk.CTkLabel(top, text="Lines", font=ctk.CTkFont(size=14, weight="bold"), anchor="w").pack(side="left")
        e["count"] = ctk.CTkLabel(top, text="", text_color=MUTED, font=small)
        e["count"].pack(side="left", padx=(12, 0))
        CTkToolTip(e["count"], self._ED_CHECKS)
        self._ed_only_problems = tk.BooleanVar(value=False)
        box = ctk.CTkCheckBox(top, text="Problems only", variable=self._ed_only_problems, checkbox_width=18,
                              checkbox_height=18, font=small, command=lambda: self._ed_sync(force=True))
        box.pack(side="left", padx=(16, 0))
        CTkToolTip(box, "Show only the lines with a problem\n\n" + self._ED_CHECKS)
        e["buttons"] = []
        # Sentence Case (Adrian, 8 Nov 2026: lines in capitals are hard to read). Blue when
        # most of the lines are in capitals, so it's seen.
        e["case"] = ctk.CTkButton(top, text="Aa  Sentence Case...", width=150, height=26, font=small,
                                  command=self._ed_sentence_case)
        e["case"].pack(side="left", padx=(16, 0))
        CTkToolTip(e["case"], "Lines in CAPITALS are hard to read. This puts every line in small letters,\n"
                              "with a capital where one belongs: each sentence's first word, I, names,\n"
                              "and words like London, Monday or TV. You choose the names first.\n"
                              "Undo (Ctrl+Z) puts every line back.")
        e["buttons"].append(e["case"])
        e["spell"] = ctk.CTkButton(top, text="abc  Spell Check...", width=140, height=26, font=small,
                                   command=self._ed_spell_check)
        e["spell"].pack(side="left", padx=(8, 0))
        CTkToolTip(e["spell"], "List every word that may be spelt wrong, with its line and start time (F7).\n"
                               "Double-click one to go to its line; change it, ignore it, or add it\n"
                               "to the dictionary (names). The timing is never touched.")
        e["buttons"].append(e["spell"])
        e["film_buttons"] = []      # greyed until a film is open (Adrian, 5 Nov 2026)
        e["broken"] = ctk.CTkButton(top, text="Delete Broken Lines", width=150, height=26, font=small,
                                    fg_color=jj.ABORT, hover_color=jj.ABORT_HOVER, command=self._ed_delete_broken)
        e["broken"].pack(side="right")
        CTkToolTip(e["broken"], "Delete every line marked \"broken\": no words, only a half-written tag\n"
                                "(e.g.  <font color=\"  left by a transcription). Undo (Ctrl+Z) brings them back.")
        problem_buttons = []
        for text, step, tip in (("Next Problem  ▶", 1, "Choose the next line with a problem"),
                                ("◀  Previous Problem", -1, "Choose the line with a problem before this one")):
            btn = ctk.CTkButton(top, text=text, width=130, height=26, font=small,
                                command=lambda s=step: self._ed_next_problem(s))
            btn.pack(side="right", padx=(0, 6))
            CTkToolTip(btn, tip)
            e["buttons"].append(btn)
            problem_buttons.append(btn)

        # Shorter names when the row is too narrow, or Previous Problem is squeezed out (29 Nov 2026).
        def fit_top(event):
            width = event.width / e["case"]._get_widget_scaling()
            level = 2 if width < 940 else 1 if width < 1150 else 0
            if level == e.get("top_level", 0):
                return
            e["top_level"] = level
            for btn, names, widths in (
                    (e["case"], ("Aa  Sentence Case...", "Aa  Case...", "Aa..."), (150, 90, 46)),
                    (e["spell"], ("abc  Spell Check...", "abc  Spell...", "abc..."), (140, 90, 56)),
                    (e["broken"], ("Delete Broken Lines", "Delete Broken", "✕ Broken"), (150, 110, 80)),
                    (problem_buttons[0], ("Next Problem  ▶", "Next  ▶", "▶"), (130, 72, 34)),
                    (problem_buttons[1], ("◀  Previous Problem", "◀  Prev", "◀"), (130, 72, 34))):
                btn.configure(text=names[level], width=widths[level])
        top.bind("<Configure>", fit_top, add="+")

        find = ctk.CTkFrame(body, fg_color="transparent")
        find.pack(fill="x", pady=(0, 6))
        ctk.CTkLabel(find, text="Find", font=small, text_color=MUTED).pack(side="left", padx=(0, 6))
        e["find"] = ctk.CTkEntry(find, width=160, font=small, placeholder_text="words to find")
        e["find"].pack(side="left")
        e["find"].bind("<Return>", lambda _e: (self._ed_find(), "break")[1])
        e["find"].bind("<KP_Enter>", lambda _e: (self._ed_find(), "break")[1])
        CTkToolTip(e["find"], "Type words and press Enter to find the next line with them  (Ctrl+F)")
        ctk.CTkLabel(find, text="Replace with", font=small, text_color=MUTED).pack(side="left", padx=(12, 6))
        e["replace"] = ctk.CTkEntry(find, width=160, font=small)
        e["replace"].pack(side="left")
        self._ed_case = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(find, text="Match case", variable=self._ed_case, checkbox_width=18, checkbox_height=18,
                        font=small).pack(side="left", padx=(12, 0))
        for text, command, tip in (("Find Next", self._ed_find, "The next line with these words  (Enter)"),
                                   ("Replace", self._ed_replace, "Replace them in the chosen line, then find the next"),
                                   ("Replace All", self._ed_replace_all, "Replace them in every line, in one go "
                                                                         "(Undo puts them all back)")):
            btn = ctk.CTkButton(find, text=text, width=88, height=26, font=small, command=command)
            btn.pack(side="left", padx=(6, 0))
            CTkToolTip(btn, tip)
            e["buttons"].append(btn)
        # On the Find row: on the row above it squeezed Previous / Next Problem out (29 Nov 2026).
        e["music"] = ctk.CTkButton(find, text="♪  Fix Music Marks", width=130, height=26, font=small,
                                   command=self._ed_fix_music)
        e["music"].pack(side="left", padx=(14, 0))
        CTkToolTip(e["music"], "Subtitles taken from a disc's pictures often show  J'  or  J\"  where a ♪\n"
                               "belongs. This puts the ♪ back in every line. Undo (Ctrl+Z) reverses it.")
        e["buttons"].append(e["music"])

        def fit_find(event):
            narrow = event.width / e["music"]._get_widget_scaling() < 1000
            if narrow != e.get("narrow", False):
                e["narrow"] = narrow
                for box in (e["find"], e["replace"]):
                    box.configure(width=105 if narrow else 160)
                e["music"].configure(text="♪  Marks" if narrow else "♪  Fix Music Marks", width=72 if narrow else 130)
                e["music"].pack_configure(padx=(8 if narrow else 14, 0))
        find.bind("<Configure>", fit_find, add="+")

        table = ctk.CTkFrame(body, fg_color=INSET, corner_radius=8, border_width=1, border_color=BORDER)
        table.pack(fill="both", expand=True)
        tree = ttk.Treeview(table, columns=[c[0] for c in self._ED_COLUMNS], show="headings",
                            style="Review.Treeview", selectmode="extended", height=8)
        for col, text, width, stretch, anchor in self._ED_COLUMNS:
            tree.heading(col, text=text, anchor=anchor)
            tree.column(col, width=width, minwidth=width if not stretch else 120, stretch=stretch, anchor=anchor)
        tree.tag_configure("problem", foreground=AMBER)
        tree.tag_configure("broken", foreground=RED)
        tree.tag_configure("odd", background="#121a31")
        scroll = ctk.CTkScrollbar(table, command=tree.yview)
        # The list scrolled while a line is being typed in: what's typed is kept, and the box closes.
        tree.configure(yscrollcommand=lambda a, b: (scroll.set(a, b), self._ed_cell_moved()))
        scroll.pack(side="right", fill="y", padx=(0, 2), pady=2)
        tree.pack(side="left", fill="both", expand=True, padx=(2, 0), pady=2)
        tree.bind("<<TreeviewSelect>>", lambda _e: self._ed_tree_chosen())
        tree.bind("<Delete>", lambda _e: (self._ed_delete(), "break")[1])
        tree.bind("<Double-Button-1>", self._ed_cell_click)
        tree.bind("<Return>", lambda _e: (self._ed_cell_open(self._ed_line()), "break")[1])
        tree.bind("<KP_Enter>", lambda _e: (self._ed_cell_open(self._ed_line()), "break")[1])
        tree.bind("<F2>", lambda _e: (self._ed_cell_open(self._ed_line()), "break")[1])
        tree.bind("<Control-Return>", lambda _e: (self._ed_play_line(), "break")[1])
        tree.bind("<Configure>", lambda _e: self._ed_cell_moved(), add="+")
        CTkToolTip(tree, "Click a line to see it in the film.\n"
                         "Double-click its words (or press Enter) to type them;  double-click Start or End to type a time.\n"
                         "While typing: Enter keeps them and opens the next line, Shift+Enter a second row, Esc puts them back.\n"
                         "Ctrl+click to choose several lines, Shift+click for a run of them; Delete deletes them.\n"
                         "Insert adds a new line above the chosen one, for a caption that's missing.")
        e["tree"] = tree
        e["empty"] = ctk.CTkLabel(table, text="Open subtitles to edit them:  File > Open Subtitles  (Ctrl+L).",
                                  text_color=MUTED, fg_color=INSET, font=ctk.CTkFont(size=13))
        return card

    def _build_ed_side(self, parent):
        e = self._ew
        small = ctk.CTkFont(size=11)
        # Save first, at the bottom, so it always gets its room.
        _card, body = jj.card(parent, "Save", side="bottom", fill="x", pady=(10, 0))
        e["saved"] = ctk.CTkLabel(body, text="", anchor="w", justify="left", wraplength=450, text_color=MUTED,
                                  font=small, height=16)
        e["saved"].pack(fill="x")
        e["result"] = ctk.CTkLabel(body, text="", anchor="w", justify="left", wraplength=450, height=18,
                                   font=ctk.CTkFont(size=13, weight="bold"))
        e["result"].pack(fill="x")
        e["save"] = jj.AccentButton(body, text=SAVE_SRT_LABELS[0], height=32, command=self._save_subtitles)
        e["save"].pack(fill="x", pady=(4, 0))
        CTkToolTip(e["save"], "Save the lines as a new SRT file  (Ctrl+Shift+S).\n"
                              "After that, Ctrl+S saves into the same file. The SRT that was opened is never changed.")
        # With a film open, the edits can go into the film too (Adrian, 5 Nov 2026).
        e["film"] = jj.AccentButton(body, text=SAVE_FILM_LABELS[0], height=32, command=self._save_film)
        e["film"].pack(fill="x", pady=(6, 0))
        CTkToolTip(e["film"], self._SAVE_FILM_TIP + "\nAny subtitle tracks the film had are left out. "
                              "Open a film first (Ctrl+O).")
        e["format"], e["format_menu"], row = self._whisper_option(
            body, "Other format:", [n for n in tc.WRITE_FORMATS if not n.startswith("SRT")], "editor_format",
            "ASS  (.ass)", "The format for Save in This Format", width=150, caption_width=96)
        row.pack_configure(pady=(8, 0))
        e["save_as"] = ctk.CTkButton(row, text="Save in This Format...", height=28, width=140,
                                     font=ctk.CTkFont(size=12), command=self._ed_save_format)
        e["save_as"].pack(side="left", padx=(8, 0), fill="x", expand=True)
        CTkToolTip(e["save_as"], "Save the lines as a new file in the format chosen (ASS, WebVTT, ...),\n"
                                 "as the Subtitle Converter would. ASS and SSA get the Converter's ASS style.")

        self._build_files_card(parent)

        _card, body = jj.card(parent, "Chosen Line", fill="both", expand=True, pady=(10, 0))
        head = ctk.CTkFrame(body, fg_color="transparent")
        head.pack(fill="x")
        e["head"] = ctk.CTkLabel(head, text="", anchor="w", text_color=LINE_HEAD,
                                 font=ctk.CTkFont(family=MONO_FONT, size=13, weight="bold"))
        e["head"].pack(side="left")
        e["cps"] = ctk.CTkLabel(head, text="", anchor="e", font=ctk.CTkFont(size=12, weight="bold"))
        e["cps"].pack(side="right")
        CTkToolTip(e["cps"], f"Characters a second. Over {tl.CPS_LIMIT} is hard to read in time:\n"
                             "make the line longer, or split it.")
        e["checks"] = ctk.CTkLabel(head, text="", anchor="w", font=small, height=18)
        e["checks"].pack(side="left", padx=(14, 0))
        CTkToolTip(e["checks"], self._ED_CHECKS)
        times = ctk.CTkFrame(body, fg_color="transparent")
        times.pack(fill="x", pady=(6, 0))
        for key, text, tip in (("in", "Start", "When the line starts. Type a time (e.g. 1:02:03,450) and press Enter."),
                               ("out", "End", "When the line ends. Type a time and press Enter.")):
            ctk.CTkLabel(times, text=text, text_color=MUTED, font=ctk.CTkFont(size=12)).pack(side="left",
                                                                                         padx=(0, 4))
            entry = ctk.CTkEntry(times, width=118, justify="center", font=ctk.CTkFont(family=MONO_FONT, size=12))
            entry.pack(side="left", padx=(0, 12))
            entry.bind("<Return>", lambda _e, k=key: self._ed_typed_time(k))
            entry.bind("<KP_Enter>", lambda _e, k=key: self._ed_typed_time(k))
            entry.bind("<Escape>", lambda _e: (self._ed_show_chosen(), self._ew["tree"].focus_set()))
            entry.bind("<FocusOut>", lambda _e: self._ed_show_chosen())
            CTkToolTip(entry, tip)
            e[key] = entry
        e["dur"] = ctk.CTkLabel(times, text="", text_color=MUTED, font=ctk.CTkFont(family=MONO_FONT, size=12))
        e["dur"].pack(side="left")

        film = ctk.CTkFrame(body, fg_color="transparent")
        film.pack(fill="x", pady=(6, 0))
        film.grid_columnconfigure((0, 1, 2), weight=1, uniform="edfilm")
        e["play"] = jj.AccentButton(film, text="▶  Play Line", height=28, width=60,
                                    font=ctk.CTkFont(size=12, weight="bold"), command=self._ed_play_line)
        e["play"].grid(row=0, column=0, sticky="ew", padx=(0, 3))
        CTkToolTip(e["play"], "Play the line in the film, with its sound, and stop at its end  (Ctrl+Enter)")
        for c, (edge, key) in enumerate((("start", "I"), ("end", "O")), 1):
            btn = ctk.CTkButton(film, text=f"{edge.title()} at Playhead  ({key})", height=28, width=60,
                                font=ctk.CTkFont(size=12), command=lambda ed=edge: self._ed_at_playhead(ed))
            btn.grid(row=0, column=c, sticky="ew", padx=3)
            CTkToolTip(btn, f"The line {edge}s where the film's playhead is  (key: {key})")
            e["film_buttons"].append(btn)
        e["film_buttons"].append(e["play"])

        # The words are typed in the list (Adrian, 5 Nov 2026), not in a box here.
        tools = ctk.CTkFrame(body, fg_color="transparent")
        tools.pack(fill="x", pady=(8, 0))
        tools.grid_columnconfigure(tuple(range(8)), weight=1, uniform="edtools")
        row, column = 0, 0      # each button takes two of the 8 columns, Undo and Redo one (to fit nine in two rows)
        for key, text, command, tip in (
                ("italic", "Italic", self._ed_italic, "The whole line in italics, or not  (Ctrl+I)"),
                ("split", "Split", self._ed_split, "Split the line in two: at the cursor (while typing its words),\n"
                                                    "else at the playhead, else in the middle  (Ctrl+B)"),
                ("merge", "Merge Next", self._ed_merge, "Join the line and the next into one  (Ctrl+M)"),
                ("delete", "Delete", self._ed_delete, "Delete the chosen line, or every line chosen  (Delete, in the list).\n"
                                                      "The other lines keep their times. Undo brings it back."),
                ("new_before", "Add Before", lambda: self._ed_new_line(before=True),
                 "Add a new line above the chosen one, in the gap before it,\n"
                 "for a caption that's missing  (Insert)"),
                ("new", "Add After", lambda: self._ed_new_line(False),
                 "Add a new line after the chosen one (in the gap after it)"),
                ("new_here", "Add at Playhead", lambda: self._ed_new_line(True),
                 "Add a line where the film's playhead is (in a gap between lines)"),
                ("undo", "Undo", self._ed_undo, "Undo the last change to the lines  (Ctrl+Z)"),
                ("redo", "Redo", lambda: self._ed_undo(redo=True), "Redo it  (Ctrl+Y)")):
            span = 1 if key in ("undo", "redo") else 2
            e[key] = ctk.CTkButton(tools, text=text, height=28, width=30 if span == 1 else 60,
                                   font=ctk.CTkFont(size=12), command=command)
            if key == "delete":
                e[key].configure(fg_color=jj.ABORT, hover_color=jj.ABORT_HOVER)
            e[key].grid(row=row, column=column, columnspan=span, sticky="ew", padx=2, pady=2)
            column += span
            if column == 8:
                row, column = row + 1, 0
            CTkToolTip(e[key], tip)
            if key == "new_here":
                e["film_buttons"].append(e[key])
            elif key not in ("undo", "redo"):
                e["buttons"].append(e[key])
        e["note"] = ctk.CTkLabel(body, text="", anchor="w", justify="left", wraplength=450, font=small)
        e["note"].pack(fill="x", pady=(6, 0))
        # One short line, so it fits a small screen; the keys are in its tooltip and the README.
        hint = ctk.CTkLabel(body, text="Double-click a line's words in the list to type them.", anchor="w",
                            text_color=MUTED, font=small, height=16)
        hint.pack(fill="x", pady=(6, 0))
        CTkToolTip(hint, "Enter: keep them, then the next line.   Shift+Enter: a second row.\n"
                         "Tab: keep them.   Esc: put them back.   Ctrl+B: split at the cursor.\n"
                         "<i>...</i> is italics.")

    # the chosen line

    def _ed_line(self):
        i = self._ed["sel"]
        return i if i is not None and 0 <= i < len(self._subs["cues"]) else None

    def _ed_note(self, text, colour=TEXT):
        self._ew["note"].configure(text=text, text_color=colour)

    def _ed_need_line(self, pick=True):
        """The chosen line. With none chosen (e.g. from the menu), the line at the film's playhead,
        or the next one, is chosen and used (Adrian, 5 Nov 2026: a menu item that only said
        "Choose a line first" looked broken). pick=False: no line is picked (Delete)."""
        i = self._ed_line()
        if i is None and pick and self._subs["cues"]:
            i = self._adv_line_at(self._frame_time, following=True)
            if i is None:
                i = len(self._subs["cues"]) - 1
            self._ed_select(i, seek=False)
        if i is None:
            self._ed_note("Choose a line first: click it in the list." if self._subs["cues"] else
                          "Open subtitles first (File > Open Subtitles).", AMBER)
        return i

    # typing in the list (Adrian, 5 Nov 2026: easier than a box beside it). A box is laid over
    # the cell; Enter keeps the words and opens the next line's, so a film can be gone through
    # line by line without the mouse. Each line typed in is one undo step.

    def _ed_cell_click(self, event):
        """Double-click: type the words (or Start, or End) of the line clicked."""
        tree = self._ew["tree"]
        row, column = tree.identify_row(event.y), tree.identify_column(event.x)
        names = [c[0] for c in self._ED_COLUMNS]
        k = int(column[1:]) - 1 if column.startswith("#") and column[1:].isdigit() else -1
        col = names[k] if 0 <= k < len(names) and names[k] in ("in", "out") else "words"
        if row:
            self.after(10, lambda: self._ed_cell_open(int(row), col))
        return "break"

    def _ed_cell_open(self, i, col="words", select_all=False):
        self._ed_cell_close(commit=True)
        s, tree = self._subs, self._ew["tree"]
        if i is None or not 0 <= i < len(s["cues"]) or not tree.exists(str(i)):
            return
        self._ed_select(i)
        tree.see(str(i))
        tree.update_idletasks()
        box = tree.bbox(str(i), col)
        if not box:
            return
        x, y, width, height = box
        cue, off = s["cues"][i], s["offset_ms"] / 1000
        look = dict(bg="#1b2748", fg="#ffffff", insertbackground="#ffffff", relief="flat", highlightthickness=2,
                    highlightbackground=BLUE, highlightcolor=BLUE, selectbackground=SELECTED_ROW)
        if col == "words":
            widget = tk.Text(tree, font=(UI_FONT, 12), wrap="word", padx=4, pady=1, undo=True, **look)
            widget.insert("1.0", cue["raw"])
            widget.bind("<Return>", lambda _e: (self._ed_cell_close(True, step=1), "break")[1])
            widget.bind("<KP_Enter>", lambda _e: (self._ed_cell_close(True, step=1), "break")[1])
            widget.bind("<Shift-Return>", lambda _e: (widget.insert("insert", "\n"), self._ed_cell_fit(), "break")[2])
            widget.bind("<KeyRelease>", lambda _e: self._ed_cell_fit())
            for keysym, fn in (("i", self._ed_italic), ("b", self._ed_split), ("m", self._ed_merge)):
                for key in (keysym, keysym.upper()):
                    widget.bind(f"<Control-{key}>", lambda _e, fn=fn: (fn(), "break")[1])
            widget.bind("<Insert>", lambda _e: (self._ed_new_line(before=True), "break")[1])
            if select_all:
                widget.tag_add("sel", "1.0", "end-1c")
            widget.mark_set("insert", "end-1c")
        else:
            widget = tk.Entry(tree, font=(MONO_FONT, 11), justify="center", **look)
            widget.insert(0, srt_stamp((cue["start"] if col == "in" else cue["end"]) + off))
            widget.select_range(0, "end")
            widget.icursor("end")
            widget.bind("<Return>", lambda _e: (self._ed_cell_close(True), "break")[1])
            widget.bind("<KP_Enter>", lambda _e: (self._ed_cell_close(True), "break")[1])
        widget.bind("<Escape>", lambda _e: (self._ed_cell_close(False), "break")[1])
        widget.bind("<Tab>", lambda _e: (self._ed_cell_close(True), "break")[1])
        widget.bind("<Control-Down>", lambda _e: (self._ed_cell_close(True, step=1), "break")[1])
        widget.bind("<Control-Up>", lambda _e: (self._ed_cell_close(True, step=-1), "break")[1])
        widget.bind("<Control-Return>", lambda _e: (self._ed_cell_close(True), self._ed_play_line(), "break")[2])
        widget.bind("<FocusOut>", lambda _e: self.after_idle(self._ed_cell_left, widget))
        self._ed["cell"] = {"widget": widget, "i": i, "col": col, "x": x, "y": y, "width": width, "height": height}
        self._ed_cell_fit()
        widget.focus_set()
        self._ed_note("Enter keeps the words and opens the next line;  Esc puts them back." if col == "words" else
                      "Type a time (e.g. 1:02:03,450) and press Enter;  Esc puts it back.", MUTED)

    def _ed_cell_fit(self):
        """The box as tall as the words in it (each row of them), but never shorter than the row."""
        c = self._ed.get("cell")
        if c is None:
            return
        widget, height = c["widget"], c["height"]
        if c["col"] == "words":
            from tkinter import font as tkfont
            if not widget.winfo_ismapped():     # its rows can only be counted once it has its width
                widget.place(x=c["x"], y=c["y"], width=c["width"], height=height)
                widget.update_idletasks()
            rows = widget.count("1.0", "end", "displaylines")
            rows = max(1, rows[0] if isinstance(rows, tuple) else rows or 1)
            height = max(height, rows * tkfont.Font(font=widget.cget("font")).metrics("linespace") + 8)
        # At the bottom of the list, it moves up over the line above rather than off the end.
        y = max(0, min(c["y"], self._ew["tree"].winfo_height() - height - 2))
        widget.place(x=c["x"], y=y, width=c["width"], height=height)

    def _ed_cell_left(self, widget):
        """The keyboard went elsewhere (another line clicked, a button): the typing is kept."""
        c = self._ed.get("cell")
        if c is not None and c["widget"] is widget and self.focus_get() is not widget:
            self._ed_cell_close(True)

    def _ed_cell_moved(self):
        """The list scrolled or changed size: the box would be over the wrong line, so it closes (kept)."""
        c = self._ed.get("cell")
        if c is None:
            return
        box = self._ew["tree"].bbox(str(c["i"]), c["col"])
        if not box or box[1] != c["y"] or box[2] != c["width"]:
            self._ed_cell_close(True)

    def _ed_cell_close(self, commit=True, step=None):
        """The box closes: with commit, what's typed goes in the line. With step, the next
        (or previous) line shown in the list opens for typing."""
        c = self._ed.get("cell")
        if c is None:
            return True
        self._ed["cell"] = None
        widget, i, col = c["widget"], c["i"], c["col"]
        value = widget.get("1.0", "end-1c") if col == "words" else widget.get()
        try:
            widget.destroy()
        except tk.TclError:
            pass
        ok = True
        if commit and 0 <= i < len(self._subs["cues"]):
            ok = self._ed_cell_apply(i, col, value)
        if ok and not commit or ok and self._ew["note"].cget("text").startswith(("Enter keeps", "Type a time")):
            self._ed_note("")
        tree = self._ew["tree"]
        tree.focus_set()
        if step is not None and ok:
            shown = [int(n) for n in tree.get_children()]
            if i in shown:
                pos = shown.index(i) + step
                if 0 <= pos < len(shown):
                    self.after(1, lambda: self._ed_cell_open(shown[pos], col))
        return ok

    def _ed_cell_apply(self, i, col, value):
        """What was typed in the list, into line i. False if it can't be (nothing changes then)."""
        s = self._subs
        cue = s["cues"][i]
        if col == "words":
            raw = self._ed_clean(value)
            if raw == cue["raw"]:
                return True
            if not tl.words_of(raw):
                self._ed_note(f"Line {i + 1:,} can't be empty, so its words were put back. "
                              "To get rid of the line, press Delete.", AMBER)
                return False
            self._adv_edit("edit words", i, lambda: self._ed_set_raw(cue, raw))
            s["text_edits"] = s.get("text_edits", 0) + 1
            return True
        t = self._parse_timecode(value.strip().replace(",", "."))
        if t is None:
            self._ed_note("Type a time such as 1:02:03,450 or 83.5, then press Enter.", AMBER)
            return False
        t -= s["offset_ms"] / 1000
        old = cue["start"] if col == "in" else cue["end"]
        if abs(t - old) < 0.0005:
            return True
        if col == "in":
            got = self._adv_edit("typed start", i, lambda: tl.set_start(s["cues"], i, t, self._adv_floor()))
        else:
            got = self._adv_edit("typed end", i, lambda: tl.set_end(s["cues"], i, t, False))
        if abs(got - t) > 0.0015:
            self._ed_note("Set as near that time as the lines either side (and its length) allow.", AMBER)
        return True

    def _ed_focus_find(self):
        if self._workspace != self._EDITOR:
            self._set_workspace(self._EDITOR)
        entry = self._ew["find"]
        entry.focus_set()
        entry.select_range(0, "end")

    def _ed_select(self, i, seek=True):
        """Line i chosen: in the list and in the Chosen Line card; with seek, the film goes to
        its start (unless it's on the line already)."""
        s = self._subs
        if i is None or not 0 <= i < len(s["cues"]):
            return
        if i != self._ed["sel"]:
            self._ed_end_typing()
        self._ed["sel"] = i
        tree = self._ew["tree"]
        if tree.exists(str(i)):
            if tree.selection() != (str(i),):
                tree.selection_set(str(i))
            tree.focus(str(i))
            tree.see(str(i))
        elif tree.selection():
            tree.selection_remove(*tree.selection())
        self._ed_show_chosen()
        if seek:
            cue, off = s["cues"][i], s["offset_ms"] / 1000
            if not cue["start"] + off <= self._frame_time < cue["end"] + off:
                self._go_to_time(cue["start"] + off)
            self._ed["last_t"] = self._frame_time

    def _ed_tree_chosen(self):
        tree = self._ew["tree"]
        sel = tree.selection()
        if len(sel) > 1:    # several chosen (to delete them): the one clicked last is the chosen line
            focus = tree.focus()
            i = int(focus) if focus in sel else int(sel[-1])
            if i != self._ed["sel"]:
                self._ed_end_typing()
            self._ed["sel"] = i
            self._ed_show_chosen()
        elif sel and int(sel[0]) != self._ed["sel"]:
            self._ed_select(int(sel[0]))

    def _ed_step(self, step):
        """The line before or after (among those shown in the list)."""
        s, tree = self._subs, self._ew["tree"]
        if not s["cues"]:
            return
        shown = [int(n) for n in tree.get_children()]
        if not shown:
            return
        i = self._ed["sel"]
        if i is None:
            j = self._adv_line_at(self._frame_time, following=True)
            target = j if j is not None else 0
        else:
            pos = bisect.bisect_left(shown, i)
            if pos < len(shown) and shown[pos] == i:
                pos += step
            elif step < 0:
                pos -= 1
            target = shown[pos] if 0 <= pos < len(shown) else None
        if target is not None:
            self._ed_select(target)

    def _ed_next_problem(self, step):
        s = self._subs
        cues = s["cues"]
        if not cues:
            return
        i = self._ed["sel"]
        n = len(cues)
        start = (i if i is not None else (-1 if step > 0 else n))
        for k in range(1, n + 1):
            j = start + k * step
            if not 0 <= j < n:
                break
            if self._ed_problems(cues, j):
                self._ed_select(j)
                self._ed_note("")
                return
        self._ed_note(f"No more lines with a problem {'after' if step > 0 else 'before'} this one.", MUTED)

    def _ed_show_chosen(self):
        e, w, s = self._ed, self._ew, self._subs
        i = self._ed_line()
        for key in ("in", "out"):
            if self.focus_get() is not w[key]._entry or i is None:
                w[key].delete(0, "end")
        if i is None:
            w["head"].configure(text="No line chosen" if s["cues"] else "")
            w["cps"].configure(text="")
            w["dur"].configure(text="")
            w["checks"].configure(text="", text_color=MUTED)
            self._ed_note("Click a line in the list." if s["cues"] else
                          "Open subtitles first (Ctrl+L), and the film to see and hear the lines (Ctrl+O).", MUTED)
            return
        cue, off = s["cues"][i], s["offset_ms"] / 1000
        rate = tl.cps(cue)
        several = len(w["tree"].selection())
        w["head"].configure(text=f"LINE {i + 1:,} OF {len(s['cues']):,}"
                                 + (f"   ·   {several:,} CHOSEN" if several > 1 else ""))
        w["cps"].configure(text=f"{rate:.1f} cps", text_color=AMBER if rate > tl.CPS_LIMIT else GREEN)
        for key, t in (("in", cue["start"] + off), ("out", cue["end"] + off)):
            if self.focus_get() is not w[key]._entry:
                w[key].insert(0, srt_stamp(t))
        w["dur"].configure(text=f"{cue['end'] - cue['start']:.3f} s")
        if w["note"].cget("text").startswith(("Click a line", "Open subtitles first")):
            self._ed_note("")   # the hint for when no line was chosen
        found = self._ed_problems(s["cues"], i)
        w["checks"].configure(text=",  ".join(found) if found else "no problems",
                              text_color=(RED if "broken" in found else AMBER) if found else GREEN)

    # the edits (each through _adv_edit, so they share Advanced Timing's Undo and are logged)

    @staticmethod
    def _ed_clean(text):
        """The words as they go in the file: rows trimmed, empty rows out, no "-->" (it would end the line)."""
        rows = [r.strip() for r in text.replace("\r", "").split("\n")]
        return "\n".join(r for r in rows if r).replace("-->", "->")

    @staticmethod
    def _ed_set_raw(cue, raw):
        cue["raw"] = raw
        cue["words"] = tl.words_of(raw)
        cue["italic"] = "<i>" in raw.lower()

    def _ed_end_typing(self):
        """Before any other change: what's being typed in the list goes in its line first."""
        self._ed_cell_close(True)

    def _ed_typed_time(self, key):
        """Start or End typed in and Enter pressed."""
        i = self._ed_need_line()
        t = self._parse_timecode(self._ew[key].get().strip().replace(",", "."))
        if i is None or t is None:
            if i is not None:
                self._ed_note("Type a time such as 1:02:03,450 or 83.5, then press Enter.", AMBER)
            return "break"
        self._ed_end_typing()
        s = self._subs
        t -= s["offset_ms"] / 1000
        if key == "in":
            got = self._adv_edit("typed start", i, lambda: tl.set_start(s["cues"], i, t, self._adv_floor()))
        else:
            got = self._adv_edit("typed end", i, lambda: tl.set_end(s["cues"], i, t, False))
        self._ed_note("" if abs(got - t) <= 0.0015 else
                      "Set as near that time as the lines either side (and its length) allow.",
                      TEXT if abs(got - t) <= 0.0015 else AMBER)
        self._ew["tree"].focus_set()
        self._ed_show_chosen()
        return "break"

    def _ed_at_playhead(self, edge):
        i = self._ed_need_line()
        if i is None:
            return
        if not self._vid["path"]:
            self._ed_note("Open the film first (Ctrl+O), to time the line by it.", AMBER)
            return
        self._ed_end_typing()
        s = self._subs
        t = self._frame_time - s["offset_ms"] / 1000
        if edge == "start":
            got = self._adv_edit("start at playhead", i, lambda: tl.set_start(s["cues"], i, t, self._adv_floor()))
        else:
            got = self._adv_edit("end at playhead", i, lambda: tl.set_end(s["cues"], i, t, False))
        self._ed_note("" if abs(got - t) <= 0.0015 else
                      f"The line {edge}s as near the playhead as its neighbours allow.",
                      TEXT if abs(got - t) <= 0.0015 else AMBER)

    def _ed_play_line(self):
        """The line in the film, with its sound, from just before it to just after it."""
        i = self._ed_need_line()
        if i is None:
            return
        if not self._vid["duration"]:
            self._ed_note("Open the film first (Ctrl+O), to play the line.", AMBER)
            return
        cue, off = self._subs["cues"][i], self._subs["offset_ms"] / 1000
        self._stop_playback(grab=False)
        self._ed["stop_at"] = cue["end"] + off + 0.2
        start = max(0.0, cue["start"] + off - 0.3)
        self._time_slider.set(start)
        self._show_time(start)
        self._frame_time = start
        self._start_playback(start)

    def _ed_split(self):
        """The line in two: at the cursor (while its words are being typed in the list), else at
        the playhead (if it's on the line), else in the middle."""
        c = self._ed.get("cell")
        if c is not None and c["col"] == "words":   # Ctrl+B while typing: split where the cursor is
            text = c["widget"].get("1.0", "end-1c")
            k = len(c["widget"].get("1.0", "insert"))
            i = c["i"]
            self._ed_cell_close(False)    # the halves below are what was typed
        else:
            self._ed_cell_close(True)
            text = None
            i = self._ed_need_line()
        if i is None:
            return
        s = self._subs
        cue, off = s["cues"][i], s["offset_ms"] / 1000
        playhead = self._frame_time - off
        on_line = cue["start"] + tl.MIN_LENGTH <= playhead <= cue["end"] - tl.MIN_LENGTH and self._vid["path"]
        halves = None
        if text is not None:
            first, second = self._ed_clean(text[:k]), self._ed_clean(text[k:])
            if tl.words_of(first) and tl.words_of(second):
                # Tags round the whole line (italics, a font) go round both halves.
                head, _inner, tail = tl._WRAP.match(self._ed_clean(text)).groups()
                if head and tail:
                    if not second.startswith(head):
                        second = head + second
                    if not first.endswith(tail):
                        first = first + tail
                halves = (first, second)
        self._ed_end_typing()
        if halves is None:
            at = playhead if on_line else (cue["start"] + cue["end"]) / 2
            ok = self._adv_edit("split", i, lambda: tl.split(s["cues"], i, at))
        else:
            first, second = halves
            if on_line:
                at = playhead
            else:   # the time shared out as the words are
                a, b = len(tl.words_of(first)), len(tl.words_of(second))
                at = cue["start"] + (cue["end"] - cue["start"]) * a / (a + b)
            at = round(min(max(at, cue["start"] + tl.MIN_LENGTH), cue["end"] - tl.MIN_LENGTH), 3)
            ok = cue["end"] - cue["start"] >= 2 * tl.MIN_LENGTH

            def cut():
                one = dict(cue, end=at)
                two = dict(cue, start=at)
                if "src" in cue:
                    two["src"] = cue["src"] + (at - cue["start"])
                self._ed_set_raw(one, first)
                self._ed_set_raw(two, second)
                s["cues"][i:i + 1] = [one, two]
            if ok:
                self._adv_edit("split at cursor", i, cut)
        if ok:
            s["text_edits"] = s.get("text_edits", 0) + 1
            self._ed_select(i, seek=False)
            self._ed_note(f"Line {i + 1} split in two (lines {i + 1} and {i + 2}).")
        else:
            self._ed_note("It can't be split there: each part needs a word and a tenth of a second.", AMBER)

    def _ed_merge(self):
        i = self._ed_need_line()
        s = self._subs
        if i is None:
            return
        if i + 1 >= len(s["cues"]):
            self._ed_note("There's no line after this one to join it to.", AMBER)
            return
        self._ed_end_typing()
        self._adv_edit("merge", i, lambda: tl.merge(s["cues"], i))
        s["text_edits"] = s.get("text_edits", 0) + 1
        self._ed_select(i, seek=False)
        self._ed_note(f"Lines {i + 1} and {i + 2} joined as line {i + 1}.")

    def _ed_delete_rows(self, rows, what):
        """Delete these lines (indexes); the other lines keep their times. Undo brings them back."""
        s = self._subs
        if len(rows) >= len(s["cues"]):
            self._ed_note("That's every line: at least one has to stay.", AMBER)
            return False
        gone = set(rows)
        self._ed_end_typing()

        def cut():
            s["cues"][:] = [c for n, c in enumerate(s["cues"]) if n not in gone]   # the same list, as Undo keeps it
        self._adv_edit(what, rows[0], cut)
        s["text_edits"] = s.get("text_edits", 0) + 1
        self._ed["sel"] = None
        self._ed_sync(force=True)
        self._ed_select(min(rows[0], len(s["cues"]) - 1), seek=False)
        return True

    def _ed_delete(self):
        s, tree = self._subs, self._ew["tree"]
        if not s["cues"]:
            return
        rows = sorted(int(n) for n in tree.selection())
        if not rows:
            i = self._ed_need_line(pick=False)     # never a line that wasn't chosen
            if i is None:
                return
            rows = [i]
        count = f"{len(rows)} line{'s' if len(rows) != 1 else ''}"
        which = ", ".join(str(n + 1) for n in rows[:12]) + (", ..." if len(rows) > 12 else "")
        if self._ed_delete_rows(rows, f"delete {count} ({which})"):
            self._ed_note(f"{count[0].upper()}{count[1:]} deleted ({which}). The other lines kept their times. "
                          f"Undo (Ctrl+Z) brings {'them' if len(rows) != 1 else 'it'} back.")

    def _ed_delete_broken(self):
        """Every bogus line at once (Adrian, 5 Nov 2026), e.g. a line that's only  <font color="  ."""
        cues = self._subs["cues"]
        rows = [n for n, c in enumerate(cues) if self._ed_broken(c)]
        if not rows:
            self._ed_note("No broken lines.", MUTED)
            return
        which = ", ".join(str(n + 1) for n in rows[:12]) + (", ..." if len(rows) > 12 else "")
        count = f"{len(rows)} broken line{'s' if len(rows) != 1 else ''}"
        if self._ed_delete_rows(rows, f"delete {count} ({which})"):
            self._ed_note(f"Deleted {count} ({which}). Undo (Ctrl+Z) brings "
                          f"{'them' if len(rows) != 1 else 'it'} back.")

    def _ed_new_line(self, at_playhead=False, before=False):
        """A new line, "New line", in the gap after the chosen line, in the gap before it (the
        Insert key, for a caption that's missing: Adrian, 10 Nov 2026) or at the playhead;
        its words are chosen in the box, so typing replaces them."""
        s = self._subs
        cues, off = s["cues"], s["offset_ms"] / 1000
        if not cues:
            self._ed_note("Open subtitles first (File > Open Subtitles).", AMBER)
            return
        self._ed_end_typing()    # first, as a time being typed changes the room there is
        limit = None
        if before:
            i = self._ed_need_line()
            if i is None:
                return
            # It ends just before the chosen line, as Add After starts just after it.
            at, limit = i, cues[i]["start"] - 0.1
            floor = cues[i - 1]["end"] + 0.05 if i else self._adv_floor()
            start = max(limit - self._ED_NEW_LENGTH, floor)
        elif at_playhead:
            if not self._vid["path"]:
                self._ed_note("Open the film first (Ctrl+O), to add a line at the playhead.", AMBER)
                return
            j = self._adv_line_at(self._frame_time)
            if j is not None:
                self._ed_note(f"The playhead is on line {j + 1:,}: move it into a gap first, "
                              "or use New Line After.", AMBER)
                return
            start = self._frame_time - off
            at = bisect.bisect_right(s["starts"], start)
        else:
            i = self._ed_need_line()
            if i is None:
                return
            start, at = cues[i]["end"] + 0.1, i + 1
        if limit is None:
            limit = cues[at]["start"] - 0.05 if at < len(cues) else math.inf
        end = min(start + self._ED_NEW_LENGTH, limit)
        if end - start < 0.5:
            self._ed_note("There's no room for a new line there (it needs half a second). "
                          "Shorten the line before, or move the next one.", AMBER)
            return
        new = {"start": round(start, 3), "end": round(end, 3), "raw": "New line", "words": "New line",
               "italic": False}
        self._adv_edit("new line", at, lambda: cues.insert(at, new))
        s["text_edits"] = s.get("text_edits", 0) + 1
        if not self._ew["tree"].exists(str(at)):     # Problems only: the new line is shown anyway
            self._ed_only_problems.set(False)
            self._ed_sync(force=True)
        self._ed_cell_open(at, "words", select_all=True)
        self._ed_note(f"New line {at + 1:,}: type its words (they replace \"New line\"), then Enter.")

    def _ed_italic(self):
        i = self._ed_need_line()
        if i is None:
            return
        cue = self._subs["cues"][i]
        head, inner, tail = tl._WRAP.match(cue["raw"]).groups()
        if "<i>" in head.lower():
            raw = re.sub(r"<i>", "", head, flags=re.I) + inner + re.sub(r"</i>", "", tail, flags=re.I)
        else:
            raw = "<i>" + cue["raw"] + "</i>"
        self._ed_end_typing()
        self._adv_edit("italic", i, lambda: self._ed_set_raw(cue, raw))
        self._subs["text_edits"] = self._subs.get("text_edits", 0) + 1
        self._ed_show_chosen()
        self._ed_note(f"Line {i + 1:,}: italics {'on' if raw.startswith('<i>') else 'off'}.")

    def _ed_undo(self, redo=False):
        s = self._subs
        if not (s.get("fine_redo") if redo else s.get("fine_undo")):
            self._ed_note("Nothing to redo." if redo else "Nothing to undo.", MUTED)
            return
        self._ed_end_typing()
        self._adv_undo(redo)
        self._ed_sync(force=True)
        self._ed_note("Redone." if redo else "Undone.", MUTED)

    # find and replace

    def _ed_pattern(self, what):
        return re.compile(re.escape(what), 0 if self._ed_case.get() else re.I)

    def _ed_find(self):
        what = self._ew["find"].get()
        cues = self._subs["cues"]
        if not what or not cues:
            self._ed_note("Type the words to find." if cues else "Open subtitles first.", AMBER)
            return None
        pattern = self._ed_pattern(what)
        start = self._ed_line()
        start = -1 if start is None else start
        n = len(cues)
        for k in range(1, n + 1):
            j = (start + k) % n
            if pattern.search(cues[j]["raw"]):
                self._ed_end_typing()
                if self._ed_only_problems.get() and not self._ew["tree"].exists(str(j)):
                    self._ed_only_problems.set(False)
                    self._ed_sync(force=True)
                self._ed_select(j)
                total = sum(1 for c in cues if pattern.search(c["raw"]))
                self._ed_note(f"Found in line {j + 1:,}" + (f"  ({total:,} lines have it)." if total > 1 else "."))
                return j
        self._ed_note(f"\"{what}\" isn't in any line.", AMBER)
        return None

    def _ed_replace(self):
        what, by = self._ew["find"].get(), self._ew["replace"].get()
        i = self._ed_line()
        if not what:
            self._ed_note("Type the words to find, and what to replace them with.", AMBER)
            return
        pattern = self._ed_pattern(what)
        if i is not None and pattern.search(self._subs["cues"][i]["raw"]):
            cue = self._subs["cues"][i]
            raw = self._ed_clean(pattern.sub(lambda _m: by, cue["raw"], count=1))
            if not tl.words_of(raw):
                self._ed_note("That would leave the line empty: delete the line instead.", AMBER)
                return
            self._ed_end_typing()
            self._adv_edit("replace", i, lambda: self._ed_set_raw(cue, raw))
            self._subs["text_edits"] = self._subs.get("text_edits", 0) + 1
            self._ed_show_chosen()
            if pattern.search(raw):     # more in the same line
                self._ed_note(f"Replaced in line {i + 1:,}. There's more in it: Replace again.")
                return
        self._ed_find()

    def _ed_replace_all(self):
        what, by = self._ew["find"].get(), self._ew["replace"].get()
        cues = self._subs["cues"]
        if not what or not cues:
            self._ed_note("Type the words to find, and what to replace them with.", AMBER)
            return
        pattern = self._ed_pattern(what)
        changes, emptied = {}, 0
        for n, cue in enumerate(cues):
            if pattern.search(cue["raw"]):
                raw = self._ed_clean(pattern.sub(lambda _m: by, cue["raw"]))
                if tl.words_of(raw):
                    changes[n] = raw
                else:
                    emptied += 1
        if not changes:
            self._ed_note(f"\"{what}\" isn't in any line." if not emptied else
                          "Not replaced: it would leave the lines empty.", AMBER)
            return
        times = sum(len(pattern.findall(cues[n]["raw"])) for n in changes)
        self._ed_end_typing()

        def swap():
            for n, raw in changes.items():
                self._ed_set_raw(cues[n], raw)
        self._adv_edit(f"replace all ({times})", min(changes), swap)
        self._subs["text_edits"] = self._subs.get("text_edits", 0) + 1
        self._ed_show_chosen()
        self._ed_note(f"Replaced {times:,} time{'s' if times != 1 else ''} in {len(changes):,} "
                      f"line{'s' if len(changes) != 1 else ''}. Undo (Ctrl+Z) puts them all back."
                      + (f"  {emptied} line{'s were' if emptied != 1 else ' was'} left alone: "
                         "it would have been empty." if emptied else ""))

    # sentence case (Adrian, 8 Nov 2026: The Golden Voyage of Sinbad's lines were all in capitals)

    _CASE_NAMES_MAX = 150    # names offered in the window, the likely ones first

    def _ed_fix_music(self):
        """♪ for every J' and J" (Adrian, 29 Nov 2026: The Sapphires' songs)."""
        cues = self._subs["cues"]
        if not cues:
            self._ed_note("Open subtitles first.", AMBER)
            return
        self._ed_end_typing()
        changes, total = {}, 0
        for n, cue in enumerate(cues):
            raw, found = tm.fix(cue["raw"])
            if found:
                changes[n], total = raw, total + found
        if not changes:
            self._ed_note("No garbled music marks (J' or J\") found.", MUTED)
            return

        def swap():
            for n, raw in changes.items():
                self._ed_set_raw(cues[n], raw)
        self._adv_edit(f"fix music marks ({len(changes)} lines)", min(changes), swap)
        self._subs["text_edits"] = self._subs.get("text_edits", 0) + 1
        self._ed_sync(force=True)
        self._ed_note(f"Put back {total:,} ♪ in {len(changes):,} line{'s' if len(changes) != 1 else ''}. "
                      "Undo (Ctrl+Z) reverses it. Nothing is saved until you Save.")
        self._dev("fix music marks", lines_changed=len(changes), marks=total)

    def _ed_sentence_case(self):
        """Every line in sentence case, after choosing which unknown words are names."""
        cues = self._subs["cues"]
        if not cues:
            self._ed_note("Open subtitles first.", AMBER)
            return
        if getattr(self, "_case_win", None) is not None and self._case_win.winfo_exists():
            self._case_win.lift()
            return
        self._ed_end_typing()
        raws = [c["raw"] for c in cues]
        share = tcase.capitals_share(raws)
        found = tcase.names(raws)[:self._CASE_NAMES_MAX]
        win = self._case_win = ctk.CTkToplevel(self)
        win.title("Sentence Case")
        win.withdraw()
        win.configure(fg_color=BG)
        width, height = 720, min(760, max(520, int(self.winfo_height() * 0.8)))
        win.geometry(f"{width}x{height}+{self.winfo_rootx() + (self.winfo_width() - width) // 2}"
                     f"+{max(0, self.winfo_rooty() + (self.winfo_height() - height) // 2)}")
        win.minsize(600, 420)
        win.transient(self)
        _card, body = jj.card(win, "Sentence Case", fill="both", expand=True, padx=12, pady=12)
        intro = (f"{share:.0%} of the letters are capitals.  " if share >= 0.3 else
                 "These lines are mostly in small letters already: only lines in capitals need this.  ")
        ctk.CTkLabel(body, text=intro + "Every line goes into small letters, with a capital for each "
                                        "sentence's first word, for I, and for words usually written with one "
                                        "(London, Monday, Mr, TV).", anchor="w", justify="left", wraplength=660,
                     font=ctk.CTkFont(size=13)).pack(fill="x")
        ctk.CTkLabel(body, text="Names the Toolbox doesn't know can't be told from other words. Tick the ones "
                                "to keep a capital. The likely names are ticked already: check the list.",
                     anchor="w", justify="left", wraplength=660, text_color=MUTED,
                     font=ctk.CTkFont(size=12)).pack(fill="x", pady=(6, 6))
        # The buttons first, at the bottom, so they always get their room.
        bottom = ctk.CTkFrame(body, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", pady=(10, 0))
        extra_row = ctk.CTkFrame(body, fg_color="transparent")
        extra_row.pack(side="bottom", fill="x", pady=(8, 0))
        ctk.CTkLabel(extra_row, text="Other names:", font=ctk.CTkFont(size=12)).pack(side="left")
        extra = ctk.CTkEntry(extra_row, font=ctk.CTkFont(size=12), placeholder_text="e.g.  Koura, Baghdad")
        extra.pack(side="left", fill="x", expand=True, padx=(8, 0))
        CTkToolTip(extra, "More words to keep a capital, with commas between them")
        ticks = []
        if found:
            box = ctk.CTkScrollableFrame(body, fg_color=INSET, corner_radius=8, border_width=1,
                                         border_color=BORDER)
            box.pack(fill="both", expand=True)
            box.grid_columnconfigure(1, weight=1)
            for n, (word, count, example, likely) in enumerate(found):
                var = tk.BooleanVar(value=likely)
                ctk.CTkCheckBox(box, text=f"{word}  ({count})", variable=var, checkbox_width=18,
                                checkbox_height=18, font=ctk.CTkFont(size=12), width=170).grid(
                    row=n, column=0, sticky="w", padx=(8, 6), pady=2)
                ctk.CTkLabel(box, text=example[:90], anchor="w", text_color=MUTED,
                             font=ctk.CTkFont(size=11)).grid(row=n, column=1, sticky="w", pady=2)
                ticks.append((word, var))
        else:
            ctk.CTkLabel(body, text="No names to choose: every word is one the Toolbox knows.",
                         text_color=MUTED, font=ctk.CTkFont(size=12)).pack(fill="x", pady=(8, 0))

        def every(state):
            for _w, v in ticks:
                v.set(state)

        def go():
            keep = [w for w, v in ticks if v.get()] + [x.strip() for x in extra.get().split(",") if x.strip()]
            win.destroy()
            self._case_win = None
            self._ed_apply_case(keep)

        def close():
            win.destroy()
            self._case_win = None
        convert = jj.AccentButton(bottom, text="Convert Every Line", width=170, command=go)
        convert.pack(side="right")
        CTkToolTip(convert, "Put every line in sentence case. Undo (Ctrl+Z) puts them back.")
        ctk.CTkButton(bottom, text="Cancel", width=100, height=32, command=close).pack(side="right", padx=(0, 8))
        if ticks:
            for text, state in (("Tick All", True), ("Untick All", False)):
                ctk.CTkButton(bottom, text=text, width=96, height=32,
                              command=lambda s=state: every(s)).pack(side="left", padx=(0, 6))
        win.protocol("WM_DELETE_WINDOW", close)
        win.bind("<Escape>", lambda _e: close())
        win.deiconify()
        win.after(50, win.grab_set)

    def _ed_apply_case(self, keep):
        cues = self._subs["cues"]
        new = tcase.convert([c["raw"] for c in cues], keep)
        changes = {n: raw for n, (cue, raw) in enumerate(zip(cues, new)) if raw != cue["raw"]}
        if not changes:
            self._ed_note("Nothing changed: the lines are in sentence case already.", MUTED)
            return

        def swap():
            for n, raw in changes.items():
                self._ed_set_raw(cues[n], raw)
        self._adv_edit(f"sentence case ({len(changes)} lines)", min(changes), swap)
        self._subs["text_edits"] = self._subs.get("text_edits", 0) + 1
        self._ed_sync(force=True)
        self._ed_note(f"Sentence case: {len(changes):,} line{'s' if len(changes) != 1 else ''} changed, "
                      f"keeping {len(keep)} name{'s' if len(keep) != 1 else ''}. Look down the list for a name "
                      "that lost its capital (Find and Replace puts it right). Undo (Ctrl+Z) puts every line back.")
        self._dev("sentence case", lines_changed=len(changes), names=keep[:60])

    # Spell Check (Adrian, 12 Nov 2026: typos found by eye and fixed by hand). A window beside
    # the editor lists each word it doesn't know, with its line and start time. It reads only the
    # words: the timing is never touched. It stays open while lines are fixed in the editor, and
    # checks again each time it's come back to.

    _SPELL_COLUMNS = (("n", "#", 56, False, "e"), ("in", "Start", 106, False, "center"),
                      ("word", "Word", 130, False, "w"), ("guess", "Suggestion", 130, False, "w"),
                      ("line", "Line", 300, True, "w"))

    @staticmethod
    def _band_named(film):
        """A film named as a Subtitle Band copy already: [SBT+], or [Band] as they were until 12 Nov 2026."""
        name = os.path.basename(film).lower()
        return "[sbt+]" in name or "[band]" in name

    def _spell_own_path(self):
        return os.path.join(self._app_dir, tspell.WORDS_FILE)

    def _ed_spell_check(self):
        cues = self._subs["cues"]
        if not cues:
            self._ed_note("Open subtitles first.", AMBER)
            return
        if not tspell.available():
            messagebox.showerror("Spell Check", "Spell Check needs the pyspellchecker package:\n\n"
                                                "    pip install pyspellchecker", parent=self)
            return
        self._ed_end_typing()
        win = getattr(self, "_spell_win", None)
        if win is not None and win.winfo_exists():
            win.deiconify()
            win.lift()
            self._spell_refresh()
            return
        win = self._spell_win = ctk.CTkToplevel(self)
        win.title("Spell Check")
        win.withdraw()
        win.configure(fg_color=BG)
        # Wide enough for the whole line (Adrian, 12 Nov 2026: he widened it to about this).
        width = min(1024, self.winfo_width() - 40)
        height = min(640, max(480, self.winfo_height() - 80))
        # Centred over the app (Adrian, 12 Nov 2026).
        win.geometry(f"{width}x{height}+{self.winfo_rootx() + (self.winfo_width() - width) // 2}"
                     f"+{max(0, self.winfo_rooty() + (self.winfo_height() - height) // 2)}")
        win.minsize(640, 400)
        win.transient(self)
        w = self._spw = {"win": win, "items": [], "own": tspell.load_own(self._spell_own_path())}
        _card, body = jj.card(win, "Spell Check", fill="both", expand=True, padx=12, pady=12)
        w["head"] = ctk.CTkLabel(body, text="", anchor="w", justify="left", font=ctk.CTkFont(size=13))
        w["head"].pack(fill="x")
        ctk.CTkLabel(body, text="Double-click a word to go to its line and type in it. Names and old words "
                                "are often here too: Add to Dictionary, and they aren't shown again. "
                                "A typo that makes another real word (\"form\" for \"from\") can't be found.",
                     anchor="w", justify="left", wraplength=770, text_color=MUTED,
                     font=ctk.CTkFont(size=12)).pack(fill="x", pady=(4, 8))
        small = ctk.CTkFont(size=12)
        # The buttons first, at the bottom, so they always get their room.
        bottom = ctk.CTkFrame(body, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", pady=(8, 0))
        fix = ctk.CTkFrame(body, fg_color="transparent")
        fix.pack(side="bottom", fill="x", pady=(8, 0))
        w["shown"] = tk.Text(body, height=3, wrap="word", font=(UI_FONT, 13), bg=INSET, fg=TEXT, relief="flat",
                             highlightthickness=1, highlightbackground=BORDER, padx=8, pady=6, cursor="arrow")
        w["shown"].tag_configure("bad", foreground=RED, underline=True)
        w["shown"].tag_configure("muted", foreground=MUTED)
        w["shown"].pack(side="bottom", fill="x", pady=(8, 0))
        table = ctk.CTkFrame(body, fg_color=INSET, corner_radius=8, border_width=1, border_color=BORDER)
        table.pack(fill="both", expand=True)
        tree = w["tree"] = ttk.Treeview(table, columns=[c[0] for c in self._SPELL_COLUMNS], show="headings",
                                        style="Review.Treeview", selectmode="browse")
        for col, text, cw, stretch, anchor in self._SPELL_COLUMNS:
            tree.heading(col, text=text, anchor=anchor)
            tree.column(col, width=cw, minwidth=cw if not stretch else 120, stretch=stretch, anchor=anchor)
        tree.tag_configure("odd", background="#121a31")
        scroll = ctk.CTkScrollbar(table, command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y", padx=(0, 2), pady=2)
        tree.pack(side="left", fill="both", expand=True, padx=(2, 0), pady=2)
        tree.bind("<<TreeviewSelect>>", lambda _e: self._spell_chosen())
        tree.bind("<Double-Button-1>", lambda _e: (self._spell_go(), "break")[1])
        tree.bind("<Return>", lambda _e: (self._spell_go(), "break")[1])

        ctk.CTkLabel(fix, text="Change to:", font=small).pack(side="left")
        w["to"] = ctk.CTkComboBox(fix, values=[], width=200, font=small, dropdown_font=small)
        w["to"].pack(side="left", padx=(8, 8))
        w["to"].bind("<Return>", lambda _e: self._spell_replace())
        buttons = [("Change", self._spell_replace, "Change this word to the one in the box (Ctrl+Z undoes it)"),
                   ("Change All", lambda: self._spell_replace(every=True),
                    "Change this word everywhere in the film (Ctrl+Z undoes it)"),
                   ("Ignore", self._spell_ignore, "Leave this word as it is, in this film"),
                   ("Add to Dictionary", self._spell_add,
                    f"A word that's right (a name, say): never shown again, in any film.\n"
                    f"The words added are kept in {tspell.WORDS_FILE} beside the Toolbox.")]
        w["buttons"] = []
        for text, fn, tip in buttons:
            btn = ctk.CTkButton(fix, text=text, width=96 if len(text) < 12 else 140, height=30, font=small,
                                command=fn)
            btn.pack(side="left", padx=(0, 6))
            CTkToolTip(btn, tip)
            w["buttons"].append(btn)

        def close():
            win.destroy()
            self._spell_win = None
        go = jj.AccentButton(bottom, text="Go to the Line", width=150, command=self._spell_go)
        go.pack(side="right")
        CTkToolTip(go, "Choose the line in the editor and open it for typing (or double-click the word)")
        w["buttons"].append(go)
        ctk.CTkButton(bottom, text="Close", width=100, height=32, command=close).pack(side="right", padx=(0, 8))
        again = ctk.CTkButton(bottom, text="Check Again", width=110, height=32, command=self._spell_refresh)
        again.pack(side="left")
        CTkToolTip(again, "Read every line again (it also does this each time you come back to this window)")
        win.protocol("WM_DELETE_WINDOW", close)
        win.bind("<Escape>", lambda _e: close())
        # Back from the editor: the lines may have changed, so it checks again.
        # (after a moment, so a line still being typed in the editor goes in first)
        win.bind("<Activate>", lambda e: win.after(150, self._spell_refresh) if e.widget is win else None)
        self._spell_refresh()
        win.deiconify()
        win.after(100, tree.focus_set)
        self._dev("spell check", lines=len(cues), suspects=len(w["items"]))

    def _ed_spell_key(self):
        if self._workspace != self._EDITOR:
            self._set_workspace(self._EDITOR)
        self._ed_spell_check()

    def _spell_open(self):
        win = getattr(self, "_spell_win", None)
        return win is not None and win.winfo_exists()

    def _spell_refresh(self):
        """Every line read again; the list keeps its place as near as it can."""
        if not self._spell_open():
            return
        w, s = self._spw, self._subs
        cues = s["cues"]
        ignore = s.setdefault("spell_ignore", set())
        items = tspell.check([c["raw"] for c in cues], w["own"], ignore)
        tree = w["tree"]
        old = tree.selection()
        old_pos = tree.index(old[0]) if old else 0
        old_key = (w["items"][int(old[0])]["line"], w["items"][int(old[0])]["word"]) if old and \
            int(old[0]) < len(w["items"]) else None
        w["items"] = items
        tree.delete(*tree.get_children())
        off = s["offset_ms"] / 1000
        pick = None
        # Suggestions already worked out go straight in; the rest are filled in a word at a time
        # after the list shows (_spell_fill), so the list never waits for them (12 Nov 2026).
        for k, it in enumerate(items):
            word = it["word"]
            it["guesses"] = tspell.suggestions(word) if tspell.guessed(word) else None
            cue = cues[it["line"]]
            text = cue["raw"].replace("\n", "  /  ")
            tree.insert("", "end", iid=str(k), tags=("odd",) if k % 2 else (),
                        values=(f"{it['line'] + 1:,}", srt_stamp(cue["start"] + off), word,
                                self._spell_guess_text(it), text))
            if pick is None and old_key is not None and (it["line"], word) == old_key:
                pick = k
        lines = len({it["line"] for it in items})
        if items:
            w["head"].configure(text=f"{len(items):,} word{'s' if len(items) != 1 else ''} to check, in "
                                     f"{lines:,} line{'s' if lines != 1 else ''} of {len(cues):,}.",
                                text_color=AMBER)
        else:
            w["head"].configure(text=f"No spelling mistakes found in the {len(cues):,} lines.", text_color=GREEN)
        w["win"].title(f"Spell Check – {lines:,} line{'s' if lines != 1 else ''} to check" if items
                       else "Spell Check – all clear")
        if items:
            pick = pick if pick is not None else min(old_pos, len(items) - 1)
            tree.selection_set(str(pick))
            tree.see(str(pick))
        self._spell_chosen()
        if w.get("fill"):
            self.after_cancel(w["fill"])
        w["fill"] = self.after(20, self._spell_fill)

    @staticmethod
    def _spell_guess_text(it):
        return "..." if it["guesses"] is None else (it["guesses"][0] if it["guesses"] else "")

    def _spell_fill(self):
        """One more word's suggestions into the list, then on to the next, in turn with everything else."""
        if not self._spell_open():
            return
        w = self._spw
        w["fill"] = None
        todo = next((it for it in w["items"] if it["guesses"] is None), None)
        if todo is None:
            return
        self._spell_guesses(todo)
        w["fill"] = self.after(1, self._spell_fill)

    def _spell_guesses(self, it):
        """The word's suggestions, into every row with that word."""
        word = it["word"]
        guesses = tspell.suggestions(word)
        tree = self._spw["tree"]
        for k, x in enumerate(self._spw["items"]):
            if x["word"] == word and x["guesses"] is None:
                x["guesses"] = guesses
                if tree.exists(str(k)):
                    tree.set(str(k), "guess", self._spell_guess_text(x))
        return guesses

    def _spell_item(self):
        if not self._spell_open():
            return None
        sel = self._spw["tree"].selection()
        return self._spw["items"][int(sel[0])] if sel and int(sel[0]) < len(self._spw["items"]) else None

    def _spell_chosen(self):
        """The chosen word's line under the list, with the word in red; its suggestions in the box."""
        w, it = self._spw, self._spell_item()
        shown = w["shown"]
        shown.configure(state="normal")
        shown.delete("1.0", "end")
        state = "normal" if it else "disabled"
        for btn in w["buttons"]:
            btn.configure(state=state)
        if it and it["guesses"] is None:      # chosen before its turn came: worked out now
            self._spell_guesses(it)
        w["to"].configure(values=it["guesses"] if it else [])
        w["to"].set(it["guesses"][0] if it and it["guesses"] else (it["word"] if it else ""))
        if it:
            raw = self._subs["cues"][it["line"]]["raw"]
            shown.insert("end", raw[:it["start"]])
            shown.insert("end", raw[it["start"]:it["end"]], "bad")
            shown.insert("end", raw[it["end"]:])
            if not it["guesses"]:
                shown.insert("end", "\n(no suggestion: type the right word in the box)", "muted")
        shown.configure(state="disabled")

    def _spell_go(self):
        """The word's line, chosen in the editor and open for typing."""
        it = self._spell_item()
        if it is None:
            return
        if self._workspace != self._EDITOR:
            self._set_workspace(self._EDITOR)
        if self._ed_only_problems.get() and not self._ew["tree"].exists(str(it["line"])):
            self._ed_only_problems.set(False)
            self._ed_sync(force=True)
        self._ed_select(it["line"])
        self._ed_cell_open(it["line"])
        cell = self._ed.get("cell")
        if cell is not None and cell["i"] == it["line"]:
            # The cursor on the word, so it's ready to be put right.
            widget = cell["widget"]
            widget.mark_set("insert", f"1.0+{it['end']}c")
            widget.tag_add("sel", f"1.0+{it['start']}c", f"1.0+{it['end']}c")
            widget.see("insert")

    def _spell_replace(self, every=False):
        it = self._spell_item()
        if it is None:
            return
        new = self._spw["to"].get().strip()
        if not new or new == it["word"]:
            self._spw["head"].configure(text="Type or choose the word to change it to.", text_color=AMBER)
            return
        self._ed_end_typing()
        cues = self._subs["cues"]
        changes = {}
        old = it["word"]
        # Change All takes in the word with 's too (Godinia's), changing only the word in it.
        same = {old, old + "'s", old + "’s"}
        targets = [x for x in self._spw["items"] if x["word"] in same] if every else [it]
        for x in sorted(targets, key=lambda x: (x["line"], -x["start"])):
            raw = changes.get(x["line"], cues[x["line"]]["raw"])
            if raw[x["start"]:x["end"]] != x["word"]:       # the line was changed since it was read
                continue
            end = x["start"] + len(old) if x is not it and x["word"] != old else x["end"]
            changes[x["line"]] = raw[:x["start"]] + new + raw[end:]
        if not changes:
            self._spell_refresh()
            return

        def swap():
            for n, raw in changes.items():
                self._ed_set_raw(cues[n], raw)
        self._adv_edit(f"spelling: {it['word']} -> {new}" + (f" ({len(changes)} lines)" if every else ""),
                       min(changes), swap)
        self._subs["text_edits"] = self._subs.get("text_edits", 0) + 1
        self._ed_sync(force=True)
        self._ed_show_chosen()
        self._ed_note(f"\"{it['word']}\" changed to \"{new}\" in {len(changes):,} line"
                      f"{'s' if len(changes) != 1 else ''}. Undo (Ctrl+Z) puts it back.")
        self._spell_refresh()

    def _spell_ignore(self):
        it = self._spell_item()
        if it is None:
            return
        word = it["word"].lower()
        if word.endswith(("'s", "’s")):     # Muchas's: and Muchas too
            word = word[:-2]
        self._subs.setdefault("spell_ignore", set()).add(word)
        self._spell_refresh()

    def _spell_add(self):
        it = self._spell_item()
        if it is None:
            return
        word = it["word"]
        if word.lower().endswith(("'s", "’s")):     # Weatherby's: Weatherby is the word
            word = word[:-2]
        try:
            tspell.add_own(self._spell_own_path(), word)
        except OSError as exc:
            self._spw["head"].configure(text=f"Couldn't save the word: {exc}", text_color=RED)
            return
        self._spw["own"].add(word.lower())
        self._dev("spell check: added", word=word)
        self._spell_refresh()

    # saving in another format

    def _ed_save_format(self):
        s = self._subs
        self._ed_cell_close(True)     # what's being typed in the editor's list, first
        if not s["cues"]:
            return
        name = self._ew["format"].get()
        fmt, ext, _keeps = tc.WRITE_FORMATS[name]
        short = name.split("  ")[0]
        stem = os.path.splitext(os.path.basename(s["path"] or "Subtitles"))[0]
        stem = re.sub(r"(\s*\[(Sync|Drift|Fine) re-Timed\]| Timed|\s*\[Edited\])+$", "", stem, flags=re.I)
        path = filedialog.asksaveasfilename(parent=self, title=f"Save as {short}", defaultextension=ext,
                                            initialdir=os.path.dirname(s["path"]) if s["path"] else self._initial_dir(),
                                            initialfile=f"{stem} [Edited]{ext}",
                                            filetypes=[(short, "*" + ext), ("All files", "*.*")])
        if not path:
            return
        path = os.path.normpath(path)
        if s["path"] and os.path.normcase(os.path.abspath(path)) == os.path.normcase(os.path.abspath(s["path"])):
            messagebox.showerror("Save in This Format", "That's the file that was opened. Choose another name, "
                                 "so the original is kept as it was.", parent=self)
            return
        text = build_srt(s["cues"], s["offset_ms"] / 1000)
        try:
            subs = tc.pysubs2.SSAFile.from_string(text, format_="srt")
            tc.save(subs, path, fmt, ass_style=self._settings.get("convert_ass_style", "Toolbox default"),
                    fps=round(self._vid["fps"], 3) if self._vid["path"] else 23.976)
        except tc.ConvertError as exc:
            messagebox.showerror("Save in This Format", str(exc), parent=self)
            return
        s["saved_ms"] = s["offset_ms"]
        s["saved_drift"] = s.get("drift")
        s["saved_fine"] = s.get("fine_token")
        self._show_offset()
        self._show_save_result(f"Saved: {os.path.basename(path)}")
        self._dev("save other format", saved=path, format=fmt, lines_saved=len(s["cues"]),
                  saved_copy=self._devlog.keep_subtitles(path))

    # showing the lines

    def _ed_key(self):
        s = self._subs
        return (id(s["cues"]), len(s["cues"]), s.get("fine_token"), s["offset_ms"], self._ed_only_problems.get())

    def _ed_row(self, n, cue, off):
        found = self._ed_problems(self._subs["cues"], n)
        tags = (["odd"] if n % 2 else []) + (["broken"] if "broken" in found else ["problem"] if found else [])
        values = (f"{n + 1:,}", srt_stamp(cue["start"] + off), srt_stamp(cue["end"] + off),
                  f"{cue['end'] - cue['start']:.2f}", f"{tl.cps(cue):.0f}", cue["words"].replace("\n", " / "),
                  ", ".join(found))
        return values, tags, found

    def _ed_fill_row(self, n):
        s, tree = self._subs, self._ew["tree"]
        if 0 <= n < len(s["cues"]) and tree.exists(str(n)):
            values, tags, _found = self._ed_row(n, s["cues"][n], s["offset_ms"] / 1000)
            tree.item(str(n), values=values, tags=tags)

    def _ed_sync(self, force=False):
        """The list brought up to date if the lines (or the offset, or the filter) changed since
        it was last filled. True if it was."""
        e, s, w = self._ed, self._subs, self._ew
        key = self._ed_key()
        if key == e["key"] and not force:
            return False
        e["key"] = key
        if e["lines"] is not s["cues"]:     # other subtitles: nothing chosen
            self._ed_cell_close(False)    # other subtitles: what was being typed was for the old ones
            e["lines"], e["sel"] = s["cues"], None
        elif e["sel"] is not None and e["sel"] >= len(s["cues"]):
            e["sel"] = len(s["cues"]) - 1 if s["cues"] else None
        tree = w["tree"]
        tree.delete(*tree.get_children())
        only = self._ed_only_problems.get()
        off = s["offset_ms"] / 1000
        problems = broken = 0
        for n, cue in enumerate(s["cues"]):
            values, tags, found = self._ed_row(n, cue, off)
            problems += bool(found)
            broken += "broken" in found
            if not only or found:
                tree.insert("", "end", iid=str(n), values=values, tags=tags)
        i = e["sel"]
        if i is not None and tree.exists(str(i)):
            tree.selection_set(str(i))
            tree.focus(str(i))
            tree.see(str(i))
        if s["cues"]:
            w["count"].configure(text=f"{len(s['cues']):,} lines" + (
                f",  {problems:,} with a problem" + (f"  ({broken:,} broken)" if broken else "")
                if problems else ",  no problems"),
                text_color=(RED if broken else AMBER) if problems else MUTED)
            w["empty"].place_forget()
        else:
            w["count"].configure(text="")
            w["empty"].place(relx=0.5, rely=0.45, anchor="center")
        w["broken"].configure(state="normal" if broken else "disabled")
        capitals = tcase.capitals_share([c["raw"] for c in s["cues"]]) >= 0.6 if s["cues"] else False
        w["case"].configure(fg_color=jj.BLUE if capitals else jj.CARD_2,
                            hover_color=jj.BLUE_HOVER if capitals else jj.HOVER)
        self._ed_show_chosen()
        return True

    def _refresh_editor(self):
        """Buttons on or off, and the lines shown."""
        if not hasattr(self, "_ew"):
            return
        s, w = self._subs, self._ew
        state = "normal" if s["cues"] else "disabled"
        for btn in w["buttons"] + [w["save"], w["save_as"]]:
            btn.configure(state=state)
        for btn in w["film_buttons"]:
            btn.configure(state="normal" if s["cues"] and self._vid["path"] else "disabled")
        w["film"].configure(state="normal" if s["cues"] and self._vid["path"] and self._film_job is None
                            and self._ffmpeg_path else "disabled")
        w["undo"].configure(state="normal" if s.get("fine_undo") else "disabled")
        w["redo"].configure(state="normal" if s.get("fine_redo") else "disabled")
        if self._ed_shown:
            self._ed_sync()

    def _ed_follow(self):
        """The preview moved, or plays: the line at the playhead is chosen in the list (not
        while its words are being typed); Play Line stops at the line's end."""
        e = self._ed
        self._ed_sync()
        t = self._frame_time
        if self._play is None:
            e["stop_at"] = None
        elif e["stop_at"] is not None and t >= e["stop_at"]:
            e["stop_at"] = None
            self.after(1, self._stop_playback)
        if t == e["last_t"]:
            return
        e["last_t"] = t
        if e.get("cell") is not None or self.focus_get() in (self._ew["in"]._entry, self._ew["out"]._entry):
            return
        i = self._adv_line_at(t)
        if i is not None and i != e["sel"]:
            self._ed_select(i, seek=False)

    # ---- Whisper (Adrian, 30 Oct 2026; with the Cross-check since 4 Nov 2026) ----
    # Borrowed from JJ's Transcriber (see toolbox_whisper.py), with its output limited to SRT.

    def _whisper_option(self, parent, caption, values, setting, default, tip, width=220, command=None,
                        row=None, caption_width=130):
        """A caption and its menu on a row of their own, or after another pair on `row`
        (two to a row since the merge with the Cross-check, 4 Nov 2026)."""
        if row is None:
            row = ctk.CTkFrame(parent, fg_color="transparent")
            row.pack(fill="x", pady=3)
        ctk.CTkLabel(row, text=caption, width=caption_width, anchor="w",
                     font=ctk.CTkFont(size=13)).pack(side="left", padx=(16 if row.winfo_children()[:-1] else 0, 0))
        value = self._settings.get(setting, default) if setting else default
        var = tk.StringVar(value=value if value in values else default)

        def chosen(choice):
            if setting:
                self._settings[setting] = choice
                self._save_settings()
            if command:
                command()
        menu = ctk.CTkOptionMenu(row, values=list(values), variable=var, width=width, command=chosen,
                                 dynamic_resizing=False)
        menu.pack(side="left")
        CTkToolTip(menu, tip)
        return var, menu, row

    def _build_whisper_workspace(self, parent):
        """Whisper and the Cross-check in one workspace (Adrian, 4 Nov 2026): Whisper's
        settings and its log on the left, the Cross-check and its review list on the right.
        Whisper's new SRT goes straight into the Cross-check as its transcribed file."""
        left = ctk.CTkFrame(parent, fg_color="transparent", width=600)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        card, body = jj.card(left, "Make an SRT with Whisper AI Speech to Text", fill="x", pady=(0, 10))
        CTkToolTip(card, "OpenAI's Whisper speech-recognition model listens to the film\n"
                         "and writes what's said as an SRT subtitle file.")
        # Adrian, 7 Nov 2026: say plainly what this workspace is for.
        ctk.CTkLabel(body, text="Can't find an SRT anywhere? Use this feature to make your own SRT.",
                     anchor="w", text_color=MUTED, font=ctk.CTkFont(size=12)).pack(fill="x", pady=(0, 8))
        w = self._wh = {}

        # No Whisper Pack yet (0.18, 10 Dec 2026): the Toolbox gets it itself, from Whisper's and
        # PyTorch's own sites. Nothing is hosted or supplied. The row goes once the pack is made.
        w["packrow"] = ctk.CTkFrame(body, fg_color=CARD_2, corner_radius=8)
        ctk.CTkLabel(w["packrow"], anchor="w", justify="left", wraplength=470, text_color=AMBER,
                     text="Whisper isn't on this PC yet. It is a one-off download, from Whisper's own sites.",
                     font=ctk.CTkFont(size=12)).pack(side="left", fill="x", expand=True, padx=(10, 6), pady=8)
        w["getpack"] = jj.AccentButton(w["packrow"], text="Get Whisper...", width=130, command=self._get_whisper_pack)
        w["getpack"].pack(side="right", padx=(0, 8), pady=6)
        CTkToolTip(w["getpack"], "Downloads Whisper and PyTorch (PyTorch is large: a few GB) from their official sites\n"
                                 "and makes the Whisper Pack folder beside the Toolbox. It picks the pack that\n"
                                 "suits this PC's graphics card, and asks before it starts.")
        if not tw.whisper_installed() and sys.platform == "win32":     # (Linux installs Whisper with pip)
            w["packrow"].pack(fill="x", pady=(0, 8))

        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", pady=(0, 3))
        ctk.CTkLabel(row, text="Film:", width=110, anchor="w", font=ctk.CTkFont(size=13)).pack(side="left")
        btn = ctk.CTkButton(row, text="Open...", width=70, height=26, font=ctk.CTkFont(size=12),
                            command=self._browse_video)
        btn.pack(side="right")
        CTkToolTip(btn, "Open a film  (Ctrl+O). It's the same film in every workspace.")
        # The sound track beside the film's name: usually there's only one, and the menu is greyed.
        w["track_var"] = tk.StringVar(value="Track 1")
        w["track_menu"] = ctk.CTkOptionMenu(row, values=["Track 1"], variable=w["track_var"], width=96,
                                            dynamic_resizing=False)
        w["track_menu"].pack(side="right", padx=(0, 8))
        CTkToolTip(w["track_menu"], "Which of the film's sound tracks to listen to (when it has more than one)")
        w["film"] = ctk.CTkLabel(row, text="(none)", anchor="w", font=ctk.CTkFont(size=12))
        w["film"].pack(side="left", fill="x", expand=True, padx=(0, 6))
        w["film_tip"] = CTkToolTip(w["film"], "")

        # Two settings to a row.
        pair = dict(width=160, caption_width=110)
        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", pady=3)
        # 'small' by default (Adrian, 31 Oct 2026)
        w["model"], _m, _r = self._whisper_option(
            body, "Model:", tw.MODELS, "whisper_model", "small",
            "'small' suits most films.\n"
            "The bigger models are slower, but they hear better through noise, music under\n"
            "the talking, strong accents and mumbled lines, and invent fewer words in quiet\n"
            "stretches. Try 'medium' or 'turbo' if 'small' gets a film wrong.", command=self._refresh_whisper,
            row=row, **pair)
        w["language"], _m, _r = self._whisper_option(
            body, "Language:", [tw.AUTO_DETECT] + sorted(tw.LANGUAGES), "whisper_language", "English",
            "The spoken language. Choose it if you know it: films that start with music can be "
            "detected wrongly", row=row, caption_width=96, width=160)
        w["model_note"] = ctk.CTkLabel(body, text="", anchor="w", justify="left", text_color=MUTED,
                                       font=ctk.CTkFont(size=11))
        w["model_note"].pack(fill="x", padx=(110, 0))
        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", pady=3)
        w["surround"], _m, _r = self._whisper_option(
            body, "Surround sound:", tw.CHANNEL_MODES, "whisper_surround", "Dialogue focus",
            "For 5.1 or 7.1 soundtracks: 'Dialogue focus' keeps the voices and turns down music and "
            "effects. Stereo and mono films aren't affected.", row=row, **pair)
        w["cleanup"], _m, _r = self._whisper_option(
            body, "Clean-up:", tw.CLEANUP_FILTERS, "whisper_cleanup", "Off",
            "'Light' reduces hiss, hum and steady background noise. 'Strong' only for very poor "
            "recordings: it can make voices sound dull.", row=row, caption_width=96, width=160)
        # How hard Whisper works the PC (Adrian, 2 Nov 2026: it kept every core busy).
        w["cpu"], _m, _r = self._whisper_option(
            body, "CPU use:", tw.CPU_SHARES, "whisper_cpu", "All cores",
            "How many of the processor's cores Whisper may use. Fewer leaves more for other work,\n"
            "and the transcription takes longer, roughly in proportion.", **pair)
        w["gentle"] = tk.BooleanVar(value=bool(self._settings.get("whisper_gentle", True)))
        gentle = ctk.CTkCheckBox(_r, text="Low priority", variable=w["gentle"],
                                 checkbox_width=18, checkbox_height=18, font=ctk.CTkFont(size=12),
                                 command=lambda: (self._settings.__setitem__("whisper_gentle",
                                                                             bool(w["gentle"].get())),
                                                  self._save_settings()))
        gentle.pack(side="left", padx=(16, 0))
        CTkToolTip(gentle, "Whisper runs at below-normal priority: just as fast while the PC is otherwise idle,\n"
                           "but whatever else you're doing is served first, so the PC stays responsive.")
        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", pady=3)
        ctk.CTkLabel(row, text="Names & words:", width=110, anchor="w", font=ctk.CTkFont(size=13)).pack(side="left")
        w["hints"] = ctk.CTkEntry(row, placeholder_text="e.g. Spotswood, Wallace, Ballantyne")
        w["hints"].pack(side="left", fill="x", expand=True)
        w["hints"].insert(0, self._settings.get("whisper_hints", ""))
        CTkToolTip(w["hints"], "Names of people and places, and special words, separated by commas. "
                               "Whisper tries to spell them as you wrote them.")

        # The workflow's numbered steps (Adrian, 4 Nov 2026), as in Automatic Timing Adjustments
        # but without the pulse: 1 transcribe, 2 save, 3 Edit the Words, 4 the Cross-check (optional).
        buttons = ctk.CTkFrame(body, fg_color="transparent")
        buttons.pack(fill="x", pady=(12, 0))
        self._whisper_step(buttons, 1).pack(side="left", padx=(0, 8))
        w["run"] = jj.AccentButton(buttons, text="Transcribe to SRT", command=self._start_whisper)
        w["run"].pack(side="left", fill="x", expand=True, padx=(0, 6))
        CTkToolTip(w["run"], "Start Whisper  (F5)")
        w["abort"] = jj.AccentButton(buttons, text="Abort", width=110, kind="danger", state="disabled",
                                     command=self._abort_whisper)
        w["abort"].pack(side="left")
        w["bar"] = jj.ActivityBar(body)
        w["bar"].set(0)
        w["bar"].pack(fill="x", pady=(10, 4))
        # What was saved, in green letters (Adrian, 2 Nov 2026, as in the Save card); the
        # status line under it keeps the progress, and then what to do next.
        w["result"] = ctk.CTkLabel(body, text="", anchor="w", justify="left", wraplength=540, text_color=GREEN,
                                   font=ctk.CTkFont(size=18, weight="bold"))
        w["result"].pack(fill="x")
        self._status_fonts = (ctk.CTkFont(size=12), ctk.CTkFont(size=15, weight="bold"))    # plain, downloading
        w["status"] = ctk.CTkLabel(body, text="", anchor="w", justify="left", wraplength=540,
                                   font=self._status_fonts[0])
        w["status"].pack(fill="x")

        # Step 2: Whisper's lines are kept until they're saved (Adrian, 4 Nov 2026: it saved them by itself).
        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(row, text="Saved as:", width=110, anchor="w",
                     font=ctk.CTkFont(size=13)).pack(side="left", padx=(38, 0))
        btn = ctk.CTkButton(row, text="Change...", width=80, height=26, font=ctk.CTkFont(size=12),
                            command=self._choose_whisper_output)
        btn.pack(side="right")
        CTkToolTip(btn, "Save the SRT somewhere else, or under another name")
        w["out"] = ctk.CTkLabel(row, text="", anchor="w", font=ctk.CTkFont(size=12))
        w["out"].pack(side="left", fill="x", expand=True, padx=(0, 6))
        w["out_tip"] = CTkToolTip(w["out"], "")
        self._whisper_out = None  # chosen with Change...; otherwise "<film> Trans.srt" beside the film
        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", pady=(6, 0))
        self._whisper_step(row, 2).pack(side="left", padx=(0, 8))
        w["save"] = jj.AccentButton(row, text=WHISPER_SAVE_LABELS[0], state="disabled", command=self._save_whisper)
        self._paint_done(w["save"], False, WHISPER_SAVE_LABELS)
        w["save"].pack(side="left", fill="x", expand=True)
        CTkToolTip(w["save"], "Save the lines Whisper heard as an SRT file, under the name above")
        # Edit the Words, always there, and ready once a transcription has finished (Adrian, 4 Nov
        # 2026); beside it, once the SRT is saved and the Cross-check has another file, Use It in the
        # Cross-check.
        w["after"] = ctk.CTkFrame(body, fg_color="transparent")
        w["after"].pack(fill="x", pady=(10, 0))
        self._whisper_step(w["after"], 3).pack(side="left", padx=(0, 8))   # step 3 (Adrian, 4 Nov 2026)
        # Fix the new SRT's words before going on (Adrian, 31 Oct 2026), in the Subtitle Editor
        # since 8 Nov 2026 (it was a window of its own).
        w["edit"] = jj.AccentButton(w["after"], text="Edit the Words...", height=32, state="disabled",
                                    command=self._edit_whisper_words)
        w["edit"].pack(side="left", fill="x", expand=True)
        CTkToolTip(w["edit"], "Open the transcription in the Subtitle Editor, to fix any words Whisper got\n"
                              "wrong and delete lines it heard in music or noise.\n"
                              "Not saved yet? It's saved first (step 2). The Editor's Save puts the words\n"
                              "back into Whisper's SRT, where the Cross-check reads them.")
        # To the Cross-check, not the Timing Workspace (Adrian, 31 Oct 2026): Whisper's
        # timing is right already; what's left to check is the spelling and the words.
        w["open"] = ctk.CTkButton(w["after"], text="Use It in the Cross-check", width=200, height=32,
                                  command=self._open_whisper_result)
        CTkToolTip(w["open"], "Make the new SRT the Cross-check's transcribed file, to check its words\n"
                              "against an online copy. Whisper's timing is right already.")

        _card, body = jj.card(left, "Whisper's log", fill="both", expand=True, pady=0)
        w["log"] = jj.log_box(body, wrap="word")
        self._add_log_menu(w["log"], "Whisper log")
        w["log"].pack(fill="both", expand=True)
        w["log"].configure(state="disabled")
        self._build_check_workspace(parent)
        self._whisper_log_start()

    def _add_log_menu(self, box, name):
        """Right-click in a log (0.19, 10 Dec 2026): Select All, Copy, and Open in Notepad (the log's
        words are saved to a text file in the temporary folder, which Notepad opens)."""
        text_widget = box._textbox
        menu = jj.dark_menu(self)

        def select_all(event=None):
            text_widget.tag_add("sel", "1.0", "end-1c")      # works while the log is read-only
            text_widget.focus_set()
            return "break"

        def copy(event=None):
            try:
                words = text_widget.get("sel.first", "sel.last")
            except tk.TclError:                                # nothing selected: copy it all
                words = text_widget.get("1.0", "end-1c")
            self.clipboard_clear()
            self.clipboard_append(words)

        def in_notepad():
            path = os.path.join(tempfile.gettempdir(), f"Subtitle Toolbox - {name}.txt")
            try:
                with open(path, "w", encoding="utf-8-sig", newline="\r\n") as fh:
                    fh.write(text_widget.get("1.0", "end-1c") + "\n")
                subprocess.Popen(["notepad.exe", path] if sys.platform == "win32" else ["xdg-open", path])
            except OSError as e:
                messagebox.showerror("Open in Notepad", f"Couldn't open the log in Notepad.\n\n{e}", parent=self)

        menu.add_command(label="Select All", command=select_all)
        menu.add_command(label="Copy", command=copy)
        menu.add_separator()
        menu.add_command(label="Open in Notepad" if sys.platform == "win32" else "Open in a text editor", command=in_notepad)

        def popup(event):
            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                menu.grab_release()

        text_widget.bind("<Button-3>", popup)
        text_widget.bind("<Control-a>", select_all)
        box._log_menu = menu       # (kept, so a test can use its items)

    def _whisper_log_start(self):
        """The Whisper log's first line (at startup, and after Close Project)."""
        if tw.whisper_installed():
            self._whisper_log(f"Whisper's models are kept in {tw.models_folder()} "
                              "(shared with JJ's Transcriber).")
        else:
            self._whisper_log("Whisper isn't installed, so it can't transcribe. "
                              + tw.pack_advice(button=sys.platform == "win32").replace("\n", " "))

    def _whisper_log(self, text):
        log = self._wh["log"]
        log.configure(state="normal")
        log.insert("end", f"{time.strftime('%H:%M:%S')}  {text}\n")
        log.see("end")
        log.configure(state="disabled")

    def _whisper_output(self):
        """Where Save Transcribed SRT puts it: the name chosen with Change..., or "<film> Trans.srt"
        beside the film it was heard from (not another film opened since)."""
        film, p = self._vid["path"], self._whisper_pending
        if self._whisper_out:
            return self._whisper_out
        if p is not None and self._whisper_job is None:
            return p["out"]
        if self._whisper_job is not None:   # the model it started with, whatever the menu shows now
            return self._whisper_job["out"]
        # The model goes in the name: "... Trans(med) [r].srt" (Adrian, 7 Nov 2026)
        return tw.trans_name(film, self._wh["model"].get()) if film else None

    def _whisper_unsaved(self):
        p = self._whisper_pending
        return p is not None and p["saved"] is None

    def _ok_to_drop_whisper(self, action):
        if not self._whisper_unsaved():
            return True
        return messagebox.askyesno(action, "The transcription hasn't been saved.\n\n"
                                   f"{action} anyway, and lose it?", icon="warning", parent=self)

    def _whisper_step(self, parent, n):
        return self._step_number(parent, n, steps=self._wsteps)

    def _whisper_step_due(self):
        """1 transcribe, 2 save, 3 Edit the Words, 4 cross-check (optional); 5 once that's saved too.
        Edit the Words has no end of its own, so once the SRT is saved 3 and 4 are lit together.
        With a transcribed SRT opened in the Cross-check and nothing new from Whisper, the
        Cross-check is next."""
        p, cc_ = self._whisper_pending, self._cc
        if p is None:
            if not cc_["trans"]:
                return 1
        elif p["saved"] is None:
            return 2
        return 5 if cc_["saved"] else 4

    def _paint_whisper_steps(self):
        """Those done and the one due are yellow, those still to come grey (no pulse here).
        Step 3, Edit the Words, stays yellow all the time (Adrian, 4 Nov 2026)."""
        due = self._whisper_step_due()
        for n, (circle, number) in self._wsteps.items():
            lit = n <= due or n == 3
            circle.configure(fg_color=LINE_WORDS if lit else BORDER)
            number.configure(text_color=STEP_GREEN if lit else DISABLED)

    def _save_whisper(self):
        """Step 2: the lines Whisper heard, saved under the name in Saved as. Then they're the
        Cross-check's transcribed file, unless that has corrections not saved yet."""
        p = self._whisper_pending
        if p is None or self._whisper_job is not None:
            return
        out = self._whisper_output()
        if os.path.exists(out) and out != p["saved"]:
            answer = messagebox.askyesnocancel(
                "Save Transcribed SRT", f"{os.path.basename(out)} is there already.\n\nReplace it?\n\n"
                "Yes: replace it.   No: choose another name.", icon="warning", parent=self)
            if answer is None:
                return
            if not answer:
                self._choose_whisper_output()
                if self._whisper_output() == out:
                    return
                out = self._whisper_output()
        try:
            with open(out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(p["text"])
        except OSError as exc:
            messagebox.showerror("Save Transcribed SRT", f"Couldn't save it:\n\n{exc}", parent=self)
            return
        p["saved"] = out
        self._whisper_last, self._whisper_film = out, p["film"]
        words = f"Saved {p['count']:,} lines as {os.path.basename(out)}."
        self._wh["result"].configure(text=words)
        self._wh["status"].configure(text="To fix any words, press Edit the Words.", text_color=TEXT)
        self._whisper_log(f"{words} In: {os.path.dirname(out)}")
        self._dev("save whisper", film_used=p["film"], saved=out, lines=p["count"],
                  saved_copy=self._devlog.keep_subtitles(out))
        if not self._check_unsaved() and self._set_check_file("trans", out):
            self._ccw["found"].configure(text="")
            self._check_find_files()
            self._whisper_log("It's now the Cross-check's transcribed SRT.")
        self._refresh_whisper()

    def _choose_whisper_output(self):
        current = self._whisper_output()
        if not current:
            return
        path = filedialog.asksaveasfilename(parent=self, title="Save the SRT as", defaultextension=".srt",
                                            initialdir=os.path.dirname(current),
                                            initialfile=os.path.basename(current), filetypes=SRT_FILTERS)
        if path:
            self._whisper_out = os.path.normpath(path)
            self._refresh_whisper()

    def _refresh_whisper(self):
        w = getattr(self, "_wh", None)
        if not w:
            return
        film, job = self._vid["path"], self._whisper_job
        w["film"].configure(text=os.path.basename(film) if film else "(none: open one first)",
                            text_color=TEXT if film else MUTED)
        w["film_tip"].text = film or ""
        tracks = [f"Track {n}" for n in range(1, max(1, self._vid["audio"]) + 1)]
        w["track_menu"].configure(values=tracks, state="normal" if len(tracks) > 1 else "disabled")
        if w["track_var"].get() not in tracks:
            w["track_var"].set(tracks[0])
        out = self._whisper_output()
        w["out"].configure(text=os.path.basename(out) if out else "", text_color=TEXT)
        w["out_tip"].text = out or ""
        name = w["model"].get()
        size, speed, accuracy = tw.MODEL_INFO[name][1:]
        w["model_note"].configure(
            text=tw.MODEL_USE[name] + "\n"
                 + f"{accuracy} accuracy, {speed} the speed of 'medium'.  "
                 + ("Downloaded." if tw.model_downloaded(name) else f"Downloads the first time ({size})."))
        ready = bool(film) and tw.whisper_installed() and bool(self._ffmpeg_path and self._ffprobe_path)
        w["run"].configure(state="normal" if ready and job is None else "disabled")
        w["abort"].configure(state="normal" if job is not None else "disabled")
        p = self._whisper_pending
        w["save"].configure(state="normal" if p is not None and job is None else "disabled")
        self._paint_done(w["save"], bool(p and p["saved"] and p["saved"] == out and os.path.isfile(out)),
                         WHISPER_SAVE_LABELS)
        self._paint_whisper_steps()
        w["edit"].configure(state="normal" if job is None and self._words_to_edit() else "disabled")
        if (self._whisper_last and os.path.isfile(self._whisper_last) and job is None
                and self._cc["trans"] != self._whisper_last):
            w["open"].pack(side="left", padx=(8, 0))
        else:
            w["open"].pack_forget()

    def _start_whisper(self):
        w = self._wh
        film = self._vid["path"]
        if self._whisper_job is not None or not film or w["run"].cget("state") == "disabled":
            return
        if not self._vid["audio"]:
            messagebox.showinfo("Transcribe", "This film has no sound track to listen to.", parent=self)
            return
        if not self._ok_to_drop_whisper("Transcribe again"):
            return
        self._whisper_pending = None    # the name follows the film open now
        out = self._whisper_output()
        model = w["model"].get()
        if not tw.model_downloaded(model) and not messagebox.askyesno(
                "Transcribe", f"The '{model}' model isn't downloaded yet. It's {tw.MODEL_INFO[model][1]}, "
                "downloaded once and kept for next time (JJ's Transcriber uses it too).\n\n"
                "Download it now and transcribe?", parent=self):
            return
        hints_text = w["hints"].get().strip()
        self._settings["whisper_hints"] = hints_text
        self._save_settings()
        language_name = w["language"].get()
        language = tw.LANGUAGES.get(language_name)  # None: detect it
        track = int(w["track_var"].get().split()[-1]) - 1
        job = {"film": film, "out": out, "stop": False, "proc": None, "started": time.monotonic(),
               "listen_start": None, "fraction": 0.0}
        self._whisper_job = job
        self._whisper_last = None
        w["bar"].set(0)
        w["result"].configure(text="")
        w["status"].configure(text="Starting...", text_color=TEXT)
        self._whisper_log(f"Transcribing {os.path.basename(film)}: '{model}' model, {language_name}, "
                          f"{w['surround'].get()}, clean-up {w['cleanup'].get()}, CPU use {w['cpu'].get()}"
                          + (f", names: {hints_text}" if hints_text else "") + ".")
        self._refresh_whisper()

        def keep_proc(proc):
            job["proc"] = proc
            if job["stop"]:
                proc.kill()

        def report(kind, value):
            self._run_on_main(lambda: self._whisper_progress(job, kind, value))

        def worker():
            try:
                segments, info = tw.transcribe(
                    film, track, self._ffmpeg_path, self._ffprobe_path, model, language,
                    tw.CHANNEL_MODES[w["surround"].get()], w["cleanup"].get(), tw.hint_words(hints_text),
                    report, lambda: job["stop"], self._whisper_models, SUBPROCESS_WINDOW_KWARGS, keep_proc,
                    cpu_share=tw.CPU_SHARES[w["cpu"].get()], gentle=bool(w["gentle"].get()))
                count, text = tw.srt_text(segments, info["language"] in tw.SPACELESS_LANGUAGES)
                if not count:
                    raise RuntimeError("Whisper didn't hear any speech in this film.")
                result = (count, info, text)
            except tw.Aborted:
                result = None
            except Exception as exc:  # shown in the log, as JJ's Transcriber does
                result = exc
            self._run_on_main(lambda: self._whisper_finished(job, result))
        threading.Thread(target=worker, daemon=True).start()

    def _whisper_status(self, label, text):
        """A Whisper status line: orange, bigger and bold while it downloads or listens (Adrian, 9 Nov 2026)."""
        progress = is_whisper_progress(text)
        label.configure(text=text, text_color=WHISPER_ORANGE if progress else TEXT,
                        font=self._status_fonts[progress])

    def _whisper_progress(self, job, kind, value):
        if job is not self._whisper_job:
            return
        w = self._wh
        if kind == "phase":
            self._whisper_status(w["status"], value)
            self._whisper_log(value)
            return
        if kind == "download":
            w["bar"].set(value)
            self._whisper_status(w["status"], f"Downloading the model: {value:.0%}")
            return
        # "listen": how far through the sound Whisper has got.
        now = time.monotonic()
        if job["listen_start"] is None:
            job["listen_start"] = now
        job["fraction"] = value
        w["bar"].set(value)
        done_at = value * self._vid["duration"] if self._vid["path"] == job["film"] else 0
        words = f"Listening: {value:.0%}"
        if done_at:
            words += f"  ({self._format_timecode(done_at)[:8]} of {self._format_timecode(self._vid['duration'])[:8]})"
        elapsed = now - job["listen_start"]
        if 0.03 < value < 1 and elapsed > 20:
            left = elapsed * (1 - value) / value
            words += f",  about {left / 60:.0f} min left" if left >= 90 else f",  about {left:.0f} s left"
        self._whisper_status(w["status"], words)

    def _whisper_finished(self, job, result):
        if job is not self._whisper_job:
            return
        self._whisper_job = None
        w = self._wh
        self._whisper_status(w["status"], "")     # back to the plain style, if it stopped mid-download
        took = time.monotonic() - job["started"]
        took_words = f"{took / 60:.1f} min" if took >= 90 else f"{took:.0f} s"
        if result is None:
            w["status"].configure(text="Stopped. No SRT was saved.", text_color=MUTED)
            self._whisper_log("Stopped by Abort. No SRT was saved.")
        elif isinstance(result, Exception):
            w["status"].configure(text=f"It didn't work: {result}", text_color=RED)
            self._whisper_log(f"It didn't work: {result}")
            self._dev("whisper", film_used=job["film"], error=str(result), seconds=took)
        else:
            # Kept until Save Transcribed SRT (step 2); saving puts it into the Cross-check.
            count, info, text = result
            w["bar"].set(1)
            self._whisper_pending = {"text": text, "count": count, "film": job["film"], "out": job["out"],
                                     "saved": None}
            words = f"Heard {count:,} lines  ({took_words})."
            w["result"].configure(text="")
            w["status"].configure(text=f"{words}  Press Save Transcribed SRT to keep them.", text_color=TEXT)
            self._whisper_log(f"{words} Language: {info['language_words']}. Sound: {info['sound']}. "
                              f"Whisper ran on the {info['device']}. Not saved yet.")
            if info.get("advice"):
                self._whisper_log("NOTE: " + info["advice"])
                messagebox.showwarning("Whisper ran on the processor", info["advice"], parent=self)
            w_ = self._wh
            self._dev("whisper", film_used=job["film"], lines=count, seconds=took,
                      language=info["language_words"], sound=info["sound"], device=info["device"],
                      settings={"model": w_["model"].get(), "language": w_["language"].get(),
                                "surround": w_["surround"].get(), "cleanup": w_["cleanup"].get(),
                                "cpu": w_["cpu"].get(), "low_priority": bool(w_["gentle"].get())})
        self._refresh_whisper()

    def _abort_whisper(self):
        if self._pack_job is not None:
            self._pack_job["cancel"].set()
            self._wh["status"].configure(text="Stopping the download...", text_color=MUTED)
            return
        job = self._whisper_job
        if job is None:
            return
        job["stop"] = True
        if job["proc"] is not None:
            try:
                job["proc"].kill()
            except Exception:
                pass
        self._wh["status"].configure(text="Stopping (Whisper finishes the half-minute it's on)...",
                                     text_color=MUTED)

    def _get_whisper_pack(self):
        """Get the Whisper Pack (0.18, 10 Dec 2026): asks first, then packmaker.build_pack runs in a
        thread, its messages come back through a queue. Nothing is hosted: it all comes from python.org,
        PyPI and pytorch.org."""
        w = self._wh
        if self._pack_job is not None or self._whisper_job is not None or tw.whisper_installed():
            return
        variant, why = tw.recommend_pack()
        gb, need = packmaker.VARIANTS[variant][2], packmaker.VARIANTS[variant][3]
        parent = packmaker.pack_parent()
        if not messagebox.askyesno(
                "Get Whisper", f"{why}\n\nThe Toolbox will download Whisper and PyTorch (about {gb} GB, the {variant} "
                f"pack) from their official sites, python.org, PyPI and pytorch.org, and make a folder called "
                f"\"{packmaker.PACK_NAME}\" in:\n{parent}\n\nIt needs about {need} GB free while it works, and "
                "takes several minutes. You can keep using the Toolbox, and Abort stops it.\n\nStart now?",
                parent=self):
            return
        job = self._pack_job = {"cancel": threading.Event(), "queue": queue.Queue(), "variant": variant,
                                "started": time.monotonic()}
        w["getpack"].configure(state="disabled")
        w["run"].configure(state="disabled")
        w["abort"].configure(state="normal")
        w["bar"].set(0.005)      # a true bar (0.20): it fills as the download does, it doesn't run along
        w["result"].configure(text="")
        w["status"].configure(text=f"Getting the {variant} Whisper Pack...", text_color=MUTED,
                              font=self._status_fonts[1])
        self._whisper_log(f"Getting the {variant} Whisper Pack from python.org, PyPI and pytorch.org.")

        def say(text, replace=False):
            job["queue"].put(("say", text, replace))

        def work():
            try:
                packmaker.build_pack(variant, say, job["cancel"],
                                     progress=lambda f: job["queue"].put(("progress", f, False)))
                job["queue"].put(("done", None, False))
            except packmaker.Cancelled:
                job["queue"].put(("cancelled", None, False))
            except Exception as e:      # no network, no room, pip failed...
                job["queue"].put(("error", str(e) or e.__class__.__name__, False))

        threading.Thread(target=work, daemon=True).start()
        self.after(400, self._pack_poll)

    def _pack_poll(self):
        job = self._pack_job
        if job is None:
            return
        w = self._wh
        finished = None
        try:
            while True:
                kind, text, replace = job["queue"].get_nowait()
                if kind == "progress":
                    w["bar"].set(max(0.005, min(1.0, text)))
                elif kind == "say":
                    w["status"].configure(text=text.splitlines()[0][:140], text_color=MUTED)
                    if not replace:          # progress lines (MB so far) only go on the status line
                        self._whisper_log(text.replace("\n", " ")[:300])
                else:
                    finished = (kind, text)
        except queue.Empty:
            pass
        if finished is None:
            self.after(500, self._pack_poll)
            return
        kind, text = finished
        self._pack_job = None
        w["bar"].stop()
        w["bar"].set(0)
        w["abort"].configure(state="disabled")
        w["run"].configure(state="normal")
        w["status"].configure(font=self._status_fonts[0])
        if kind == "done":
            w["packrow"].pack_forget()
            w["status"].configure(text="", text_color=MUTED)
            w["result"].configure(text=f"The {job['variant']} Whisper Pack is ready.")
            self._whisper_log(f"The {job['variant']} Whisper Pack is ready. Close the Toolbox and open it again to use it.")
            messagebox.showinfo("Get Whisper", f"The {job['variant']} Whisper Pack is ready.\n\n"
                                "Close the Toolbox and open it again, and Whisper will be there.", parent=self)
        else:
            w["getpack"].configure(state="normal")
            if kind == "cancelled":
                w["status"].configure(text="Stopped. Nothing was kept; you can start again.", text_color=MUTED)
                self._whisper_log("The Whisper Pack download was stopped. Nothing was kept.")
            else:
                w["status"].configure(text="The Whisper Pack couldn't be made. See the log.", text_color=AMBER)
                self._whisper_log("The Whisper Pack couldn't be made: " + (text or "").replace("\n", " | "))
                messagebox.showerror("Get Whisper", "The Whisper Pack couldn't be made.\n\n" + (text or ""),
                                     parent=self)

    def _open_whisper_result(self):
        """The new SRT becomes the Cross-check's transcribed file, and an online SRT
        beside the film is picked up (asks first if the Cross-check has unsaved corrections)."""
        path = self._whisper_last
        if not path or not os.path.isfile(path):
            return
        if self._set_check_file("trans", path):
            self._ccw["found"].configure(text="")
            self._check_find_files()
            self._refresh_whisper()

    # ---- Edit the Words: the new SRT's words, after Whisper (Adrian, 31 Oct 2026) ----
    # Inside the app rather than Notepad (Adrian's choice). A window of its own until
    # 8 Nov 2026; now the transcription opens in the Subtitle Editor, whose Save puts the
    # words back into the same SRT.

    def _words_to_edit(self):
        """What Edit the Words opens, once a transcription has finished (Adrian, 4 Nov 2026): the
        transcription not saved yet (its words are kept for Save Transcribed SRT), else the SRT
        Whisper saved. Returns (path, or None for the unsaved one; the film it's from), or None."""
        p = self._whisper_pending
        if p is not None and p["saved"] is None:
            return None, p["film"]
        if self._whisper_last and os.path.isfile(self._whisper_last):
            return self._whisper_last, self._whisper_film
        return None

    def _edit_whisper_words(self):
        """Step 3: the transcription in the Subtitle Editor (Adrian, 8 Nov 2026: the Edit the
        Words window did less than the Editor, beside it). Saved first if it isn't yet (step 2);
        then opened as the subtitles, and the Editor's Save puts the words back into that SRT,
        so the Cross-check reads them."""
        if self._whisper_job is not None or self._words_to_edit() is None:
            return
        p = self._whisper_pending
        if p is not None and p["saved"] is None:
            self._save_whisper()
            if p["saved"] is None:          # not saved (cancelled, or it failed)
                return
        path = self._whisper_last
        if not path or not os.path.isfile(path):
            return
        s = self._subs
        same = (s["path"] and not s.get("embedded")
                and os.path.normcase(os.path.abspath(s["path"])) == os.path.normcase(os.path.abspath(path)))
        if not same:
            self._open_subtitles(path)
            s = self._subs
            if s["path"] != path:           # not opened (other subtitles not saved, and kept)
                return
        s["whisper_file"] = path
        s["saved_path"] = path              # Ctrl+S saves back into it too
        self._set_workspace(self._EDITOR)
        self._ed_note("Whisper's transcription. Fix the words (double-click a line), delete lines Whisper heard "
                      "in music or noise, then Save into Whisper's SRT (Ctrl+S): the Cross-check reads it there.")
        self._paint_saves()
        self._whisper_log(f"Edit the Words: {os.path.basename(path)} opened in the Subtitle Editor.")

    def _whisper_file_saved(self, path, text):
        """After the Subtitle Editor saved Whisper's SRT back into itself: the transcription kept
        (so Save Transcribed SRT doesn't put the old words back), and the Cross-check told."""
        p = self._whisper_pending
        if p is not None and p["saved"] == path:
            p["text"] = text
            p["count"] = text.count(" --> ")
        words = f"Saved the edited words in {os.path.basename(path)}."
        if self._cc["result"] is not None and self._cc["trans"] == path:
            words += f" {'Retime' if self._retiming() else 'Cross-check'} again to use them."
        self._wh["status"].configure(text=words, text_color=GREEN)
        self._whisper_log(words)
        self._refresh_whisper()

    # ---- the Cross-check (Adrian, 30 Oct 2026; beside Whisper since 4 Nov 2026) ----
    # The words of a transcribed SRT corrected from an online copy (toolbox_crosscheck.py,
    # from the cross-check scripts). The corrections are shown for review before saving.

    # "Kept as transcribed" read as "unchanged"; it means nothing online matched (Adrian, 31 Oct 2026).
    _CHECK_FILTERS = {"Corrected": "corrected", "Same": "same", "No online match": "kept", "All lines": "all"}

    # Retime the Online File (Adrian, 29 Nov 2026: The Sapphires, a different edit): the same two
    # files, the other way round. Line statuses: "retimed", "filled" (Whisper's line), "dropped".
    _CHECK_MODES = {"Correct Whisper's Words": "correct", "Retime the Online File": "retime"}
    _RETIME_FILTERS = {"Online lines": "retimed", "Whisper fills": "filled", "Left out": "dropped",
                       "All lines": "all"}

    def _retiming(self):
        return self._cc["mode"] == "retime"

    def _set_check_mode(self, label):
        cc_, k = self._cc, self._ccw
        mode = self._CHECK_MODES[label]
        if mode == cc_["mode"]:
            return
        if cc_["running"] or not self._ok_to_drop_check("Change what the card does"):
            k["mode"].set(next(name for name, m in self._CHECK_MODES.items() if m == cc_["mode"]))
            return
        cc_.update({"mode": mode, "result": None, "rejected": set(), "deleted": set(), "saved": None, "out": None,
                    "filter": "all" if mode == "retime" else "corrected"})
        k["summary"].configure(text="")
        k["saved"].configure(text="")
        self._paint_check_mode()
        self._fill_check_tree()
        self._refresh_check()

    def _paint_check_mode(self):
        """The buttons, filters and column headings for what the card is doing."""
        k, retime = self._ccw, self._retiming()
        filters = self._RETIME_FILTERS if retime else self._CHECK_FILTERS
        k["filter"].configure(values=list(filters))
        k["filter"].set(next(name for name, f in filters.items() if f == self._cc["filter"]))
        k["run"].configure(text="Retime" if retime else "Cross-check")
        k["run_tip"].text = ("Move the online file's lines to where this copy of the film says them.\n"
                             "Nothing is saved yet." if retime else
                             "Match the two files' words and show the corrections. Nothing is saved yet.")
        k["save"].configure(text="Save Retimed SRT" if retime else "Save Corrected SRT")
        k["save_tip"].text = ("Save the online lines at their new times, with Whisper's fills" if retime else
                              "Save the transcribed SRT with the corrections that are ticked in the list")
        k["review"].configure(text="Review the lines" if retime else "Review the corrections")
        tree = k["tree"]
        tree.configure(displaycolumns=("use", "line", "time", "shift", "trans", "new") if retime else
                       ("use", "line", "time", "trans", "new"))
        tree.heading("trans", text="Whisper heard" if retime else "Transcribed (Whisper)")
        tree.heading("new", text="Goes in the file" if retime else "Corrected (online words)")
        k["use_all"].configure(state="disabled" if retime else "normal")
        if retime:
            k["toggle"].pack_forget()
        elif not k["toggle"].winfo_manager():
            k["toggle"].pack(side="left", padx=(8, 0), after=k["hear"])

    def _check_file_row(self, parent, caption, kind, tip):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=2)
        ctk.CTkLabel(row, text=caption, width=130, anchor="w", font=ctk.CTkFont(size=13)).pack(side="left")
        btn = ctk.CTkButton(row, text="Open...", width=70, height=26, font=ctk.CTkFont(size=12),
                            command=lambda: self._browse_check_file(kind))
        btn.pack(side="right")
        CTkToolTip(btn, tip)
        name = ctk.CTkLabel(row, text="(none)", anchor="w", font=ctk.CTkFont(size=12))
        name.pack(side="left", fill="x", expand=True, padx=(0, 6))
        return name, CTkToolTip(name, "")

    def _build_check_workspace(self, parent):
        """The Cross-check's card, on the right of the Whisper & Cross-check workspace
        (Adrian, 4 Nov 2026): its files, Cross-check and Save above the review list."""
        card, body = jj.card(parent, "Cross-check with an online copy of the subtitles  (optional)", side="left",
                             fill="both", expand=True, padx=(10, 0))
        CTkToolTip(card, "Uses a transcribed SRT and an online copy of the film's subtitles, one of two ways.\n\n"
                         "Correct Whisper's Words: fixes the transcribed file's words from the online copy.\n"
                         "•  Every transcribed time code is kept exactly: none is moved.\n"
                         "•  No line is added or taken away.\n"
                         "•  Where the online copy has nothing to match, the transcribed words stay.\n\n"
                         "Retime the Online File: for a copy made for a different edit of the film.\n"
                         "•  The online lines are kept and moved, a section at a time.\n"
                         "•  Lines with no place in this copy are left out.\n"
                         "•  Speech they don't cover gets Whisper's own line.")
        k = self._ccw = {}
        k["trans"], k["trans_tip"] = self._check_file_row(
            body, "Transcribed SRT:", "trans",
            "The SRT Whisper made from the film's sound (the right times).\n"
            "A new transcription is put here by itself.")
        k["online"], k["online_tip"] = self._check_file_row(
            body, "Online SRT:", "online",
            "A copy of the film's subtitles from the internet (the right words)")
        k["found"] = ctk.CTkLabel(body, text="", anchor="w", text_color=LINK, height=14, font=ctk.CTkFont(size=11))
        k["found"].pack(fill="x", padx=(130, 0))

        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", pady=(4, 0))
        ctk.CTkLabel(row, text="Do this:", width=130, anchor="w", font=ctk.CTkFont(size=13)).pack(side="left")
        k["mode"] = ctk.CTkSegmentedButton(row, values=list(self._CHECK_MODES), command=self._set_check_mode)
        k["mode"].set("Correct Whisper's Words")
        k["mode"].pack(side="left")

        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", pady=(6, 0))
        self._whisper_step(row, 4).pack(side="left", anchor="n", padx=(0, 8), pady=(3, 0))
        k["run"] = jj.AccentButton(row, text="Cross-check", width=160, command=self._run_check)
        k["run"].pack(side="left", anchor="n")
        k["run_tip"] = CTkToolTip(k["run"], "Match the two files' words and show the corrections. "
                                            "Nothing is saved yet.")
        k["summary"] = ctk.CTkLabel(row, text="", anchor="w", justify="left", wraplength=640,
                                    font=ctk.CTkFont(size=12))
        k["summary"].pack(side="left", fill="x", expand=True, padx=(12, 0))
        k["bar"] = jj.ActivityBar(body, mode="indeterminate")
        k["bar"].pack(fill="x", pady=(8, 4))
        body.bind("<Configure>", lambda e: self._fit_check_labels(e.width), add="+")

        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x")
        ctk.CTkLabel(row, text="Saved as:", width=130, anchor="w", font=ctk.CTkFont(size=13)).pack(side="left")
        k["save"] = jj.AccentButton(row, text="Save Corrected SRT", width=200, command=self._save_check)
        self._paint_done(k["save"], False, ("Save Corrected SRT", "✓  Corrected SRT Saved"))
        k["save"].pack(side="right")
        k["save_tip"] = CTkToolTip(k["save"], "Save the transcribed SRT with the corrections that are "
                                              "ticked in the list")
        btn = ctk.CTkButton(row, text="Change...", width=80, height=26, font=ctk.CTkFont(size=12),
                            command=self._choose_check_output)
        btn.pack(side="right", padx=(0, 10))
        CTkToolTip(btn, "Save the corrected SRT somewhere else, or under another name")
        k["out"] = ctk.CTkLabel(row, text="", anchor="w", font=ctk.CTkFont(size=12))
        k["out"].pack(side="left", fill="x", expand=True, padx=(0, 6))
        k["out_tip"] = CTkToolTip(k["out"], "")
        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", pady=(4, 0))
        k["saved"] = ctk.CTkLabel(row, text="", anchor="w", justify="left", wraplength=640, height=14,
                                  font=ctk.CTkFont(size=12))
        k["saved"].pack(side="left", fill="x", expand=True)
        k["open"] = ctk.CTkButton(row, text="Open It Over the Film", width=200, height=28,
                                  command=self._open_check_result)
        CTkToolTip(k["open"], "Show the corrected SRT over the film")

        # The review list: the corrections, each one ticked (used) until you say otherwise.
        ctk.CTkFrame(body, height=1, fg_color=BORDER, corner_radius=0).pack(fill="x", pady=(10, 8))
        top = ctk.CTkFrame(body, fg_color="transparent")
        top.pack(fill="x", pady=(0, 8))
        btn = ctk.CTkButton(top, text="Use All Corrections", width=150, height=28, font=ctk.CTkFont(size=12),
                            command=self._use_all_corrections)
        btn.pack(side="right")
        k["use_all"] = btn
        CTkToolTip(btn, "Tick every correction again")
        k["review"] = ctk.CTkLabel(top, text="Review the corrections", font=ctk.CTkFont(size=13, weight="bold"),
                                   anchor="w")
        k["review"].pack(side="left", padx=(0, 14))
        k["filter"] = ctk.CTkSegmentedButton(top, values=list(self._CHECK_FILTERS), command=self._set_check_filter)
        k["filter"].set("Corrected")
        k["filter"].pack(side="left")
        k["count"] = ctk.CTkLabel(top, text="", text_color=MUTED, font=ctk.CTkFont(size=12))
        k["count"].pack(side="left", padx=(12, 0))

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Review.Treeview", background=INSET, fieldbackground=INSET, foreground=TEXT,
                        rowheight=28, borderwidth=0, font=(UI_FONT, 11))
        style.configure("Review.Treeview.Heading", background=CARD_2, foreground=TEXT, relief="flat",
                        borderwidth=0, font=(UI_FONT, 10, "bold"))
        style.map("Review.Treeview", background=[("selected", SELECTED_ROW)],
                  foreground=[("selected", "#ffffff")])
        style.map("Review.Treeview.Heading", background=[("active", CARD_2)])
        style.layout("Review.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])  # no white border
        table = ctk.CTkFrame(body, fg_color=INSET, corner_radius=8, border_width=1, border_color=BORDER)
        table.pack(fill="both", expand=True)
        # A few rows asked for, so on a short screen the list gives way, not the boxes under it.
        tree = ttk.Treeview(table, columns=("use", "line", "time", "shift", "trans", "new"), show="headings",
                            displaycolumns=("use", "line", "time", "trans", "new"),
                            style="Review.Treeview", selectmode="browse", height=4)
        for col, text, width, stretch, anchor in (("use", "Use", 50, False, "center"),
                                                  ("line", "Line", 64, False, "e"),
                                                  ("time", "Time", 96, False, "center"),
                                                  ("shift", "Moved", 96, False, "e"),
                                                  ("trans", "Transcribed (Whisper)", 300, True, "w"),
                                                  ("new", "Corrected (online words)", 300, True, "w")):
            tree.heading(col, text=text, anchor=anchor)
            tree.column(col, width=width, minwidth=width if not stretch else 120, stretch=stretch, anchor=anchor)
        tree.tag_configure("off", foreground=MUTED)
        tree.tag_configure("kept", foreground=AMBER)
        tree.tag_configure("odd", background="#121a31")
        tree.tag_configure("edited", foreground=LINK)
        tree.tag_configure("edited_off", foreground="#5f7bab")   # edited, correction not used: a dimmer blue
        tree.tag_configure("deleted", foreground=RED)
        scroll = ctk.CTkScrollbar(table, command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y", padx=(0, 2), pady=2)
        tree.pack(side="left", fill="both", expand=True, padx=(2, 0), pady=2)
        tree.bind("<<TreeviewSelect>>", lambda _e: self._show_check_line())
        tree.bind("<Double-Button-1>", lambda _e: (self._toggle_correction(), "break")[1])
        tree.bind("<space>", lambda _e: (self._toggle_correction(), "break")[1])
        tree.bind("<Return>", lambda _e: (self._hear_line(), "break")[1])
        tree.bind("<Delete>", lambda _e: (self._delete_check_line(), "break")[1])
        k["tree"] = tree

        # Both boxes can be edited (Adrian, 4 Nov 2026). Save Line Edits keeps the words for the
        # line; Save Corrected SRT writes them to the file. The caption of the box whose words
        # go in the file says so.
        detail = ctk.CTkFrame(body, fg_color="transparent")
        detail.pack(fill="x", pady=(10, 0))
        detail.grid_columnconfigure((0, 1), weight=1, uniform="detail")
        for col, (key, caption) in enumerate((("d_trans", "TRANSCRIBED (WHISPER)"),
                                              ("d_new", "CORRECTED (ONLINE WORDS)"))):
            k["cap_" + key] = ctk.CTkLabel(detail, text=caption, anchor="w", text_color=MUTED,
                                           font=ctk.CTkFont(size=10, weight="bold"))
            k["cap_" + key].grid(row=0, column=col, sticky="w", padx=(0 if col == 0 else 8, 0))
            box = ctk.CTkTextbox(detail, height=64, wrap="word", font=ctk.CTkFont(size=14),
                                 border_width=1, border_color=BORDER)
            box.grid(row=1, column=col, sticky="ew", padx=(0 if col == 0 else 8, 0))
            box.bind("<KeyRelease>", lambda _e: self._paint_line_edit(), add="+")
            box.bind("<Control-Return>", lambda _e: (self._hear_line(), "break")[1])
            CTkToolTip(box, "Type here to change this line's words, then Save Line Edits.\n"
                            "Save Corrected SRT writes them to the file. The time stays as it is.")
            k[key] = box
        buttons = ctk.CTkFrame(body, fg_color="transparent")
        buttons.pack(fill="x", pady=(8, 0))
        # "Hear This Line" became "Listen to This Line" (Adrian, 4 Nov 2026).
        k["hear"] = jj.AccentButton(buttons, text="▶  Listen to This Line", width=180, height=32,
                                    font=ctk.CTkFont(size=13, weight="bold"), command=self._hear_line)
        k["hear"].pack(side="left")
        CTkToolTip(k["hear"], "Play this line's sound from the film, to hear which words are right\n"
                              "(L, or Enter in the list, or Ctrl+Enter in a box)")
        k["toggle"] = ctk.CTkButton(buttons, text="Don't Use This Correction", width=210, height=32,
                                    command=self._toggle_correction)
        k["toggle"].pack(side="left", padx=(8, 0))
        CTkToolTip(k["toggle"], "Keep the transcribed words for this line instead  (D, Space or double-click)")
        k["delete"] = ctk.CTkButton(buttons, text="Delete This Caption", width=160, height=32, state="disabled",
                                    command=self._delete_check_line)
        k["delete"].pack(side="left", padx=(8, 0))
        CTkToolTip(k["delete"], "Leave this caption out of the saved SRT: for one Whisper invented  (Delete in the list)\n"
                                "It stays in the list in red, and this button puts it back.")
        k["edit_undo"] = ctk.CTkButton(buttons, text="Undo Line Edits", width=130, height=32,
                                       command=self._undo_line_edit)
        k["edit_undo"].pack(side="right")
        CTkToolTip(k["edit_undo"], "Back to the words this line had before you edited it")
        k["edit_save"] = jj.AccentButton(buttons, text="Save Line Edits", width=140, height=32,
                                         font=ctk.CTkFont(size=13, weight="bold"), command=self._save_line_edit)
        k["edit_save"].pack(side="right", padx=(0, 8))
        CTkToolTip(k["edit_save"], "Keep the words as you've typed them for this line.\n"
                                   "Save Corrected SRT then writes them to the file.")
        # The note has a row of its own, over the boxes, so the buttons can't squeeze it out
        # on a narrow window (4 Nov 2026).
        k["line_note"] = ctk.CTkLabel(body, text="", text_color=MUTED, font=ctk.CTkFont(size=12),
                                      anchor="w", justify="left")
        # The boxes and buttons kept at the bottom, and the list packed last, so on a short
        # screen it's the list that gets shorter (4 Nov 2026).
        detail.pack_forget()
        buttons.pack_forget()
        buttons.pack(side="bottom", fill="x", pady=(8, 0))
        detail.pack(side="bottom", fill="x", pady=(4, 0))
        k["line_note"].pack(side="bottom", fill="x", pady=(6, 0))
        table.pack_forget()
        table.pack(fill="both", expand=True)

    def _fit_check_labels(self, width):
        scaling = self._ccw["summary"]._get_widget_scaling()
        width = round(width / scaling)
        self._ccw["summary"].configure(wraplength=max(200, width - 190))
        self._ccw["saved"].configure(wraplength=max(200, width - 230))
        self._ccw["line_note"].configure(wraplength=max(200, width - 20))
        # On a narrow window the count beside the filter goes onto two short lines, and
        # "Use All Corrections" says "Use All", rather than the count being cut off (4 Nov 2026).
        compact = width < 900
        if compact != self._ccw.get("compact"):
            self._ccw["compact"] = compact
            self._ccw["use_all"].configure(text="Use All" if compact else "Use All Corrections",
                                           width=80 if compact else 150)
            self._ccw["count"].configure(justify="left")
            self._fill_check_count()
            self._paint_check_delete()

    def _check_unsaved(self):
        cc_ = self._cc
        if cc_["mode"] == "retime":
            return cc_["result"] is not None and cc_["saved"] is None
        return cc_["result"] is not None and cc_["saved"] is None and any(
            line["status"] == "corrected" or "before_edit" in line for line in cc_["result"]["lines"]) or (
            cc_["result"] is not None and cc_["saved"] is None and bool(cc_["deleted"]))

    # ---- editing a line's words in the two boxes (Adrian, 4 Nov 2026) ----
    # The edits change the line in the cross-check's result: "trans" (used when its correction
    # isn't) and "new" (used otherwise). "before_edit" keeps the words it had, for Undo Line Edits.
    # Words typed and not saved are kept when another line is chosen, or the SRT is saved.

    @staticmethod
    def _clean_line_words(text):
        """No blank lines (they'd end the SRT block) and no "-->" (it would read as a time code)."""
        rows = [row.strip().replace("-->", "->") for row in text.replace("\r", "").split("\n")]
        return "\n".join(row for row in rows if row)

    def _line_box_words(self):
        k = self._ccw
        if self._retiming():    # only the words going in the file can be edited
            _i, line = self._shown_line()
            return (line["trans"] if line else "",
                    self._clean_line_words(k["d_new"].get("1.0", "end-1c")))
        return (self._clean_line_words(k["d_trans"].get("1.0", "end-1c")),
                self._clean_line_words(k["d_new"].get("1.0", "end-1c")))

    def _shown_line(self):
        """The line the boxes are showing, if it's still in the cross-check's result."""
        shown = self._cc.get("shown")
        if not shown or shown[0] is not self._cc["result"]:
            return None, None
        return shown[1], self._cc["result"]["lines"][shown[1]]

    def _line_edit_dirty(self):
        i, line = self._shown_line()
        return line is not None and self._line_box_words() != (line["trans"], line["new"])

    def _commit_line_edit(self, quiet=False):
        """The boxes' words into the line shown. False if there was nothing to keep, or a box is
        empty (then, unless quiet, the note says so and nothing changes)."""
        i, line = self._shown_line()
        if line is None:
            return False
        trans, new = self._line_box_words()
        if (trans, new) == (line["trans"], line["new"]):
            return False
        if not new or (not trans and not self._retiming()):
            if not quiet:
                self._ccw["line_note"].configure(text="A line can't be left empty: type its words, "
                                                      "or Undo Line Edits.", text_color=AMBER)
            return False
        if line["status"] == "kept":    # one set of words: nothing online matched it
            new = trans if trans != line["trans"] else new
            trans = new
        before = line.setdefault("before_edit", (line["trans"], line["new"]))
        line["trans"], line["new"] = trans, new
        if (trans, new) == before:
            del line["before_edit"]
        self._cc["saved"] = None
        self._dev("edit cross-check line", line=i + 1, transcribed=trans, corrected=new,
                  status=line["status"], edited="before_edit" in line)
        self._redraw_check_row(i)
        return True

    def _redraw_check_row(self, i):
        tree = self._ccw["tree"]
        if not tree.exists(str(i)):
            return
        values, tags = self._check_row_values(i, self._cc["result"]["lines"][i])
        odd = "odd" in tree.item(str(i), "tags")
        tree.item(str(i), values=values, tags=tags + (["odd"] if odd else []))
        self._fill_check_count()

    def _save_line_edit(self):
        if self._commit_line_edit():
            self._refresh_check()

    def _undo_line_edit(self):
        i, line = self._shown_line()
        if line is None:
            return
        if "before_edit" in line:
            line["trans"], line["new"] = line.pop("before_edit")
            self._cc["saved"] = None
            self._dev("undo cross-check line edit", line=i + 1)
            self._redraw_check_row(i)
        self._cc["shown"] = None    # the boxes show the line's words again, not what was typed
        self._refresh_check()

    def _paint_line_edit(self):
        """Save Line Edits while the boxes differ from the line; Undo while either is edited.
        The caption of the box that goes in the file says so."""
        k = self._ccw
        i, line = self._shown_line()
        dirty = self._line_edit_dirty()
        k["edit_save"].configure(state="normal" if dirty else "disabled")
        k["edit_undo"].configure(state="normal" if dirty or (line and "before_edit" in line) else "disabled")
        use_new = line is not None and not (line["status"] == "corrected" and i in self._cc["rejected"])
        if self._retiming():
            used = line is not None and line["status"] != "dropped" and i not in self._cc["deleted"]
            k["cap_d_trans"].configure(text="WHISPER HEARD THEN", text_color=MUTED)
            k["d_trans"].configure(border_color=BORDER)
            source = "WHISPER'S LINE" if line and line["status"] == "filled" else "ONLINE WORDS"
            k["cap_d_new"].configure(text=source + ("   ·   GOES IN THE FILE" if used else ""),
                                     text_color=GREEN if used else MUTED)
            k["d_new"].configure(border_color=GREEN if used else BORDER)
            return
        for key, caption, used in (("d_trans", "TRANSCRIBED (WHISPER)", line is not None and not use_new),
                                   ("d_new", "CORRECTED (ONLINE WORDS)", use_new)):
            k["cap_" + key].configure(text=caption + ("   ·   GOES IN THE FILE" if used else ""),
                                      text_color=GREEN if used else MUTED)
            k[key].configure(border_color=GREEN if used else BORDER)

    def _ok_to_drop_check(self, action):
        if not self._check_unsaved():
            return True
        return messagebox.askyesno(action, "The cross-check's corrections haven't been saved.\n\n"
                                   f"{action} anyway, and lose them?", icon="warning", parent=self)

    def _set_check_file(self, kind, path):
        if path == self._cc[kind]:
            return True
        if not self._ok_to_drop_check("Choose another file"):
            return False
        self._cc.update({kind: path, "result": None, "rejected": set(), "deleted": set(), "saved": None, "out": None})
        self._ccw["summary"].configure(text="")
        self._ccw["saved"].configure(text="")
        self._fill_check_tree()
        self._refresh_check()
        return True

    def _browse_check_file(self, kind):
        current = self._cc[kind] or self._cc["trans"] or self._cc["online"]
        folder = os.path.dirname(current) if current else self._initial_dir()
        path = filedialog.askopenfilename(
            parent=self, initialdir=folder, filetypes=SRT_FILTERS,
            title="Open the transcribed SRT" if kind == "trans" else "Open the online SRT")
        if path:
            self._set_check_file(kind, os.path.normpath(path))
            self._ccw["found"].configure(text="")

    def _check_find_files(self):
        """With a film open and a file not chosen yet: the SRTs beside the film whose
        names start with its title. One with "Trans" in its name is the transcribed
        one; one without Trans, Corrected or Timed is the online one. Picked only
        when there's exactly one of a kind."""
        film = self._vid["path"]
        if not film or (self._cc["trans"] and self._cc["online"]):
            return
        folder = os.path.dirname(film)
        key = re.split(r"\s*[(\[]", os.path.splitext(os.path.basename(film))[0])[0].strip().lower()
        if not key:
            return
        try:
            srts = [os.path.join(folder, n) for n in sorted(os.listdir(folder))
                    if n.lower().endswith(".srt") and n.lower().startswith(key)]
        except OSError:
            return
        name = lambda p: os.path.basename(p)
        found = []
        trans = [p for p in srts if re.search(r"\btrans\b", name(p), re.I)]
        online = [p for p in srts if not re.search(r"\b(trans|corrected|timed|retimed)\b", name(p), re.I)]
        if not self._cc["trans"] and len(trans) == 1 and self._set_check_file("trans", trans[0]):
            found.append("the transcribed SRT")
        if not self._cc["online"] and len(online) == 1 and self._set_check_file("online", online[0]):
            found.append("the online SRT")
        if found:
            self._ccw["found"].configure(text=f"Found beside the film: {' and '.join(found)}. Check the names.")

    def _check_output(self):
        cc_ = self._cc
        if cc_["out"]:
            return cc_["out"]
        trans, film = cc_["trans"], self._vid["path"]
        if not trans:
            return None
        folder = os.path.dirname(film) if film else os.path.dirname(trans)
        name = os.path.basename(trans)
        word = "Retimed" if self._retiming() else "Corrected"
        if re.search(r"\bTrans\b", name):  # "Spotswood (1991) Trans [m3].srt" -> "... Corrected [m3].srt"
            new = re.sub(r"\bTrans\b", word, name, count=1)
        else:
            new = os.path.splitext(os.path.basename(film) if film else name)[0] + f" {word}.srt"
        return os.path.join(folder, new)

    def _choose_check_output(self):
        current = self._check_output()
        if not current:
            return
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".srt",
                                            title=f"Save the {'retimed' if self._retiming() else 'corrected'} SRT as",
                                            initialdir=os.path.dirname(current),
                                            initialfile=os.path.basename(current), filetypes=SRT_FILTERS)
        if path:
            self._cc["out"] = os.path.normpath(path)
            self._refresh_check()

    def _refresh_check(self):
        k, cc_ = getattr(self, "_ccw", None), self._cc
        if not k:
            return
        for kind in ("trans", "online"):
            path = cc_[kind]
            k[kind].configure(text=os.path.basename(path) if path else "(none)", text_color=TEXT if path else MUTED)
            k[kind + "_tip"].text = path or ""
        out = self._check_output()
        k["out"].configure(text=os.path.basename(out) if out else "")
        k["out_tip"].text = out or ""
        k["run"].configure(state="normal" if cc_["trans"] and cc_["online"] and not cc_["running"] else "disabled")
        k["save"].configure(state="normal" if cc_["result"] and not cc_["running"] else "disabled")
        self._paint_done(k["save"], bool(cc_["result"] and cc_["saved"]),
                         ("Save Retimed SRT", "✓  Retimed SRT Saved") if self._retiming() else
                         ("Save Corrected SRT", "✓  Corrected SRT Saved"))
        if cc_["saved"] and os.path.isfile(cc_["saved"]):
            k["open"].pack(side="right")
        else:
            k["open"].pack_forget()
        self._show_check_line()
        self._refresh_whisper()   # Use It in the Cross-check shows while it has another file

    def _run_check(self):
        cc_, k = self._cc, self._ccw
        if cc_["running"] or not (cc_["trans"] and cc_["online"]):
            return
        retime = self._retiming()
        if not self._ok_to_drop_check("Retime again" if retime else "Cross-check again"):
            return
        try:
            trans_text, online_text = read_srt_file(cc_["trans"]), read_srt_file(cc_["online"])
        except OSError as exc:
            messagebox.showerror("Cross-check", f"Couldn't read a file:\n\n{exc}", parent=self)
            return
        cc_.update({"running": True, "result": None, "rejected": set(), "deleted": set(), "saved": None, "trans_text": trans_text})
        k["bar"].start()
        k["summary"].configure(text="Matching the words...", text_color=TEXT)
        k["saved"].configure(text="")
        self._fill_check_tree()
        self._refresh_check()

        def worker():
            try:
                result = (rt.retime if retime else cc.cross_check)(online_text, trans_text)
            except Exception as exc:
                result = exc

            def finish():
                cc_["running"] = False
                k["bar"].stop()
                if isinstance(result, Exception):
                    k["summary"].configure(text=f"It didn't work: {result}", text_color=RED)
                elif retime:
                    self._show_retime_result(result)
                else:
                    cc_["result"] = result
                    lines = result["lines"]
                    marks = self._fix_result_music(lines)
                    count = {s: sum(1 for line in lines if line["status"] == s) for s in ("corrected", "same", "kept")}
                    k["summary"].configure(
                        text=f"{len(lines):,} transcribed lines:\n"
                             f"•  {count['corrected']:,} corrected\n"
                             f"•  {count['same']:,} the same in both\n"
                             f"•  {count['kept']:,} with no online match (Whisper's words kept)\n\n"
                             f"{result['left_out']:,} of the online file's {result['online_words']:,} words "
                             "were left out: no transcribed line is near them (often songs and sounds).\n\n"
                             + (f"{marks:,} garbled music marks (J' J\") put back as ♪.\n\n" if marks else "") +
                             "Check the corrections below, then save.", text_color=TEXT)
                    self._dev("cross-check", transcribed=cc_["trans"], online=cc_["online"], counts=count,
                              online_words=result["online_words"], left_out=result["left_out"],
                              transcribed_copy=self._devlog.keep_subtitles(cc_["trans"]),
                              online_copy=self._devlog.keep_subtitles(cc_["online"]))
                self._fill_check_tree()
                self._refresh_check()
            self._run_on_main(finish)
        threading.Thread(target=worker, daemon=True).start()

    @staticmethod
    def _fix_result_music(lines):
        """♪ for J' and J" in the words going in the file (Adrian, 29 Nov 2026). Returns how many."""
        if tm.count(line["new"] for line in lines) < tm.ENOUGH:
            return 0
        total = 0
        for line in lines:
            line["new"], found = tm.fix(line["new"])
            total += found
        return total

    def _show_retime_result(self, result):
        cc_, k = self._cc, self._ccw
        cc_["result"] = result
        marks = self._fix_result_music(result["lines"])
        count = {s: sum(1 for line in result["lines"] if line["status"] == s)
                 for s in ("retimed", "filled", "dropped")}
        shifts = [shift for _at, shift, _n in result["sections"]]
        rate = "" if abs(result["rate"] - 1) < 1e-6 else \
            f"The frame rate differed too: times scaled by {result['rate']:.5f}.\n"
        k["summary"].configure(
            text=f"{len(shifts):,} section{'s' if len(shifts) != 1 else ''}, moved by "
                 f"{min(shifts):+.1f} to {max(shifts):+.1f} seconds:\n"
                 f"•  {count['retimed']:,} of {result['online_lines']:,} online lines retimed\n"
                 f"•  {count['filled']:,} of Whisper's lines filling gaps (amber)\n"
                 f"•  {count['dropped']:,} online lines left out: no place found (grey)\n"
                 + (f"•  {marks:,} garbled music marks (J' J\") put back as ♪\n" if marks else "") + "\n"
                 + rate + "The Moved column shows each section (▶ where one starts). Check, then save.",
            text_color=TEXT)
        self._dev("retime online", transcribed=cc_["trans"], online=cc_["online"], counts=count,
                  rate=result["rate"], matches=result["matches"],
                  sections=[[round(at, 1), round(shift, 2), n] for at, shift, n in result["sections"]],
                  transcribed_copy=self._devlog.keep_subtitles(cc_["trans"]),
                  online_copy=self._devlog.keep_subtitles(cc_["online"]))

    def _retime_row_values(self, i, line):
        one = lambda text: text.replace("\n", " / ")
        gone, left_out = i in self._cc["deleted"], line["status"] == "dropped"
        mark = "✕" if gone or left_out else "✓"
        number = f"{i + 1:,}"
        moved = ""
        if line["status"] == "retimed":
            lines = self._cc["result"]["lines"]
            before = next((x for x in reversed(lines[:i]) if x["status"] == "retimed"), None)
            starts = before is None or abs(before["shift"] - line["shift"]) >= 0.05
            moved = ("▶ " if starts else "") + f"{line['shift']:+.1f} s"
        elif line["status"] == "filled":
            moved = "Whisper"
        time_ = "left out" if left_out else srt_stamp(line["start"])[:8]
        tags = []
        if gone:
            tags.append("deleted")
        elif "before_edit" in line:
            tags.append("edited")
            number = "✎ " + number
        elif left_out:
            tags.append("off")
        elif line["status"] == "filled":
            tags.append("kept")
        return (mark, number, time_, moved, one(line["trans"]), one(line["new"])), tags

    def _set_check_filter(self, label):
        filters = self._RETIME_FILTERS if self._retiming() else self._CHECK_FILTERS
        self._cc["filter"] = filters.get(label, "all" if self._retiming() else "corrected")
        self._fill_check_tree()

    def _check_row_values(self, i, line):
        if self._retiming():
            return self._retime_row_values(i, line)
        used = line["status"] == "corrected" and i not in self._cc["rejected"]
        mark = ("✓" if used else "✗") if line["status"] == "corrected" else ""
        one = lambda text: text.replace("\n", " / ")
        tags = []
        number = f"{i + 1:,}"
        if i in self._cc["deleted"]:
            return ("✕", "✕ " + number, srt_stamp(line["start"])[:8], "", one(line["trans"]),
                    one(line["new"])), ["deleted"]
        # Edited by hand (4 Nov 2026): its own blue in place of the amber or grey, which hid it.
        if "before_edit" in line:
            tags.append("edited_off" if line["status"] == "corrected" and not used else "edited")
            number = "✎ " + number
        elif line["status"] == "kept":
            tags.append("kept")
        elif line["status"] == "corrected" and not used:
            tags.append("off")
        return (mark, number, srt_stamp(line["start"])[:8], "", one(line["trans"]), one(line["new"])), tags

    def _fill_check_tree(self):
        self._commit_line_edit(quiet=True)
        k, cc_ = self._ccw, self._cc
        tree = k["tree"]
        tree.delete(*tree.get_children())
        result = cc_["result"]
        if not result:
            k["count"].configure(text="")
            return
        want = cc_["filter"]
        shown = 0
        for i, line in enumerate(result["lines"]):
            if want != "all" and line["status"] != want:
                continue
            values, tags = self._check_row_values(i, line)
            tree.insert("", "end", iid=str(i), values=values, tags=tags + (["odd"] if shown % 2 else []))
            shown += 1
        self._fill_check_count()
        children = tree.get_children()
        if children:
            tree.selection_set(children[0])
            tree.see(children[0])

    def _selected_check_line(self):
        sel = self._ccw["tree"].selection()
        if not sel or not self._cc["result"]:
            return None, None
        i = int(sel[0])
        return i, self._cc["result"]["lines"][i]

    def _show_check_line(self):
        k = self._ccw
        self._commit_line_edit(quiet=True)  # words typed for the line shown before are kept
        i, line = self._selected_check_line()
        if self._cc.get("shown") != (self._cc["result"], i) or not self._line_edit_dirty():
            for key, field in (("d_trans", "trans"), ("d_new", "new")):
                k[key].configure(state="normal")
                k[key].delete("1.0", "end")
                k[key].insert("1.0", line[field] if line else "")
                usable = line is not None and not (self._retiming() and
                                                   (key == "d_trans" or line["status"] == "dropped"))
                k[key].configure(state="normal" if usable else "disabled")
        self._cc["shown"] = (self._cc["result"], i) if line else None
        self._paint_line_edit()
        k["line_note"].configure(text_color=MUTED)
        k["hear"].configure(state="normal" if line and self._vid["path"] and self._vid["audio"] else "disabled")
        self._paint_check_delete()
        if line is None:
            k["toggle"].configure(state="disabled")
            k["line_note"].configure(text="")
            return
        stamp = f"Line {i + 1:,}   {srt_stamp(line['start'])} → {srt_stamp(line['end'])}"
        if self._retiming() and line["status"] == "dropped":
            k["toggle"].configure(state="disabled")
            k["hear"].configure(state="disabled")
            k["line_note"].configure(text=f"Line {i + 1:,}   ·   left out: no place found for it in this copy "
                                          f"(it was at {srt_stamp(line['was'])[:8]} in the online file)")
            return
        if i in self._cc["deleted"]:
            k["toggle"].configure(state="disabled")
            k["line_note"].configure(text=stamp + "   ·   deleted: it won't be in the saved SRT")
        elif self._retiming():
            k["toggle"].configure(state="disabled")
            k["line_note"].configure(text=stamp + ("   ·   Whisper's line: the online file has nothing here"
                                                   if line["status"] == "filled" else
                                                   f"   ·   moved {line['shift']:+.1f} s from "
                                                   f"{srt_stamp(line['was'])[:8]}"))
        elif line["status"] == "corrected":
            used = i not in self._cc["rejected"]
            k["toggle"].configure(state="normal", text="Don't Use This Correction" if used else "Use This Correction")
            k["line_note"].configure(text=stamp + ("" if used else "   ·   keeping the transcribed words"))
        else:
            k["toggle"].configure(state="disabled")
            k["line_note"].configure(text=stamp + ("   ·   nothing online matched it" if line["status"] == "kept"
                                                   else "   ·   the same in both"))
        if "before_edit" in line:
            k["line_note"].configure(text=k["line_note"].cget("text") + "   ·   edited")
        if not self._vid["path"]:
            k["line_note"].configure(text=k["line_note"].cget("text") + "   ·   open the film to hear it")

    def _toggle_correction(self):
        i, line = self._selected_check_line()
        if line is None or line["status"] != "corrected":
            return
        rejected = self._cc["rejected"]
        rejected.symmetric_difference_update({i})
        self._cc["saved"] = None
        values, tags = self._check_row_values(i, line)
        tree = self._ccw["tree"]
        odd = "odd" in tree.item(str(i), "tags")
        tree.item(str(i), values=values, tags=tags + (["odd"] if odd else []))
        self._fill_check_count()
        self._refresh_check()

    def _paint_check_delete(self):
        """Delete This Caption, or Restore This Caption on a line already deleted (short on a narrow window)."""
        k = self._ccw
        i, line = self._selected_check_line()
        gone = line is not None and i in self._cc["deleted"]
        usable = line is not None and not (self._retiming() and line["status"] == "dropped")
        k["delete"].configure(state="normal" if usable else "disabled",
                              text=("Restore" if gone else "Delete") if k.get("compact") else
                              ("Restore This Caption" if gone else "Delete This Caption"),
                              width=80 if k.get("compact") else 160)

    def _delete_check_line(self):
        """Leave the chosen caption out of the saved SRT, or put it back (Adrian, 9 Nov 2026: Whisper
        invents captions over music). Then on to the next, so a run of them goes from the keyboard."""
        self._commit_line_edit(quiet=True)
        i, line = self._selected_check_line()
        if line is None or (self._retiming() and line["status"] == "dropped"):
            return
        deleted, tree = self._cc["deleted"], self._ccw["tree"]
        gone = i not in deleted
        deleted.symmetric_difference_update({i})
        self._cc["saved"] = None
        self._dev("delete cross-check line" if gone else "restore cross-check line", line=i + 1, words=line["trans"])
        self._redraw_check_row(i)
        following = tree.next(str(i)) if gone else ""
        if following:
            tree.selection_set(following)
            tree.see(following)
        self._show_check_line()
        self._refresh_check()

    def _fill_check_count(self):
        k, cc_ = self._ccw, self._cc
        result = cc_["result"]
        if not result:
            k["count"].configure(text="")
            return
        if self._retiming():
            going = sum(1 for i, line in enumerate(result["lines"])
                        if line["status"] != "dropped" and i not in cc_["deleted"])
            shown = len(k["tree"].get_children())
            gap = "\n" if k.get("compact") else "   ·   "
            k["count"].configure(text=f"{shown:,} shown{gap}{going:,} lines go in the file"
                                      + self._edited_count_words())
            return
        used = sum(1 for i, line in enumerate(result["lines"])
                   if line["status"] == "corrected" and i not in cc_["rejected"] and i not in cc_["deleted"])
        total = sum(1 for i, line in enumerate(result["lines"]) if line["status"] == "corrected" and i not in cc_["deleted"])
        shown = len(k["tree"].get_children())
        if k.get("compact"):    # a narrow window: two short lines
            k["count"].configure(text=f"{used:,} of {total:,} used\n{shown:,} shown"
                                      + self._edited_count_words())
        else:
            k["count"].configure(text=f"{shown:,} shown   ·   {used:,} of {total:,} corrections used"
                                      + self._edited_count_words())

    def _edited_count_words(self):
        edited = sum(1 for line in self._cc["result"]["lines"] if "before_edit" in line)
        gone = len(self._cc["deleted"])
        return (f"   ·   {edited:,} edited" if edited else "") + (f"   ·   {gone:,} deleted" if gone else "")

    def _use_all_corrections(self):
        if not self._cc["result"] or self._retiming():
            return
        self._cc["rejected"] = set()     # (deleted captions stay deleted)
        self._cc["saved"] = None
        sel = self._ccw["tree"].selection()
        self._fill_check_tree()
        if sel and self._ccw["tree"].exists(sel[0]):
            self._ccw["tree"].selection_set(sel[0])
            self._ccw["tree"].see(sel[0])
        self._refresh_check()

    def _stop_line_sound(self):
        if self._line_sound is not None:
            self._line_sound.stop()
            self._line_sound = None

    def _hear_line(self):
        """Play the selected line's sound from the film (a little either side of it)."""
        _i, line = self._selected_check_line()
        if line is not None:
            self._play_moment(line["start"], line["end"])

    def _play_moment(self, start, end):
        """Play the film's sound from `start` to `end` (seconds), a little either side.
        Used by Listen to This Line in the Cross-check and in Edit the Words."""
        if not self._vid["path"] or not self._vid["audio"] or not self._ffmpeg_path:
            return
        self._stop_line_sound()
        self._stop_playback(grab=False)
        start = max(0.0, start - 0.3)
        length = end + 0.4 - start
        cmd = [self._ffmpeg_path, "-hide_banner", "-v", "error", "-ss", f"{start:.3f}", "-i", self._vid["path"],
               "-t", f"{length:.3f}", "-map", "0:a:0", "-vn", "-sn", "-dn", "-af", ts.KEEP_TIME,
               "-ac", "2", "-ar", str(SoundStream.RATE), "-f", "s16le", "-"]
        try:
            self._line_sound = SoundStream(cmd)
            self._line_sound.go()
        except Exception:
            self._line_sound = None

    def _save_check(self):
        cc_ = self._cc
        result = cc_["result"]
        if not result:
            return
        if self._line_edit_dirty() and not self._commit_line_edit():
            return  # a box left empty: the note says so
        out = self._check_output()
        if self._retiming():
            self._save_retimed(out)
            return
        if os.path.exists(out) and not messagebox.askyesno(
                "Save Corrected SRT", f"{os.path.basename(out)} is there already.\n\nReplace it?",
                icon="warning", parent=self):
            return
        rejected, deleted = cc_["rejected"], cc_["deleted"]
        text = cc.build_corrected(result["lines"], lambda i: i not in rejected, deleted)
        # Adrian's check: every "-->" line identical to the transcribed file's, less those deleted.
        problem = cc.check_time_codes(cc_["trans_text"], text, deleted)
        if problem:
            messagebox.showerror("Save Corrected SRT", "Not saved: the time codes don't match the transcribed "
                                 f"file, and they must.\n\n{problem}", parent=self)
            return
        try:
            with open(out, "w", encoding="utf-8", newline="") as fh:
                fh.write(text)
        except OSError as exc:
            messagebox.showerror("Save Corrected SRT", f"Couldn't save the file:\n\n{exc}", parent=self)
            return
        cc_["saved"] = out
        used = sum(1 for i, line in enumerate(result["lines"])
                   if line["status"] == "corrected" and i not in rejected and i not in deleted)
        edited = sum(1 for line in result["lines"] if "before_edit" in line)
        self._dev("save cross-check", saved=out, corrections_used=used, not_used=len(rejected), lines_deleted=len(deleted),
                  lines_edited=edited, saved_copy=self._devlog.keep_subtitles(out))
        self._ccw["saved"].configure(
            text=f"Saved {os.path.basename(out)}: {used:,} corrections used"
                 + (f", {edited:,} lines edited by hand" if edited else "")
                 + (f", {len(deleted):,} captions deleted" if deleted else "") + ".\n"
                 +
                 f"Checked: all {len(result['lines']) - len(deleted):,} time codes are identical to the transcribed file.",
            text_color=GREEN)
        self._refresh_check()

    def _save_retimed(self, out):
        cc_ = self._cc
        result, deleted = cc_["result"], cc_["deleted"]
        if os.path.normcase(out) in (os.path.normcase(cc_["online"]), os.path.normcase(cc_["trans"])):
            messagebox.showerror("Save Retimed SRT", "Choose another name: that is one of the two files it "
                                 "was made from.", parent=self)
            return
        if os.path.exists(out) and not messagebox.askyesno(
                "Save Retimed SRT", f"{os.path.basename(out)} is there already.\n\nReplace it?",
                icon="warning", parent=self):
            return
        try:
            with open(out, "w", encoding="utf-8-sig", newline="") as fh:
                fh.write(rt.build_retimed(result["lines"], deleted))
        except OSError as exc:
            messagebox.showerror("Save Retimed SRT", f"Couldn't save the file:\n\n{exc}", parent=self)
            return
        cc_["saved"] = out
        going = [line for i, line in enumerate(result["lines"]) if line["status"] != "dropped" and i not in deleted]
        filled = sum(1 for line in going if line["status"] == "filled")
        edited = sum(1 for line in result["lines"] if "before_edit" in line)
        self._dev("save retimed", saved=out, lines=len(going), filled=filled, lines_deleted=len(deleted),
                  lines_edited=edited, saved_copy=self._devlog.keep_subtitles(out))
        self._ccw["saved"].configure(
            text=f"Saved {os.path.basename(out)}: {len(going):,} lines, {filled:,} of them Whisper's"
                 + (f", {edited:,} edited by hand" if edited else "")
                 + (f", {len(deleted):,} deleted" if deleted else "") + ".\n"
                 "The online file is unchanged.", text_color=GREEN)
        self._refresh_check()

    def _open_check_result(self):
        path = self._cc["saved"]
        if not path or not os.path.isfile(path):
            return
        if self._subs["path"] != path:
            self._open_subtitles(path)
        if self._subs["path"] == path:
            self._set_workspace(self._DRIFT)

    # ---- the Subtitle Converter (Adrian, 31 Oct 2026) ----
    # Any text subtitle format to any other (toolbox_convert.py). Blu-ray (.sup)
    # pictures are read with Windows OCR (toolbox_ocr.py, 1 Nov 2026), and DVD ones too,
    # a film's tracks or a .idx/.sub (11 Nov 2026). No picture format is ever an output.

    _CONVERT_FILTERS = [("Subtitle files", " ".join("*" + e for e in list(tc.READ_EXTS) + [".sup"])),
                        ("Blu-ray subtitles (OCR)", "*.sup"), ("DVD subtitles (OCR)", "*.idx *.sub"),
                        ("All files", "*.*")]
    _PGS_CODECS = {"hdmv_pgs_subtitle", "pgssub"}

    def _build_convert_workspace(self, parent):
        left = ctk.CTkFrame(parent, fg_color="transparent", width=460)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        _card, body = jj.card(left, "Subtitle Converter", fill="both", expand=True)
        ctk.CTkLabel(body, text="Converts subtitle files from one format to another: SRT, ASS, SSA, WebVTT, "
                                "TTML, SAMI, MicroDVD and MPL2.\n\n"
                                "•  The original files aren't changed.\n"
                                "•  Blu-ray subtitles (.sup) are pictures: their words are read with OCR, "
                                "keeping each picture's times. Italics aren't read.\n"
                                "•  DVD subtitles (VobSub, from a film or a .idx/.sub) are read with OCR "
                                "too, keeping each picture's times.\n"
                                "•  Pictures are never written: SUP isn't an output.",
                     anchor="w", justify="left", wraplength=420, text_color=MUTED,
                     font=ctk.CTkFont(size=12)).pack(fill="x")
        v = self._cvw = {}
        self._conv = {"items": [], "folder": None, "running": False, "stop": False}

        ctk.CTkLabel(body, text="FILES", anchor="w", text_color=MUTED,
                     font=ctk.CTkFont(size=10, weight="bold")).pack(fill="x", pady=(12, 0))
        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", pady=(2, 0))
        btn = ctk.CTkButton(row, text="Add Files...", width=130, height=30, command=self._browse_convert_files)
        btn.pack(side="left")
        CTkToolTip(btn, "Choose subtitle files to convert (or drop them on the list)")
        v["from_film"] = ctk.CTkButton(row, text="Add From the Film", width=160, height=30,
                                       command=self._add_film_tracks)
        v["from_film"].pack(side="left", padx=(8, 0))
        CTkToolTip(v["from_film"], "Add the subtitle tracks inside the open film")

        ctk.CTkLabel(body, text="CONVERT TO", anchor="w", text_color=MUTED,
                     font=ctk.CTkFont(size=10, weight="bold")).pack(fill="x", pady=(14, 0))
        v["format"], _m, _r = self._whisper_option(
            body, "Format:", tc.WRITE_FORMATS, "convert_format", "SRT  (.srt)",
            "The format to save in", command=self._refresh_convert)
        v["keeps"] = ctk.CTkLabel(body, text="", anchor="w", text_color=MUTED, font=ctk.CTkFont(size=11))
        v["keeps"].pack(fill="x", padx=(130, 0))
        v["ass_style"], v["ass_menu"], _r = self._whisper_option(
            body, "ASS style:", tc.ASS_STYLES, "convert_ass_style", "Toolbox default",
            "For ASS and SSA only.\n"
            "'Toolbox default': white Arial with a black outline and a soft shadow, near the bottom.\n"
            "'No style': plain white Arial, so the player chooses the look.\n"
            "ASS and SSA files keep their own styles.")
        v["fps"], v["fps_menu"], _r = self._whisper_option(
            body, "Frame rate:", ["From the film"] + list(tc.FRAME_RATES), "convert_fps", "From the film",
            "MicroDVD counts in frames, so it needs the film's frame rate.\n"
            "'From the film' uses the open film's (23.976 if no film is open).")
        self._ocr_langs = {name: tag for tag, name in tocr.available_languages()}
        default = next((n for n, t in self._ocr_langs.items() if t == "en-US"),
                       next(iter(self._ocr_langs), "None installed"))
        v["ocr_lang"], v["ocr_menu"], _r = self._whisper_option(
            body, "OCR language:", list(self._ocr_langs) or ["None installed"], "convert_ocr_lang", default,
            "For picture subtitles only (Blu-ray and DVD): the language of their words.\n"
            "These are the OCR languages installed in Windows. More can be added in Windows Settings,\n"
            "Time & language, Language & region (a language's optional features).")

        ctk.CTkLabel(body, text="SAVED IN", anchor="w", text_color=MUTED,
                     font=ctk.CTkFont(size=10, weight="bold")).pack(fill="x", pady=(14, 0))
        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x")
        btn = ctk.CTkButton(row, text="Change...", width=80, height=26, font=ctk.CTkFont(size=12),
                            command=self._choose_convert_folder)
        btn.pack(side="right")
        CTkToolTip(btn, "Save the new files in another folder. Cancel to save them beside each file again.")
        v["folder"] = ctk.CTkLabel(row, text="Beside each file", anchor="w", font=ctk.CTkFont(size=12))
        v["folder"].pack(side="left", fill="x", expand=True, padx=(0, 6))
        v["folder_tip"] = CTkToolTip(v["folder"], "")

        buttons = ctk.CTkFrame(body, fg_color="transparent")
        buttons.pack(fill="x", pady=(16, 0))
        v["run"] = jj.AccentButton(buttons, text="Convert", command=self._run_convert)
        v["run"].pack(side="left", fill="x", expand=True, padx=(0, 6))
        CTkToolTip(v["run"], "Convert every file in the list")
        v["abort"] = jj.AccentButton(buttons, text="Abort", width=110, kind="danger", state="disabled",
                                     command=self._abort_convert)
        v["abort"].pack(side="left")
        CTkToolTip(v["abort"], "Stop after the picture being read (files already converted are kept)")
        v["bar"] = jj.ActivityBar(body)
        v["bar"].set(0)
        v["bar"].pack(fill="x", pady=(8, 4))
        v["status"] = ctk.CTkLabel(body, text="", anchor="w", justify="left", wraplength=420,
                                   font=ctk.CTkFont(size=12))
        v["status"].pack(fill="x")

        _card, body = jj.card(parent, "Files to convert", side="left", fill="both", expand=True, padx=(10, 0))
        top = ctk.CTkFrame(body, fg_color="transparent")
        top.pack(fill="x", pady=(0, 8))
        v["count"] = ctk.CTkLabel(top, text="", text_color=MUTED, font=ctk.CTkFont(size=12))
        v["count"].pack(side="left")
        btn = ctk.CTkButton(top, text="Clear", width=80, height=28, font=ctk.CTkFont(size=12),
                            command=self._clear_convert)
        btn.pack(side="right")
        CTkToolTip(btn, "Empty the list")
        btn = ctk.CTkButton(top, text="Remove", width=80, height=28, font=ctk.CTkFont(size=12),
                            command=self._remove_convert)
        btn.pack(side="right", padx=(0, 8))
        CTkToolTip(btn, "Take the selected files out of the list  (Delete)")
        table = ctk.CTkFrame(body, fg_color=INSET, corner_radius=8, border_width=1, border_color=BORDER)
        table.pack(fill="both", expand=True)
        tree = ttk.Treeview(table, columns=("file", "kind", "result"), show="headings",
                            style="Review.Treeview", selectmode="extended")
        for col, text, width, stretch in (("file", "File", 320, True), ("kind", "Format", 110, False),
                                          ("result", "Result", 360, True)):
            tree.heading(col, text=text, anchor="w")
            tree.column(col, width=width, minwidth=width if not stretch else 160, stretch=stretch, anchor="w")
        tree.tag_configure("done", foreground=GREEN)
        tree.tag_configure("lost", foreground=AMBER)
        tree.tag_configure("fail", foreground=RED)
        tree.tag_configure("odd", background="#121a31")
        scroll = ctk.CTkScrollbar(table, command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y", padx=(0, 2), pady=2)
        tree.pack(side="left", fill="both", expand=True, padx=(2, 0), pady=2)
        tree.bind("<Delete>", lambda _e: self._remove_convert())
        v["tree"] = tree
        v["empty"] = ctk.CTkLabel(table, text="Add subtitle files, or drop them here.", text_color=MUTED,
                                  fg_color=INSET, font=ctk.CTkFont(size=13))
        if self._dnd_ok:
            for widget in (tree, v["empty"]):
                widget.drop_target_register(DND_FILES)
                widget.dnd_bind("<<Drop>>", self._on_convert_drop)
        self._fill_convert_tree()

    def _browse_convert_files(self):
        paths = filedialog.askopenfilenames(parent=self, title="Add Subtitle Files", initialdir=self._initial_dir(),
                                            filetypes=self._CONVERT_FILTERS)
        self._add_convert_files([os.path.normpath(p) for p in paths])

    def _on_convert_drop(self, event):
        self._add_convert_files([os.path.normpath(p) for p in self.tk.splitlist(event.data)])

    def _add_convert_files(self, paths):
        if self._conv["running"]:
            return
        known = {os.path.normcase(i["path"]) for i in self._conv["items"] if not i.get("track")}
        refused = []
        for path in paths:
            if os.path.isdir(path) or os.path.normcase(path) in known:
                continue
            kind = tc.read_kind(path)
            if kind is None:
                refused.append(os.path.basename(path))
                continue
            known.add(os.path.normcase(path))
            picture = kind not in tc.OCR_KINDS and kind in tc.PICTURE_EXTS.values()
            self._conv["items"].append({"path": path, "kind": "Pictures" if picture else kind,
                                        "tag": "fail" if picture else "",
                                        "result": f"{kind}: pictures, can't be converted yet" if picture else ""})
        if paths:
            self._remember_folder(paths[0])
        self._cvw["status"].configure(
            text=(f"Not subtitle files: {', '.join(refused)}" if refused else ""), text_color=AMBER)
        self._fill_convert_tree()

    def _add_film_tracks(self):
        if self._conv["running"]:
            return
        film = self._vid["path"]
        info = self._probe(film) if film else None
        streams = info[3] if info else []
        added = pictures = 0
        for n, s in enumerate(streams):
            if any(i.get("track") == (film, n) for i in self._conv["items"]):
                continue
            codec = s.get("codec_name")
            tags = {k.lower(): val for k, val in (s.get("tags") or {}).items()}
            lang = tags.get("language", "")
            name = tags.get("title") or self._LANGUAGE_NAMES.get(lang, lang.upper()) or f"Track {n + 1}"
            item = {"path": film, "track": (film, n), "codec": codec, "name": name}
            if codec in self._TEXT_SUBS:
                item.update(kind="In the film", result="", tag="")
                added += 1
            elif codec in self._PGS_CODECS:
                item.update(kind=tc.OCR_KIND, result="", tag="")
                added += 1
            elif codec == "dvd_subtitle":       # read with OCR too (11 Nov 2026)
                item.update(kind=tc.DVD_KIND, result="", tag="")
                added += 1
            else:
                item.update(kind="Pictures", result="Pictures of a kind that can't be read", tag="fail")
                pictures += 1
            self._conv["items"].append(item)
        if not film:
            text, colour = "Open a film first (Ctrl+O).", AMBER
        elif not streams:
            text, colour = "The film has no subtitle tracks.", AMBER
        elif not added and not pictures:
            text, colour = "The film's tracks are in the list already.", MUTED
        else:
            text = f"Added {added} track{'s' if added != 1 else ''} from the film."
            if pictures:
                text += f" {pictures} {'is' if pictures == 1 else 'are'} pictures of a kind that can't be read."
            colour = AMBER if pictures else MUTED
        self._cvw["status"].configure(text=text, text_color=colour)
        self._fill_convert_tree()

    def _remove_convert(self):
        if self._conv["running"]:
            return
        gone = {int(i) for i in self._cvw["tree"].selection()}
        self._conv["items"] = [it for n, it in enumerate(self._conv["items"]) if n not in gone]
        self._fill_convert_tree()

    def _clear_convert(self):
        if self._conv["running"]:
            return
        self._conv["items"] = []
        self._cvw["status"].configure(text="")
        self._fill_convert_tree()

    def _choose_convert_folder(self):
        folder = filedialog.askdirectory(parent=self, title="Save the New Files In",
                                         initialdir=self._conv["folder"] or self._initial_dir())
        self._conv["folder"] = os.path.normpath(folder) if folder else None
        self._refresh_convert()

    def _fill_convert_tree(self):
        tree = self._cvw["tree"]
        tree.delete(*tree.get_children())
        for n, item in enumerate(self._conv["items"]):
            name = os.path.basename(item["path"])
            if item.get("track"):
                name += f"  ({item['name']})"
            tags = tuple(t for t in (item["tag"], "odd" if n % 2 else "") if t)
            tree.insert("", "end", iid=str(n), values=(name, item["kind"], item["result"]), tags=tags)
        if self._conv["items"]:
            self._cvw["empty"].place_forget()
        else:
            self._cvw["empty"].place(relx=0.5, rely=0.4, anchor="center")
        self._refresh_convert()

    def _convert_fps(self):
        choice = self._cvw["fps"].get()
        if choice == "From the film":
            return round(self._vid["fps"], 3) if self._vid["path"] else 23.976
        return float(choice)

    def _refresh_convert(self):
        v = self._cvw
        fmt, _ext, keeps = tc.WRITE_FORMATS.get(v["format"].get(), tc.WRITE_FORMATS["SRT  (.srt)"])
        v["keeps"].configure(text="Keeps: " + keeps)
        v["ass_menu"].configure(state="normal" if fmt in ("ass", "ssa") else "disabled")
        reads_frames = any(i["kind"] == "MicroDVD" for i in self._conv["items"])
        v["fps_menu"].configure(state="normal" if fmt == "microdvd" or reads_frames else "disabled")
        reads_pictures = any(i["kind"] in tc.OCR_KINDS for i in self._conv["items"])
        v["ocr_menu"].configure(state="normal" if reads_pictures and self._ocr_langs else "disabled")
        folder = self._conv["folder"]
        v["folder"].configure(text=(os.path.basename(folder) or folder) if folder else "Beside each file")
        v["folder_tip"].text = (folder + "\n" if folder else "") + "Same name, new extension. A file is never " \
            "written over: \"Converted\" is added to the name instead."
        count = len(self._conv["items"])
        todo = sum(1 for i in self._conv["items"] if i["kind"] != "Pictures")
        v["count"].configure(text=f"{count} file{'s' if count != 1 else ''}" if count else "")
        running = self._conv["running"]
        v["run"].configure(state="normal" if todo and not running else "disabled",
                           text="Converting..." if running else "Convert")
        v["abort"].configure(state="normal" if running and not self._conv["stop"] else "disabled")
        v["from_film"].configure(state="normal" if self._vid["path"] and not running else "disabled")

    def _run_convert(self):
        if self._conv["running"]:
            return
        v = self._cvw
        name = v["format"].get()
        fmt, ext, _keeps = tc.WRITE_FORMATS[name]
        style, fps, folder = v["ass_style"].get(), self._convert_fps(), self._conv["folder"]
        language = self._ocr_langs.get(v["ocr_lang"].get(), "en-US")
        items = [i for i in self._conv["items"] if i["kind"] != "Pictures"]
        for item in items:
            item["result"], item["tag"] = "", ""
        self._conv["running"] = True
        self._conv["stop"] = False
        self._fill_convert_tree()
        v["bar"].set(0)
        v["status"].configure(text=f"Converting to {name.split('  ')[0]}...", text_color=MUTED)
        ffmpeg = self._ffmpeg_path

        def worker():
            done = failed = 0
            for n, item in enumerate(items):
                if self._conv["stop"]:
                    break
                try:
                    if item["kind"] in tc.OCR_KINDS:
                        subs, source = self._ocr_item(item, n, len(items), ffmpeg, language)
                        if subs is None:
                            item["result"], item["tag"] = "Aborted", "fail"
                            break
                    elif item.get("track"):
                        if not ffmpeg:
                            raise tc.ConvertError("FFmpeg wasn't found, so the film's tracks can't be read.")
                        subs = tc.load_track(ffmpeg, item["path"], item["track"][1], item["codec"],
                                             SUBPROCESS_WINDOW_KWARGS)
                        source = tw.tagged_name(item["path"], item["name"], ".track")  # "Film English [m3]"
                    else:
                        subs = tc.load(item["path"], fps=fps)
                        source = item["path"]
                    out = tc.out_name(source, ext, folder)
                    tc.save(subs, out, fmt, ass_style=style, fps=fps)
                    lost = tc.losses(subs, fmt)
                    item["result"] = f"✓  {os.path.basename(out)}  ({len(subs.events):,} lines" + \
                        (", read by OCR)" if item["kind"] in tc.OCR_KINDS else ")") + \
                        (f"   Left out: {', '.join(lost)}" if lost else "")
                    item["tag"] = "lost" if lost and fmt != "text" else "done"
                    done += 1
                except (tc.ConvertError, tocr.OcrError) as exc:
                    item["result"], item["tag"] = str(exc), "fail"
                    failed += 1
                share = (n + 1) / len(items)
                self._run_on_main(lambda share=share: (v["bar"].set(share), self._fill_convert_tree()))

            def finish():
                self._conv["running"] = False
                text = f"Converted {done} file{'s' if done != 1 else ''}"
                text += f", saved in {folder}." if folder else ", saved beside each one."
                if self._conv["stop"]:
                    text = "Aborted. " + text if done else "Aborted."
                if failed:
                    text += f"\n{failed} couldn't be converted: see the list."
                v["status"].configure(text=text, text_color=AMBER if failed or self._conv["stop"] else GREEN)
                self._dev("convert", format=fmt, aborted=self._conv["stop"],
                          items=[{"path": i["path"], "kind": i.get("kind"), "result": i.get("result")}
                                 for i in self._conv["items"]],
                          copies=[self._devlog.keep_subtitles(i["path"]) for i in self._conv["items"]
                                  if "track" not in i and i.get("kind") not in tc.OCR_KINDS
                                  and os.path.splitext(i["path"])[1].lower() not in VIDEO_EXTS + (".sup",)])
                self._conv["stop"] = False
                self._fill_convert_tree()
            self._run_on_main(finish)
        threading.Thread(target=worker, daemon=True).start()

    def _ocr_item(self, item, n, count, ffmpeg, language):
        """(subs, name to save under) for a Blu-ray .sup, a DVD .idx/.sub, or a film's Blu-ray
        or DVD track, read with OCR (on the converter's thread); subs is None if Abort was pressed."""
        v = self._cvw

        def progress(done, total):
            text = f"Reading the words in picture {done:,} of {total:,}..."
            share = (n + done / total) / count
            self._run_on_main(lambda: (v["bar"].set(share), v["status"].configure(text=text, text_color=MUTED)))
        stop = lambda: self._conv["stop"]
        if item["kind"] == tc.DVD_KIND:
            return self._ocr_dvd_item(item, progress, stop, language)
        self._run_on_main(lambda: v["status"].configure(text="Opening the Blu-ray pictures...", text_color=MUTED))
        if not item.get("track"):
            return tocr.ocr_file(item["path"], language, progress, stop), item["path"]
        if not ffmpeg:
            raise tc.ConvertError("FFmpeg wasn't found, so the film's tracks can't be read.")
        self._run_on_main(lambda: v["status"].configure(text="Copying the Blu-ray subtitles out of the film...",
                                                        text_color=MUTED))
        fd, sup = tempfile.mkstemp(suffix=".sup", prefix="toolbox_")
        os.close(fd)
        try:
            tocr.extract_track(ffmpeg, item["path"], item["track"][1], sup, SUBPROCESS_WINDOW_KWARGS)
            subs = tocr.ocr_file(sup, language, progress, stop)
        finally:
            try:
                os.remove(sup)
            except OSError:
                pass
        return subs, tw.tagged_name(item["path"], item["name"], ".track")

    def _ocr_dvd_item(self, item, progress, stop, language):
        """A DVD subtitle track (in a film, or a .idx/.sub pair) read with OCR (11 Nov 2026).
        ffprobe reads the pictures straight out of the film: about 15 s for a whole DVD film."""
        v = self._cvw
        if not self._ffprobe_path:
            raise tc.ConvertError("ffprobe wasn't found, so DVD subtitles can't be read.")
        path, number = item["path"], (item["track"][1] if item.get("track") else 0)
        if not item.get("track") and path.lower().endswith(".sub"):
            idx = os.path.splitext(path)[0] + ".idx"
            path = idx if os.path.isfile(idx) else path     # the .idx has the times right
        where = "the film" if item.get("track") else os.path.basename(path)
        self._run_on_main(lambda: v["status"].configure(text=f"Reading the DVD subtitle pictures out of {where}...",
                                                        text_color=MUTED))
        subs = tocr.ocr_dvd(self._ffprobe_path, path, number, language, progress, stop,
                            deep=deep_look(path), run_kwargs=SUBPROCESS_WINDOW_KWARGS)
        name = tw.tagged_name(item["path"], item["name"], ".track") if item.get("track") else item["path"]
        return subs, name

    def _abort_convert(self):
        if self._conv["running"]:
            self._conv["stop"] = True
            self._cvw["status"].configure(text="Stopping...", text_color=AMBER)
            self._refresh_convert()

    def _bind_keys(self):
        def key(fn):
            def handler(_event):
                if self._typing() or self._workspace not in self._PREVIEW_WORKSPACES:
                    return None
                fn()
                return "break"
            return handler

        self.bind("<space>", key(self._toggle_playback))
        self.bind("<Left>", key(lambda: self._step_time(-1)))   # the arrow keys, not , and . (Adrian, 31 Oct 2026)
        self.bind("<Right>", key(lambda: self._step_time(1)))
        # Home: back to the very start of the film, in every workspace with the preview,
        # Advanced Timing's timeline too (Adrian, 5 Nov 2026).
        self.bind("<Home>", key(lambda: self._go_to_time(0)))
        # End: to the very end of it (Adrian, 10 Nov 2026).
        self.bind("<End>", key(self._go_to_end))
        self.bind("<bracketleft>", key(lambda: self._jump_line(-1)))
        self.bind("<bracketright>", key(lambda: self._jump_line(1)))

        # Advanced Timing Adjustments: the chosen line's keys (not while typing, or a dialog is open).
        # The Subtitle Editor has its own for some (fn_ed); the rest only work in Advanced Timing.
        def adv_key(fn, fn_ed=None):
            def handler(_event):
                if self._typing() or self.grab_current() is not None:
                    return None
                if self._workspace == self._ADVANCED:
                    fn()
                elif self._workspace == self._EDITOR and fn_ed is not None:
                    fn_ed()
                else:
                    return None
                return "break"
            return handler

        self.bind("<Control-Left>", adv_key(lambda: self._adv_nudge("move", -1, 1)))
        self.bind("<Control-Right>", adv_key(lambda: self._adv_nudge("move", 1, 1)))
        self.bind("<Shift-Left>", adv_key(lambda: self._adv_nudge("move", -0.1)))
        self.bind("<Shift-Right>", adv_key(lambda: self._adv_nudge("move", 0.1)))
        for letter, fn, fn_ed in (("i", lambda: self._adv_at_playhead("start"), lambda: self._ed_at_playhead("start")),
                                  ("o", lambda: self._adv_at_playhead("end"), lambda: self._ed_at_playhead("end"))):
            for keysym in (letter, letter.upper()):
                self.bind(f"<KeyPress-{keysym}>", adv_key(fn, fn_ed))
        for letter, fn, fn_ed in (("b", self._adv_split, self._ed_split), ("m", self._adv_merge, self._ed_merge),
                                  ("y", self._adv_redo, lambda: self._ed_undo(redo=True))):
            for keysym in (letter, letter.upper()):
                self.bind_all(f"<Control-{keysym}>", adv_key(fn, fn_ed))
        # Delete pulls the lines after it up into the gap; Backspace leaves them where they are;
        # R turns Ripple on and off (Adrian, 4 Nov 2026).
        self.bind("<Delete>", adv_key(self._adv_delete))
        # Insert (Adrian, 10 Nov 2026): the Subtitle Editor adds a line above the chosen one;
        # Advanced Timing halves the line under the mouse, or the chosen one.
        self.bind("<Insert>", adv_key(self._adv_halve, lambda: self._ed_new_line(before=True)))
        self.bind("<BackSpace>", adv_key(lambda: self._adv_delete(ripple=False)))

        # S: Split, in Advanced Timing (Adrian, 10 Nov 2026). Only S on its own: this binding is
        # reached before Ctrl+S's (bind_all), and would otherwise split the line instead of saving.
        def split_key(event):
            return None if event.state & 0x20004 else adv_key(self._adv_halve)(event)
        for keysym in ("s", "S"):
            self.bind(f"<KeyPress-{keysym}>", split_key)
        for keysym in ("r", "R"):
            self.bind(f"<KeyPress-{keysym}>", adv_key(self._adv_toggle_ripple))
        self.bind_all("<Control-z>", adv_key(self._adv_undo, self._ed_undo))
        self.bind_all("<Control-Z>", lambda e: adv_key(self._adv_redo if e.state & 0x0001 else self._adv_undo,
                                                       (lambda: self._ed_undo(redo=True)) if e.state & 0x0001
                                                       else self._ed_undo)(e))
        # The Ctrl shortcuts seemed to stop at random (Adrian, 1 Nov 2026). Two causes:
        # - Bound to the main window, they only fired while the keyboard focus was in
        #   it; focus left behind in a tooltip, a menu or a closed dialog lost them.
        #   Now they're bound to every window, and only held back while a dialog
        #   (the Help windows) is open in front.
        # - With Caps Lock on, Tk reports Ctrl+W as Control-W, so each letter is bound twice.
        def app_key(fn):
            def handler(_event):
                if self.grab_current() is not None:
                    return None
                fn()
                return "break"
            return handler

        for letter, fn in (("o", self._browse_video), ("l", self._browse_subtitles),
                           ("w", self._close_project), ("d", self._dev_note)):
            for keysym in (letter, letter.upper()):
                self.bind_all(f"<Control-{keysym}>", app_key(fn))
        # Ctrl+S saves into the file saved last; Ctrl+Shift+S is Save as a New SRT (4 Nov 2026).
        # Shift is read from the key, as Caps Lock also makes it Control-S.
        for keysym in ("s", "S"):
            self.bind_all(f"<Control-{keysym}>", lambda e: app_key(
                self._save_subtitles if e.state & 0x0001 else self._save_srt_again)(e))
        for n, name in enumerate(self._WORKSPACES, 1):
            self.bind_all(f"<Control-Key-{n}>", app_key(lambda name=name: self._set_workspace(name)))
        self.bind("<F5>", lambda _e: self._start_whisper() if self._workspace == self._WHISPER else None)

        # The Cross-check: L listens to the line, D uses it or not (Adrian, 9 Nov 2026). Not while
        # typing in the boxes under the list, and only when the button itself can be pressed.
        def check_key(button, fn):
            def handler(_event):
                if (self._workspace != self._WHISPER or self._typing() or self.grab_current() is not None
                        or self._ccw[button].cget("state") != "normal"):
                    return None
                fn()
                return "break"
            return handler

        for keys, button, fn in (("lL", "hear", self._hear_line), ("dD", "toggle", self._toggle_correction)):
            for keysym in keys:
                self.bind(f"<KeyPress-{keysym}>", check_key(button, fn))
        # The Subtitle Editor: Ctrl+F to find (5 Nov 2026).
        for keysym in ("f", "F"):
            self.bind_all(f"<Control-{keysym}>", app_key(self._ed_focus_find))
        # With the menu bar (5 Nov 2026): F1 for the keys; Ctrl+I italics in the Subtitle Editor.
        self.bind_all("<F1>", app_key(self._open_help))
        # F7: Spell Check, as in Word (12 Nov 2026).
        self.bind_all("<F7>", app_key(self._ed_spell_key))
        for keysym in ("i", "I"):
            self.bind_all(f"<Control-{keysym}>", adv_key(lambda: None, self._ed_italic))

    def _typing(self):
        return isinstance(self.focus_get(), (tk.Entry, tk.Text))

    # ---- the help file (5 Nov 2026) ----
    # One HTML file, "Subtitle Toolbox Help.html", beside the EXE or the script (made by
    # HELP\make_help.py; build.bat puts it beside the EXE). F1 opens it in the web browser at
    # the section for the workspace in front.

    HELP_FILE = "Subtitle Toolbox Help.html"
    _HELP_SECTIONS = {"Automatic Timing Adjustments": "automatic", "Manual Timing Adjustments": "manual",
                      "Advanced Timing Adjustments": "advanced", "Whisper & Cross-check": "whisper",
                      "Subtitle Converter": "converter", "Subtitle Editor": "editor"}

    def _help_path(self):
        here = self._app_dir
        for folder in (here, os.path.dirname(here), os.path.dirname(os.path.dirname(here))):
            path = os.path.join(folder, self.HELP_FILE)
            if os.path.isfile(path):
                return path
        return None

    def _open_help(self, section=None):
        path = self._help_path()
        if path is None:
            messagebox.showerror("Help", f"The help file, \"{self.HELP_FILE}\", wasn't found beside the app.\n\n"
                                 "Keep it in the same folder as the EXE.", parent=self)
            return
        import pathlib
        url = pathlib.Path(path).as_uri() + "#" + (section or self._HELP_SECTIONS.get(self._workspace, "welcome"))
        try:
            if sys.platform == "win32":
                # Windows drops the "#section" when a file is opened directly, so a tiny page in the
                # temp folder opens the help at the section instead.
                hop = os.path.join(tempfile.gettempdir(), "subtitle_toolbox_open_help.html")
                with open(hop, "w", encoding="utf-8") as fh:
                    fh.write(f'<!DOCTYPE html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url={url}">'
                             f'<script>location.replace({json.dumps(url)});</script>'
                             f'<a href="{url}">Open the help</a>')
                os.startfile(hop)
            else:
                import webbrowser
                webbrowser.open(url)
        except OSError as exc:
            messagebox.showerror("Help", f"Couldn't open the help:\n\n{exc}", parent=self)

    _WEB_RESOURCES = (("OpenSubtitles", "https://www.opensubtitles.com/"),
                      ("MovieSubtitles", "https://www.moviesubtitles.org/"),
                      ("SubtitleCat", "https://www.subtitlecat.com/"),
                      ("YTS Subs", "https://yts-subs.com/"),
                      ("SubDL", "https://subdl.com/"),
                      ("iSubtitles", "https://isubtitles.org/"),
                      ("Subf2m", "https://subf2m.co/"),
                      ("SRT Files", "https://www.srtfiles.com/"))

    def _open_web(self, url):
        """A Subtitles Online link, in the default browser."""
        import webbrowser
        try:
            if webbrowser.open(url):
                return
        except (OSError, webbrowser.Error):
            pass
        messagebox.showerror("Subtitles Online", f"Couldn't open your web browser. The address is:\n\n{url}",
                             parent=self)

    def _show_shortcuts(self):
        messagebox.showinfo("Keyboard Shortcuts", "Every function is in the menus too, with its key.\n\n"
                            "F1\tHelp (at the workspace you're in)\nSpace\tPlay / Pause\nHome\tBack to the start of the film\n←  →\tBack / forward 1 second\n"
                            "[  ]\tPrevious / next line\nCtrl+O\tOpen a film\nCtrl+L\tOpen subtitles\n"
                            "Ctrl+W\tClose Project\nCtrl+S\tSave SRT (into the file saved last)\nCtrl+Shift+S\tSave as a New SRT\n" + ("Ctrl+D\tAdd a note to the developer log\n" if self._developer else "") +
                            "Ctrl+1\tAutomatic Timing Adjustments\nCtrl+2\tManual Timing Adjustments\n"
                            "Ctrl+3\tAdvanced Timing Adjustments\n"
                            "Ctrl+4\tWhisper & Cross-check\nCtrl+5\tSubtitle Editor\nCtrl+6\tSubtitle Converter\n"
                            "F5\tTranscribe (in Whisper & Cross-check)\n\n"
                            "In the Subtitle Editor:\n[  ]\tPrevious / next line\nCtrl+Up / Ctrl+Down\tPrevious / next line "
                            "(in the words box)\nI  /  O\tStart / end the line at the playhead\nCtrl+B\tSplit the line "
                            "(at the cursor in the words box)\nCtrl+M\tMerge it with the next\nDelete\tDelete the chosen "
                            "lines (in the list)\nCtrl+I\tItalic on / off\nCtrl+Enter\tPlay the line\nCtrl+F\tFind\n"
                            "Ctrl+Z\tUndo\nCtrl+Y\tRedo\n\n"
                            "In Advanced Timing Adjustments (the chosen line):\n[  ]\tPrevious / next line\n"
                            "Ctrl+←  →\tMove it a frame\nShift+←  →\tMove it 100 ms\n"
                            "I  /  O\tStart / end it at the playhead\nCtrl+B\tSplit it at the playhead\n"
                            "Ctrl+M\tMerge it with the next\nDelete\tDelete it (or every line chosen); the lines after move up into the gap\n"
                            "Backspace\tDelete it; the other lines keep their times\nR\tRipple on / off\n"
                            "Ctrl / Shift+click\tChoose several lines, or a run of them\n"
                            "Ctrl+Z\tUndo\nCtrl+Y\tRedo\n"
                            "Mouse wheel\tZoom the timeline (Shift: scroll)\n\n"
                            "In the Cross-check review list:\nD, double-click or Space\tUse / don't use a correction\n"
                            "L or Enter\tListen to the line\nDelete\tDelete the caption, or put it back\n"
                            "Ctrl+Enter\tListen to the line (in the boxes under it)\n\n"
                            "Edit the Words opens the transcription in the Subtitle Editor (Ctrl+5):\n"
                            "Ctrl+S\tSave into Whisper's SRT", parent=self)

    # What the Toolbox asks of FFmpeg: Help > FFmpeg Info says if any of it is missing (1 Dec 2026).
    _FFMPEG_NEEDS = {
        "encoders": ("libx264", "ass", "srt", "bmp", "pcm_s16le"),
        "decoders": ("subrip", "ass", "mov_text", "pgssub", "dvdsub"),
        "filters": ("scale", "fps", "cropdetect", "overlay"),
    }

    def _show_ffmpeg_info(self):
        """Help > FFmpeg Info (the window is jj_ffmpeg_info_ctk.py, shared with Little Freddy)."""
        ffinfo.show_ffmpeg_info(
            self, APP_NAME, APP_VERSION, self._ffmpeg_path, self._ffprobe_path, needs=self._FFMPEG_NEEDS,
            extras=(("Whisper", "Installed" if tw.whisper_installed() else "Not installed"),))

    def _problem_details(self):
        """What the Toolbox adds to a problem report: its settings, what's open and the latest
        lines of the developer log (the report leaves out any subtitle words)."""
        plain = lambda value: json.loads(json.dumps(value, default=str))
        entries = []
        try:
            logs = sorted(n for n in os.listdir(self._devlog.folder) if n.endswith(".jsonl"))
            if logs:
                with open(os.path.join(self._devlog.folder, logs[-1]), encoding="utf-8") as fh:
                    entries = [json.loads(line) for line in fh.readlines()[-30:]]
        except (OSError, ValueError):
            pass
        opened = {"film": self._vid.get("path"), "duration": self._vid.get("duration"),
                  "fps": self._vid.get("fps"), "subtitles": self._subs.get("path"),
                  "lines": len(self._subs.get("cues") or []), "workspace": self._workspace}
        return {"sections": [("Settings", plain(self._settings)), ("Open now", plain(opened))],
                "log": entries, "drives": [self._vid.get("path"), self._subs.get("path")]}

    def _show_problem_report(self):
        """Help > Save a Problem Report (jj_problem_report_ctk.py, shared with Little Freddy)."""
        problems.show_problem_report(self, APP_NAME, APP_VERSION, self._ffmpeg_path, self._ffprobe_path,
                                     self._FFMPEG_NEEDS, self._recorder, self._problem_details)

    def _show_about(self):
        """Help > About: the app, with the coffee support in the same window (Adrian, 4 Nov
        2026). The window itself is the JJ About + Coffee template, jj_about_coffee_ctk.py,
        for the other apps too. The pictures: the icon's artwork, and Adrian's coffee cup."""
        packed = getattr(sys, "_MEIPASS", None)    # inside the EXE, both PNGs are beside it
        here = os.path.dirname(os.path.abspath(__file__))
        about.show_about(
            self, app_name=APP_NAME, version=APP_VERSION, build=BUILD_DATE,
            blurb="A film preview for working on subtitles: timing, editing, Whisper transcription, "
                  "cross-checking and converting. No video editing.",
            art=os.path.join(packed or here, "Subtitle Toolbox Icon.png"),
            cup=os.path.join(packed or os.path.join(here, "ARTWORK"), "cup-of-coffee.png"))

    # ---- what's shown where ----

    def _refresh_all(self):
        has_video, has_subs = bool(self._vid["path"]), bool(self._subs["cues"])
        self._sdh_var.set(has_subs and self._subs_sdh())
        for widget in self._film_controls:
            widget.configure(state="normal" if has_video else "disabled")
        if not has_video:
            self._time_entry.configure(state="normal")   # the "--:--:--" put back, then greyed again
            self._time_entry.delete(0, "end")
            self._time_entry.insert(0, "--:--:--")
            self._time_entry.configure(state="disabled")
        own = self._subs.get("embedded")
        cues = self._subs["cues"]
        count = ("" if not self._subs["path"] else
                 f"{len(cues):,} lines, {srt_stamp(cues[0]['start'])[:8]} to {srt_stamp(cues[-1]['end'])[:8]}"
                 if cues else "No lines found in it.")
        for card in self._files_cards:
            card["video"].configure(text=os.path.basename(self._vid["path"]) if has_video else "(none)",
                                    text_color=FIELD_TEXT if has_video else FIELD_EMPTY)
            card["video_tip"].text = self._vid["path"] or ""
            card["subs"].configure(text=f"In the film: {own}" if own else os.path.basename(self._subs["path"])
                                   if self._subs["path"] else "(none)",
                                   text_color=FIELD_TEXT if self._subs["path"] else FIELD_EMPTY)
            card["subs_tip"].text = ("The film's own subtitle track. Save as a New SRT saves it as an SRT file."
                                     if own else self._subs["path"] or "")
            card["count"].configure(text=count)
        state = "normal" if has_subs else "disabled"
        for btn in self._nudge_buttons + [self._reset_btn]:
            btn.configure(state=state)
        self._jog.set_enabled(has_subs)
        finding = self._find is not None
        self._find_btn.configure(state="normal" if has_subs and has_video and not finding
                                 and self._film_job is None and self._drift["job"] is None else "disabled")
        self._abort_btn.configure(state="normal" if finding else "disabled")
        self._save_btn.configure(state=state)
        self._film_btn.configure(state="normal" if has_subs and has_video and self._film_job is None
                                 else "disabled")
        self._show_offset()
        self._refresh_whisper()
        self._refresh_check()
        self._refresh_drift()
        self._refresh_adv()
        self._refresh_editor()

    def _show_offset(self):
        ms = self._subs["offset_ms"]
        for label in (self._offset_label, self._dw["offset"]):
            label.configure(text=f"{ms / 1000:+.3f} s".replace("-", "−"), text_color=TEXT if ms == 0 else AMBER)
        if self._film_job is None and (not self._subs["cues"] or not self._timing_saved()):
            self._show_save_result("")   # what was saved no longer goes with this timing
        if not self._subs["cues"]:
            text, colour = "", MUTED
        elif self._timing_saved():
            text, colour = ("Nothing new to save." if ms == 0 and not self._subs.get("drift")
                            and not self._subs.get("fine_edits") else "Saved with this timing."), MUTED
        else:
            text, colour = "Not saved yet: this timing isn't in a file.", AMBER
        for label in (self._saved_note, self._aw["saved"], self._ew["saved"]):
            label.configure(text=text, text_color=colour)
        self._paint_saves()
        self._paint_steps()
        w = self._aw    # Undo / Redo follow every change of the lines
        w["undo"].configure(state="normal" if self._subs.get("fine_undo") else "disabled")
        w["redo"].configure(state="normal" if self._subs.get("fine_redo") else "disabled")
        for key, undo in (("undo", "fine_undo"), ("redo", "fine_redo")):
            self._ew[key].configure(state="normal" if self._subs.get(undo) else "disabled")

    def _timing_state(self):
        """The timing as it is now: the offset, the drift correction and the single-line edits."""
        s = self._subs
        return (s["offset_ms"], s.get("drift"), s.get("fine_token"))

    @staticmethod
    def _paint_done(btn, done, labels):
        """Orange until it's done, then green with a tick (Apply Correction and the save buttons)."""
        colour, hover = APPLIED_GREEN if done else APPLY_ORANGE
        text = labels[1] if done else labels[0]
        if btn._accent != colour or btn.cget("text") != text:
            btn._accent = colour
            btn.configure(hover_color=hover, text=text)
            btn._apply_state()

    def _paint_saves(self):
        """Green once this timing has been saved that way; orange again as soon as it changes."""
        s = self._subs
        now = self._timing_state() if s["cues"] else None
        srt = now is not None and s.get("srt_saved") == now
        film = now is not None and s.get("film_saved") == now
        for btn in (self._save_btn, self._dw["save"], self._aw["save"]):
            self._paint_done(btn, srt, SAVE_SRT_LABELS)
        # In the Editor, Whisper's transcription saves back into itself (8 Nov 2026).
        self._paint_done(self._ew["save"], srt, WHISPER_EDIT_LABELS if s.get("whisper_file") == s["path"]
                         and s["path"] else SAVE_SRT_LABELS)
        for btn in (self._film_btn, self._dw["film"], self._aw["film"], self._ew["film"]):
            self._paint_done(btn, film, SAVE_FILM_LABELS)

    def _offer_advanced(self, name):
        """After a film is saved with its subtitles (Adrian, 7 Nov 2026): a window of the
        Toolbox's own, not a plain message box, saying that single lines can still be timed
        by hand in Advanced Timing Adjustments, with a button to go there. Not shown from
        Advanced Timing itself."""
        if self._workspace == self._ADVANCED:
            return
        win = ctk.CTkToplevel(self)
        win.withdraw()
        win.title("Video Saved")
        win.configure(fg_color=BG)
        win.resizable(False, False)
        win.transient(self)
        card = ctk.CTkFrame(win, fg_color=CARD, border_width=1, border_color=BORDER, corner_radius=14)
        card.pack(fill="both", expand=True, padx=12, pady=12)
        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=20)
        ctk.CTkLabel(body, text="\u2713  Video saved", text_color=GREEN, anchor="w",
                     font=ctk.CTkFont(size=22, weight="bold")).pack(fill="x")
        ctk.CTkLabel(body, text=name, text_color=MUTED, anchor="w", justify="left", wraplength=520,
                     font=ctk.CTkFont(size=12)).pack(fill="x", pady=(2, 14))
        tip = ctk.CTkFrame(body, fg_color=INSET, border_width=1, border_color=BLUE, corner_radius=10)
        tip.pack(fill="x")
        ctk.CTkLabel(tip, text="Still a few lines out?", text_color=TEXT, anchor="w",
                     font=ctk.CTkFont(size=16, weight="bold")).pack(fill="x", padx=16, pady=(12, 4))
        ctk.CTkLabel(tip, text="You can fine-tune single lines by hand in Advanced Timing Adjustments: "
                               "drag each one into place over the film's sound, then save the video again.",
                     text_color=TEXT, anchor="w", justify="left", wraplength=500,
                     font=ctk.CTkFont(size=13)).pack(fill="x", padx=16, pady=(0, 14))
        buttons = ctk.CTkFrame(body, fg_color="transparent")
        buttons.pack(fill="x", pady=(18, 0))

        def close(go=False):
            win.grab_release()
            win.destroy()
            if go:
                self._set_workspace(self._ADVANCED)

        # Done is the default, blue, and Enter (Adrian, 7 Nov 2026): most films need nothing more.
        done = jj.AccentButton(buttons, text="Done", width=130, command=close)
        done.pack(side="right")
        go = ctk.CTkButton(buttons, text="Go to Advanced Timing", width=200, height=32, command=lambda: close(True))
        go.pack(side="right", padx=(0, 8))
        win.protocol("WM_DELETE_WINDOW", close)
        win.bind("<Escape>", lambda _e: close())
        win.bind("<Return>", lambda _e: close())
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        win.geometry(f"+{self.winfo_rootx() + (self.winfo_width() - w) // 2}"
                     f"+{max(0, self.winfo_rooty() + (self.winfo_height() - h) // 3)}")
        win.deiconify()
        win.lift()
        win.focus_force()
        win.grab_set()
        self._advanced_offer = win      # for the tests

    def _show_save_result(self, text, colour=GREEN):
        """The Save card's big message (shown only when there is one); in the Drift
        Workspace, whose column has its own Save SRT button, its status line says it too."""
        self._save_result.configure(text=text, text_color=colour)
        if text:
            self._save_result.pack(fill="x", padx=3, pady=(6, 0), before=self._save_bar)
        else:
            self._save_result.pack_forget()
        if text and self._drift_shown:
            self._dw["status"].configure(text=text, text_color=colour)
        self._aw["result"].configure(text=text, text_color=colour)
        self._ew["result"].configure(text=text, text_color=colour)

    def _toggle_show_subs(self):
        self._settings["show_subtitles"] = bool(self._show_subs_var.get())
        self._save_settings()
        self._schedule_render(delay=1)

    _SOUND_CUE = re.compile(r"\[[^\]]+\]|^\s*\([^)]+\)\s*$|♪", re.M)

    def _subs_sdh(self):
        """True if the open subtitles are for the hearing impaired: as ticked, or else guessed
        once from the file's name (SDH, CC, hearing), the film's own flag, or the lines (at
        least 1 in 20, and 3, describe a sound: [DOOR CREAKS], (laughs) or ♪)."""
        s = self._subs
        if "sdh" not in s:
            embedded = (s.get("embedded") or "").lower()          # the film's own track's name
            name = embedded or os.path.basename(s.get("path") or "").lower()
            named = bool(set(re.split(r"[^a-z]+", name)) & {"sdh", "cc", "hearing"})
            sounds = sum(1 for c in s["cues"] if self._SOUND_CUE.search(c.get("words", "")))
            s["sdh"] = (named or bool(s.get("embedded_sdh"))
                        or (sounds >= 3 and sounds * 20 >= len(s["cues"])))
        return bool(s["sdh"])

    def _toggle_sdh(self):
        if self._subs["cues"]:
            self._subs["sdh"] = bool(self._sdh_var.get())
        else:
            self._sdh_var.set(False)

    def _toggle_show_band(self):
        self._settings["show_band"] = bool(self._show_band_var.get())
        self._save_settings()
        self._schedule_render(delay=1)

    def _measure_for_preview(self, film, duration):
        """Finds where the picture is, in the background, so the preview can show the band.
        A film that has its band already is shown as it is."""
        view = {"film": film, "box": None}
        self._band_view = view
        if not self._ffmpeg_path or not self._ffprobe_path or not os.path.isfile(BAND_ART):
            return

        def worker():
            box = self._measure_picture(film, duration)
            if box is not None and (self._band_named(film)
                                    or self._has_band(film, duration, box)):
                box = None

            def done():
                if self._band_view is view:
                    view["box"] = box
                    self._schedule_render(delay=1)
            self._run_on_main(done)
        threading.Thread(target=worker, daemon=True).start()

    def _band_for_preview(self):
        """The picture's place in the frame while the preview is to show the band, else None."""
        view = self._band_view
        if not self._show_band_var.get() or view["film"] != self._vid["path"]:
            return None
        return view["box"]

    def _band_picture(self, w, h):
        """The band's picture at w x h, for the canvas. Kept, as it's the same every frame."""
        if self._band_photo is None or self._band_photo[0] != (w, h):
            if self._band_image is None:
                self._band_image = PilImage.open(BAND_ART).convert("RGB")
            self._band_photo = ((w, h), ImageTk.PhotoImage(self._band_image.resize((w, h), PilImage.LANCZOS)))
        return self._band_photo[1]

    # ---- opening files ----

    def _browse_video(self):
        path = filedialog.askopenfilename(parent=self, title="Open Video", initialdir=self._initial_dir(),
                                          filetypes=VIDEO_FILTERS)
        if path:
            self._open_video(os.path.normpath(path))

    def _browse_subtitles(self):
        path = filedialog.askopenfilename(parent=self, title="Open Subtitles", initialdir=self._initial_dir(),
                                          filetypes=SUBTITLE_FILTERS)
        if path:
            self._open_subtitles(os.path.normpath(path))

    def _on_drop(self, event):
        """A dropped film or SRT opens, as Open... would. Anything else is ignored."""
        for path in self.tk.splitlist(event.data):
            ext = os.path.splitext(path)[1].lower()
            if ext in tc.READ_EXTS and ext not in (".txt", ".xml") or ext == ".srt":
                self._open_subtitles(os.path.normpath(path))
                break
            if ext in VIDEO_EXTS:
                self._open_video(os.path.normpath(path))
                break

    def _probe(self, path):
        """(duration, fps, audio track count, subtitle streams) from ffprobe, or None."""
        if not self._ffprobe_path:
            return None
        try:
            done = subprocess.run([self._ffprobe_path, "-hide_banner", "-v", "error", *deep_look(path), "-show_format",
                                   "-show_streams", "-of", "json", path], capture_output=True, text=True,
                                  timeout=20, **SUBPROCESS_WINDOW_KWARGS)
            data = json.loads(done.stdout or "{}")
        except (OSError, subprocess.SubprocessError, ValueError):
            return None
        streams = data.get("streams", [])
        video = next((s for s in streams if s.get("codec_type") == "video"
                      and not (s.get("disposition") or {}).get("attached_pic")), None)
        if video is None:
            return None
        fps = 25.0
        for key in ("avg_frame_rate", "r_frame_rate"):
            try:
                num, den = (float(v) for v in str(video.get(key, "0/0")).split("/"))
                if num > 0 and den > 0 and num / den < 200:
                    fps = num / den
                    break
            except ValueError:
                continue
        try:
            duration = float(data.get("format", {}).get("duration") or video.get("duration") or 0)
        except ValueError:
            duration = 0.0
        audio = sum(1 for s in streams if s.get("codec_type") == "audio")
        subtitles = [s for s in streams if s.get("codec_type") == "subtitle"]
        self._probe_captions = bool(video.get("closed_captions"))   # TV captions inside the picture stream
        return duration, fps, audio, subtitles

    # Subtitle tracks stored as text; the others (Blu-ray PGS, DVD) are pictures: they can't be shown,
    # but the Subtitle Converter reads them into text with OCR.
    _TEXT_SUBS = {"subrip", "srt", "ass", "ssa", "mov_text", "webvtt", "text"}
    _LANGUAGE_NAMES = {"eng": "English", "en": "English", "fre": "French", "fra": "French", "ger": "German",
                       "deu": "German", "spa": "Spanish", "ita": "Italian", "jpn": "Japanese", "dut": "Dutch",
                       "nld": "Dutch", "por": "Portuguese", "chi": "Chinese", "zho": "Chinese", "und": ""}

    _SUB_KINDS = {"subrip": "text (SRT)", "srt": "text (SRT)", "mov_text": "text (MP4)", "ass": "text (ASS)",
                  "ssa": "text (SSA)", "webvtt": "text (WebVTT)", "text": "text",
                  "hdmv_pgs_subtitle": "Blu-ray pictures", "pgssub": "Blu-ray pictures",
                  "dvd_subtitle": "DVD pictures", "dvb_subtitle": "DVB pictures"}

    def _tell_has_subtitles(self, film, streams, captions):
        """A film that already has subtitles says so, plainly (Adrian, 2 Nov 2026: he's adding
        subtitles to films without them, and The Best Years Of Our Lives, which has an English
        track, was opened by mistake; only the Timing card's small note said so)."""
        if self._vid["path"] != film or getattr(self, "_quiet_tell", None) == film:
            return
        lines = []
        for s in streams:
            tags = {k.lower(): v for k, v in (s.get("tags") or {}).items()}
            lang = self._LANGUAGE_NAMES.get(tags.get("language", ""), tags.get("language", "").upper()) or "language not given"
            kind = self._SUB_KINDS.get(s.get("codec_name"), s.get("codec_name") or "unknown kind")
            extra = [x for x in (tags.get("title", ""), "forced" if (s.get("disposition") or {}).get("forced") else "")
                     if x and x != lang]
            lines.append(f"•  {lang}: {kind}" + (f"  ({', '.join(extra)})" if extra else ""))
        if captions:
            lines.append("•  TV closed captions, inside the picture")
        # Said once the track has been read (or has failed to be): see _load_embedded.
        pick = None if self._subs["cues"] and not self._subs.get("embedded") else self._pick_embedded(streams)
        shown = bool(self._subs.get("embedded"))
        if pick and shown and not captions:
            # Nothing to act on (Adrian, 21 Nov 2026): the film's own text subtitles are showing, and the
            # Files card, the Timing note and the spinner before them have said so. Still told: picture
            # tracks, TV captions, and a track that couldn't be read.
            return
        if (not pick and os.path.isfile(PICTURE_SUBS_ART)
                and any(s.get("codec_name") == "dvd_subtitle" or s.get("codec_name") in self._PGS_CODECS
                        for s in streams)):
            # Picture subtitles only (28 Nov 2026): the picture says most of it, so few words.
            tracks = "   ".join(lines) if len(lines) > 1 else lines[0].lstrip("• ")
            self._notice.show("This film already has subtitles", f"{os.path.basename(film)}\n{tracks}",
                              text="To read them:  Subtitle Converter  >  Add From the Film  >  Convert\n\n"
                                   "Or open your own SRT to replace them.", picture=PICTURE_SUBS_ART)
            return
        words = "If you're adding subtitles to films that don't have them, this one may not need any."
        if pick and shown:
            words += f"\n\nIts own subtitles ({pick[1]}) are shown in the preview."
        elif pick:
            words += f"\n\nIts own subtitles ({pick[1]}) couldn't be read, so none are shown."
        elif any(s.get("codec_name") in ("dvd_subtitle",) or s.get("codec_name") in self._PGS_CODECS
                 for s in streams):
            # (11 Nov 2026: A Passage to India's ten DVD tracks were listed, but never showed.)
            words += ("\n\nPicture subtitles can't be shown in the preview, but the Subtitle Converter "
                      "can read them into an SRT with OCR: Add From the Film, then Convert.")
        words += ("\n\nTo use yours instead, open an SRT: Save Video with Embedded SRT puts only yours in the copy, "
                  "and leaves the film's own out.")
        self._notice.show("This film already has subtitles", os.path.basename(film), "\n".join(lines), words)

    def _pick_embedded(self, streams):
        """The film's own subtitle track to show: a text one, English and full
        (not "forced") if there's a choice. (its number among the film's
        subtitle tracks, a name for it), or None."""
        best = None
        for n, s in enumerate(streams):
            if s.get("codec_name") not in self._TEXT_SUBS:
                continue
            tags = {k.lower(): v for k, v in (s.get("tags") or {}).items()}
            lang, title = tags.get("language", ""), tags.get("title", "")
            forced = (s.get("disposition") or {}).get("forced") or "forced" in title.lower()
            score = (2 if lang in ("eng", "en", "und", "") else 0) + (0 if forced else 1) \
                + (0.5 if (s.get("disposition") or {}).get("default") else 0)
            if best is None or score > best[0]:
                name = title or self._LANGUAGE_NAMES.get(lang, lang.upper())
                best = (score, n, name or f"track {n + 1}")
        return None if best is None else best[1:]

    def _load_embedded(self, film, streams, then=None):
        """With no SRT open, the film's own subtitles are shown (Adrian, 31 Oct
        2026: Wizard of Oz's weren't). An SRT you opened always stays.
        then() is called once they are shown, or when it's clear they won't be (the "this
        film has subtitles" message waits for that, Adrian, 21 Nov 2026: it came up at once and
        the subtitles took 10 s or more to appear behind it)."""
        def after():
            if then is not None:
                self.after(200, then)
        if self._subs["cues"] and not self._subs.get("embedded"):
            after()
            return
        self._subs = {"path": None, "cues": [], "starts": [], "offset_ms": 0, "saved_ms": 0}
        pick = self._pick_embedded(streams)
        if pick is None:
            if streams:
                self._timing_note.configure(text="This film's own subtitles are pictures (Blu-ray or DVD). "
                                                 "Open an SRT, or read them into one with OCR: Subtitle "
                                                 "Converter, Add From the Film.",
                                            text_color=AMBER)
            after()
            return
        if not self._ffmpeg_path:
            after()
            return
        n, name = pick
        self._timing_note.configure(text=f"Reading the film's own subtitles ({name})...", text_color=MUTED)
        # The spinner, as for the other long jobs, and not over one already running.
        spin = self._film_job is None and self._drift["job"] is None
        if spin:
            self._busy.show("Reading the film's subtitles...",
                            f"Extracting the {name} subtitles from\n{os.path.basename(film)}\n\n"
                            "Up to a minute for a long film.")

        def worker():
            try:
                done = subprocess.run([self._ffmpeg_path, "-hide_banner", "-v", "error", "-i", film,
                                       "-map", f"0:s:{n}", "-f", "srt", "-"], capture_output=True,
                                      timeout=600, **SUBPROCESS_WINDOW_KWARGS)
                cues = parse_srt(done.stdout.decode("utf-8", "replace"))
            except (OSError, subprocess.SubprocessError, ValueError):
                cues = []

            def finish():
                if spin and self._film_job is None:
                    self._busy.hide()
                    self._show_drift_busy()
                if self._vid["path"] != film or self._subs["cues"]:
                    return  # another film, or an SRT opened meanwhile
                if not cues:
                    self._timing_note.configure(text="The film's own subtitles couldn't be read. "
                                                     "Open an SRT for it.", text_color=AMBER)
                    after()
                    return
                self._subs = {"path": film, "embedded": name, "cues": cues,
                              "starts": [c["start"] for c in cues], "offset_ms": 0, "saved_ms": 0,
                              "embedded_sdh": bool((streams[n].get("disposition") or {}).get("hearing_impaired"))}
                self._timing_note.configure(text=f"Showing the film's own subtitles ({name}). "
                                                 "Open an SRT to use another.", text_color=MUTED)
                self._refresh_all()
                if self._frame_time < 0.1:
                    self._go_to_time(cues[0]["start"])
                else:
                    self._schedule_render(delay=1)
                self._dev("film's own subtitles shown", track=name)
                after()
            self._run_on_main(finish)  # via the UI queue: Tk can refuse after() from a thread
        threading.Thread(target=worker, daemon=True).start()

    def _set_title(self, path=None):
        """The title bar: the app, its version, and the film being worked on (Adrian, 5 Nov 2026)."""
        title = f"{APP_NAME} - (ver: {APP_VERSION})"
        self.title(f"{title}  —  {os.path.basename(path)}" if path else title)

    def _open_video(self, path):
        if self._find is not None or self._drift["job"] is not None:
            messagebox.showinfo("Open Video", "Find Timing or Measure Drift is still listening to this film. "
                                "Wait for it, or press Abort, then open another.", parent=self)
            return
        # Subtitles that came with another film (its own, or an SRT opened with it) go
        # when a different film opens, so the new film's own can show (Adrian, 31 Oct
        # 2026: a dropped film kept the last film's SRT). An SRT opened before any
        # film stays, for the film opened next.
        subs = self._subs
        other_film = bool(subs["cues"]) and path != self._vid["path"] and             bool(subs.get("embedded") or subs.get("film"))
        if other_film and not self._ok_to_drop_timing("Open another film"):
            return
        info = self._probe(path)
        if info is None or not info[0]:
            messagebox.showerror("Open Video", f"Couldn't read this as a video:\n\n{path}"
                                 + ("" if self._ffprobe_path else "\n\n(ffprobe wasn't found.)"), parent=self)
            return
        self._stop_playback(grab=False)
        self._notice.hide()   # anything said about the film that was open
        duration, fps, audio, subtitles = info
        if other_film:
            self._subs = {"path": None, "cues": [], "starts": [], "offset_ms": 0, "saved_ms": 0}
        elif self._subs["cues"]:
            self._subs["film"] = path   # the SRT now goes with this film
        self._vid = {"path": path, "duration": duration, "fps": fps, "audio": audio}
        self._measure_for_preview(path, duration)
        self._set_title(path)
        self._whisper_out = None  # the SRT goes beside the new film, unless changed
        self._remember_folder(path)
        self._frame = None
        self._frame_time = 0.0
        self._preview_message = "Reading the picture..."
        self._time_slider.configure(to=max(duration, 0.1))
        self._timing_note.configure(text="")
        tell = None
        if subtitles or getattr(self, "_probe_captions", False):
            captions = self._probe_captions
            tell = lambda: self._tell_has_subtitles(path, subtitles, captions)
        self._load_embedded(path, subtitles, tell)
        self._refresh_all()
        start = 0.0
        if self._subs["cues"]:  # straight to the first line, where the timing can be checked
            start = max(0.0, self._subs["cues"][0]["start"] + self._subs["offset_ms"] / 1000)
        self._go_to_time(min(start, duration))
        self._dev("open film", subtitle_tracks=len(subtitles), captions=getattr(self, "_probe_captions", False))
        self._recent_add(path, self._subs.get("path") if self._subs["cues"] else None)

    def _timing_saved(self):
        """True if the timing as it is now (the offset, any drift correction and the lines timed
        in Advanced Timing Adjustments) is in a file."""
        s = self._subs
        return (s["offset_ms"] == s["saved_ms"] and s.get("drift") is s.get("saved_drift")
                and s.get("fine_token") is s.get("saved_fine"))

    def _ok_to_drop_timing(self, action):
        s = self._subs
        if not s["cues"] or self._timing_saved():
            return True
        what = f"{s['offset_ms'] / 1000:+.3f} s" + (", with the drift correction" if s.get("drift") else "")
        if s.get("fine_edits"):
            what += f", with {s['fine_edits']} change{'s' if s['fine_edits'] != 1 else ''} to single lines"
        return messagebox.askyesno(action, f"The timing ({what}) hasn't been saved.\n\n"
                                   f"{action} anyway, and lose it?", icon="warning", parent=self)

    def _open_subtitles(self, path):
        if self._find is not None or self._drift["job"] is not None:
            messagebox.showinfo("Open Subtitles", "Find Timing or Measure Drift is still running. "
                                "Wait for it, or press Abort.", parent=self)
            return
        if not self._ok_to_drop_timing("Open other subtitles"):
            return
        try:
            if os.path.splitext(path)[1].lower() == ".srt":
                cues = parse_srt(read_srt_file(path))
            else:   # ASS, WebVTT and the rest: read by the converter, as SRT (5 Nov 2026)
                cues = parse_srt(tc.load(path, fps=round(self._vid["fps"], 3) if self._vid["path"] else None)
                                 .to_string("srt"))
        except (OSError, tc.ConvertError) as exc:
            messagebox.showerror("Open Subtitles", f"Couldn't read the file:\n\n{exc}", parent=self)
            return
        if not cues:
            messagebox.showerror("Open Subtitles", "No subtitle lines were found in this file. "
                                 "Is it an SRT file?", parent=self)
            return
        self._subs = {"path": path, "cues": cues, "starts": [c["start"] for c in cues],
                      "offset_ms": 0, "saved_ms": 0, "film": self._vid["path"]}
        self._remember_folder(path)
        self._timing_note.configure(text="")
        self._refresh_all()
        damaged = self._damaged_lines(cues)
        self._dev("open subtitles", damaged_lines=damaged)
        self._recent_add(self._vid["path"], path)
        if self._vid["path"] and self._frame_time < 0.1:
            self._go_to_time(cues[0]["start"])
        else:
            self._schedule_render(delay=1)
        if damaged >= max(3, len(cues) * 0.3):
            self.after(300, lambda: self._tell_damaged(path, damaged, len(cues)))

    @staticmethod
    def _damaged_lines(cues):
        """How many lines have lost their letters: mostly "�" (or "???"), as when a file was
        saved in the wrong character set before it was put online (Adrian, 2 Nov 2026: April
        Love's "-en" SRT had nothing but "�" in it, and its timing matched the film nowhere)."""
        count = 0
        for cue in cues:
            letters = [ch for ch in cue["words"] if not ch.isspace() and ch not in ".,!?-'\"♪"]
            bad = cue["words"].count("�") + sum(len(run) for run in re.findall(r"\?{3,}", cue["words"]))
            if letters and bad >= len(letters) * 0.5:
                count += 1
        return count

    def _tell_damaged(self, path, damaged, total):
        messagebox.showwarning(
            "Damaged subtitles",
            f"{os.path.basename(path)}\n\n{damaged:,} of its {total:,} lines have lost their words: they show "
            "as \"�\" marks. The file was spoilt before it was downloaded (usually saved in the wrong "
            "character set, often from another language), and it can't be put right here.\n\n"
            "Such files often come from another release too, so their timing may not fit the film either.\n\n"
            "Try another SRT for this film, or make one from its speech in Whisper & Cross-check.",
            parent=self)

    # ---- timing ----

    def _set_offset(self, ms, note=None, spin=True):
        ms = max(-self._SHIFT_LIMIT_MS, min(self._SHIFT_LIMIT_MS, int(ms)))
        if spin:
            self._jog.spin(ms - self._subs["offset_ms"])
        self._subs["offset_ms"] = ms
        if note is not None:
            self._timing_note.configure(text=note, text_color=TEXT)
        self._show_offset()
        self._schedule_render(delay=1)

    def _nudge(self, ms):
        if self._subs["cues"]:
            self._set_offset(self._subs["offset_ms"] + ms, "")

    def _jog_turn(self, ms):
        if self._subs["cues"]:
            self._set_offset(self._subs["offset_ms"] + ms, "", spin=False)

    def _find_timing(self):
        if self._find is not None or not self._subs["cues"] or not self._vid["path"]:
            return
        if not self._vid["audio"]:
            self._timing_note.configure(text="The film has no sound to match the lines to.", text_color=AMBER)
            return
        if not self._ffmpeg_path:
            self._timing_note.configure(text="FFmpeg wasn't found, so the speech can't be read.", text_color=RED)
            return
        film, subs_path = self._vid["path"], self._subs["path"]
        spans = [(c["start"], c["end"]) for c in self._subs["cues"]]
        job = {"proc": None, "aborted": False}
        self._find = job
        self._find_bar.start()
        self._timing_note.configure(text="Listening to the film's speech...", text_color=TEXT)
        self._refresh_all()
        started = time.monotonic()

        def keep(proc):
            job["proc"] = proc
            if job["aborted"]:
                proc.kill()

        def worker():
            try:
                pan = None   # surround sound: listen mostly to the centre channel, where the talking is
                if self._ffprobe_path:
                    _count, names = tw.probe_channels(self._ffmpeg_path, self._ffprobe_path, film, 0,
                                                      SUBPROCESS_WINDOW_KWARGS)
                    pan = tw.build_downmix("dialogue", names)
                result = match_speech(self._ffmpeg_path, film, 0, spans, on_start=keep, pan=pan)
            except (OSError, subprocess.SubprocessError, ValueError) as exc:
                result = exc

            def finish():
                self._find = None
                self._find_bar.stop()
                self._refresh_all()
                if job["aborted"]:
                    self._timing_note.configure(text="Stopped. The timing wasn't changed.", text_color=MUTED)
                    return
                if self._vid["path"] != film or self._subs["path"] != subs_path:
                    return
                if isinstance(result, Exception) or result is None:
                    self._dev("find timing", shift=None, error=str(result) if result else "no clear match")
                    self._timing_note.configure(text="No clear match with the speech was found, so the timing "
                                                     "wasn't changed. Set it by hand with the buttons.",
                                                text_color=AMBER)
                    return
                shift, sure = result
                took = f" ({time.monotonic() - started:.0f} s)"
                if not shift:
                    words = "Matched to the speech: the timing in the file is right already." + took
                else:
                    when = "later" if shift > 0 else "earlier"
                    words = f"Matched to the speech: the lines now come {abs(shift):.1f} s {when}" + took + "."
                    if not sure:
                        words += " Worth a check: the match was weak."
                self._set_offset(round(shift * 1000))
                self._timing_note.configure(text=words, text_color=TEXT if sure else AMBER)
                self._dev("find timing", shift=shift, sure=sure, seconds=time.monotonic() - started)
                self._go_to_time(max(0.0, self._subs["cues"][0]["start"] + shift))
            self._run_on_main(finish)
        threading.Thread(target=worker, daemon=True).start()

    def _abort_find(self):
        job = self._find
        if job is None:
            return
        job["aborted"] = True
        if job["proc"] is not None:
            try:
                job["proc"].kill()
            except Exception:
                pass
        self._timing_note.configure(text="Stopping...", text_color=MUTED)

    def _save_subtitles(self):
        s = self._subs
        self._ed_cell_close(True)     # what's being typed in the editor's list, first
        if not s["cues"]:
            return
        if self._drift_shown and not self._drift_ready_to_save():
            return
        # Whisper's transcription, opened by Edit the Words: the Editor's Save puts the words
        # back into it, where the Cross-check reads them (Adrian, 8 Nov 2026).
        whisper = s.get("whisper_file")
        if whisper and self._workspace == self._EDITOR and s["path"] == whisper:
            self._write_srt(whisper, "whisper words")
            return
        stem = os.path.splitext(os.path.basename(s["path"]))[0]
        # Named for how it was re-timed (Adrian, 2 Nov 2026): "[Drift re-Timed]" with a drift
        # correction on the lines, "[Sync re-Timed]" otherwise, wherever it's saved from (The
        # Spirit of St. Louis and The Big Sleep, corrected in Drift and saved from Timing, were
        # named by the workspace and came out "[Sync re-Timed]"). A tag already on the name (or
        # the old " Timed") is replaced, so re-saving doesn't stack them.
        # Lines timed one by one in Advanced Timing Adjustments make it "[Fine re-Timed]" (2 Nov 2026).
        # Fine Timing with Whisper makes it "[Super-Fine re-Timed]" (Adrian, 6 Nov 2026: he renamed
        # Serendipity's "[Super Fine re-Timed]" by hand, then chose the hyphen; both are replaced).
        tags = re.search(r"(\s*\[(Sync|Drift|Fine|Super[- ]Fine) re-Timed\]| Timed|\s*\[Edited\])+$", stem, flags=re.I)
        had = tags.group(0).lower() if tags else ""
        stem = stem[:tags.start()] if tags else stem
        # Words changed in the Subtitle Editor make it "[Edited]" (5 Nov 2026).
        tag = ("[Edited]" if s.get("text_edits") else
               "[Super-Fine re-Timed]" if s.get("fine_whisper") else
               "[Fine re-Timed]" if s.get("fine_edits") else
               "[Drift re-Timed]" if s.get("drift") is not None or s.get("recovered_drift") else
               "[Sync re-Timed]")
        # Nothing changed since it was opened (Adrian, 6 Nov 2026: Serendipity's "[Super Fine
        # re-Timed]" saved again came out "[Sync re-Timed]", losing how it was timed): the
        # file's own tag stays, the strongest if it has several.
        if tag == "[Sync re-Timed]" and not s["offset_ms"] and had:
            for word, kept in (("edited", "[Edited]"), ("super", "[Super-Fine re-Timed]"),
                               ("[fine", "[Fine re-Timed]"), ("drift", "[Drift re-Timed]")):
                if word in had:
                    tag = kept
                    break
        path = filedialog.asksaveasfilename(parent=self, title="Save SRT", defaultextension=".srt",
                                            initialdir=os.path.dirname(s["path"]),
                                            initialfile=f"{stem} {tag}.srt", filetypes=SRT_FILTERS)
        if not path:
            return
        self._write_srt(path, tag)

    def _save_srt_again(self):
        """Ctrl+S: Save, not Save As (Adrian, 4 Nov 2026: in Advanced Timing it asked to replace
        the file at every press). Once these lines have been saved, they go straight back into
        that file; the first time, or if that file has gone, it's Save as a New SRT. Never the
        SRT that was opened, unless it's been chosen in Save as a New SRT."""
        self._ed_cell_close(True)     # what's being typed in the editor's list, first
        s = self._subs
        path = s.get("saved_path")
        if not s["cues"] or not path or not os.path.isfile(path):
            self._save_subtitles()
            return
        if self._drift_shown and not self._drift_ready_to_save():
            return
        self._write_srt(path, "saved again")

    def _write_srt(self, path, tag):
        s = self._subs
        text = build_srt(s["cues"], s["offset_ms"] / 1000)
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        except OSError as exc:
            messagebox.showerror("Save SRT", f"Couldn't save the file:\n\n{exc}", parent=self)
            return
        s["saved_ms"] = s["offset_ms"]
        s["saved_drift"] = s.get("drift")
        s["saved_fine"] = s.get("fine_token")
        # Where Ctrl+S saves again. Ctrl+S never goes over the SRT that was opened by itself, but
        # once it's been chosen in Save as a New SRT (and Replace agreed to), it's the file
        # (Adrian, 6 Nov 2026: a [Fine re-Timed] SRT opened again and saved over itself asked
        # to replace it at every Ctrl+S, as that file was never remembered).
        s["saved_path"] = path
        s["srt_saved"] = self._timing_state()      # the Save as a New SRT buttons turn green
        self._show_offset()
        self._show_save_result(f"Saved: {os.path.basename(path)}")
        self._recent_add(self._vid["path"], path)     # the newest SRT is the one to reopen
        self._dev("save srt", saved=path, lines_saved=text.count(" --> "), tag=tag,
                  drift=dev.model_summary(s.get("drift")), saved_copy=self._devlog.keep_subtitles(path))
        if path == s.get("whisper_file"):
            self._whisper_file_saved(path, text)

    # Containers that can hold a subtitle track, and the kind of track each takes.
    # Each kind of film that can hold text subtitles: (the subtitle format, FFmpeg's name for
    # the kind of file). MOV is written as a true MOV, and WebM stays WebM with WebVTT
    # subtitles (Adrian, 31 Oct 2026: they were written as MP4 and MKV).
    _FILM_KINDS = {".mp4": ("mov_text", "mp4"), ".m4v": ("mov_text", "mp4"), ".mov": ("mov_text", "mov"),
                   ".mkv": ("srt", "matroska"), ".webm": ("webvtt", "webm")}
    _FILM_SUB_CODEC = {ext: kind[0] for ext, kind in _FILM_KINDS.items()}
    _FILM_TYPES = {".mp4": ("MP4 video", "*.mp4"), ".m4v": ("M4V video", "*.m4v"), ".mov": ("MOV video", "*.mov"),
                   ".mkv": ("MKV video", "*.mkv"), ".webm": ("WebM video", "*.webm")}

    def _save_film(self, band=None):
        """A copy of the film with the subtitles inside it, as they're timed now
        (Adrian, 31 Oct 2026). The picture and sound are copied as they are
        (no re-encoding); any subtitle tracks the film had are left out, so
        the new one is the only one. The film itself isn't changed, unless it's
        a "[SBT]" copy already: then the new copy replaces it, once it's
        complete (Adrian, 7 Nov 2026: it was named "... [SubsToolBox] [SubsToolBox]").
        With band (from _save_band) the picture is re-encoded with the Subtitle Band under
        it: a new "[SBT+]" copy (it was "[Band]" until 12 Nov 2026), never written over the film
        it's made from."""
        # One Save Video, whichever workspace (Adrian, 11 Nov 2026): the Show Subtitle Band
        # tick-box decides. band None = as the tick-box says; False = a plain copy.
        if band is None:
            if self._show_band_var.get():
                self._save_band()
                return
            band = False
        self._ed_cell_close(True)     # what's being typed in the editor's list, first
        s, film = self._subs, self._vid["path"]
        if not s["cues"] or not film or self._film_job is not None or not self._ffmpeg_path:
            return
        if self._drift_shown and not self._drift_ready_to_save("Save Film"):
            return          # as Save SRT: an unapplied fit is offered first
        # Play stops first (Adrian, 2 Nov 2026): it reads the same film the copy is made from.
        self._stop_playback()
        ext = os.path.splitext(film)[1].lower()
        if ext not in self._FILM_SUB_CODEC or (band and ext == ".webm"):
            ext = ".mkv"   # e.g. an AVI can't hold one; WebM can't hold the band's H.264
        # "Heaven Can Wait - (1943) [r].mp4" -> "Heaven Can Wait - (1943) [r] [SBT].mp4"
        # (Adrian, 31 Oct 2026; it was "... Subtitled [r].mp4"). A film that's a [SBT]
        # copy already keeps its name, and is replaced (Adrian, 7 Nov 2026). The tag was
        # [SubsToolBox] until 10 Nov 2026: films saved with it count as tagged too.
        stem = os.path.splitext(os.path.basename(film))[0].rstrip()
        tagged = re.search(r"\[(SBT|SubsToolBox)\]$", stem, re.I) is not None
        name = (stem + " [SBT+]" if band else stem if tagged else stem + " [SBT]") + ext
        out = filedialog.asksaveasfilename(
            parent=self, title="Save Video with Subtitle Band" if band else "Save Film", defaultextension=ext,
            initialdir=os.path.dirname(film), initialfile=name,
            # the film's own kind first, then MKV (it takes any picture and sound) and MP4
            filetypes=[self._FILM_TYPES[e] for e in dict.fromkeys((ext, ".mkv", ".mp4"))])
        if not out:
            return
        out_ext = os.path.splitext(out)[1].lower()
        if out_ext not in self._FILM_SUB_CODEC or (band and out_ext == ".webm"):
            out, out_ext = out + ext, ext
        replacing = os.path.normcase(os.path.abspath(out)) == os.path.normcase(os.path.abspath(film))
        if replacing and (band or not tagged):
            messagebox.showerror("Save Film", "Choose another name: the film itself "
                                 "isn't changed.", parent=self)
            return
        # Replacing a [SBT] copy: the file dialog has asked already. The new copy is
        # made beside it (".part") and swapped in only when it's complete.
        offset_ms, drift, fine = s["offset_ms"], s.get("drift"), s.get("fine_token")
        state = self._timing_state()
        srt_tmp = out + ".subs.srt"
        part = out + ".part"
        try:
            with open(srt_tmp, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(build_srt(s["cues"], offset_ms / 1000))
        except OSError as exc:
            messagebox.showerror("Save Film", f"Couldn't write there:\n\n{exc}", parent=self)
            return
        # +genpts: AVI pictures often carry no timestamps, which MKV needs ("Can't write packet
        # with unknown timestamp"); it only fills in missing ones, so other films are unchanged.
        cmd = [self._ffmpeg_path, "-hide_banner", "-v", "error", "-y", "-fflags", "+genpts", "-i", film, "-i", srt_tmp,
               "-map", "0:v", "-map", "0:a?", "-map", "1:0", "-c", "copy", "-c:s", self._FILM_SUB_CODEC[out_ext],
               "-metadata:s:s:0", "language=eng",
               "-metadata:s:s:0", "title=English (SDH)" if self._subs_sdh() else "title=English",
               "-disposition:s:0", "default+hearing_impaired" if self._subs_sdh() else "default",
               "-f", self._FILM_KINDS[out_ext][1], part]
        ass_tmp = out + ".subs.ass"
        if band and out_ext == ".mkv":
            # MKV with the band: the subtitles as ASS, sized and centred in the band (_band_ass).
            problem = self._band_ass(srt_tmp, ass_tmp, band)
            if problem:
                messagebox.showerror("Save Film", f"Couldn't make the band's subtitles:\n\n{problem}", parent=self)
                for leftover in (srt_tmp, ass_tmp):
                    try:
                        os.remove(leftover)
                    except OSError:
                        pass
                return
            cmd[cmd.index(srt_tmp)] = ass_tmp
            cmd[cmd.index("-c:s") + 1] = "ass"
        elif band and self._vlc_mp4_font(band) != self._MP4_DEFAULT_FONT:
            # MP4 with the band, on a film shaped unlike Cromwell: each line sized for VLC.
            problem = self._band_ass(srt_tmp, ass_tmp, band, mp4=True)
            if problem:
                messagebox.showerror("Save Film", f"Couldn't make the band's subtitles:\n\n{problem}", parent=self)
                for leftover in (srt_tmp, ass_tmp):
                    try:
                        os.remove(leftover)
                    except OSError:
                        pass
                return
            cmd[cmd.index(srt_tmp)] = ass_tmp
        if band:
            cmd = self._band_command(cmd, film, band)
        job = {"proc": None, "aborted": False}
        self._film_job = job
        self._save_bar.start()
        if band:
            self._busy.show("Adding the Subtitle Band...", f"{os.path.basename(out)}\n\nThe picture is re-encoded, "
                            "so this takes a long time.\nThe sound is copied as it is.", abort=self._abort_band)
            self._show_save_result("Adding the Subtitle Band to the film... (this takes a long time)", TEXT)
        else:
            self._busy.show("Saving the Video...", f"{os.path.basename(out)}\n\nThe picture and sound are Copied (not re-Encoded)\n "
                                                  "with the subtitles embedded: about a minute for a whole film.")
            self._show_save_result("Saving the film with embedded subtitles... (about a minute for a whole film)",
                                   TEXT)
        self._refresh_all()
        started = time.monotonic()
        length = self._vid["duration"]

        def worker():
            err = ""
            try:
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE if band else subprocess.DEVNULL,
                                        stderr=subprocess.STDOUT if band else subprocess.PIPE,
                                        **SUBPROCESS_WINDOW_KWARGS)
                job["proc"] = proc
                if job["aborted"]:
                    proc.kill()
                if band:
                    err = self._follow_band(proc, length, started, os.path.basename(out))
                else:
                    err = proc.communicate()[1].decode("utf-8", "replace").strip()
                ok = proc.returncode == 0 and not job["aborted"]
                if ok and replacing:
                    ok, err = _swap_in(part, out)
                elif ok:
                    os.replace(part, out)
            except OSError as exc:
                ok, err = False, str(exc)
            proc = job.get("proc")
            self._recorder.ffmpeg(cmd, "aborted" if job["aborted"] else proc.returncode if proc else "didn't start",
                                  err.splitlines())
            for leftover in (srt_tmp, ass_tmp, part):
                try:
                    os.remove(leftover)
                except OSError:
                    pass

            def finish():
                self._film_job = None
                self._busy.hide()
                self._show_drift_busy()     # Measure Drift may still be running
                if job.get("stopped"):      # Abort, on the band's panel
                    self._save_bar.stop()
                    self._refresh_all()
                    self._dev("save band stopped", seconds=time.monotonic() - started)
                    self._show_save_result("Stopped. No film was saved.", TEXT)
                    return
                if job["aborted"]:
                    return
                self._save_bar.stop()
                if ok and self._subs is s:
                    s["saved_ms"], s["saved_drift"], s["saved_fine"] = offset_ms, drift, fine   # in a file now
                    s["film_saved"] = state     # the Save Video buttons turn green
                self._refresh_all()
                self._dev("save film", saved=out if ok else None, ok=ok, error=None if ok else err[-500:],
                          seconds=time.monotonic() - started, drift=dev.model_summary(drift), band=band)
                if ok:
                    self._show_save_result(f"Saved {os.path.basename(out)} ({time.monotonic() - started:.0f} s): "
                                           f"{len(s['cues']):,} lines inside, timed {offset_ms / 1000:+.3f} s.")
                    self._recent_add(out, clear_srt=True)     # its subtitles are inside it
                    if not band:    # re-timing a line would mean making the band again
                        self._offer_advanced(os.path.basename(out))
                else:
                    self._show_save_result("Couldn't save the film: " + (err.splitlines()[-1] if err
                                                                         else "FFmpeg failed."), RED)
            self._run_on_main(finish)  # via the UI queue: Tk can refuse after() from a thread
        threading.Thread(target=worker, daemon=True).start()

    # ---- the Subtitle Band (Adrian, 11 Nov 2026) ----
    # A CinemaScope picture is so shallow that subtitles cover much of it. This puts a band
    # under the picture for them to fall on: any black bars the film has are trimmed off, the
    # picture goes to the top of the frame, and the band fills the space below it. New lines
    # can't be added to a picture without re-encoding it, so this is a long job.

    _BAND_LINES = 180           # the band's height, for a picture 1920 wide
    _BAND_MATCH_DB = 32.0       # the bottom of a frame this like the band picture IS the band

    def _save_band(self):
        """Save Video with Show Subtitle Band ticked: measure the picture, ask, then save."""
        film = self._vid["path"]
        if not self._subs["cues"] or not film or self._film_job is not None or not self._ffmpeg_path:
            return
        if not os.path.isfile(BAND_ART):
            messagebox.showerror("Subtitle Band", f"The band's picture is missing:\n\n{BAND_ART}", parent=self)
            return
        self._stop_playback()
        job = {"proc": None, "aborted": False}
        self._film_job = job        # nothing else starts while the picture is measured
        duration = self._vid["duration"]
        self._busy.show("Measuring the Picture...", "Looking for black bars around it.")

        def worker():
            box = self._measure_picture(film, duration)
            banded = self._band_named(film) or (box is not None
                                                                    and self._has_band(film, duration, box))
            speed = None
            if box is not None and not banded and not job["aborted"]:
                self._run_on_main(lambda: self._busy.set_detail(
                    "Timing a short piece of the film, to tell how long the save will take."))
                speed = self._time_band_sample(film, duration, box)

            def finish():
                self._film_job = None
                self._busy.hide()
                self._show_drift_busy()
                if job["aborted"] or self._vid["path"] != film:
                    return
                if banded:      # it has its band: only the subtitles need saving, as a quick copy
                    self._save_film(band=False)
                    return
                if box is None:
                    messagebox.showerror("Save Film", "Couldn't measure the picture in this film, so the band "
                                         "can't be added.\n\nUntick Show Subtitle Band to save it without the band.",
                                         parent=self)
                    return
                # A confirmation, as the picture is re-encoded. Wide films lose nothing; a
                # taller one shrinks to make room for the band, and that's said too.
                # The time is from two short pieces of this film saved just now, on this PC
                # (_time_band_sample). A fixed speed was far out: the same Cromwell took 1 h
                # 36 min overnight but 30 min in the day (Adrian, 11 Nov 2026).
                minutes = max(1, round((duration or 0) / (speed or self._BAND_SPEED_GUESS) / 60))
                if minutes < 60:
                    took = f"{minutes} minute{'s' if minutes != 1 else ''}"
                else:
                    hours, mins = divmod(5 * round(minutes / 5), 60)
                    took = f"{hours} hour{'s' if hours != 1 else ''}" + (f" {mins} minutes" if mins else "")
                words = (f"Save this film with the Subtitle Band?\n\nThe whole picture will be re-encoded: "
                         f"this will take roughly {took}.")
                keep = self._band_keeps(box)
                if keep < 0.995:
                    words += (f"\n\nThis film's picture is {box['aspect']:.2f}:1, so on a 16:9 screen "
                              f"the band makes it {keep:.0%} of its size.")
                words += "\n\nTo save without the band, choose No and untick Show Subtitle Band."
                if messagebox.askyesno("Save Film", words, parent=self):
                    self._save_film(band=box)
            self._run_on_main(finish)
        threading.Thread(target=worker, daemon=True).start()

    @staticmethod
    def _band_keeps(box):
        """How big the picture will be on a 16:9 screen with the band, compared with without
        it: 1.0 for a film wide enough that the band fits in the space it had anyway."""
        wide, high, band = box["wide"], box["h"], box["band"]
        return min(16 / wide, 9 / (high + band)) / min(16 / wide, 9 / high)

    def _has_band(self, film, duration, box):
        """Does this film already end in our band, whatever it's called? Its bottom lines are
        compared with the band's picture, part-way through the film."""
        wide, frame = box["frame_w"], box["frame_h"]
        lines = round(wide * self._BAND_LINES / 1920 / 2) * 2
        if not os.path.isfile(BAND_ART) or lines >= frame:
            return False
        graph = (f"[0:v:0]crop={wide}:{lines}:0:{frame - lines},format=yuv420p[film];"
                 f"[1:v]scale={wide}:{lines}:flags=lanczos,format=yuv420p[band];[film][band]psnr")
        cmd = [self._ffmpeg_path, "-hide_banner", "-ss", f"{(duration or 80) / 2:.2f}", "-i", film, "-i", BAND_ART,
               "-filter_complex", graph, "-frames:v", "1", "-f", "null", "-"]
        try:
            log = subprocess.run(cmd, capture_output=True, timeout=120, **SUBPROCESS_WINDOW_KWARGS).stderr
        except (OSError, subprocess.SubprocessError):
            return False
        found = re.search(r"PSNR.*?\by:(inf|[\d.]+)", log.decode("utf-8", "replace"))
        return found is not None and (found[1] == "inf" or float(found[1]) >= self._BAND_MATCH_DB)

    def _measure_picture(self, film, duration):
        """Where the picture is inside the frame, leaving out any black bars: a dict for
        _band_command, or None. FFmpeg's cropdetect at eight places through the film, and
        the largest area seen, because a dark scene can look smaller than the picture is."""
        try:
            done = subprocess.run([self._ffprobe_path, "-v", "error", "-select_streams", "v:0", "-show_entries",
                                   "stream=width,height,sample_aspect_ratio", "-of", "json", film],
                                  capture_output=True, text=True, timeout=30, **SUBPROCESS_WINDOW_KWARGS)
            stream = json.loads(done.stdout or "{}")["streams"][0]
            frame_w, frame_h = int(stream["width"]), int(stream["height"])
        except (OSError, subprocess.SubprocessError, TypeError, ValueError, KeyError, IndexError):
            return None
        sar = 1.0
        found = re.fullmatch(r"(\d+):(\d+)", str(stream.get("sample_aspect_ratio", "")))
        if found and int(found[1]) and int(found[2]):
            sar = int(found[1]) / int(found[2])
        left, top, right, bottom = frame_w, frame_h, 0, 0
        for n in range(1, 9):
            cmd = [self._ffmpeg_path, "-hide_banner", "-ss", f"{(duration or 80) * n / 9:.2f}", "-i", film,
                   "-map", "0:v:0", "-frames:v", "12", "-vf", "cropdetect=limit=24:round=2:reset=1", "-f", "null", "-"]
            try:
                log = subprocess.run(cmd, capture_output=True, timeout=120, **SUBPROCESS_WINDOW_KWARGS).stderr
            except (OSError, subprocess.SubprocessError):
                continue
            for w, h, x, y in re.findall(r"crop=(-?\d+):(-?\d+):(-?\d+):(-?\d+)", log.decode("utf-8", "replace")):
                w, h, x, y = int(w), int(h), int(x), int(y)
                if w > 0 and h > 0 and x >= 0 and y >= 0 and x + w <= frame_w and y + h <= frame_h:
                    left, top = min(left, x), min(top, y)
                    right, bottom = max(right, x + w), max(bottom, y + h)
        if right <= left or bottom <= top:
            return None
        left, top = left - left % 2, top - top % 2      # 4:2:0 needs even edges
        width, height = (right - left) & ~1, (bottom - top) & ~1
        wide = int(width * sar / 2) * 2                 # with square pixels
        return {"x": left, "y": top, "w": width, "h": height, "wide": wide,
                "band": round(wide * self._BAND_LINES / 1920 / 2) * 2, "aspect": wide / height,
                "frame_w": frame_w, "frame_h": frame_h}

    # Only if the sample can't be timed: Cromwell's daytime speed (4.6 x), rounded down.
    _BAND_SPEED_GUESS = 4.0
    _BAND_SAMPLES = (0.35, 0.65)    # where the timed pieces are, through the film
    _BAND_SAMPLE_SECONDS = 10
    _BAND_SAMPLE_SHARE = 0.85      # a whole save's speed, as a share of the timed pieces' speed
    # The band save's quality (CRF), the same as Little Freddy's starting Quality (Adrian,
    # 11 Nov 2026). On Cromwell, 18 made the file 1.46 times the original's size and 20 made
    # it 1.16 times; Freddy at 23 made it 0.84 times, looking the same.
    _BAND_CRF = 22
    _BAND_SETTLE = 60              # seconds of a band save before the panel gives the time left

    @staticmethod
    def _band_graph(box):
        """The band save's picture: cropped to the picture, square pixels, the band laid in
        under it. Its output is [picture]."""
        return (f"[0:v:0]crop={box['w']}:{box['h']}:{box['x']}:{box['y']},scale={box['wide']}:{box['h']},setsar=1,"
                f"pad={box['wide']}:{box['h'] + box['band']}:0:0:black,format=yuv420p[film];"
                f"[1:v]scale={box['wide']}:{box['band']}:flags=lanczos[band];"
                f"[film][band]overlay=0:{box['h']}:format=yuv420[picture]")

    def _time_band_sample(self, film, duration, box):
        """How many times the playing speed the band save will run, or None: two short
        pieces of the film are saved with the band exactly as the save does, to nothing.
        The speed is taken from FFmpeg's progress after its first report, so its start-up
        (opening the film, starting the encoder) doesn't count."""
        total_film = total_time = 0.0
        for where in self._BAND_SAMPLES:
            start = max(0.0, (duration or 0) * where)
            cmd = [self._ffmpeg_path, "-hide_banner", "-v", "error", "-nostats", "-progress", "pipe:1",
                   "-stats_period", "0.25", "-ss", f"{start:.2f}", "-t", str(self._BAND_SAMPLE_SECONDS),
                   "-i", film, "-i", BAND_ART, "-filter_complex", self._band_graph(box), "-map", "[picture]",
                   "-c:v", "libx264", "-crf", str(self._BAND_CRF), "-preset", "medium", "-an", "-sn", "-f", "null", "-"]
            first = last = None
            try:
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                        **SUBPROCESS_WINDOW_KWARGS)
                timer = threading.Timer(120, proc.kill)
                timer.start()
                for raw in proc.stdout:
                    key, _, value = raw.decode("utf-8", "replace").strip().partition("=")
                    if key == "out_time_us" and value.isdigit() and int(value) > 0:
                        point = (time.monotonic(), int(value) / 1_000_000)
                        first = first or point
                        last = point
                proc.wait()
                timer.cancel()
            except (OSError, subprocess.SubprocessError):
                continue
            if first and last and last[0] - first[0] > 0.2 and last[1] > first[1]:
                total_time += last[0] - first[0]
                total_film += last[1] - first[1]
        # A whole save runs a little slower than these short pieces (it writes the file, copies
        # the sound, and goes through every kind of scene). Cromwell at quality 22 with the PC
        # free: the estimate with two thirds said 28 minutes, the save took 20.5, about 90% of
        # the pieces' speed (Adrian, 11 Nov 2026). 85% keeps it a little on the safe side.
        return total_film / total_time * self._BAND_SAMPLE_SHARE if total_time > 0 else None

    # The subtitles in the band (12 Nov 2026, as Little Freddy 2.5). An SRT says nothing about
    # size, so in an MKV VLC draws it at its own size and the top line rose out of Cromwell's
    # band. So with the band an MKV gets ASS instead, its size and place fixed: Arial at 0.3
    # of the band's height (54 on Cromwell's 180-line band, as big as VLC draws this MP4's),
    # centred in the band. libass puts the lines one font size apart, and one line's ink
    # (capitals to the tail of a "y") is 0.815 of the size, 44 of 54; each subtitle gets the
    # bottom margin that centres its ink: 68 for one line, 41 for two.
    # An MP4 can't be centred: VLC ignores the place its text format gives (text marked for
    # the top still came out at the bottom). VLC puts its bottom 58 lines above the bottom
    # of Cromwell's 980, about a third of the band: _VLC_MP4_MARGIN_SHARE.
    # Nor does VLC take the track's size: it draws at its own size, which grows with the
    # frame's HEIGHT, while the band grows with the WIDTH, so on a 4:3 film (1440x1216 with
    # its band) the two lines rose 35 lines out of the band. VLC does follow a size given to
    # each line, as a share of the track's default (FFmpeg's 16; it writes a line's size
    # only when it differs). On Cromwell VLC's own size fits, so each line gets
    # 16 x (band / frame height) / (180 / 980): 10 on that 4:3 film, where VLC then drew
    # the lines from 1088 to 1164, inside its band (1080-1216).
    _BAND_FONT_SHARE = 0.3
    _BAND_INK_SHARE = 44 / 54
    _VLC_MP4_MARGIN_SHARE = 58 / 180
    _VLC_MP4_FIT = 180 / 980
    _MP4_DEFAULT_FONT = 16

    @classmethod
    def _vlc_mp4_font(cls, box):
        """The size each MP4 line gets with the band of `box` (see above)."""
        return max(4, round(cls._MP4_DEFAULT_FONT * box["band"] / (box["h"] + box["band"]) / cls._VLC_MP4_FIT))

    @classmethod
    def _band_save_ext(cls, film, band=True):
        """The kind of film Save offers first: the film's own, or MKV when it can't take it."""
        ext = os.path.splitext(film or "")[1].lower()
        if ext not in cls._FILM_SUB_CODEC or (band and ext == ".webm"):
            ext = ".mkv"
        return ext

    @classmethod
    def _band_margin(cls, band, lines):
        """The ASS bottom margin that centres `lines` lines in a band `band` lines high."""
        size = max(8, round(band * cls._BAND_FONT_SHARE))
        return max(0, round(band / 2 - size * (cls._BAND_INK_SHARE + lines - 1) / 2))

    def _band_ass(self, srt_path, ass_path, box, mp4=False):
        """The SRT at srt_path written to ass_path as ASS sized and centred in the band of
        `box` (see above). FFmpeg converts it (keeping italics); the style is replaced and
        each line given its margin. With `mp4`, for an MP4's text format instead: FFmpeg's
        own style kept, each line given its size for VLC. What went wrong, or ""."""
        try:
            done = subprocess.run([self._ffmpeg_path, "-hide_banner", "-v", "error", "-y", "-i", srt_path,
                                   "-map", "0:s:0", "-c:s", "ass", ass_path],
                                  capture_output=True, text=True, errors="replace", timeout=60,
                                  **SUBPROCESS_WINDOW_KWARGS)
            if done.returncode != 0:
                return done.stderr.strip()[-300:] or "FFmpeg could not convert them"
            with open(ass_path, encoding="utf-8-sig") as fh:
                whole = fh.read()
            events = whole[whole.index("[Events]"):]
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            return str(exc)
        if mp4:
            size = self._vlc_mp4_font(box)
            rows = []
            for row in whole.split("\n"):
                if row.startswith("Dialogue:"):
                    fields = row.split(",", 9)
                    if len(fields) == 10:
                        fields[9] = "{\\fs%d}" % size + fields[9]
                        row = ",".join(fields)
                rows.append(row)
            try:
                with open(ass_path, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write("\n".join(rows))
            except OSError as exc:
                return str(exc)
            return ""
        w, h, band = box["wide"], box["h"] + box["band"], box["band"]
        size = max(8, round(band * self._BAND_FONT_SHARE))
        side = round(w * 0.03)
        rows = []
        for row in events.split("\n"):
            if row.startswith("Dialogue:"):
                fields = row.split(",", 9)
                if len(fields) == 10:
                    fields[7] = str(self._band_margin(band, fields[9].count("\\N") + 1))
                    row = ",".join(fields)
            rows.append(row)
        header = ("[Script Info]\nScriptType: v4.00+\n"
                  f"PlayResX: {w}\nPlayResY: {h}\nScaledBorderAndShadow: yes\nWrapStyle: 0\n\n"
                  "[V4+ Styles]\n"
                  "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
                  "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
                  "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
                  f"Style: Default,Arial,{size},&H00FFFFFF,&H000000FF,&H00000000,&H80000000,0,0,0,0,"
                  f"100,100,0,0,1,{max(1, round(size / 27))},1,2,{side},{side},{self._band_margin(band, 2)},1\n\n")
        try:
            with open(ass_path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(header + "\n".join(rows))
        except OSError as exc:
            return str(exc)
        return ""

    @staticmethod
    def _band_command(cmd, film, box):
        """Save Film's FFmpeg command, changed to put the band under the picture. The band
        is a single picture laid over the padding, so the film's own frames and timing stay."""
        out = list(cmd)
        srt_tmp = out[out.index(film) + 2]
        part = out[-1]
        graph = SubtitleToolbox._band_graph(box)
        kind = out[out.index("-f") + 1]
        codec = out[out.index("-c:s") + 1]
        title = out[out.index("-metadata:s:s:0", out.index("-metadata:s:s:0") + 1) + 1]   # "title=English"...
        disposition = out[out.index("-disposition:s:0") + 1]                              # ... and its flags
        return [out[0], "-hide_banner", "-v", "error", "-nostats", "-progress", "pipe:1", "-y",
                "-fflags", "+genpts", "-i", film, "-i", BAND_ART, "-i", srt_tmp,
                "-filter_complex", graph, "-map", "[picture]", "-map", "0:a?", "-map", "2:0",
                "-c:v", "libx264", "-crf", str(SubtitleToolbox._BAND_CRF), "-preset", "medium", "-c:a", "copy", "-c:s", codec,
                "-metadata:s:s:0", "language=eng", "-metadata:s:s:0", title,
                "-disposition:s:0", disposition, "-f", kind, part]

    def _follow_band(self, proc, length, started, name):
        """Reads FFmpeg's progress until it ends, showing how far it's got. Its error text back."""
        errors, shown = [], 0.0
        for raw in proc.stdout:
            line = raw.decode("utf-8", "replace").strip()
            key, _, value = line.partition("=")
            if key == "out_time_us":
                try:
                    done = int(value) / 1_000_000
                except ValueError:
                    continue
                now = time.monotonic()
                if length > 0 and done > 0 and now - shown >= 2:
                    shown = now
                    part = min(done / length, 1.0)
                    if now - started < self._BAND_SETTLE:
                        # The first minute's speed wanders (Cromwell's first save said 21 minutes,
                        # then 30), so the time left waits for a minute of real progress (Adrian,
                        # 11 Nov 2026).
                        text = (f"{name}\n\n{part * 100:.0f}% done.\n"
                                "Estimation in progress, please wait about 1 minute.")
                    else:
                        left = round((now - started) * (1 - part) / part / 60)
                        if left < 1:
                            when = "under a minute"
                        elif left < 60:
                            when = f"about {left} minute{'s' if left != 1 else ''}"
                        else:
                            hours, mins = divmod(5 * round(left / 5), 60)
                            when = (f"about {hours} hour{'s' if hours != 1 else ''}"
                                    + (f" {mins} minutes" if mins else ""))
                        text = f"{name}\n\n{part * 100:.0f}% done, {when} left."
                    self._run_on_main(lambda t=text: self._busy.set_detail(t))
            elif line and not re.fullmatch(r"[a-z_0-9.]+=.*", line):
                errors.append(line)
        proc.wait()
        return "\n".join(errors[-20:])

    def _abort_band(self):
        job = self._film_job
        if job is None or not messagebox.askyesno("Subtitle Band", "Stop making this film?\n\n"
                                                  "It can't carry on later: it would start again from the beginning.",
                                                  icon="warning", parent=self):
            return
        if self._film_job is job:   # it may have finished while the question was up
            job["aborted"] = job["stopped"] = True
            if job["proc"]:
                job["proc"].kill()

    # ---- the time ----

    @staticmethod
    def _parse_timecode(text):
        text = text.strip()
        if not text:
            return None
        try:
            seconds = 0.0
            for field in text.split(":"):
                seconds = seconds * 60 + float(field)
            return seconds
        except ValueError:
            return None

    @staticmethod
    def _format_timecode(seconds):
        seconds = max(0.0, seconds)
        return f"{int(seconds // 3600):02d}:{int(seconds % 3600 // 60):02d}:{seconds % 60:05.2f}"

    def _show_time(self, seconds):
        self._time_entry.delete(0, "end")
        self._time_entry.insert(0, self._format_timecode(seconds))

    def _on_time_slide(self, seconds):
        self._stop_playback(grab=False)
        self._frame_time = seconds
        self._show_time(seconds)
        self._schedule_render(delay=1)  # the line moves at once; the picture follows
        if self._grab_job:
            self.after_cancel(self._grab_job)
        self._grab_job = self.after(120, lambda: self._grab_frame(seconds))

    def _on_time_typed(self, _event=None):
        seconds = self._parse_timecode(self._time_entry.get())
        if seconds is None or not self._vid["duration"]:
            self._show_time(self._frame_time)
            return "break"
        self._go_to_time(seconds)
        self._canvas.focus_set()
        return "break"

    def _go_to_end(self):
        """The film's last picture; if it was playing, it stops there (Play at the very end starts again).
        A file's length can run on past its picture (another track is longer: The Court Jester's clip
        by 1.8 s), so it steps back from the end until there's a frame to show."""
        if self._vid["duration"]:
            self._stop_playback(grab=False)
            self._go_to_time(self._vid["duration"], back_off=0.25)

    def _go_to_time(self, seconds, back_off=0):
        duration = self._vid["duration"]
        if not duration:
            return
        seconds = min(max(0.0, seconds), max(duration - 0.05, 0.0))
        playing = self._stop_playback(grab=False)
        self._time_slider.set(seconds)
        self._show_time(seconds)
        if playing:
            self._start_playback(seconds)  # jumping while playing carries on playing
        else:
            self._frame_time = seconds
            self._schedule_render(delay=1)
            self._grab_frame(seconds, back_off)

    def _step_time(self, seconds=0, frames=0):
        if self._vid["duration"]:
            self._go_to_time(self._frame_time + seconds + frames / (self._vid["fps"] or 25.0))

    def _jump_line(self, direction):
        """To the start of the next (or previous) line, as it's timed now."""
        cues = self._subs["cues"]
        if not cues or not self._vid["duration"]:
            return
        if self._adv_shown:     # Advanced Timing Adjustments: the line before / after is chosen too
            self._adv_step(direction)
            return
        if self._ed_shown:      # the Subtitle Editor: the same
            self._ed_step(direction)
            return
        shift = self._subs["offset_ms"] / 1000
        t = self._frame_time
        starts = [c["start"] + shift for c in cues]
        if direction > 0:
            i = bisect.bisect_right(starts, t + 0.05)
            if i < len(starts):
                self._go_to_time(starts[i])
        else:
            i = bisect.bisect_left(starts, t - 0.05) - 1
            if i >= 0:
                self._go_to_time(starts[i])

    # ---- the picture ----

    def _grab_frame(self, seconds, back_off=0):
        """Read the frame at `seconds` in the background, then redraw. With back_off, no frame
        there means trying that much earlier (twice as far back each time)."""
        self._grab_job = None
        path = self._vid["path"]
        if not path or not self._ffmpeg_path:
            if path:
                self._preview_message = "FFmpeg wasn't found, so the picture can't be shown."
            return
        self._grab_id += 1
        grab_id = self._grab_id
        # Square pixels (iw*sar), so a DVD's picture isn't squashed.
        scale = f"scale='trunc(iw*sar/2)*2':ih,setsar=1,scale=w='min({self._GRAB_MAX_WIDTH},iw)':h=-2"
        cmd = [self._ffmpeg_path, "-hide_banner", "-v", "error", "-ss", f"{seconds:.3f}", "-i", path,
               "-map", "0:v:0", "-frames:v", "1", "-vf", scale, "-f", "image2pipe", "-c:v", "bmp", "-"]

        def worker():
            img = None
            try:
                result = subprocess.run(cmd, capture_output=True, timeout=30, stdin=subprocess.DEVNULL,
                                        **SUBPROCESS_WINDOW_KWARGS)
                if result.returncode == 0 and result.stdout:
                    img = PilImage.open(io.BytesIO(result.stdout))
                    img.load()
                    img = img.convert("RGB")
            except Exception:
                img = None

            def done():
                if grab_id != self._grab_id or path != self._vid["path"]:
                    return
                if img is None and 0 < back_off <= 32 and seconds > 0:
                    earlier = max(0.0, seconds - back_off)
                    self._time_slider.set(earlier)
                    self._show_time(earlier)
                    self._frame_time = earlier
                    self._grab_frame(earlier, back_off * 2)
                    return
                if img is None:
                    self._frame = None
                    self._preview_message = "Couldn't read a frame at this point in the video."
                else:
                    self._frame = img
                    self._frame_time = seconds
                self._schedule_render(delay=1)
            self._run_on_main(done)

        threading.Thread(target=worker, daemon=True).start()

    _CHECKER = ("#ffffff", "#dcdcdc")  # pale "transparent" squares, so black edges stand out (as in Freddy)
    _CHECKER_SQUARE = 8                # square size in pixels, before display scaling

    def _checkerboard(self, cw, ch):
        """Light grey and white squares filling the cw x ch preview, like a
        photo editor's 'transparent' background (copied from Little Freddy).
        Made once per preview size, then reused."""
        cached = getattr(self, "_checker_cache", None)
        if cached and cached[0] == (cw, ch):
            return cached[1]
        sq = max(4, round(self._CHECKER_SQUARE * ctk.ScalingTracker.get_window_scaling(self)))
        cols, rows = -(-cw // sq), -(-ch // sq)
        # One pixel per square (0 = white, 1 = grey), then each blown up to a square.
        cells = bytes((x + y) % 2 for y in range(rows) for x in range(cols))
        board = PilImage.frombytes("P", (cols, rows), cells)
        board.putpalette([int(c[i:i + 2], 16) for c in self._CHECKER for i in (1, 3, 5)])
        board = board.resize((cols * sq, rows * sq), PilImage.NEAREST).crop((0, 0, cw, ch)).convert("RGB")
        photo = ImageTk.PhotoImage(board)
        self._checker_cache = ((cw, ch), photo)
        return photo

    def _schedule_render(self, delay=30):
        if self._render_job:
            self.after_cancel(self._render_job)
        self._render_job = self.after(delay, self._render)

    def _render(self):
        self._render_job = None
        c = self._canvas
        c.delete("all")
        cw, ch = max(1, c.winfo_width()), max(1, c.winfo_height())
        c.create_image(0, 0, anchor="nw", image=self._checkerboard(cw, ch))
        if self._frame is None:
            # Dark text: it sits on the pale checkerboard.
            c.create_text(cw / 2, ch / 2, text=self._preview_message, fill=INSET, font=(UI_FONT, 13),
                          justify="center")
            self._show_line_info()
            return
        picture, band_lines = self._frame, 0
        box = self._band_for_preview()
        if box is not None:     # as the saved film will be: no bars, the band under the picture
            fw, fh = picture.size
            picture = picture.crop((round(box["x"] / box["frame_w"] * fw), round(box["y"] / box["frame_h"] * fh),
                                    round((box["x"] + box["w"]) / box["frame_w"] * fw),
                                    round((box["y"] + box["h"]) / box["frame_h"] * fh)))
            band_lines = max(1, round(picture.width * box["band"] / box["wide"]))
        fw, fh = picture.width, picture.height + band_lines
        scale = min((cw - 8) / fw, (ch - 8) / fh)
        w, h = max(1, int(fw * scale)), max(1, int(fh * scale))
        picture_h = max(1, round(picture.height * scale)) if band_lines else h
        resample = PilImage.BILINEAR if self._play is not None else PilImage.LANCZOS
        self._photo = ImageTk.PhotoImage(picture.resize((w, picture_h), resample))
        x, y = (cw - w) // 2, (ch - h) // 2
        c.create_image(x, y, image=self._photo, anchor="nw")
        if band_lines and h > picture_h:
            c.create_image(x, y + picture_h, image=self._band_picture(w, h - picture_h), anchor="nw")
        self._draw_subtitle((x, y, w, h), box if band_lines else None)
        self._show_line_info()
        if self._drift_shown:
            self._drift_playhead()
        if self._adv_shown:
            self._adv_follow()
        if self._ed_shown:
            self._ed_follow()

    def _lines_at(self, t):
        """The lines showing at film time `t`, as they're timed now."""
        s = self._subs
        if not s["cues"]:
            return []
        t -= s["offset_ms"] / 1000
        i = bisect.bisect_right(s["starts"], t)
        return [cue for cue in s["cues"][max(0, i - 4):i] if cue["end"] > t]

    def _draw_subtitle(self, box, band=None):
        """The line being spoken, over the bottom of the picture `box`: white
        with a black edge, sized to the picture, as a TV shows them (as in Freddy).
        With the band showing (`band`, its box) they're drawn as the saved film shows
        them in VLC: Arial at the band's size, centred in the band for an MKV, and
        where VLC puts them for an MP4 (see _band_ass)."""
        if not self._show_subs_var.get():
            return
        now = self._lines_at(self._frame_time)
        if not now:
            return
        x, y, w, h = box
        text = "\n".join(cue["words"] for cue in now)
        if band:
            # libass's font size is the font's whole height (Arial's ascent + descent, 1.149
            # of its em); Tk's negative size is the em, so 54 is a Tk size of 47.
            # The kind Save offers first decides: an MP4 as VLC draws it (its own size, 54 on
            # 980 lines and in step with the height, times the line's share of 16), an MKV
            # sized and centred as _band_ass writes it.
            lines = band["band"]
            out_h = band["h"] + lines
            scale = h / out_h
            if self._band_save_ext(self._vid.get("path")) in (".mp4", ".m4v", ".mov"):
                ass_size = 54 * out_h / 980 * self._vlc_mp4_font(band) / self._MP4_DEFAULT_FONT
                margin = lines * self._VLC_MP4_MARGIN_SHARE
            else:
                ass_size = max(8, round(lines * self._BAND_FONT_SHARE))
                margin = self._band_margin(lines, text.count("\n") + 1)
            size, family = max(6, round(ass_size / 1.149 * scale)), "Arial"
            base, edge = y + h - margin * scale, max(1, round(max(1, round(ass_size / 27)) * scale))
            wrap = w * 0.94
        else:
            size, family = max(11, round(h * 0.05)), UI_FONT
            base, edge, wrap = y + h - h * 0.05, max(1, round(size / 14)), w * 0.9
        font = (family, -size, "italic") if all(cue["italic"] for cue in now) else (family, -size)
        c = self._canvas
        cx = x + w / 2
        for dx in (-edge, 0, edge):
            for dy in (-edge, 0, edge):
                if dx or dy:
                    c.create_text(cx + dx, base + dy, text=text, fill="#000000", font=font, anchor="s",
                                  justify="center", width=wrap)
        c.create_text(cx, base, text=text, fill="#ffffff", font=font, anchor="s", justify="center", width=wrap)

    def _show_line_info(self):
        """Under the picture: the line showing now, or the next one, with its times as moved."""
        s = self._subs
        if not s["cues"]:
            self._set_line_info("", "", "")
            return
        shift = s["offset_ms"] / 1000
        t = self._frame_time - shift
        i = bisect.bisect_right(s["starts"], t) - 1
        if i >= 0 and s["cues"][i]["end"] > t:
            label = "CURRENT CAPTION"
        else:
            i += 1
            label = "NEXT CAPTION"
        if i >= len(s["cues"]):
            self._set_line_info("AFTER THE LAST CAPTION", "", "")
            return
        cue = s["cues"][i]
        words = cue["words"].replace("\n", " / ")
        # the bigger letters (15) fit fewer words: cut them to the room left after the line number and times
        room = self._line_info.winfo_width() - 36 - self._line_mono.measure(f"{label}: Line {i + 1:,}"
                                                                           "00:00:00,000 → 00:00:00,000")
        most = max(20, room // self._line_mono.measure("0"))
        if len(words) > most:
            words = words[:most - 1] + "…"
        self._set_line_info(f"{label}: Line {i + 1:,}",
                            f"{srt_stamp(cue['start'] + shift)} → {srt_stamp(cue['end'] + shift)}", words)

    def _set_line_info(self, head, times, words):
        for part, text in ((self._line_head, head), (self._line_times, times), (self._line_words, words)):
            if part.cget("text") != text:
                part.configure(text=text)

    # ---- Play: moving, with sound (from Freddy, without the edits) ----

    def _toggle_playback(self):
        if self._play is not None:
            self._stop_playback()
        else:
            self._start_playback(self._frame_time)

    def _start_playback(self, seconds):
        """Play from `seconds`: ffmpeg decodes the frames to raw RGB at a modest
        size in one thread, and the sound in another (SoundStream); each frame
        is shown when it's due, skipping any we're too late for."""
        duration = self._vid["duration"]
        if not duration or self._frame is None or not self._ffmpeg_path:
            return
        self._stop_playback(grab=False)
        if seconds >= duration - 0.1:
            seconds = 0.0
        length = duration - seconds
        fps = self._vid["fps"] or 25.0
        fw, fh = self._frame.size
        w = min(fw, self._PLAY_MAX_WIDTH, max(320, self._canvas.winfo_width()))
        w -= w % 2
        h = max(2, round(w * fh / fw / 2) * 2)
        path = self._vid["path"]
        self._grab_id += 1  # a still frame on its way mustn't land mid-play
        if self._grab_job:
            self.after_cancel(self._grab_job)
            self._grab_job = None
        sound = None
        if self._vid["audio"]:
            sound_cmd = [self._ffmpeg_path, "-hide_banner", "-v", "error", "-ss", f"{seconds:.3f}", "-i", path,
                         "-t", f"{length:.3f}", "-map", "0:a:0", "-vn", "-sn", "-dn", "-af", ts.KEEP_TIME,
                         "-ac", "2", "-ar", str(SoundStream.RATE), "-f", "s16le", "-"]
            try:
                sound = SoundStream(sound_cmd)
            except Exception:
                sound = None
        play = {"start": seconds, "length": length, "fps": fps, "size": (w, h), "stop": False,
                "frames": queue.Queue(maxsize=24), "done": False, "proc": None, "sound": sound,
                "clock0": None, "anchor": None, "index": 0}
        self._play = play
        self._play_btn.configure(text="❚❚  Pause")
        cmd = [self._ffmpeg_path, "-hide_banner", "-v", "error", "-ss", f"{seconds:.3f}", "-i", path,
               "-t", f"{length:.3f}", "-map", "0:v:0",
               "-vf", f"fps={fps:.6f},scale='trunc(iw*sar/2)*2':ih,setsar=1,scale={w}:{h}",
               "-an", "-sn", "-dn", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]

        def worker():
            try:
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                        stdin=subprocess.DEVNULL, **SUBPROCESS_WINDOW_KWARGS)
                full_speed(proc)
            except Exception:
                play["done"] = True
                return
            play["proc"] = proc
            frame_bytes = w * h * 3
            while not play["stop"]:
                data = proc.stdout.read(frame_bytes)
                if len(data) < frame_bytes:
                    break
                while not play["stop"]:
                    try:
                        play["frames"].put(data, timeout=0.1)
                        break
                    except queue.Full:
                        pass
            play["done"] = True
            try:
                proc.kill()
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()
        self.after(1, lambda: self._playback_tick(play))

    def _playback_clock(self, play):
        """Seconds played so far: the sound's own position while it's heard
        (so the picture keeps with it), otherwise the system clock."""
        now = time.monotonic()
        sound = play["sound"]
        position = sound.position() if sound is not None else None
        if position:
            play["anchor"] = (position, now)
            return position
        if play["anchor"]:
            heard, at = play["anchor"]
            return heard + now - at
        return now - play["clock0"]

    def _playback_tick(self, play):
        if play is not self._play:
            return
        frames = play["frames"]
        if play["clock0"] is None:
            if frames.qsize() < self._PLAY_PREBUFFER and not play["done"]:
                self.after(10, lambda: self._playback_tick(play))
                return
            play["clock0"] = time.monotonic()
            if play["sound"] is not None:
                play["sound"].go()
        due = int(self._playback_clock(play) * play["fps"])
        latest = None
        while play["index"] <= due:  # skip frames we're too late for
            try:
                latest = frames.get_nowait()
            except queue.Empty:
                break
            play["index"] += 1
        if latest is not None:
            self._frame = PilImage.frombuffer("RGB", play["size"], latest, "raw", "RGB", 0, 1)
            self._frame_time = play["start"] + (play["index"] - 1) / play["fps"]
            self._time_slider.set(self._frame_time)
            if not self._typing():
                self._show_time(self._frame_time)
            self._render()
        if play["done"] and frames.empty():
            self._stop_playback(grab=self._frame_time < self._vid["duration"] - 0.1)
            return
        self.after(5, lambda: self._playback_tick(play))

    def _stop_playback(self, grab=True):
        """Stop Play, if it's playing (True if it was). grab=True reads the
        frame where it stopped at full size, for a sharp still."""
        play = self._play
        if play is None:
            return False
        self._play = None
        play["stop"] = True
        if play["proc"] is not None:
            try:
                play["proc"].kill()
            except Exception:
                pass
        if play["sound"] is not None:
            play["sound"].stop()
        self._play_btn.configure(text="▶  Play")
        if grab and self._vid["path"]:
            self._grab_frame(self._frame_time)
        return True

    # ---- closing ----

    def _close_project(self):
        """File > Close Project (Ctrl+W), as in Little Freddy: back to how the app
        starts, with the app still open: no film, no subtitles, no cross-check files,
        an empty converter list and a fresh Whisper log, with the Drift Workspace in
        front. Asks first if the timing or the cross-check's corrections haven't been
        saved; not while something is still running. Settings are kept."""
        title = "Close Project"
        for running, words in ((self._whisper_job, "Whisper is still transcribing"),
                               (self._find, "Find Timing is still listening"),
                               (self._film_job, "The film with subtitles is still being saved"),
                               (self._cc["running"], "The cross-check is still running"),
                               (self._conv["running"], "The converter is still running"),
                               (self._drift["job"], "Measure Drift is still listening")):
            if running:
                messagebox.showinfo(title, f"{words}. Wait for it to finish, or Abort it, then close "
                                    "the project.", parent=self)
                return
        if (not self._ok_to_drop_timing(title) or not self._ok_to_drop_whisper(title)
                or not self._ok_to_drop_check(title)):
            return
        self._recovery_drop()
        self._stop_line_sound()
        self._stop_playback(grab=False)
        self._adv_stop_sound()
        self._adv.update(film=None, peaks=None, speech=[], speech_film=None, sel=None, message="")
        self._aw["note"].configure(text="")
        self._grab_id += 1  # a frame still being read for the old film is dropped
        self._notice.hide()
        self._vid = {"path": None, "duration": 0.0, "fps": 25.0, "audio": 0}
        self._set_title()
        self._subs = {"path": None, "cues": [], "starts": [], "offset_ms": 0, "saved_ms": 0}
        self._frame = None
        self._frame_time = 0.0
        self._preview_message = self._START_MESSAGE
        self._time_slider.configure(to=1)
        self._time_slider.set(0)
        self._time_entry.delete(0, "end")
        self._time_entry.insert(0, "--:--:--")
        self._timing_note.configure(text="")
        # Whisper: the last SRT, its name and the log go.
        self._whisper_out = self._whisper_last = self._whisper_film = self._whisper_pending = None
        w = self._wh
        w["bar"].set(0)
        w["result"].configure(text="")
        w["status"].configure(text="", text_color=TEXT)
        w["log"].configure(state="normal")
        w["log"].delete("1.0", "end")
        w["log"].configure(state="disabled")
        self._whisper_log_start()
        # Cross-check and the converter: their files go.
        self._cc.update({"trans": None, "online": None, "result": None, "rejected": set(), "deleted": set(), "out": None,
                         "saved": None, "trans_text": None})
        for key in ("found", "summary", "saved"):
            self._ccw[key].configure(text="")
        self._fill_check_tree()
        self._conv["items"] = []
        self._cvw["status"].configure(text="")
        self._fill_convert_tree()
        self._refresh_all()
        self._refresh_convert()
        self._schedule_render(delay=1)
        self._set_workspace(self._DRIFT)
        self.focus_set()

    def _on_close(self):
        if self._whisper_job is not None and not messagebox.askyesno(
                "Close", "Whisper is still transcribing. Close anyway, and lose what it has done?",
                icon="warning", parent=self):
            return
        if not self._ok_to_drop_timing("Close"):
            return
        if not self._ok_to_drop_whisper("Close"):
            return
        if not self._ok_to_drop_check("Close"):
            return
        if self._film_job is not None:
            if not messagebox.askyesno("Close", "The film with subtitles is still being saved. "
                                       "Close anyway, and stop it?", icon="warning", parent=self):
                return
            self._film_job["aborted"] = True
            if self._film_job["proc"]:
                self._film_job["proc"].kill()
        self._stop_line_sound()
        self._stop_playback(grab=False)
        self._abort_find()
        self._abort_drift()
        self._adv_stop_sound()
        self._abort_whisper()
        self._conv["stop"] = True
        self._recovery_drop()
        self._recovery["on"] = False
        self.destroy()


if __name__ == "__main__":
    toolbox = SubtitleToolbox()
    toolbox.after(800, toolbox._start_recovery)    # once the window is up
    toolbox.mainloop()
