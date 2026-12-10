"""
JJ Stylish Dashboard — CustomTkinter edition.

The dark "dashboard" look shared by JELLY-JAZZ SOFTWARE apps:
JJ's Battery Health Analyser (PySide6: see jj_stylish_dashboard_qt.py) and
FFmpeg Toolkit v10 (CustomTkinter: this file was taken from it).

How to use in a new CustomTkinter app:

    import customtkinter as ctk
    import jj_stylish_dashboard_ctk as jj

    jj.apply_theme()                 # BEFORE creating the main window
    app = ctk.CTk()
    bar = jj.MenuBar(app)            # dark menu bar (optional)
    card, body = jj.card(app, "Files")
    run = jj.AccentButton(body, text="Run")              # blue
    abort = jj.AccentButton(body, text="Abort", kind="danger", state="disabled")

Run this file directly to see a demo window with every piece.

Requires: pip install customtkinter Pillow   (tested with CustomTkinter 6.0)
"""

import sys
import tkinter as tk
from tkinter import Menu

import customtkinter as ctk

# ---------------------------------------------------------------- palette
BG = "#0b1020"          # window background
CARD = "#151c33"        # panels ("cards")
CARD_2 = "#1b2442"      # raised items inside cards: buttons, headers
INSET = "#0f1529"       # sunken areas: log boxes, lists, previews
BORDER = "#2a3458"
TEXT = "#e6e9f5"
MUTED = "#8b93b5"       # secondary text, section labels
DISABLED = "#566086"
FAINT = "#6b7599"       # small print (credits, trademark lines)
BLUE = "#3d8bff"        # primary action (Run), selection, progress
BLUE_HOVER = "#5a9dff"
PURPLE = "#8b5cf6"
GREEN = "#34d399"       # OK / found
AMBER = "#fbbf24"       # warnings
RED = "#f87171"         # errors
LINK = "#8fb8ff"        # links and hint text
SELECTED = "#223b6c"    # selected sidebar item, dropdown/menu hover
HOVER = "#24305a"       # hover on dark buttons
SCROLL = "#353c56"
SCROLL_HOVER = "#4c5370"
ABORT = "#b4234a"       # Abort / destructive action (crimson)
ABORT_HOVER = "#db2777"
DISABLED_FILL = "#232b4a"  # an AccentButton while disabled
WARN_FILL = "#3e3930"   # amber-tinted button (e.g. "Important Information")
WARN_HOVER = "#554a33"
WARN_BORDER = "#6b5a2e"

# Fonts differ by platform: Tk silently swaps a missing font for another one.
if sys.platform == "win32":
    UI_FONT, MONO_FONT = "Segoe UI", "Consolas"
elif sys.platform == "darwin":
    UI_FONT, MONO_FONT = "Helvetica Neue", "Menlo"
else:
    UI_FONT, MONO_FONT = "DejaVu Sans", "DejaVu Sans Mono"


# ---------------------------------------------------------------- theme
def apply_theme():
    """Load CustomTkinter's dark-blue theme, then recolour it with the JJ palette.
    Every widget made afterwards picks it up. Call before creating the main window."""
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")
    theme = ctk.ThemeManager.theme

    def put(widget, **values):
        for key, value in values.items():
            theme[widget][key] = [value, value] if isinstance(value, str) and value != "transparent" else value

    put("CTk", fg_color=BG)
    put("CTkToplevel", fg_color=BG)
    put("CTkFrame", corner_radius=12, fg_color=CARD, top_fg_color=CARD_2, border_color=BORDER)
    put("CTkButton", corner_radius=8, border_width=1, fg_color=CARD_2, hover_color=HOVER,
        border_color=BORDER, text_color=TEXT, text_color_disabled=DISABLED)
    put("CTkLabel", text_color=TEXT)
    put("CTkEntry", corner_radius=8, border_width=1, fg_color=CARD, border_color=BORDER,
        text_color=TEXT, placeholder_text_color=MUTED)
    put("CTkCheckBox", corner_radius=5, border_width=2, fg_color=BLUE, border_color=MUTED,
        hover_color=BLUE_HOVER, checkmark_color="#ffffff", text_color=TEXT, text_color_disabled=DISABLED)
    put("CTkSwitch", fg_color=BORDER, progress_color=BLUE, button_color=TEXT,
        button_hover_color="#ffffff", text_color=TEXT, text_color_disabled=DISABLED)
    put("CTkRadioButton", fg_color=BLUE, border_color=MUTED, hover_color=BLUE_HOVER,
        text_color=TEXT, text_color_disabled=DISABLED)
    put("CTkProgressBar", fg_color=CARD_2, progress_color=BLUE, border_color=BORDER)
    put("CTkSlider", fg_color=CARD_2, progress_color=BLUE, button_color=BLUE, button_hover_color=BLUE_HOVER)
    put("CTkOptionMenu", corner_radius=8, fg_color=CARD_2, button_color=CARD_2, button_hover_color=HOVER,
        text_color=TEXT, text_color_disabled=DISABLED)
    put("CTkComboBox", corner_radius=8, border_width=1, fg_color=CARD, border_color=BORDER,
        button_color=BORDER, button_hover_color=MUTED, text_color=TEXT, text_color_disabled=DISABLED)
    put("CTkScrollbar", button_color=SCROLL, button_hover_color=SCROLL_HOVER)
    put("CTkSegmentedButton", corner_radius=8, border_width=2, fg_color=CARD_2, selected_color=BLUE,
        selected_hover_color=BLUE_HOVER, unselected_color=CARD_2, unselected_hover_color=HOVER,
        text_color=TEXT, text_color_disabled=DISABLED)
    put("CTkTextbox", corner_radius=10, border_width=1, fg_color=INSET, border_color=BORDER, text_color=TEXT,
        scrollbar_button_color=SCROLL, scrollbar_button_hover_color=SCROLL_HOVER)
    put("CTkScrollableFrame", label_fg_color=CARD_2)
    put("DropdownMenu", fg_color=CARD_2, hover_color=SELECTED, text_color=TEXT)
    theme["CTkFont"]["family"] = UI_FONT


