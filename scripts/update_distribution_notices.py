"""Collect versioned Windows launcher notices and upstream source references."""

import argparse
from collections import defaultdict
from hashlib import sha256
from importlib.metadata import distribution
import json
from pathlib import Path
import re
import shutil
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[1]
TARGET = "x86_64-pc-windows-msvc"
MARKER = "\n\n=== Signal Diagnostics Windows build notices ===\n"
FALLBACK = {
    "alloc-stdlib": "alloc-stdlib-BSD.txt",
    "webview2-com": "webview2-rs-MIT.txt",
    "webview2-com-macros": "webview2-rs-MIT.txt",
    "webview2-com-sys": "webview2-rs-MIT.txt",
    "selectors": "MPL-2.0.txt",
}


def cargo_output(*args):
    """Run a read-only Cargo inspection against the locked Windows dependencies."""
    command, *options = args
    return subprocess.check_output(
        ["cargo", command, "--manifest-path", str(ROOT / "src-tauri/Cargo.toml"),
         "--locked", "--offline", *options], text=True, encoding="utf-8",
    )


def windows_dependencies():
    """Return exact normal and macro packages, along with the target runtime graph."""
    metadata = json.loads(cargo_output("metadata", "--format-version", "1", "--filter-platform", TARGET))
    root = metadata["resolve"]["root"]
    nodes = {item["id"]: item for item in metadata["resolve"]["nodes"]}
    packages = {item["id"]: item for item in metadata["packages"]}
    pending = [root]
    ids = set()
    while pending:
        key = pending.pop()
        if key in ids:
            continue
        ids.add(key)
        pending.extend(dep["pkg"] for dep in nodes[key]["deps"]
                       if any(kind["kind"] is None for kind in dep["dep_kinds"]))
    runtime = set(re.findall(
        r"^([^\s]+) v([^\s|]+)",
        cargo_output("tree", "--target", TARGET, "--edges", "normal,no-proc-macro",
                     "--prefix", "none", "--format", "{p}|{l}"), flags=re.MULTILINE,
    ))
    return sorted((packages[key] for key in ids - {root}), key=lambda p: (p["name"], p["version"])), runtime


def notice_files(package):
    """Locate the package's license and notice files, including pinned upstream fallbacks."""
    directory = Path(package["manifest_path"]).parent
    files = set(path for path in directory.iterdir() if path.is_file() and re.match(
        r"^(licen[cs]e|copying|copyright|notice|unlicense)([._-].+)?$", path.name, re.I))
    files.update(path for path in (directory / "LICENSES").glob("*") if path.is_file())
    if package["license_file"]:
        files.add(directory / package["license_file"])
    if not files and package["name"] in FALLBACK:
        files.add(ROOT / "legal" / FALLBACK[package["name"]])
    if not files:
        raise ValueError(f"Missing license text for {package['name']} {package['version']}")
    return sorted(files)


