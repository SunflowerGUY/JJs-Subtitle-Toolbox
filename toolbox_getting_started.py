"""JJ's Subtitle Toolbox: the Getting Started window (CustomTkinter), a short picture tour of
the six workspaces. Shown at startup (until "Show at Startup" is unticked) and from
Help > Getting Started (2 December 2026). The same kind of window as Little Freddy's.

    import toolbox_getting_started as started
    window = started.show_getting_started(app, on_close=None, show_at_startup=True,
                                          on_startup_change=None)

A floating window: NEXT steps through Welcome, the six workspaces (each headed by its own
rainbow tab, as in the app) and a closing page. Nothing is sent anywhere.
"""

import math
import tkinter as tk

import customtkinter as ctk

# The Toolbox's dashboard palette.
BG, CARD, CARD_2, INSET = "#0b1020", "#151c33", "#1b2442", "#0f1529"
BORDER, TEXT, MUTED, DISABLED = "#2a3458", "#e6e9f5", "#8b93b5", "#566086"
BLUE, GREEN, AMBER, RED = "#3d8bff", "#34d399", "#fbbf24", "#f87171"
ORANGE = "#fb923c"

# The six workspace tabs, in order: (short name, full colour, muted colour, ink on the colour).
# The colours are the app's rainbow (toolbox_tabs.py).
TABS = (("Automatic Timing", "#ff2600", "#ffc5ba", "#ffffff"),
        ("Manual Timing", "#ff7a00", "#ffdbba", "#000000"),
        ("Advanced Timing", "#ffe500", "#fff8ba", "#000000"),
        ("Whisper & Cross-check", "#00f020", "#bafbc3", "#000000"),
        ("Editor", "#006afe", "#bad7ff", "#ffffff"),
        ("Converter", "#7f00ff", "#ddb9ff", "#ffffff"))

WIDTH = 800          # the pictures are drawn on a 800 x ART_H canvas, then scaled
ART_H = 200


def mix(a, b, t):
    a, b = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (a, b)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def light(colour):
    """A workspace colour lightened so it reads on the dark background (the violet needs it)."""
    return mix(colour, "#ffffff", 0.3)


class Pen:
    """Draws on a canvas in 'design' units (800 wide), scaled by the screen scaling."""

    def __init__(self, canvas, px):
        self.c, self.px = canvas, px
        self._fonts = {}

    def s(self, v):
        return v * self.px

    def font(self, size, bold=False):
        size = {9: 11, 10: 12}.get(size, size)     # nothing too small to read
        key = (size, bold)
        if key not in self._fonts:
            self._fonts[key] = ctk.CTkFont(size=max(8, round(size * self.px)), weight="bold" if bold else "normal")
        return self._fonts[key]

    def _w(self, width):
        return max(1, round(width * self.px))

    def rect(self, x0, y0, x1, y1, fill="", outline="", width=1, dash=None):
        return self.c.create_rectangle(self.s(x0), self.s(y0), self.s(x1), self.s(y1), fill=fill,
                                       outline=outline, width=self._w(width) if outline else 0, dash=dash)

    def rrect(self, x0, y0, x1, y1, r=8, fill="", outline="", width=1):
        r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
        pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1,
               x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
        return self.c.create_polygon([self.s(p) for p in pts], smooth=True, fill=fill, outline=outline,
                                     width=self._w(width) if outline else 0)

    def poly(self, pts, fill="", outline="", width=1):
        return self.c.create_polygon([self.s(p) for p in pts], fill=fill, outline=outline,
                                     width=self._w(width) if outline else 0)

    def line(self, pts, fill=TEXT, width=1, dash=None, arrow=None):
        return self.c.create_line([self.s(p) for p in pts], fill=fill, width=self._w(width), dash=dash,
                                  arrow=arrow, capstyle="round", joinstyle="round")

    def oval(self, x0, y0, x1, y1, fill="", outline="", width=1):
        return self.c.create_oval(self.s(x0), self.s(y0), self.s(x1), self.s(y1), fill=fill, outline=outline,
                                  width=self._w(width) if outline else 0)

    def text(self, x, y, text, size=11, bold=False, fill=TEXT, anchor="w"):
        return self.c.create_text(self.s(x), self.s(y), text=text, font=self.font(size, bold), fill=fill,
                                  anchor=anchor)

    def stroked(self, x, y, text, size, fill="#ffffff", stroke="#000000", anchor="center"):
        """White capitals with a black outline, as the app's tabs have them."""
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1)):
            self.c.create_text(self.s(x) + dx * self.px, self.s(y) + dy * self.px, text=text,
                               font=self.font(size, True), fill=stroke, anchor=anchor)
        self.c.create_text(self.s(x), self.s(y), text=text, font=self.font(size, True), fill=fill, anchor=anchor)

    def measure(self, text, size=11, bold=False):
        return self.font(size, bold).measure(text) / self.px

    def pill(self, x, y, text, fill, ink="#ffffff", size=10, bold=True, pad=8, h=18, outline=""):
        """A small rounded label; returns the x where it ends."""
        w = self.measure(text, size, bold) + 2 * pad
        self.rrect(x, y, x + w, y + h, r=h / 2, fill=fill, outline=outline)
        self.text(x + w / 2, y + h / 2 + 0.5, text, size, bold, ink, "center")
        return x + w

    def button(self, x0, y0, x1, y1, text, fill, ink="#ffffff", size=11, outline=""):
        self.rrect(x0, y0, x1, y1, r=7, fill=fill, outline=outline)
        self.text((x0 + x1) / 2, (y0 + y1) / 2 + 0.5, text, size, True, ink, "center")


