> **Superseded by Development Build 47:** Build 46 temporarily disabled proxy use for loopback requests. That policy was removed after the project owner clarified ASKOZERO's network-neutrality requirement. Build 47 does not call `no_proxy()` or `Proxy::none()` in Model Hub or chat clients; routing is left to Reqwest's normal proxy configuration. The user/system VPN and proxy configuration is not overridden by ASKOZERO. The original Build 46 notes below are retained as a historical record, not as the current behavior.

# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 46 verification

## Scope

Build 46 fixes the Model Hub “Add connection” panel and hardens the localhost endpoint workflow, with particular attention to `http://127.0.0.1:9931` and Windows systems using VPN/system HTTP proxy variables.

## Changes

### Add connection panel

- The panel uses one outer column and a two-column form grid on desktop; the endpoint row, conditional path fields and HTTP warning row span the form width.
- At widths up to 680 CSS px the form collapses to one column; file-picker rows and the submit control become full width.
- Labels, input/select heights, spacing, URL field focus state and submit action are aligned in one final override block at the end of `src/styles.css`.
- URL entry is an explicit `type=url` control with URL keyboard/input hints, `autoComplete=url`, `autoCapitalize=off` and spellcheck disabled.
- The URL change handler copies `currentTarget.value` before the state updater runs.

### Local endpoint workflow

- `http://127.0.0.1:9931` passes browser-side URL validation and Rust-side HTTP security validation as a loopback endpoint. Remote HTTP still requires the explicit insecure-HTTP setting.
- Entering the address only updates local draft state. Saving the profile persists configuration but does not issue a network request or spawn a process.
- Existing saved profiles are probed once after initial configuration load. A new or edited profile is checked only when the user explicitly chooses “Refresh models”.
- `discover_models` and `discover_all_models` are probe-only. Neither calls `ensure_profile_server` or starts a managed `llama-server`.
- Real managed llama.cpp startup remains connected to explicit runtime/chat/generation actions.
- The async reqwest client conditionally calls `no_proxy()` for loopback addresses (`localhost`, `.localhost`, IPv4 127/8, IPv6 loopback) so system/VPN HTTP proxy variables do not divert local requests. Remote endpoints still use normal configured proxies.
- Model endpoint requests remain bounded by 3-second connect timeout and 10-second total timeout, cap response bodies, and do not follow redirects.
- Failed/unavailable endpoints return a recoverable Rust `Err`, update the connection status to unavailable and are surfaced by the UI; they are not represented as a successful empty catalogue.

## Verification results

| Check | Result |
|---|---:|
| Main Python suite | **289 passed, 38 subtests passed** |
| Focused Model Hub / UX / Rust-source / runtime subset | **97 passed** |
| Compatibility suite | **15 passed** |
| Node.js contract suites | **9/9 passed** |
| Localization | **15 locales × 819 UI keys; 0 unused** |
| Backend localization | **37 worker keys + 16 error codes synchronized** |
| Strict localization catalog typecheck | Passed |
| JSX literal-copy audit | Passed; no unlocalized visible JSX strings |
| Python compileall | Passed |
| TS/TSX syntax transpilation | 2 changed files; 0 syntax diagnostics |
| CSS syntax parse | 1,428 top-level rules; 0 errors |
| Rust delimiter scan | 11 source files passed |
| URL smoke test | `http://127.0.0.1:9931` parsed as HTTP loopback |

## Not verified in this environment

- `cargo check`, `cargo test`, or real Rust compilation: `cargo` and `rustc` are unavailable here. The exact Rust APIs are consistent with reqwest 0.12.28 documentation; `ClientBuilder::no_proxy()` is present in that version.
- Semantic `tsc -b` and `vite build`: project `node_modules` are not installed in this runtime. TypeScript transpilation confirms syntax only, not project-wide types.
- Native Windows/Tauri execution, process-level crash dump, live request to the user's `127.0.0.1:9931`, screenshots across supported window sizes, RTL visual acceptance, NSIS installer and upgrade acceptance.

## User-facing validation steps

1. Start ASKOZERO and open Model Hub.
2. Add a connection with a name, adapter and `http://127.0.0.1:9931`.
3. Click “Add connection”. The app should save the profile without launching a process or probing the endpoint automatically.
4. Click “Refresh models” on the saved connection. If no server is listening or the endpoint is not an OpenAI-compatible `/v1/models` service, the app should show an unavailable/diagnostic state and remain open.
5. Check that the local address is reached directly, independent of system/VPN HTTP proxy variables.

Build 46 is a development source revision, not a certified Windows release or installer.
