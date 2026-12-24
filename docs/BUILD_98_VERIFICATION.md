# Development Build 98 — verification report

Verification date: 2026-12-23

## Scope

Build 98 adds a non-intrusive software-level ASKO PROTECTOR policy, centralizes selected filesystem safeguards, makes Storage refresh predictable, and adds a small cosmetic status strip to Media Studio. This is a source-package verification report, not Windows release certification.

## Checks completed in the preparation environment

- **Node.js contract suites:** 15/15 suites passed, including ASKO PROTECTOR duplicate-prompt coalescing, independent scopes, and lock release after completion/failure.
- **Selected Python regression/contracts:** 139 tests passed and 23 subtests passed. The selection covered Build 98 contracts, project file hygiene, backend errors, worker protocol/worker behavior, Rust source contracts, and frontend compile-regression contracts.
- **Localization audit:** all 15 locale objects passed structural checks; 968 UI message keys have values in all 15 locales; 17 backend error codes are localized in all 15 locales; placeholder parity passed. RTL locale coverage includes `ar`, `ur`, and `arz`.
- **Worker protocol audit:** `asko.zero.worker` protocol v1 is synchronized; 17 error codes and 5 lifecycle states verified.
- **Project hygiene audit:** passed with 95 unique verification reports, 3 migrated Python runtime modules, and 9 Tauri resources present.
- **Strict localization typecheck and UI quality checks:** passed for domain, shell, sidebar, migrated UI, model manager, journal, assistant prompt and worker message catalogs.
- **Backend localization contract:** passed; 39 worker message keys and 17 stable error codes are synchronized across TypeScript, Python and Rust.
- **Python syntax compilation:** `python -m compileall -q python` passed.
- **Rust source delimiter check:** passed for 14 Rust files. This is a source-structure check, not a Rust compilation.
- **TypeScript syntax transpilation:** `App.tsx`, `asko_protector.ts`, `backend_errors.ts` and `ui_localization.ts` had zero syntax diagnostics. This is not a full project typecheck.
- **CSS parser:** 1,828 top-level rules parsed with zero CSS parse errors.

## Not completed / not certified

- Full Python test suite was not completed; a broader run exceeded the available execution timeout. The selected suites above passed.
- Full semantic TypeScript build (`tsc -b`) and Vite production build were not run because project dependencies (`node_modules`) are not installed in this preparation environment.
- Rust compilation and unit tests (`cargo check` / `cargo test`) were not run because the Rust toolchain is unavailable in this preparation environment.
- Windows MSVC/Tauri packaging, installer generation, WebView2 runtime acceptance, and actual application launch were not run here.
- Visual acceptance at Windows 100%, 125%, 150% scaling and mixed-DPI displays remains required.
- Matching locale keys and automated checks do not certify translation quality or visual RTL layout; manual review remains required.

## Required Windows acceptance

1. Run `BUILD_TEST.bat`; stop on any error and retain the full output.
2. Test the seven ASKO PROTECTOR action categories. Confirm existing localized prompts remain the only user-facing confirmation and duplicate clicks do not open duplicate prompts.
3. Verify generated-media operations stay within configured output roots and Cache/process-journal cleanup rejects symbolic-link or non-directory roots.
4. Open Settings/About and check refresh on entry, every 30 seconds, on focus/visibility return, and manually. Confirm failures retain the previous valid snapshot and timestamp.
5. Verify the Media Studio stage preview updates for Image/Video modes and does not change actual generation settings or output.
6. Verify existing image, video, audio, chat, model, training and Live Workspace behavior.
7. Check all 15 locales; specifically inspect Arabic and Urdu RTL.
8. Run `BUILD_RELEASE.bat` only after all automated and manual acceptance checks pass.