# ---------------------------------------------------------------- the tab headings

def draw_heading(pen, active, width=WIDTH):
    """The workspace tabs as the app draws them (a rainbow of card-index tabs). active: 0..5
    puts that tab in front and mutes the others; None shows all six in full colour."""
    h, strip = 40, 5
    r, x = 10, 8
    for i, (name, colour, muted, ink) in enumerate(TABS):
        front = active is None or i == active
        size = 13 if front else 12
        w = pen.measure(name.upper(), size, True) + (28 if front else 22)
        top = 0 if front else 7
        fill = colour if front else muted
        pen.c.create_arc(pen.s(x), pen.s(top), pen.s(x + 2 * r), pen.s(top + 2 * r), start=90, extent=90,
                         fill=fill, outline=fill)
        pen.c.create_arc(pen.s(x + w - 2 * r), pen.s(top), pen.s(x + w), pen.s(top + 2 * r), start=0,
                         extent=90, fill=fill, outline=fill)
        pen.rect(x + r, top, x + w - r, top + r, fill=fill)
        pen.rect(x, top + r, x + w, h, fill=fill)
        if front:
            pen.stroked(x + w / 2, (top + h) / 2 + 1, name.upper(), size)
        else:
            pen.text(x + w / 2, (top + h) / 2 + 1, name.upper(), size, True, "#333333", "center")
        x += w + 2
    if active is None:
        part = width / len(TABS)
        for i, tab in enumerate(TABS):
            pen.rect(i * part, h, (i + 1) * part + 1, h + strip, fill=tab[1])
    else:
        pen.rect(0, h, width, h + strip, fill=TABS[active][1])


# ---------------------------------------------------------------- the pictures

def card(p, x0, y0, x1, y1, fill=CARD_2, r=8):
    p.rrect(x0, y0, x1, y1, r=r, fill=fill, outline=BORDER)


def scene(p, x0, y0, x1, y1, words=None):
    """A little landscape standing in for a film frame, with a subtitle over it."""
    w, h = x1 - x0, y1 - y0
    p.rect(x0, y0, x1, y0 + h * 0.62, fill="#4f86d6")
    p.rect(x0, y0 + h * 0.62, x1, y1, fill="#3c8a4c")
    p.oval(x0 + w * 0.68, y0 + h * 0.1, x0 + w * 0.68 + h * 0.24, y0 + h * 0.1 + h * 0.24, fill="#ffd45c")
    p.poly([x0, y0 + h * 0.62, x0 + w * 0.22, y0 + h * 0.28, x0 + w * 0.46, y0 + h * 0.62], fill="#3a4f7a")
    p.poly([x0 + w * 0.3, y0 + h * 0.62, x0 + w * 0.58, y0 + h * 0.22, x0 + w * 0.9, y0 + h * 0.62], fill="#27375a")
    if words:
        p.stroked((x0 + x1) / 2, y1 - 14, words, 12, fill="#ffffff")


def art_welcome(p):
    """Your film and subtitles -> six workspaces -> your new subtitles."""
    card(p, 2, 2, WIDTH - 2, ART_H - 2, fill=CARD, r=12)
    card(p, 18, 38, 128, 94, fill=INSET)
    scene(p, 26, 44, 120, 78)
    p.text(73, 86, "Your film", 11, True, TEXT, "center")
    card(p, 18, 104, 128, 160, fill=INSET)
    for k in range(4):
        p.rrect(30, 114 + k * 9, 116 - (k % 2) * 16, 119 + k * 9, r=2, fill="#8b93b5")
    p.text(73, 152, "Its subtitles", 11, True, TEXT, "center")
    x = 150
    for i, (name, colour, _m, ink) in enumerate(TABS):
        p.rrect(x, 36, x + 90, 164, r=10, fill=mix(CARD_2, colour, 0.14), outline=colour, width=2)
        p.rrect(x, 36, x + 90, 62, r=10, fill=colour)
        p.rect(x, 50, x + 90, 62, fill=colour)
        p.text(x + 45, 49.5, f"Ctrl+{i + 1}", 12, True, ink, "center")
        words = name.replace(" & ", "\n& ").replace(" ", "\n", 1) if "\n" not in name else name
        p.text(x + 45, 106, words, 12, True, TEXT, "center")
        x += 96
    p.line((130, 100, 146, 100), fill=MUTED, width=2, arrow="last")
    p.line((728, 100, 742, 100), fill=MUTED, width=2, arrow="last")
    card(p, 744, 70, 790, 130, fill=INSET)
    p.text(767, 92, "SRT", 12, True, GREEN, "center")
    p.text(767, 110, "new", 11, False, MUTED, "center")


