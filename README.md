# JJ's Subtitle Toolbox

**Version 1.0.W** — 11 December 2026. See [CHANGELOG.md](CHANGELOG.md) for the full notes and every change.

**Fix subtitles that are out of time with the film.** A film preview for working on subtitles: it measures how far the timing is out, corrects it, and can make a new SRT from the film's own speech. **No video editing.**

It was built by someone who needs subtitles to follow the speech exactly. Subtitle files found online are often timed for a different copy of the film: a different frame rate, a different cut, or a scene added or missing. The Toolbox finds out which, and fixes it.

![Automatic Timing: a frame-rate mismatch found and ready to correct](HELP/images/automatic.jpg)

## What it does

The same film is open in all six workspaces (switch with the tabs, or **Ctrl+1** to **Ctrl+6**).

| Workspace | What it's for |
|---|---|
| **Automatic Timing** | Measures how far the subtitles are out across the whole film, tells you what kind of error it is (a constant offset, a frame-rate mismatch, a jump where a scene was cut) and corrects it. **Fine Timing** (Whisper) then tightens each line to the speech. |
| **Manual Timing** | The film with its subtitles, to check and fix by hand: nudges, a jog wheel, and Find Timing. |
| **Advanced Timing** | Single lines timed by hand on a caption timeline over the film's sound, like a video editor's subtitle track. |
| **Whisper & Cross-check** | Makes an SRT from the film's speech with Whisper, and corrects its words from an online copy. **Retime the Online File** fits an online SRT made for a different edit of the film. |
| **Editor** | Every line in a list under the film: type words and times, delete bogus lines, find and replace, sentence case, spell check, and save in any text format. |
| **Converter** | Converts between subtitle formats (SRT, ASS, SSA, WebVTT, TTML, MicroDVD, MPL2, TMPlayer, SAMI, plain text). Reads Blu-ray picture subtitles (PGS, as a .sup file or a track inside an MKV) into text with Windows' own OCR, keeping each picture's exact timing. |

Also:

