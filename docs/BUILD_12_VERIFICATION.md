# Development Build 12 verification report

This report separates checks executed in the source-edit environment from checks
that require the Windows build toolchain or a real model server.

## Automated checks executed

- Main Python test suite: **166 passed, 14 subtests passed**.
- Compatibility backend test suite: **15 passed**.
- Backend error catalog executable test: **14 codes × 15 locales**, including legacy classification, unknown-version rejection, and safe fallback.
- Model Manager locale test: **19 keys × 15 locales**.
- Process journal locale test: **42 keys × 15 locales**, including status/task mappings and placeholder parity.
- Worker message locale test: **15 stable message keys × 15 locales**, plus task-state UI copy, placeholder rendering, namespace/version/key validation, and fallback behavior.
- Strict localization catalog typecheck: passed for domain, shell, migrated UI, backend errors, Model Manager, journal, worker messages, and shared types.
- TypeScript/TSX syntax transpilation: **9 files**, no syntax diagnostics. This is a syntax check, not a complete React typecheck or production build.
- Python AST parse: **31 files passed**.
- Project JSON parse: passed.
- Project TOML parse: **1 file passed**.
- Rust source delimiter guard: **10 source files passed**. It is not a Rust compiler.
- ZIP integrity and SHA-256: verified for the final archive.

## Localization inventory

- Supported locales: **15/15**.
- Domain catalog: 91 structural keys.
- Application shell: 113 keys.
- Sidebar: 7 keys.
- Migrated UI catalog: 150 keys × 15 locales; 150 references, zero unused keys.
- Backend error contract: 14 codes × 15 locales.
- Model Manager: 19 keys × 15 locales.
- Process journal: 42 keys × 15 locales.
- Worker message contract: 15 keys × 15 locales.
- RTL locale metadata: Arabic, Urdu, and Egyptian Arabic.

The AST/source inventory still reports **347 Cyrillic-bearing lines** in `App.tsx`,
**684** frontend string candidates (**385** JSX-visible candidates), and **724**
Rust/Python backend string candidates across 8 files. These are review candidates,
not a count of unique untranslated labels: they include technical identifiers,
raw engine/third-party logs, repeated text, defaults and non-user-facing values.
The strict full-localization release gate remains blocked pending semantic
classification and migration of the actual user-facing strings.

## New contracts and regression coverage

- Worker error events use `askozero.worker-error` v1 and stable error codes.
- Native task stderr errors use `askozero.journal-error` v1.
- Known worker progress/task-state messages use `askozero.worker-message` v1,
  with an allow-listed key and bounded numeric placeholders.
- Rust validates worker message namespace, version, key and placeholder bounds
  before persisting optional journal metadata. Historical journal records
  deserialize without the new optional fields; invalid new metadata is dropped
  on read. Existing raw sanitized diagnostics remain available.
- Local model inventory is read-only and bounded: up to 64 roots, 32 KiB per
  path, 2,000 visited directories, depth 4 and 1,000 recognized files. It does
  not alter model files or persist one-time folder selections.
- Actual generation verification is implemented as an explicit user action,
  but it has not been exercised against a real engine/model in this environment.

## Not verified here

- Rust compilation and Rust unit tests (`cargo`/`rustc` are unavailable).
- Full `npm run build`, Vite production bundling, or full app-level semantic
  TypeScript checking (`node_modules` are not installed in this environment).
- PyInstaller worker bundling, NSIS installer generation, clean Windows install,
  upgrade preservation, and uninstallation behavior.
- Live model/adapter/GPU generation, benchmark accuracy, real download recovery,
  or performance on user hardware.
- Visual testing of all 15 locales, including RTL layout.

No EXE/MSI was generated. No synthetic `package-lock.json` was added. This report
is an honest source-level verification boundary, not a release certification.
