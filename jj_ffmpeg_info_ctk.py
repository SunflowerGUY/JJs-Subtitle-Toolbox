"""JJ FFmpeg Info window (CustomTkinter): Help > FFmpeg Info, shared by Little Freddy and
the Subtitle Toolbox (1 December 2026). Keep the copies in both projects the same.

    import jj_ffmpeg_info_ctk as ffinfo
    ffinfo.show_ffmpeg_info(root, APP_NAME, APP_VERSION, ffmpeg_path, ffprobe_path,
                            needs={"encoders": (...), "decoders": (...), "filters": (...)},
                            extras=(("Whisper", "Installed"),))

It shows what the app is really using: found or not, where, the version, how it was built,
the encoders and decoders (with a search box), whether the GPU encoders work on this PC,
and whether anything the app needs is missing. Copy Report puts the lot on the clipboard.
Nothing is sent anywhere.
"""

import datetime
import os
import platform
import re
import shutil
import subprocess
import sys
import threading

import customtkinter as ctk

try:
    from jj_stylish_dashboard_ctk import AMBER, CARD_2, INSET, MUTED, TEXT
except ImportError:     # the JJ Stylish Dashboard palette
    AMBER, CARD_2, INSET, MUTED, TEXT = "#fbbf24", "#1b2442", "#0d1226", "#8b93b5", "#e6e9f5"

GREEN = "#34d399"
MONO = "Consolas" if sys.platform == "win32" else "DejaVu Sans Mono"
NO_WINDOW = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
PAGES = ("Summary", "Build", "Encoders", "Decoders")
GPU_ENCODERS = (("h264_nvenc", "NVIDIA H.264"), ("hevc_nvenc", "NVIDIA H.265"), ("av1_nvenc", "NVIDIA AV1"),
                ("h264_qsv", "Intel H.264"), ("hevc_qsv", "Intel H.265"),
                ("h264_amf", "AMD H.264"), ("hevc_amf", "AMD H.265"))


def _run(cmd, timeout=20):
    """(worked, output). Never raises."""
    try:
        done = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                              universal_newlines=True, errors="replace", timeout=timeout, **NO_WINDOW)
        return done.returncode == 0, done.stdout or ""
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)


def parse_codecs(output):
    """[(kind, name, description)] from ffmpeg -encoders or -decoders."""
    found, started = [], False
    for line in output.splitlines():
        if set(line.strip()) == {"-"}:
            started = True
            continue
        parts = line.split(None, 2)
        if started and len(parts) >= 2 and parts[0][0] in "VAS":
            found.append((parts[0][0], parts[1], parts[2] if len(parts) > 2 else ""))
    return found


def parse_filters(output):
    return {m.group(1) for m in re.finditer(r"^\s*[A-Z.|]{2,3}\s+(\S+)\s+\S*->\S*", output, re.MULTILINE)}


def parse_version(output):
    """Version, compiler, configure flags and library versions from -version."""
    info = {"version": "unknown", "compiler": "", "flags": [], "libraries": []}
    for line in output.splitlines():
        match = re.match(r"ff\w+ version (\S+)", line)
        if match:
            info["version"] = match.group(1)
        elif line.startswith("built with "):
            info["compiler"] = line[len("built with "):].strip()
        elif line.startswith("configuration:"):
            info["flags"] = line[len("configuration:"):].split()
        elif line.startswith("lib"):
            name, _, rest = line.partition(" ")
            info["libraries"].append((name, rest.split("/")[0].replace(" ", "")))
    return info


def _file_facts(path):
    try:
        stat = os.stat(path)
    except OSError:
        return ""
    when = datetime.datetime.fromtimestamp(stat.st_mtime).strftime("%d %b %Y")
    return f"{stat.st_size / 1048576:.0f} MB, dated {when}"