def art_drift(p):
    """Automatic Timing: the drift chart, and the numbered steps."""
    card(p, 2, 2, WIDTH - 2, ART_H - 2, fill=CARD, r=12)
    card(p, 18, 14, 478, 186, fill=INSET)
    zero = 134
    p.text(28, 26, "How far out each line is", 11, True, MUTED)
    for k in range(4):
        p.line((50, zero - k * 30, 466, zero - k * 30), fill="#1c2748", width=1)
    p.line((50, zero, 466, zero), fill=GREEN, width=1, dash=(4, 3))
    p.text(44, zero, "0", 10, False, MUTED, "e")
    for i in range(16):
        x = 62 + i * 26
        p.oval(x - 4, zero - (4 + i * 5.6) - 4, x + 4, zero - (4 + i * 5.6) + 4, fill=RED)
        p.oval(x - 4, zero - 4, x + 4, zero + 4, fill=GREEN)
    p.text(62, zero + 20, "start of the film", 11, False, MUTED)
    p.text(466, zero + 20, "end", 11, False, MUTED, "e")
    p.oval(300, 30, 310, 40, fill=RED)
    p.text(315, 35.5, "before", 11, False, TEXT)
    p.oval(372, 30, 382, 40, fill=GREEN)
    p.text(387, 35.5, "after", 11, False, TEXT)
    p.text(28, 178, "Frame-rate mismatch: the cure is worked out for you", 11, False, AMBER)
    steps = ("Browse Video File", "Browse SRT Subtitle File", "Measure Drift", "Apply Correction",
             "Fine Timing (Whisper)", "Save as a New SRT", "Save Video with Embedded SRT")
    for i, name in enumerate(steps):
        y = 14 + i * 24.5
        p.oval(498, y + 2, 516, y + 20, fill=AMBER if i < 4 else "#6b6a3a")
        p.text(507, y + 11.5, str(i + 1), 11, True, "#000000", "center")
        if i == 2:
            p.oval(494, y - 2, 520, y + 24, outline=AMBER, width=1.5)     # the step to do next pulses
        fill = "#f57c00" if i == 3 else CARD_2
        p.button(528, y, 784, y + 22, name, fill, "#ffffff" if i == 3 else TEXT, 11, outline=BORDER if i != 3 else "")


def art_manual(p):
    """Manual Timing: the offset, the nudge buttons and the jog wheel."""
    card(p, 2, 2, WIDTH - 2, ART_H - 2, fill=CARD, r=12)
    scene(p, 18, 14, 408, 148, words="Come on, we have to go.")
    p.text(20, 162, "CURRENT CAPTION  42", 11, True, ORANGE)
    p.text(20, 180, "00:03:19,120", 11, True, GREEN)
    p.text(120, 180, "Come on, we have to go.", 11, False, AMBER)
    card(p, 424, 14, 786, 186, fill=INSET)
    p.text(434, 30, "Every line moved by", 11, False, MUTED)
    p.text(776, 36, "+0.300 s", 26, True, AMBER, "e")
    x = 434
    for name in ("-1 s", "-100 ms", "-50 ms", "+50 ms", "+100 ms", "+1 s"):
        w = p.measure(name, 10, True) + 12
        p.rrect(x, 66, x + w, 88, r=7, fill=CARD_2, outline=BORDER)
        p.text(x + w / 2, 77.5, name, 10, True, TEXT, "center")
        x += w + 4
    # the jog wheel: drag left for earlier, right for later
    p.rrect(434, 100, 776, 132, r=10, fill="#0b1020", outline=BORDER)
    for k in range(40):
        xx = 444 + k * 8.3
        p.line((xx, 108, xx, 124 if k % 5 == 0 else 118), fill="#4a5578", width=1)
    p.oval(594, 102, 618, 130, fill="#c8d2f0", outline="#ffffff")
    p.text(440, 144, "<  earlier", 11, False, MUTED)
    p.text(770, 144, "later  >", 11, False, MUTED, "e")
    p.button(434, 156, 590, 180, "Find Timing", "#ff7a00", "#000000", 12)
    p.button(600, 156, 776, 180, "Reset to Zero", CARD_2, TEXT, 12, outline=BORDER)


