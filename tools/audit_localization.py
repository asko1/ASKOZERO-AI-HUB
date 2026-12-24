#!/usr/bin/env python3
"""Static localization contract and hard-coded UI string inventory for ASKOZERO."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCALE_FILE = ROOT / "src" / "localization.ts"
APP_FILE = ROOT / "src" / "App.tsx"
UI_LOCALE_FILE = ROOT / "src" / "ui_localization.ts"
BACKEND_ERROR_FILE = ROOT / "src" / "backend_errors.ts"
MODEL_MANAGER_FILE = ROOT / "src" / "model_manager_localization.ts"
JOURNAL_FILE = ROOT / "src" / "journal_localization.ts"
WORKER_MESSAGES_FILE = ROOT / "src" / "worker_messages.ts"
EXPECTED = {"en", "zh", "hi", "es", "ar", "fr", "bn", "pt", "id", "ur", "ru", "de", "ja", "pcm", "arz"}
START = re.compile(r"(?m)^  ([a-z]{2,3}): \{")


def extract_object(source: str, declaration: str) -> str:
    """Return a JS object literal while respecting quoted strings and escapes."""
    match = re.search(rf"\b(?:const|let|var)\s+{re.escape(declaration)}\b[^=]*=\s*\{{", source)
    if not match:
        raise ValueError(f"declaration not found: {declaration}")
    start = match.end() - 1
    depth = 0
    quote: str | None = None
    escaped = False
    for index in range(start, len(source)):
        char = source[index]
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            continue
        if char in ('"', "'", "`"):
            quote = char
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[start + 1:index]
    raise ValueError(f"unclosed object literal: {declaration}")


def locale_blocks(block: str) -> dict[str, str]:
    starts = list(START.finditer(block))
    locales: dict[str, str] = {}
    for index, match in enumerate(starts):
        end = starts[index + 1].start() if index + 1 < len(starts) else len(block)
        locale = match.group(1)
        if locale in locales:
            raise ValueError(f"duplicate locale entry: {locale}")
        locales[locale] = block[match.end():end]
    return locales


def keys_in(block: str) -> set[str]:
    found: set[str] = set()
    index = 0
    while index < len(block):
        char = block[index]
        if char in ('"', "'", "`"):
            quote = char
            key_start = index + 1
            index += 1
            escaped = False
            while index < len(block):
                current = block[index]
                if escaped:
                    escaped = False
                elif current == "\\":
                    escaped = True
                elif current == quote:
                    break
                index += 1
            key_value = block[key_start:index]
            index += 1
            cursor = index
            while cursor < len(block) and block[cursor].isspace():
                cursor += 1
            if cursor < len(block) and block[cursor] == ":":
                found.add(key_value)
            continue
        if char.isalpha() or char == "_":
            end = index + 1
            while end < len(block) and (block[end].isalnum() or block[end] == "_"):
                end += 1
            cursor = end
            while cursor < len(block) and block[cursor].isspace():
                cursor += 1
            if cursor < len(block) and block[cursor] == ":":
                found.add(block[index:end])
            index = end
            continue
        index += 1
    return found


def placeholders(block: str) -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for key, _quote, value in re.findall(
        r"([A-Za-z_][A-Za-z0-9_]*)\s*:\s*([\"'`])((?:\\.|(?!\2).)*?)\2", block, re.S
    ):
        found[key] = set(re.findall(r"\{([a-zA-Z][a-zA-Z0-9_]*)\}", value))
    return found


def _skip_js_string(source: str, index: int, collect_template: bool = False) -> tuple[int, list[tuple[str, int]]]:
    """Consume one JS string/template and return literal template segments.

    Template interpolation expressions are parsed only to find their closing
    brace; their code and nested strings are never mistaken for UI literals.
    """
    quote = source[index]
    segments: list[tuple[str, int]] = []
    i = index + 1
    segment_start = i
    current: list[str] = []
    while i < len(source):
        char = source[i]
        if char == "\\":
            if i + 1 < len(source):
                current.append(source[i:i + 2])
                i += 2
                continue
        if char == quote:
            if quote == "`" and collect_template and current:
                segments.append(("".join(current), segment_start))
            return i + 1, segments
        if quote == "`" and char == "$" and i + 1 < len(source) and source[i + 1] == "{":
            if collect_template and current:
                segments.append(("".join(current), segment_start))
            current = []
            i = _skip_js_expression(source, i + 2)
            segment_start = i
            continue
        current.append(char)
        i += 1
    if quote == "`" and collect_template and current:
        segments.append(("".join(current), segment_start))
    return i, segments


def _skip_js_expression(source: str, index: int) -> int:
    depth = 1
    i = index
    while i < len(source) and depth:
        if source.startswith("//", i):
            end = source.find("\n", i + 2)
            i = len(source) if end < 0 else end + 1
            continue
        if source.startswith("/*", i):
            end = source.find("*/", i + 2)
            i = len(source) if end < 0 else end + 2
            continue
        char = source[i]
        if char in ("'", '"', "`"):
            i, _ = _skip_js_string(source, i, False)
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        i += 1
    return i


def iter_js_string_literals(source: str):
    """Yield ordinary string literals and static template chunks with offsets."""
    i = 0
    while i < len(source):
        if source.startswith("//", i):
            end = source.find("\n", i + 2)
            i = len(source) if end < 0 else end + 1
            continue
        if source.startswith("/*", i):
            end = source.find("*/", i + 2)
            i = len(source) if end < 0 else end + 2
            continue
        char = source[i]
        if char in ("'", '"'):
            end, _ = _skip_js_string(source, i, False)
            yield source[i + 1:end - 1], i
            i = end
            continue
        if char == "`":
            end, segments = _skip_js_string(source, i, True)
            for value, offset in segments:
                yield value, offset
            i = end
            continue
        i += 1


def cyrillic_string_inventory(source: str) -> list[dict[str, object]]:
    """Extract unique static JS/JSX string literals with Cyrillic for review.

    This is still a lexical inventory rather than a complete semantic JSX
    parser: technical strings and non-rendered defaults may be candidates.
    """
    candidates: dict[str, dict[str, object]] = {}
    for value, offset in iter_js_string_literals(source):
        if not re.search(r"[А-Яа-яЁё]", value):
            continue
        line = source.count("\n", 0, offset) + 1
        entry = candidates.setdefault(value, {"value": value, "lines": []})
        lines = entry["lines"]
        assert isinstance(lines, list)
        if len(lines) < 10 and line not in lines:
            lines.append(line)
    return sorted(candidates.values(), key=lambda item: str(item["value"]).casefold())


def typescript_ast_inventory(app_file: Path) -> tuple[list[dict[str, object]], list[str], str]:
    """Use the TypeScript parser to include JSX text/attributes and JS literals.

    The scanner script first resolves the project-local TypeScript dependency and
    then common global-install locations. The lexical scanner remains a fallback
    for environments that have no Node/TypeScript toolchain.
    """
    node = shutil.which("node") or shutil.which("node.exe")
    scanner = ROOT / "tools" / "inventory_tsx_strings.cjs"
    if node and scanner.is_file():
        try:
            result = subprocess.run(
                [node, str(scanner), str(app_file)], cwd=ROOT,
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
            )
            if result.returncode == 0:
                payload = json.loads(result.stdout)
                diagnostics = payload.get("diagnostics", [])
                failures = [
                    f"App.tsx:{item.get('line', '?')}: {item.get('message', 'TypeScript parse error')}"
                    for item in diagnostics
                ]
                if not failures:
                    return payload.get("candidates", []), [], "typescript-ast"
                return payload.get("candidates", []), failures, "typescript-ast"
        except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as error:
            return [], [f"TypeScript AST inventory failed: {error}"], "typescript-ast"
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip().splitlines()[-1:] or ["unknown error"]
            return [], [f"TypeScript AST inventory failed: {detail[0]}"], "typescript-ast"
    lexical = cyrillic_string_inventory(app_file.read_text(encoding="utf-8"))
    return [dict(row, kind="lexical-string") for row in lexical], [], "lexical-fallback"


def backend_string_inventory() -> dict[str, list[dict[str, object]]]:
    """Collect a review inventory of Cyrillic literals in Rust and Python sources."""
    result: dict[str, list[dict[str, object]]] = {}
    for path in sorted((ROOT / "src-tauri" / "src").glob("*.rs")):
        source = path.read_text(encoding="utf-8", errors="replace")
        candidates: dict[str, dict[str, object]] = {}
        i = 0
        while i < len(source):
            if source.startswith("//", i):
                end = source.find("\n", i + 2)
                i = len(source) if end < 0 else end + 1
                continue
            if source.startswith("/*", i):
                depth = 1
                i += 2
                while i < len(source) and depth:
                    if source.startswith("/*", i):
                        depth += 1
                        i += 2
                    elif source.startswith("*/", i):
                        depth -= 1
                        i += 2
                    else:
                        i += 1
                continue
            raw_prefix = re.match(r"(?:br|r)(#*)\"", source[i:])
            if raw_prefix:
                hashes = raw_prefix.group(1)
                start = i + raw_prefix.end()
                terminator = '"' + hashes
                end = source.find(terminator, start)
                if end < 0:
                    break
                value = source[start:end]
                offset = i
                i = end + len(terminator)
            elif source.startswith('b"', i) or source[i] == '"':
                offset = i
                start = i + (2 if source.startswith('b"', i) else 1)
                i = start
                escaped = False
                while i < len(source):
                    char = source[i]
                    if escaped:
                        escaped = False
                    elif char == "\\":
                        escaped = True
                    elif char == '"':
                        break
                    i += 1
                value = source[start:i]
                i = min(len(source), i + 1)
            else:
                i += 1
                continue
            if not re.search(r"[А-Яа-яЁё]", value):
                continue
            line = source.count("\n", 0, offset) + 1
            row = candidates.setdefault(value, {"value": value, "lines": []})
            lines = row["lines"]
            assert isinstance(lines, list)
            if len(lines) < 20 and line not in lines:
                lines.append(line)
        if candidates:
            result[str(path.relative_to(ROOT))] = sorted(candidates.values(), key=lambda row: str(row["value"]).casefold())

    python_roots = [ROOT / "python"]
    for base in python_roots:
        for path in sorted(base.rglob("*.py")):
            try:
                source = path.read_text(encoding="utf-8")
                tree = __import__("ast").parse(source, filename=str(path))
            except (OSError, UnicodeError, SyntaxError) as error:
                result[str(path.relative_to(ROOT))] = [{"value": f"<parse error: {error}>", "lines": []}]
                continue
            candidates: dict[str, dict[str, object]] = {}
            for node in __import__("ast").walk(tree):
                if isinstance(node, __import__("ast").Constant) and isinstance(node.value, str) and re.search(r"[А-Яа-яЁё]", node.value):
                    row = candidates.setdefault(node.value, {"value": node.value, "lines": []})
                    lines = row["lines"]
                    assert isinstance(lines, list)
                    line = getattr(node, "lineno", 1)
                    if len(lines) < 20 and line not in lines:
                        lines.append(line)
            if candidates:
                result[str(path.relative_to(ROOT))] = sorted(candidates.values(), key=lambda row: str(row["value"]).casefold())
    return result


def audit_ui_message_rows(source: str) -> tuple[int, list[str]]:
    """Validate the tuple-based UI catalog: every key must have one value per locale."""
    failures: list[str] = []
    locale_match = re.search(r"UI_LOCALES\s*=\s*\[(.*?)\]\s*as const", source, re.S)
    if not locale_match:
        return 0, ["ui_localization.ts: UI_LOCALES declaration not found"]
    locales = re.findall(r'"([a-z]{2,3})"', locale_match.group(1))
    if set(locales) != EXPECTED or len(locales) != len(EXPECTED):
        failures.append(f"UI catalog locale IDs mismatch: {locales}")

    rows_match = re.search(r"const UI_ROWS:\s*Record<UiMessageKey, LocaleRow>\s*=\s*\{(.*?)\n\};\n\nconst LOCALE_INDEX", source, re.S)
    if not rows_match:
        return 0, failures + ["ui_localization.ts: UI_ROWS declaration not found"]
    rows = 0
    for line_number, line in enumerate(rows_match.group(1).splitlines(), 1):
        match = re.match(r"\s{2}([A-Za-z][A-Za-z0-9]*): (\[.*\]),?$", line)
        if not match:
            if line.strip():
                failures.append(f"ui_localization.ts row {line_number}: unexpected row syntax")
            continue
        try:
            values = json.loads(match.group(2))
        except json.JSONDecodeError as error:
            failures.append(f"ui_localization.ts/{match.group(1)}: invalid translation row: {error}")
            continue
        rows += 1
        if len(values) != len(locales):
            failures.append(f"ui_localization.ts/{match.group(1)}: expected {len(locales)} translations, found {len(values)}")
        if any(not isinstance(value, str) or not value.strip() for value in values):
            failures.append(f"ui_localization.ts/{match.group(1)}: empty or non-string translation")
    if rows == 0:
        failures.append("ui_localization.ts: no translation rows found")
    return rows, failures


def audit_catalog(name: str, block: str) -> tuple[set[str], list[str]]:
    locales = locale_blocks(block)
    actual = set(locales)
    failures: list[str] = []
    if actual != EXPECTED:
        failures.append(f"{name}: locale IDs mismatch; missing={sorted(EXPECTED-actual)} unexpected={sorted(actual-EXPECTED)}")
        return set(), failures
    keysets = {locale: keys_in(content) for locale, content in locales.items()}
    reference = keysets["en"]
    for locale in sorted(EXPECTED):
        missing = sorted(reference - keysets[locale])
        extra = sorted(keysets[locale] - reference)
        if missing or extra:
            failures.append(f"{name}/{locale}: missing={missing}; extra={extra}")
    if name in {"COPY", "APP_SHELL_COPY", "APP_SIDEBAR_COPY"}:
        placeholder_maps = {locale: placeholders(content) for locale, content in locales.items()}
        reference_placeholders = placeholder_maps["en"]
        for locale in sorted(EXPECTED - {"en"}):
            for key in sorted(reference):
                expected = reference_placeholders.get(key, set())
                actual_placeholders = placeholder_maps[locale].get(key, set())
                if expected != actual_placeholders:
                    failures.append(f"{name}/{locale}/{key}: placeholders expected {sorted(expected)} got {sorted(actual_placeholders)}")
    return reference, failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-inventory", action="store_true", help="write docs/LOCALIZATION_INVENTORY.json")
    parser.add_argument("--strict-ui", action="store_true", help="fail while visible frontend copy or surfaced backend localization contracts remain incomplete")
    args = parser.parse_args()

    if not all(path.exists() for path in (LOCALE_FILE, APP_FILE, UI_LOCALE_FILE, BACKEND_ERROR_FILE, MODEL_MANAGER_FILE, JOURNAL_FILE, WORKER_MESSAGES_FILE)):
        print("ERROR: localization source files are missing")
        return 2

    locale_source = LOCALE_FILE.read_text(encoding="utf-8")
    ui_locale_source = UI_LOCALE_FILE.read_text(encoding="utf-8")
    backend_error_source = BACKEND_ERROR_FILE.read_text(encoding="utf-8")
    app_source = APP_FILE.read_text(encoding="utf-8")
    failures: list[str] = []
    try:
        copy_keys, copy_failures = audit_catalog("COPY", extract_object(locale_source, "COPY"))
        shell_keys, shell_failures = audit_catalog("APP_SHELL_COPY", extract_object(locale_source, "APP_SHELL_COPY"))
        sidebar_keys, sidebar_failures = audit_catalog("APP_SIDEBAR_COPY", extract_object(locale_source, "APP_SIDEBAR_COPY"))
        backend_error_codes, backend_error_failures = audit_catalog("BACKEND_ERRORS", extract_object(backend_error_source, "MESSAGES"))
    except ValueError as error:
        print(f"ERROR: {error}")
        return 2
    failures.extend(copy_failures)
    failures.extend(shell_failures)
    failures.extend(sidebar_failures)
    failures.extend(backend_error_failures)
    ui_message_keys, ui_message_failures = audit_ui_message_rows(ui_locale_source)
    failures.extend(ui_message_failures)
    ui_row_block = re.search(r"const UI_ROWS:\s*Record<UiMessageKey, LocaleRow>\s*=\s*\{(.*?)\n\};\n\nconst LOCALE_INDEX", ui_locale_source, re.S)
    ui_catalog_keys = set(re.findall(r"^\s{2}([A-Za-z][A-Za-z0-9]*): \[", ui_row_block.group(1), re.M)) if ui_row_block else set()
    ui_references = set(re.findall(r"\bui\.([A-Za-z][A-Za-z0-9]*)", app_source))
    unknown_ui_references = sorted(ui_references - ui_catalog_keys)
    unused_ui_keys = sorted(ui_catalog_keys - ui_references)
    if unknown_ui_references:
        failures.append(f"App.tsx: unknown migrated UI message keys: {unknown_ui_references}")
    if unused_ui_keys:
        failures.append(f"UI catalog: declared messages are not used in App.tsx: {unused_ui_keys}")

    # Execute the specialized catalog contracts rather than trusting file presence
    # or a manually maintained key count. These scripts check every locale row,
    # dynamic placeholder and the display mapping used by the application.
    specialized_catalogs: dict[str, str] = {}
    node = shutil.which("node") or shutil.which("node.exe")
    if node:
        for name, script in (
            ("model_manager", ROOT / "tools" / "test_model_manager_localization.cjs"),
            ("journal", ROOT / "tools" / "test_journal_localization.cjs"),
            ("worker_messages", ROOT / "tools" / "test_worker_messages.cjs"),
            ("assistant_prompts", ROOT / "tools" / "test_assistant_prompt_localization.cjs"),
            ("locale_formatting", ROOT / "tools" / "test_locale_formatting.cjs"),
            ("ui_locale_quality", ROOT / "tools" / "test_ui_locale_quality.cjs"),
            ("jsx_copy", ROOT / "tools" / "audit_jsx_copy.cjs"),
            ("backend_surface", ROOT / "tools" / "audit_backend_localization.cjs"),
        ):
            result = subprocess.run([node, str(script)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False)
            if result.returncode != 0:
                failures.append(f"{name} localization contract failed: {(result.stderr or result.stdout).strip()}")
            else:
                specialized_catalogs[name] = (result.stdout or "").strip()
    else:
        specialized_catalogs["node"] = "Node.js unavailable; specialized executable catalogs skipped"

    inventory, inventory_failures, inventory_method = typescript_ast_inventory(APP_FILE)
    failures.extend(inventory_failures)
    line_count = sum(1 for line in app_source.splitlines() if re.search(r"[А-Яа-яЁё]", line))
    # Language selector entries intentionally use native endonyms (for example,
    # "Русский") so a user can recognize a language in its own script.
    # This is not application copy and must not be translated into another locale.
    intentional_native_endonyms = {"Русский"}
    visible_candidates = [
        row for row in inventory
        if str(row.get("kind", "")).startswith("jsx-")
        and str(row.get("value", "")).strip() not in intentional_native_endonyms
    ]
    backend_inventory = backend_string_inventory()
    backend_count = sum(len(rows) for rows in backend_inventory.values())
    print("Locales: 15/15")
    print(f"Domain catalog keys: {len(copy_keys)}")
    print(f"Application shell keys: {len(shell_keys)}")
    print(f"Sidebar catalog keys: {len(sidebar_keys)}")
    print(f"Migrated UI message keys: {ui_message_keys} (15 locale values per key)")
    print(f"Backend error codes: {len(backend_error_codes)} (15 locale values per code)")
    if "model_manager" in specialized_catalogs:
        print(f"Model Manager catalog: {specialized_catalogs['model_manager']}")
    if "journal" in specialized_catalogs:
        print(f"Journal catalog: {specialized_catalogs['journal']}")
    if "worker_messages" in specialized_catalogs:
        print(f"Worker message catalog: {specialized_catalogs['worker_messages']}")
    if "assistant_prompts" in specialized_catalogs:
        print(f"Assistant prompt catalog: {specialized_catalogs['assistant_prompts']}")
    if "ui_locale_quality" in specialized_catalogs:
        print(f"UI translation quality: {specialized_catalogs['ui_locale_quality']}")
    if "jsx_copy" in specialized_catalogs:
        print(f"Literal JSX copy audit: {specialized_catalogs['jsx_copy']}")
    if "node" in specialized_catalogs:
        print(f"NOTE: {specialized_catalogs['node']}")
    print(f"Migrated UI references: {len(ui_references)} (unused keys: {len(unused_ui_keys)})")
    print(f"App.tsx Cyrillic-bearing lines: {line_count}")
    print(f"App.tsx string candidates: {len(inventory)} ({inventory_method})")
    print(f"App.tsx JSX-visible string candidates: {len(visible_candidates)}")
    print(f"Rust/Python backend literal candidates: {backend_count} across {len(backend_inventory)} files")

    if args.write_inventory:
        target = ROOT / "docs" / "LOCALIZATION_INVENTORY.json"
        target.write_text(json.dumps({
            "generatedFrom": ["src/App.tsx", "src/localization.ts", "src/ui_localization.ts", "src/backend_errors.ts", "src/model_manager_localization.ts", "src/journal_localization.ts", "src-tauri/src/*.rs", "python/**/*.py"],
            "scanMethod": inventory_method,
            "note": "Review inventory, not proof that every candidate is user-visible; JSX text/attributes are distinguished from general code literals.",
            "intentionalNativeLanguageEndonyms": sorted(intentional_native_endonyms),
            "frontend": {"candidateCount": len(inventory), "jsxVisibleCandidateCount": len(visible_candidates), "candidates": inventory},
            "migratedUiCatalog": {"keyCount": ui_message_keys, "localeCount": 15, "allRowsComplete": not ui_message_failures, "appReferences": sorted(ui_references), "unknownReferences": unknown_ui_references, "unusedKeys": unused_ui_keys},
            "backendErrorCatalog": {"codeCount": len(backend_error_codes), "localeCount": 15, "allRowsComplete": not backend_error_failures, "codes": sorted(backend_error_codes)},
            "modelManagerCatalog": {"contractOutput": specialized_catalogs.get("model_manager")},
            "journalCatalog": {"contractOutput": specialized_catalogs.get("journal")},
            "uiLocaleQuality": {"contractOutput": specialized_catalogs.get("ui_locale_quality")},
            "backend": {"candidateCount": backend_count, "files": backend_inventory, "surfaceContractsPassed": "backend_surface" in specialized_catalogs},
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Inventory written: {target.relative_to(ROOT)}")

    if failures:
        for failure in failures:
            print(f"FAIL: {failure}")
        return 1

    print("PASS: all 15 locale objects expose the same structural key set in the domain, shell and sidebar catalogs.")
    print("PASS: every migrated UI message has a non-empty translation in all 15 locales.")
    print("PASS: every backend error code has a matching entry in all 15 locales.")
    print("PASS: placeholder parity is consistent across the domain catalog.")
    print("RTL locales: ar, ur, arz")
    print("NOTE: matching keys do not certify translation quality, RTL visual layout, or full application coverage.")
    non_endonym_candidates = [row for row in inventory if str(row.get("value", "")).strip() not in intentional_native_endonyms]
    has_frontend_candidates = bool(non_endonym_candidates)
    backend_surface_contracts_passed = "backend_surface" in specialized_catalogs
    if has_frontend_candidates:
        print("BLOCKER: Cyrillic-bearing frontend candidates remain; visible JSX text/attributes and user-facing messages must be externalized and translated.")
    else:
        print("PASS: no hard-coded Cyrillic user-facing JSX text remains; native language endonyms are intentionally preserved.")
    if backend_surface_contracts_passed:
        print("PASS: surfaced Rust/Python worker errors and native task/journal statuses use versioned localized contracts; raw diagnostics and legacy/default data remain preserved.")
    else:
        print("BLOCKER: surfaced backend localization contracts could not be verified across TypeScript, Python and Rust.")
    print(f"NOTE: {backend_count} Rust/Python source-literal candidates remain in the review inventory; this intentionally includes legacy defaults, internal matching strings, technical diagnostics and external tool output, which are not rewritten as UI copy.")
    if args.strict_ui and (has_frontend_candidates or not backend_surface_contracts_passed):
        print("FAIL: strict UI/runtime localization gate rejected the release candidate.")
        return 3
    elif args.strict_ui:
        print("PASS: strict UI/runtime localization gate found no unlocalized literal UI copy and all surfaced backend contracts are synchronized.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
