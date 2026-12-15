"""Reading a film's sound on its own clock, and spotting a damaged film (16 Dec 2026).

FFmpeg hands the sound over as plain samples with no times on them, so sound
that is missing from a file (a download that never finished) simply closed up,
and everything after it seemed to come early. Show Boat's copy at 99.5% lacked
26.5 s, and Measure Drift called that a scene missing from the film. Every
reader of the sound now starts its filters with KEEP_TIME, which puts silence
where the sound is missing and keeps the rest in place.

check() then says whether the file is damaged: it looks only when FFmpeg
complained while reading, so a healthy film isn't read twice.
"""

import json
import os
import subprocess

KEEP_TIME = "aresample=async=1:first_pts=0"
LEAST_GAP = 1.0      # seconds: shorter holes aren't worth telling
MANY_ERRORS = 20     # this many complaints count as damage even with no hole found
CUT_SHORT = ("ended prematurely", "partial file")


def gaps_in(packets, start=0.0):
    """[(from, length)] in seconds where the sound's packets [(time, length)] leave a
    hole of LEAST_GAP or more; times counted from the file's start."""
    out, end = [], None
    for at, length in packets:
        if end is not None and at - end >= LEAST_GAP:
            out.append((end - start, at - end))
        end = at + length if end is None else max(end, at + length)
    return out


def _sound_gaps(ffprobe, film, track, run_kwargs):
    cmd = [ffprobe, "-v", "error", "-select_streams", f"a:{track}", "-show_entries",
           "packet=pts_time,duration_time:format=start_time", "-of", "compact", film]
    run = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=1800, **(run_kwargs or {}))
    packets, start = [], 0.0
    for line in run.stdout.decode("utf-8", "replace").splitlines():
        kind, *fields = line.split("|")
        values = dict(f.split("=", 1) for f in fields if "=" in f)
        try:
            if kind == "format":
                start = float(values["start_time"])
            elif kind == "packet":
                length = values.get("duration_time", "N/A")
                packets.append((float(values["pts_time"]), 0.0 if length == "N/A" else float(length)))
        except (KeyError, ValueError):
            continue
    return gaps_in(packets, start)


def check(ffprobe, film, errors, track=0, run_kwargs=None):
    """What's wrong with the file, from what FFmpeg said while reading its sound
    (errors, its -v error output): {"gaps": [(from, length)], "cut": ends early},
    or None for a file that reads well enough."""
    lines = [x for x in (errors or "").splitlines() if x.strip()]
    if not lines:
        return None
    gaps = []
    if ffprobe:
        try:
            gaps = _sound_gaps(ffprobe, film, track, run_kwargs)
        except (OSError, subprocess.SubprocessError):
            pass
    cut = any(words in line for line in lines for words in CUT_SHORT)
    if not gaps and not cut and len(lines) < MANY_ERRORS:
        return None
    return {"gaps": [[round(a, 2), round(n, 2)] for a, n in gaps], "cut": cut}


# ---------------------------------------------------------------- kept with the speech

_known = {}   # the report's file: the report


def _path(film, track):
    import toolbox_timeline as tl      # here: it needs numpy, and it imports this module
    path = tl._cache_path(film, track, "damage")
    return path[:-4] + ".json" if path else None


def remember(film, report, track=0):
    """Keep check()'s answer beside the speech kept for this film."""
    path = _path(film, track)
    if path is None:
        return
    _known[path] = report
    try:
        if report is None:
            if os.path.isfile(path):
                os.remove(path)
            return
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(report, f)
    except OSError:
        pass


def known(film, track=0):
    """The kept answer for this film as it is now on disk, or None."""
    path = _path(film, track) if film else None
    if path is None:
        return None
    if path not in _known:
        try:
            with open(path, encoding="utf-8") as f:
                _known[path] = json.load(f)
        except (OSError, ValueError):
            _known[path] = None
    return _known[path]


def _clock(seconds):
    seconds = int(round(seconds))
    return f"{seconds // 3600}:{seconds // 60 % 60:02d}:{seconds % 60:02d}"


def describe(report):
    """The damage in words, for the Correction panel."""
    what = []
    gaps = report.get("gaps") or []
    if gaps:
        places = [f"{_clock(a)} ({n:.0f} s)" for a, n in gaps[:4]]
        if len(gaps) > 4:
            places.append(f"{len(gaps) - 4} more places")
        what.append("sound is missing at " + (", ".join(places[:-1]) + " and " + places[-1]
                                              if len(places) > 1 else places[0]))
    if report.get("cut"):
        what.append("the file ends early")
    found = ", and ".join(what) if what else "parts of it couldn't be read"
    if gaps or not report.get("cut"):
        effect = ("The lost sound is allowed for, so it doesn't count as a missing scene, but picture and "
                  "sound will break up in those places.")
    else:
        effect = "The last part of the film isn't there."
    return (f"Damaged or incomplete video file: {found}. {effect} Get a complete copy before keeping a video "
            "saved from this one.")