def art_advanced(p):
    """Advanced Timing: the caption timeline over the film's sound."""
    card(p, 2, 2, WIDTH - 2, ART_H - 2, fill=CARD, r=12)
    scene(p, 18, 12, 210, 96, words="Come on")
    card(p, 222, 12, 786, 96, fill=INSET)
    for x, name in ((232, "In"), (310, "Out"), (388, "Length"), (452, "CPS"), (500, "Words")):
        p.text(x, 24, name, 10, True, MUTED)
    rows = (("0:03:15,400", "0:03:17,900", "2.5", "11", "Where did he go?", False, TEXT),
            ("0:03:19,120", "0:03:20,600", "1.5", "17", "Come on, we have to go.", True, TEXT),
            ("0:03:21,000", "0:03:22,100", "1.1", "24", "Wait for me, please!", False, AMBER))
    for i, (a, b, c, d, w, chosen, col) in enumerate(rows):
        y = 34 + i * 20
        if chosen:
            p.rrect(228, y - 2, 782, y + 17, r=5, fill="#223b6c")
        for x, v in ((232, a), (310, b), (388, c), (452, d)):
            p.text(x, y + 8, v, 10, False, col)
        p.text(500, y + 8, w, 10, False, col)
    # the timeline
    card(p, 18, 104, 786, 188, fill=INSET)
    for k in range(10):
        x = 30 + k * 76
        p.line((x, 108, x, 116), fill="#4a5578", width=1)
        p.text(x + 3, 112, f"3:{10 + k * 2:02d}", 10, False, MUTED)
    for a, b in ((60, 190), (214, 330), (370, 560), (600, 740)):       # speech, shaded green
        p.rect(a, 120, b, 186, fill="#143f2a")
    for i in range(0, 750, 4):
        speaking = any(a <= 30 + i <= b for a, b in ((60, 190), (214, 330), (370, 560), (600, 740)))
        amp = (8 + 20 * abs(math.sin(i / 7.0)) * abs(math.sin(i / 23.0))) if speaking else 2 + 2 * abs(math.sin(i))
        p.line((30 + i, 160 - amp, 30 + i, 160 + amp), fill="#5ac88a" if speaking else "#3a4368", width=2)
    blocks = ((64, 186, BLUE, ""), (218, 326, "#5ab0ff", "chosen"), (374, 440, AMBER, "too fast"),
              (450, 556, BLUE, ""), (604, 736, BLUE, ""))
    for a, b, colour, tag in blocks:
        p.rrect(a, 124, b, 142, r=4, fill=colour, outline="#ffffff" if tag == "chosen" else "")
    p.line((272, 118, 272, 186), fill=ORANGE, width=2)


def art_whisper(p):
    """Whisper on the left, the Cross-check on the right."""
    card(p, 2, 2, WIDTH - 2, ART_H - 2, fill=CARD, r=12)
    green = TABS[3][1]
    card(p, 14, 12, 388, 188, fill=INSET)
    p.text(26, 28, "Whisper", 14, True, light(green))
    p.text(376, 28, "makes subtitles from the speech", 10, False, MUTED, "e")
    for i, (k, v) in enumerate((("Model", "small"), ("Language", "English"), ("Clean-up", "Light"))):
        y = 44 + i * 24
        p.text(26, y + 9, k, 11, False, MUTED)
        p.rrect(110, y, 250, y + 20, r=6, fill=CARD_2, outline=BORDER)
        p.text(120, y + 10.5, v, 11, False, TEXT)
    p.oval(268, 46, 286, 64, fill=AMBER)
    p.text(277, 55.5, "1", 11, True, "#000000", "center")
    p.button(292, 44, 380, 68, "Transcribe", green, "#000000", 11)
    p.button(26, 124, 188, 148, "Save Transcribed SRT", "#f57c00", "#ffffff", 11)
    p.button(196, 124, 380, 148, "Edit the Words...", CARD_2, TEXT, 11, outline=BORDER)
    p.text(26, 172, "On your own PC: the film never leaves it", 11, False, MUTED)
    p.line((392, 100, 408, 100), fill=MUTED, width=2, arrow="last")
    card(p, 412, 12, 786, 188, fill=INSET)
    p.text(424, 28, "Cross-check", 14, True, light(green))
    p.text(774, 28, "words from a downloaded SRT", 10, False, MUTED, "e")
    rows = (("Where did he go?", "Corrected", GREEN), ("Come on, we hav to go.", "Corrected", GREEN),
            ("Wait for me.", "Same", MUTED), ("[ music ]", "No online match", AMBER))
    for i, (words, status, colour) in enumerate(rows):
        y = 42 + i * 25
        p.rrect(422, y, 776, y + 22, r=5, fill=CARD)
        p.text(432, y + 11.5, words, 11, False, TEXT)
        p.text(766, y + 11.5, status, 11, True, colour, "e")
    p.button(422, 152, 600, 176, "Save Corrected SRT", green, "#000000", 11)
    p.text(612, 164, "times never change", 11, False, MUTED)


