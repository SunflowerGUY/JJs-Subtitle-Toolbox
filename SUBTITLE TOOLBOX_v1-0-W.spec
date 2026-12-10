# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files
from PyInstaller.utils.hooks import collect_all

datas = [('subtitle_toolbox.ico', '.'), ('Subtitle Toolbox Icon.png', '.'), ('carbon_band.png', '.'), ('picture_subs.png', '.'), ('ARTWORK/cup-of-coffee.png', '.'), ('case_words.json', '.'), ('ARTWORK/Pale Blue Buttons/*.png', 'Pale Blue Buttons')]
binaries = []
hiddenimports = []
datas += collect_data_files('customtkinter')
datas += collect_data_files('spellchecker')
tmp_ret = collect_all('tkinterdnd2')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('winrt')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['SUBTITLE TOOLBOX_v1-0-W.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=['hooks'],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['torch', 'torchvision', 'torchaudio', 'whisper', 'numba', 'llvmlite', 'tiktoken', 'tiktoken_ext'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='SUBTITLE TOOLBOX_v1-0-W',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['subtitle_toolbox.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='SUBTITLE TOOLBOX_v1-0-W',
)