def _where(path, app_folder):
    folder = os.path.normcase(os.path.dirname(os.path.abspath(path)))
    if app_folder and folder == os.path.normcase(os.path.abspath(app_folder)):
        return "Beside the app"
    on_path = shutil.which(os.path.splitext(os.path.basename(path))[0])
    if on_path and os.path.normcase(os.path.abspath(on_path)) == os.path.normcase(os.path.abspath(path)):
        return "On the system PATH"
    return "Another folder (from Settings or found automatically)"


def collect(app_name, app_version, ffmpeg, ffprobe, needs=None, extras=()):
    """Asks FFmpeg about itself. Returns {"headline", "ok", "Summary", "Build",
    "encoders", "decoders"}. Takes a few seconds, so call it off the main thread."""
    needs = needs or {}
    app_folder = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else sys.argv[0]))
    summary, build = [], []
    found = {}
    for name, path in (("FFmpeg", ffmpeg), ("FFprobe", ffprobe)):
        worked, output = _run([path, "-version"]) if path else (False, "")
        found[name] = parse_version(output) if worked else None
        summary.append(f"{name} detected:   {'Yes' if worked else 'No'}")
        if path:
            summary.append(f"  Location:        {path}")
            summary.append(f"  Found:           {_where(path, app_folder)}")
            facts = _file_facts(path)
            if facts:
                summary.append(f"  File:            {facts}")
        if worked:
            summary.append(f"  Version:         {found[name]['version']}")
        elif path:
            summary.append(f"  It didn't run:   {output.strip()[:300]}")
        summary.append("")

    main = found["FFmpeg"]
    encoders, decoders, filters, hwaccels, gpu, missing = [], [], set(), [], [], []
    if main:
        if found["FFprobe"] and found["FFprobe"]["version"] != main["version"]:
            summary += ["Note: FFmpeg and FFprobe are different versions.", ""]
        encoders = parse_codecs(_run([ffmpeg, "-hide_banner", "-encoders"])[1])
        decoders = parse_codecs(_run([ffmpeg, "-hide_banner", "-decoders"])[1])
        filters = parse_filters(_run([ffmpeg, "-hide_banner", "-filters"])[1])
        hw = _run([ffmpeg, "-hide_banner", "-hwaccels"])[1].splitlines()
        hwaccels = [line.strip() for line in hw[1:] if line.strip()]
        have = {"encoders": {n for _k, n, _d in encoders}, "decoders": {n for _k, n, _d in decoders},
                "filters": filters}
        for kind, wanted in needs.items():
            missing += [f"{name} ({kind[:-1]})" for name in wanted if name not in have[kind]]
        for name, label in GPU_ENCODERS:    # listed isn't the same as working: try one frame
            if name in have["encoders"]:
                worked, _out = _run([ffmpeg, "-hide_banner", "-v", "error", "-f", "lavfi", "-i",
                                     "color=size=640x360:duration=0.1", "-frames:v", "1", "-pix_fmt", "yuv420p",
                                     "-c:v", name, "-f", "null", "-"], timeout=15)
                gpu.append((label, name, worked))

        count = lambda items, kind: sum(1 for k, _n, _d in items if k == kind)
        summary.append(f"Encoders:   {len(encoders)}  ({count(encoders, 'V')} video, "
                       f"{count(encoders, 'A')} audio, {count(encoders, 'S')} subtitle)")
        summary.append(f"Decoders:   {len(decoders)}  ({count(decoders, 'V')} video, "
                       f"{count(decoders, 'A')} audio, {count(decoders, 'S')} subtitle)")
        summary.append(f"Filters:    {len(filters)}")
        summary.append("")
        summary.append(f"What {app_name} needs:   " + ("all present" if not missing else "MISSING"))
        summary += [f"  {item}" for item in missing]
        summary.append("")
        summary.append(f"Hardware decoding listed:   {', '.join(hwaccels) or 'none'}")
        summary.append("GPU encoders, tried on this PC:")
        summary += [f"  {label:<14} {name:<12} {'Works' if worked else 'Not available'}"
                    for label, name, worked in gpu] or ["  none in this build"]
        summary.append("")

        licence = ("Non-free: this build must not be shared" if "--enable-nonfree" in main["flags"]
                   else "GPL" if "--enable-gpl" in main["flags"] else "LGPL")
        build += [f"Version:    {main['version']}", f"Compiler:   {main['compiler'] or 'unknown'}",
                  f"Licence:    {licence}", "", "Libraries:"]
        build += [f"  {name:<16}{version}" for name, version in main["libraries"]]
        build += ["", "Configuration:"] + [f"  {flag}" for flag in main["flags"]]

    gpu_names = ""
    smi = shutil.which("nvidia-smi")
    if smi:
        worked, output = _run([smi, "--query-gpu=name,driver_version", "--format=csv,noheader"], timeout=8)
        if worked:
            gpu_names = "; ".join(line.strip() for line in output.splitlines() if line.strip())
    summary.append("This computer:")
    summary.append(f"  App:             {app_name} {app_version}")
    summary.append(f"  System:          {platform.system()} {platform.release()} ({platform.version()})")
    summary.append(f"  Processor:       {os.cpu_count()} threads")
    if gpu_names:
        summary.append(f"  NVIDIA GPU:      {gpu_names}  (name, driver)")
    summary += [f"  {label + ':':<17}{value}" for label, value in extras]

    if not main:
        headline, ok = "FFmpeg isn't available. Set its location in the app, or download it from ffmpeg.org.", False
    elif not found["FFprobe"]:
        headline, ok = "FFmpeg works, but FFprobe wasn't found.", False
    elif missing:
        headline, ok = f"This FFmpeg is missing {len(missing)} thing(s) the app needs: see Summary.", False
    else:
        headline, ok = f"FFmpeg is ready: everything {app_name} needs is there.", True
    return {"headline": headline, "ok": ok, "Summary": "\n".join(summary),
            "Build": "\n".join(build) or "FFmpeg didn't run, so there's nothing to show.",
            "encoders": encoders, "decoders": decoders}