def art_editor(p):
    """The Subtitle Editor: the list, its Check column and the chosen line."""
    card(p, 2, 2, WIDTH - 2, ART_H - 2, fill=CARD, r=12)
    scene(p, 18, 12, 196, 120, words="Wait for me")
    card(p, 208, 12, 786, 128, fill=INSET)
    for x, name in ((218, "#"), (250, "Start"), (340, "End"), (430, "Check"), (520, "Words")):
        p.text(x, 24, name, 10, True, MUTED)
    rows = (("1", "0:00:01,200", "0:00:03,400", "", "Where did he go?", None),
            ("2", "0:00:03,300", "0:00:05,000", "overlaps", "Come on, we have to go.", ORANGE),
            ("3", "0:00:05,100", "0:00:05,600", "too fast", "Wait for me, please, wait for me!", AMBER),
            ("4", "0:00:07,000", "0:00:07,900", "broken", "<font color=\"", RED),
            ("5", "0:00:09,100", "0:00:11,300", "", "I know a place.", None))
    for i, (n, a, b, check, words, colour) in enumerate(rows):
        y = 34 + i * 17.5
        if i == 4:
            p.rrect(212, y - 1, 782, y + 16, r=4, fill="#223b6c")
        ink = RED if check == "broken" else TEXT
        p.text(218, y + 8, n, 10, False, ink)
        p.text(250, y + 8, a, 10, False, ink)
        p.text(340, y + 8, b, 10, False, ink)
        if check:
            p.text(430, y + 8, check, 10, True, colour)
        p.text(520, y + 8, words, 10, False, ink)
    card(p, 18, 136, 786, 188, fill=INSET)
    p.text(30, 150, "Chosen Line", 11, True, TEXT)
    for x, name in ((120, "Start"), (250, "End")):
        p.text(x, 150, name, 11, False, MUTED)
        p.rrect(x + 40, 140, x + 124, 160, r=5, fill="#ffffff")
        p.text(x + 46, 150.5, "0:00:09,100" if name == "Start" else "0:00:11,300", 10, False, "#111827")
    x = 30
    for name, fill in (("Play Line", BLUE), ("Split", CARD_2), ("Merge Next", CARD_2), ("Delete", CARD_2),
                       ("Problems only", CARD_2), ("Save", "#f57c00")):
        w = p.measure(name, 11, True) + 18
        p.rrect(x, 164, x + w, 184, r=7, fill=fill, outline=BORDER if fill == CARD_2 else "")
        p.text(x + w / 2, 174.5, name, 11, True, "#ffffff" if fill != CARD_2 else TEXT, "center")
        x += w + 8
    p.text(776, 174.5, "no film needed", 11, False, MUTED, "e")


def art_converter(p):
    """The Subtitle Converter: settings on the left, files and results on the right."""
    card(p, 2, 2, WIDTH - 2, ART_H - 2, fill=CARD, r=12)
    violet = TABS[5][1]
    card(p, 14, 12, 290, 188, fill=INSET)
    p.text(26, 28, "Convert to", 11, True, MUTED)
    p.rrect(26, 38, 150, 60, r=6, fill=CARD_2, outline=BORDER)
    p.text(36, 49.5, "ASS (.ass)", 12, True, TEXT)
    p.text(26, 78, "Keeps everything: styles, colours,", 11, False, MUTED)
    p.text(26, 94, "positions.", 11, False, MUTED)
    p.text(26, 118, "Saved beside each file", 11, False, MUTED)
    p.button(26, 128, 100, 148, "Change...", CARD_2, TEXT, 11, outline=BORDER)
    p.button(26, 156, 278, 180, "CONVERT", violet, "#ffffff", 13)
    card(p, 302, 12, 786, 188, fill=INSET)
    p.button(312, 20, 410, 42, "Add Files...", CARD_2, TEXT, 11, outline=BORDER)
    p.button(418, 20, 560, 42, "Add From the Film", CARD_2, TEXT, 11, outline=BORDER)
    p.text(774, 31, "or drop files here", 11, False, MUTED, "e")
    rows = (("Casablanca.srt", "Casablanca.ass", "Done", GREEN), ("Gilda.vtt", "Gilda.ass", "Done", GREEN),
            ("Honey.sup  (Blu-ray pictures)", "Honey.ass", "Reading with OCR", AMBER),
            ("Seven Samurai.srt", "", "Waiting", MUTED))
    for i, (a, b, status, colour) in enumerate(rows):
        y = 52 + i * 31
        p.rrect(312, y, 776, y + 27, r=6, fill=CARD)
        p.text(322, y + 14, a, 11, False, TEXT)
        if b:
            p.text(520, y + 14, ">  " + b, 11, False, MUTED)
        p.text(766, y + 14, status, 11, True, colour, "e")



