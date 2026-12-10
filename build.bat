@echo off
setlocal enabledelayedexpansion

echo ============================================
echo  Subtitle Toolbox - PyInstaller Build Script
echo ============================================
echo.
echo  Whisper and PyTorch are NOT built in: they come from the "Whisper Pack"
echo  folder beside the EXE (make it with make_whisper_pack.bat). Without the pack
echo  the Toolbox still runs; only Whisper can't transcribe.
echo  It is built as a folder (like JJ's Transcriber), not a single EXE.
echo.

:: --- Step 1: Find the scripts (newest first); ask only if there's more than one ---
echo Scanning for Subtitle Toolbox scripts (newest first)...
echo ---------------------------------------------------
set count=0
:: Sorted by version number, not by name: by name v0-9 came before v0-15 (29 Nov 2026).
for /f "usebackq delims=" %%f in (`powershell -NoProfile -Command "Get-ChildItem 'SUBTITLE TOOLBOX_v*-W.py' | Sort-Object { [version]($_.BaseName -replace '^.*_v(\d+)-(\d+)-W$','$1.$2') } -Descending | ForEach-Object Name"`) do (
    set /a count+=1
    set "script[!count!]=%%f"
    echo [!count!] %%f
)
if "%count%"=="0" echo ERROR: No "SUBTITLE TOOLBOX_v*-W.py" script found.& pause& exit /b 1
echo.
set choice=1
if "%count%"=="1" goto chosen
:select
set /p choice="Enter the number of the script to compile (1-%count%): "
if not defined script[%choice%] (
    echo [INVALID] Selection out of range. Please try again.
    echo.
    goto select
)
:chosen
for /f "delims=" %%i in ("!script[%choice%]!") do (
    set "chosen_script=%%i"
    set "base_name=%%~ni"
)
echo Selected Script: !chosen_script!
echo ---------------------------------------------------
echo.

:: --- The Toolbox in dist\ must be closed (checked now, not after minutes of building) ---
:: A folder with files in use can't be renamed. Only the copy in dist\ matters: an
:: installed one, or a script, can stay open.
if exist "dist\_internal" (
    ren "dist\_internal" "_internal_check" 2>nul
    if exist "dist\_internal" goto in_use
    ren "dist\_internal_check" "_internal"
)

:: --- Install required packages ---
echo [1/4] Installing dependencies...
pip install pyinstaller customtkinter Pillow tkinterdnd2 numpy pysubs2 opencv-python winrt-runtime winrt-Windows.Media.Ocr winrt-Windows.Graphics.Imaging winrt-Windows.Storage.Streams winrt-Windows.Foundation winrt-Windows.Foundation.Collections winrt-Windows.Globalization pyspellchecker
if %ERRORLEVEL% neq 0 echo ERROR: pip install failed. Make sure Python is on PATH.& pause& exit /b 1
echo.

:: --- Clean old build artifacts ---
:: The new EXE is built in dist\_new and swapped in only once it's complete, so a failed
:: build leaves the old EXE as it was, and settings.json beside it is kept (2 Nov 2026).
:: Everything goes straight into dist\ (29 Nov 2026), not a folder per version, so a
:: shortcut to dist\JJ-Subtitle-Toolbox.exe always opens the latest build.
echo [2/4] Cleaning old build artifacts and regenerating the icon...
if exist "build" rmdir /s /q "build" && echo   Removed: build\
if exist "dist\_new" rmdir /s /q "dist\_new"
set "new_dir=dist\_new\!base_name!"
python generate_ico.py
echo.

:: --- Run PyInstaller ---
:: winrt is Windows' own OCR, for Blu-ray subtitles (1 Nov 2026).
:: spellchecker brings its word lists, for Spell Check (12 Nov 2026).
:: Whisper, PyTorch and what only they use are left out: they come from the Whisper
:: Pack at run time (2 Nov 2026). hooks\hook-toolbox_whisper.py brings in the whole
:: standard library instead, as PyTorch imports parts the app itself never does.
echo [3/4] Running PyInstaller (this takes several minutes)...
python -m PyInstaller ^
    --noconfirm ^
    --distpath "dist\_new" ^
    --onedir ^
    --windowed ^
    --name "!base_name!" ^
    --icon="subtitle_toolbox.ico" ^
    --add-data "subtitle_toolbox.ico;." ^
    --add-data "Subtitle Toolbox Icon.png;." ^
    --add-data "carbon_band.png;." ^
    --add-data "picture_subs.png;." ^
    --add-data "ARTWORK\cup-of-coffee.png;." ^
    --add-data "case_words.json;." ^
    --add-data "ARTWORK\Pale Blue Buttons\*.png;Pale Blue Buttons" ^
    --collect-data customtkinter ^
    --collect-all tkinterdnd2 ^
    --collect-all winrt ^
    --collect-data spellchecker ^
    --additional-hooks-dir hooks ^
    --exclude-module torch ^
    --exclude-module torchvision ^
    --exclude-module torchaudio ^
    --exclude-module whisper ^
    --exclude-module numba ^
    --exclude-module llvmlite ^
    --exclude-module tiktoken ^
    --exclude-module tiktoken_ext ^
    "!chosen_script!"
if %ERRORLEVEL% neq 0 goto build_failed
echo.

:: --- FFmpeg beside the EXE: the Toolbox keeps its own (9 Dec 2026) ---
:: A copy in this folder wins (to change version, put it here). Otherwise the one already
:: in dist\ is left as it is. Little Freddy's is only taken when dist\ has none yet.
echo [4/4] Checking FFmpeg and ffprobe beside the EXE, and putting the new EXE in place...
set "freddy=..\LITTLE FREDDY"
for %%n in (ffmpeg ffprobe) do (
    if exist "%%n.exe" (
        copy /y "%%n.exe" "!new_dir!\%%n.exe" >nul
        echo   %%n: copied from this folder
    ) else if exist "dist\%%n.exe" (
        echo   %%n: kept the one already in dist
    ) else if exist "!freddy!\%%n.exe" (
        copy /y "!freddy!\%%n.exe" "!new_dir!\%%n.exe" >nul
        echo   %%n: none in dist yet, copied Little Freddy's
    ) else (
        echo   WARNING: no %%n.exe found. Put one in dist beside the EXE.
    )
)
:: The help file beside the EXE (5 Nov 2026): remade from HELP\help_source.html, so it has this version.
if exist "HELP\make_help.py" python "HELP\make_help.py"
if exist "Subtitle Toolbox Help.html" copy /y "Subtitle Toolbox Help.html" "!new_dir!\" >nul && echo   Help: Subtitle Toolbox Help.html
:: --- Into dist\. settings.json, Recovery and anything else there are left alone. ---
if exist "dist\_internal_old" rmdir /s /q "dist\_internal_old"
if exist "dist\_internal" ren "dist\_internal" "_internal_old" 2>nul
if exist "dist\_internal" goto swap_failed
move "!new_dir!\_internal" "dist\" >nul
if not exist "dist\_internal" (
    ren "dist\_internal_old" "_internal"
    goto swap_failed
)
:: The version-numbered EXE, for our own use, and the same EXE under the name that never
:: changes: for the shortcut, upgrades and the installer.
copy /y "!new_dir!\!base_name!.exe" "dist\" >nul
if errorlevel 1 goto swap_failed
copy /y "!new_dir!\!base_name!.exe" "dist\JJ-Subtitle-Toolbox.exe" >nul
if errorlevel 1 goto swap_failed
:: Older versions' EXEs aren't kept: their scripts can build them again.
for %%f in ("dist\SUBTITLE TOOLBOX_v*-W.exe") do if /i not "%%~nxf"=="!base_name!.exe" del /q "dist\%%~nxf" && echo   Removed old EXE: %%~nxf
for %%f in (ffmpeg.exe ffprobe.exe "Subtitle Toolbox Help.html") do if exist "!new_dir!\%%~f" move /y "!new_dir!\%%~f" "dist\" >nul
rmdir /s /q "dist\_new" 2>nul
if exist "dist\_internal_old" rmdir /s /q "dist\_internal_old"
if exist "dist\_internal_old" echo   NOTE: couldn't remove "dist\_internal_old": delete it by hand.
echo.
echo  Build complete!
echo.
echo  Output: dist\JJ-Subtitle-Toolbox.exe  (always the latest build)
echo          dist\!base_name!.exe
echo  Keep the whole dist folder together: the EXE needs its _internal folder,
echo  ffmpeg.exe and ffprobe.exe beside it.
echo  For Whisper ^& Cross-check, put the "Whisper Pack" folder beside the EXE too
echo  (or leave it in the project folder: the EXE in dist\ finds it there).
if not exist "Whisper Pack" echo  NOTE: No Whisper Pack yet: run make_whisper_pack.bat to make one.
echo.
:: --- Which of the app's packages have updates: only shown, nothing installed (31 Oct 2026) ---
if exist "check_updates.py" python check_updates.py pyinstaller customtkinter Pillow tkinterdnd2 openai-whisper torch numpy numba tiktoken pysubs2 opencv-python winrt-runtime pyspellchecker
echo ============================================
goto end

:in_use
echo ERROR: The Subtitle Toolbox in dist\ is open (or a window or command prompt is
echo  inside dist\_internal). Close it and build again. Nothing has been changed.
if not "%~1"=="nopause" pause
exit /b 1

:build_failed
echo.
echo ERROR: PyInstaller build failed. See output above.
echo  The old EXE in dist\ hasn't been touched.
if not "%~1"=="nopause" pause
exit /b 1

:swap_failed
echo.
echo ERROR: The new EXE was built, but couldn't be put into dist\:
echo  something there is open (the Toolbox itself, or a window or command prompt in dist\_internal).
echo  Close it and build again.
if not "%~1"=="nopause" pause
exit /b 1

:end
if not "%~1"=="nopause" pause
