# Build and release Signal Diagnostics

This guide is for maintaining the Windows package. For using it, see the [user guide](docs/USER-GUIDE.md). For an explanation of the source, see the [codebase guide](docs/CODEBASE.md).

## Run from source on Windows

Use Python 3.10 or newer, Node.js and npm. The packaged Windows app includes Python and the compiled interface. Run these commands from the repository root in PowerShell.

```powershell
npm ci --no-audit
npx --no-install esbuild web/main.jsx --bundle --minify --outfile=web/app.js
py network_diagnostic.py
```

Open **Network Diagnostic.pyw** for the same browser-mode workflow without typing the command. You can inspect the terminal arguments with `py network_diagnostic.py --help`. The terminal runner also supports active checks after authorized-use acceptance.

## Verify locally

```powershell
py -B -m unittest discover -s tests
npm install --no-audit --prefix node_modules/.ui-verification jsdom@31
node tests/clear-results.cjs
node tests/health.cjs
node tests/advanced.cjs
```

Use a Node version supported by jsdom 31. The temporary UI dependency is confined to the ignored `node_modules` folder. The scripts boot the actual bundled JS with mocked endpoint responses.

| Test files | Coverage |
| --- | --- |
| `test_local_api.py`, `test_clear_preference.py`, `test_workspace.py` | Local requests, scope and audit checks, settings persistence, subnet and development fixtures |
| `test_speed.py`, `test_advanced.py` | Paced loopback transfers, latency under load, trend persistence, counters and display preferences |
| `test_health.py`, `test_beacons.py` | Link changes and outages, allowlisted targets, protocol priority and missing replies |
| `clear-results.cjs`, `health.cjs`, `advanced.cjs` | Rerun confirmation, ratings, charts, map, display, navigation, and redacted exports |
| `layout_check.py` | Optional real-browser layout smoke test at several widths, configured for Brave on Windows |

Run `py -B tests/layout_check.py` if Brave is installed at the path listed in that script. Automated tests use fixtures, mocks, or loopback peers for active measurements.

Refresh and verify the [function reference](docs/FUNCTION-REFERENCE.md) after editing source comments or function signatures.

```powershell
python scripts/update_function_reference.py
python scripts/update_function_reference.py --check
```

## License materials

Signal Diagnostics is licensed under GPL-3.0-only. Include the exact source archive alongside each executable distribution. It must contain the original source, frontend and Rust dependency lockfiles, and the scripts and configuration needed to build it. Include the license and applicable third-party notices with the executables. The app-window edition uses the Microsoft Visual C++ v14 Redistributable installed separately on Windows.

Read the [Windows distribution review](docs/DISTRIBUTION-REVIEW.md) for the
browser-only package, Microsoft runtime provenance, and native build-tool
license requirements. Regenerate the third-party notices and stage exact MPL
source and Rust standard library attributions before packaging a new native build.

## Build the two executables

1. Confirm the version and publisher in `src-tauri/tauri.conf.json`. Set the same package version in `src-tauri/Cargo.toml` and update the affected entry in `src-tauri/Cargo.lock`.
2. Build the React bundle from the latest JSX and CSS assets using the esbuild command above.
3. With PyInstaller installed in the Windows Python environment, run `pyinstaller --noconfirm --distpath dist/staging build/SignalDiagnostics.spec`. The spec writes product metadata from the Tauri config and includes the notice files and interface assets.
4. From `src-tauri`, build the native launcher using `cargo build --release --locked`. Install Rust with its Windows MSVC target, the Visual Studio C++ build tools, and a Windows SDK for this optional build. Copy `target/release/signal-desktop.exe` beside the staged Python executable. If `CARGO_TARGET_DIR` is set, use that directory's release output.
5. Include the files below and test from a clean staging folder. The launcher requires WebView2 at runtime. The spec builds a windowed Python executable.

```text
Signal-Windows-x64.zip
  signal-desktop.exe
  SignalDiagnostics.exe
  README.txt
  LICENSE.txt
  Third-party notices.txt
  docs/
    USER-GUIDE.md
    PRIVACY.md
```

Use `docs/START-HERE.txt` as the ZIP's `README.txt`. The codebase guide and this maintainer document are for the source checkout. Keep the release ZIP focused on the runnable application and its user documentation.

## Build the app-window edition

The published app-window package uses 64-bit CPython 3.14.11 and PyInstaller 6.22.3. Build the frontend first. To match the published package, use CPython 3.14.11 and confirm the version before proceeding. A regular Python installation can set up its build environment with these commands.

~~~powershell
py -3.14 --version
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install PyInstaller==6.22.3
~~~

Use that interpreter for the build below. If you already have a separate Python environment with the matching PyInstaller version, substitute its interpreter path. The app window uses an installed Chrome, Brave, or Edge browser.

```powershell
$env:SIGNAL_EXE_NAME = "SignalApp"
try {
    .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --distpath dist/app-build build/SignalDiagnostics.spec
    if ($LASTEXITCODE -ne 0) { throw "App-window build failed" }
} finally {
    Remove-Item Env:SIGNAL_EXE_NAME
}
```

`SignalApp.exe` chooses app-window mode by default. Use `--gui` to open
a normal browser tab. You can also test the source with
`py network_diagnostic.py --app-window`.

## Build the single-file desktop launcher

Build the Python executable first, then point the Rust build at that staged or
existing executable. Cargo embeds those exact bytes. The release still needs
WebView2 on the destination computer.

```powershell
$env:SIGNAL_EMBED_BACKEND = (Resolve-Path dist/SignalDiagnostics.exe).Path
try {
    cargo build --manifest-path src-tauri/Cargo.toml --release --locked
    if ($LASTEXITCODE -ne 0) { throw "Portable launcher build failed" }
    Copy-Item -LiteralPath src-tauri/target/release/signal-desktop.exe -Destination dist/SignalPortable.exe
} finally {
    Remove-Item Env:SIGNAL_EMBED_BACKEND
}
```

If you use a custom `CARGO_TARGET_DIR`, copy from that directory instead.
A build without `SIGNAL_EMBED_BACKEND` expects the Python EXE alongside the Rust
launcher. Keep the single-file output under its own name. To verify it, copy only
`SignalPortable.exe` to an empty folder and run it. Check that the window loads
and that closing it ends the backend process. Include the user guide, license,
and notices in any ZIP you share.

## Before sharing

- Verify that Windows file properties and **Preferences → About** show the same version and publisher. Unzip into a fresh folder, then open both launchers.
- Check that the license and notices open offline. Verify the ZIP contents. Run a local test, cancel a live run, and validate the redacted export path.
- Review dependency notices and any new bundled assets against the actual package. Auxiliary development tools should be reviewed separately if added to a future distribution.
- Include the matching source archive in the Windows ZIP, and verify that it contains the build recipe and the source used to build the release. The About screen links to the GitHub source repository.
- For wider distribution, consider signing both executables and testing on clean Windows 10 and 11 machines. Record the archive checksum after packaging with `Get-FileHash -Algorithm SHA256 dist/Signal-Windows-x64.zip`. Share that value alongside the download when it becomes available.
