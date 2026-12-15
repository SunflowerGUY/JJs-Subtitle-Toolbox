"""
Whisper transcription to SRT, for the Subtitle Toolbox's Whisper Workspace.

Borrowed from JJ's Transcriber (transcriber_gui.py):
the same Whisper (openai-whisper), the same models (kept in ~/.cache/whisper, so
both apps share them), the same surround and clean-up handling, the same
"Names & words" hints, and the same way of cutting Whisper's speech into
screen-sized subtitle lines. Output is limited to SRT files.

No windows here: the Toolbox calls transcribe() from a thread of its own.
"""

import os
import re
import sys
import json
import types
import inspect
import importlib.util
import subprocess

import toolbox_sound as ts


# ---------------------------------------------------------------- the Whisper Pack

# Whisper and PyTorch can live in a "Whisper Pack" folder (made by make_whisper_pack.py)
# beside the EXE or this script, rather than inside the EXE (2 Nov 2026): the EXE stays
# small, and the pack can carry PyTorch's GPU build. The folder one or two levels up is
# tried too, so dist\<name>\<name>.exe finds the project's own pack.
PACK_NAME = "Whisper Pack"
_dll_dirs = []  # kept, or Windows forgets the folders again


def _find_pack():
    here = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
    for folder in (here, os.path.dirname(here), os.path.dirname(os.path.dirname(here))):
        pack = os.path.join(folder, PACK_NAME)
        if os.path.isdir(os.path.join(pack, "whisper")) and os.path.isdir(os.path.join(pack, "torch")):
            return pack
    return None


def _use_pack():
    """Put the pack on sys.path before anything imports torch or whisper. From the script
    it goes before Python's own site-packages, so it wins over a PyTorch installed there;
    in the EXE it goes last, so the EXE's own packages (numpy and the like) still come first."""
    pack = _find_pack()
    if not pack or pack in sys.path:
        return pack
    if getattr(sys, "frozen", False):
        sys.path.append(pack)
    else:
        site = [i for i, p in enumerate(sys.path) if "site-packages" in p.lower()]
        sys.path.insert(site[0] if site else len(sys.path), pack)
    # PyTorch's own DLLs, and CUDA's (in torch\lib, or nvidia\*\bin in some builds).
    if hasattr(os, "add_dll_directory"):
        nvidia = os.path.join(pack, "nvidia")
        folders = [os.path.join(pack, "torch", "lib")]
        if os.path.isdir(nvidia):
            folders += [os.path.join(nvidia, d, "bin") for d in os.listdir(nvidia)]
        for folder in folders:
            if os.path.isdir(folder):
                _dll_dirs.append(os.add_dll_directory(folder))
    return pack


pack_folder = _use_pack()  # the pack in use, or None

SAMPLE_RATE = 16000  # what Whisper expects

# No 'large' (Adrian, 9 Nov 2026): Big City took 4 h 44 min on the GTX 1070, about 20 times
# medium's time. It wants about 10 GB of graphics memory and the card has 8. A saved 'large'
# falls back to the default.
MODELS = ["tiny", "base", "small", "medium", "turbo"]

# From OpenAI's Whisper documentation. Speed is relative to "medium".
MODEL_INFO = {
    #          file on disk          download   speed   accuracy
    "tiny":   ("tiny.pt",            "76 MB",   "~5×",  "Basic"),
    "base":   ("base.pt",            "145 MB",  "~3.5×", "Fair"),
    "small":  ("small.pt",           "484 MB",  "~2×",  "Good"),
    "medium": ("medium.pt",          "1.5 GB",  "1×",   "Very good"),
    "turbo":  ("large-v3-turbo.pt",  "1.6 GB",  "~4×",  "Best"),
}

# What each model is for: the bigger ones hear better through noise, music,
# accents and mumbling, and invent fewer words in silent stretches.
MODEL_USE = {
    "tiny":   "A quick test only: it misses quiet, fast or overlapping speech.",
    "base":   "Clear speech with almost no background sound.",
    "small":  "A good everyday choice: clear film dialogue with some music.",
    "medium": "Copes better with noise, music under talking, accents and mumbling.",
    "turbo":  "The most resilient: heavy noise, strong accents, crowds. A little weaker on some languages.",
}

