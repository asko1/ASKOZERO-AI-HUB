# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 47 verification

## Scope

Build 47 responds to the crash reports around Chat, **Assess model launch**, and **Verify real generation**, and restores the project's explicit network-neutrality requirement. It also refines the Model Hub **Add connection** form and removes visual placeholder text from editable inputs.

## Network neutrality

- Removed the loopback-only `reqwest::ClientBuilder::no_proxy()` override from `src-tauri/src/chat.rs` and `src-tauri/src/model_hub.rs`.
- Production HTTP clients do not call `no_proxy()`, `Proxy::none()`, or install an explicit `.proxy(...)` route override.
- The application does not force direct connections, disable VPNs, or bypass a user/system proxy. The entered endpoint is validated and passed to the HTTP client; normal Reqwest proxy resolution remains in effect.
- `docs/BUILD_46_VERIFICATION.md` is retained as historical documentation and begins with a notice that its loopback-bypass behavior was removed in Build 47.

## Model Hub form / UI

- Converted the Add connection container to a semantic `<form>` with `autoComplete="off"`, `noValidate`, and submit handling; the add button is a submit button.
- All editable controls in the form have explicit stable `name` attributes, `autoComplete="off"`, `autoCapitalize="off"`, and `spellCheck={false}` where applicable.
- No JSX `placeholder=` attributes remain in the application source. Persistent labels remain visible; assistive descriptions are provided through ARIA rather than faint in-field prompts.
- The form uses an explicit two-column desktop grid, full-width endpoint/path rows, consistent control sizing, and a one-column responsive layout below 760 px.
- Existing provider selection, URL normalization, local path pickers, HTTP safety toggle, API-key environment variable, and connection policy fields remain present.

## Crash containment and diagnostics

- Added `protect_native_command`, an async `catch_unwind` boundary that converts an unexpected Rust unwind into the app's normal localized process-failure command error.
- Applied the boundary to Chat streaming, chat summarization, deep synthesis, model launch assessment, real-generation verification, model discovery, managed llama profile restart, and hardware inventory.
- Chat request cancellation registrations are removed after the protected operation returns, including when a Rust panic is caught.
- The global panic hook continues writing a sanitized diagnostic record to `%LOCALAPPDATA%\\ASKOZERO AI Hub\\logs\\panic.log` (with a bounded rotating log).
- **Limit:** `catch_unwind` can contain an unwind only. It cannot catch `panic=abort`, native access violations/segmentation faults, stack overflow in all configurations, out-of-memory termination, WebView2 process crashes, or OS termination. Those require native/OS-level evidence and a Windows runtime reproduction.

## Verification executed in the available environment

- Main Python test suite: **296 passed + 38 subtests**.
- Compatibility backend: **15 passed** with `PYTHONPATH=compat/v0_4`.
- Node.js contract scripts: **9/9 passed**.
- Strict localization audit: **15 locales, 819 UI keys per locale, 0 unused UI keys**; backend worker/error catalogs synchronized.
- JSX copy audit and backend localization audit: passed.
- Python `compileall`: passed.
- TypeScript/TSX syntax transpilation: passed for the inspected UI source files; this is a syntax-only check.
- CSS parsing: **1,434 rules, 0 parse errors**.
- Rust source delimiter/structural scan: **11 source files passed**; source-contract tests passed.
- Production Rust network-client source contains no active `no_proxy()`, `Proxy::none()`, or explicit `.proxy(...)` route override. The only obfuscated string match is in a unit test asserting the absence of the old override.
- JSX source contains no `placeholder=` attributes.

## Not verified here

- Rust compilation and execution of Rust unit tests: no `cargo`/`rustc` toolchain is installed in this environment.
- Full `npm run build` (`tsc -b && vite build`): project `node_modules` are not installed; global TypeScript was only used for syntax transpilation, not semantic project typechecking.
- Tauri linking, PyInstaller worker bundling, NSIS packaging, installation/upgrade, and Windows runtime acceptance.
- A live run against the user's model server and a reproduction of the spontaneous process exit. Build 47 is a source development revision, not a certified Windows release.

## Windows diagnostic follow-up

If the app still exits, preserve and inspect:

`%LOCALAPPDATA%\\ASKOZERO AI Hub\\logs\\panic.log`

Also inspect Windows Event Viewer → Windows Logs → Application for an `ASKOZERO.exe` or `WebView2` fault at the same timestamp. A panic log entry indicates a Rust unwind; an Application Error entry without a panic log may point to a native crash or WebView2/OS termination. Do not delete the log before collecting it.
