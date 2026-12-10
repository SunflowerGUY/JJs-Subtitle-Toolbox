"""
Screenshots for the help file -- JJ's Subtitle Toolbox (5 Nov 2026; 7 Nov 2026: the fake film).

Opens a test copy of the newest script with "Saturday Matinee (1954)", the Toolbox's own test
film (FAKE MOVIE SCENES\\make_matinee.py: Adrian's AI-made scenes, made-up lines spoken by
Windows' voices, an SRT timed for a 23.976 fps copy). No frame or line from a real film
appears in the help (Adrian, 7 Nov 2026). Goes through each workspace and saves a picture of
it in HELP\\images (JPEG, for a small help file). No real message boxes or file dialogs are
shown, the settings and the developer log are left alone.

    python make_help_shots.py
"""
import glob
import importlib.util
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
IMAGES = os.path.join(HERE, "images")
FILM = os.path.join(APP, "TEST VIDEO", "Saturday Matinee (1954).mp4")
FILM_SRT = os.path.join(APP, "TEST VIDEO", "Saturday Matinee (1954)-en.srt")
SIZE = (1600, 900)
AT = 21.0       # "Did you bring the sandwiches...": the beach, the first lines

sys.path.insert(0, APP)
script = max(glob.glob(os.path.join(APP, "SUBTITLE TOOLBOX_v*-W.py")),     # by number: v0-14 is after v0-9
             key=lambda p: [int(n) for n in re.findall(r"\d+", os.path.basename(p))])
spec = importlib.util.spec_from_file_location("toolbox_for_help", script)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
for name in ("showerror", "showinfo", "showwarning"):
    setattr(m.messagebox, name, lambda *a, **k: None)
for name in ("askyesno", "askyesnocancel", "askokcancel"):
    setattr(m.messagebox, name, lambda *a, **k: True)
m.filedialog.asksaveasfilename = lambda **k: ""
m.filedialog.askopenfilename = lambda **k: ""
m.filedialog.askopenfilenames = lambda **k: ()
m.SubtitleToolbox._maximise = lambda self: None
m.SubtitleToolbox._save_settings = lambda self: None   # the real settings.json is left alone
m.SubtitleToolbox._recent_add = lambda self, *a, **k: None

from PIL import ImageGrab   # noqa: E402

os.makedirs(IMAGES, exist_ok=True)
app = m.SubtitleToolbox()
app._devlog.on = False
app._show_subs_var.set(True)
app.geometry(f"{SIZE[0]}x{SIZE[1]}+0+0")


def pump(seconds=0.5):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def shot(name):
    pump(1.2)
    app.lift()
    app.attributes("-topmost", True)
    pump(0.3)
    x, y = app.winfo_rootx(), app.winfo_rooty()
    image = ImageGrab.grab((x, y, x + app.winfo_width(), y + app.winfo_height())).convert("RGB")
    image.save(os.path.join(IMAGES, name + ".jpg"), quality=86, optimize=True)
    app.attributes("-topmost", False)
    print("saved", name)


# the downloaded-style SRT, with a broken line added (for the editor's problems), as a test SRT
import tempfile                                       # noqa: E402
work = tempfile.mkdtemp(prefix="help_shots_")
srt = os.path.join(work, os.path.basename(FILM_SRT))      # its own name shows in the Files card
shutil.copy(FILM_SRT, srt)
text = open(srt, encoding="utf-8").read().rstrip("\n")
open(srt, "w", encoding="utf-8").write(text + '\n\n999\n00:31:20,741 --> 00:31:21,841\n<font color="\n')

pump(1)
shot("start")                               # the app as it opens
app._open_video(FILM)
pump(3)
app._open_subtitles(srt)
pump(1)
app._go_to_time(AT)
pump(2)

# Automatic Timing: measured (a frame-rate mismatch), then corrected
app._set_workspace(app._DRIFT)
pump(1)
app._measure_drift()
t0 = time.time()
while app._drift["job"] is not None and time.time() - t0 < 180:
    pump(0.5)
app._go_to_time(AT)
shot("automatic")
app._apply_drift()
app._go_to_time(AT)
shot("automatic_after")

app._set_workspace(app._TIMING)
shot("manual")

app._set_workspace(app._ADVANCED)
t0 = time.time()
while app._adv["job"] is not None and time.time() - t0 < 180:
    pump(0.5)
app._adv_select(2)
shot("advanced")

app._set_workspace(app._EDITOR)
pump(1)
app._ed_select(2)
pump(0.5)
shot("editor")
app._ed_cell_open(2)
pump(0.5)
shot("editor_typing")
app._ed_cell_close(False)
app._ed_only_problems.set(True)
app._ed_sync(force=True)
app._ed_select(len(app._subs["cues"]) - 1, seek=False)
shot("editor_problems")
app._ed_only_problems.set(False)
app._ed_sync(force=True)

app._set_workspace(app._WHISPER)
log = app._wh["log"]          # it names the user's own folders (C:\Users\<name>\...): not for the web
log.configure(state="normal")
log.delete("1.0", "end")
log.configure(state="disabled")
shot("whisper")

# Get Whisper... (0.18): the row that shows when there is no Whisper Pack. The real pack is beside the
# app, so the row is put in by hand, with the log line that goes with it (no names of the user's folders).
w = app._wh
m.tw.recommend_pack = lambda *a_: ("GTX", "This PC has an NVIDIA graphics card: the GTX pack suits it.")
w["packrow"].pack(fill="x", pady=(0, 8), before=w["packrow"].master.pack_slaves()[2])
app._whisper_log("Whisper isn't installed, so it can't transcribe. " + m.tw.pack_advice(button=True).replace("\n", " "))
shot("whisper_get")
w["packrow"].pack_forget()
log.configure(state="normal")
log.delete("1.0", "end")
log.configure(state="disabled")

app._set_workspace(app._CONVERT)
app._add_convert_files([srt])
shot("converter")

# subtitles only, no film
app._close_project()
pump(1)
app._open_subtitles(srt)
app._set_workspace(app._EDITOR)
pump(1)
app._ed_select(10)
shot("editor_no_film")

# The Subtitle Band, on a CinemaScope clip made from FAKE MOVIE SCENES\Old West 02.jpg (11 Nov 2026):
#   ffmpeg -loop 1 -framerate 25 -i "Old West 02.jpg" -f lavfi -i anullsrc=r=48000:cl=stereo -t 20
#     -vf "crop=1368:570:4:112,scale=1920:800:flags=lanczos:out_color_matrix=bt709,setsar=1,
#          pad=1920:1080:0:140:black,format=yuv420p" -colorspace bt709 -color_primaries bt709
#     -color_trc bt709 -c:v libx264 -crf 18 -c:a aac "Saturday Matinee (1954) - Scope.mp4"
# with "Saturday Matinee (1954) - Scope.srt" (two made-up lines) beside it in the Toolbox's TEST VIDEO.
app._close_project()
pump(1)
app._show_band_var.set(True)
app._open_video(os.path.join(APP, "TEST VIDEO", "Saturday Matinee (1954) - Scope.mp4"))
t0 = time.time()
while app._band_view["box"] is None and time.time() - t0 < 30:
    pump(0.3)
app._open_subtitles(os.path.join(APP, "TEST VIDEO", "Saturday Matinee (1954) - Scope.srt"))
pump(1)
app._set_workspace(app._TIMING)
pump(1)
app._go_to_time(5.0)
shot("band")

shutil.rmtree(work, ignore_errors=True)
app._recovery_drop()
app.destroy()
