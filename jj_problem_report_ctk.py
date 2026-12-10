"""JJ Problem Report (CustomTkinter): Help > Save a Problem Report, shared by Little Freddy
and the Subtitle Toolbox (1 December 2026). Keep the copies in both projects the same.
It needs jj_ffmpeg_info_ctk.py beside it.

    import jj_problem_report_ctk as problems
    self._recorder = problems.Recorder(app_dir)   # then self._recorder.install(self)
    self._recorder.ffmpeg(cmd, code, last_lines)  # after an FFmpeg run
    problems.show_problem_report(root, APP_NAME, APP_VERSION, ffmpeg, ffprobe, needs,
                                 recorder, gather)   # gather() -> {"sections": [(title, data)], "drives": [paths]}

Nothing is sent anywhere. The user reads the report, saves it as a zip and sends it
themselves. It never holds a film, a subtitle file or subtitle words. User and computer
names and email addresses are always taken out; film and folder names too, unless the
user unticks that.
"""

import collections
import datetime
import faulthandler
import getpass
import json
import os
import platform
import re
import shutil
import sys
import tempfile
import threading
import traceback
import zipfile

import customtkinter as ctk

import jj_ffmpeg_info_ctk as ffinfo

try:
    from jj_stylish_dashboard_ctk import AMBER, CARD_2, INSET, MUTED, TEXT
except ImportError:     # the JJ Stylish Dashboard palette
    AMBER, CARD_2, INSET, MUTED, TEXT = "#fbbf24", "#1b2442", "#0d1226", "#8b93b5", "#e6e9f5"

GREEN = "#34d399"
LOG_FOLDER = "Problem Report Logs"
KEEP_BYTES = 60_000
# Never copied into a report: other films, subtitle words, the user's own writing.
DROP_KEYS = {"recent", "subtitle_copies", "saved_snapshot", "film_measure", "intro_text", "copy",
             "saved_copy", "transcribed_copy", "online_copy", "copies"}
DROP_KEY_PARTS = ("words", "cue", "caption")
# In the Toolbox's developer log, the only text kept besides file paths.
LOG_TEXT_KEYS = {"time", "event", "version", "error", "workspace", "reason", "kind", "tag"}
FILE_TYPES = ("mp4|mkv|avi|mov|m4v|ts|mpg|mpeg|vob|webm|wmv|flv|m2ts|mts|iso|ifo|srt|ass|ssa|vtt|sup|idx|sub|"
              "mp3|wav|aac|flac|ac3|m4a|ogg|opus|jpg|jpeg|png|bmp|webp|txt")
PATH_START = re.compile(r"^([A-Za-z]:[\\/]|\\\\|/)")
WHOLE_PATH = re.compile(r'(?:[A-Za-z]:)?[^:*?"<>|\r\n]*')     # nothing but a path
PATH_IN_TEXT = re.compile(r"""(?:[A-Za-z]:[\\/]|\\\\|/(?:home|media|mnt|run|Users)/)[^:*?"<>|\r\n']*?\.(?:%s)\b"""
                          % FILE_TYPES, re.IGNORECASE)
