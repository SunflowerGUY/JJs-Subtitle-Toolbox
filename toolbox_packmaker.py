"""
Makes the Whisper Pack from inside the Toolbox (10 Dec 2026), so nobody has to host or supply it.

The EXE has no Python or pip of its own, so this borrows them, one time, from their official
homes: it downloads Python's "embeddable" package (python.org) and pip (PyPI) into a temporary
folder, and lets pip install Whisper and PyTorch from PyPI and download.pytorch.org into a
folder called "Whisper Pack" beside the Toolbox. The temporary folder is deleted afterwards.
Nothing is installed on the PC itself, and nothing is changed outside the Toolbox's folder.

The same recipe as make_whisper_pack.py (which does it with the user's own Python 3.14).

    python toolbox_packmaker.py cpu          (a test: makes the pack beside this file)
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import zipfile

PYTHON_VERSION = "3.14.8"     # the Python the EXE is built with: the pack's compiled files must match
EMBED_URL = f"https://www.python.org/ftp/python/{PYTHON_VERSION}/python-{PYTHON_VERSION}-embed-amd64.zip"
PIP_JSON = "https://pypi.org/pypi/pip/json"
TORCH = "2.14.1"
NUMPY_OF_THE_EXE = "2.5.3"
WHISPER = "openai-whisper"
PACK_NAME = "Whisper Pack"
VARIANTS = {   # key: (what pip is asked for, PyTorch's index, download in GB, free space wanted in GB)
    "GTX": (f"torch=={TORCH}+cu126", "https://download.pytorch.org/whl/cu126", 2.6, 12),
    "RTX": (f"torch=={TORCH}+cu130", "https://download.pytorch.org/whl/cu130", 2.5, 12),
    "CPU": (f"torch=={TORCH}+cpu", "https://download.pytorch.org/whl/cpu", 0.2, 3),
}
USER_AGENT = "JJ-Subtitle-Toolbox pack maker"


class Cancelled(Exception):
    pass


class PackError(Exception):
    pass


def pack_parent():
    """The folder the pack goes in: beside the EXE (or this script)."""
    return os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))


def free_gb(folder):
    return shutil.disk_usage(folder).free / 1024 ** 3


def _download(url, dest, log, cancel, sha256=None, label=""):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    digest = hashlib.sha256()
    with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as out:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        last = 0.0
        while True:
            if cancel.is_set():
                raise Cancelled()
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            out.write(chunk)
            digest.update(chunk)
            done += len(chunk)
            if time.time() - last > 1.0 and total:
                log(f"{label}{done / 1e6:.0f} of {total / 1e6:.0f} MB", replace=True)
                last = time.time()
    if total and done != total:
        raise PackError(f"The download of {label.strip() or url} stopped early ({done} of {total} bytes).")
    if sha256 and digest.hexdigest() != sha256:
        raise PackError(f"{label.strip() or url}: the file's checksum is wrong, so it was not used.")


def _folder_mb(folder):
    total = 0
    for root, _dirs, files in os.walk(folder):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total / 1e6


_SIZE = re.compile(r"^Downloading (\S+?) \(([\d.]+) (kB|MB|GB)\)$")


def _pip_line(line, log, state):
    """pip's lines are many and small. Only the steps worth reading go to the log; the rest only
    pass across the status line (log(text, replace=True))."""
    m = _SIZE.match(line)
    if m:
        name = urllib.parse.unquote(m.group(1)).split("-")[0].replace("_", "-")
        mb = float(m.group(2)) * {"kB": 0.001, "MB": 1, "GB": 1000}[m.group(3)]
        if mb >= 20:
            state["big"] = True
            log(f"Downloading {name} ({mb:,.0f} MB)")
        else:
            log(f"Downloading {name}...", replace=True)
    elif line.startswith("Collecting"):
        log("Looking up " + line.split()[1] + "...", replace=True)
    elif line.startswith("Installing collected packages:"):
        state["big"] = False
        log(f"Installing {line.count(',') + 1} packages (a few minutes more)...")
    elif line.startswith("Successfully installed"):
        log(f"Installed {len(line.split()) - 2} packages.")
    elif line.startswith("Building wheel for"):
        log("Building " + line.split()[3] + "...", replace=True)
    elif line.startswith("ERROR"):
        log(line)


def _run_pip(python, args, log, cancel, env, watch_dir=None, total_gb=0, progress=None):
    """Runs pip and passes its news on. watch_dir: where pip keeps what it downloads (its temp folder),
    measured now and then so the big download shows how far it has got. Returns when pip ends; stops it
    on cancel."""
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.Popen([python, "-m", "pip"] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", creationflags=flags, env=env)
    watcher_done = threading.Event()
    state = {"big": False}

    def watch():
        while not watcher_done.wait(1.0):
            if cancel.is_set():
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True,
                               creationflags=flags)
                return
            if watch_dir and state["big"]:
                mb = _folder_mb(watch_dir)
                if mb > 20:
                    log(f"Downloaded {mb:,.0f} MB of about {total_gb * 1000:,.0f} MB", replace=True)
                    if progress and total_gb:
                        progress(min(0.99, mb / (total_gb * 1000)))

    threading.Thread(target=watch, daemon=True).start()
    tail = []
    try:
        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            tail = (tail + [line])[-12:]
            _pip_line(line, log, state)
            if progress and line.startswith("Installing collected packages:"):
                progress(1.0)        # the downloads are over, whatever the estimate said
        proc.wait()
    finally:
        watcher_done.set()
    if cancel.is_set():
        raise Cancelled()
    if proc.returncode != 0:
        raise PackError("pip could not make the pack:\n" + "\n".join(tail[-6:]))


def build_pack(variant, log, cancel, parent=None, numpy_version=None, progress=None):
    """Makes the Whisper Pack for variant "GTX", "RTX" or "CPU". log(text, replace=False) is told what
    is happening; cancel is a threading.Event. Raises Cancelled or PackError. Returns the pack's path."""
    if variant not in VARIANTS:
        raise PackError(f"Unknown pack '{variant}'.")
    torch_req, index, _gb, need = VARIANTS[variant]
    parent = parent or pack_parent()
    pack = os.path.join(parent, PACK_NAME)
    new = pack + " (new)"
    if free_gb(parent) < need:
        raise PackError(f"There is {free_gb(parent):.0f} GB free where the Toolbox is, and the {variant} pack "
                        f"needs about {need} GB while it is made. Free some space and try again.")
    prog = progress or (lambda fraction: None)       # 0 to 1: how far the whole job has got
    prog(0.0)
    work = tempfile.mkdtemp(prefix="whisper_pack_")
    started = time.time()
    try:
        # 1. Python, from python.org
        log(f"Step 1 of 3: getting Python {PYTHON_VERSION} (embeddable) from python.org, to run pip with.")
        zpath = os.path.join(work, "python.zip")
        _download(EMBED_URL, zpath, log, cancel, label="Python: ")
        prog(0.01)
        pydir = os.path.join(work, "python")
        with zipfile.ZipFile(zpath) as z:
            z.extractall(pydir)
        python = os.path.join(pydir, "python.exe")
        # 2. pip, from PyPI (checked against the checksum PyPI publishes)
        log("Step 2 of 3: getting pip from PyPI.")
        req = urllib.request.Request(PIP_JSON, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as resp:
            info = json.load(resp)
        wheel = next(u for u in info["urls"] if u["packagetype"] == "bdist_wheel")
        wpath = os.path.join(work, wheel["filename"])
        _download(wheel["url"], wpath, log, cancel, sha256=wheel["digests"]["sha256"], label="pip: ")
        prog(0.02)
        # the embeddable Python only looks where its ._pth file says: add pip's wheel to it
        pth = [f for f in os.listdir(pydir) if f.endswith("._pth")][0]
        with open(os.path.join(pydir, pth), "a", encoding="utf-8") as f:
            f.write("\n" + wpath + "\n")
        # Whisper is published as source only, so pip has to build it. The embeddable Python ignores
        # the usual ways of finding pip's build tools, so they are installed beside it and listed
        # in its ._pth file too (setuptools, from PyPI).
        env = dict(os.environ, PIP_DISABLE_PIP_VERSION_CHECK="1", PYTHONIOENCODING="utf-8")
        for name in ("PYTHONPATH", "PYTHONHOME"):
            env.pop(name, None)
        tools = os.path.join(work, "buildtools")
        _run_pip(python, ["install", "--target", tools, "--no-user", "--no-cache-dir", "--progress-bar", "off",
                          "setuptools", "wheel"], log, cancel, env)
        with open(os.path.join(pydir, pth), "a", encoding="utf-8") as f:
            f.write(tools + "\n")
        prog(0.04)
        # 3. Whisper and PyTorch, by pip
        log(f"Step 3 of 3: downloading Whisper and PyTorch (about {VARIANTS[variant][2]} GB for the {variant} pack). "
            "This takes several minutes: the status line under the bar shows how far it is.")
        if numpy_version is None:
            try:
                import numpy
                numpy_version = numpy.__version__
            except ImportError:
                numpy_version = NUMPY_OF_THE_EXE
        if os.path.isdir(new):
            shutil.rmtree(new, ignore_errors=True)
        pip_tmp = os.path.join(work, "pip_tmp")
        os.makedirs(pip_tmp)
        env["TEMP"] = env["TMP"] = pip_tmp
        _run_pip(python, ["install", "--target", new, "--no-build-isolation", "--no-user", "--no-cache-dir", "--no-warn-script-location",
                          "--progress-bar", "off", "--extra-index-url", index,
                          torch_req, WHISPER, f"numpy=={numpy_version}"], log, cancel, env,
                 watch_dir=pip_tmp, total_gb=VARIANTS[variant][2],
                 progress=lambda f: prog(0.04 + 0.90 * f))       # the download is most of the time
        prog(0.97)
        if not (os.path.isdir(os.path.join(new, "whisper")) and os.path.isdir(os.path.join(new, "torch"))):
            raise PackError("pip finished, but the pack has no whisper or torch folder in it.")
        with open(os.path.join(new, "PACK INFO.txt"), "w", encoding="utf-8") as f:
            f.write(f"Whisper Pack for the Subtitle Toolbox\nVariant: {variant} ({torch_req})\n"
                    f"Python: {PYTHON_VERSION} (embeddable)\n"
                    f"Made: {time.strftime('%d %b %Y %H:%M')} by the Toolbox itself (toolbox_packmaker.py)\n")
        if os.path.isdir(pack):
            shutil.rmtree(pack)
        os.rename(new, pack)
        prog(1.0)
        log(f"The {variant} Whisper Pack is ready ({time.time() - started:.0f} s): {pack}")
        return pack
    except BaseException:
        shutil.rmtree(new, ignore_errors=True)       # never leave a half-made pack lying about
        raise
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    which = (sys.argv[1] if len(sys.argv) > 1 else "cpu").upper()
    event = threading.Event()

    def say(text, replace=False):
        print(("\r" if replace else "") + text, end="" if replace else "\n", flush=True)

    try:
        build_pack(which, say, event)
    except (PackError, Cancelled) as e:
        sys.exit(f"\n{e or 'Cancelled'}")
