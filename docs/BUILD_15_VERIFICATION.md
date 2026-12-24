# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 15

## Scope

This development build continues the complete-localization pass while preserving application behavior and stored user data. It does not modify existing model weights, user datasets, chat history, saved profiles, or historical journal files.

## Localization delivered

- Supported locales: **15/15** — en, zh, hi, es, ar, fr, bn, pt, id, ur, ru, de, ja, pcm, arz.
- Domain catalog: **91** structural keys.
- Application shell: **113** keys.
- Sidebar: **7** keys.
- Migrated application UI catalog: **839 keys × 15 locales**, with **839 references and zero unused keys**.
- Backend error catalog: **14 stable error codes × 15 locales**.
- Model Manager: **19 keys × 15 locales**.
- Process journal: **47 keys × 15 locales**.
- Worker/native journal event messages: **37 stable identifiers × 15 locales**. TypeScript, Python and Rust allow-lists are checked for exact key-set parity.
- Assistant prompt localization includes built-in current/legacy prompts, tone instructions, identity and deep-synthesis prompts, unavailable-model copy, and conversation-summary prompts/headings/role labels. User-authored custom prompts are passed through unchanged.
- JSX literal copy audit covers visible JSX text and UI-facing accessibility attributes. It reports no unlocalized literal UI copy; native language endonyms and explicit technical identifiers remain allow-listed.
- GPU capability explanations and migration warnings use stable codes rather than showing Russian-only backend copy.
- Task lifecycle, voice operations, model-server lifecycle/catalog states, test-generation results, worker-output read failures, and ComfyUI queue acknowledgements have localized stable keys.

## Automated verification executed

- Main Python test suite: **180 passed, 14 subtests passed**.
- Compatibility backend suite: **15 passed**.
- Strict localization audit: **passed**.
- TypeScript localization catalog strict check: **passed**.
- Assistant prompt localization test: **passed for all 15 locales**, including custom-prompt preservation.
- Backend error contract test: **passed for 14 codes × 15 locales**.
- Model Manager localization test: **19 keys × 15 locales passed**.
- Journal localization test: **47 keys × 15 locales passed**.
- Worker message localization test: **37 keys × 15 locales passed**.
- JSX copy audit: **2 TSX/JSX files**, no literal UI copy violations.
- Backend localization contract audit: **37 message keys synchronized across TypeScript, Python and Rust**; error envelopes and native journal mappings verified.
- TypeScript/TSX syntax transpilation: **13 files, zero syntax diagnostics**. This is syntax validation, not a complete semantic TypeScript build.
- Python AST parse: **31 files passed**.
- Project JSON parse: **5 files passed**.
- Project TOML parse: **1 file passed**.
- Rust delimiter guard: **11 files passed**. This is a structural check, not Rust compilation.
- Archive integrity and SHA-256 are verified separately after packaging.

## Source inventory interpretation

The broad source inventory retains **720 Rust/Python literal candidates across 9 files**. This is not a count of untranslated user-interface messages. It intentionally includes legacy built-in defaults kept for backward compatibility, internal error-classification phrases, technical/diagnostic details, and raw third-party engine/provider output. App-owned UI messages are represented by localized catalogs or stable, versioned error/message contracts. Third-party logs, user-authored prompts, model names, protocol identifiers, file paths and historical data are not rewritten as UI copy.

## Not verified in this environment

- Rust compilation and Rust unit tests: `cargo`/`rustc` are unavailable.
- Full TypeScript semantic project check and Vite production build: `node_modules` are not installed. The syntax transpilation and strict catalog checks are narrower checks.
- PyInstaller bundling, NSIS installer generation, clean Windows installation, upgrade preservation, and uninstallation.
- Visual RTL checks and native-speaker translation review for all 15 locales.
- Live model-server, GPU/VRAM, ComfyUI, Whisper/Piper and training smoke tests on Windows/user hardware.
- Real download recovery and checksum verification under network interruption.

No EXE/MSI was generated. No synthetic `package-lock.json` was added. No user data or model files were changed.