# ---------------------------------------------------------------- building blocks
def card(parent, title=None, **pack):
    """A rounded dark panel. Returns (card, body): put widgets in body.
    The card is packed with `pack` options (default: fill x, 10px gap below)."""
    frame = ctk.CTkFrame(parent, fg_color=CARD, border_width=1, border_color=BORDER, corner_radius=14)
    frame.pack(**(pack or {"fill": "x", "pady": (0, 10)}))
    body = ctk.CTkFrame(frame, fg_color="transparent")
    body.pack(fill="both", expand=True, padx=16, pady=(10 if title else 12, 12))
    if title:
        ctk.CTkLabel(body, text=title, font=ctk.CTkFont(size=14, weight="bold"),
                     anchor="w").pack(fill="x", pady=(0, 6))
    return frame, body


def status_chip(parent, text=""):
    """Pill holding a status dot and its text (e.g. "ffmpeg found"). Returns (dot, label).
    Colour the dot with dot.configure(text_color=GREEN / AMBER / RED)."""
    chip = ctk.CTkFrame(parent, fg_color=CARD, border_width=1, border_color=BORDER, corner_radius=12)
    chip.pack(side="left", padx=(8, 0))
    dot = ctk.CTkLabel(chip, text="●", font=ctk.CTkFont(size=12), width=14)
    dot.pack(side="left", padx=(10, 4), pady=2)
    label = ctk.CTkLabel(chip, text=text, font=ctk.CTkFont(size=12), text_color=MUTED)
    label.pack(side="left", padx=(0, 12), pady=2)
    return dot, label


def warning_button(parent, text, command=None, **kwargs):
    """Amber-tinted button for "read this first" information."""
    return ctk.CTkButton(parent, text="⚠  " + text, command=command,
                         fg_color=WARN_FILL, hover_color=WARN_HOVER, border_color=WARN_BORDER,
                         text_color=AMBER, font=ctk.CTkFont(size=12, weight="bold"), **kwargs)


def log_box(parent, **kwargs):
    """Sunken, monospaced text box for logs and command output."""
    return ctk.CTkTextbox(parent, font=ctk.CTkFont(family=MONO_FONT, size=12), **kwargs)


class AccentButton(ctk.CTkButton):
    """Coloured action button: kind="primary" (blue, e.g. Run) or "danger"
    (crimson, e.g. Abort). Turns dark while disabled, so it never looks clickable
    when it isn't — an Abort button is grey while idle and crimson while running."""

    COLOURS = {"primary": (BLUE, BLUE_HOVER), "danger": (ABORT, ABORT_HOVER)}

    def __init__(self, *args, kind="primary", **kwargs):
        self._accent, hover = self.COLOURS[kind]
        kwargs.setdefault("font", ctk.CTkFont(size=14, weight="bold"))
        kwargs.setdefault("height", 36)
        super().__init__(*args, hover_color=hover, border_width=0, text_color="#ffffff",
                         text_color_disabled=DISABLED, **kwargs)
        self._apply_state()

    def _apply_state(self):
        disabled = self.cget("state") == "disabled"
        super().configure(fg_color=DISABLED_FILL if disabled else self._accent)

    def configure(self, require_redraw=False, **kwargs):
        super().configure(require_redraw=require_redraw, **kwargs)
        if "state" in kwargs:
            self._apply_state()


