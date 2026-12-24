# Development Build 97 — verification report

## Scope

Build 97 hardens Live Workspace layout under different panel/window sizes and Windows display scaling. It keeps the Build 96 single-Worker architecture and native detachable window.

## Implemented

- Embedded and detached workspaces are CSS size query containers. Component layout responds to the actual panel/window client dimensions instead of relying only on the main viewport width.
- Embedded Full mode stacks resource cards and log at narrow widths, then switches the resource grid to two columns at smaller widths. Compact mode switches from four metric columns to a two-by-two arrangement when needed. Short panels reduce nonessential header/helper spacing while retaining the key values and scrollable log.
- Detached Full and Compact layouts adapt independently to native window width and height. The native and frontend minimum dimensions are synchronized at 600 x 360 logical pixels to prevent the controls, metrics and log from collapsing into overlapping content.
- Metric labels and numeric values stay on one line with ellipsis when constrained; ordinary words are not broken mid-word. Only long log tokens/paths may wrap, inside the log's own vertical scroller.
- Embedded resize limits are clamped to the available main-area dimensions so a saved size or Windows DPI change cannot force the panel off-screen.
- The single monitoring Worker and event protocol remain unchanged.

## Automated verification completed in the preparation environment

- Python: **511 passed, 38 subtests passed** (`python -m pytest -q`).
- Node.js contract suites: **14/14 passed**, including 16 responsive assertions and the existing Live Workspace native-window contract.
- Strict localization audit: **15/15 locales**, 967 migrated UI keys, zero unused keys, placeholder parity verified.
- Worker IPC audit: passed; namespace v1 and the existing monitor/training event contracts remain synchronized.
- Project Hygiene audit: passed; 94 unique verification reports and 9 Tauri resources present.
- Python `compileall`: passed.
- TypeScript/TSX syntax transpilation: `App.tsx`, `LiveWorkspaceWindow.tsx` and `ui_localization.ts` had **0 syntax diagnostics**. This is not a full semantic `tsc -b` check.
- Rust source delimiter/structure check: passed for 13 source files; this is not a `cargo test` or `cargo check` build.
- CSS parser: 1,811 top-level rules parsed with **0 syntax errors**.
- A full `npm install` was attempted in the preparation environment but registry resolution timed out; therefore `tsc -b && vite build` could not be run here.

## Not verified here

- Full `npm run build` (`tsc -b && vite build`) was not completed because npm registry resolution timed out; run it via `BUILD_TEST.bat` on the target PC.
- `cargo test`, `cargo check`, MSVC/Tauri packaging and WebView2 runtime are not certified by source-contract tests.
- Actual Windows visual acceptance at 100%, 125%, 150% and mixed-DPI multi-monitor configurations requires the target PC.

## Required Windows acceptance

1. Run `BUILD_TEST.bat`; stop on any error.
2. Open Live Workspace in Chat. Verify the chat layout does not move.
3. Test embedded Full and Compact modes at multiple panel sizes, including the minimum allowed size.
4. Confirm all metric headings/numbers remain legible; labels truncate with ellipsis rather than overlap.
5. Add long file paths/diagnostic lines to the training log; verify they wrap inside the log and do not widen the panel.
6. Detach the workspace, resize and move it between displays with different Windows scaling settings.
7. Confirm no second monitor Worker is started and both views receive the same data.
8. Run Release only after all checks pass.
