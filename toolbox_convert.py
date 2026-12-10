"""
Subtitle Converter -- JELLY-JAZZ SOFTWARE, for the Subtitle Toolbox (31 Oct 2026).

Any text subtitle format to any other, through pysubs2 (pip install pysubs2):
each file is read into one in-between form, then written out in the chosen format.

- Blu-ray PGS (.sup) and DVD VobSub (.idx/.sub) are pictures, not text. Both are
  read with OCR (toolbox_ocr.py): Blu-ray from 1 Nov 2026, DVD from 11 Nov 2026.
- Pictures are never written: no SUP (or any picture format) is offered as an
  output, and save() refuses one (Adrian, 31 Oct and 1 Nov 2026).
- ASS and SSA are written with the Toolbox's default style, or with no style
  of their own (pysubs2's plain "Default": Arial, white) (Adrian, 31 Oct 2026).
- MicroDVD and MPL2 count in frames or tenths of a second, so MicroDVD needs
  the film's frame rate.
"""

import os
import re

import pysubs2

# What can be read: extension -> pysubs2's format name (None = let pysubs2 tell).
READ_EXTS = {".srt": "srt", ".ass": "ass", ".ssa": "ssa", ".vtt": "vtt", ".ttml": "ttml", ".dfxp": "ttml",
             ".xml": "ttml", ".smi": "sami", ".sami": "sami", ".sub": "microdvd", ".txt": None}
PICTURE_EXTS = {".sup": "Blu-ray (PGS)", ".idx": "DVD (VobSub)"}
OCR_KIND = "Blu-ray (PGS)"   # the pictures that are read with OCR...
DVD_KIND = "DVD (VobSub)"    # ...and DVD ones (11 Nov 2026)
OCR_KINDS = (OCR_KIND, DVD_KIND)
NEVER_WRITE = (".sup", ".idx")  # picture formats: read only, never an output

# What can be written: the name shown -> (pysubs2 format or "text", extension, what it keeps).
WRITE_FORMATS = {
    "SRT  (.srt)": ("srt", ".srt", "italic, bold, underline"),
    "ASS  (.ass)": ("ass", ".ass", "everything"),
    "SSA  (.ssa)": ("ssa", ".ssa", "most styling"),
    "WebVTT  (.vtt)": ("vtt", ".vtt", "italic, bold, underline"),
    "TTML / DFXP  (.ttml)": ("ttml", ".ttml", "italic, bold, underline"),
    "MicroDVD  (.sub)": ("microdvd", ".sub", "italic, bold, underline"),
    "MPL2  (.txt)": ("mpl2", ".txt", "no styling"),
    "Plain text  (.txt)": ("text", ".txt", "the words only, no times"),
}
ASS_STYLES = ("Toolbox default", "No style")
FRAME_RATES = ("23.976", "24", "25", "29.97", "30", "50", "59.94")


class ConvertError(Exception):
    """A file that couldn't be read or written, with a message for the window."""


def read_kind(path):
    """A short name for the file's format, or None if it can't be read."""
    ext = os.path.splitext(path)[1].lower()
    if ext in PICTURE_EXTS:
        return PICTURE_EXTS[ext]
    if ext == ".sub" and _is_vobsub(path):
        return DVD_KIND
    return {"srt": "SRT", "ass": "ASS", "ssa": "SSA", "vtt": "WebVTT", "ttml": "TTML", "sami": "SAMI",
            "microdvd": "MicroDVD"}.get(READ_EXTS.get(ext, "?"), "Text" if ext == ".txt" else None)


def _is_vobsub(path):
    """A DVD .sub is a binary file with a .idx beside it; a MicroDVD .sub is text."""
    if os.path.isfile(os.path.splitext(path)[0] + ".idx"):
        return True
    try:
        with open(path, "rb") as fh:
            return fh.read(4) == b"\x00\x00\x01\xba"  # an MPEG pack header
    except OSError:
        return False