# How to turn surround sound into the single mono track Whisper needs. In 5.1/7.1
# mixes the dialogue lives almost entirely in the centre channel, while the other
# channels carry music and effects that make speech harder to recognise.
CHANNEL_MODES = {
    "Dialogue focus": "dialogue",       # mostly centre, a little front L/R
    "Centre channel only": "centre",
    "Mix all channels": "all",          # Whisper's normal behaviour
}

# Optional ffmpeg filters that tidy up poor recordings before Whisper hears them:
#   highpass/lowpass - cut rumble & hum below speech, and hiss above it
#   afftdn           - reduce steady background noise (fans, traffic, air-con); tn=1 tracks it
#   dynaudnorm       - even out the volume so quiet speakers aren't lost
CLEANUP_FILTERS = {
    "Off": None,
    "Light": "highpass=f=80,afftdn=nr=12:nf=-35:tn=1,dynaudnorm=f=250:g=11",
    "Strong": "highpass=f=100,lowpass=f=7000,afftdn=nr=24:nf=-28:tn=1,dynaudnorm=f=150:g=15",
}

AUTO_DETECT = "Auto-detect"
# Languages Whisper can recognise (name shown in the app -> Whisper's code).
LANGUAGES = {
    "Afrikaans": "af", "Albanian": "sq", "Amharic": "am", "Arabic": "ar", "Armenian": "hy",
    "Assamese": "as", "Azerbaijani": "az", "Bashkir": "ba", "Basque": "eu", "Belarusian": "be",
    "Bengali": "bn", "Bosnian": "bs", "Breton": "br", "Bulgarian": "bg", "Cantonese": "yue",
    "Catalan": "ca", "Chinese": "zh", "Croatian": "hr", "Czech": "cs", "Danish": "da",
    "Dutch": "nl", "English": "en", "Estonian": "et", "Faroese": "fo", "Finnish": "fi",
    "French": "fr", "Galician": "gl", "Georgian": "ka", "German": "de", "Greek": "el",
    "Gujarati": "gu", "Haitian Creole": "ht", "Hausa": "ha", "Hawaiian": "haw", "Hebrew": "he",
    "Hindi": "hi", "Hungarian": "hu", "Icelandic": "is", "Indonesian": "id", "Italian": "it",
    "Japanese": "ja", "Javanese": "jw", "Kannada": "kn", "Kazakh": "kk", "Khmer": "km",
    "Korean": "ko", "Lao": "lo", "Latin": "la", "Latvian": "lv", "Lingala": "ln",
    "Lithuanian": "lt", "Luxembourgish": "lb", "Macedonian": "mk", "Malagasy": "mg", "Malay": "ms",
    "Malayalam": "ml", "Maltese": "mt", "Maori": "mi", "Marathi": "mr", "Mongolian": "mn",
    "Myanmar": "my", "Nepali": "ne", "Norwegian": "no", "Nynorsk": "nn", "Occitan": "oc",
    "Pashto": "ps", "Persian": "fa", "Polish": "pl", "Portuguese": "pt", "Punjabi": "pa",
    "Romanian": "ro", "Russian": "ru", "Sanskrit": "sa", "Serbian": "sr", "Shona": "sn",
    "Sindhi": "sd", "Sinhala": "si", "Slovak": "sk", "Slovenian": "sl", "Somali": "so",
    "Spanish": "es", "Sundanese": "su", "Swahili": "sw", "Swedish": "sv", "Tagalog": "tl",
    "Tajik": "tg", "Tamil": "ta", "Tatar": "tt", "Telugu": "te", "Thai": "th", "Tibetan": "bo",
    "Turkish": "tr", "Turkmen": "tk", "Ukrainian": "uk", "Urdu": "ur", "Uzbek": "uz",
    "Vietnamese": "vi", "Welsh": "cy", "Yiddish": "yi", "Yoruba": "yo",
}
LANGUAGE_NAMES = {code: name for name, code in LANGUAGES.items()}
# Written without spaces between words: lines are split anywhere, and shorter.
SPACELESS_LANGUAGES = {"zh", "yue", "ja", "th", "lo", "my", "bo"}