BARE_FILE = re.compile(r"""^[^\\/:*?"<>|\r\n]+\.(?:%s)$""" % FILE_TYPES, re.IGNORECASE)
TITLE_LINE = re.compile(r"^(\s*(?:title|comment|description|synopsis|artist|album|show|filename)\s*:).*$",
                        re.IGNORECASE | re.MULTILINE)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def _read(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


class Recorder:
    """Keeps the last FFmpeg runs and any program errors, in small files beside the app,
    so they're still there after a crash. Nothing here may ever get in the app's way."""

    def __init__(self, app_dir):
        self.app_dir = app_dir
        self.folder = os.path.join(app_dir, LOG_FOLDER)
        try:
            os.makedirs(self.folder, exist_ok=True)
        except OSError:
            self.folder = os.path.join(tempfile.gettempdir(), "JJ " + LOG_FOLDER)
        self._lock = threading.Lock()
        self._crash_file = None

    def _path(self, name):
        return os.path.join(self.folder, name)

    def _write(self, name, text):
        try:
            os.makedirs(self.folder, exist_ok=True)
            with open(self._path(name), "w", encoding="utf-8") as fh:
                fh.write(text)
        except OSError:
            pass

    def error(self, text):
        with self._lock:
            stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            old = _read(self._path("errors.log"))
            self._write("errors.log", (old + f"--- {stamp}\n{text.rstrip()}\n")[-KEEP_BYTES:])

    def exception(self):
        """The error being handled now (for an app's own "except" that carries on)."""
        self.error(traceback.format_exc())

    def errors(self):
        return _read(self._path("errors.log"))

    def crashes(self):
        return _read(self._path("crash.log"))[-8000:]

    def ffmpeg(self, cmd, code, lines):
        """One run: the command, how it ended and the end of what FFmpeg said."""
        try:
            tail = collections.deque((str(line).rstrip() for line in lines), maxlen=80)
            run = {"time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "result": str(code),
                   "command": [str(part) for part in cmd], "output": list(tail)}
            with self._lock:
                runs = self.runs()
                runs["latest"] = (runs.get("latest", []) + [run])[-3:]
                if code not in (0, "aborted"):
                    runs["failed"] = run
                self._write("ffmpeg_runs.json", json.dumps(runs, indent=1))
        except Exception:
            pass

    def runs(self):
        try:
            return json.loads(_read(self._path("ffmpeg_runs.json")) or "{}")
        except ValueError:
            return {}

    def install(self, app):
        """Catch errors the app didn't: in windows, in threads, and hard crashes."""
        old_hook, old_thread, old_tk = sys.excepthook, threading.excepthook, app.report_callback_exception

        def hook(kind, value, trace):
            self.error("".join(traceback.format_exception(kind, value, trace)))
            old_hook(kind, value, trace)

        def thread_hook(args):
            self.error("".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)))
            old_thread(args)

        def tk_hook(kind, value, trace):
            self.error("".join(traceback.format_exception(kind, value, trace)))
            try:
                old_tk(kind, value, trace)
            except Exception:
                pass    # a windowed EXE has nowhere to print

        sys.excepthook, threading.excepthook, app.report_callback_exception = hook, thread_hook, tk_hook
        try:
            kept = self.crashes()
            os.makedirs(self.folder, exist_ok=True)
            self._crash_file = open(self._path("crash.log"), "w", encoding="utf-8")
            self._crash_file.write(kept)
            self._crash_file.flush()
            faulthandler.enable(self._crash_file)
        except (OSError, RuntimeError, ValueError):
            pass


def clean(value, key=""):
    """A copy without the parts a report never holds."""
    if isinstance(value, dict):
        return {k: clean(v, k) for k, v in value.items()
                if str(k) not in DROP_KEYS and not any(p in str(k).lower() for p in DROP_KEY_PARTS)}
    if isinstance(value, (list, tuple)):
        return [clean(v, key) for v in value]
    return value


def clean_log_entry(value, key=""):
    """A developer log line: numbers, paths and a few named texts; nothing else, so no
    subtitle words or notes can slip through."""
    if isinstance(value, dict):
        return {k: clean_log_entry(v, k) for k, v in value.items()
                if str(k) not in DROP_KEYS and not any(p in str(k).lower() for p in DROP_KEY_PARTS)}
    if isinstance(value, (list, tuple)):
        return [clean_log_entry(v, key) for v in value]
    if isinstance(value, str) and key not in LOG_TEXT_KEYS and not PATH_START.match(value):
        return "(text left out)"
    return value


