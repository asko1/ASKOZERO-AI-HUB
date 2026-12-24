# Development Build 11 — verification report

## Scope

Build 11 establishes the first shared contract for user-facing Tauri command errors. It keeps existing `Result<T, String>` command signatures and successful payloads intact while adding a versioned error envelope for migrated failure paths. A single `App.tsx` invocation wrapper and the `bridge.ts` helper convert known backend error categories into explicit messages in the currently selected app locale. Unknown legacy error text is not echoed into notifications, avoiding accidental exposure of paths, credentials, or remote response details.

The typed catalog contains 11 categories (`invalid_input`, `not_found`, `unsupported`, `permission_denied`, `read_failed`, `write_failed`, `corrupt_data`, `network_unavailable`, `timeout`, `already_running`, and `unknown`) in all 15 locales. Rust paths migrated in this build include duplicate request IDs, invalid chat-history payloads, corrupt chat history, unsupported media preview types, media preview paths outside approved output roots, and missing profiles.

## Verification performed in this environment

- Main Python test suite: **140 passed**.
- Compatibility backend test suite: **15 passed**.
- Executable TypeScript backend-error tests: **165 locale/code combinations passed**, plus legacy classification, envelope version, unknown locale and safe fallback checks.
- TypeScript catalog typecheck: passed in strict mode for domain, shell, migrated UI, backend errors and shared types.
- TypeScript AST parsing/inventory of `App.tsx`: **728 candidate strings, 0 parser diagnostics**.
- Python AST parse: **27 files, 0 syntax errors**.
- Rust source delimiter guard: **10 files passed**. This is not a Rust compiler.
- Localization audit: 15 locales; 91 domain keys, 113 shell keys, 7 sidebar keys, 150 migrated UI keys, and 11 backend error codes with matching locale entries.
- ZIP integrity and SHA-256 self-check are performed after packaging.

## Known blockers and unverified checks

- Full localization is not complete. The audit still finds **413 JSX-visible candidates** in `App.tsx` and **630 Rust/Python literal candidates** across 7 active files. These inventories include technical strings, defaults, and repeated contexts; they are not a count of confirmed untranslated labels.
- The `--strict-ui` release gate remains blocked.
- Only selected Rust command failures have moved to structured codes. Other Tauri errors and Python worker statuses still need semantic classification and localization.
- The code was not compiled with `rustc`/Cargo because both tools are unavailable in this execution environment. Rust unit tests were therefore not run.
- Full application `npm run build`, PyInstaller, NSIS, Windows clean install/upgrade, RTL visual QA, and actual engine/model/GPU smoke tests remain unverified.
- No `package-lock.json` was fabricated; the full dependency lock still needs to be generated and verified in a network-enabled build environment.
- No EXE/MSI was generated.

Development Build 11 is a source development build, not a release-ready installer or a claim of complete product validation.
