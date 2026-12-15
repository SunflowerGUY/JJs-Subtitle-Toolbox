# JJ's Subtitle Toolbox: full notes and changelog

This is the long-form record of how everything works and when it changed, newest changes mixed in under their features. The front page is [README.md](README.md); the user guide is `Subtitle Toolbox Help.html`.

Called "Subtitle Toolbox" until 5 Nov 2026 (the name in the title bar, the header and Help > About). The script and EXE file names are unchanged.

JELLY-JAZZ SOFTWARE. A film preview for working on subtitles. **No video editing.**

Version 0.14.W, 29 November 2026: the **Subtitles Online** menu. Also new since 0.11: **Retime the Online File** (0.12) and **Fix Music Marks** (0.13), all the same day. Older changes are under their own headings below (0.1 was 30 October 2026).

**Getting Started, 2 December 2026:** a floating picture tour of the six workspaces (Welcome, then one page for each workspace headed by its rainbow tab, then how to begin), stepped with a NEXT button. It opens at startup and any time from Help > Getting Started. The "Show at Startup" tick box in the tour (setting `show_getting_started` in settings.json, on by default) keeps it opening until it is unticked. It is `toolbox_getting_started.py`. The Linux copy, `SUBTITLE TOOLBOX_v0-17-L.py`, has it too.


**1.1, 16 Dec 2026, damaged and incomplete video files:** Adrian's Show Boat (1951), a torrent stopped at 99.5%, showed a false "missing scene". FFmpeg hands over the sound as samples with no times, so the 26.5 s missing from the file closed up and everything after it seemed early. Every reader of the sound (Measure Drift, Find Timing, the timeline's waveform, Whisper, Play and Listen to This Line) now starts its filters with `aresample=async=1:first_pts=0` (`toolbox_sound.KEEP_TIME`), which puts silence where sound is missing. Waveforms and speech kept from before are read again (the cache key has a 2). A damaged file is its own result in the Correction panel, with where the sound is missing; it is looked for only when FFmpeg complained while reading. Tested: Show Boat (no missing scene, 12 points, gaps at 1:36:53 and 1:37:54); 13 healthy films read the same (one 5.1 clip 10 ms longer); clips damaged on purpose. Not caught: an MP4 cut short that FFmpeg reads without a word (its timing is not affected). The modules are shared, so v1-0 and the Linux copy get the fix for Measure Drift, the waveform and Whisper, but not for Find Timing or Play.

**1.0, 11 Dec 2026, the first public release:** the same program as 0.20, renamed 1.0 for publication on GitHub (a leading 0 meant development; the script is now `SUBTITLE TOOLBOX_v1-0-W.py`). The Linux copy is renamed to match, `SUBTITLE TOOLBOX_v1-0-L.py`, and is now the same code as Windows: **Get Whisper...** and the Whisper Pack are Windows only, so on Linux the Toolbox shows the `pip install openai-whisper` advice instead, and the log's right-click item opens the text in the system's editor (`xdg-open`). Version 0.20 is kept in `Previous Versions`.

**0.20, 10 Dec 2026, a true progress bar:** Adrian: the blue bar was a continual animation, not tied to the download. Now `toolbox_packmaker.build_pack(..., progress=)` reports how far the whole job has got: 0 to 4% for Python, pip and the build tools, 4 to 94% for the download (pip's temp folder measured against the pack's size, so it follows the real download), 94 to 97% for installing, 100% at the end; the bar is a determinate bar, not `start()`. The CPU estimate is now 0.2 GB (it said 0.3). Test: `pack_download_test.py` records the bar (steady rise, 94% at the install, 100%, then emptied).

**0.19, 10 Dec 2026:** (1) the Get Whisper... log is quiet: only the steps worth reading (the big downloads, "Installing 24 packages", "Installed 24 packages", errors); pip's "Collecting..." and small downloads pass over the status line only, and the big download shows "Downloaded X MB of about Y MB" there (pip's temp folder is a folder of its own, measured every second). (2) Right-click in the Whisper log: **Select All** (Ctrl+A too), **Copy** (the selection, or all of it) and **Open in Notepad** (the log is saved to `Subtitle Toolbox - Whisper log.txt` in the temporary folder, which Notepad opens). Tests: `DRIFT TESTING\Test scripts\log_menu_test.py`, `pack_download_test.py`. Adrian pressed Get Whisper... in the built 0.18 EXE (a copy away from any pack): the GTX pack was made (4.4 GB), and it loads with the GTX 1070 working.

**0.18, 10 Dec 2026, Get Whisper... button:** Adrian's request, so he never hosts or supplies a pack. In the Whisper & Cross-check tab (and offered by Fine Timing) when there is no pack: `toolbox_packmaker.py` downloads Python's embeddable package (python.org) and pip (PyPI, checked against PyPI's checksum) into a temporary folder, installs setuptools beside them (Whisper is source-only, so pip must build it), then lets pip install `torch` (pytorch.org: cu126 GTX, cu130 RTX, cpu), `openai-whisper` and numpy (the EXE's own version) into `Whisper Pack (new)` and renames it into place; the temporary folder is deleted. Asks first (pack, size, free space), checks free space (12 GB for GTX/RTX, 3 for CPU), runs in a thread, Abort kills pip and keeps nothing, errors are shown and logged, and a restart is needed afterwards. Tested: `DRIFT TESTING\Test scripts\pack_download_test.py` made the CPU pack through the button in 101 s and the pack imported torch and whisper; cancel stops in under a second and leaves nothing. `make_whisper_pack.bat` stays as the way without the app. The Linux copy is still 0.17.

**10 Dec 2026, no hosted Whisper Packs:** Adrian's decision: the Toolbox does not host or supply any pack. `make_whisper_pack.bat` / `.py` now offer GTX, RTX (CUDA 13.0) and CPU, check for Python 3.14 (the EXE's Python) and download Whisper and PyTorch from PyPI and pytorch.org. The no-pack message (`pack_advice()`) now says to run the pack maker and which choice. The help's "Which Whisper Pack?" and the README say the same.

**10 Dec 2026, pack advice:** with no Whisper Pack beside the Toolbox, it now looks at the graphics card (nvidia-smi, `recommend_pack()` in toolbox_whisper.py) and says which pack to get: GTX, RTX (RTX 50) or CPU, with the zip name, size and where to unzip it. Shown in the Whisper log and in the Fine Timing message. Adrian's request; not yet in a rebuilt EXE.

## Run it

```
python "SUBTITLE TOOLBOX_v0-14-W.py"
```

It opens maximised, like Little Freddy.

Changes are tested by running the script. The EXE is rebuilt only when asked, because a build takes about 3 minutes.

Needs `customtkinter`, `Pillow`, `numpy` and `pysubs2` (`tkinterdnd2` for drag and drop). Reading Blu-ray subtitles also needs `opencv-python` and Windows' own OCR for Python (`winrt-Windows.Media.Ocr`, `winrt-Windows.Graphics.Imaging`, `winrt-Windows.Storage.Streams`, `winrt-Windows.Globalization`); `build.bat` installs them. Run from the script, it uses Little Freddy's FFmpeg and ffprobe. Whisper and PyTorch come from the **Whisper Pack** (below) when there is one, or else from Python's own `openai-whisper`.

## Build the EXE

Double-click `build.bat`. It lists the scripts by name, not by number, so `v0-9` comes first: choose the one you want and check the "Selected Script" line.

It then:

1. **Stops** any running copy of the EXE.
2. **Remakes the icon** from `Subtitle Toolbox Icon.png` (`generate_ico.py`).
3. **Builds** with PyInstaller (several minutes), into `dist\_new\` first.
4. **Keeps the Toolbox's own FFmpeg and ffprobe** (9 Dec 2026): a copy put in this folder is used if there is one; otherwise the ones already in `dist\` are left as they are. Little Freddy's are copied only when `dist\` has none yet. (Before, every build replaced them with Little Freddy's.)
5. **Puts the new EXE in place**, straight into `dist\` (29 Nov 2026): `_internal`, FFmpeg, the help and the EXE are replaced; `settings.json`, `Recovery` and anything else there are left alone. If the build fails, the old EXE is left as it was. If the Toolbox in `dist\` is open, it says so before building. Before this, each version had its own folder under `dist\`, with its own copy of everything.
6. **The build date** in the title bar and About box is the EXE file's own date, so it's always right (it was typed into the script, and said 30 October after later builds).
7. **Lists package updates** (`check_updates.py`): which of the app's packages (PyInstaller, CustomTkinter, Pillow, tkinterdnd2, Whisper, PyTorch, NumPy, Numba, tiktoken, pysubs2) have newer versions. It only shows them; nothing is installed, so a build never changes underneath you. A jump in the first number (Pillow 12 → 13) is marked "big change". To update one, run `python -m pip install --upgrade <name>`, test with the script, then build. Tkinter comes with Python itself, so it updates only with a new Python from python.org.

**The name to send out is `JJ-Subtitle-Toolbox.exe`** (29 Nov 2026): every build also makes a copy of the version-numbered EXE under this name, which never changes, so upgrades replace the same file. The numbered EXE and script are for our own use. The installer (`..\INSTALLER\make_installer.py`) installs it under this name too, and Little Freddy as `JJ-Little-Freddy.exe`.

Everything is in `dist\`. **`dist\JJ-Subtitle-Toolbox.exe` is always the latest build** (point shortcuts at it). The same EXE under its version-numbered name sits beside it; older versions' EXEs are removed (build one again from its script if needed). Keep the folder together: the EXE needs its `_internal` folder, `ffmpeg.exe` and `ffprobe.exe`.

**FFmpeg versions** (checked 9 December 2026): `dist\ffmpeg.exe` and `dist\ffprobe.exe` are both the BtbN build `N-128251-g6d1bfd7609-20261031` (31 October 2026). A build keeps them (step 4 above). To change version, put the new `ffmpeg.exe` / `ffprobe.exe` in this folder and build, or copy them into `dist\`. Whisper runs through Python, not FFmpeg's Whisper filter, so the October build is fine without that filter. Help > FFmpeg Info shows which one is in use.

Since 2 Nov 2026 the EXE has **no Whisper or PyTorch in it**: they come from the Whisper Pack beside it. Without a pack the Toolbox still runs; only Whisper can't transcribe.

You can also drop a film (or an SRT) onto the EXE's icon to open it.

## Workspaces

Switch with the buttons at the top (Ctrl+1 to Ctrl+6). The same film is open in all of them. Since 2 Nov 2026 the Drift Workspace, now called **Automatic Timing Adjustments**, comes first, with its own Files card: most of the work is open a film and its subtitles, measure the drift, save. The Timing Workspace, second, is now called **Manual Timing Adjustments**.

- **Automatic Timing Adjustments** (the Drift Workspace): subtitles that drift further out as the film goes on (or jump partway): measures it and corrects it. **First, and where the app opens**, with its own Files card (Open Film, Open Subtitles).
- **Manual Timing Adjustments** (the Timing Workspace until 2 Nov 2026): the film with its subtitles, to check and fix the timing. Nudges, the jog wheel and Find Timing.
- **Advanced Timing Adjustments** (2 Nov 2026): single lines timed by hand on a caption timeline over the film's sound, like DaVinci Resolve's subtitle track.
- **Whisper & Cross-check** (one workspace since 0.2, 4 Nov 2026): makes an SRT from the film's speech (left), and corrects a transcribed SRT's words from an online copy (right). They were two workspaces until then; the Whisper one was mostly an empty log.
- **Subtitle Converter:** converts subtitles from one format to another.
- **Subtitle Editor** (0.3, 5 Nov 2026): every line of the open subtitles in a list under the film, to type their words and times, delete bogus lines, find and replace, and save in any text format.

## Whisper & Cross-check: Whisper (the left side)

The same Whisper as JJ's Transcriber (openai-whisper), with the same models. Both apps share the models in `C:\Users\adrian\.cache\whisper`. **It saves SRT files only.**

The workflow has numbered steps in yellow circles (4 Nov 2026), as in Automatic Timing Adjustments but without the pulse: **1** Transcribe to SRT, **2** Save Transcribed SRT, **3** Edit the Words, **4** Cross-check (optional). Steps done and the one due are yellow; those still to come are grey. Edit the Words (3) stays yellow all the time; it has no end of its own. (Until 4 Nov 2026 the Cross-check was 3.)

1. **Open the film.**
2. **Choose the settings:** model, spoken language, surround, clean-up, and names & words.
3. **Press Transcribe to SRT** (step 1, F5). It shows how far it has got and how long is left. Abort stops it.
4. **Press Save Transcribed SRT** (step 2). Since 4 Nov 2026 Whisper doesn't save by itself: the lines are kept until you save them, and Close, Close Project and Transcribe again ask first if they aren't saved. The button is orange until it's saved, then green with a tick. It goes beside the film, named as you name them: `Spotswood (1991) [m3].mp4` → `Spotswood (1991) Trans(small) [m3].srt`, with the model that heard it (Adrian, 7 Nov 2026: `Trans(med)` for medium, `Trans(base)`, `Trans(turbo)`...), so runs with two models sit side by side. Use Change... (Saved as, just above the button) to save it somewhere else; if the file is there already, it asks before replacing it.
5. **Edit the Words...** (step 3) opens the transcription in the Subtitle Editor, to fix any words Whisper got wrong (saving it first if it isn't yet). See below.
6. **The saved SRT goes straight into the Cross-check** beside it as its transcribed file, and an online SRT beside the film is picked up. If the Cross-check has corrections not saved yet, it's left alone and **Use It in the Cross-check** appears beside Edit the Words: it asks first. Whisper's timing is right already, so what's left to check is the words and spelling, not the timing.

**Which model:** `small` is the default and suits most films. The bigger models are slower, but they cope better with:
- noise, and music under the talking
- strong accents and mumbled lines
- quiet stretches, where small models may invent words

| Model | Good for |
|---|---|
| tiny | A quick test only |
| base | Clear speech with almost no background sound |
| **small** | **Most films** (the default) |
| medium | Noise, music, accents, mumbling |
| turbo | The hardest films; faster than medium. A little weaker on some languages |

There's no `large` since 0.5 (Adrian, 9 Nov 2026). Big City (1948) took 4 h 44 min on the GTX 1070, about 20 times medium's time, and `large` wants about 10 GB of graphics memory where the card has 8.

The app shows the line for the chosen model under the Model box.

When Whisper finishes, what it saved shows under the progress bar in big bold green (2 Nov 2026, as in Manual Timing Adjustments's Save card), with the Edit the Words hint below it in ordinary letters.

### Edit the Words (31 Oct 2026; in the Subtitle Editor since 8 Nov 2026)

Fixes the new SRT's words inside the app. Adrian chose this over Notepad: Notepad shows the line numbers and times, which are easy to break, and the app can't tell when you've finished there.

Until 8 Nov 2026 it was a window of its own (times locked, Listen to This Line, and Delete This Line from that morning). Adrian then saw the Subtitle Editor workspace did all that and more, so **Edit the Words now opens the transcription there**. The window's code is kept in `ARCHIVE\Edit the Words window (until 8 Nov 2026).py`, with `ARCHIVE\edit_words_delete_test.py`, which plugs it back into the app and runs it.

1. **Press Edit the Words...** (step 3; also Tools > Edit the Words). The button is ready once a transcription has finished.
   - **Not saved yet:** it's saved first, exactly as Save Transcribed SRT (step 2) does, including the Cross-check taking it as its transcribed SRT.
   - Then the SRT is opened as the subtitles (as Open Subtitles would: other subtitles not saved get the usual question first), and the app goes to the Subtitle Editor.
2. **Edit as in the Subtitle Editor:** type words, delete lines Whisper heard in music or noise, split, merge, time a line by the film.
3. **Save into Whisper's SRT** (the Editor's save button says so for a transcription opened this way; Ctrl+S too). It writes back into the same SRT, with no Save As dialog, so the Cross-check reads the fixes. It also updates the transcription the app is holding, so Save Transcribed SRT can't put the old words back, and Whisper's status says so ("Cross-check again to use them" if it was cross-checked already). Saving from the timing workspaces still makes a new SRT as usual. (Adrian chose saving back over a new `[Edited]` SRT, and saving first over making Edit the Words wait for step 2.)

Since 4 Nov 2026 Whisper keeps its lines until Save Transcribed SRT (step 2), and Close, Close Project and Transcribe again ask first while they aren't saved. Edit the Words works on them before or after saving.

With the GPU Whisper Pack, Whisper runs on the graphics card (see Whisper Pack, below). Without it, it runs on the processor: the `base` model took 16 s for 3 minutes of Spotswood; `medium` is about 3 to 4 times slower.

### CPU use (2 Nov 2026)

Whisper used every core while transcribing (12 of them on Adrian's i7-12700F). Two settings, beside Clean-up:

- **CPU use:** All cores, Three quarters, Half or A quarter of PyTorch's own choice (one thread a physical core). Fewer cores leave more for other work, and the transcription takes longer: the 5-minute Court Jester clip took 19 s on all 12 cores and 25 s on 6 (tiny model).
- **Low priority** (ticked by default): while Whisper listens, the app runs at below-normal priority, then goes back to normal. It's just as fast while the PC is otherwise idle, but whatever else you're doing is served first. Windows only.

The log's last line says what it ran on, e.g. "Whisper ran on the CPU (6 of 12 cores, below-normal priority)." On the GPU (with the Whisper Pack) CPU use has no effect: the graphics card does the work.

## Whisper Pack (2 Nov 2026)

Whisper and PyTorch live in a folder of their own, **`Whisper Pack`**, not inside the EXE. The EXE stays slim, and the pack can carry PyTorch's GPU build, so Whisper runs on the GTX 1070 instead of the processor.

**Making it:** double-click `make_whisper_pack.bat` and pick:

| Pack | PyTorch | Size |
|---|---|---|
| **GPU** (the one in use) | 2.14.1+cu126 (CUDA 12.6) | 4.26 GB (PyTorch's CUDA DLLs are 3.9 GB of it) |
| CPU | 2.14.1+cpu | about 0.9 GB |

It runs `make_whisper_pack.py`, which installs `openai-whisper`, PyTorch and what they need with `pip install --target`, so Python's own packages are left as they are. NumPy is pinned to Python's own version (2.5.3), the one the Toolbox loads at startup. The new pack is made in `Whisper Pack (new)` and replaces the old one only once it's complete. The GPU pack took 5 minutes (a 2.6 GB download). `PACK INFO.txt` inside says which it is.

**Why CUDA 12.6:** PyTorch's CUDA 12.8 and newer builds no longer include Pascal cards (GTX 10-series, sm_61). With 12.6, `torch.cuda.get_arch_list()` gives sm_50 to sm_90, sm_61 among them.

**Where it goes:** beside the EXE (or the script). The folder one or two levels up is tried too, so the EXE in `dist\` finds the project's own pack without a 4 GB copy. `toolbox_whisper.py` puts the pack on Python's path when it's imported (at startup, before anything loads PyTorch): from the script it comes before Python's own packages, so it wins over the CPU PyTorch installed there; in the EXE it comes after the EXE's own packages. It also tells Windows where PyTorch's CUDA DLLs are (`torch\lib`).

**In the EXE:** `build.bat` leaves out torch, whisper, numba, llvmlite and tiktoken. PyTorch uses parts of Python's standard library the app itself doesn't, so `hooks\hook-toolbox_whisper.py` puts the whole standard library in (a few MB).

**Half precision:** Whisper normally uses fp16 on any GPU. The GTX 1070 is slow at it, so fp16 is used only on cards of compute capability 7.0 and up (2017's Volta on); fp32 was faster here (small 17 s against 20 s, medium 45 s against 54 s).

**Timings**, the 5-minute Court Jester clip, English, Dialogue focus, from the script, including loading the model:

| Model | GPU (GTX 1070) | CPU (12 cores, i7-12700F) |
|---|---|---|
| tiny | 7 s | 11 s |
| small | 18 s | 48 s |
| medium | 40–46 s | 135 s |

Loading the model is a good part of the GPU's time (medium is 1.5 GB), and only the first run pays it: the app keeps the model loaded between runs. The log's last line says "Whisper ran on the GPU (NVIDIA GeForce GTX 1070)." Two "Failed to launch Triton kernels" warnings in the console are normal on Windows (Triton isn't made for Windows): Whisper times the words with its ordinary code instead.

## Whisper & Cross-check: the Cross-check (the right side)

Its files, Cross-check and Save are at the top of the card; the review list fills the rest. On a short screen the list gets shorter, not the line boxes and Listen to This Line under it.


Fixes the words of a transcribed SRT from an online copy of the film's subtitles. The matching is `retext_srt.py` from the Cross-check scripts, unchanged (on Spotswood it gives a byte-for-byte identical file).

**The rules:**
- Every transcribed time code is kept exactly. None is moved.
- No line is added or taken away.
- Where the online copy has nothing to match, the transcribed words stay.
- Tags such as `<i>` (italics) are left exactly as they are. Until 31 Oct 2026 the capital-"I" fix turned `<i>` into `<I>`, so every italic line counted as corrected.
- **No font tags are brought across** (2 Nov 2026). The online copy's font and other formatting tags (`<font face="Open Sans" size="72">`, `{\an8}` and so on) are taken out before matching; only `<i>`, `<b>` and `<u>` stay. Before this, a font tag was split at its spaces into "words": Autumn Leaves' corrected SRT had 2,390 lines with tag pieces in them, such as `Sans" size="72">Picked up`. Run its cross-check again for a clean file.

