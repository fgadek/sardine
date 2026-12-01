# -*- mode: python ; coding: utf-8 -*-
import os
import sys

ICON = 'assets/logo.png'

SRC_DIR = os.path.join(SPECPATH, 'src')


a = Analysis(
    ['src/sardine.py'],
    pathex=[SRC_DIR],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='sardine',
    icon=ICON,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)


gui_a = Analysis(
    ['src/sardine_GUI.py'],
    pathex=[SRC_DIR],
    binaries=[],
    datas=[(ICON, 'assets')],
    hiddenimports=['sardine'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
gui_pyz = PYZ(gui_a.pure)

gui_exe = EXE(
    gui_pyz,
    gui_a.scripts,
    gui_a.binaries,
    gui_a.datas,
    [],
    name='sardine_GUI',
    icon=ICON,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

# macOS: dodatkowo aplikacja sardine_GUI.app (pomocniczy katalog
# dist/sardine_GUI_app jest usuwany przez build.sh po zbudowaniu)
if sys.platform == 'darwin':
    app_exe = EXE(
        gui_pyz,
        gui_a.scripts,
        [],
        exclude_binaries=True,
        name='sardine_GUI_app',
        icon=ICON,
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
    )
    app_coll = COLLECT(
        app_exe,
        gui_a.binaries,
        gui_a.datas,
        strip=False,
        upx=True,
        upx_exclude=[],
        name='sardine_GUI_app',
    )
    app = BUNDLE(
        app_coll,
        name='sardine_GUI.app',
        icon=ICON,
        bundle_identifier=None,
    )
