"""Recovery (Adrian, 3 Nov 2026): fine-tuning in Advanced Timing Adjustments is slow work, and
until it's saved it lives only in memory. So while the timing isn't saved, a copy of the lines
as Save as a New SRT would write them is kept in a Recovery folder beside the app; if the app
or the PC goes down, the next start offers it back.

    Recovery\\recovery.srt            the lines, timed as they are now (an ordinary SRT)
    Recovery\\recovery.json           what they belong to: the film, the SRT, when, how many changes
    Recovery\\recovery-previous.*     the copy before that, in case the last one was spoilt
    Recovery\\Set aside\\             copies not restored when offered, kept in case
    Recovery\\in-use.lock             held while a Toolbox is open (see take_lock)

Each file is written to a .tmp first, flushed to the disk, then put in place, so a crash while
saving leaves the copy before it whole. Nothing leaves the PC.
"""

import datetime
import json
import os

FOLDER_NAME = "Recovery"
_CURRENT = "recovery"
_PREVIOUS = "recovery-previous"


def take_lock(folder):
    """The folder for this copy of the app only: a second Toolbox open at the same time mustn't
    offer the first one's work as left by a crash, or write over it. The lock goes when the app
    does, crash or not. Returns the open lock file (keep it), or None if another Toolbox has it."""
    try:
        os.makedirs(folder, exist_ok=True)
        fh = open(os.path.join(folder, "in-use.lock"), "a+")
    except OSError:
        return None
    try:
        if os.name == "nt":
            import msvcrt
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    return fh


def _write(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def _pair(folder, name):
    return os.path.join(folder, name + ".srt"), os.path.join(folder, name + ".json")


def save(folder, srt_text, info):
    """Keep this copy, and the one before it as the previous one. info: plain JSON values."""
    os.makedirs(folder, exist_ok=True)
    srt, meta = _pair(folder, _CURRENT)
    old_srt, old_meta = _pair(folder, _PREVIOUS)
    if os.path.isfile(srt) and os.path.isfile(meta):
        os.replace(srt, old_srt)
        os.replace(meta, old_meta)
    info = dict(info, saved=datetime.datetime.now().isoformat(timespec="seconds"))
    _write(srt, srt_text)
    _write(meta, json.dumps(info, indent=1))   # last: a copy only counts once its SRT is whole


def load(folder):
    """The newest whole copy: (srt_text, info), or None if there's nothing to recover."""
    for name in (_CURRENT, _PREVIOUS):
        srt, meta = _pair(folder, name)
        try:
            with open(meta, "r", encoding="utf-8") as fh:
                info = json.load(fh)
            with open(srt, "r", encoding="utf-8") as fh:
                text = fh.read()
        except (OSError, ValueError):
            continue
        if " --> " in text:
            return text, info
    return None


def clear(folder):
    """The work is in a file now (or was let go on purpose): nothing to recover."""
    for name in (_CURRENT, _PREVIOUS):
        for path in _pair(folder, name):
            for leftover in (path, path + ".tmp"):
                try:
                    os.remove(leftover)
                except OSError:
                    pass


def set_aside(folder):
    """Not restored when offered: moved to Set aside\\, so it isn't offered again but isn't lost.
    Returns the SRT's new path, or None."""
    found = load(folder)
    if found is None:
        clear(folder)
        return None
    text, info = found
    aside = os.path.join(folder, "Set aside")
    os.makedirs(aside, exist_ok=True)
    stem = os.path.splitext(os.path.basename(info.get("subtitles") or "subtitles"))[0]
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H%M%S")
    path = os.path.join(aside, f"{stem} [Recovered {stamp}].srt")
    try:
        _write(path, text)
        _write(os.path.splitext(path)[0] + ".json", json.dumps(info, indent=1))
    except OSError:
        return None     # left where it is, to be offered again
    clear(folder)
    return path