def codec_text(items, words=""):
    """The Encoders or Decoders page: grouped by kind, filtered by the search words."""
    words = words.strip().lower()
    lines = []
    for kind, title in (("V", "Video"), ("A", "Audio"), ("S", "Subtitle")):
        chosen = [(n, d) for k, n, d in items if k == kind and (not words or words in f"{n} {d}".lower())]
        if chosen:
            lines += [f"{title} ({len(chosen)})"] + [f"  {n:<22}{d}" for n, d in chosen] + [""]
    return "\n".join(lines) or "Nothing matches."


def report_text(result):
    return "\n".join(["FFmpeg Info", result["headline"], "", result["Summary"], "", "=== Build ===",
                      result["Build"], "", "=== Encoders ===", codec_text(result["encoders"]),
                      "=== Decoders ===", codec_text(result["decoders"])])


def _open_folder(path):
    folder = os.path.dirname(os.path.abspath(path))
    try:
        if sys.platform == "win32":
            os.startfile(folder)
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", folder])
    except OSError:
        pass


def show_ffmpeg_info(parent, app_name, app_version, ffmpeg, ffprobe, needs=None, extras=()):
    """Open the FFmpeg Info window over parent, centred, modal; Esc or Close shut it."""
    dialog = ctk.CTkToplevel(parent)
    dialog.withdraw()
    dialog.title("FFmpeg Info")
    dialog.transient(parent)
    outer = ctk.CTkFrame(dialog, fg_color="transparent")
    outer.pack(fill="both", expand=True, padx=20, pady=(16, 16))

    ctk.CTkLabel(outer, text="FFmpeg Environment", font=ctk.CTkFont(size=18, weight="bold"),
                 anchor="w").pack(fill="x")
    headline = ctk.CTkLabel(outer, text="Checking FFmpeg...", text_color=MUTED, anchor="w",
                            font=ctk.CTkFont(size=14, weight="bold"))
    headline.pack(fill="x", pady=(4, 10))

    bar = ctk.CTkFrame(outer, fg_color="transparent")
    bar.pack(fill="x")
    page = ctk.StringVar(value=PAGES[0])
    tabs = ctk.CTkSegmentedButton(bar, values=list(PAGES), variable=page, command=lambda _v: show())
    tabs.pack(side="left")
    search = ctk.CTkEntry(bar, width=220, placeholder_text="Search, e.g. 264 or aac")

    foot = ctk.CTkFrame(outer, fg_color="transparent")
    foot.pack(side="bottom", fill="x", pady=(12, 0))
    box = ctk.CTkTextbox(outer, fg_color=INSET, text_color=TEXT, wrap="none",
                         font=ctk.CTkFont(family=MONO, size=13))
    box.pack(fill="both", expand=True, pady=(10, 0))
    state = {"result": None}

    def put(text):
        box.configure(state="normal")
        box.delete("1.0", "end")
        box.insert("1.0", text)
        box.configure(state="disabled")

    def show():
        name, result = page.get(), state["result"]
        listing = name in ("Encoders", "Decoders")
        if listing:
            search.pack(side="right")
        else:
            search.pack_forget()
        if result is None:
            put("Please wait...")
        elif listing:
            put(codec_text(result[name.lower()], search.get()))
        else:
            put(result[name])

    def copy():
        if state["result"] is None:
            return
        dialog.clipboard_clear()
        dialog.clipboard_append(report_text(state["result"]))
        copy_btn.configure(text="Copied")
        dialog.after(1500, lambda: copy_btn.winfo_exists() and copy_btn.configure(text="Copy Report"))

    close = ctk.CTkButton(foot, text="Close", width=90, command=dialog.destroy)
    close.pack(side="right")
    copy_btn = ctk.CTkButton(foot, text="Copy Report", width=120, fg_color=CARD_2, command=copy, state="disabled")
    copy_btn.pack(side="left")
    folder_btn = ctk.CTkButton(foot, text="Open FFmpeg Folder", width=160, fg_color=CARD_2,
                               command=lambda: _open_folder(ffmpeg), state="normal" if ffmpeg else "disabled")
    folder_btn.pack(side="left", padx=(8, 0))
    search.bind("<KeyRelease>", lambda _e: show())

    answer = {}

    def work():
        try:
            answer["result"] = collect(app_name, app_version, ffmpeg, ffprobe, needs, extras)
        except Exception as exc:    # shown in the window rather than lost
            answer["error"] = str(exc)

    def wait():     # the thread never touches the window itself
        if not dialog.winfo_exists():
            return
        if "result" in answer:
            result = state["result"] = answer["result"]
            headline.configure(text=result["headline"], text_color=GREEN if result["ok"] else AMBER)
            copy_btn.configure(state="normal")
            show()
        elif "error" in answer:
            headline.configure(text="Couldn't check FFmpeg", text_color=AMBER)
            put(answer["error"])
        else:
            dialog.after(100, wait)

    show()
    threading.Thread(target=work, daemon=True).start()
    wait()

    try:
        scale = ctk.ScalingTracker.get_window_scaling(dialog)
    except Exception:
        scale = 1.0
    width, height = 780, min(620, int(parent.winfo_screenheight() / scale) - 90)
    x = parent.winfo_rootx() + (parent.winfo_width() - int(width * scale)) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - int(height * scale)) // 2
    dialog.geometry(f"{width}x{height}+{max(x, 0)}+{max(y, 0)}")
    dialog.minsize(640, 420)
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
                dialog.focus_force()
                close.focus_set()
        dialog.after(60, grab)
    dialog.after(60, appear)
    return dialog


if __name__ == "__main__":      # a quick look: python jj_ffmpeg_info_ctk.py
    ctk.set_appearance_mode("dark")
    root = ctk.CTk()
    root.geometry("900x700")
    ctk.CTkButton(root, text="FFmpeg Info...", command=lambda: show_ffmpeg_info(
        root, "Demo App", "1.0", shutil.which("ffmpeg"), shutil.which("ffprobe"))).pack(pady=40)
    root.mainloop()