class Redactor:
    def __init__(self, hide_names, app_folders):
        self.hide_names = hide_names
        self.safe = [os.path.normcase(os.path.abspath(f)).replace("\\", "/") for f in app_folders if f]
        self.folders, self.stems = {}, {}

    def _add_path(self, path):
        norm = path.replace("\\", "/").rstrip("/")
        folder, _, name = norm.rpartition("/")
        stem, ext = os.path.splitext(name)
        is_file = bool(re.fullmatch(r"\.(?:%s|exe|dll|py|json|log)" % FILE_TYPES, ext, re.IGNORECASE))
        if not is_file:
            folder, stem = norm, ""
        inside = os.path.normcase(norm).replace("\\", "/")
        in_app = any(inside == s or inside.startswith(s + "/") for s in self.safe)
        if ext.lower() in (".exe", ".dll", ".py"):
            return
        if not in_app and len(folder) > 3 and folder not in self.folders:
            self.folders[folder] = f"<folder {len(self.folders) + 1}>"
        if stem and re.fullmatch(r"\.(?:%s)" % FILE_TYPES, ext, re.IGNORECASE) and not (in_app and ext.lower() == ".png"):
            self._add_stem(stem)

    def _add_stem(self, stem):
        if len(stem) >= 3 and stem not in self.stems:
            self.stems[stem] = f"<name {len(self.stems) + 1}>"

    def learn(self, value):
        """Find the film and folder names anywhere in the report's data."""
        if isinstance(value, dict):
            for k, v in value.items():
                self.learn(str(k))
                self.learn(v)
        elif isinstance(value, (list, tuple)):
            for v in value:
                self.learn(v)
        elif isinstance(value, str):
            if PATH_START.match(value) and WHOLE_PATH.fullmatch(value) and len(value) < 400:
                self._add_path(value)
            elif BARE_FILE.match(value) and len(value) < 250:
                self._add_stem(os.path.splitext(value)[0])
            for match in PATH_IN_TEXT.finditer(value):
                self._add_path(match.group(0))

    def apply(self, text):
        if self.hide_names:
            text = TITLE_LINE.sub(r"\1 <hidden>", text)
            for folder, token in sorted(self.folders.items(), key=lambda kv: -len(kv[0])):
                parts = [re.escape(p) for p in folder.split("/")]
                text = re.sub(r"[\\/]+".join(parts) + r"(?![\w])", token, text, flags=re.IGNORECASE)
            for stem, token in sorted(self.stems.items(), key=lambda kv: -len(kv[0])):
                text = re.sub(r"(?<![A-Za-z])" + re.escape(stem) + r"(?![A-Za-z])", token, text, flags=re.IGNORECASE)
        home = os.path.expanduser("~")
        if len(home) > 3:
            parts = [re.escape(p) for p in re.split(r"[\\/]+", home)]
            text = re.sub(r"[\\/]+".join(parts), "<home>", text, flags=re.IGNORECASE)
        for name, token in ((_user_name(), "<user>"), (platform.node(), "<computer>")):
            if len(name) >= 3:
                text = re.sub(r"(?<![A-Za-z])" + re.escape(name) + r"(?![A-Za-z])", token, text, flags=re.IGNORECASE)
        return EMAIL.sub("<email>", text)


def _user_name():
    try:
        return getpass.getuser()
    except Exception:
        return ""


def _memory():
    try:
        if sys.platform == "win32":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                    (n, ctypes.c_ulonglong) for n in ("total", "free", "tp", "fp", "tv", "fv", "ev")]
            status = Status(length=ctypes.sizeof(Status))
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
            return f"{status.total / 2**30:.0f} GB, {status.free / 2**30:.1f} GB free"
        total = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
        return f"{total / 2**30:.0f} GB"
    except Exception:
        return "unknown"


def _disk_space(paths):
    lines, seen = [], set()
    for path in paths:
        if not path:
            continue
        drive = os.path.splitdrive(os.path.abspath(path))[0] or os.path.dirname(os.path.abspath(path))
        if drive.lower() in seen:
            continue
        seen.add(drive.lower())
        label = f"Drive {drive}" if drive.endswith(":") else "Another drive or folder"
        try:
            usage = shutil.disk_usage(drive + os.sep if drive.endswith(":") else drive)
            lines.append(f"{label}  {usage.free / 2**30:,.0f} GB free of {usage.total / 2**30:,.0f} GB")
        except OSError:
            lines.append(f"{label}  not available")
    return lines


def _run_text(title, run):
    if not run:
        return ""
    command = " ".join(f'"{part}"' if " " in part else part for part in run.get("command", []))
    return "\n".join([f"{title}  ({run.get('time')}, result: {run.get('result')})", command, ""]
                     + run.get("output", []) + [""])


