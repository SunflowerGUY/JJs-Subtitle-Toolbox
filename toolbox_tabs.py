"""
The workspace tabs: a row of card-index tabs, one solid rainbow colour each (red, orange,
yellow, green, blue, violet), white capitals with a black stroke. The open tab is the
full colour and taller; the others are the same colour muted. A strip of the open tab's
colour runs under them (`line`, a tk.Frame the caller places). The colours are Adrian's,
from ARTWORK/New Workspace Tabs.jpg (1 Dec 2026).

Drawn with Pillow as one picture on a canvas, as Tk text can't have a stroke.
"""

import tkinter as tk

from PIL import Image, ImageDraw, ImageFont, ImageTk

SS = 4          # drawn this many times the size, then shrunk: smooth curves and letters
HEIGHT = 42     # of the open tab; the others are RAISE shorter
RAISE = 7
GAP = 0
STROKE = 1.3    # the black round the letters, pixels at 100% scaling (Adrian, 1 Dec 2026)
# One colour per tab, left to right, and the same muted for a tab that isn't open.
COLOURS = ((255, 38, 0), (255, 122, 0), (255, 229, 0), (0, 240, 32), (0, 106, 254), (127, 0, 255))
# Darker muted colours, measured from the bottom row of New Workspace Tabs.jpg (Adrian, 4 Dec 2026);
# they were pale pastels before.
MUTED = ((139, 61, 61), (184, 98, 49), (144, 143, 61), (57, 135, 59), (64, 93, 133), (96, 60, 130))
# (use the full names?, text size, space either side): the first that fits the room is used.
FITS = ((True, 13, 15), (False, 13, 15), (False, 12, 12), (False, 11, 9), (False, 10, 6))
_FONT_FILES = ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf")
_fonts = {}


def _font(size):
    if size not in _fonts:
        for name in _FONT_FILES:
            try:
                _fonts[size] = ImageFont.truetype(name, size)
                break
            except OSError:
                pass
        else:
            _fonts[size] = ImageFont.load_default(size)
    return _fonts[size]


class RainbowTabs(tk.Canvas):
    """get() / set() as a segmented button has them."""

    def __init__(self, master, names, short_names, command, line, bg, tooltip=None, tips=None):
        """names: the workspaces; short_names: {name: shorter label}; tooltip: the app's
        tooltip class, tips: {name: its words}."""
        super().__init__(master, height=HEIGHT, width=10, bg=bg, highlightthickness=0, bd=0)
        self.names = list(names)
        self._short, self._command, self._line, self._bg = short_names, command, line, bg
        self._tips = tips or {}
        self._value, self._hover = self.names[0], None
        self._px, self._fit = 1.0, None
        self._boxes = []        # (left, right, name), in screen pixels
        self._pictures = {}
        self._tip = self._make_tip(tooltip) if tooltip else None
        self.bind("<Button-1>", self._click, add="+")
        self.bind("<Motion>", self._motion, add="+")
        self.bind("<Leave>", lambda _e: self._set_hover(None), add="+")

    def _make_tip(self, tooltip):
        tabs = self

        class TabTip(tooltip):
            def _show(self):    # under the tab it's about, not the middle of the row
                super()._show()
                box = next((b for b in tabs._boxes if b[2] == tabs._hover), None)
                if self._tip_window is not None and box:
                    x = tabs.winfo_rootx() + (box[0] + box[1]) // 2 - self._tip_window.winfo_reqwidth() // 2
                    y = tabs.winfo_rooty() + tabs.winfo_height() + 8
                    self._tip_window.wm_geometry(f"+{max(0, x)}+{y}")
        return TabTip(self, "")

    def get(self):
        return self._value

    def set(self, value):
        if value != self._value and value in self.names:
            self._value = value
            self._draw()

    def labels(self):
        """What the tabs show just now."""
        full = self._fit is not None and self._fit[0]
        return [(name if full else self._short.get(name, name)).upper() for name in self.names]

    def _widths(self, full, size, pad):
        """Each tab's width in screen pixels. Room for the open tab's bigger letters is always
        there, so the tabs don't move about as workspaces change."""
        px, font = self._px, _font(round((size + 1) * self._px * SS))
        labels = [(name if full else self._short.get(name, name)).upper() for name in self.names]
        return [round(font.getlength(text) / SS + (2 * pad + 4) * px) for text in labels]

    def fit(self, room, scaling=1.0):
        """Draw for `room` screen pixels: full names if they fit, then short ones, then smaller."""
        self._px = scaling or 1.0
        for choice in FITS:
            widths = self._widths(*choice)
            if sum(widths) + GAP * self._px * (len(widths) - 1) <= room:
                break
        if (choice, self._px) != self._fit_key:
            self._fit, self._fit_key = choice, (choice, self._px)
            self._pictures = {}
            self._draw()

    _fit_key = None

    def _draw(self):
        if self._fit is None:
            return
        px = self._px
        widths, gap = self._widths(*self._fit), round(GAP * px)
        total, height = sum(widths) + gap * (len(widths) - 1), round(HEIGHT * px)
        x = 0
        self._boxes = []
        for name, w in zip(self.names, widths):
            self._boxes.append((x, x + w, name))
            x += w + gap
        key = (self._value, self._hover)
        if key not in self._pictures:
            self._pictures[key] = ImageTk.PhotoImage(self._picture(total, height), master=self)
        self.delete("all")
        self.configure(width=total, height=height)
        self.create_image(0, 0, anchor="nw", image=self._pictures[key])
        box = next(b for b in self._boxes if b[2] == self._value)
        self._line.configure(bg="#%02x%02x%02x" % COLOURS[self._boxes.index(box) % len(COLOURS)])

    def _picture(self, total, height):
        px = self._px * SS
        W, H = total * SS, height * SS
        back = tuple(v // 256 for v in self.winfo_rgb(self._bg))
        img = Image.new("RGB", (W, H), back)
        draw = ImageDraw.Draw(img)
        radius, stroke = round(11 * px), STROKE * px     # not rounded: Pillow takes part pixels
        size = self._fit[1]
        for i, ((left, right, name), label) in enumerate(zip(self._boxes, self.labels())):
            open_ = name == self._value
            x0, x1 = left * SS, right * SS
            top = 0 if open_ else round(RAISE * px)
            colour, muted = COLOURS[i % len(COLOURS)], MUTED[i % len(MUTED)]
            if not open_:       # under the mouse: half way back to the full colour
                colour = tuple((a + b) // 2 for a, b in zip(colour, muted)) if name == self._hover else muted
            # runs off the bottom: flat there
            draw.rounded_rectangle([x0, top, x1 - 1, H + 2 * radius], radius=radius, fill=colour)
            draw.text(((x0 + x1) / 2, (top + H) / 2), label, anchor="mm",
                      font=_font(round((size + (1 if open_ else 0)) * px)),
                      fill=(255, 255, 255), stroke_width=stroke, stroke_fill=(0, 0, 0))
        return img.resize((total, height), Image.LANCZOS)

    def _at(self, x):
        return next((name for left, right, name in self._boxes if left <= x < right), None)

    def _set_hover(self, name):
        if name == self._hover:
            return
        self._hover = name
        self.configure(cursor="hand2" if name not in (None, self._value) else "")
        if self._tip is not None:
            self._tip._hide()
            self._tip.text = self._tips.get(name, "")
            if name is not None:
                self._tip._schedule()
        self._draw()

    def _motion(self, event):
        self._set_hover(self._at(event.x))

    def _click(self, event):
        name = self._at(event.x)
        if name is not None and name != self._value:
            self._command(name)