def art_saving(p):
    """Saving: a new SRT, a film copy with the subtitles inside, and Little Freddy."""
    card(p, 2, 2, WIDTH - 2, ART_H - 2, fill=CARD, r=12)
    card(p, 18, 56, 138, 144, fill=INSET)
    scene(p, 26, 64, 130, 108)
    p.text(78, 124, "Your film", 11, True, TEXT, "center")
    p.text(78, 138, "never touched", 10, False, MUTED, "center")
    p.line((144, 84, 196, 56), fill=MUTED, width=2, arrow="last")
    p.line((144, 116, 196, 144), fill=MUTED, width=2, arrow="last")
    # a new SRT
    card(p, 202, 16, 470, 86, fill=INSET)
    p.rrect(214, 28, 258, 74, r=5, fill=CARD_2, outline=GREEN)
    p.text(236, 51, "SRT", 12, True, GREEN, "center")
    p.text(270, 38, "Save as a New SRT", 12, True, TEXT)
    p.text(270, 58, "the corrected subtitles, as a file", 11, False, MUTED)
    # a film copy with the subtitles inside
    card(p, 202, 114, 470, 184, fill=INSET)
    scene(p, 214, 126, 258, 172)
    p.pill(262, 128, "[SBT]", "#f57c00", size=10, pad=6, h=16)
    p.text(270, 160, "Save Video with Embedded SRT", 12, True, TEXT)
    p.text(270, 176, "copied, not re-encoded: no quality lost", 11, False, GREEN)
    # Little Freddy
    p.line((474, 51, 528, 98), fill=GREEN, width=2, arrow="last")
    card(p, 534, 36, 786, 164, fill=INSET)
    p.text(546, 56, "Little Freddy", 14, True, "#8fb8ff")
    p.text(546, 80, "can use the same SRT:", 11, False, MUTED)
    p.rrect(546, 94, 774, 116, r=6, fill=CARD_2, outline=BORDER)
    p.text(656, 105.5, "Subtitles tab", 11, True, TEXT, "center")
    p.button(546, 124, 774, 148, "Add Subtitle File...", BLUE, "#ffffff", 12)

def art_ready(p):
    """The menus to start from."""
    card(p, 2, 2, WIDTH - 2, ART_H - 2, fill=CARD, r=12)
    menus = ((26, "File", ("Open Video", "Ctrl+O"), ("Open Subtitles", "Ctrl+L"), ("Open Recent", "")),
             (286, "Web Resources", ("OpenSubtitles", ""), ("SubDL", ""), ("Subf2m", "")),
             (546, "Help", ("Getting Started", ""), ("Help Contents", "F1"), ("About", "")))
    for x0, name, first, second, third in menus:
        w = p.measure(name, 12, True) + 28
        p.rrect(x0, 16, x0 + w, 40, r=6, fill=CARD_2, outline=BORDER)
        p.text(x0 + w / 2, 28.5, name, 12, True, TEXT, "center")
        p.rrect(x0, 46, x0 + 240, 172, r=8, fill=INSET, outline=BORDER)
        for i, (label, key) in enumerate((first, second, third)):
            y = 54 + i * 38
            hot = i == 0 or (i == 1 and name == "File")
            if hot:
                p.rrect(x0 + 8, y, x0 + 232, y + 32, r=6, fill=BLUE)
            p.text(x0 + 18, y + 16.5, label, 13, hot, "#ffffff" if hot else MUTED)
            if key:
                p.text(x0 + 224, y + 16.5, key, 11, False, "#ffffff" if hot else MUTED, "e")
    p.text(26, 188, "Open a film and its subtitles", 11, False, MUTED)
    p.text(286, 188, "Find subtitles online", 11, False, MUTED)
    p.text(546, 188, "Come back to this tour any time", 11, False, MUTED)


# ---------------------------------------------------------------- the pages

