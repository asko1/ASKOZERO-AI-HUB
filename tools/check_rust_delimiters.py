#!/usr/bin/env python3
"""Lightweight Rust delimiter validation used when rustc is unavailable.

This checks balanced (), [] and {} after skipping comments and Rust string/char
literals. It is not a Rust parser and never replaces cargo check/test.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAIRS = {")": "(", "]": "[", "}": "{"}


def delimiter_errors(source: str) -> list[str]:
    stack: list[tuple[str, int]] = []
    errors: list[str] = []
    index = 0
    while index < len(source):
        if source.startswith("//", index):
            end = source.find("\n", index + 2)
            index = len(source) if end < 0 else end + 1
            continue
        if source.startswith("/*", index):
            depth = 1
            index += 2
            while index < len(source) and depth:
                if source.startswith("/*", index):
                    depth += 1
                    index += 2
                elif source.startswith("*/", index):
                    depth -= 1
                    index += 2
                else:
                    index += 1
            if depth:
                errors.append("unterminated block comment")
                break
            continue

        raw = re.match(r"(?:br|cr|r)(#*)\"", source[index:]) if source[index] in "rbc" else None
        if raw:
            terminator = '"' + raw.group(1)
            end = source.find(terminator, index + raw.end())
            if end < 0:
                errors.append(f"unterminated raw string at line {source.count(chr(10), 0, index) + 1}")
                break
            index = end + len(terminator)
            continue

        prefix = 2 if source.startswith(("b\"", "c\""), index) else 1
        if source.startswith(("b\"", "c\""), index) or source[index] == '"':
            index += prefix
            escaped = False
            while index < len(source):
                char = source[index]
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    index += 1
                    break
                index += 1
            else:
                errors.append(f"unterminated string at line {source.count(chr(10), 0, index) + 1}")
                break
            continue

        # A Rust lifetime (e.g. 'a) is not a char literal. Skip only a quoted
        # single character or escape sequence followed by a closing apostrophe.
        if source[index] == "'":
            cursor = index + 1
            if cursor < len(source) and source[cursor] == "\\":
                cursor += 2
                while cursor < len(source) and source[cursor] != "'" and cursor - index < 14:
                    cursor += 1
            else:
                cursor += 1
            if cursor < len(source) and source[cursor] == "'":
                index = cursor + 1
                continue

        char = source[index]
        if char in "([{":
            stack.append((char, index))
        elif char in ")]}" :
            if not stack or stack[-1][0] != PAIRS[char]:
                line = source.count("\n", 0, index) + 1
                errors.append(f"unmatched {char} at line {line}")
            else:
                stack.pop()
        index += 1

    for char, offset in stack[-20:]:
        line = source.count("\n", 0, offset) + 1
        errors.append(f"unclosed {char} at line {line}")
    return errors


def main() -> int:
    files = sorted((ROOT / "src-tauri" / "src").glob("*.rs"))
    files.append(ROOT / "src-tauri" / "build.rs")
    failures: list[str] = []
    for path in files:
        errors = delimiter_errors(path.read_text(encoding="utf-8"))
        if errors:
            failures.extend(f"{path.relative_to(ROOT)}: {error}" for error in errors)
    if failures:
        print("Rust delimiter check failed:")
        for failure in failures:
            print(f" - {failure}")
        return 1
    print(f"Rust delimiter check passed for {len(files)} source files (not a substitute for rustc/cargo).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
