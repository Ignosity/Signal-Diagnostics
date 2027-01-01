"""Regenerate the maintainer's source-linked index of documented functions."""

import argparse
import ast
from dataclasses import dataclass
from pathlib import Path
import re
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "FUNCTION-REFERENCE.md"
JS_DECLARATION = re.compile(
    r"^\s*(?:export )?(?:async )?function (\w+)\s*(\(.*)"
    r"|^\s*const (\w+)\s*=\s*memo\(function \w+\s*(\(.*)"
    r"|^\s*const (\w+)\s*=\s*(?:async )?(\w+|\([^()]*\))\s*=>"
    r"|^\s*(reset|pause|toggle)\s*(?:\:\s*)?(\(.*)"
)
RUST_DECLARATION = re.compile(r"^\s*(?:(?:pub|unsafe) )*(fn|struct) (\w+)(.*)")


@dataclass
class Entry:
    """One documented symbol, including its signature and source location."""

    signature: str
    line: int
    description: str


def python_entries(path):
    """Yield Python classes and functions, including methods and nested helpers."""
    tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))

    def visit(node, prefix=""):
        """Track class and function names recursively for qualified index entries."""
        for child in ast.iter_child_nodes(node):
            if not isinstance(child, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                yield from visit(child, prefix)
                continue
            name = prefix + child.name
            doc = ast.get_docstring(child)
            if not doc:
                raise ValueError(f"{path.relative_to(ROOT)}:{child.lineno} missing docstring for {name}")
            if isinstance(child, ast.ClassDef):
                signature = "class " + name
            else:
                signature = f"{name}({ast.unparse(child.args)})"
                if child.returns:
                    signature += " -> " + ast.unparse(child.returns)
                if isinstance(child, ast.AsyncFunctionDef):
                    signature = "async " + signature
            yield Entry(signature, child.lineno, " ".join(doc.split()))
            yield from visit(child, name + ".")

    yield from visit(tree)


def js_parameters(text):
    """Extract one parameter list from a named declaration or compact arrow helper."""
    if not text.startswith("("):
        return "(" + text + ")"
    depth = 0
    for i, char in enumerate(text):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if not depth:
                return text[:i+1]
    return text + "…"


def js_entries(path):
    """Match documented named functions, local arrows, and returned control methods."""
    doc = []
    in_comment = False
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("/**"):
            in_comment = not stripped.endswith("*/")
            text = stripped[3:].removesuffix("*/").strip()
            doc = [text] if text else []
            continue
        if in_comment:
            if stripped.endswith("*/"):
                in_comment = False
            text = stripped.removeprefix("*").removesuffix("*/").strip()
            if text and stripped != "*/":
                doc.append(text)
            continue
        match = JS_DECLARATION.match(line)
        if match:
            name, params = (group for group in match.groups() if group is not None)
            if not doc:
                raise ValueError(f"{path.relative_to(ROOT)}:{number} missing function documentation for {name}")
            yield Entry(name + js_parameters(params), number, " ".join(doc))
        if stripped:
            doc = []


def rust_entries(path):
    """Pair Rust item signatures with their adjacent rustdoc comments."""
    doc = []
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("///"):
            doc.append(stripped[3:].strip())
            continue
        match = RUST_DECLARATION.match(line)
        if match:
            if not doc:
                raise ValueError(f"{path.relative_to(ROOT)}:{number} missing rustdoc for {match[2]}")
            signature = stripped.split("{", 1)[0].strip().removesuffix(";")
            yield Entry(signature, number, " ".join(doc))
        if stripped:
            doc = []


def render():
    """Build a stable Markdown index from checked-in source, excluding generated code."""
    sections = [
        ("Python application", sorted(ROOT.glob("*.py")) +
         sorted((ROOT / "python_core").glob("*.py")) +
         sorted((ROOT / "adapters").rglob("*.py")) +
         sorted((ROOT / "scripts").glob("*.py")), python_entries),
        ("React and JavaScript", sorted((ROOT / "web").glob("*.jsx")) +
         [ROOT / "web" / "session.js"], js_entries),
        ("Rust launcher", sorted((ROOT / "src-tauri" / "src").glob("*.rs")) +
         [ROOT / "src-tauri" / "build.rs"], rust_entries),
        ("Python tests and fixtures", sorted((ROOT / "tests").glob("*.py")), python_entries),
    ]
    intro = """# Signal Diagnostics function reference

Use browser or editor search to find a symbol. Each entry links to the file that owns it and includes the signature, return behavior, or side effects from its inline documentation. Start with the [codebase walkthrough](CODEBASE.md) for data flow.

The index includes named production Python, React and Rust functions, local helpers, and Python test fixtures. Inline React event callbacks are explained by the component or hook that owns them. The generated bundle and dependency code are outside the index.

Regenerate this file after changing function documentation or signatures with `python scripts/update_function_reference.py`. Run it with `--check` to verify coverage and freshness.

"""
    out = [intro.rstrip()]
    count = 0
    for heading, paths, extractor in sections:
        out.extend(["", f"## {heading}"])
        for path in paths:
            entries = list(extractor(path))
            if not entries:
                continue
            relative = path.relative_to(ROOT).as_posix()
            link = "../" + quote(relative)
            out.extend(["", f"### [{relative}]({link})", ""])
            for entry in sorted(entries, key=lambda item: item.line):
                out.append(f"- [`{entry.signature}`]({link}#L{entry.line}) — {entry.description}")
            count += len(entries)
    out.extend(["", "## Script entry points", "",
                "- [Network Diagnostic.pyw](../Network%20Diagnostic.pyw) calls the Python browser launcher.",
                "- [python_core/widget.ps1](../python_core/widget.ps1) runs the tray and overlay. Its timer reads the local status snapshot and stops when the backend exits.",
                "- [src-tauri/make-icon.ps1](../src-tauri/make-icon.ps1) generates the native multi-resolution icon.",
                "- [build/SignalDiagnostics.spec](../build/SignalDiagnostics.spec) defines which files, resources, and version metadata enter the Python executable."])
    return "\n".join(out) + "\n", count


def main():
    """Generate the index or exit with an error if the checked-in copy is stale."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate documentation without writing files.")
    options = parser.parse_args()
    output, count = render()
    if options.check:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding="utf-8") != output:
            parser.exit(1, "Function reference is out of date. Regenerate it without --check.\n")
    else:
        OUTPUT.write_text(output, encoding="utf-8")
    print(f"Documented symbols checked: {count}")


if __name__ == "__main__":
    main()