def gather_facts(app_name, app_version, ffmpeg, ffprobe, needs, recorder, extra):
    """Everything for the report, not yet redacted. Slow: call it off the main thread."""
    info = ffinfo.collect(app_name, app_version, ffmpeg, ffprobe, needs)
    build = info["Build"]
    computer = [f"Memory:  {_memory()}"] + _disk_space([recorder.app_dir] + list(extra.get("drives", ())))
    sections = [("This computer", "\n".join(computer)),
                ("FFmpeg", info["headline"] + "\n\n" + info["Summary"]),
                ("FFmpeg build", build)]
    runs = recorder.runs()
    return {"head": f"{app_name} {app_version}", "sections": sections,
            "runs": runs, "errors": recorder.errors(), "crashes": recorder.crashes(),
            "extra": [(title, clean(data)) for title, data in extra.get("sections", ())],
            "log": [clean_log_entry(entry) for entry in extra.get("log", ())],
            "app_dir": recorder.app_dir, "ffmpeg": ffmpeg}


def report_text(facts, note="", hide_names=True):
    app_folders = [facts["app_dir"], getattr(sys, "_MEIPASS", None),
                   os.path.dirname(facts["ffmpeg"]) if facts["ffmpeg"] else None]
    redactor = Redactor(hide_names, app_folders)
    redactor.learn([facts["runs"], facts["extra"], facts["log"], facts["errors"], note])
    now = datetime.datetime.now().strftime("%d %b %Y %H:%M")
    parts = [f"PROBLEM REPORT: {facts['head']}", f"Made {now}", "",
             "=== What went wrong ===", note.strip() or "(nothing written)", ""]
    for title, body in facts["sections"]:
        parts += [f"=== {title} ===", body, ""]
    runs = facts["runs"]
    latest = runs.get("latest", [])
    ffmpeg_runs = _run_text("Last failed run", runs.get("failed"))
    ffmpeg_runs += "".join("\n" + _run_text("Recent run", run) for run in reversed(latest) if run != runs.get("failed"))
    parts += ["=== FFmpeg runs ===", ffmpeg_runs.strip() or "None recorded.", "",
              "=== Program errors ===", facts["errors"].strip() or "None recorded.", ""]
    if facts["crashes"].strip():
        parts += ["=== Hard crash notes ===", facts["crashes"].strip(), ""]
    text = "\n".join(parts)
    # Data is redacted as it is, before JSON doubles the backslashes.
    def scrub(value):
        if isinstance(value, dict):
            return {redactor.apply(str(k)): scrub(v) for k, v in value.items()}
        if isinstance(value, list):
            return [scrub(v) for v in value]
        return redactor.apply(value) if isinstance(value, str) else value

    text = redactor.apply(text)
    for title, data in facts["extra"]:
        text += f"\n=== {title} ===\n" + json.dumps(scrub(data), indent=1, ensure_ascii=False) + "\n"
    if facts["log"]:
        text += "\n=== Recent actions ===\n" + "\n".join(
            json.dumps(scrub(entry), ensure_ascii=False) for entry in facts["log"]) + "\n"
    return text


def save_zip(path, text):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Problem Report.txt", text.replace("\r\n", "\n").replace("\n", "\r\n"))