def copy_mpl_sources(packages, output):
    """Copy exact, checksum-verified crate source archives for the MPL entries."""
    lock = tomllib.loads((ROOT / "src-tauri" / "Cargo.lock").read_text(encoding="utf-8"))
    checksums = {(item["name"], item["version"]): item.get("checksum") for item in lock["package"]}
    sources = output / "sources"
    sources.mkdir(parents=True, exist_ok=True)
    copied = []
    for package in packages:
        if "MPL-2.0" not in (package["license"] or ""):
            continue
        name = package["name"]
        version = package["version"]
        directory = Path(package["manifest_path"]).parent
        registry = directory.parents[2]
        archive = registry / "cache" / directory.parent.name / f"{name}-{version}.crate"
        expected = checksums[name, version]
        if not expected or sha256(archive.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Crate checksum mismatch: {archive.name}")
        shutil.copyfile(archive, sources / archive.name)
        copied.append(archive.name)
    return copied


def render(packages, runtime):
    """Render a dependency inventory followed by deduplicated upstream notice text."""
    indexed = {}
    uses = defaultdict(list)
    rows = []
    for p in packages:
        name, version = p["name"], p["version"]
        label = f"{name} {version}"
        refs = []
        if not p["license"] and not p["license_file"]:
            raise ValueError(f"No license declaration for {label}")
        for path in notice_files(p):
            content = path.read_text(encoding="utf-8-sig")
            if not content.strip():
                raise ValueError(f"Empty license for {label}: {path.name}")
            signature = sha256(content.encode("utf-8")).hexdigest()
            number = indexed.setdefault(signature, (len(indexed) + 1, content))[0]
            uses[number].append(f"{label} ({path.name})")
            if number not in refs:
                refs.append(number)
        role = "Windows runtime graph" if (name, version) in runtime else "macro or build support"
        rows.append(f"{label} | {p['license'] or p['license_file']} | {role} | notice {', '.join(map(str, refs))}")
        if "MPL-2.0" in (p["license"] or ""):
            rows.append(f"  MPL source: https://static.crates.io/crates/{name}/{name}-{version}.crate")
    pyinstaller = distribution("pyinstaller")
    pyinstaller_notice = next(p for p in pyinstaller.files if p.name == "COPYING.txt")
    pyinstaller_text = pyinstaller.locate_file(pyinstaller_notice).read_text(encoding="utf-8-sig")
    blocks = [
        "These supplemental notices cover the current Windows Python bundle and the Rust launcher build graph. "
        "The browser-only package does not contain the Rust launcher.",
        f"PyInstaller {pyinstaller.version}\n\n" + pyinstaller_text,
        "Microsoft Windows runtime components\n\n"
        "The Python build uses Windows 10/11 for its system API sets and Universal CRT. "
        "The package relies on the separate Microsoft Visual C++ v14 Redistributable (x64) installation. "
        "The additional Windows redistribution conditions appear above in the Python notices.\n"
        "https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files\n"
        "https://visualstudio.microsoft.com/license-terms/\n\n"
        "The desktop launcher uses Microsoft WebView2 SDK loader code, version 1.0.3800.47. "
        "The Evergreen WebView2 Runtime is installed separately. The SDK's redistribution notice follows.\n"
        "https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.3800.47\n\n"
        + (ROOT / "legal" / "Microsoft-WebView2-SDK-1.0.3800.47.txt").read_text(encoding="utf-8-sig"),
        "Rust standard library\n\n"
        "The launcher uses the Rust standard library and compiler runtime. The Rust release's component "
        "attributions are available in licenses/Rust-COPYRIGHT-library.html when distributing the launcher.\n"
        "https://github.com/rust-lang/rust/tree/1.100.1/library",
        "Rust normal dependency inventory for " + TARGET + "\n\n"
        "Cargo build-graph membership does not prove a crate is present in the final machine code. "
        "MPL source links below identify unchanged, version-matched upstream crates. "
        "Their component rights remain available to recipients under MPL 2.0.\n\n"
        + "\n".join(rows),
    ]
    blocks.extend(f"Rust notice {number}\nApplies to: {', '.join(uses[number])}\n\n{content}"
                  for number, content in indexed.values())
    return "\n\n".join(blocks).rstrip() + "\n"


def main():
    """Update the consolidated notices and stage Rust source archives and compiler notices."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "compliance")
    options = parser.parse_args()
    packages, runtime = windows_dependencies()
    output = options.output
    output.mkdir(parents=True, exist_ok=True)
    content = render(packages, runtime)
    sources = copy_mpl_sources(packages, output)
    sysroot = Path(subprocess.check_output(["rustc", "--print", "sysroot"], text=True).strip())
    shutil.copyfile(sysroot / "share/doc/rust/COPYRIGHT-library.html", output / "Rust-COPYRIGHT-library.html")

    notices = ROOT / "Third-party notices.txt"
    original = notices.read_text(encoding="utf-8-sig").split(MARKER, 1)[0]
    notices.write_text(original.rstrip() + MARKER + content, encoding="utf-8")
    print(f"Updated notices for {len(packages)} Rust packages. Verified {len(sources)} MPL source archives.")


if __name__ == "__main__":
    main()