# (tab 0..5 or None, title, opening line, [(term, text)], picture)
PAGES = (
    (None, "Welcome to the Subtitle Toolbox",
     "Put a film's subtitles in time, fix their words, make new ones from the speech and convert "
     "them to other formats. The film itself is never changed.",
     (("Open", "Open a film and its subtitles: Ctrl+O and Ctrl+L, or just drop them on the picture."),
      ("Six workspaces", "One rainbow tab for each job. Click a tab, or press Ctrl+1 to Ctrl+6."),
      ("Same film everywhere", "The film and subtitles stay open in every workspace, so a change shows in all."),
      ("Finding SRTs", "The Web Resources menu opens websites for downloading subtitles.")), art_welcome),
    (0, "Automatic Timing: fix drifting subtitles",
     "For subtitles that start right but get later or earlier as the film goes on. "
     "Follow the yellow numbers.",
     (("Open", "Open the film and its subtitles."),
      ("Measure Drift", "Listens to the speech and works out what is wrong and how to cure it."),
      ("Apply Correction", "Moves every line onto the fit. Play a few lines to check, or Undo Correction."),
      ("Save", "Fine Timing (Whisper) can put each line on its first word. Then Save as a New SRT.")), art_drift),
    (1, "Manual Timing: nudge every line",
     "Moves every line earlier or later by the same amount.",
     (("Nudge", "Buttons for 1 second, 100 ms and 50 ms, earlier or later."),
      ("Jog wheel", "Drag left for earlier and right for later. Shift is fine and Ctrl is fast."),
      ("Find Timing", "Listens to the film's speech and moves the lines to match, up to a minute either way."),
      ("Reset to Zero", "Goes back to the times in the file. The big figure turns amber when lines are moved.")),
     art_manual),
    (2, "Advanced Timing: line by line",
     "For the odd line that comes in early or hangs on too long, once the whole file is in time.",
     (("Timeline", "A block for each line over the film's sound, with the speech shaded green."),
      ("Drag", "Drag a block to move a line, or its edge to change the start or end. Snap helps."),
      ("By ear", "Play, pause where the speech starts and press I. Press O where it ends."),
      ("Undo", "Ctrl+Z undoes up to 300 steps. Ripple (R) moves the later lines along too.")), art_advanced),
    (3, "Whisper & Cross-check: make and mend",
     "No subtitles anywhere? Make your own from the speech, then fix their words from a downloaded copy.",
     (("Whisper", "Transcribe listens to the film and writes an SRT, on your own PC. Save it."),
      ("Edit the Words", "Fix anything it misheard, with its timing kept."),
      ("Cross-check", "Takes the words from a downloaded SRT and keeps Whisper's times exactly."),
      ("Retime the Online File", "Fits a downloaded SRT made for another edit onto your copy of the film.")),
     art_whisper),
    (4, "Editor: every line in a list",
     "Type straight into the list. No film is needed, so it is good for a quick fix of the words.",
     (("Type", "Double-click a line's words, or press Enter. Enter moves on to the next line."),
      ("Check column", "Flags lines that are broken, overlapping, too fast, too short or long, or too many rows."),
      ("Problems", "Problems only, with Previous and Next Problem. Delete Broken Lines clears the junk."),
      ("Save", "Save in any format: SRT, ASS, WebVTT and more.")), art_editor),
    (5, "Converter: change the format",
     "Converts many subtitle files from one format to another at once.",
     (("Add", "Add Files, drop them on the list, or Add From the Film for its own subtitle tracks."),
      ("Format", "Choose SRT, ASS, SSA, WebVTT and more. The line under it says what that format keeps."),
      ("Convert", "Each file gets the same name with the new ending. Abort keeps the files already done."),
      ("Pictures", "Blu-ray and DVD picture subtitles are read for you with OCR.")), art_converter),
    (None, "Saving: keep your corrected subtitles",
     "When the timing is right, save it. Your original film is never changed.",
     (("Save as a New SRT", "Saves the corrected subtitles as a new SRT file."),
      ("Film copy", "Save Video with Embedded SRT makes a copy of the film with the corrected subtitles inside. "
                    "The picture and sound are copied, not re-encoded, so it is quick."),
      ("Little Freddy", "The corrected SRT works in Little Freddy too: add it from the Subtitles tab."),
      ("Any player", "The new SRT, or the film copy, plays in your usual video player.")), art_saving),
    (None, "You are ready to begin",
     "Start by opening a film and its subtitles.",
     (("Open", "File > Open Video (Ctrl+O), then File > Open Subtitles (Ctrl+L). Or drop them on the picture."),
      ("No subtitles?", "Web Resources opens subtitle websites, or make your own in Whisper & Cross-check."),
      ("Help", "Press F1 for the help, opened at the workspace you are in."),
      ("This tour", "Help > Getting Started shows it again whenever you like.")), art_ready),
)


