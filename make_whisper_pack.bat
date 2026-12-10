@echo off
echo ============================================
echo  Subtitle Toolbox - Make the Whisper Pack
echo ============================================
echo.
echo  Whisper and PyTorch go in a "Whisper Pack" folder beside the Toolbox,
echo  not inside its EXE. This downloads them from their official sources
echo  (PyPI and pytorch.org). It needs Python 3.14 from python.org, and takes
echo  a while: the downloads are large.
echo.
echo  [1] GTX - NVIDIA GTX 750 to RTX 40 series (CUDA 12.6), about 4.3 GB
echo  [2] RTX - NVIDIA RTX 20 to RTX 50 series, driver 580 or newer (CUDA 13.0)
echo  [3] CPU - AMD, Intel or no graphics card, about 0.9 GB
echo.
set choice=1
set /p choice="Which pack (1, 2 or 3, Enter for GTX)? "
set variant=gpu
if "%choice%"=="2" set variant=rtx
if "%choice%"=="3" set variant=cpu
echo.
py -3.14 make_whisper_pack.py %variant% 2>nul || python make_whisper_pack.py %variant%
echo.
pause
