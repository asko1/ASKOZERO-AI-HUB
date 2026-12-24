# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 16 Verification

## Scope of this pass

- Centralized locale-aware number, date, time and direction formatting for all 15 application locales.
- Reviewed exact English-identical text in the 839-key UI catalog; retained only explicitly reviewed technical names, standards, formats and valid cognates in the allowlist.
- Kept the assistant prompt localization contract and preservation of user-authored custom prompts.
- Localized the application-provided file filter label in the native file chooser using the active UI locale. The platform-owned dialog chrome still follows the operating system language.
- Routed Model Hub refresh failures and voice/audio folder-open failures through localized, secret-safe backend error categories instead of raw `String(error)` or generic-only messages.
- Added regression contracts for bridge-level file-picker labels and direct error-notification paths.

## Automated verification executed

- Main Python test suite: **186 passed, 14 subtests passed**.
- Compatibility backend suite: **15 passed**.
- Strict localization catalog typecheck: passed.
- Locale formatting test: **15/15 locales passed** (number/date/time/direction).
- UI locale quality contract: **839 UI keys × 15 locales**, all values non-empty, exact placeholder parity; nested shell/sidebar/domain catalogs checked; 160 explicitly reviewed technical/cognate matches allow-listed.
- Strict localization audit: passed.
- Application locales: **15/15**.
- Domain catalog: **91** keys; shell: **113**; sidebar: **7**.
- Migrated UI catalog: **839** keys × 15 locales; **839 references**, **0 unused keys**.
- Backend errors: **14** codes × 15 locales.
- Model Manager: **19** keys × 15 locales.
- Process journal: **47** keys × 15 locales.
- Worker/native messages: **37** keys × 15 locales.
- Assistant prompt localization: **15/15** locales; custom user prompts are preserved.
- JSX copy audit: **2** TSX/JSX files; no unlocalized literal UI copy. The single Cyrillic-bearing App.tsx candidate is the native language endonym `Русский` in the language picker.
- TypeScript/TSX syntax transpilation: **13** source files, zero syntax diagnostics. This is a parser/syntax check, not a complete project semantic typecheck or production build.
- Python AST parse: **32** files passed.
- Rust delimiter guard: **11** files passed. This is not a Rust compiler.
- ZIP integrity and SHA-256 were checked after packaging; tests and localization audit were repeated from the extracted archive.

## Interpretation of backend source-string inventory

The inventory currently reports **720 Rust/Python source-literal candidates across 9 files**. This is a semantic review list, not a count of 720 confirmed untranslated UI messages. It includes compatibility-preserving legacy defaults, strings used internally to classify old errors, diagnostic details, technical values, and raw third-party engine/tool output. App-authored user-visible errors and task states are displayed through localized error codes/message keys; technical detail remains available in the diagnostic disclosure when useful.

## Not verified in this environment

- Rust compilation and Rust unit tests (`cargo`/`rustc` are unavailable).
- Full `npm run build`, Vite production bundling, or full application semantic type checking (`node_modules` are not installed).
- PyInstaller worker bundling, NSIS installer generation, clean Windows install, upgrade preservation, or uninstall behavior.
- Visual QA of all 15 locales, including RTL (`ar`, `ur`, `arz`) on a real Windows/Tauri window.
- Native-speaker validation of every translation, particularly Nigerian Pidgin and Egyptian Arabic.
- Live model/adapter/GPU generation, benchmark accuracy, and real download recovery on user hardware.

No EXE/MSI was generated. No user settings, chat history, model weights, datasets, checkpoints, or custom assistant prompts were modified by this source-only pass.
