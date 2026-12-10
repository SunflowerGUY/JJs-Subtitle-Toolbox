"""
Makes the "Whisper Pack": Whisper (openai-whisper) and PyTorch in a folder of their own,
for the Subtitle Toolbox to use from beside its EXE (or this script). The EXE is built
without them (2 Nov 2026), so it stays small, and the pack can carry PyTorch's GPU build.

    python make_whisper_pack.py gpu     PyTorch 2.14.1 for CUDA 12.6 (GTX 750 to RTX 40; the "GTX" pack)
    python make_whisper_pack.py rtx     PyTorch 2.14.1 for CUDA 13.0 (RTX 20 to RTX 50, driver 580+)
    python make_whisper_pack.py cpu     PyTorch 2.14.1 for the CPU only (much smaller)

Nothing is hosted or supplied (10 Dec 2026): this script downloads Whisper and PyTorch from
their official sources (PyPI and download.pytorch.org). It must be run with Python 3.14, the
same as the Toolbox's EXE was built with, because the pack holds compiled files for that Python.

Everything goes into "Whisper Pack" beside this script with pip's --target, so the
Python that runs it is left as it was. The new pack is made in "Whisper Pack (new)"
first and only replaces the old one once it's complete.

Why cu126: PyTorch's CUDA 12.8 and newer builds no longer include Pascal cards
(GTX 10-series, sm_61). CUDA 12.6 is the last one that does.
"""

import os
import sys
import time
import shutil
import subprocess

TORCH = "2.14.1"
VARIANTS = {
    #        torch requirement        PyTorch's index
    "gpu": (f"torch=={TORCH}+cu126", "https://download.pytorch.org/whl/cu126"),
    "rtx": (f"torch=={TORCH}+cu130", "https://download.pytorch.org/whl/cu130"),
    "cpu": (f"torch=={TORCH}+cpu",   "https://download.pytorch.org/whl/cpu"),
}
PYTHON_NEEDED = (3, 14)        # the Python the EXE is built with
NUMPY_OF_THE_EXE = "2.5.3"     # used when this Python has no numpy of its own
HERE = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.join(HERE, "Whisper Pack")
NEW = PACK + " (new)"


def folder_size(path):
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total


def main():
    variant = (sys.argv[1] if len(sys.argv) > 1 else "gpu").lower()
    if variant not in VARIANTS:
        sys.exit(f"Choose gpu, rtx or cpu, not '{variant}'.")
    if sys.version_info[:2] != PYTHON_NEEDED:
        sys.exit(f"This needs Python {PYTHON_NEEDED[0]}.{PYTHON_NEEDED[1]} (the Toolbox's EXE uses it), "
                 f"but this is Python {sys.version.split()[0]}.\nInstall Python {PYTHON_NEEDED[0]}.{PYTHON_NEEDED[1]} "
                 "from python.org and run this again with it.")
    torch_req, index = VARIANTS[variant]

    # numpy is pinned to this Python's own, which the Toolbox (and its EXE) already
    # loads at startup: Whisper and numba in the pack then see the numpy they were installed with.
    try:
        import numpy
        numpy_req = f"numpy=={numpy.__version__}"
    except ImportError:
        numpy_req = f"numpy=={NUMPY_OF_THE_EXE}"

    if os.path.isdir(NEW):
        shutil.rmtree(NEW)
    print(f"Making the {variant.upper()} Whisper Pack ({torch_req}, openai-whisper, {numpy_req})")
    print(f"for Python {sys.version.split()[0]}, in: {NEW}\n")
    started = time.time()
    cmd = [sys.executable, "-m", "pip", "install", "--target", NEW, "--no-user",
           "--no-warn-script-location", "--extra-index-url", index,
           torch_req, "openai-whisper", numpy_req]
    if subprocess.run(cmd).returncode != 0:
        sys.exit("\nERROR: pip couldn't make the pack. The old pack (if any) is unchanged.")

    with open(os.path.join(NEW, "PACK INFO.txt"), "w", encoding="utf-8") as f:
        f.write(f"Whisper Pack for the Subtitle Toolbox\n"
                f"Variant: {variant.upper()} ({torch_req})\n"
                f"Python: {sys.version.split()[0]}\n"
                f"Made: {time.strftime('%d %b %Y %H:%M')} with make_whisper_pack.py\n")

    if os.path.isdir(PACK):
        shutil.rmtree(PACK)
    os.rename(NEW, PACK)
    size = folder_size(PACK)
    print(f"\nDone in {time.time() - started:.0f} s. Whisper Pack: {size / 1024 ** 3:.2f} GB ({size:,} bytes)")
    print(f"  {PACK}")
    print("Keep it beside the Toolbox's EXE (or this script). The Toolbox uses it in place of "
          "any Whisper or PyTorch installed in Python.")


if __name__ == "__main__":
    main()