**How to use it:**
1. **Open the film, then this workspace.** SRTs beside the film are picked up when there's only one of each kind: a name with "Trans" is the transcribed one, and one without Trans, Corrected or Timed is the online one.
2. **Press Cross-check.** Nothing is saved yet.
3. **Review the corrections.** The buttons above the list show **Corrected** (the online words differ), **Same** (the online words match), **No online match** (nothing online to match, so Whisper's words stay) or **All lines**. Every correction is ticked (used). Untick one to keep the transcribed words (double-click or Space). **Listen to This Line** (Enter; Ctrl+Enter in a box) plays that moment of the film. It was called Hear This Line until 4 Nov 2026.
   - **Edit a line's words by hand** (4 Nov 2026): type in either box under the list, then **Save Line Edits**. The box whose words go in the file has a green border and says **GOES IN THE FILE**: Corrected (online words) for a correction in use and for lines that are the same or had no online match; Transcribed (Whisper) for a correction you've unticked. Editing the other box keeps those words too, for if you tick or untick it later. A line with no online match has one set of words, so both boxes change together.
   - Edited lines show **✎** and blue in the list (a dimmer blue if their correction is unticked), and are counted above it. The line's time and notes are on a row of their own over the boxes, so the buttons can't squeeze them out. On a narrow window the count goes onto two short lines and **Use All Corrections** says **Use All** (4 Nov 2026). **Undo Line Edits** puts the line's words back as they were. Words typed and not saved yet are kept when you choose another line, change the filter or save the SRT, so nothing typed is lost.
   - A box can't be left empty, blank lines inside a box are taken out (they'd end the SRT block), and `-->` becomes `->` (it would read as a time code). The time stays as it is: the time-code check before saving still holds.
4. **Save Corrected SRT.** It goes beside the film: `Spotswood (1991) Trans(small) [m3].srt` → `Spotswood (1991) Corrected(small) [m3].srt` (the model stays in the name). With two transcriptions beside the film, neither is picked by itself: choose one. Before saving, it checks that every `-->` line is identical to the transcribed file, and refuses to save if one isn't.

## Retime the Online File (0.12, 29 Nov 2026)

For a downloaded SRT made for a **different edit** of the film. The Sapphires (2012) was the first: its error ran from +40 s to -186 s in about 29 steps, which Measure Drift can't correct and a frame-rate change can't explain. Choose **Retime the Online File** beside **Do this** in the Cross-check card; it takes the same two files.

| | Correct Whisper's Words | Retime the Online File |
|---|---|---|
| Timing | Whisper's | Whisper's, as one shift for each section |
| Lines and words | Whisper's lines, online words | the online file's |
| Gaps | Whisper's words stay | Whisper's own line is added |

`toolbox_retime.py`: runs of words found once in each file say how far a line is out; neighbouring ones that agree make a section; each online line then takes a section's shift or is left out, with no overlaps; speech nothing covers gets Whisper's line. A frame-rate ratio is applied too if it fits better. It refuses when too few words match. The list shows each line's shift (▶ where a section starts), with filters for Online lines, Whisper fills and Left out. It saves `... Retimed(model) ...srt` and never over the two source files.

**How well:** on a made-up edit with a known answer, 1,523 of 1,524 lines came within 0.5 s. On The Sapphires, 93% of checked lines were within 1 s of a second transcription; Adrian judged the result very good by watching. It is proven on that one film only. Whisper's fills can be poor over music or another language.

**Cross-check stays** (agreed 29 Nov 2026): run both on the next few difficult films before deciding whether to remove it.

## Music marks (0.13, 29 Nov 2026)