- **Subtitle Band:** for wide-format films, saves a copy with the subtitles in a dark band under the picture, so they don't cover faces and action.
- **Hearing impaired (SDH)** flag, **music marks** (turns OCR's `J'` back into the music note), and a **Subtitles Online** menu with links to subtitle websites.
- **Right-click in the Whisper log** for Select All, Copy and Open in Notepad.
- **Recovery** after a crash, **Save a Problem Report**, and a **Getting Started** tour of the six workspaces (Help menu).

The built-in **Help** (F1) explains every part, with pictures. The same guide is `Subtitle Toolbox Help.html`.

## Download and run (Windows)

1. Download the latest release from the GitHub Releases page and unzip it to any folder. Keep the folder together: the EXE needs `_internal`, `ffmpeg.exe` and `ffprobe.exe` beside it (`make_whisper_pack.bat` is in there too, for making the Whisper Pack without the app).
2. Double-click **`JJ-Subtitle-Toolbox.exe`**. It opens maximised. You can also drop a film (or an SRT) onto the EXE's icon.
3. **Windows may show a SmartScreen warning** the first time, because the app is new and not code-signed. Choose **More info**, then **Run anyway**.

Everything works without Whisper except making an SRT from speech and Fine Timing, which need a Whisper Pack, which the app downloads for you (below).

## Whisper Pack (for speech to text and Fine Timing)

Whisper and PyTorch are too big for the EXE, so they live in a separate **Whisper Pack** folder beside it. **The pack is not supplied or hosted:** the Toolbox gets it for you, once, straight from Whisper's and PyTorch's official sources. With no pack the Toolbox still runs; only Whisper speech to text and Fine Timing need it.

**In the app:** open the **Whisper & Cross-check** tab and press **Get Whisper...** (Fine Timing offers the same when there is no pack). The Toolbox looks at your graphics card, tells you which pack suits it and how big the download is, and asks before it starts. It then downloads Python's small "embeddable" package from python.org and pip from PyPI (only to run pip with; they are deleted afterwards), and pip fetches Whisper from PyPI and PyTorch from pytorch.org into a `Whisper Pack` folder beside the Toolbox. The progress bar fills as the download goes, the status line shows how much has downloaded, and the log lists only the main steps. You can keep using the Toolbox meanwhile, and **Abort** stops it and keeps nothing. When it says it is ready, close the Toolbox and open it again. Nothing is installed on your PC outside the Toolbox's folder, and you don't need Python.

| Pack | For | Download | Free space needed while it is made |
|---|---|---|---|
| **GTX** | NVIDIA GTX 750 to RTX 40 | about 2.6 GB (4.3 GB unpacked) | about 12 GB |
| **RTX** | NVIDIA RTX 20 to RTX 50 (driver 580 or newer) | about 2.5 GB | about 12 GB |
| **CPU** | AMD, Intel, or no graphics card | a few hundred MB (0.9 GB unpacked) | about 3 GB |

**Without the app's button:** `make_whisper_pack.bat` (in the Toolbox's folder) makes the same pack with your own Python 3.14.

Only NVIDIA cards speed Whisper up. If a graphics card fails, Whisper retries on the processor.

Tested: the CPU pack (about 100 seconds) and, in the built EXE, the GTX pack (2.6 GB, made on a GTX 1070, then loaded with the card working). The RTX pack uses the same method with another PyTorch build but has not been run. Not tested on a real RTX 50 or AMD card.

## Run from source

```
pip install customtkinter pillow numpy pysubs2 tkinterdnd2
python "SUBTITLE TOOLBOX_v1-0-W.py"
```

Reading Blu-ray subtitles also needs `opencv-python` and Windows' OCR for Python (`winrt-Windows.Media.Ocr`, `winrt-Windows.Graphics.Imaging`, `winrt-Windows.Storage.Streams`, `winrt-Windows.Globalization`). From source, the Toolbox looks for FFmpeg and FFprobe beside the script. Whisper comes from a Whisper Pack, or from Python's own `openai-whisper`.

To build the EXE yourself, double-click `build.bat` (if there is more than one script, it asks which). Making a Whisper Pack is `make_whisper_pack.bat`. Details are in [CHANGELOG.md](CHANGELOG.md).

The Linux copy, `SUBTITLE TOOLBOX_v1-0-L.py`, is the same code with a Linux version tag (1.0.L). It is less tested than the Windows one. The Whisper Pack and the **Get Whisper...** button are Windows only, so on Linux the Toolbox tells you to install Whisper with `pip install openai-whisper`.

## Requirements

- **Windows 10 or 11** for the EXE
- **FFmpeg and FFprobe**, beside the app (releases include them)
- **Python 3.10 or newer** only to run from source or build the EXE

## Help the project

If the Toolbox saves you an evening of hand-timing, **Help > About** has a "Buy us a coffee" link.

## License

The Toolbox is released under the **MIT License**: free to use, modify and distribute. See [LICENSE](LICENSE).

**FFmpeg** is a separate program with its own licence. It is not part of the Toolbox's source. The `ffmpeg.exe` and `ffprobe.exe` that come with a release are an unchanged [BtbN](https://github.com/BtbN/FFmpeg-Builds) Windows build (the release notes name its version). That build is configured with `--enable-gpl --enable-version3`, so **those two files are under the GNU GPL version 3**, not the MIT licence. Their source code is available from [ffmpeg.org](https://ffmpeg.org/download.html) and from BtbN. See [ffmpeg.org/legal.html](https://ffmpeg.org/legal.html).

**Whisper** is by OpenAI (MIT licence). **PyTorch** is BSD-licensed. Neither is included or redistributed: the app downloads them from their official sources onto your PC.

## Credits

**Developed by Adrian Newington**, **JELLY-JAZZ SOFTWARE**. Copyright © 2026, released under the [MIT License](LICENSE). | **Coding by [Claude.ai](https://claude.ai)**

GitHub: [github.com/SunflowerGUY/JJs-Subtitle-Toolbox](https://github.com/SunflowerGUY/JJs-Subtitle-Toolbox) · Online help: [sunflowerguy.github.io/JJs-Subtitle-Toolbox](https://sunflowerguy.github.io/JJs-Subtitle-Toolbox/)

Built with Python, CustomTkinter, Pillow, NumPy, pysubs2, OpenAI Whisper and FFmpeg. Part of the same family as [**JJ's Little Freddy Video Editor**](https://github.com/SunflowerGUY/JJs-Little-Freddy-Video-Editor).
