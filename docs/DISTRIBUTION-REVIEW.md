# Signal Diagnostics 1.0.0 distribution review

This review covers the current Windows browser executable and the dependency
materials for the optional Tauri desktop launcher. Signal's own code is now licensed under GPLv3.
The review does not approve the existing native build for public distribution.

## Current app-window package

The December 28 security refresh uses the official CPython 3.14.11 Windows x64 embeddable distribution and the prebuilt PyInstaller 6.22.3 bootloader. The updated notices include CPython and OpenSSL 3.5.10. The app window uses a compatible installed browser. The GPLv3 package includes matching source and relies on the Visual C++ Redistributable installed separately on Windows.

## Original browser edition

- The Python runtime is CPython 3.11.0. Its bundled Python DLL, Microsoft
  VCRUNTIME DLLs, OpenSSL DLLs and SQLite DLL were compared byte for byte with
  the official Windows x64 embeddable package. The copies matched.
- The revised packaging recipe excludes Windows API-set stubs and the Universal
  CRT DLL pulled in from unrelated directories during dependency discovery.
  Windows 10 and 11 supply these components. The recipe rejects unexpected
  binaries outside the build Python installation and checks the provenance of
  any VCRUNTIME DLLs it collects.
- The build uses the unmodified prebuilt PyInstaller 5.13.2 bootloader. Its
  license and bootloader exception appear in the combined notices. The original
  Python and frontend notices remain included. PyInstaller does not require a
  Visual Studio build to package the Python app on Windows.
- This package uses the system browser and does not contain the Tauri launcher
  or WebView2.

## Native launcher

- The supplemental notices record the Cargo-locked Windows dependency graph
  and include the copyright and license texts recovered for 231 Rust packages.
  The inventory distinguishes runtime graph dependencies from macro and build
  support. Graph membership does not establish binary inclusion.
- The five MPL-2.0 crates have exact, versioned source URLs in the notices.
  The maintainer bundle also includes the corresponding source archives, each
  verified against the SHA-256 checksum in Cargo.lock. The CSS parser family is
  on a macro or build support path, and the use of option-ext located in
  dirs-sys is configured for Unix. The source references are included
  conservatively for the entire identified MPL group.
- The WebView2 loader files from the Rust dependency were compared byte for
  byte with Microsoft.Web.WebView2 1.0.3800.47 from NuGet. They matched. The
  upstream SDK license is included in the notices. WebView2 itself is installed
  separately.
- Microsoft's Visual Studio 2026 Build Tools terms require a qualifying
  Visual Studio license for the original proprietary build. Qualification was not confirmed for that build. The existing Rust executable
  and its single-file portable package were not rebuilt or approved for release
  in this review. The single-file build therefore still contains its previous
  Python payload.
- A qualifying individual developer can use Visual Studio Community for their
  own free or paid apps. Confirm that your use qualifies before rebuilding.
  Include the updated notices, Rust standard library attributions, and MPL
  source materials with the new native package.

## Reproduce the notices

On a Windows checkout with the same Cargo lock, cached Rust dependencies, and
the Python version that contains the shipping PyInstaller, run these commands.

```powershell
python scripts/update_distribution_notices.py
python scripts/update_function_reference.py
```

The notice generator updates the supplemental section of
`Third-party notices.txt` and stages the Rust attribution HTML and the
checksum-verified MPL source archives in `dist/compliance/`. It uses Cargo
inspection commands and does not compile the Rust launcher.

## Primary references

- [CPython 3.11.0 Windows reference files](https://www.python.org/downloads/release/python-3110/)
- [PyInstaller 5.13.2 licensing](https://pyinstaller.org/en/v5.13.2/license.html)
- [Microsoft Universal CRT deployment](https://learn.microsoft.com/en-us/cpp/windows/universal-crt-deployment)
- [Microsoft WebView2 SDK 1.0.3800.47](https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.3800.47)
- [Mozilla MPL distribution guidance](https://www.mozilla.org/en-US/MPL/2.0/FAQ/#distribution)
- [Microsoft Visual Studio 2026 Build Tools terms](https://visualstudio.microsoft.com/license-terms/vs2026-ga-diagnostic-buildtools/)
- [Microsoft Visual Studio Community eligibility](https://visualstudio.microsoft.com/vs/community/)