SUB_LINE_CHARS = 42             # standard subtitle line length; up to 2 lines per cue
SUB_LINE_CHARS_SPACELESS = 16   # usual line length for Chinese/Japanese subtitles
SUB_MAX_SECONDS = 6
_CLAUSE_END = (",", ".", "?", "!", ";", ":", "…")


class Aborted(Exception):
    """Raised inside Whisper when Abort is pressed, to stop it at its next step."""


# ---------------------------------------------------------------- models

def whisper_installed():
    return importlib.util.find_spec("whisper") is not None


def models_folder():
    """Where Whisper keeps downloaded models (its default location, shared with JJ's Transcriber)."""
    cache = os.getenv("XDG_CACHE_HOME", os.path.join(os.path.expanduser("~"), ".cache"))
    return os.path.join(cache, "whisper")


def model_file(name):
    return os.path.join(models_folder(), MODEL_INFO[name][0])


def model_downloaded(name):
    """True if the model is on disk, and not a download that was cut short (JJ's
    Transcriber leaves a ".downloading" marker beside one)."""
    path = model_file(name)
    return os.path.isfile(path) and not os.path.isfile(path + ".downloading")


# ---------------------------------------------------------------- Names & words

def hint_words(text):
    """'JJ's, Seiri; Cádiz' -> ["JJ's", "Seiri", "Cádiz"]: split on commas, semicolons or
    new lines, dropping blanks and repeats. Entries written 'spoken = translated' give
    just their spoken side (as in JJ's Transcriber)."""
    words = []
    for word in re.split(r"[,;\n]+", text):
        word = " ".join(word.partition("=")[0].split())
        if word and word.lower() not in (w.lower() for w in words):
            words.append(word)
    return words


def whisper_prompt(words):
    """Names and special words as a Whisper prompt. Whisper reads the prompt as text that
    came just before the audio, and tends to copy the spellings it sees there."""
    return ", ".join(words) + "." if words else None


# ---------------------------------------------------------------- the sound

def _ffmpeg_layouts(ffmpeg, run_kwargs):
    """ffmpeg's standard layout names (e.g. '5.1(side)') -> their channel order."""
    out = subprocess.run([ffmpeg, "-hide_banner", "-layouts"], capture_output=True, text=True,
                         stdin=subprocess.DEVNULL, **run_kwargs).stdout
    table, in_standard = {}, False
    for line in out.splitlines():
        if line.startswith("Standard channel layouts"):
            in_standard = True
        elif in_standard:
            parts = line.split()
            if len(parts) == 2 and parts[0] != "NAME":
                table[parts[0]] = parts[1].split("+")
    return table


def probe_channels(ffmpeg, ffprobe, path, track, run_kwargs):
    """(channel count, list of channel names or None) for audio track `track`."""
    proc = subprocess.run([ffprobe, "-v", "error", "-select_streams", f"a:{track}",
                           "-show_entries", "stream=channels,channel_layout", "-of", "json", path],
                          capture_output=True, text=True, stdin=subprocess.DEVNULL, **run_kwargs)
    streams = json.loads(proc.stdout or "{}").get("streams", [])
    if not streams:
        return 0, None
    count = int(streams[0].get("channels", 0))
    layout = streams[0].get("channel_layout", "")
    layouts = _ffmpeg_layouts(ffmpeg, run_kwargs)
    names = layouts.get(layout)
    if names is None and "+" in layout:  # custom layout, e.g. "6 channels (FL+FR+FC+...)"
        names = re.findall(r"[A-Z][A-Z0-9]*", layout.split("(")[-1])
    if names is None:  # layout not tagged: assume the usual order for 6 and 8 channels
        names = layouts.get({6: "5.1", 8: "7.1"}.get(count, ""))
    if names is not None and len(names) != count:
        names = None
    return count, names