class ActivityBar(ctk.CTkProgressBar):
    """Progress bar that is invisible while an indeterminate job is idle (a plain
    CTk indeterminate bar still shows a bright segment at rest). Call start() /
    stop(); in determinate mode it shows its percentage as normal."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("height", 6)
        super().__init__(*args, **kwargs)
        self._idle()

    def _idle(self):
        if self.cget("mode") == "indeterminate":
            super().configure(progress_color=self.cget("fg_color"))
        else:
            super().configure(progress_color=BLUE)

    def configure(self, require_redraw=False, **kwargs):
        super().configure(require_redraw=require_redraw, **kwargs)
        if "mode" in kwargs:
            self._idle()

    def start(self):
        super().configure(progress_color=BLUE)
        super().start()

    def stop(self):
        super().stop()
        self._idle()


def dark_menu(root):
    """A drop-down / right-click menu (tkinter.Menu) in the JJ colours."""
    return Menu(root, tearoff=0, bg=CARD_2, fg=TEXT, activebackground=SELECTED,
                activeforeground="#ffffff", disabledforeground=DISABLED,
                borderwidth=1, relief="flat", activeborderwidth=0, font=(UI_FONT, 10))


class MenuBar(ctk.CTkFrame):
    """Dark menu bar. Windows draws its native menu bar itself (always light), so
    this is a strip of buttons that open dark drop-down menus.

        bar = MenuBar(app)
        file_menu = bar.add_menu("File", "f")   # Alt+F opens it
        file_menu.add_command(label="Exit", command=...)

    For an Exit item, close via app.after(10, app.destroy) so the menu finishes
    closing first."""

    def __init__(self, root):
        super().__init__(root, fg_color="transparent", corner_radius=0)
        self.pack(fill="x", padx=8, pady=(4, 0))
        self._app = root  # not "_root": tkinter uses that name internally

    def add_menu(self, label, key=None):
        menu = dark_menu(self._app)
        btn = ctk.CTkButton(self, text=label, width=10, height=26, corner_radius=6,
                            fg_color="transparent", hover_color=CARD_2, border_width=0,
                            text_color=TEXT, font=ctk.CTkFont(size=13))
        btn.pack(side="left", padx=(0, 2))

        def reset_highlight(_event=None):
            try:
                btn.configure(fg_color="transparent")
            except tk.TclError:
                pass  # the window was closed while the menu was open

        # On Linux tk_popup returns while the menu is still open, so the
        # highlight is cleared when the menu actually disappears.
        menu.bind("<Unmap>", reset_highlight, add="+")

        def open_menu(_event=None):
            btn.configure(fg_color=CARD_2)
            try:
                menu.tk_popup(btn.winfo_rootx(), btn.winfo_rooty() + btn.winfo_height() + 2)
                menu.grab_release()
            except tk.TclError:
                pass
            if sys.platform == "win32":  # there, tk_popup waits until the menu closes
                reset_highlight()
            return "break"

        btn.configure(command=open_menu)
        if key:
            self._app.bind_all(f"<Alt-{key.lower()}>", open_menu)
            self._app.bind_all(f"<Alt-{key.upper()}>", open_menu)
        return menu


class Sidebar(ctk.CTkScrollableFrame):
    """Card-style navigation list with section labels and a highlighted current item.

        side = Sidebar(body_frame, on_select=show_page)
        side.section("VIDEO")
        side.item("Inspect File", "\\U0001F50D")
        side.select("Inspect File")
    """

    def __init__(self, parent, on_select=None, title="Tools", width=190):
        super().__init__(parent, width=width, corner_radius=14, fg_color=CARD,
                         border_width=1, border_color=BORDER)
        self.on_select = on_select
        self.buttons = {}
        if title:
            ctk.CTkLabel(self, text=title, font=ctk.CTkFont(size=14, weight="bold")).pack(
                pady=(10, 2), padx=10, anchor="w")

    def section(self, label):
        ctk.CTkLabel(self, text=label, font=ctk.CTkFont(size=10, weight="bold"),
                     text_color=MUTED, anchor="w").pack(fill="x", padx=10, pady=(10, 2))

    def separator(self):
        ctk.CTkFrame(self, height=1, fg_color=BORDER, corner_radius=0).pack(fill="x", padx=10, pady=(10, 6))

    def item(self, name, icon=""):
        btn = ctk.CTkButton(self, text=f"  {icon}  {name}" if icon else f"  {name}",
                            font=ctk.CTkFont(size=12), anchor="w", height=32, corner_radius=8,
                            border_width=0, fg_color="transparent", text_color=TEXT,
                            hover_color=CARD_2, command=lambda: self.select(name))
        btn.pack(fill="x", padx=4, pady=1)
        self.buttons[name] = btn
        return btn

    def select(self, name):
        for other, btn in self.buttons.items():
            btn.configure(fg_color=SELECTED if other == name else "transparent",
                          text_color="#ffffff" if other == name else TEXT)
        if self.on_select:
            self.on_select(name)


# ---------------------------------------------------------------- demo
def _demo():
    apply_theme()
    app = ctk.CTk()
    app.title("JJ Stylish Dashboard — demo")
    app.geometry("1000x680")

    bar = MenuBar(app)
    file_menu = bar.add_menu("File", "f")
    file_menu.add_command(label="About")
    file_menu.add_separator()
    file_menu.add_command(label="Exit", command=lambda: app.after(10, app.destroy))
    help_menu = bar.add_menu("Help", "h")
    help_menu.add_command(label="Documentation")

    header = ctk.CTkFrame(app, fg_color="transparent")
    header.pack(fill="x", padx=16, pady=(6, 10))
    ctk.CTkLabel(header, text="My App", font=ctk.CTkFont(size=20, weight="bold")).pack(side="left")
    ctk.CTkLabel(header, text="  1.0 - JJ Stylish Dashboard", text_color=MUTED,
                 font=ctk.CTkFont(size=12)).pack(side="left", anchor="s", pady=(0, 3))
    chips = ctk.CTkFrame(header, fg_color="transparent")
    chips.pack(side="right")
    dot, _ = status_chip(chips, "engine found")
    dot.configure(text_color=GREEN)
    dot2, _ = status_chip(chips, "optional tool missing")
    dot2.configure(text_color=AMBER)

    body = ctk.CTkFrame(app, fg_color="transparent")
    body.pack(fill="both", expand=True)
    content = ctk.CTkFrame(body, fg_color="transparent")

    side = Sidebar(body, on_select=lambda n: page_title.configure(text=n))
    side.pack(side="left", fill="y", padx=(12, 0), pady=(0, 12))
    content.pack(side="left", fill="both", expand=True, padx=12, pady=(0, 12))
    side.section("SECTION ONE")
    for name, icon in (("Inspect", "\U0001F50D"), ("Convert", "\U0001F3A5"), ("Trim", "✂️")):
        side.item(name, icon)
    side.section("SECTION TWO")
    side.item("Extract", "\U0001F3B5")
    side.separator()
    side.item("Settings", "⚙️")

    _c, files = card(content, "Files")
    for label, placeholder in (("Input File:", "Select input file..."), ("Output File:", "Auto-generated or browse...")):
        row = ctk.CTkFrame(files, fg_color="transparent")
        row.pack(fill="x", pady=2)
        ctk.CTkLabel(row, text=label, width=90, anchor="w").pack(side="left", padx=(0, 5))
        ctk.CTkEntry(row, placeholder_text=placeholder).pack(side="left", fill="x", expand=True, padx=(0, 5))
        ctk.CTkButton(row, text="Browse", width=80).pack(side="left")

    _c, opts = card(content, "Options")
    page_title = ctk.CTkLabel(opts, text="", text_color=LINK)
    page_title.pack(anchor="w")
    row = ctk.CTkFrame(opts, fg_color="transparent")
    row.pack(fill="x", pady=4)
    ctk.CTkLabel(row, text="Mode:", width=90, anchor="w").pack(side="left")
    mode = ctk.CTkSegmentedButton(row, values=["Fast", "Balanced", "Best"])
    mode.set("Balanced")
    mode.pack(side="left")
    row2 = ctk.CTkFrame(opts, fg_color="transparent")
    row2.pack(fill="x", pady=4)
    ctk.CTkLabel(row2, text="Format:", width=90, anchor="w").pack(side="left")
    ctk.CTkOptionMenu(row2, values=["MKV", "MOV", "MP4"], width=140).pack(side="left")
    ctk.CTkCheckBox(row2, text="Keep subtitles").pack(side="left", padx=16)
    warning_button(row2, "Important Information", width=200).pack(side="left")
    actions = ctk.CTkFrame(opts, fg_color="transparent")
    actions.pack(anchor="e", pady=(8, 0))
    run = AccentButton(actions, text="Run", width=150)
    run.pack(side="left", padx=(0, 6))
    abort = AccentButton(actions, text="Abort", width=110, kind="danger", state="disabled")
    abort.pack(side="left")

    progress = ActivityBar(content, mode="indeterminate")
    progress.pack(fill="x", padx=4, pady=(2, 8))
    log = log_box(content)
    log.pack(fill="both", expand=True)
    log.insert("end", "Log output appears here.\nPress Run to see Abort turn crimson and the bar animate.\n")

    def start():
        run.configure(state="disabled"); abort.configure(state="normal"); progress.start()
        log.insert("end", "Running...\n")

    def stop():
        run.configure(state="normal"); abort.configure(state="disabled"); progress.stop()
        log.insert("end", "Stopped.\n")

    run.configure(command=start)
    abort.configure(command=stop)
    side.select("Inspect")
    app.mainloop()


if __name__ == "__main__":
    _demo()