OCR often reads ♪ as `J'` or `J"` (512 of them in The Sapphires' file). `toolbox_music.py` puts the ♪ back: automatically in Retime and Cross-check results (when there are 3 or more), and with **Fix Music Marks** in the Subtitle Editor (one undo step). It goes by the text alone; it doesn't detect singing.

## Rainbow workspace tabs (0.16, 29 Nov 2026)

The large app name and version under the menu bar are gone (the title bar has them). The workspaces are card-index tabs sharing one rainbow, with white capitals and a black stroke: the open tab bright, raised and edged white, the others darkened, and a strip of the open tab's colour under them. Deliberately unlike Little Freddy's solid-colour tabs. `toolbox_tabs.py` draws them with Pillow (Tk text can't have a stroke). Full names when they fit, then short names, then smaller letters. Test: `DRIFT TESTING\Test scripts
ainbow_tabs_test.py`. The Linux copy hasn't been tried on Linux.

## Workspace tab colours (0.17, 1 Dec 2026)

Each tab is now one solid colour (red, orange, yellow, green, blue, violet), from `ARTWORK/New Workspace Tabs.jpg`: full colour and raised when open, the same colour muted when not, half way between under the mouse. The shared gradient, ridges, edges and gaps of 0.16 are gone. The black stroke round the lettering is 1.3 px (was 1.5). `toolbox_tabs.py` is shared, so older and Linux scripts run from this folder show the new tabs too.

## Graphics cards and the three Whisper Packs (0.15, 29 Nov 2026)

For handing the Toolbox to other people. Only NVIDIA cards speed Whisper up.

| Pack | Made with | PyTorch | For | Zip |
|---|---|---|---|---|
| GTX | `make_whisper_pack.bat` (the Toolbox's own) | cu126 | GTX 750 to RTX 40 | 2.5 GB |
| RTX | `..\INSTALLER\make_rtx_pack.py` | cu130 | RTX 20 to RTX 50, driver 580+ | 1.9 GB |
| CPU | `..\INSTALLER\make_cpu_pack.py` | cpu | AMD, Intel, no card | 0.2 GB |

Zip them with `..\INSTALLER\zip_whisper_pack.py gtx|rtx|cpu`. `toolbox_whisper.pick_device()` does a small sum on the card before using it; if that fails, Whisper runs on the processor and the advice (which pack, or a driver update) is logged and shown. A card that fails during a run is retried once on the processor. Tests: `DRIFT TESTING\Test scripts\gpu_advice_test.py` and `gpu_app_test.py`. **Not tested on a real RTX 50 or AMD card**: those messages were checked with made-up card details.

The installer no longer needs a Whisper edition: send the plain MSI and one pack. GitHub's 2 GB limit for a release file would be too small for the GTX zip.

## Subtitles Online menu (0.14, 29 Nov 2026)

Adrian's subtitle websites, opened in the default browser: OpenSubtitles, MovieSubtitles, SubtitleCat, YTS Subs, SubDL, iSubtitles, Subf2m, SRT Files. The list is `_WEB_RESOURCES` in the script.

## Subtitle Editor (0.3, 5 Nov 2026)

The Toolbox's own subtitle editor (Ctrl+5). Until 0.3 the only editor was Whisper's **Edit the Words**, which edits a transcription's words only.

- **The open subtitles,** the same lines the timing workspaces use. A change here shows in the preview at once, and in Advanced Timing too. Undo and Redo are shared with Advanced Timing.
- **The film preview** is the same one the timing workspaces have. Click a line and the film goes to it; play or scrub the film and the line at the playhead is chosen in the list.
- **Subtitles only, no film** (often the case): everything works but the film's own controls, which are greyed until a film is open: Play, the step buttons, the time slider, Previous / Next Line under the picture, and the editor's Play Line, Start / End at Playhead and Add at Playhead (Adrian, 5 Nov 2026; the timing workspaces' preview controls too).
- **The list (under the picture):** #, Start, End, length, characters a second (CPS), Words, and a **Check** column.

### Typing in the list

Adrian's choice (5 Nov 2026): the words are typed in the list, not in a box beside it, so the lines either side stay in view.

| Key | Does |
|---|---|
| Double-click the words, or Enter, or F2 | Type the line's words (a box opens over the row) |
| Enter | Keep them, and open the next line's words |
| Shift+Enter | A second row |
| Tab | Keep them, and stay on the line |
| Esc | Put them back |
| Ctrl+Up / Ctrl+Down | Keep them, and open the line before / after |
| Ctrl+B | Split the line where the cursor is |
| Ctrl+I | Italics on / off |
| Ctrl+Enter | Keep them, and play the line |
| Double-click Start or End | Type a time (e.g. 1:02:03,450), then Enter |
| Insert | Keep them, and add a new line above this one |

- Each line typed in is **one undo step** (Ctrl+Z in the list). While typing, Ctrl+Z undoes the typing itself.
- Clicking another line, scrolling the list or pressing a button **keeps** what was typed.
- A line can't be left empty (its words are put back): to get rid of a line, delete it.
- `<i>...</i>` is italics. A line's words can't hold `-->` (it becomes `->`).

### The checks

| Check | When |
|---|---|
| **broken** (red) | No letters or numbers, or a tag left half-written, such as `<font color="` from a transcription error |
| overlaps | Starts before the line before it ends |
| too fast | Over 20 characters a second |
| too short / too long | Under 0.83 s / over 7 s |
| rows | More than two rows, or a row over 42 characters |

**Problems only** shows just those lines; **Previous / Next Problem** step through them. **Delete Broken Lines** deletes every broken line at once (Adrian, 5 Nov 2026: bogus entries such as `<font color="`); Undo brings them back.

### The Chosen Line card (beside the picture)

- Start and End (type a time and press Enter), its length and CPS.
- **Play Line** plays the line in the film with its sound and stops at its end. **Start / End at Playhead** (I / O) time it by the film.
- **Italic, Split, Merge Next, Delete** (also the Delete key in the list; Ctrl+click or Shift+click to choose several). Delete leaves the other lines' times alone.
- **Add Before** (the Insert key; Adrian, 10 Nov 2026: for a caption found to be missing) puts a new line above the chosen one, ending just before it; **Add After** puts one in the gap after the chosen one; **Add at Playhead** puts one where the film is (in a gap). Each is up to 2 s long, needs half a second of room, opens for typing, and leaves the other lines' times alone.
- **Undo / Redo.**

### Find and replace

Find (Ctrl+F, then Enter for the next), Replace (in the chosen line, then the next), Replace All (one undo step). Match case if ticked. It searches the words as they're written, tags and all.

### Sentence Case

(Adrian, 8 Nov 2026: The Golden Voyage of Sinbad's SRT was ALL IN CAPITALS, which is hard to read; road signs use sentence case for that reason.) **Aa Sentence Case...** above the list (Edit > Sentence Case) puts every line in small letters, with capitals for each sentence's first word (carried across lines; also after a dialogue dash or a sound note like `[ Thunder ]`), for I (I'm, I'll...), and for words usually written with one. The button turns blue when 60% or more of the letters are capitals. One undo step.

- **How it knows London from london:** `case_words.json`, made by `make_case_words.py` from about 210 properly written SRTs (the Developer Log's copies, the test subtitles, `_SUBTITLE FILES` and `CINEMA MOVIES`; files mostly in capitals are left out). For each of 21,000 words it holds how often it was seen mid-sentence in small letters, with a Capital, or in CAPITALS: only counts, no text. A word seen with a capital 75% of the time keeps one (London, Christmas, Mr); one seen in capitals 60% (up to 5 letters) stays so (TV, OK, FBI). A title (seen with a capital a third of the time) gets one before a name, or when someone is called by it (Captain Sinbad; Thank you, Captain). Re-run `make_case_words.py` now and then: more films, better guesses. `build.bat` bundles the json.
- **Names it doesn't know** (Dione, Haroun) can't be told from rare words (jackdaw, troglodytes). The window lists every word the list hasn't seen (sound notes left out), with a line it's in; the likely names are ticked: used twice or more, not after "a" / "the" / "my"..., not a plural, and at least once alone or by a comma or ! ? (Haroun!, my son, Haroun). The user checks, and can type others in.
- **A row ending "..."** carries the sentence on (`ELLIPSIS_ENDS = False`), as that came out right more often.
- **How well:** `Test scripts\sentence_case_test.py` takes 10 properly written SRTs, makes the list without each film, puts its lines in capitals, converts them back with the ticked names, and compares word for word: **96.8% of 102,465 words** come back exactly right (Sinbad 98.8%, Pride & Prejudice 98.6%, Charade 98.7%). Most misses are names that are also words (Winter, Will, Dean), song rows that each start with a capital, and The Dish's own radio calls written in capitals. `sentence_case_gui_test.py` runs the window and Undo in the app.

### Saving

- **Save as a New SRT**, then Ctrl+S into the same file, as in the timing workspaces. The SRT that was opened is never written over.
- Words changed here name the file **[Edited]** (instead of a re-Timed tag).
- **Save Video with Embedded SRT** (with a film open; Adrian, 5 Nov 2026): the edits go into a copy of the film as its subtitle track, named `... [SBT]`, as in the timing workspaces. The picture and sound are copied, not re-encoded; the film's own subtitle tracks are left out; the film itself isn't touched. Greyed until a film is open.
- Every Save first keeps what's being typed in the list, so nothing typed is left out of the file.
- **Save in This Format** saves ASS, SSA, WebVTT, TTML, MicroDVD, MPL2 or plain text, as the Subtitle Converter does (ASS and SSA get the Converter's ASS style).
- **Open Subtitles** (Ctrl+L) opens those formats too since 0.3, not just SRT: they're read through the converter.

## Subtitle Converter

Converts text subtitles from any format to any other (`toolbox_convert.py`, using the `pysubs2` library), and reads Blu-ray picture subtitles (.sup) into text with OCR (`toolbox_ocr.py`, 1 Nov 2026).

| Format | Reads | Writes | Keeps |
|---|---|---|---|
| SRT (.srt) | Yes | Yes | Italic, bold, underline |
| ASS (.ass) | Yes | Yes | Everything |
| SSA (.ssa) | Yes | Yes | Most styling |
| WebVTT (.vtt) | Yes | Yes | Italic, bold, underline |
| TTML / DFXP (.ttml, .dfxp, .xml) | Yes | Yes | Italic, bold, underline |
| MicroDVD (.sub) | Yes | Yes | Italic, bold, underline |
| MPL2 (.txt) | Yes | Yes | No styling; times to a tenth of a second |
| TMPlayer (.txt) | Yes | No | |
| SAMI (.smi) | Yes | No | |
| Plain text (.txt) | No | Yes | The words only, no times |
| Blu-ray PGS (.sup), and a film's Blu-ray track | Yes, with OCR | **Never** (Adrian, 31 Oct and 1 Nov 2026) | The words and each picture's times; not italics |
| DVD VobSub (.idx/.sub) | No (pictures; not yet) | **Never** | |

1. **Add the files:** Add Files..., drop them on the list, or **Add From the Film** for the open film's own subtitle tracks (Blu-ray tracks included).
2. **Choose the format.** The line under it says what that format keeps.
3. **Press Convert.** Each file gets the same name with the new extension, beside it (or in the folder chosen with Change...). **Abort** stops it; files already converted are kept.

### Blu-ray subtitles (OCR)

Blu-ray subtitles (.sup, or a Blu-ray track inside an MKV) are pictures. The converter reads the words in each picture with **Windows' own OCR**, so nothing extra has to be downloaded, and the text keeps each picture's exact start and end times.

- **OCR language:** the languages installed in Windows (English here). More can be added in Windows Settings, Time & language, Language & region, as a language's optional features.
- **SUP is never an output.** Pictures can be read but not written: SUP isn't in the Format list, and the converter refuses to write one.
- **Speed:** The Shop Around the Corner (2,158 pictures) takes about 30 s.
- **Italics aren't read**: italic lines come out as plain text.
- **How good it is:** on The Shop Around the Corner, 2,153 of 2,158 lines match an online converter's SRT (subtitletools.com) word for word, with every time identical. Two of the five that differ are the online converter's mistakes ("llona" for "Ilona").
- **What it fixes after the OCR** (each seen on that film):
  - Very short pictures ("No.", "Uh.."), which Windows OCR often sees nothing in, are read again smaller.
  - Short words the OCR drops ("girl.", "- Oh!", a lone "I..") are found by checking every patch of letters against the words read, and reading any patch left over on its own.
  - I read as l or 1 ("l..", "1...1"), and l read as I in common words ("pretty Iow").
  - Capitals that look like small letters ("well?", "so..", "pepi.") at the start of a sentence or a "- " speaker line.
  - "-I" for "- I", "Ohl" for "Oh!", a quote read as a bullet, and [sighs] read as (sighs) when the film's other notes are square.

**Good to know:**
- **Nothing is written over.** If the name is taken, "Converted" goes before any [tags]: `Film [m3].srt` → `Film Converted [m3].srt`.
- **A film's track** is named after the film and its language: `The Court Jester (5 Minutes) English.ass`.
- **ASS style** (for ASS and SSA from other formats): **Toolbox default** is white Arial with a black outline and a soft shadow, near the bottom, sized for 1080p. **No style** is plain white Arial, so the player chooses the look. ASS and SSA files keep their own styles.
- **Frame rate:** MicroDVD counts in frames, so it uses the open film's frame rate unless you choose one.
- **What's lost is shown.** Going from ASS to a simpler format, the Result column says in amber what was left out (positions, colours and fonts, karaoke).
- New files are saved as UTF-8. Older files in Western European encodings are read correctly.

## Manual Timing Adjustments (the Timing Workspace until 2 Nov 2026)

**Basic Linear Time Shift** (4 Nov 2026, worded as in Little Freddy): the Timing card says what it does. It moves every line earlier or later by the same amount, and Find Timing works the amount out from the film's speech. Directly under that, in bold orange, a link reads "For more complex timing operations, use Advanced Timing Adjustments", and clicking it goes there. On a short screen (Adrian's 1376×750) the description and that link give way, so Find Timing stays in view. Then the heading shows the description on hover, and a short **Complex? Advanced Timing ▸** link sits beside it.

1. **Open a film and an SRT file.** File menu, the Open buttons, or drop them on the preview.
   - **A film with its own subtitles** (an English text track inside an MKV or MP4) shows them straight away, with no SRT needed. The Files card says "In the film: English". It takes a few seconds for a clip, and about 15–20 s for a whole film.
   - An SRT you open always takes the place of the film's own subtitles.
   - Until 31 Oct 2026 the film's own subtitles could fail to show now and then, with no message (and Save Film could stay "busy"). Both now report back through the app's own queue.
   - **Opening another film** (Open or drop) clears the last film's subtitles, so the new film's own show. An SRT opened before any film stays, for the film you open next.
   - Blu-ray and DVD subtitle tracks are pictures, not text, so they can't be used. The app says so.
   - **A damaged SRT says so** (2 Nov 2026): when at least 3 lines, and 30% of them, have lost their words (mostly `�` or `???`), a warning names the file and how many lines, and suggests another SRT or Whisper. The file still opens. April Love's `...YIFY-en.srt` had nothing but `�` in 1,302 of its 1,306 lines (spoilt before it was downloaded, probably saved in the wrong character set), and its timing matched the film nowhere either. The Developer Log records the count (`damaged_lines`).
   - **A film that already has subtitles says so** (2 Nov 2026), in a message as it opens, listing each track (language and kind: text, Blu-ray or DVD pictures, TV captions inside the picture). Adrian adds subtitles to films that don't have them, and The Best Years Of Our Lives, which has an English track, was opened by mistake: only the Timing card's small note said so, and that card is hidden in Automatic Timing Adjustments. Subtitles burned into the picture itself can't be detected.
2. **Watch the subtitles over the picture.** Play with sound, step, or jump to the previous or next line.
   - The preview sits on Little Freddy's pale checkerboard, so the film's black edges stand out.
   - Under the picture, in larger letters: **CURRENT CAPTION: Line 1,561** (bold orange; NEXT CAPTION between lines), its times in green and its words in yellow. Long words are cut to fit.
3. **Fix the timing:**
   - **Jog wheel:** drag it left for earlier, right for later (10 ms a pixel). Hold **Shift** for fine (1 ms a pixel) or **Ctrl** for fast (100 ms a pixel). The mouse wheel over it turns 100 ms a click (10 ms with Shift).
   - **Nudge:** −1 s, −100 ms, −50 ms, +50 ms, +100 ms, +1 s (±2 s were swapped for ±50 ms, 31 Oct 2026). The wheel turns to show the nudge.
   - The nudge, Reset, Find Timing and Abort buttons are Adrian's **Pale Blue Buttons** (`ARTWORK\Pale Blue Buttons\`, one PNG per button, words drawn in). They brighten under the mouse, darken and sink when pressed, and turn dim grey when they can't be used. If a picture is missing, the app draws a plain button instead.
   - **Reset to Zero:** back to the times in the file.
   - **Find Timing:** listens to the film's speech and moves the lines to match (up to a minute either way).
     - On 5.1 and 7.1 films it listens mostly to the centre channel, where the talking is, as Whisper's Dialogue focus does. Mixing all six channels let the music bury the speech: the 5.1 Back to the Future gave no clear match until this.
     - It needs a whole film, or at least a long stretch of one. On a 5-minute clip there's too little talking for it to be sure.
4. **Save** (its own card, bottom right, always on screen):
   - What was saved shows in the Save card, just above its buttons, in big bold green (2 Nov 2026; it was a small note under Find Timing). It goes as soon as the timing changes, as the file no longer matches. Save Film's progress bar and any error show there too.
   - **The save buttons** (2 Nov 2026) are named **Save as a New SRT** and **Save Video with Embedded SRT** (they were Save SRT and Save Film), one above the other, in every timing workspace and in the File menu. Like Apply Correction, each is **orange** until the timing as it is now has been saved that way, then **green with a tick** ("✓ Saved as a New SRT", "✓ Video Saved with Embedded SRT"). Any change to the timing (a nudge, a drift correction, a single-line edit) turns it orange again, and undoing back to the saved timing turns it green again. Other subtitles start orange. The Cross-check's **Save Corrected SRT** does the same.
   - **Save as a New SRT** (Save SRT until 2 Nov 2026): a new SRT with the timing applied, named `<name> [Drift re-Timed].srt` when a drift correction is on the lines and `<name> [Sync re-Timed].srt` otherwise, whichever workspace it's saved from (2 Nov 2026; it was `<name> Timed.srt`, then named by the workspace). A tag already on the name is replaced, not added to. The original file isn't changed. With the film's own subtitles, it's named after the film and saved beside it.
   - **Save Video with Embedded SRT** (Save Film until 2 Nov 2026): a copy of the film with the subtitles inside it as an English track, switched on by default, with the timing applied.

   **More about Save Video with Embedded SRT:**
   - Play stops first (2 Nov 2026), as it reads the same film the copy is made from.
   - **While it saves, a large spinner shows over the middle of the window** (2 Nov 2026), whichever workspace is in front: a turning ring, "Saving the film...", the file's name and the time taken so far. It goes when the save finishes.
   - Named with `[SBT]` added to the end by default, beside the film: `Heaven Can Wait - (1943) [r].mp4` → `Heaven Can Wait - (1943) [r] [SBT].mp4` (the tag was `[SubsToolBox]` until 10 Nov 2026). The film itself isn't changed.
   - **Saving a `[SBT]` film again, or one still named `[SubsToolBox]`** (Adrian, 7 Nov 2026): it keeps its name instead of getting a second tag (it was `... [SubsToolBox] [SubsToolBox].mp4`), and the file dialog asks to replace it. The new copy is made beside it as `.part` and swapped in only once it's complete, so a failed or aborted save leaves the old one as it was. If the film is still being read after a few seconds, the old one stays and the new copy is kept as `... [SBT] (new).mp4`. Films without the tag are never replaced.
   - The picture and sound are copied, not re-encoded, so it's quick: 7 s for the whole of Guess Who's Coming to Dinner (2 GB).
   - Any subtitle tracks the film had are left out, so the new one is the only one.
   - The film keeps its own kind where it can hold text subtitles: MP4, M4V and MOV (MP4's own text format), MKV (SRT) and WebM (WebVTT). The others (AVI, WMV, MXF, TS, M2TS) can't, so they're saved as MKV, which takes any picture and sound.

## Advanced Timing Adjustments (2 Nov 2026)

For timing single lines precisely, like DaVinci Resolve's subtitle track: after the whole file has been put in time (Automatic or Manual Timing Adjustments), the odd line that comes in early, hangs on too long or covers two speakers is put right here. Subtitles only: the film is never changed. It shares the preview with the other two timing workspaces (Play carries on between them), with the **caption timeline** under the picture and the **caption list** on the right. The timeline is in `toolbox_timeline.py`.

**The caption timeline**
- A time ruler, the **caption track** (a block a line, showing its words and its number), and the film's **waveform** under it. The line at the playhead is outlined in orange, the chosen line is bright blue, and lines over 20 characters a second are amber.
- **Speech** is shaded green behind the waveform (Show speech), from the same speech rhythm Measure Drift uses (`toolbox_drift.speech_rhythm`).
- The sound is read once a film, in the background (about 5 s for the waveform of Autumn Leaves, 102 minutes, then 10–15 s for the speech), and kept in the Windows temp folder (`Subtitle Toolbox\Waveforms`), so it opens at once the next time. If Measure Drift has already listened to the film, its speech is used; and once the timeline has read it, Measure Drift doesn't need to listen again (0.7 s instead of about 20 s on Autumn Leaves). 5.1 films are heard mostly in the centre channel, as everywhere else.
- **Zoom** with the mouse wheel (about the mouse) or the Zoom slider, from the whole film down to a tenth of a second (60 pixels a tenth). **Whole Film** zooms right out. **Shift+wheel** or the scrollbar scrolls. While the film plays, the view turns the page with the playhead.
- **The playhead** goes both ways: click or drag on the ruler or the waveform to move the preview there; move the preview (Play, the slider, the step buttons, the list) and the timeline follows.

**Editing**
- **Drag a block** to move the line; **drag its left or right edge** to change its start or end. A line never runs over its neighbours: it stops where the next one starts (lines that already overlap in the file are left as they are, not pushed apart). The shortest a line can be made is a tenth of a second.
- **Snap** (on by default): a dragged edge snaps to where speech starts or stops and to the playhead, when within 8 pixels of one. A yellow dashed line shows the snap.
- **Ripple** (off by default): moving a line, or its end, moves every line after it by the same amount, keeping the gaps. **R** turns it on and off (4 Nov 2026); the note under the tools says which.
- **Delete or Backspace** (4 Nov 2026): **Delete** (the key or the button) deletes the line and pulls every line after it earlier, so the next one starts where the deleted one started. **Backspace** deletes it and leaves every other line's time alone. With several runs of lines chosen, each gap is closed. Undo brings it all back.
- **The Chosen Line card:** Move the line −100 ms, −1 frame, +1 frame, +100 ms; Start and End a frame earlier or later; **At Playhead** sets its start (I) or end (O) where the playhead is, the quickest way to time a line by ear: play, pause where the speech starts, press I. **In** and **Out** can be typed (e.g. `0:03:19,120` or `199.12`) and set with Enter.
- **Split Words** (Ctrl+B): the line at the playhead in two there (or the chosen line in the middle). A line of two rows splits between them; one row splits its words in proportion. Italics or a font round the whole line go on both halves.
- **Split** (10 Nov 2026), for a caption that's missing: the line becomes two copies of itself with the same words, each half as long. **Right-click a line on the timeline**, or press **S** or **Insert** with the mouse over one; with the mouse elsewhere, S, Insert or the Split button splits the chosen line in half. Then correct the words in the Subtitle Editor, and drag the edges if the halves shouldn't be equal. Each half needs a tenth of a second.
- **Merge Next** (Ctrl+M): the chosen line and the next as one, from the first's start to the second's end.
- **Delete** (the Delete key, 3 Nov 2026): the chosen line goes, or every line chosen. For a scene missing from this cut of the film: its lines go, so the rest can be lined up. **Choose several** with **Ctrl+click** (add a line, or take it away) or **Shift+click** (every line from the chosen one to it), in the list or on the timeline. Lines chosen together are lighter blue on the timeline, with a pale edge, and the Chosen Line card says how many ("LINE 15 OF 96 · 5 CHOSEN"). The times of the lines left aren't changed. Undo brings them all back in one step. At least one line has to stay. The note says which went, e.g. "5 lines deleted (31-34, 41)", and so does the Developer Log.
- **Undo / Redo** (Ctrl+Z, Ctrl+Y or Ctrl+Shift+Z): every change, up to 300; a whole drag is one step.

**The caption list** (right): #, In, Out, Dur(ation), CPS (characters a second, spaces counted; over 20 is amber, and the count of them is shown above) and the words. Choosing a line there chooses it on the timeline and takes the preview to its start (unless it's already on the line); clicking a block does the same the other way. **◀ Prev / Next ▶** and the `[` `]` keys step through the lines. Double-click In or Out to type a time.

**Saving and the other workspaces**
- The edits change the lines themselves, so Manual and Automatic Timing Adjustments, Save SRT and Save Film all see them. Times on screen include the nudges' offset, as everywhere else.
- **Save SRT** names the file `<name> [Fine re-Timed].srt` when lines have been timed here (else `[Drift re-Timed]` or `[Sync re-Timed]`, as before); an earlier tag on the name is replaced. Since 0.4, **`[Super-Fine re-Timed]`** once Fine Timing (Whisper) has been applied (Adrian, 6 Nov 2026: he named Serendipity's that way by hand, then chose the hyphen); Undo Fine Timing takes it back to the plain name. **A file saved again unchanged keeps its own tag** (6 Nov 2026: Serendipity's `[Super Fine re-Timed]`, opened and saved, came out `... [Super Fine re-Timed] [Sync re-Timed]`): the strongest of its tags, Edited, Super-Fine, Fine, Drift, then Sync.
- The "Not saved yet" note and the warnings on opening other subtitles, another film, Close Project and closing the app count these edits too ("with 3 changes to single lines").
- **With a drift correction:** lines timed here before Apply Correction go through it, and stay when it's undone. Lines timed here *after* applying it are lost if it's applied again or undone, so it asks first. Applying or undoing clears the undo list.
- Every edit and save is in the Developer Log ("fine timing": which edit, the line, its times before and after, ripple), and Save SRT records its tag.

Tested on Autumn Leaves (1956) with `DRIFT TESTING\Test subtitles\Autumn Leaves own.srt` by `DRIFT TESTING\Test scripts\drive_advanced.py` (45 checks: moves, edges, snap, ripple, split, merge, undo, typing, saving, the other workspaces, drift correction).

## Automatic Timing Adjustments (the Drift Workspace, 2 Nov 2026)

For subtitles that start in time but drift further out as the film goes on, usually because they were timed for a copy at another frame rate. Moving every line by the same amount can't fix that: the times have to be stretched. It follows Adrian's document `DOCS\Correcting frame-rate mismatch on Subtitle Files.pdf`. The maths is in `toolbox_drift.py`.

It uses the film and subtitles open in Manual Timing Adjustments, with the same preview (smaller, so the tools get the room), the error chart under the picture, and its own column on the right. Play carries on when you switch between the two.

**The step numbers** (Adrian, 3 Nov 2026; 7 since 0.4): yellow circles 1 to 7 beside Browse Video File, Browse SRT Subtitle File, Measure Drift, Apply Correction, Fine Timing (Whisper), Save as a New SRT and Save Video with Embedded SRT. Fine Timing is skipped when Whisper isn't installed, or once the SRT is saved without it. The step to do next pulses (one beat a second), the steps already done stay yellow, and the ones still to come are greyed. The step is worked out from what's open, measured, applied and saved, so the pulse goes back a step if you open other subtitles, undo the correction, or change the timing after saving. If the fit finds nothing to correct, step 4 is skipped. When all are done, nothing pulses. The test is `DRIFT TESTING\Test scripts\drive_steps.py`.

1. **Measure Drift** listens to the film's speech and matches the lines to it one stretch of the film at a time (a twentieth of the film, 2 to 5 minutes each; 5 minutes followed uneven drift best). Each stretch that matches becomes a **reference point**: where that moment in the file really is in the film.
   - About 10–60 s the first time for a whole film; the speech is kept, so measuring again is quick.
   - It first tries the whole film at each known frame-rate ratio, so even a 4% PAL drift (4 minutes by the end) is found.
   - 5.1 films are listened to mostly in the centre channel, as Find Timing does.
   - **A second look** (2 Nov 2026): a stretch that doesn't match clearly is searched again, only within 3 s of where its neighbours say it belongs, and kept as a weak point if that spot still stands out. On Autumn Leaves (1956), where music runs under much of the talking, this took it from 5 points to 10. **When nothing at all is clear** (8 Nov 2026): the second look needs neighbours to guess from, so a film where no stretch matched clearly got no points at all, and the chart said "nowhere in the film". Now, if the whole film's best shift stands at least 4 spreads above the average (`STANDOUT`), even with a broad peak that isn't "clear", that shift is every stretch's guess. The Golden Voyage of Sinbad (1973), its lines in time but under a loud score and effects, stood 4.6 spreads out at -0.4 s with no stretch passing; it now gets 13 weak points and reads "In sync". The films whose lines really don't match (April Love ×4, Oklahoma!, Any Human Heart) stand at most 3.2 spreads out, so they still get none. Over all 104 logged films only Sinbad changed. `Test scripts\sinbad_measure_test.py` runs it in the app.
   - **When nothing matches** (2 Nov 2026): if Measure Drift finds no stretch of the film where the lines match the speech, the chart says so in amber (the subtitles may be for another cut, damaged, or the film mostly music) instead of the usual "Measure Drift, or add points" message, which made it look as if it hadn't run. The Correction card says the same.
2. **Your own points:** go to a line, nudge it (the buttons in the column, or Manual Timing Adjustments's) until it's in time, then **Add Point at the Playhead**. Your points count twice as much as the speech's. One of yours per line.
   - Click a point (in the list or on the chart) to go to its line in the film. **On / Off** (beside the list's heading) (or double-click, or Space) leaves a point out of the fit; **Delete** removes it.
   - **More room for the list** (Adrian, 7 Nov 2026: on a 1080 screen it was down to one row, or none): the intro is now in Measure Drift's tooltip and the "Your own point" hint in Add Point's; Add Point is on the nudges' row, On / Off and Delete beside the list's heading, and Save as a New SRT and Save Video share a row. The list went from 0 to about 5 rows (69 to 157 px) on Seventh Heaven at 1920×1009 (`Test scripts\drift_layout.py`). The old intro and hint can also be read from an ⓘ beside the Drift Correction title, and the Correction title has one explaining steps 4 to 7 (`Test scripts\card_info_shot.py`).
   - **Apply Correction after Fine Timing asks first** (Adrian, 7 Nov 2026, Charade): with no correction on the lines, Apply after Fine Timing used the Fine-Timed lines as its starting point and moved every line by the fit measured before Fine Timing (+0.204 s), with no question, and dropped the Fine Timing mark (so the SRT was tagged [Fine re-Timed], not [Super-Fine re-Timed]). Now `_ok_after_fine_timing` explains and asks (default No, giving the typical shift), and `_drift_ready_to_save` no longer offers to apply a fit once Fine Timing is on the lines. Charade's own fix: every line -0.200 s (Manual Timing, -100 ms twice), then save both again. `Test scripts\fine_guard_test.py`.
   - **The help's screenshots use a fake film** (Adrian, 7 Nov 2026: no frames or lines from real films, before the help goes on the web). `FAKE MOVIE SCENES\make_matinee.py` builds *Saturday Matinee (1954)* in `TEST VIDEO\`: 30 minutes of Adrian's AI-made scenes (beach, noir, western, rom-com, ballroom, swashbuckler; 150 s each, 25 fps), 216 made-up lines (`matinee_script.py`) spoken by Windows' own voices, and two SRTs: `-en.srt`, timed for a 23.976 fps copy and 0.6 s late (Measure Drift: frame-rate mismatch, 16 points, 0.6 s to 77.5 s late), and `[true timing].srt` beside the script. `HELP\make_help_shots.py` now takes every shot with it, plus `automatic_after.jpg`; the old The Way picture (a real frame, v0.1) is no longer used. The Whisper log is cleared before its shot (it names the user's folders).
   - **File > Open Recent** (Adrian, 7 Nov 2026): the last ten projects, a film with its SRT, kept in settings.json as `recent`. Opening a film or subtitles adds or updates an entry; every SRT saved becomes the entry's SRT (Adrian deletes the downloaded SRT and moves the finished one to an archive folder); a saved [SBT] film is its own entry, with no SRT (it has them inside). A missing SRT is looked for by name beside the film and in the other recent SRTs' folders; anything still missing is marked "not found" in the menu and explained, with Find it or take it off the list. No "this film has subtitles" message on top when an SRT was expected. `Test scripts\recent_test.py`.
   - **Next step box under the chart** (Adrian, 7 Nov 2026, Shakespeare in Love: corrected from 5 minutes to tenths, and nothing said whether Fine Timing was worth it): `td.advice()` judges each stretch the fit uses, once applied. Under 0.3 s everywhere: save (green). 0.3 to 1 s: Fine Timing, naming where (blue; Advanced Timing without Whisper). Over 1 s: look closer (amber, suggesting Uneven if irregular). With Uneven applied: check the preview (amber), as the points can't tell. Before applying: Apply Correction. Adds a reminder when part of the film had no points. It's under the chart, not in the side column, because there it cut the reference points list to 1-2 rows (it keeps 5-6). `Test scripts
ext_step_shot.py`.
   - **After Save Video, an offer to fine-tune** (Adrian, 7 Nov 2026): a styled window of the Toolbox's own (not a plain message box): "✓ Video saved", the file's name, and a boxed "Still a few lines out?" pointing to Advanced Timing Adjustments, with **Done** (blue, Enter; it was Go until Adrian asked, 7 Nov 2026) and Go to Advanced Timing. Not shown when saving from Advanced Timing itself. `Test scriptsdvanced_offer_shot.py`.
   - **The chart's scale ignores stray points** (Adrian, 7 Nov 2026): on Sister Act one point left out of the fit, 115 s out, made the chart 0 to +120 s and flattened the twelve good points. The scale now comes from the points the fit uses; a left-out point beyond it is pinned at the edge with an arrow and its value (`↑ +115.7 s`).
   - **Chart gallery in the help** (Adrian, 7 Nov 2026): a Help > Contents section, "Chart gallery: kinds of alignment", with one real chart for each kind: in sync (Double Indemnity), constant offset (Charade), frame-rate only (The Best Exotic Marigold Hotel), mostly an offset with slight drift (Same Time Next Year), a step where a scene is missing (Battle of Britain), frame rate and a step (Seventh Heaven) and wandering (The Bells of St Mary's). `Test scripts\chart_gallery.py` replays each measurement from the Developer Log (its subtitle copy, speech and points; no film needed) in a test copy and saves the charts to `HELP\images\chart_*.jpg`.
3. **The fit:** film time = a + b × file time, the best straight line through the points that are on (least squares). Then it names the cause:
   - **In sync** (nothing to correct; under 0.15 s, as the speech matching runs about 0.1 s early).
   - **Constant offset** (less than half a second of drift over the film).
   - **Frame-rate mismatch:** b lands on a known ratio (25/23.976, 25/24, 24/23.976, 29.97/25, either way round), and the exact ratio is used. It never assumes this: b is worked out from the points first.
   - **Frame-rate mismatch, with a little extra drift** (2 Nov 2026): b is within 0.1% of a known ratio, but the exact ratio fits clearly worse (it leaves a slope of its own). The measured b is used, so the extra is corrected too. The Sting's #3 SRT: ×1.042830 against PAL's ×1.042709, an extra 0.9 s over the film.
   - **Nearly in sync: slight drift** (2 Nov 2026): less than a second of drift over the whole film; correcting it is optional. The Sting's #1 SRT: 0.6 s over 2 hours 9 minutes.
   - **Slight drift** and **Mostly an offset, with slight drift** (7 Nov 2026): a slight drift can sit on a big offset. Adrian's film drifted only 0.7 s, but every line was 1.2 to 1.9 s early, and it was called "Nearly in sync ... correcting it is optional". Now the error at each end decides: under 0.5 s at both ends is Nearly in sync; both ends out the same way by 0.3 s or more is Mostly an offset (correct it); anything between is Slight drift (worth correcting).
   - **Progressive drift:** b isn't a frame-rate ratio, and drifts a second or more over the film.
   - **Jumps** (a scene cut from one copy): up to three, each with two points on both sides, at least half a second, and making the fit at least twice as close. Each part gets its own offset (re-measured from its own lines) with the same b, and the jump is placed between the two lines where the speech says it is.
   - **A scene missing from this film** (2 Nov 2026): a jump where the later lines move *earlier* means the film lacks a scene the subtitles have. Moving those lines would put them on top of other dialogue, so they're found and left out instead: after the cut, a line can't land on film time the part before it already uses. The number of lines is reliable; their exact place can be a few lines out, because two groups of lines can fit the same talking about equally. **One point of your own on the first line after the gap makes it exact.** Applying says how many lines were left out; Undo brings them back.
   - **The ends are measured too** (2 Nov 2026): a stretch at the start or end that doesn't match where its neighbour says is searched widely, and kept as a point if its lines hold far more speech at the new place. It may stand alone on its side of a jump. At the end, it isn't used if the cut it implies would remove its own lines (Autumn Leaves' closing song gave a false cut this way). At the start the same check runs the other way (8 Nov 2026): the cut must fit before the next point's lines, and most of the stretch's lines, at least 8, must be left. Nor is a match kept that lands at the very limit of the search (120 s), as that's no peak. Show Boat (1951), The Dish (2000) and Paul (2011) all had a false opening match at exactly +120 s, which made a 2-minute "missing scene" (Show Boat, The Dish) or bent the whole fit (Paul, now found as 23.976/25 with two cuts). Dr Jekyll's real cut is still found. `Test scripts\start_edge_regression.py` re-measures every film in the Developer Log with the old and new module: only those films changed.
   - **No points at the start, the end, or for a long stretch in the middle** (over 15 minutes, or 15% of the film; the middle added 2 Nov 2026 for The Spirit of St. Louis's 35 minutes): if the first or last 5 minutes of lines (or a tenth of the film) have no points, it says so: if the captions line up in one part of the film but not another, the film may have had a scene cut out.
   - **Irregular:** the points don't follow the lines well; it says so, and suggests Uneven. **But when most points are weak and their scatter has no pattern** (neighbouring points don't agree), it says the scatter is most likely the measuring's and to keep the straight line (2 Nov 2026: The Spirit of St. Louis, 16 of 17 points weak; following them would copy the noise into the subtitles). Autumn Leaves' scatter does have a pattern (a real wander, shown by Whisper), so it still suggests Uneven.
   - **The drift is: Steady or Uneven** (2 Nov 2026; named "Correct with: Straight line or Follow the points" until 8 Nov 2026). *Steady* is the straight line: it suits a frame-rate mismatch, a steady drift or an offset, as it smooths out the measuring's noise. *Uneven* meets each point exactly and changes evenly between them (keeping each end point's distance from the line beyond the first and last), for drift that wanders. On clean drift it's a little worse than the straight line (up to 0.5 s against 0.3 s), so Steady stays the default.
   - **Why the rename** (Adrian, 8 Nov 2026): the panel holds a lot of information and most people go by the labels. "Follow the points" sounded like a finer correction, and was taken for an alternative to Fine Timing (Whisper); and with it applied the After chart is flat by design, which looked like a perfect result. The names now say what the chart shows, not the maths. A note beside the buttons (`td.uneven_suits()`: Irregular, and not the weak-scatter case) says which suits the film. With Uneven applied, the detail text and the After correction hover say the flat chart proves nothing, and `td.advice()` asks for a check in the preview instead of judging from the points (it used to say "within 0.00 s: save").
   - Points far from every fit are left out, and shown as "left out". A **lone stray point** is left out first (2 Nov 2026): one that, left out, makes the fit at least 3 times closer and then misses by 8 times its typical error. On The Awful Truth #1, one point 25 s off had bent the line into a meaningless "Progressive drift"; it now reads "Constant offset, 13.3 s", as the other 7 points said. **A second look once the slope is settled** (8 Nov 2026): each point is judged against its part's median, not the fitted line, and left out if it's more than 0.6 s (and 5 times the typical spread) from it. On Show Boat two weak matches in songs, 0.8 s out of 11 points, had pulled the line so far towards them that every point looked scattered and they stayed in (0.73 s against a limit of 0.74); the line moved 0.13 s. Over all 102 logged films only Show Boat and Amadeus changed (one weak point 1.8 s out, now left out; the line moves 0.06 s).
   - **"The points don't agree: no correction to trust"** (8 Nov 2026, Spellbound: Adrian tried six SRTs). A fit is marked `unsure`, Apply stays off and the next-step box says "Try another SRT", when either: (1) it has jumps and fewer than 2 points to spare beyond what it fits (each part's offset, and the slope if measured, takes one). The CRTRN SRT, for another cut, gave 4 weak points minutes apart; two were end points, allowed to stand alone across a jump, so 3 parts and a slope met all 4 exactly and it read "Progressive drift, with a scene missing ... within 0.00 s". Or (2) the points are typically more than 3 s from the fit (`UNSURE_SCATTER`): the RARBG and AMIABLE SRTs scattered by 42 and 47 s and were called "Progressive drift" with "the scatter is most likely the measuring's". Over 113 logged films the right SRTs scatter by 0.65 s at most, and only those three Spellbound SRTs changed; Dr Jekyll's real cut (17 points) is still found. `Test scripts\drift_unsure_test.py` runs the CRTRN case in the app.
   - **Lines missing from part of the film** (added 2 Nov 2026): when the lines start late, stop early, or leave a hole in the middle (over 4 minutes, or 8% of the film), it says so and shades that stretch amber on the chart as "no lines". This shows as soon as a film and its subtitles are open, before measuring. It doesn't guess whether there's talking there (the speech rhythm can't tell talking in short bursts from music), so it asks you to play that part. Found on Abbott and Costello Meet Frankenstein: the SRT (in `DOCS`, and the RARBG copy beside the film) is in time to 0.1 s but stops mid-sentence at 1:05:41 of a 1:22:48 film, likely the first of two CD parts. Automatic Timing Adjustments says "In time, but part of the film has no lines" and offers nothing to apply.
4. **The chart:** film time across, the error up. *Before correction*: how late (+) or early the lines in the file are, with the fit in green and jumps as red dashed lines. *After correction*: how far each point is from the fit, which is what the correction leaves. The orange line is the playhead; click to go there. The chart is never zoomed closer than ±1 s, so a small drift looks small (2 Nov 2026: The Sting #1's 0.6 s once filled the chart and looked steep).
   - **It turns by itself** (4 Nov 2026): to *Before correction* when Measure Drift finishes, and to *After correction* when the correction is applied. In *After correction* the chart's background is a very deep green, #001c0c (Before keeps the deep blue), so the switch is seen. The buttons still switch it by hand.
5. **Apply Correction** moves every line onto the fit (the file isn't changed). The button is **orange** until the correction is on the lines, then **green, "✓ Correction Applied"** (2 Nov 2026). It turns orange again whenever that's no longer so: other subtitles opened, Close Project (Ctrl+W), Undo, or a new measurement that changes the fit. **Save SRT and Save Film are both in the Drift column too** (2 Nov 2026), so a film can be measured, corrected and saved without going back to Manual Timing Adjustments; Save Film there also offers to apply an unapplied fit first, and reports in the column. The nudges' offset goes back to zero, as the fit includes it. Check it in the preview, then **Save SRT**. **Undo Correction** goes back to the times in the file. Close, Open and Close Project ask first if a correction hasn't been saved. **Save SRT (or Ctrl+S) in Automatic Timing Adjustments asks first if the fit isn't applied** (2 Nov 2026): Yes applies it and saves, No saves the times as they are, Cancel saves nothing. The Way's first corrected SRT came out unchanged because Save was pressed straight after Measure Drift.

### A cut longer than the search (0.5, 9 Nov 2026)

Chalk N Duster's copy lacks 3 minutes, 15 minutes in. Each stretch was only searched 120 s either way, so everything after the cut failed, and two weak points (which are only looked for close to their neighbours) drew a tidy but wrong straight line, about 3 minutes out from there on. Widening the search for every film wasn't safe (at 200 s The Butler gained a false missing scene and The Bishop's Wife lost "In sync"). So `toolbox_drift.rescue` runs only for 4 or more stretches in a row that all failed: it searches them as one group 600 s either way, and keeps the answer only if at least 3 of them, and a third of the run, then match on their own near it. Bench: 3 of 137 differ, all Spellbound's wrong SRTs, still "no correction to trust". Chalk N Duster now gives 24 fps to 25 fps, 34 lines missing and an 8 s jump at 1:16:43. The chart's "missing scene" marker now sits where the part before it ends (0:15:21 here), and the next part's line starts there, instead of 3 minutes earlier on that part's timing.

### Nudge before Fine Timing (0.5, 9 Nov 2026)

Adrian's Chalk N Duster and Chitty Chitty Bang Bang each needed a small hand nudge after the correction (+0.12 s, −0.2 s). The advice under the chart now says to nudge first wherever it offers Fine Timing (`toolbox_drift.NUDGE_FIRST`). Apply Correction sets the nudge to zero, so it comes after that. Fine Timing allows for it, and puts the lines it hears on their first word, so a nudge afterwards would pull them off again.

### A fit with no correction to trust stays that way (0.5, 9 Nov 2026)

Two routes let a wrong SRT's fit through, found in the code review of the timing code. Uneven lost the "no correction to trust" flag, and it stays on for the next film, so a wrong SRT could look trusted with no click at all (`toolbox_drift.following` now copies `unsure` and `used`). And Save's "Apply the correction, then save?" offered an untrusted fit that Apply Correction had greyed out: Yes moved the lines of the three Spellbound SRTs by a median of 92 to 188 s. Now Save doesn't ask about such a fit and the lines keep the file's times. If an earlier correction is already on the lines, it says the latest fit won't be used and asks OK or Cancel. The test is `DRIFT TESTING\Test scripts\drift_v05_fixes_test.py`.

**The search's limit, and a lone point** (9 Nov 2026). The Pennies From Heaven (1981) SRT got a trusted "Constant offset" of exactly +30.0 s, from one point out of 1,641 lines: that's `WINDOW_REACH`, the end of the search, and the "offset" moved when the limit was changed. Two checks now. A best at the very end of a checked search counts as no match (`Speech.best`). And a single point can't be checked against anything, so when it's all Measure Drift found and it covers under a quarter of the lines (`ONE_POINT_SHARE`), the heading reads "Only one point found: no correction to trust". A point of your own stays trusted, and so does one left on after switching the others off. A short clip is one stretch anyway, so it passes the quarter test: The Court Jester's 5-minute clip has 30 of 97 lines in its point, against 85 of 1,641 for Pennies. Bench: 2 of 137 cases change, Pennies (now 4 scattered points, "Try another SRT") and the Spellbound CRTRN SRT (still not trusted, now the one-point wording).

### Measure Drift settles on the lines' first second (0.4, 6 Nov 2026)

Measure Drift matched each line's whole span to the speech. A line stays on screen after its speech ends, so the correction came out early: against the lines Adrian had placed by hand in 7 films (Charade, Serendipity, Catch Me If You Can, Rebecca, The English Patient, Paul, Captains Courageous), the lines sat **0.29 s early** on the median. Now the whole lines still find where the lines belong and the shape of the drift (offset, stretch, cuts), and then every point is moved by one amount: the median of how far each would move for its lines' **first second** to fit the speech best (`toolbox_drift.REFINE_HEAD = 1.0`, set by 0.4; the module's default leaves 0.3 as it was). Against his lines the median is now **+0.04 s**. Re-run on all 82 films in the Developer Log: lines move later by 0.14 s on the median, no film's slope, cuts or frame-rate verdict changes, and some flip between "In sync" and "Constant offset" because they really do move. Tests: `drift_bias_test.py`, `drift_refine_regression.py`.

**Measure Drift starts again when its first fit is poor** (20 Nov 2026, v0.9). Narnia's first Measure Drift gave 6.9 s of scatter; after Adrian moved three lines it came out clean at 0.15 s. Replayed from the Developer Log (speech .npy + SRT copy), the cause was the whole-film test: it picked the right frame-rate ratio but a false starting shift of -31 s (the real one is about 0). Each stretch is searched only 30 s either side of the one before, so the first stretches missed and the rest followed them. `toolbox_drift.measure_best` runs `measure` as before; only if the fit is irregular, "no correction to trust", or empty, it runs the whole measurement again from the start at each known ratio and at none, each from a shift of 0 (`measure(..., force=(b, shift))`), and keeps the cheapest fit that is not irregular or unsure and has at least 3 points (cost: scatter, plus 0.1 s per jump, plus 1 s if a jump rests on a part with fewer than 2 points: the first v0.9 build picked a made-up jump at 14 minutes for Narnia, to explain one bad first point, over the plain straight line). A good first fit is left alone, and a note under the status line says when it retried (the Developer Log's `measure drift` entry has it as `retried`). Over the 275 films in the Developer Log, 269 are identical and 6 changed: Narnia (a plain frame-rate line, no jump), Funny Girl (both SRTs, which now agree on one constant offset), David Copperfield, and the Spellbound RARBG and AMIABLE SRTs. Those two had been called "no correction to trust"; against Adrian's hand-timed Spellbound (the DivXForever SRT, 8 Nov) the RARBG one was 63 s out on the median before and is now 0.20 s out (90% within 0.5 s), so they were usable all along. Not fixed by this: The Old Curiosity Shop (no speech match at any ratio), The Quiet Man and The Last Days of Dolwyn (genuinely uneven). Test: `Test scripts\drift_retry_regression.py`.

**Measure Drift again after a correction and Fine Timing** (20 Nov 2026). Measure Drift always measures the lines as they are in the file (`_drift_cues`), so measuring again after Apply Correction and Fine Timing shows the first chart again and, until now, "Next: Apply Correction (4)", which looked as if the work was lost. It isn't, and applying would rebuild the lines from the file's times and undo Fine Timing (the app asks first, No by default). Now `toolbox_drift.advice(..., correction_on)` says "Already corrected: save (6 or 7)" and why, and the line under the chart no longer says "Apply again to use it" when Fine Timing is on the lines. Adrian's call, the same day: **Measure Drift is greyed out once Whisper Fine Timing is on the lines** (the button, its menu item, and `_measure_drift` itself), because it can only measure the file's own times and showing that after the work was done only confused. Undo Fine Timing turns it back on. The button's tooltip says so.

### Fine Timing (Whisper), step 5 (0.4, 6 Nov 2026)

The deeper level after the drift correction. Measure Drift puts the lines right on the whole but leaves each a few tenths out, which Adrian was fixing line by line in Advanced Timing Adjustments (hundreds of drags a film). **Fine Timing (Whisper)** has Whisper listen to the whole film, matches each line's words, in order, to the words it heard, and moves the line onto the moment its first word is spoken (plus 0.20 s: where Adrian puts a line after Whisper's time for its first word; 0.21-0.28 s on the lines he dragged in three films, 0.17 s on all 369 lines of his partial Charade). Lines Whisper didn't hear move as the heard lines around them did; sound descriptions ("[traffic noise]", "♪ ... ♪") likewise. Each line keeps its length, none moves past another, and a line that would run into the next ends 2 frames before it.

- **A deeper analysis, said so first** (Adrian, 6 Nov 2026): a dialogue says what it does and roughly how long (about a minute for every 10 minutes of film with a graphics card: Charade, 1 h 53 min, took 5-11 minutes with 'small' on the GTX 1070), with the Whisper settings it will use; then the big spinner, the status line and **Abort**. Nothing changes until it's finished. A second run on the same film doesn't listen again.
- **It uses the Whisper Workspace's settings:** model, language, surround and clean-up, CPU use. It works with or without a drift correction (a film that's in sync on the whole can still be fine-timed).
- **Saved as `<name> [Super-Fine re-Timed].srt`** (Adrian, 6 Nov 2026), so the file's name says how it was timed.
- **Undo Fine Timing** puts every line back in one go, while Fine Timing is the last change; it's also one Ctrl+Z, like a single-line edit. Applying or undoing the drift correction afterwards asks first, as for single-line edits.
- **The chart** (*After correction*) shows each line Whisper heard as a small teal dot: how far out it was before Fine Timing moved it.
- **Said plainly that it's done** (Adrian, 7 Nov 2026: the 9 pt note in the chart's corner was easy to miss and, with *Before / After correction* beside it, looked like something still to apply). The chart now says, in large letters in a box, **"✓ Fine Timing applied: 1,341 lines moved onto their first word"**, with "Each dot: how far out that line was before. Undo Fine Timing puts them back." under it. A jump's red label moves below the box. Under the step buttons, in green: "Fine Timing is on the lines now: Save as a New SRT to keep it." (`Test scriptsine_caption_shot.py`).
- **How well:** against the lines Adrian dragged by hand in Charade, Serendipity and Catch Me If You Can, lines within 0.2 s of his went from **31% to 65%**, the typical error from 0.39 s to 0.14 s; 12% ended further out than before. Against **every** line of his partial Charade (369 lines to 32:20, including those he left alone): 43-50% to **62-64%** within 0.2 s, but about **1 line in 5 ended further out** than the drift correction had it, so check it in the preview. The whole 0.4 workflow run by the app on Charade (Measure Drift, Apply, Fine Timing): 19% to 61% of his dragged lines within 0.2 s.
- **Whisper hears each 30 s on its own for this** (`toolbox_whisper.transcribe(..., for_timing=True)`: `condition_on_previous_text=False`). With Whisper's default, carrying the text over, the word times wandered: 45% within 0.2 s instead of 62%, 41% made worse. Transcriptions in the Whisper Workspace are unchanged.
- **The bias fix, seen against all his lines:** his Charade offset is −0.61 s; 0.3's Measure Drift said −0.81, 0.4's −0.51. So the early bias is real but smaller than the dragged lines suggested (about 0.2 s, not 0.3), and 0.4 now overshoots by 0.1 s. After Fine Timing it makes no difference (both 62-64%). The sound alone (snapping to where the loudness rises) didn't work: half as good, and 39% made worse. On the Court Jester clip with its lines put 1.2 s late and jittered ±0.4 s, Fine Timing alone (18 s with 'small') brought them to +0.04 s on the median, 47% within 0.2 s of the clip's own timing (which isn't Adrian's: its lines sit nearer the speech).
- The Developer Log has a `whisper fine timing` entry (model, how many lines moved and how, the typical move) and the usual `fine timing` entry for the undo step. Tests: `DRIFT TESTING\Test scriptsinetime_module_test.py`, `drive_fine_timing.py`, `drive_fine_charade.py`; the logic is `toolbox_finetime.py`.
- **Against a whole film timed by hand** (Strictly Ballroom, 8 Nov 2026: all 1,294 lines): within 0.2 s of Adrian's, **32% to 52%**; within 0.5 s, 66% to 83%; over 1 s out, 11% to 4%; 25% ended further out. In the stretch Measure Drift missed (38:00-61:30, every line ~0.8 s early): typically **0.79 s out to 0.20 s**.

### "Little to go on": Fine Timing recommended when the measurement is thin (0.4, 8 Nov 2026)

Strictly Ballroom's Measure Drift said **In sync: nothing to correct**, and the Next step said save. But every line from 38:00 to 61:00 was about 0.8 s early, and Adrian timed all 1,294 lines by hand (65 minutes, 649 edits). Measure Drift had little to go on: 8 of its 10 points were weak, none from 31:07 to 1:04:40, and the one point inside the stretch (59:14, +1.6 s) was left out as a stray. The advice judged the points that were left in, so it couldn't see the problem.

`td.thin_evidence()` now says when the measurement is thin: a left-out point **0.5 to 5 s** off the fit (a stretch that disagrees; wrong matches are much further out), or **half or more of the points weak with 15 minutes or more between two of them**. Where the advice would have said "Next: save", it says **Recommended: Fine Timing (5)** instead, with the reasons (weak points, the unmeasured stretch, the stray). Without Whisper, it says "Check the preview before saving". Checked on the last measurement of each film and SRT in the Developer Log (115): before Apply it changes 8 of the 30 that would have said save, among them Strictly Ballroom and Catch Me If You Can, which Adrian also timed line by line.

**Tried and not used: Whisper spot checks.** Whisper heard 1 minute in every 5 (18 minutes of Strictly Ballroom), each minute's lines were matched to its words as Fine Timing does, and each minute made a reference point. They saw the stretch (+0.89, +0.62, +0.53 s at 40, 45 and 55 minutes), but the lines elsewhere were loose by ±0.4 s, so the fit couldn't tell a 0.8 s jump from the scatter: no better than nothing (36% to 31% within 0.2 s). Fine Timing fixes such a stretch line by line, so the advice now sends you there. Tests: `DRIFT TESTING\Test scripts\ballroom_fine_score.py`, `spot_check.py`, `spot_check_test.py`.

### Reading the chart: does drift always make a straight line?

Usually, but not always. Most drift comes from a **difference in speed**: the subtitles were timed for a copy that runs at another frame rate (The Way, below) or a slightly different speed. Every minute of film then adds the same amount of error, so the error grows evenly and the points make a **straight line**. That's the normal, healthy result, and *Steady* is the right correction.

Anything else is a sign to look more closely. The shapes seen so far, and what the Workspace does with each:

| What the chart shows | Usual cause | What the Workspace does | Seen on |
|---|---|---|---|
| **A straight line** (flat, or sloping) | A constant offset (flat), or a speed or frame-rate difference (sloping) | Names the cause; *Steady* corrects it | The Way (2010): sloping, nearly 5 minutes by the end |
| **A straight line with a step in it** | A scene added or trimmed in one release but not the other. A step *down* (later lines earlier) is a scene missing from your copy | Finds the jump, fits each part with the same scale, marks it with a red dashed line. Check the lines next to it in the preview: it can be placed a few lines out. | The Shop Around the Corner, with a jump put in on purpose; Seventh Heaven (1937): 3.8 s at 1:06, on a 0.1% slope |
| **Points that wander** about a line | Subtitles timed by hand, or a sloppy conversion | Says **Irregular** and suggests *Uneven*, which bends the correction through every point | Autumn Leaves (1956): ±1 s about a slow drift; typical error 0.53 s with the straight line, 0.31 s with Uneven |
| **A line that stops** (an amber "no lines" band) | A file cut short, or the first of two CD parts | Warns, shades the stretch, and offers nothing to apply there | Abbott and Costello Meet Frankenstein (1948): in time, but nothing after 1:05 |
| **A curve, or a change of slope** | Rare: parts of the film timed at different speeds (a reel from another source) | No special handling yet: it shows as **Irregular**, and *Uneven* bends with it | Seventh Heaven (1937): about 2 s of extra drift from 0:52 to 1:05, read as part of a jump (see its case study) |

**What no timing correction can fix:** lines that are missing, in the wrong order, or from a different cut with scenes rearranged. For those, a Whisper transcription, with the Cross-check beside it to bring in the downloaded file's wording, is the better route.

In the app, hovering over the chart shows a short version of this.

Tested on The Shop Around the Corner (98 min) with its Blu-ray SRT made wrong on purpose:

| Made wrong as | Found | After the correction |
|---|---|---|
| In time | In sync | — |
| 7.3 s late | Constant offset, 7.19 s | all within 0.11 s |
| Timed for PAL (b = 25/23.976) | Frame-rate mismatch, PAL to 23.976 | all within 0.11 s |
| Timed for 23.976 on a PAL copy | Frame-rate mismatch | all within 0.11 s |
| Drift b = 1.0021, 2 s early (not a frame rate) | Progressive drift, b = 1.00207 | all within 0.09 s |
| 4 s jump at 40:00 | Offset with one jump (3.92 s) | all within 0.15 s |
| PAL, and a 3 s jump at 61:00 | Frame-rate mismatch with one jump (3.07 s) | 2,149 of 2,158 within 0.25 s; 9 lines next to the jump stay 3 s out |

**Autumn Leaves (1956)**, its own English subtitles against Adrian's Whisper transcription (751 lines matched word by word): in time to about 0:50, about +1.2–1.4 s through 1:00–1:15, +2–2.5 s by the end, with a ±1 s wander. Not a frame-rate mismatch (the copy is 25 fps; the drift is 0.03%).

| Correction | Typical error against Whisper | Lines within 0.5 s |
|---|---|---|
| None | 0.58 s | 44% |
| Steady (straight line) | 0.53 s | 47% |
| Uneven (follow the points) | 0.31 s | 68% |
| Best possible (following Whisper's own medians) | 0.27 s | 74% |

The rest is the subtitles' own line-by-line sloppiness, which no timing fix removes: for this film, Whisper's SRT (with the Cross-check for the wording) is the better file.

### Case study: The Two Faces of Dr Jekyll (1960), a scene missing from the film

**What Adrian saw:** the start needed only a +0.6 s nudge, but by the end the captions were completely out, and yet the chart showed one flat line at 98 s.

**What it was:** this copy of the film lacks about 98 s near the start. Whisper on the first 12 minutes showed the subtitles in time up to "Forget your work for a moment" (4:39); the film then goes straight to "…the conventional way of thinking. I am not concerned with a moral operation", so **subtitle lines 49–75**, from "Your home is in ruins" to "Will you cut evil out of man with a scalpel, Henry?", aren't in this copy. Every line after them is 98 s late.

**Why the chart was flat:** the in-time part is only 2 minutes of talk, which matched too weakly to make a point, and a jump needs points on both sides. So the first point was at 8:58, after the cut, and every point was 98 s.

**Now:** the opening stretch is measured on its own (its 48 lines hold 11 times as much speech in time as 98 s late), and the result reads "Constant offset, with a scene missing from this film": every line 0.624 s later before the cut (Adrian's +0.6 s, found by itself), 98.9 s earlier after it, and 27 lines left out. Corrected, lines 48, 88 and 103 land within 0.8 s of where Whisper heard them. From the speech alone the cut lands about 6 lines late; with one point of Adrian's on line 76 (the first after the gap), it's exactly lines 49–75.

### Case study: The Way (2010), a classic frame-rate mismatch

![Automatic Timing Adjustments on The Way (2010): sixteen points on a straight line, nearly 5 minutes out by the end](DOCS/Drift%20Workspace%20-%20The%20Way%20(2010).png)

**The problem.** The film is a **25 fps (PAL) copy**, 1:55:55 long. The English subtitles downloaded for it (two RARBG files, from the Blu-ray release) were timed for the **23.976 fps** Blu-ray, which runs about 4% slower and 5 minutes longer. The first lines look fine, but every minute the subtitles fall another 2.5 seconds behind the picture, until they're **nearly 5 minutes late by the end**. No offset can fix that: the times have to be squeezed.

**What Measure Drift found** (Adrian, 2 Nov 2026), in 15 s for the whole film, with nothing given by hand:

| | |
|---|---|
| Stretches matched to the speech | 16 of 16 |
| Error, from the start to the end | +4.7 s at 2½ minutes, +2½ minutes by 1:00, **+295 s at the end** |
| Scale measured from the points alone | × 0.959009–0.959019 (the two files) |
| The PAL ratio, 23.976 ÷ 25 | × 0.959040: the same to within 0.003%, about 0.2 s over the film |
| Diagnosis | **Frame-rate mismatch:** "The subtitles were timed for a 23.976 fps copy; this film is a 25 fps (PAL) copy." |
| How far the points sit from the line | typically 0.11–0.14 s, at most 0.29 s |
| Separate offset | none in #1; 1.8 s early in #2 (see below), found and corrected at the same time |

**Lining up the first line isn't enough.** The downloaded file (#1) looked out of sync from the very first caption. Adrian lined its first line up with the first speech by hand and saved that as #2: everything 1.84 s earlier (0:55.555 → 0:53.715). That first line was right, but only because the drift had already reached 2.3 s by 0:55; it went on growing to nearly 5 minutes. Automatic Timing Adjustments tells the two apart: #1 is "in time at the start" (the whole error is drift), and #2 is "1.8 s early at the start" (the hand-made offset, which the correction takes back out). Corrected, both files give the same times: the first line lands at 0:53.32 from #1 and 0:53.33 from #2.

**Why this is a good example.** The Workspace never assumes a frame-rate mismatch: it measures the drift from the film's speech first, and only names a frame-rate cause when the measured scale lands on a known ratio. Here it landed on 23.976/25 almost exactly, and the points sit on a straight line, so the straight-line correction is the right one (not Uneven, which is for drift that wanders, as in Autumn Leaves above).

**The fix:** Apply Correction (every time × 0.959040, plus the offset), check a few lines in the preview, and Save SRT. From #2, the last line ("I needed a new suit anyway.") moves from 1:55:51.6 to 1:51:08.7; Adrian timed it by ear at 1:51:09.3 in this copy, 0.6 s later.

### Case study: Seventh Heaven (1937), a small frame-rate mismatch with a jump

![Automatic Timing Adjustments on Seventh Heaven (1937), before the correction: two sloping lines of the same slope, with a jump at 1:06](DOCS/Drift%20Workspace%20-%20Seventh%20Heaven%20(1937)%20before.png)

**The files.** `M:\VIDEOS\CINEMA MOVIES\Seventh Heaven (1937) [r].mp4`: **29.97 fps** (30000/1001), 1:37:33, no subtitle track. `SEVENTH HEAVEN (1937)-en.srt` beside it: 1,179 lines, 1:20.3 to 1:37:29.6 (a copy is in `DRIFT TESTING\Test subtitles\`). Measured by Adrian on 7 Nov 2026 in 0.4.W; the numbers below come from that day's Developer Log.

**What the chart shows.** Two sloping lines with **the same slope**, about 4 s over the first 66 minutes and about 2 s over the last 32. A slope that small is the **0.1% "1000/1001" difference**: the subtitles were timed for a copy running at a round 30 (or 24) fps, and this copy runs at 29.97 (or 23.976). It's the frame-rate mismatch you get *within* NTSC, much gentler than PAL against film (4%, as in The Way). At about 1:06 the error jumps back by 3.8 s and the same slope starts again.

**What Measure Drift found**, in 13 s, with nothing given by hand:

| | |
|---|---|
| Stretches matched to the speech | 17 (11 marked "sure") |
| Diagnosis | **Frame-rate mismatch, with a scene missing from this film:** "timed for a 24 fps copy; this film runs at 23.976 fps (or 30 against 29.97)" |
| Scale | × 1.001001 (+0.1001%), exactly 1001/1000 |
| Error before the correction | 0.8 s late at the start, 1.2 s early at the end; 5.9 s of drift over the film |
| The jump | 3.8 s, at line 800 (1:06:09.7 in the file, "Oh, I've got trouble enough."), which is left out as not in this film |
| How far the points sit from the line | typically 0.28 s, at most 0.63 s |

**After Apply Correction** the slope and the jump are gone: both halves lie flat, and nothing has grown by the end. Two things on the "After correction" chart are worth knowing about, though:

- **All the points sit on one side of the line**, 0.06–1.14 s off it (median 0.34 s). That's on purpose, not a bad fit. The points come from each stretch's *whole* lines, which come out early because a line stays on screen after its speech ends. The line was then moved by the 0.4 "lines' first second" step (above), which against Adrian's hand-placed lines in 7 films brought the error from 0.29 s early to +0.04 s. The chart still draws the whole-line points, so after the correction they sit about that far to one side. A user could easily read this as "the correction is off by half a second". The chart could draw the points the same way the line is placed, or say why they don't sit on it.
- **A dip from 0:41 to 0:56**, where the points are up to about 1.1 s off the line, against 0.1–0.3 s elsewhere. The four deepest points (0:41, 0:46, 0:51, 0:56) are all ones Measure Drift wasn't sure of, so this could have been weak matching. Whisper (below) shows it's real.

**Checked against Whisper** (Adrian, 7 Nov 2026: small model on the GTX 1070, 1,438 lines in 5½ minutes). Every SRT Adrian found online had the same fault, so he transcribed the film. `Test scripts\seventh_heaven_whisper.py` pairs each SRT's lines with Whisper's where both start on the same run of 3+ words. Two downloads were measured that day: **A** is the 1,179-line SRT above, and **B** is a 1,351-line AllSubs file (`Seventh Heaven (1937) -en.srt`) that Measure Drift read the same way, with the same scale and a 4.0 s jump, which it placed at 1:01:22.

| A, judged by Whisper (765 lines paired) | Typical error | Within 0.5 s | Within 1 s | 1:00–1:10 |
|---|---|---|---|---|
| As downloaded | 0.99 s | 25% | 50% | 1.42 s |
| Corrected by Measure Drift | 0.39 s | 60% | 86% | **1.29 s** |
| Best possible (following Whisper's own 2-minute medians) | 0.15 s | 86% | 97% | 0.18 s |

What Whisper showed:

- **The dropped lines are in the film.** Whisper hears "Oh, I got trouble enough." at 1:06:11, where A's line 800 belongs. In B, the two lines left out at 1:01:22 ("Boy...", "... Diana ... No, no, that's enough!") are heard at 1:01:23–1:01:25 ("Chico, Dianne," "no, no, no, stop right now."). In both files, **no line is really missing**.
- **The jump is real, but it falls in a silence.** Both files step by about 2 s between 1:06:11 and 1:07:29. That's A's 42 s gap with no dialogue after line 800 (B steps at the same place, not at 1:01:22). So this copy lacks a couple of seconds of a quiet stretch, probably a splice, and no dialogue is lost. Two different downloads stepping at the same film time rules out a CD join in one of them.
- **The rest of the "jump" is a change of speed.** With the 0.1% slope taken out, A's error sits at about +1 s to 0:52. It then **climbs steadily by about 2 s up to 1:05** (about 0.3% faster in that stretch: a reel from another source, or one transferred at another speed) before the 2 s step and a flat run to the end. Measure Drift has no points between 0:56 and 1:10, so it fitted the whole 3.8 s as one jump at 1:06. That's why the corrected lines are still about 1.3 s out over 1:00–1:10, and B's are about 2 s out over 1:01–1:06, its break being placed 5 minutes early. This is the first real example of the "change of slope" row in the table above.
- **The 0:41–0:52 dip, and smaller ones at 0:12 and 0:22–0:27, are real.** Whisper sees them too (about 0.6–1 s, recovering afterwards), so they aren't weak matching. A step that comes back is more like a stretch the SRT's maker timed differently than a splice.

**The Cross-check result took its wording from the wrong file.** `Seventh Heaven (1937) Corrected [r].srt` keeps Whisper's times (all 1,438 lines). But its wording came from B, which isn't the film's English dialogue: it's a translation back into English (it opens "THE SEVENTH SKY", calls Chico "Boy" and Diane "Diana"). Only 210 of B's 1,351 lines start on the same words as Whisper, against 765 of A's 1,179. Of the result's lines, 1,128 now differ from Whisper, often for the worse: "Chico." became "Boy...", "Citizen Priest, will you take this?" became "Citizen heals ... ... he wants to take this .", and "Good night." became "Goodnight. Goodnight. Good Goodnight.". **Better:** run the Cross-check against A (corrected by Measure Drift first, so its lines sit near Whisper's), which agrees with Whisper word for word.

**Redone with A** (Adrian, 7 Nov 2026, 02:53: A corrected and saved as `SEVENTH HEAVEN (1937)-en [Drift re-Timed] Adrian Test.srt`, then cross-checked; the result replaced `Corrected [r].srt`). Cross-check counts: 879 lines corrected, 502 already the same, 57 kept, and only 74 of A's words left out (B: 713). 98% of the result's words follow A's wording in A's order, and 99% of A's words are used. The lines that went wrong with B are right: "Chico...", "Drag him down,", "Citizen priest... will you take this and", "Oh, I got trouble enough.". The times are still Whisper's, all 1,438 of them. What's left comes from Whisper's small model, not from the wording:

- **The opening is Whisper's guesswork over the credits and music:** "ROBERT" at 0:29, "All right, I'm gonna get", a 10 s "a" from 1:00, and "windowsill." at 1:11. A's first line of dialogue is "Police! Police!" at 1:27.
- **The lines are choppy.** 150 one-word lines, 239 under 0.7 s, and 562 over 20 characters a second, because Whisper ends each line as the speech stops and splits long sentences. The Subtitle Editor flags them, but there are too many to fix by hand. Joining short neighbours and letting lines stay up a little longer would be a tool of its own.
- **Now and then a word lands in the next line,** for example "Good night, wife." heard by Whisper, written as "Good night," + "Father." at 0:19:34.

**Small against medium** (Adrian, 7 Nov 2026: medium on the GTX 1070 took 11.7 minutes against small's 5.4; both cross-checked with A as above; `Test scripts\seventh_heaven_medium.py`):

| | small | medium |
|---|---|---|
| Lines | 1,438 | 1,595 |
| Of A's words, Whisper heard | 86% | 89% |
| Cross-check: already the same / corrected / kept | 502 / 879 / 57 | **653** / 868 / 74 |
| A's words left out | 74 | **48** |
| The result's words in A's wording and order | 98% | 98% |
| One-word lines / under 0.7 s / over 20 chars a second | 150 / 239 / 562 | 182 / 244 / 540 |
| A line the same as the one before | 11 | 20 |
| Before the first dialogue (1:27) | "ROBERT", "All right, I'm gonna get", a 10 s "a", "windowsill." | "The", "rules", "the", "성 solar" |

- **The two agree on timing.** On the 1,030 lines that start on the same words, medium starts 0.13 s later on the median, and 60% are within 0.2 s of each other. Without hand timing it can't be said which is closer.
- **Medium hears more,** so more of A is confirmed rather than replaced, and fewer of A's words are lost. It gets 0:19:34 right ("Good night. Good night, Father." in one line) and the Latin at 2:05 ("Benedictus Deus in Angelis et in Sanctis", once corrected from A).
- **Medium isn't tidier.** It makes more one-word lines and more repeated lines. It also writes letters from other alphabets in noise: Korean at 1:10 ("성 solar"), and Hebrew at 0:54:35 ("Ventures of f קs", which the Cross-check turned into "OF SEA"). Small made no such lines.
- **Verdict:** after the Cross-check the wording is equally good, so small was enough for this film, and medium is slightly better for the price of twice the time. Neither cleans up the opening or the choppy lines. A Subtitle Editor check for letters from another alphabet in an English file would catch medium's stray lines.

**The final file** (Adrian, 7 Nov 2026, 03:17): Measure Drift on `Corrected [r] medium.srt` says **"In sync: nothing to correct"**. All 18 points are within 0.08 s of the line, typically 0.03 s, with no slope and no jump. Saved as `Seventh Heaven (1937) [final].srt` (1,595 lines) and put into the film as `Seventh Heaven (1937) [r] [SubsToolBox].mp4` (copied, not re-encoded, in 21 s). The flat chart is what Whisper's timing should give, since Whisper and Measure Drift both listen to the same sound. It confirms nothing was shifted along the way, but it isn't an independent check of each line. From a download that was up to 3 s out, with a jump and a reel at another speed, to in sync from start to end.

**Why this is a good example.** It has a frame-rate mismatch too small to notice for the first half hour (under a second), a short cut in a silence, and a reel at another speed. Measure Drift gets the scale exactly and most of the film to within half a second, but: it reads cut-plus-speed-change as one jump; it drops a line that's in the film; and the "After correction" chart's whole-line points sit off the line by design, which a user might mistake for a fault. Whisper's own timing is better here (0.15 s typical). The case for the Cross-check is to bring in A's wording, never B's.

## Recovery after a crash (3 Nov 2026)

Fine-tuning in Advanced Timing Adjustments is slow work, and until it's saved it's only in memory. So while the timing isn't saved, the Toolbox keeps a copy as it goes, and if the app or the PC goes down (a crash, a power cut, a Windows update restart), the next start offers it back.

- **What's kept:** the lines exactly as Save as a New SRT would write them now (single-line edits, the offset and any drift correction are all in their times), with a note of the film, the SRT and how many lines were changed. It's an ordinary SRT, so it can be opened anywhere if need be.
- **When:** within 2 seconds of each change: a line timed, moved, split or merged, an undo or redo, a nudge, a correction applied or undone. Nothing to press, and nothing slows down.
- **Where:** a `Recovery` folder beside the EXE or the script: `recovery.srt` and `recovery.json`, and `recovery-previous.*`, the copy before it. Each is written to a `.tmp` first, flushed to the disk, then put in place, so a crash in the middle of saving leaves the copy before it whole. A build moves the folder across with the rest.
- **At the next start:** "The Toolbox didn't close properly last time. Timing work that hadn't been saved was kept: ... Restore it?"
  - **Yes:** the film and the subtitles open with the timing as it was, shown as unsaved (the Save buttons are orange). Check it, then Save as a New SRT. If the film has moved, only the subtitles open.
  - **No:** the copy goes to `Recovery\Set aside\` (named "... [Recovered <date> <time>].srt"), so it isn't offered again but isn't lost either.
- **Cleared** once the work is in a file (Save as a New SRT or Save Video), or let go on purpose (Close Project, or closing the app and answering that the unsaved timing can go).
- **Doesn't come back:** the undo and redo steps (the times do), the reference points in Automatic Timing Adjustments, and the Whisper & Cross-check workspace's unsaved work.
- **Two Toolboxes open at once:** only the first keeps a recovery copy (it holds `Recovery\in-use.lock`); the second doesn't, so neither writes over the other's. The lock goes when the app does, crash or not.
- Test copies driven from scripts don't keep one: it's started only when the app is run itself (`_start_recovery`, from `__main__`). Tested 3 Nov 2026 on The Court Jester clip: six single-line changes and an offset, the test copy killed without closing, restored line for line; No set it aside whole; a spoilt newest copy falls back to the one before.

## Developer Mode (2 Nov 2026)

Every subtitle operation is logged, so Claude can evaluate the results directly instead of from screenshots and file paths. **Always on, until further notice**: there's no switch. An amber **"developer log"** chip in the header shows it's recording; hover over it for the folder.

**Where:** `DRIFT TESTING\Developer Log\` (found beside the EXE or script, or one or two folders up, as the Whisper Pack is; otherwise a `Developer Log` folder beside the app). Nothing leaves the PC.

- **`<date>.jsonl`**: one line per operation, with the time, the app version, the film (name, length, frame rate), the subtitles (name, lines, offset, whether a drift correction is on), and what happened:
  - opening a film, its own subtitles, or an SRT
  - Measure Drift: every point, the fit, the heading and details shown, how long it took
  - in Automatic Timing Adjustments: points added, switched on or off, or deleted; Steady or Uneven; Apply (with any lines left out) and Undo
  - Find Timing's result
  - in Advanced Timing Adjustments: every change to a line (with its times before and after), undo and redo, and when the film's sound was read
  - Save SRT and Save Film (what was saved, with the drift correction used)
  - Whisper (settings, result, time, CPU or GPU), the cross-check (its counts) and its save, the converter (each file's result)
- **`Subtitles\`**: a copy of every SRT an operation used or saved, the first time it's seen (named with a short fingerprint of its contents), so a case can be re-run after the original is deleted. Films are never copied.
- **`Speech\`**: each film's speech measurement from Measure Drift (about half a megabyte), so the drift analysis can be re-run without the film. Checked: a case re-run from the log's own copies gives the same result.

**Your verdict:** **Help > Add a Note to the Developer Log...** (Ctrl+D), e.g. "looked right when watched" or "4:41 to 5:04 out". That's the part the log can't measure.

To have the log evaluated, tell Claude to check it (for example "check today's developer log").

## Close Project, About and Support (31 Oct, 4 Nov 2026)

The film's name is in the title bar while it's open, after the version, e.g. `JJ's Subtitle Toolbox - (ver: 0.3.W - build: ...)  —  The Court Jester (5 Minutes).mkv` (Adrian, 5 Nov 2026). Close Project takes it away.

- **File > Close Project** (Ctrl+W), as in Little Freddy. The app stays open, as it is at startup: no film, no subtitles, no cross-check files, an empty converter list and a fresh Whisper log. Manual Timing Adjustments comes to the front.
  - It asks first if the timing or the cross-check's corrections haven't been saved.
  - It waits while something is running (Whisper, Find Timing, Measure Drift, Save Film, the cross-check, the converter). Finish or Abort it first.
  - Settings are kept.
- **Help > About Subtitle Toolbox ☕...** (4 Nov 2026) is one window: the icon's artwork, the name, version and build date, and under them Little Freddy's "Buy us a coffee" card with the same PayPal link (paypal.me/jellyjazzsoftware) and Adrian's coffee cup (`ARTWORK\cup-of-coffee.png`; clicking the cup opens the link too). In the other apps About and Support are two dialogs; here they're one. The artwork is `Subtitle Toolbox Icon.png`. build.bat packs both PNGs into the EXE.
  - **A template for the other apps:** the window is `jj_about_coffee_ctk.py`, on its own (customtkinter and Pillow, JJ Stylish Dashboard colours). Copy it and the cup into another app and call `show_about(root, app_name=..., version=..., build=..., blurb=..., art=..., cup=...)`. Its top comment shows the menu line; `python jj_about_coffee_ctk.py` shows a demo.
- **The tab bar fits the window** (4 Nov 2026). On a narrow window (Adrian's 1376-wide screen) "subtitles only, no video editing" goes first, then the tabs show short names: Automatic Timing, Manual Timing, Advanced Timing, Whisper & Cross-check, Converter.

## Save Video with Subtitle Band (0.6, 11 Nov 2026)

**Why it's there:** on wide-format films such as CinemaScope (about 2.35:1), the picture is short and wide, so subtitles at its foot can feel intrusive: they sit over faces and action and cover a large share of the picture. The Subtitle Band gives them a place of their own under the picture, so the whole picture stays clear.

There's one **Save Video with Embedded SRT** button, in every workspace and the File menu, and the **Show Subtitle Band** tick-box under the preview decides what it does (Adrian, 11 Nov 2026). Ticked: it says the picture will be re-encoded and how long that should take, and on Yes makes a new `Film [SBT+].mkv` copy (named `[Band]` until 12 Nov 2026) with the picture at the top and a dark perforated band under it. Unticked: the usual quick copy, with no band and no question. The band is meant for CinemaScope films, where the picture is so shallow that subtitles cover too much of it.

**The preview shows the band as you work** (Adrian, 11 Nov 2026), in every workspace with a preview, stills and Play alike: any black bars gone, the picture at the top, the subtitles in the band. The tick-box turns that off and is remembered. The picture's place is measured once, in the background, when a film opens (`_measure_for_preview`), and the band is drawn at the last step of `_render`. A film that has its band already is shown as it is.

- **How much band:** 180 lines for a picture 1920 wide, scaled for other widths. Cromwell's picture is 800 lines, so it comes out 1920 x 980.
- **Black bars:** measured at eight places through the film and trimmed off first, so a film with bars and a film without them come out alike. Non-square pixels are made square.
- **Which films:** any. A picture wide enough that the band fits inside a 16:9 screen (about 2.15:1 and wider) loses nothing. A narrower one has to shrink to make room, and the confirmation says by how much.
- **Never twice:** a film named `[SBT+]` (or `[Band]`), or whose bottom lines match the band's picture even if it's been renamed, is saved as a plain quick copy, with no question.
- **Re-encoded, on purpose:** lines can't be added to a picture without it. H.264 at CRF 22 (the same as Little Freddy's starting Quality), medium preset; the sound is copied. **The time it asks about is measured**, not guessed: while it looks for black bars, the Toolbox also saves two 10-second pieces of the film with the band (to nothing) and times them, a few seconds' work. A whole save runs a little slower than the pieces, so the estimate uses 85% of their speed: Cromwell at quality 22 with the PC free took 20½ minutes, and two thirds (the first setting) had said 28; 85% gives about 22 (Adrian, 11 Nov 2026). A fixed speed was far out, because it depends on the PC and on what else it's doing: the same Cromwell (2 hours 20 minutes) took 1 hour 36 minutes overnight, but 30 minutes the next morning (4.6 times the playing speed), when the estimate still said about 90 (Adrian, 11 Nov 2026). At CRF 18 its file came out 1.46 times the size (3.6 GB to 5.3 GB); at CRF 20, 4.2 GB, about 1.16 times. Little Freddy at CRF 23 made it 3.05 GB, 0.84 times, looking the same. So the band save now uses 22, like Freddy (Adrian, 11 Nov 2026). The patterned band itself adds only about 1%. Every frame, the sound and all 1,338 subtitles came through. The panel shows the percentage and, after the first minute, the time left (for that first minute it says "Estimation in progress, please wait about 1 minute", because the early speed wanders: Cromwell's first save said 21 minutes, then 30). It has an Abort button.
- **The subtitles** are the ones open now, as timed now, as in Save Video with Embedded SRT. The copy is never written over the film it's made from.
- **The band** is `carbon_band.png`, 1920 x 180, our own drawing: run `python make_carbon_band.py holes carbon_band.png` to draw it again (`honeycomb` is the other pattern). The spotlight, brighter in the middle and darker at the edges, is Adrian's choice. `build.bat` packs it into the EXE.

## Hearing Impaired (SDH) flag (0.8, 14 Nov 2026)

A **Hearing impaired (SDH)** tick box under the preview, beside Show Subtitle Band (Adrian, 14 Nov 2026, as in Little Freddy 2.5). Ticked, **Save Video with Embedded SRT** gives the subtitle track the Hearing Impaired flag (Matroska `FlagHearingImpaired`; FFmpeg's `hearing_impaired` disposition), so Plex and Jellyfin show an SDH badge, and names the track `English (SDH)` for players that don't read the flag. It works with the Subtitle Band too.

- **Ticked for you** when the subtitles are opened, if the file's name says SDH, CC or hearing; if the film's own track has the flag or "SDH" in its name; or if the lines describe sounds (`[DOOR CREAKS]`, `(laughs)`, `♪`) in at least 1 line in 20 (and 3 lines). Untick it if the guess is wrong; it stays as you set it for those subtitles.
- **Tested** on a short test film: an `.SDH.srt` and one with sound lines were ticked, a plain French one wasn't; the saved MKV's track had the flag and the name `English (SDH)`, and an unticked save had neither.

## Reference Points card (0.8, 14 Nov 2026)

In Automatic Timing Adjustments the side column now reads Files, Drift Correction (step 3), Correction (steps 4 to 7), then Reference Points. The reference points list, its On / Off and Delete buttons, the nudges and Add Point at the Playhead moved out of the Drift Correction card into their own card at the bottom, which takes the height that is left. The own-point hint moved to that card's ⓘ. Adrian asked for Correction and the reference points to swap places.

## "This film already has subtitles" (28 Nov 2026)

It was a plain Windows information box, easy to pass over. It's now a panel over the middle of the window, like the spinner's but with no spinner: an amber border and title, the film's name, its subtitle tracks in large bold type, the advice, and OK (Enter or Esc also close it, as does opening another film or Close Project).

When the film's subtitles are DVD or Blu-ray pictures (and none are text), a picture says most of it: the disc, an OCR arrow, a text file, with two short lines under it. The picture is `picture_subs.png`, made by `python make_picture_subs.py` from `ARTWORK/ASS-not-supported.jpg`; the build packs it into the EXE.

## The help file (5 Nov 2026)

**`Subtitle Toolbox Help.html`**: the user's help, one self-contained HTML file (the pictures are inside it), opened in the web browser. **F1** (or Help > Help Contents) opens it at the section for the workspace in front.

- **Why HTML, not .chm** (Adrian asked for .chm, then left the choice open): it opens in any browser, works with the Linux copy too, and isn't blocked the way Windows blocks a .chm copied from another PC or downloaded (a blank "navigation cancelled" page). It looks like the app (JJ Stylish Dashboard colours), with a contents sidebar, a search box that hides the sections without the words and highlights them, and screenshots. It prints cleanly (light, no sidebar).
- **Sections:** Welcome (with "What do you want to do?"), Quick start, The window (preview, opening files), each workspace (Automatic, Manual, Advanced, Subtitle Editor, Whisper, Cross-check, Converter), Saving, The menus, Keyboard shortcuts, Recovery, Developer log, Troubleshooting, About.
- **Where it's found:** beside the EXE or the script, or one or two folders up (as the Whisper Pack). Windows drops a `#section` when a file is opened directly, so F1 writes a one-line page to the temp folder (`subtitle_toolbox_open_help.html`) that opens the help at the section. The browser jumps there before the pictures have their height and landed too high (found the same day, building Little Freddy's help), so the help goes to the section again once the page has loaded.
- **Editing it:** the words are in `HELP\help_source.html`; the pictures in `HELP\images\`. Run `python HELP\make_help.py` to rebuild the single file (it puts the pictures in, about 3 MB, and the version from the newest script). `build.bat` runs it and puts the file beside the EXE.
- **New screenshots:** `python HELP\make_help_shots.py` takes them again from a test copy of the newest script (our own test film, Saturday Matinee, 1600 x 900), without real dialogs and without touching `settings.json`. `the_way.png` is the drift chart from `DOCS`.

## The menu bar (5 Nov 2026)

Every function is in the menus, with its key beside it (Adrian, 5 Nov 2026: until then there were only File and Help). Alt+F, Alt+E, Alt+V, Alt+P, Alt+T, Alt+O (Tools), Alt+S (Subtitles Online) and Alt+H open them from the keyboard.

- **A size larger since 0.4** (Adrian, 6 Nov 2026: at the style's sizes the drop-downs looked fuzzy): the drop-down items 11 point (were 10), the bar's names 14 (were 13); `MENU_SIZE` and `MENU_BAR_SIZE` in the script. A greyed item still has Windows' etched look; that's how Windows draws a disabled menu item.
- **Items are greyed while they can't be used,** worked out as the menu opens: Save needs subtitles, Play needs a film, Apply Correction needs a measured drift, Save Transcribed SRT needs a transcription, and so on. Each follows its button.
- **Items for one workspace take you there first** (from any other workspace): Measure Drift goes to Automatic Timing, Find Timing to Manual Timing, Transcribe to Whisper & Cross-check, Move Every Line to Manual Timing, and the Play items to the workspace with the film that showed last. Until a fix the same day, the Play items were greyed in Whisper and the Converter, and Move Every Line worked out of sight: it looked broken (Adrian).
- **With no line chosen,** the Subtitle Editor's items use the line at the film's playhead (or the next one), and choose it so it's clear which. Delete never does: it asks for a line to be chosen.
- **Line edits** (Split, Merge, Delete, Undo, Redo, Start / End at the Playhead) work in Advanced Timing if it's showing, else in the Subtitle Editor (which opens).

| Menu | What's in it |
|---|---|
| **File** | Open Video (Ctrl+O), Open Subtitles (Ctrl+L), Close Project (Ctrl+W); Save SRT (Ctrl+S), Save as a New SRT (Ctrl+Shift+S), **Save in Another Format** (ASS, SSA, WebVTT, TTML, MicroDVD, MPL2, plain text), Save Video with Embedded SRT; Exit |
| **Edit** | Undo (Ctrl+Z), Redo (Ctrl+Y); Find and Replace (Ctrl+F), Sentence Case, Spell Check, Fix Music Marks; Split the Line (Ctrl+B), Split the Line (Same Words) (S, Advanced Timing only), Merge with the Next Line (Ctrl+M), Delete the Line (Delete), Italic On / Off (Ctrl+I), Add a Line After, Add a Line at the Playhead; Next / Previous Problem, Delete Broken Lines |
| **View** | The six workspaces (Ctrl+1 to Ctrl+6; a dot shows which is open); Show Subtitles in the Preview; Problems Only (Subtitle Editor) |
| **Play** | Play / Pause (Space); Go to the Start (Home); back / forward 1 second (← →), 10 seconds, 1 frame; Previous / Next Line ([ ]); Go to a Time; Play the Chosen Line (Ctrl+Enter) |
| **Timing** | Move Every Line (earlier / later by 1 s, 100 ms, 50 ms); Reset the Timing to Zero; Find Timing; Measure Drift, Apply Correction, Undo Correction; Fine Timing (Whisper), Undo Fine Timing (0.4); Start / End the Line at the Playhead (I / O); Ripple On / Off (R) |
| **Tools** | Transcribe with Whisper (F5), Save Transcribed SRT, Edit the Words; Cross-check, Save Corrected SRT; Add Files to Convert, Convert |
| **Subtitles Online** | Eight websites to download subtitles from (0.14) |
| **Help** | Help Contents (F1: the help file, at the workspace in front); Keyboard Shortcuts; Add a Note to the Developer Log (Ctrl+D), Open the Developer Log Folder; About (with the coffee support) |

New keys with it: **F1** (the help file; it was Keyboard Shortcuts until the help came, the same day), **Ctrl+I** (italics, in the Subtitle Editor), and **Ctrl+F** now opens the Subtitle Editor's Find from any workspace.

## Keys

| Key | Does |
|---|---|
| Space | Play / Pause (Automatic, Manual and Advanced Timing Adjustments) |
| Home | Back to the very start of the film (Automatic, Manual and Advanced Timing Adjustments, Subtitle Editor) |
| End | To the very end of the film (the same workspaces as Home; 10 Nov 2026) |
| ← → (arrow keys) | Back / forward 1 second (were `,` `.` until 31 Oct 2026) |
| `[` `]` | Previous / next line (in Advanced Timing Adjustments, the line is chosen too) |
| Ctrl+O | Open a film |
| Ctrl+L | Open subtitles |
| Ctrl+W | Close Project |
| Ctrl+S | Save SRT: the first time it asks for a name (as Save as a New SRT); after that it saves straight into the same file, with no questions (4 Nov 2026). Never over the SRT you opened |
| Ctrl+Shift+S | Save as a New SRT (asks for a name every time, as the Save buttons do) |
| Ctrl+D | Add a note to the developer log |
| Ctrl+1 / 2 / 3 / 4 / 5 / 6 | Automatic / Manual / Advanced Timing Adjustments / Whisper & Cross-check / Subtitle Editor / Subtitle Converter (Advanced added third, 2 Nov 2026; Whisper and Cross-check one workspace since 4 Nov 2026; the Editor added last, 5 Nov 2026; the Converter moved to the end, 8 Nov 2026) |
| Ctrl+← → | Advanced: move the chosen line a frame |
| Shift+← → | Advanced: move the chosen line 100 ms |
| I / O | Advanced: the chosen line starts / ends at the playhead |
| Ctrl+B / Ctrl+M | Advanced: split the line at the playhead / merge the chosen line with the next |
| S or Insert, or right-click on the timeline | Advanced: split the line under the mouse (S or Insert with the mouse elsewhere: the chosen line) in half, into two copies with the same words |
| Delete | Advanced: delete the chosen line, or every line chosen; the lines after move up into the gap |
| Backspace | Advanced: delete it; the other lines keep their times |
| R | Advanced: Ripple on / off |
| Ctrl+click / Shift+click | Advanced: choose several lines / a run of them (in the list or on the timeline) |
| Ctrl+Z / Ctrl+Y | Advanced: undo / redo (Ctrl+Shift+Z redoes too) |
| Mouse wheel | Advanced: zoom the timeline (Shift: scroll) |
| F5 | Transcribe (Whisper & Cross-check) |
| F1 | Help: the help file, at the workspace in front |
| Ctrl+F | Find and Replace (opens the Subtitle Editor) |
| Ctrl+I | Subtitle Editor: italics on / off |
| Insert | Subtitle Editor: add a new line above the chosen one (10 Nov 2026) |
| Enter, Delete, I / O, Ctrl+B / M / Z / Y | Subtitle Editor: see its own table of keys, under Subtitle Editor |
| L / D | Cross-check: Listen to This Line / Use or Don't Use This Correction (Adrian, 9 Nov 2026). Not while typing in the boxes under the list |
| Delete (in the Cross-check list) | Delete This Caption, for one Whisper invented (Adrian, 9 Nov 2026), then on to the next. It stays in the list in red, and is left out of the saved SRT; pressing it again on that line puts it back. The time-code check still compares every line that's kept with the transcribed file |

The Ctrl shortcuts work wherever the keyboard focus is in the app, and with Caps Lock on. Until 1 Nov 2026 they could stop working now and then: they only worked while the focus was in the main window, so focus left behind in a tooltip, a menu or a closed dialog lost them, and Caps Lock turned Ctrl+W into a key they didn't know. They're held back only while a dialog (such as Edit the Words) is open in front.

## Files

| File | What |
|---|---|
| `SUBTITLE TOOLBOX_v0-14-W.py` / `-L.py` | The app (W Windows, L Linux). The Linux copies of 0.12 to 0.14 haven't been tried on Linux |
| `SUBTITLE TOOLBOX_v0-9` to `v0-13` | Earlier versions, kept |
| `SUBTITLE TOOLBOX_v0-4-W.py` | Version 0.4 (kept) |
| `SUBTITLE TOOLBOX_v0-4-L.py` | The Linux copy of 0.4 (version 0.4.L, Linux line ends; Fine Timing needs Whisper installed with pip there, as the Whisper Pack is Windows only) |
| `SUBTITLE TOOLBOX_v0-3-W.py` | The app before Fine Timing (version 0.3.W, kept) |
| `SUBTITLE TOOLBOX_v0-3-L.py` | The Linux copy of 0.3 (version 0.3.L) |
| `SUBTITLE TOOLBOX_v0-2-W.py` | The app before the Subtitle Editor (version 0.2.W, kept) |
| `SUBTITLE TOOLBOX_v0-1-W.py` | The app before Whisper and the Cross-check were merged (version 0.1.W, kept) |
| `SUBTITLE TOOLBOX_v0-2-L.py` | The Linux copy (the same script, version 0.2.L, Linux line ends). It works out at run time what's different: `ffmpeg`/`ffprobe` from the system, sound through `paplay` or `aplay`, no window icon, Whisper's Low priority ignored. Reading Blu-ray `.sup` subtitles (OCR) is Windows only. |
| `SUBTITLE TOOLBOX_v0-1-L.py` | The Linux copy of 0.1 (version 0.1.L, kept) |
| `toolbox_whisper.py` | Whisper to SRT (borrowed from JJ's Transcriber) |
| `toolbox_convert.py` | The Subtitle Converter's reading and writing (uses pysubs2) |
| `toolbox_ocr.py` | Reads Blu-ray (.sup) subtitle pictures into text with Windows OCR |
| `toolbox_drift.py` | Automatic Timing Adjustments' maths: speech matching, the fit, the causes |
| `toolbox_finetime.py` | Fine Timing (0.4): each line onto its first word, from Whisper's word times |
| `toolbox_timeline.py` | Advanced Timing Adjustments: the waveform, the speech shading, the line edits and the caption timeline |
| `toolbox_devlog.py` | Developer Mode's log (`DRIFT TESTING\Developer Log`) |
| `toolbox_recovery.py` | The recovery copy of unsaved timing (`Recovery\`), offered back after a crash |
| `toolbox_crosscheck.py` | The cross-check (from `retext_srt.py`, `fix_case.py`, `merge_srt.py`) |
| `toolbox_retime.py` | Retime the Online File (0.12) |
| `toolbox_music.py` | Music marks (0.13) |
| `build.bat` | Builds the EXE folder |
| `make_whisper_pack.bat` / `.py` | Makes the Whisper Pack (GPU or CPU) |
| `Whisper Pack\` | Whisper and PyTorch for CUDA 12.6, used in place of Python's own |
| `hooks\hook-toolbox_whisper.py` | Puts the whole standard library in the EXE, for PyTorch |
| `check_updates.py` | Lists package updates at the end of a build (installs nothing) |
| `Subtitle Toolbox Icon.png` | Adrian's icon artwork |
| `generate_ico.py` | Makes `subtitle_toolbox.ico` from the artwork |
| `jj_stylish_dashboard_ctk.py` | The JJ Stylish Dashboard look (copied from `_JJ GUI STYLES`) |
| `Cross-check scripts (30 Oct 2026)\` | The original scripts (kept for reference) |

## Ideas for later

- Pick the best online file when there are several (`#2`, `#3`...).
- Flag kept lines that look wrong (a name never seen online).
- Reading time, Subtitle style, Health check (from the ideas list). (Drift fix: done, 2 Nov 2026.)

**The no-match message points somewhere** (20 Nov 2026, v0.10). When Measure Drift finds nowhere in the film that matches (A Christmas Carol 1999: the Disney+ SRT was another cut; the 2008 "A Christmas Carol (1999)" SRT was in sync), the chart and the status line now say the subtitle file doesn't suit the film, and to look for a better-suited one or make one with Whisper (the Whisper & Cross-check workspace). The old advice to check lines in the preview or add points was dropped: it doesn't help when nothing matches.

- **Help > FFmpeg Info, 1 December**: a window showing what the app is really using: FFmpeg and FFprobe (found or not, location, version), how FFmpeg was built, searchable encoders and decoders, which GPU encoders work on this PC, anything the app needs that is missing, and Copy Report. It is `jj_ffmpeg_info_ctk.py`, the same file in Little Freddy and the Subtitle Toolbox.
- **Help > Save a Problem Report, 1 December**: the user writes what went wrong, reads the report and saves it as one zip to send themselves (nothing is sent by the app). It holds the computer and FFmpeg details, recent FFmpeg runs, program errors and settings; no films or subtitle words. User and computer names and email addresses are removed; film and folder names too unless unticked. `jj_problem_report_ctk.py` (same file in both apps). The app keeps `Problem Report Logs` beside itself.
- **Developer Mode is no longer on for everyone, 1 December**: it's on where the `DRIFT TESTING` folder is (beside the app or up to two folders above), or with `"developer_mode": true` in `settings.json` (`false` forces it off). Elsewhere there's no chip, no Developer Log menu items and no SRT or speech copies; only a short, size-limited `actions.jsonl` in `Problem Report Logs`, with no subtitle words.
