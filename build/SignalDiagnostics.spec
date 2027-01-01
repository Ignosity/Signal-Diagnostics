# -*- mode: python ; coding: utf-8 -*-


import json
import os
import sys
from pathlib import Path

from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo,
    VarStruct, VSVersionInfo,
)

metadata = json.loads((Path(SPECPATH).parent / "src-tauri/tauri.conf.json").read_text(encoding="utf-8"))
version = metadata["version"]
exe_name = os.environ.get("SIGNAL_EXE_NAME", "SignalDiagnostics")
if exe_name not in {"SignalDiagnostics", "SignalApp"}:
    raise ValueError("Unsupported Signal executable name")
version_parts = (*map(int, version.split("-", 1)[0].split(".")), 0)
file_metadata = VSVersionInfo(
    ffi=FixedFileInfo(filevers=version_parts, prodvers=version_parts),
    kids=[
        StringFileInfo([StringTable("040904B0", [
            StringStruct("CompanyName", metadata["bundle"]["publisher"]),
            StringStruct("FileDescription", metadata["productName"] + (" app window" if exe_name == "SignalApp" else " local service")),
            StringStruct("FileVersion", version),
            StringStruct("OriginalFilename", exe_name + ".exe"),
            StringStruct("ProductName", metadata["productName"]),
            StringStruct("ProductVersion", version),
        ])]),
        VarFileInfo([VarStruct("Translation", [1033, 1200])]),
    ],
)

a = Analysis(
    ['..\\network_diagnostic.py'],
    pathex=[],
    binaries=[],
    datas=[("../LICENSE.txt", "."), ("../Third-party notices.txt", "."), ('../src-tauri/icons/icon.ico', 'src-tauri/icons'), ('../python_core/widget.ps1', 'python_core')] + [('../web/' + name, 'web') for name in ('index.html', 'app.js', 'style.css', 'inter.woff2', 'mono.woff2', 'project-links.json', 'beacons.json', 'https-regions.json', 'icmp-regions.json')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['psutil', 'tkinter', 'win32api', 'win32evtlog', 'pywintypes', 'pythoncom'],
    noarchive=False,
)
# Use Windows system components and a separately installed Visual C++ runtime.
a.binaries = [
    (dest, source, kind)
    for dest, source, kind in a.binaries
    if not Path(dest).name.lower().startswith(("api-ms-win-", "vcruntime"))
    and Path(dest).name.lower() != "ucrtbase.dll"
]
python_root = Path(sys.base_prefix).resolve()
for dest, source, _ in a.binaries:
    if not Path(source).resolve().is_relative_to(python_root):
        raise ValueError(f"Unexpected binary outside the build Python installation: {dest}")

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=exe_name,
    version=file_metadata,
    icon='../src-tauri/icons/icon.ico',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
