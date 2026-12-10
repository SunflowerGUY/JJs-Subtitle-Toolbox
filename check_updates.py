"""
Which of the app's Python packages have newer versions (Adrian, 31 Oct 2026).

Run by build.bat at the end of each build: it only shows them and installs nothing,
so a build never changes because a package changed underneath it. To update one:
    python -m pip install --upgrade <name>
then test the app with the script before building again.

    python check_updates.py customtkinter Pillow ...
"""

import json
import re
import subprocess
import sys


def key(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def main(names):
    wanted = {key(n): n for n in names}
    print()
    print(" Package updates (nothing is installed: this is only a list)")
    print(" ---------------------------------------------------------")
    try:
        done = subprocess.run([sys.executable, "-m", "pip", "list", "--outdated", "--format=json",
                               "--disable-pip-version-check"], capture_output=True, text=True, timeout=180)
        outdated = json.loads(done.stdout or "[]")
    except (OSError, subprocess.SubprocessError, ValueError):
        print("   Couldn't check (no internet?). The build itself is fine.")
        return
    found = [p for p in outdated if key(p["name"]) in wanted]
    if not found:
        print("   All up to date: " + ", ".join(names))
    for p in sorted(found, key=lambda p: p["name"].lower()):
        have, new = p["version"], p["latest_version"]
        big = have.split(".")[0] != new.split(".")[0]
        print(f"   {p['name']:16} {have:>12}  ->  {new:<12}" + ("  big change: read what's new first" if big else ""))
    if found:
        print()
        print("   To update one:  python -m pip install --upgrade <name>")
        print("   Then test with the script before building again.")
    tk = ""
    try:
        import tkinter
        tk = f", Tk {tkinter.TkVersion}"
    except ImportError:
        pass
    print(f"   Python {sys.version.split()[0]}{tk}: Tkinter updates come with a new Python from python.org.")
    print()


if __name__ == "__main__":
    main(sys.argv[1:])