def show_getting_started(app, on_close=None, show_at_startup=True, on_startup_change=None):
    """Open the window (a floating window over `app`) and return it. on_close runs once, when
    it is closed by FINISH or the window's own close button. The Show at Startup tick box starts
    as `show_at_startup` and calls on_startup_change(True or False) when changed."""
    try:
        px = ctk.ScalingTracker.get_widget_scaling(app) or 1.0
    except Exception:
        px = 1.0
    dialog = ctk.CTkToplevel(app, fg_color=BG)
    dialog.title("Getting Started - JJ's Subtitle Toolbox")
    dialog.resizable(False, False)
    dialog.withdraw()
    state = {"page": 0, "done": False}

    pad = 20
    heading = tk.Canvas(dialog, width=round(WIDTH * px), height=round(45 * px), bg=BG, highlightthickness=0, bd=0)
    heading.pack(padx=pad, pady=(16, 0))
    title = ctk.CTkLabel(dialog, text="", anchor="w", font=ctk.CTkFont(size=22, weight="bold"))
    title.pack(fill="x", padx=pad + 4, pady=(12, 8))
    art = tk.Canvas(dialog, width=round(WIDTH * px), height=round(ART_H * px), bg=BG, highlightthickness=0, bd=0)
    art.pack(padx=pad)
    lead = ctk.CTkLabel(dialog, text="", anchor="nw", justify="left", wraplength=WIDTH - 8, height=44,
                        text_color=TEXT, font=ctk.CTkFont(size=14))
    lead.pack(fill="x", padx=pad + 4, pady=(12, 6))
    points = ctk.CTkFrame(dialog, fg_color="transparent", height=150)
    points.pack(fill="x", padx=pad + 4)
    points.pack_propagate(False)
    foot = ctk.CTkFrame(dialog, fg_color="transparent")
    foot.pack(fill="x", padx=pad + 4, pady=(10, 16))
    dots = tk.Canvas(foot, width=round(len(PAGES) * 22 * px), height=round(16 * px), bg=BG,
                     highlightthickness=0, bd=0)
    dots.pack(side="left")
    startup_var = tk.BooleanVar(value=bool(show_at_startup))
    startup = ctk.CTkCheckBox(foot, text="Show at Startup", variable=startup_var, text_color=TEXT,
                              font=ctk.CTkFont(size=13), checkbox_width=20, checkbox_height=20,
                              command=lambda: on_startup_change and on_startup_change(startup_var.get()))
    startup.pack(side="left", padx=(24, 0))
    nxt = ctk.CTkButton(foot, text="NEXT", width=130, height=38, corner_radius=10,
                        font=ctk.CTkFont(size=15, weight="bold"))
    nxt.pack(side="right")
    back = ctk.CTkButton(foot, text="Back", width=90, height=38, corner_radius=10, fg_color=CARD_2,
                         hover_color="#24305a", text_color=TEXT, font=ctk.CTkFont(size=14))
    back.pack(side="right", padx=(0, 10))

    def finish():
        if state["done"]:
            return
        state["done"] = True
        try:
            dialog.destroy()
        except tk.TclError:
            pass
        if on_close:
            on_close()

    def show(n):
        state["page"] = n
        tab, head, opening, items, picture = PAGES[n]
        colour = TABS[tab][1] if tab is not None else BLUE
        ink = TABS[tab][3] if tab is not None else "#ffffff"
        shade = light(colour) if tab is not None else BLUE
        heading.delete("all")
        draw_heading(Pen(heading, px), tab)
        title.configure(text=head, text_color=shade if tab is not None else TEXT)
        art.delete("all")
        picture(Pen(art, px))
        lead.configure(text=opening)
        for child in points.winfo_children():
            child.destroy()
        for term, text in items:
            row = ctk.CTkFrame(points, fg_color="transparent")
            row.pack(fill="x", pady=(0, 7))
            ctk.CTkLabel(row, text=term, width=170, anchor="nw", justify="left", text_color=shade,
                         font=ctk.CTkFont(size=13, weight="bold")).pack(side="left", anchor="n")
            ctk.CTkLabel(row, text=text, anchor="nw", justify="left", wraplength=WIDTH - 200,
                         text_color=TEXT, font=ctk.CTkFont(size=13)).pack(side="left", anchor="n", fill="x",
                                                                          expand=True)
        dots.delete("all")
        for i in range(len(PAGES)):
            x = (11 + i * 22) * px
            r = (5 if i == n else 3.5) * px
            dots.create_oval(x - r, 8 * px - r, x + r, 8 * px + r, outline="",
                             fill=shade if i == n else DISABLED)
        last = n == len(PAGES) - 1
        nxt.configure(text="FINISH" if last else "NEXT", fg_color=colour, hover_color=mix(colour, "#ffffff", 0.2),
                      text_color=ink)
        back.configure(state="normal" if n else "disabled", text_color=TEXT if n else DISABLED)

    def go_next():
        if state["page"] >= len(PAGES) - 1:
            finish()
        else:
            show(state["page"] + 1)

    def go_back():
        if state["page"] > 0:
            show(state["page"] - 1)

    nxt.configure(command=go_next)
    back.configure(command=go_back)
    dialog.bind("<Right>", lambda _e: go_next())
    dialog.bind("<Return>", lambda _e: go_next())
    dialog.bind("<Left>", lambda _e: go_back())
    dialog.bind("<Escape>", lambda _e: finish())
    dialog.protocol("WM_DELETE_WINDOW", finish)

    show(0)
    dialog.update_idletasks()
    width, height = dialog.winfo_reqwidth(), dialog.winfo_reqheight()
    x = app.winfo_rootx() + (app.winfo_width() - width) // 2
    y = app.winfo_rooty() + (app.winfo_height() - height) // 2
    dialog.geometry(f"+{max(x, 0)}+{max(y, 0)}")
    dialog.transient(app)
    dialog.deiconify()
    dialog.after(10, dialog.lift)
    dialog.after(60, nxt.focus_set)
    return dialog


if __name__ == "__main__":          # a quick look: python toolbox_getting_started.py
    ctk.set_appearance_mode("dark")
    root = ctk.CTk()
    root.geometry("1000x760")
    root.configure(fg_color=BG)
    show_getting_started(root, on_close=root.destroy)
    root.mainloop()
