# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 58 verification

## Scope

Build 58 is a source-level crash-safety revision based on the complete Build 56 source tree. It preserves the existing feature set and does not remove Model Hub, monitoring, chat, synthesis, media, training, voice, journal, localization, or QA functionality.

## Crash evidence used

The Windows reports supplied for Build 56 consistently contain exception `0xC00000FD` (stack overflow). The latest uploaded full dump was checked against the supplied Build 56 executable and PDB; their CodeView identity matches. The PDB's Tauri command-dispatch closure numbering was compared with the ordered `generate_handler!` registration list in `src-tauri/src/lib.rs`:

- command index 22: `chat_stream`;
- command index 25: `deep_synthesis`;
- command index 36: `get_system_metrics`;
- command index 38: `assess_local_model`.

The matched symbol data showed abnormally large generated async command frames in this group. In particular, command 36 is the `get_system_metrics` command, which is polled on startup when monitoring is enabled for the current section. This evidence is more specific than the earlier recursive-JSON hypothesis. The observed crash also persisted in a build that already used iterative payload sanitization, so the sanitizer is not treated as the root cause; Build 58 restores that hardening independently.

## Source changes

1. The inner async state machines of `chat_stream`, `deep_synthesis`, `get_system_metrics`, and `assess_local_model` are now placed in heap-backed futures using `Box::pin(async move { ... })`. The Tauri command-facing async future therefore retains only a small boxed handle instead of carrying the multi-megabyte command state machine on the dispatcher stack.
2. Monitoring is opt-in. Fresh Rust and TypeScript defaults use an empty `monitorSections` list. Configuration schema is advanced to version 11. When migrating a prior configuration, only the previous all-eight-sections default is cleared; explicit subsets are retained, and other configuration fields are left unchanged.
3. Startup endpoint discovery is still allowed, but startup refresh is no longer permitted to start a managed local llama-server/model. Starting a managed local model remains available through the user's explicit Model Hub refresh action or other explicit runtime actions.
4. PowerShell scripts containing non-ASCII text are stored with a UTF-8 BOM so Windows PowerShell 5.1 does not decode Cyrillic as mojibake. This specifically covers `tools/build_test.ps1` and `tools/build_release.ps1`.
5. The worker payload sanitizer uses an iterative heap-backed worklist, with a Rust regression test for 4,096 levels of nesting on a 128 KiB thread stack. Its test dismantles the deeply nested JSON iteratively to avoid confusing destructor recursion with sanitizer behavior.
6. Regression contracts cover all four heap-backed IPC handlers, the iterative sanitizer, monitoring opt-in migration, the startup no-autoload path, and PowerShell encoding.

## Checks executed in this environment

- Main project Python tests: **324 passed, 38 subtests passed**.
- Compatibility backend tests: **15 passed** (run separately with the compatibility path on `PYTHONPATH`, matching the Windows build script's setup).
- Node.js contract suites: **9/9 passed**.
- Strict localization audit: **15/15 locales**, 819 UI keys per locale, zero unused migrated UI keys, zero unlocalized JSX-visible literal strings, all surfaced backend error contracts synchronized.
- Backend localization contract audit: **37 worker message keys and 16 error codes** synchronized.
- JSX copy audit: passed.
- Python compileall: passed for the project worker and tests.
- Rust delimiter scan: passed for 11 Rust source files. This is a structural check only.
- Project hygiene/resource audit: passed; source tree retains all required compatibility runtime paths and Tauri resources.
- PowerShell script encoding audit: both build scripts have UTF-8 BOMs. Rust config migration unit assertions were updated to expect schema v11; Rust tests are included but cannot be executed in this environment.

## Not executed / release boundary

This environment does not contain `rustc`, `cargo`, Windows PowerShell, the Windows MSVC linker, or the project's installed npm dependencies. Therefore the following have **not** been verified here:

- `cargo test` and Windows-target `cargo check`;
- full `npm run build` TypeScript/Vite production build;
- PowerShell 5.1 parser execution;
- PyInstaller worker build, Tauri linking, NSIS installer creation;
- Windows startup, clean install/update, or live command acceptance.

Build 58 is therefore a corrected source package, **not a certified crash-free Windows executable**. The first Windows acceptance sequence is `BUILD_TEST.bat` (which runs Python, localization, compatibility, frontend and Rust checks, then opens the Tauri development app) followed by `BUILD_RELEASE.bat` only if the tests pass and the development app remains open without crashing.
