# Development Build 14 verification report

## Localization changes

- Shared UI catalog: **183 keys × 15 locales**.
- All 183 keys are referenced by `App.tsx`; zero unused keys.
- Migrated Adaptive Runtime assessment labels for model size, RAM, CPU, GPU, VRAM, disk space, context, KV-cache, architecture, GPU layers, compute device, and recommended mode.
- Added distinct localized labels for base RAM/VRAM estimates excluding KV-cache and unavailable readings.
- Runtime context numbers now use `config.language` instead of hard-coded `ru-RU`.
- Supported RTL locales remain Arabic (`ar`), Urdu (`ur`), and Egyptian Arabic (`arz`).

## Automated checks executed

- Main Python suite: **166 passed, 14 subtests passed**.
- Compatibility backend suite: **15 passed**.
- Localization catalog strict TypeScript typecheck: passed.
- Localization audit: 15/15 locales; domain, shell, sidebar, backend-error, Model Manager, journal, and worker-message catalogs passed structural/placeholder checks.
- Migrated UI catalog: 183 keys, 15 non-empty values per key, 183 references, zero unused keys.
- Python AST and full React/Vite production build were not run as part of this Build 14 packaging pass.

## Known blockers / not verified

- The strict full-localization gate remains blocked. The inventory still reports Cyrillic-bearing App.tsx lines and Rust/Python string candidates. Candidates require semantic classification; they include technical identifiers, logs, repeated strings, defaults, and internal values.
- Cargo/rustc compilation and Rust unit tests were not run.
- Full `npm run build`, PyInstaller, NSIS, Windows clean installation and upgrade were not run.
- Visual QA for all locales and RTL layouts was not run.
- Real model-server, generation, and GPU tests were not run.

No model files, profiles, settings, chat history, or user data were modified. No EXE/MSI was generated.
