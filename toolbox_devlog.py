"""Developer Mode's log (Adrian, 2 Nov 2026): while it's on, every subtitle operation
is written down for Claude to evaluate, instead of screenshots and file paths.

The log goes in DRIFT TESTING\\Developer Log (found beside the EXE or script, or one or
two folders up, as the Whisper Pack is), else a "Developer Log" folder beside the app:

    <date>.jsonl          one line per operation: {"time", "event", ...}, readable JSON
    Subtitles\\           a copy of each SRT the operations used, the first time it's seen,
                          so a case can be re-run after the original is deleted
    Speech\\              each film's speech measurement (numpy), so Measure Drift can be
                          re-run without the film

Nothing leaves the PC.

All of the above is Developer Mode: only where developer_mode() says so (1 December 2026).
Everyone else gets a short list of recent actions, actions.jsonl in "Problem Report Logs",
for Help > Save a Problem Report: size limited, no subtitle copies, no speech files.
"""

import datetime
import hashlib
import json
import os
import shutil
import sys

FOLDER_NAME = "Developer Log"
_TESTING = "DRIFT TESTING"
SHORT_NAME = "actions.jsonl"
SHORT_LINES = 100
SHORT_BYTES = 200_000


def developer_mode(app_dir, settings):
    """"developer_mode": true or false in settings.json decides it; without that line, it's on
    where the DRIFT TESTING folder is (Adrian's project, and the EXE in its dist)."""
    if "developer_mode" in settings:
        return settings["developer_mode"] is True
    folders = (app_dir, os.path.dirname(app_dir), os.path.dirname(os.path.dirname(app_dir)))
    return any(os.path.isdir(os.path.join(folder, _TESTING)) for folder in folders)


def find_folder(app_dir):
    """DRIFT TESTING\\Developer Log beside the app or up to two folders above it
    (dist\\<name>\\ finds the project's), else Developer Log beside the app."""
    here = app_dir
    for folder in (here, os.path.dirname(here), os.path.dirname(os.path.dirname(here))):
        if os.path.isdir(os.path.join(folder, _TESTING)):
            return os.path.join(folder, _TESTING, FOLDER_NAME)
    return os.path.join(app_dir, FOLDER_NAME)


def _plain(value):
    """Something json can write: numbers rounded, numpy values made plain."""
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_plain(v) for v in value]
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        try:
            value = value.item()
        except (TypeError, ValueError):
            return str(value)
    if isinstance(value, float):
        return round(value, 4)
    if value is None or isinstance(value, (bool, int, str)):
        return value
    return str(value)


class DevLog:
    def __init__(self, folder, version, full=True, clean=None):
        self.full = full        # Developer Mode; otherwise the short list only
        self.clean = clean      # takes the words out of a short list entry
        self.folder = folder
        self.version = version
        self.on = False
        self._copied = {}       # (path, size, mtime) -> name in Subtitles\

    def write(self, event, **data):
        """One operation. Never raises: the log must not get in the way of the work."""
        if not self.on:
            return
        try:
            os.makedirs(self.folder, exist_ok=True)
            now = datetime.datetime.now()
            entry = {"time": now.strftime("%Y-%m-%d %H:%M:%S"), "event": event, "version": self.version}
            entry.update(_plain(data))
            if not self.full:
                self._write_short(entry)
                return
            with open(os.path.join(self.folder, now.strftime("%Y-%m-%d") + ".jsonl"), "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except (OSError, TypeError, ValueError) as exc:
            print(f"Developer log: {exc}", file=sys.stderr)

    def _write_short(self, entry):
        """The newest entries only, within the limits."""
        if self.clean:
            entry = self.clean(entry)
        path = os.path.join(self.folder, SHORT_NAME)
        try:
            with open(path, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
        except (OSError, UnicodeDecodeError):
            lines = []
        lines = (lines + [json.dumps(entry, ensure_ascii=False)])[-SHORT_LINES:]
        while lines and sum(len(line) + 1 for line in lines) > SHORT_BYTES:
            del lines[0]
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("".join(line + "\n" for line in lines))

    def keep_subtitles(self, path):
        """A copy of the SRT in Subtitles\\ (once per file and content). Returns the
        copy's name, for the log entry, or None."""
        if not self.on or not self.full or not path or not os.path.isfile(path) or os.path.getsize(path) > 20_000_000:
            return None     # 20 MB: a subtitle file never is; a film must never be copied
        try:
            # Keyed on the file's size and time too: a file saved again under the same
            # name (Cross-check over an earlier Corrected SRT) is new content to keep.
            st = os.stat(path)
            key = (os.path.normcase(os.path.abspath(path)), st.st_size, st.st_mtime_ns)
            if key in self._copied:
                return self._copied[key]
            with open(path, "rb") as fh:
                digest = hashlib.sha1(fh.read()).hexdigest()[:8]
            stem, ext = os.path.splitext(os.path.basename(path))
            name = f"{stem} [{digest}]{ext}"
            target = os.path.join(self.folder, "Subtitles", name)
            if not os.path.isfile(target):
                os.makedirs(os.path.dirname(target), exist_ok=True)
                shutil.copy2(path, target)
            self._copied[key] = name
            return name
        except OSError as exc:
            print(f"Developer log: {exc}", file=sys.stderr)
            return None

    def keep_speech(self, film, rhythm):
        """The film's speech measurement in Speech\\, if it isn't there yet. Returns its name."""
        if not self.on or not self.full or rhythm is None or not film:
            return None
        try:
            import numpy as np
            name = os.path.splitext(os.path.basename(film))[0] + ".npy"
            target = os.path.join(self.folder, "Speech", name)
            if not os.path.isfile(target):
                os.makedirs(os.path.dirname(target), exist_ok=True)
                np.save(target, np.asarray(rhythm))
            return name
        except (OSError, ImportError, ValueError) as exc:
            print(f"Developer log: {exc}", file=sys.stderr)
            return None


def model_summary(model, describe=None):
    """A Drift Workspace fit, for the log."""
    if model is None:
        return None
    out = {"kind": model.kind, "b": model.b, "intercepts": model.intercepts, "breaks": model.breaks,
           "rate": model.rate, "near_rate": model.near_rate[1] if model.near_rate else None,
           "drift_total": model.drift_total, "rms": model.rms, "worst": model.worst,
           "irregular": model.irregular, "outliers": model.outliers, "follow": model.follow is not None,
           "missing_scenes": [{"first": a, "last": b, "lines": n} for a, b, n in model.cuts]}
    if describe:
        out["heading"], out["details"] = describe
    return out


def points_summary(points):
    return [{"s": p["s"], "f": p["f"], "on": p.get("on", True), "sure": p.get("sure", True),
             "source": p["source"], "lines": p.get("lines"), "edge": bool(p.get("edge"))} for p in points]
