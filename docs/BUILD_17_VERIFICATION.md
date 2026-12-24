# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 17 Verification

## Scope

This pass fixes the three failures reported by the Windows `BUILD_RELEASE.bat` run:

1. Unicode text from the TypeScript AST scanner was written as raw UTF-8 JSON. On Windows, Python `subprocess.run(..., text=True)` could decode those bytes using the active ANSI code page, corrupting the `Русский` endonym before JSON parsing. The scanner now emits ASCII-only JSON with Unicode escapes.
2. The strict localization audit consumed that same scanner output. With ASCII-safe JSON and explicit UTF-8 subprocess decoding, the expected native-language endonym remains intact and the existing strict UI release gate passes without exceptions or disabled checks.
3. A regression test referenced `/opt/nvm/versions/node/v22.16.0/.../typescript.js` directly. It now resolves TypeScript through the project root, so it uses the dependency installed by `npm install` instead of assuming a Linux filesystem path or a particular Node version.

## Automated verification executed

- Targeted regression tests for the three reported failures and scanner output encoding: **4 passed**.
- Main Python suite: **186 passed, 14 subtests passed**.
- Compatibility backend suite: **15 passed**.
- Strict localization audit (`python tools/audit_localization.py --strict-ui`): **passed**.
- Locale coverage: **15/15**.
- Migrated UI catalog: **839 keys × 15 locales; 839 references; 0 unused keys**.
- Backend errors: **14 codes × 15 locales**.
- Model Manager: **19 keys × 15 locales**.
- Process journal: **47 keys × 15 locales**.
- Worker/native messages: **37 keys × 15 locales**.
- Assistant prompt localization: **15 locales**, custom user-authored prompts preserved.
- UI locale quality and placeholder parity: passed.
- Literal JSX copy audit: passed; no unlocalized literal UI copy. The `Русский` native language endonym remains intentionally present in the language picker and is not UI copy to translate.
- TypeScript/TSX parser: **13 files passed** (syntax parsing; not a full app typecheck).
- Python AST parse: **32 files passed**.
- Rust delimiter guard: **11 files passed** (not a Rust compiler).
- Project JSON files: **3 parsed**; `Cargo.toml` parsed as TOML.
- AST inventory output is ASCII-only; parsed JSON preserves the original Unicode values.
- ZIP integrity and SHA-256: verified for the final source archive after extraction.

The full main and compatibility suites and strict localization audit were run again after extracting the final Build 17 ZIP into a clean verification directory. The working tree and the extracted archive produced the same results.

## Not verified in this environment

- Full `npm run build`, Vite production bundle or complete application semantic typecheck. `node_modules` are not installed in this source-preparation environment.
- `npm install --package-lock-only` did not complete before timeout; no synthetic lockfile was created. On the user's Windows workstation, the reported successful `npm install` should have generated the project lockfile locally; retain it when applying this source update.
- Rust compilation and Rust unit tests (`cargo`/`rustc`).
- PyInstaller worker bundling, NSIS installer generation, clean Windows install, upgrade preservation and uninstall behavior.
- Native Tauri UI visual tests for all 15 locales, including RTL (`ar`, `ur`, `arz`), and native-speaker translation review.
- Live model/adapter/GPU generation and download recovery on user hardware.

No EXE/MSI was generated. No settings schema migration was introduced. No user settings, chat history, model weights, datasets, checkpoints, or custom assistant prompts were modified.