def _read_text(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    for enc in ("utf-8-sig", "utf-16"):
        if enc == "utf-16" and not raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
            continue
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode("cp1252", "replace")  # older Western files


def load(path, fps=None):
    """The subtitles of a file as a pysubs2 SSAFile. Raises ConvertError."""
    kind = read_kind(path)
    if kind in OCR_KINDS:
        raise ConvertError(f"{kind} subtitles are pictures: they're read with OCR (toolbox_ocr.py).")
    if kind in PICTURE_EXTS.values():
        raise ConvertError(f"{kind} subtitles are pictures, not text, so they can't be converted yet.")
    if kind is None:
        raise ConvertError("This isn't a subtitle format the converter knows.")
    text = _read_text(path)
    fmt = READ_EXTS.get(os.path.splitext(path)[1].lower())
    try:
        if fmt == "microdvd" and not re.match(r"\s*\{1\}\{1\}[\d.]+", text):
            subs = pysubs2.SSAFile.from_string(text, format_=fmt, fps=fps or 23.976)
        else:
            subs = pysubs2.SSAFile.from_string(text, format_=fmt)
    except Exception as exc:
        raise ConvertError(f"It couldn't be read: {exc}") from exc
    subs.events = [e for e in subs.events if not e.is_comment and e.plaintext.strip()]
    if not subs.events:
        raise ConvertError("It has no subtitle lines.")
    return subs


def _toolbox_style():
    """White Arial with a black outline and a soft shadow, near the bottom:
    readable over any picture, sized for a 1920 x 1080 film (and scaled for others)."""
    return pysubs2.SSAStyle(fontname="Arial", fontsize=60, primarycolor=pysubs2.Color(255, 255, 255),
                            outlinecolor=pysubs2.Color(0, 0, 0), backcolor=pysubs2.Color(0, 0, 0, 128),
                            outline=3, shadow=1.5, marginl=120, marginr=120, marginv=60,
                            alignment=pysubs2.Alignment.BOTTOM_CENTER)


def losses(subs, fmt):
    """What will be lost going to `fmt`, as short phrases ([] if nothing)."""
    lost = []
    if fmt not in ("ass", "ssa"):
        texts = " ".join(e.text for e in subs.events)
        if re.search(r"\\(pos|move|an?\d|org)\b", texts):
            lost.append("positions on the screen")
        if re.search(r"\\(c|[1-4]c|fn|fs)[&\dA-Za-z]", texts) or len(subs.styles) > 1:
            lost.append("colours, fonts and styles")
        if re.search(r"\\[kK][fo]?\d", texts):
            lost.append("karaoke timing")
    if fmt == "mpl2" and re.search(r"\\[bu]1", " ".join(e.text for e in subs.events)):
        lost.append("bold and underline")
    if fmt == "text":
        lost.append("the times")
    return lost


def save(subs, path, fmt, ass_style="Toolbox default", fps=23.976):
    """Writes `subs` to `path` in `fmt` (UTF-8), through a .part file.
    Picture formats are never written."""
    if os.path.splitext(path)[1].lower() in NEVER_WRITE or fmt not in {f for f, _e, _k in WRITE_FORMATS.values()}:
        raise ConvertError("Blu-ray and DVD picture subtitles can be read, but never written.")
    if fmt == "text":
        out = "\n".join(e.plaintext.replace("\n", " ").strip() for e in subs.events) + "\n"
    else:
        if fmt in ("ass", "ssa") and not _has_own_styling(subs):
            if ass_style == "Toolbox default":
                subs.styles = {"Default": _toolbox_style()}
                subs.info["PlayResX"], subs.info["PlayResY"] = "1920", "1080"
            else:
                subs.styles = {"Default": pysubs2.SSAStyle()}
            for e in subs.events:
                e.style = "Default"
        try:
            out = subs.to_string(fmt, fps=fps)
        except Exception as exc:
            raise ConvertError(f"It couldn't be written: {exc}") from exc
    part = path + ".part"
    try:
        with open(part, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(out)
        os.replace(part, path)
    except OSError as exc:
        try:
            os.remove(part)
        except OSError:
            pass
        raise ConvertError(f"It couldn't be saved: {exc}") from exc


def load_track(ffmpeg, film, number, codec, run_kwargs=None):
    """A subtitle track inside a film (its number among the film's subtitle
    tracks), read with FFmpeg: ASS/SSA tracks as ASS, to keep their styling."""
    import subprocess
    fmt = "ass" if codec in ("ass", "ssa") else "srt"
    try:
        done = subprocess.run([ffmpeg, "-hide_banner", "-v", "error", "-i", film, "-map", f"0:s:{number}",
                               "-f", fmt, "-"], capture_output=True, timeout=600, **(run_kwargs or {}))
    except (OSError, subprocess.SubprocessError) as exc:
        raise ConvertError(f"The film's track couldn't be read: {exc}") from exc
    subs = pysubs2.SSAFile.from_string(done.stdout.decode("utf-8", "replace"), format_=fmt)
    subs.events = [e for e in subs.events if not e.is_comment and e.plaintext.strip()]
    if not subs.events:
        raise ConvertError("The film's track has no lines that could be read.")
    return subs


def _has_own_styling(subs):
    """An ASS/SSA file keeps its own styles; files from other formats get the chosen one."""
    return getattr(subs, "format", None) in ("ass", "ssa")


def out_name(source, ext, folder=None, word="Converted"):
    """The new file's path: the same name with the new extension, beside the
    source (or in `folder`). If that's the source itself or already exists,
    `word` goes before any [tags]: "Film [m3].srt" -> "Film Converted [m3].srt"."""
    stem = os.path.splitext(os.path.basename(source))[0]
    folder = folder or os.path.dirname(source)
    path = os.path.join(folder, stem + ext)
    if os.path.normcase(os.path.abspath(path)) != os.path.normcase(os.path.abspath(source)) \
            and not os.path.exists(path):
        return path
    m = re.match(r"^(.*?)((?:\s*\[[^\]]*\])*)$", stem)
    title, tags = (m.group(1), m.group(2)) if m and m.group(1).strip() else (stem, "")
    path = os.path.join(folder, f"{title.rstrip()} {word}{tags}{ext}")
    n = 2
    while os.path.exists(path):
        path = os.path.join(folder, f"{title.rstrip()} {word} {n}{tags}{ext}")
        n += 1
    return path
