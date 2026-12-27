#!/usr/bin/env python3
"""Syntax-check ASKOZERO-owned Python sources without scanning bundled runtimes.

The runtime_bundle directory contains a separately versioned CPython distribution
and third-party runtime payloads. Those files must be validated by their own
interpreter/runtime smoke checks, not parsed by the build venv interpreter.
"""
from __future__ import annotations

import sys
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON_ROOT = ROOT / "python"
EXCLUDED_TOP_LEVEL_DIRS = {"runtime_bundle", "__pycache__"}


def iter_project_sources(root: Path = PYTHON_ROOT):
    """Yield first-party .py files while excluding generated runtime payloads."""
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root)
        if any(part in EXCLUDED_TOP_LEVEL_DIRS for part in relative.parts):
            continue
        if "__pycache__" in relative.parts:
            continue
        yield path


def check_source(path: Path) -> None:
    # tokenize.open honors PEP 263 source encoding cookies. compile() performs
    # the same grammar/bytecode compilation check without writing .pyc files.
    with tokenize.open(path) as handle:
        source = handle.read()
    compile(source, str(path), "exec", dont_inherit=True)


def main() -> int:
    sources = list(iter_project_sources())
    if not sources:
        print(f"No ASKOZERO Python source files found under {PYTHON_ROOT}", file=sys.stderr)
        return 2

    failures: list[tuple[Path, SyntaxError]] = []
    for path in sources:
        try:
            check_source(path)
        except (SyntaxError, UnicodeError, OSError) as exc:
            if isinstance(exc, SyntaxError):
                failures.append((path, exc))
            else:
                print(f"ERROR {path.relative_to(ROOT)}: {exc}", file=sys.stderr)
                return 1

    if failures:
        for path, exc in failures:
            location = f"line {exc.lineno}" if exc.lineno else "unknown line"
            print(f"ERROR {path.relative_to(ROOT)} ({location}): {exc.msg}", file=sys.stderr)
        return 1

    print(
        f"Python source check passed: {len(sources)} ASKOZERO-owned modules; "
        "bundled runtime_bundle excluded and validated separately."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
