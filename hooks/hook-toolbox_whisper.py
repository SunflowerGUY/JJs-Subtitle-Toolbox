"""
PyInstaller hook (build.bat passes --additional-hooks-dir hooks).

Whisper and PyTorch aren't in the EXE: they come from the Whisper Pack beside it at run
time (2 Nov 2026). PyInstaller only bundles the parts of Python's standard library the
app itself imports, and PyTorch imports many more (unittest, multiprocessing, sqlite3 ...),
so the whole standard library goes in. It adds a few MB.
"""

import os
import sys
import sysconfig

_SKIP = {"test", "tests", "idlelib", "turtledemo", "ensurepip", "venv", "lib2to3",
         "__phello__", "antigravity", "this", "site-packages", "__pycache__"}


def _stdlib_modules():
    names = {n for n in sys.stdlib_module_names if n not in _SKIP}
    root = sysconfig.get_paths()["stdlib"]
    for folder, dirs, files in os.walk(root):
        rel = os.path.relpath(folder, root)
        parts = [] if rel == "." else rel.split(os.sep)
        if any(p in _SKIP or "-" in p or "." in p for p in parts):
            dirs[:] = []
            continue
        if parts and "__init__.py" not in files:
            dirs[:] = []  # not a package
            continue
        dirs[:] = [d for d in dirs if d not in _SKIP]
        for f in files:
            stem, ext = os.path.splitext(f)
            if ext == ".py" and stem not in _SKIP and not stem.startswith("test_"):
                names.add(".".join(parts + ([] if stem == "__init__" else [stem])) or stem)
    names.discard("")
    return sorted(names)


hiddenimports = _stdlib_modules()