def show_problem_report(parent, app_name, app_version, ffmpeg, ffprobe, needs, recorder, gather):
    """The window: what went wrong, the report to read, and Save Report. Modal."""
    extra = gather()    # on the main thread: it reads the app's own state
    dialog = ctk.CTkToplevel(parent)
    dialog.withdraw()
    dialog.title("Save a Problem Report")
    dialog.transient(parent)
    outer = ctk.CTkFrame(dialog, fg_color="transparent")
    outer.pack(fill="both", expand=True, padx=20, pady=(16, 16))
    ctk.CTkLabel(outer, text="Save a Problem Report", font=ctk.CTkFont(size=18, weight="bold"),
                 anchor="w").pack(fill="x")
    ctk.CTkLabel(outer, text="Nothing is sent. Save the report, then send us the file yourself.",
                 text_color=GREEN, anchor="w").pack(fill="x", pady=(2, 10))
    ctk.CTkLabel(outer, text="What went wrong?", anchor="w",
                 font=ctk.CTkFont(size=14, weight="bold")).pack(fill="x")
    note = ctk.CTkTextbox(outer, height=70, fg_color=INSET, text_color=TEXT, wrap="word",
                          font=ctk.CTkFont(size=14))
    note.pack(fill="x", pady=(4, 10))
    hide = ctk.BooleanVar(value=True)
    ctk.CTkCheckBox(outer, text="Hide film and folder names", variable=hide, command=lambda: show(),
                    checkbox_width=20, checkbox_height=20).pack(anchor="w")
    ctk.CTkLabel(outer, text="This is what the report holds (no films or subtitle files):", text_color=MUTED,
                 anchor="w").pack(fill="x", pady=(10, 0))

    foot = ctk.CTkFrame(outer, fg_color="transparent")
    foot.pack(side="bottom", fill="x", pady=(12, 0))
    status = ctk.CTkLabel(outer, text="", anchor="w", text_color=GREEN, font=ctk.CTkFont(size=13, weight="bold"))
    status.pack(side="bottom", fill="x", pady=(8, 0))
    box = ctk.CTkTextbox(outer, fg_color=INSET, text_color=TEXT, wrap="none",
                         font=ctk.CTkFont(family=ffinfo.MONO, size=12))
    box.pack(fill="both", expand=True, pady=(4, 0))
    state = {"facts": None, "saved": None}

    def current():
        return report_text(state["facts"], note.get("1.0", "end"), hide.get())

    def show():
        box.configure(state="normal")
        box.delete("1.0", "end")
        box.insert("1.0", current() if state["facts"] else "Gathering the details, please wait...")
        box.configure(state="disabled")

    def save():
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        stamp = datetime.datetime.now().strftime("%Y-%m-%d %H%M")
        path = ctk.filedialog.asksaveasfilename(
            parent=dialog, title="Save the Problem Report", defaultextension=".zip",
            filetypes=[("Zip file", "*.zip")], initialfile=f"{app_name} Problem Report {stamp}.zip",
            initialdir=desktop if os.path.isdir(desktop) else os.path.expanduser("~"))
        if not path or not dialog.winfo_exists():
            return
        try:
            show()      # with the latest note
            save_zip(path, current())
        except OSError as exc:
            status.configure(text=f"Couldn't save it: {exc}", text_color=AMBER)
            return
        state["saved"] = path
        status.configure(text=f"Saved: {os.path.basename(path)}", text_color=GREEN)
        folder_btn.configure(state="normal")

    close = ctk.CTkButton(foot, text="Close", width=90, fg_color=CARD_2, command=dialog.destroy)
    close.pack(side="right")
    save_btn = ctk.CTkButton(foot, text="Save Report...", width=150, command=save, state="disabled")
    save_btn.pack(side="right", padx=(0, 10))
    folder_btn = ctk.CTkButton(foot, text="Open Its Folder", width=140, fg_color=CARD_2, state="disabled",
                               command=lambda: ffinfo._open_folder(state["saved"]))
    folder_btn.pack(side="left")
    note.bind("<FocusOut>", lambda _e: show())

    answer = {}

    def work():
        try:
            answer["facts"] = gather_facts(app_name, app_version, ffmpeg, ffprobe, needs, recorder, extra)
        except Exception:
            answer["error"] = traceback.format_exc()

    def wait():     # the thread never touches the window itself
        if not dialog.winfo_exists():
            return
        if "facts" in answer:
            state["facts"] = answer["facts"]
            save_btn.configure(state="normal")
            show()
        elif "error" in answer:
            status.configure(text="Couldn't gather the details", text_color=AMBER)
            box.configure(state="normal")
            box.insert("end", "\n\n" + answer["error"])
            box.configure(state="disabled")
        else:
            dialog.after(100, wait)

    show()
    threading.Thread(target=work, daemon=True).start()
    wait()

    try:
        scale = ctk.ScalingTracker.get_window_scaling(dialog)
    except Exception:
        scale = 1.0
    width, height = 780, min(680, int(parent.winfo_screenheight() / scale) - 90)
    x = parent.winfo_rootx() + (parent.winfo_width() - int(width * scale)) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - int(height * scale)) // 2
    dialog.geometry(f"{width}x{height}+{max(x, 0)}+{max(y, 0)}")
    dialog.minsize(640, 480)
    dialog.bind("<Escape>", lambda _e: dialog.destroy())

    def appear():
        if not dialog.winfo_exists():
            return
        dialog.deiconify()
        dialog.lift()

        def grab():
            if dialog.winfo_exists():
                if not dialog.winfo_viewable():
                    dialog.after(50, grab)
                    return
                dialog.grab_set()
                note.focus_set()
        dialog.after(60, grab)
    dialog.after(60, appear)
    return dialog
