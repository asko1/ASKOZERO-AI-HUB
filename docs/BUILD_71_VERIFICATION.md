# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 71 verification

## Scope

Build 71 corrects the exact Chat rectangle identified by the user. In Build 70, the complete group is the `.chat-content-area .composer-wrap` node. It contains the context meter, random-topic row, text composer, and disclaimer. The last Build 70 CSS background override forced this wrapper to `#0d1717`, making the approximately 960 × 270 px region visibly different from the Chat workspace (`--surface-base: #0a1112`). Earlier Build 67/70 changes targeted only the inner `.composer-box`, not this outer wrapper.

## Change

- Added a final `.chat-content-area .composer-wrap { background: transparent; }` rule so the complete outer wrapper inherits the current Chat workspace backdrop.
- Did not alter `.composer-box`, `.context-usage-meter`, `.chat-composer-aux`, `.composer-toolbar`, `.composer-disclaimer`, control positions, dimensions, borders, focus styles, sticky layout, or scroll behavior.
- No Rust, server lifecycle, diagnostic launcher, localization catalog, user data, dependency, or runtime protocol changes.
- Build 70's diagnostic BAT self-repair in the existing BUILD_TEST and BUILD_RELEASE pipelines is retained unchanged.

## Verification performed in preparation environment

- Focused composer/server regression tests: **6 passed**.
- Node.js contract scripts: **10/10 passed** (assistant prompt, backend errors, chat code/prose, journal, locale formatting, message count, model discovery, model manager, UI locale quality, worker messages).
- Direct strict localization audit: passed; **15 locales × 836 UI keys**, backend error/worker catalogs synchronized, RTL locales ar/ur/arz present. The audit itself completed in 26.26 seconds.
- Project hygiene audit: passed; **59 unique verification reports**, 2 migrated Python runtime modules, 7 Tauri resources present.
- Full pytest run was attempted but did not complete within the container command execution limit. In this environment the localization audit subprocess used by one pytest case exceeds its prior 15-second timeout; the direct audit passes. Therefore a full-suite pass is **not** claimed for Build 71.
- Archive path uniqueness and CRC are checked during packaging.

## Not verified here

- Windows PowerShell 5.1 execution, Cargo/Rust compilation, WebView runtime, native Windows visual appearance and installer generation.
- These must be confirmed on the target Windows PC with `BUILD_TEST.bat`. No `BUILD_RELEASE.bat` run should be done until that test succeeds.
