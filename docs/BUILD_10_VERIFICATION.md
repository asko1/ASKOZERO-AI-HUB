# Development Build 10 — verification report

## Scope

Build 10 continues the managed `llama.cpp` diagnostic hardening from Build 9. In addition to per-line sanitization and the 64 KiB line bound, managed engine logs now have a strict shared byte budget and bounded rotation:

- One active log is capped at 20 MiB per managed process run. stdout and stderr share one atomic byte counter, preventing concurrent readers from independently exceeding the limit.
- When the budget is exhausted, a single diagnostic marker is written if it fits. Both child pipes continue to be drained, so a verbose native process cannot block because the application stopped reading stdout/stderr.
- At the next managed launch, an already-full active log is rotated into numbered backups. At most three backups are retained for that profile log.
- Rotation targets only the exact `llama-<profile-id>.log` file and its numbered backups. It does not enumerate or delete unrelated diagnostics, model files, task history, or user data.
- The existing secret redaction and 64 KiB per-line bound remain active before persistence.

## Verification performed in this environment

- Main Python test suite: **137 passed**.
- Compatibility backend test suite: **15 passed**.
- Localization catalog typecheck: passed in strict mode for domain, shell, migrated UI catalogs and shared types.
- TypeScript AST inventory: executed successfully; frontend and backend localization blockers remain (see below).
- Rust delimiter guard: 9 Rust files passed. This is a lightweight source sanity check, not Rust compilation.
- Python AST parse, project JSON/TOML parsing, ZIP integrity and SHA-256 self-check: performed for the packaged source archive.

## Known blockers and unverified checks

- Full localization is not complete. The current audit still reports 413 JSX-visible candidates in `App.tsx` and 636 Rust/Python literal candidates across 7 active files. These counts include technical strings and repeated candidates and require semantic classification; they are not a direct count of untranslated UI labels.
- `--strict-ui` localization release gate remains blocked.
- No `package-lock.json` is included. An offline lockfile-generation probe failed because the npm registry metadata is not cached; no fabricated lockfile was added.
- Rust/Cargo compilation and Rust unit tests were not run because `rustc`, `rustfmt`, and Cargo are unavailable in this execution environment.
- Full application `npm run build`, PyInstaller, NSIS, Windows clean install/upgrade, RTL visual QA, and actual llama.cpp/model/GPU smoke tests remain unverified.
- No EXE/MSI was generated.

Development Build 10 is a source development build, not a release-ready installer or a claim of complete product validation.