def build_downmix(mode, names):
    """An ffmpeg 'pan' filter for the chosen mode, or None for a plain downmix."""
    if mode == "all" or not names or len(names) < 3 or "FC" not in names:
        return None
    idx = {name: f"c{i}" for i, name in enumerate(names)}
    if mode == "centre":
        return f"pan=mono|c0={idx['FC']}"
    fronts = [idx[n] for n in ("FL", "FR") if n in idx]
    return f"pan=mono|c0=0.6*{idx['FC']}" + "".join(f"+{0.4 / len(fronts):.2f}*{c}" for c in fronts)


def load_audio(ffmpeg, ffprobe, path, track, mode, cleanup, run_kwargs, on_proc=None):
    """Decode a film's sound to 16 kHz mono float32, handling surround sound.
    Returns (audio array, short description of what was done)."""
    import numpy as np  # comes with Whisper

    count, names = probe_channels(ffmpeg, ffprobe, path, track, run_kwargs)
    if count == 0:
        raise RuntimeError("The film has no sound track to transcribe.")
    pan = build_downmix(mode, names)
    cmd = [ffmpeg, "-nostdin", "-hide_banner", "-v", "error", "-threads", "0", "-i", path,
           "-map", f"0:a:{track}", "-vn", "-sn", "-dn"]
    # silence where sound is missing first, then surround, then clean-up
    filters = [f for f in (ts.KEEP_TIME, pan, CLEANUP_FILTERS[cleanup]) if f]
    cmd += ["-af", ",".join(filters)]
    cmd += ["-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "s16le", "-acodec", "pcm_s16le", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                            **run_kwargs)
    if on_proc:
        on_proc(proc)
    out, err = proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError("Couldn't read the film's sound: " + err.decode(errors="replace")[-400:])
    audio = np.frombuffer(out, np.int16).astype(np.float32) / 32768.0

    if count <= 2:
        desc = "mono" if count == 1 else "stereo"
    elif pan:
        desc = f"{count}-channel surround, " + ("centre only" if mode == "centre" else "dialogue focus")
    elif mode == "all":
        desc = f"{count}-channel surround, all channels mixed"
    else:
        desc = f"{count}-channel audio, no centre channel found so all channels mixed"
    if CLEANUP_FILTERS[cleanup]:
        desc += f", {cleanup.lower()} clean-up"
    return audio, desc


# ---------------------------------------------------------------- SRT

def subtitle_cues(segments):
    """Split Whisper segments into screen-sized cues using its word timings.
    Yields (start, end, text). Falls back to whole segments if word timings are missing."""
    max_chars = 2 * SUB_LINE_CHARS
    for seg in segments:
        if not seg["text"].strip():
            continue
        words = seg.get("words") or []
        if not words:
            yield seg["start"], seg["end"], seg["text"].strip()
            continue
        cue = []
        for w in words:
            if cue:
                longer = "".join(x["word"] for x in cue + [w]).strip()
                if len(longer) > max_chars or w["end"] - cue[0]["start"] > SUB_MAX_SECONDS:
                    yield cue[0]["start"], cue[-1]["end"], "".join(x["word"] for x in cue).strip()
                    cue = []
            cue.append(w)
            text = "".join(x["word"] for x in cue).strip()
            if len(text) >= SUB_LINE_CHARS and text.endswith(_CLAUSE_END):  # natural break
                yield cue[0]["start"], cue[-1]["end"], text
                cue = []
        if cue:
            yield cue[0]["start"], cue[-1]["end"], "".join(x["word"] for x in cue).strip()


def two_lines(text, line_chars=SUB_LINE_CHARS, spaceless=False):
    """Split a cue into two balanced lines if it's too long for one."""
    if len(text) <= line_chars:
        return text
    if spaceless:  # e.g. Chinese/Japanese: any character boundary will do
        mid = len(text) // 2
        return text[:mid] + "\n" + text[mid:]
    spaces = [i for i, c in enumerate(text) if c == " "]
    if not spaces:
        return text
    mid = min(spaces, key=lambda i: abs(i - len(text) / 2))
    return text[:mid] + "\n" + text[mid + 1:]


def _stamp(seconds):
    ms = max(0, int(round(seconds * 1000)))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def srt_text(segments, spaceless=False):
    """SRT file contents from Whisper's segments. (count of lines, text)"""
    line_chars = SUB_LINE_CHARS_SPACELESS if spaceless else SUB_LINE_CHARS
    out = []
    for i, (start, end, text) in enumerate(subtitle_cues(segments), 1):
        out.append(f"{i}\n{_stamp(start)} --> {_stamp(end)}\n{two_lines(text, line_chars, spaceless)}\n")
    return len(out), "\n".join(out)


# The model's name in a file name (Adrian, 7 Nov 2026: "Trans(med) Trans(base) etc").
MODEL_TAGS = {"medium": "med"}


def trans_name(film_path, model=None):
    """Where the SRT goes: beside the film, named as Adrian names them, with the model
    that heard it (Adrian, 7 Nov 2026: small and medium runs of one film side by side),
    "Spotswood (1991) [m3].mp4" -> "Spotswood (1991) Trans(med) [m3].srt"
    (" Trans(<model>)" goes before any [tags] at the end of the name). The Cross-check's
    result follows it: "... Corrected(med) [m3].srt"."""
    word = f"Trans({MODEL_TAGS.get(model, model)})" if model else "Trans"
    return tagged_name(film_path, word, ".srt")


def tagged_name(film_path, word, ext):
    """Beside the film, with `word` before any [tags] at the end of the name
    and the extension `ext`."""
    folder, name = os.path.split(film_path)
    stem = os.path.splitext(name)[0]
    m = re.match(r"^(.*?)((?:\s*\[[^\]]*\])*)$", stem)
    title, tags = (m.group(1), m.group(2)) if m and m.group(1).strip() else (stem, "")
    return os.path.join(folder, f"{title.rstrip()} {word}{tags}{ext}")


# ---------------------------------------------------------------- transcribing

class _Progress:
    """Stands in for tqdm inside Whisper, so its progress (model downloads, and how
    far through the sound it has got) reaches the window, and Abort can stop it."""

    def __init__(self, report, should_stop, kind):
        self._report, self._should_stop, self._kind = report, should_stop, kind

    def __call__(self, *args, total=None, **kwargs):
        self.total, self.n = total or 0, 0
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def update(self, n=1):
        self.n += n
        if self._should_stop():
            raise Aborted()
        if self.total:
            self._report(self._kind, min(1.0, self.n / self.total))


# How much of the CPU Whisper may use (Adrian, 2 Nov 2026: a film's transcription kept
# every core busy). A share of PyTorch's own choice, one thread for each physical core.
CPU_SHARES = {"All cores": 1.0, "Three quarters": 0.75, "Half": 0.5, "A quarter": 0.25}
_all_threads = None


def use_cores(share):
    """Let Whisper (PyTorch) use this share of the cores: (cores used, cores in all).
    It holds for the thread that calls it, which is the one that transcribes."""
    import torch
    global _all_threads
    if _all_threads is None:
        _all_threads = torch.get_num_threads()   # PyTorch's own choice, before it's changed
    count = max(1, round(_all_threads * share))
    torch.set_num_threads(count)
    return count, _all_threads


def _fast_fp16(device):
    """True for GPUs with fast half precision (compute capability 7.0 and up)."""
    import torch
    return torch.cuda.get_device_capability(device)[0] >= 7


def _gpu_name(device):
    import torch
    return torch.cuda.get_device_name(device)


# ---------------------------------------------------------------- which processor (29 Nov 2026)
# For handing the Toolbox to other people: their graphics card may not suit the Whisper Pack
# they were given. Whisper then runs on the processor, and says why and what to get.
_card_failed = ""       # set when the card failed during a run: the processor from then on
_no_window = {"creationflags": 0x08000000} if sys.platform == "win32" else {}


def _nvidia_card():
    """(name, compute capability as a number or None) of the NVIDIA card, or None."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,compute_cap", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=15, **_no_window)
        if out.returncode == 0 and out.stdout.strip():
            name, _, cap = out.stdout.strip().splitlines()[0].rpartition(",")
            if name:
                try:
                    return name.strip(), float(cap)
                except ValueError:
                    return name.strip(), None
        out = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],  # an old driver
                             capture_output=True, text=True, timeout=15, **_no_window)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip().splitlines()[0], None
    except (OSError, subprocess.SubprocessError):
        pass
    return None


# ---------------------------------------------------------------- which pack to get (10 Dec 2026)
# With no Whisper Pack beside the Toolbox, say which one suits this PC's graphics card.
# Only needs nvidia-smi (no PyTorch). Sizes are those of the zips made by INSTALLER.
# Nothing is hosted: the user makes the pack with make_whisper_pack.bat, which downloads it from
# PyPI and pytorch.org (10 Dec 2026). The download sizes are what pip fetches.
PACKS = {"GTX": ("1", "a download of about 2.6 GB"),
         "RTX": ("2", "a download of 2 to 3 GB"),
         "CPU": ("3", "a download of a few hundred MB")}


def recommend_pack(card="detect"):
    """(pack key "GTX", "RTX" or "CPU", short reason). card: (name, compute capability or None)
    as _nvidia_card gives it, None for no NVIDIA card, or "detect" to look."""
    if card == "detect":
        card = _nvidia_card()
    if not card:
        return "CPU", "No NVIDIA graphics card was found, so Whisper will run on the processor."
    name, cap = card
    short = name.replace("NVIDIA ", "").replace("GeForce ", "")
    if cap is not None and cap < 5:
        return "CPU", f"Your {short} is too old for Whisper to use, so it will run on the processor."
    if cap is None:  # an old driver won't say: go by the name
        rtx50 = re.search(r"\bRTX\s*(PRO\s*)?[5-9]\d{3}\b", name) is not None
        pack = "RTX" if rtx50 else "GTX"
    else:
        pack = "RTX" if cap >= 10 else "GTX"
    return pack, f"This PC has an NVIDIA {short}: the {pack} pack suits it."


def pack_advice(button=False):
    """What to say when there is no Whisper Pack: which one suits this PC and how to get it. With
    button=True (the Windows app, 0.18) the Toolbox gets it itself; otherwise the user runs
    make_whisper_pack.bat, which makes the same pack with their own Python."""
    if sys.platform != "win32":      # the Whisper Pack is a Windows folder: elsewhere Whisper comes from pip
        return ("Install it with pip, in the Python that runs the Toolbox:\n"
                "pip install openai-whisper\n"
                "(PyTorch comes with it; pytorch.org has the build for your graphics card.) Then restart the Toolbox.")
    pack, why = recommend_pack()
    choice, size = PACKS[pack]
    if button:
        return (f"{why}\nPress Get Whisper... in the Whisper & Cross-check tab: the Toolbox downloads Whisper and "
                f"PyTorch from their official sites ({size}) and makes the {pack} pack beside itself. "
                "Then restart the Toolbox.")
    return (f"{why}\nMake the {pack} pack: run make_whisper_pack.bat (in the Toolbox's folder) and "
            f"choose {choice}. It needs Python 3.14 from python.org. It downloads Whisper and PyTorch "
            f"from their official sources ({size}) and makes a folder called exactly \"{PACK_NAME}\" "
            "beside the Toolbox. Use one pack only. Then restart the Toolbox.")


def _gpu_works():
    """A small sum on the card: a card the pack has no code for fails here, not mid-film."""
    import torch
    if not torch.cuda.is_available():
        return False
    try:
        x = torch.ones((16, 16), device="cuda")
        return float((x @ x).sum()) == 4096.0
    except Exception:
        return False


def _gpu_advice(card, build):
    """Why an NVIDIA card isn't being used, and what to do. build: PyTorch's CUDA version,
    None for a processor-only pack."""
    name, cap = card
    # compute capability: 5.0-6.1 GTX 750 to 10 series, 7.5-9.0 GTX 16 and RTX 20-40, 10+ RTX 50
    wanted = None if cap is None else "" if cap < 5 else "GTX" if cap < 10 else "RTX"
    if wanted == "":
        return f"Your {name} is too old for Whisper to use, so it runs on the processor (much slower)."
    get = (f"Get the {wanted} Whisper Pack." if wanted else
           "Get the GTX Whisper Pack for GTX and RTX 20 to 40 cards, or the RTX pack for RTX 50 cards.")
    if build is None:
        return (f"This PC has an NVIDIA card ({name.replace('NVIDIA ', '')}), but the Whisper Pack in use is "
                f"for the processor only. {get} It would be much faster.")
    have = "RTX" if build.startswith("13") else "GTX"
    if have == wanted:
        get = "Updating the NVIDIA graphics driver should put that right."
    elif have == "RTX" and wanted is None:
        get = "Get the GTX Whisper Pack, or update the NVIDIA graphics driver."
    return (f"Your {name} can't be used with the {have} Whisper Pack in use, so Whisper is running on "
            f"the processor (much slower). {get}")


def pick_device():
    """("cuda" or "cpu", advice). advice is "" unless a better setup is possible."""
    import torch
    if _card_failed:
        return "cpu", _card_failed
    build = torch.version.cuda
    if build and _gpu_works():
        return "cuda", ""
    card = _nvidia_card()
    return "cpu", _gpu_advice(card, build) if card else ""


class low_priority:
    """While Whisper listens, the app runs at below-normal priority (Windows), so the
    rest of the PC comes first: no slower when the PC is otherwise idle. The priority
    it had is put back after. Does nothing elsewhere."""

    _BELOW_NORMAL = 0x4000

    def __init__(self, on=True):
        self._on = on and sys.platform == "win32"
        self._was = None

    @staticmethod
    def _kernel():
        """kernel32 with the handle typed, or 64-bit Windows refuses it (0, no error shown)."""
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        kernel.GetPriorityClass.argtypes = [wintypes.HANDLE]
        kernel.GetPriorityClass.restype = wintypes.DWORD
        kernel.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel.SetPriorityClass.restype = wintypes.BOOL
        return kernel

    def __enter__(self):
        if self._on:
            kernel = self._kernel()
            me = kernel.GetCurrentProcess()
            self._was = kernel.GetPriorityClass(me)
            if not self._was or not kernel.SetPriorityClass(me, self._BELOW_NORMAL):
                self._was = None
        return self

    def __exit__(self, *_exc):
        if self._was:
            kernel = self._kernel()
            kernel.SetPriorityClass(kernel.GetCurrentProcess(), self._was)
        return False


def transcribe(film, track, ffmpeg, ffprobe, model_name, language, channel_mode, cleanup, hints,
               report, should_stop, model_cache, run_kwargs, on_proc=None, cpu_share=1.0, gentle=True,
               for_timing=False):
    """_transcribe, and if the graphics card fails on the way (too little memory, a driver
    fault), once more on the processor."""
    global _card_failed
    args = (film, track, ffmpeg, ffprobe, model_name, language, channel_mode, cleanup, hints,
            report, should_stop, model_cache, run_kwargs, on_proc, cpu_share, gentle, for_timing)
    try:
        return _transcribe(*args)
    except RuntimeError as exc:
        if _card_failed or "cuda" not in str(exc).lower():
            raise
        reason = str(exc).strip().splitlines()[0][:160]
        _card_failed = ("The graphics card failed, so Whisper is running on the processor (much slower). "
                        f"Restart the Toolbox to try the card again. ({reason})")
        model_cache.clear()
        report("phase", "The graphics card failed: starting again on the processor...")
        return _transcribe(*args)


def _transcribe(film, track, ffmpeg, ffprobe, model_name, language, channel_mode, cleanup, hints,
                report, should_stop, model_cache, run_kwargs, on_proc, cpu_share, gentle, for_timing):
    """Transcribe audio track `track` of `film` with Whisper. Returns (segments, info).

    report(kind, value) tells the window how it's going: ("phase", words),
    ("download", fraction) and ("listen", fraction of the sound done).
    should_stop() is checked often: when it says True, Aborted is raised.
    model_cache keeps loaded models between runs (loading takes a while).
    language is a Whisper code, or None to detect it.
    cpu_share: the share of the cores it may use (CPU_SHARES); gentle: listen at
    below-normal priority (low_priority).
    for_timing: for Fine Timing (6 Nov 2026), where the words' times matter more than the
    wording: each 30 s is heard on its own (condition_on_previous_text=False). Carrying the
    text over let the word times wander: on Charade, lines within 0.2 s of Adrian's hand
    timing were 45% with it, 62% without."""
    report("phase", "Starting Whisper (this takes a few seconds)...")
    import whisper  # imported only when needed: it's slow to load
    if should_stop():
        raise Aborted()
    device, advice = pick_device()
    if advice:
        report("phase", advice)

    if model_name not in model_cache:
        downloading = not model_downloaded(model_name)
        report("phase", f"Downloading the '{model_name}' model ({MODEL_INFO[model_name][1]}, first use only)..."
               if downloading else f"Loading the '{model_name}' model into memory...")
        marker = model_file(model_name) + ".downloading"
        original = whisper.tqdm
        whisper.tqdm = _Progress(report, should_stop, "download")
        try:
            if downloading:
                os.makedirs(models_folder(), exist_ok=True)
                open(marker, "w").close()  # as JJ's Transcriber does: a cut-short download shows as one
            loaded = whisper.load_model(model_name, device="cpu")
            if downloading:     # it's whole: a graphics card failing after this mustn't delete it
                os.remove(marker)
                downloading = False
            model_cache[model_name] = loaded.to(device)
        except BaseException:
            if downloading:  # remove the partial file so nothing half-done is left
                for leftover in (model_file(model_name), marker):
                    try:
                        os.remove(leftover)
                    except OSError:
                        pass
            raise
        finally:
            whisper.tqdm = original
    model = model_cache[model_name]
    if should_stop():
        raise Aborted()

    report("phase", "Reading the film's sound...")
    audio, desc = load_audio(ffmpeg, ffprobe, film, track, channel_mode, cleanup, run_kwargs, on_proc)
    if should_stop():
        raise Aborted()

    report("phase", f"Listening ({desc}, '{model_name}' model)...")
    options = {}
    if hints:
        options["initial_prompt"] = whisper_prompt(hints)
        # Newer Whisper can repeat the hints for every 30-second stretch of audio,
        # not just the first, so they still help late in a long film.
        if "carry_initial_prompt" in inspect.signature(whisper.transcribe).parameters:
            options["carry_initial_prompt"] = True
    if for_timing:
        options["condition_on_previous_text"] = False
    module = sys.modules["whisper.transcribe"]
    original = module.tqdm
    module.tqdm = types.SimpleNamespace(tqdm=_Progress(report, should_stop, "listen"))
    cores, all_cores = (0, 0) if model.device.type == "cuda" else use_cores(cpu_share)
    try:
        # verbose=False switches Whisper's progress on (and its printing of each line off).
        # fp16 only works on a GPU (on the CPU it just gives a warning), and only pays on
        # cards from 2017's Volta on: the GTX 1070 (Pascal, 6.1) was faster without it
        # (small 17 s against 20 s on the 5-minute Court Jester clip, 2 Nov 2026).
        # word_timestamps lets the lines be cut to screen size.
        fp16 = model.device.type == "cuda" and _fast_fp16(model.device)
        with low_priority(gentle):
            result = model.transcribe(audio, verbose=False, fp16=fp16,
                                      word_timestamps=True, language=language, task="transcribe", **options)
    finally:
        module.tqdm = original
    spoken = result.get("language") or language
    name = LANGUAGE_NAMES.get(spoken, spoken or "unknown language")
    info = {"language": spoken, "advice": advice, "language_words": name if language else f"{name} (detected)",
            "sound": desc, "device": f"GPU ({_gpu_name(model.device)})" if model.device.type == "cuda" else
            f"CPU ({cores} of {all_cores} cores{', below-normal priority' if gentle and sys.platform == 'win32' else ''})"}
    return result["segments"], info
