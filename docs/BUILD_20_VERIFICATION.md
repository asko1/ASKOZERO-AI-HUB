# Development Build 20 — verification report

## Source and UI changes

Build 20 is based on the exact Development Build 19 source archive. This pass focuses on cross-workspace layout resilience and direction-aware UI behavior:

- Common minimum-width/maximum-width guards for page sections, panels, form controls, model cards, generated results, journal and About panels.
- Topbar/profile selector and resource-monitor sizing for reduced widths.
- Long localized labels in Model Hub, Voice Studio, Training, Media Studio, Process Journal and About.
- Logical RTL alignment for topbar actions, journal headings/search, training state, model-card actions and About metadata.
- Explicit LTR rendering for paths, logs, code, and diagnostics in RTL layouts.
- Keyboard-visible focus and reduced-motion support.
- Responsive UI contract tests and a real-device acceptance matrix.

## Automated checks executed

- Main pytest suite: **192 passed, 29 subtests passed**.
- Compatibility backend suite: **15 passed**.
- Strict localization audit: **passed**.
- Locale catalogs: **15/15 locales**, 839 UI keys per locale, 0 unused migrated UI keys.
- Backend error catalog: 14 codes × 15 locales.
- Model Manager catalog: 19 keys × 15 locales.
- Journal catalog: 47 keys × 15 locales.
- Worker/native message catalog: 37 keys × 15 locales.
- Assistant prompt localization: passed for all 15 locales.
- Node localization test scripts: all 8 `tools/test_*.cjs` scripts passed.
- TypeScript/TSX syntax transpilation: **13 files**, no syntax diagnostics (using globally available TypeScript 5.8.3).
- Rust delimiter guard: **11 source files passed**. This is not a Rust compiler.
- CSS structure check: **1,378 balanced blocks**.
- Focused Model Manager, Runtime generation/probe, worker, image diagnostics, QA core and responsive UI tests: **72 passed, 29 subtests passed**.

## Checks not completed in this environment

- `npm install` did not complete before the execution timeout; no local `node_modules` were available. Therefore `npm run build` (`tsc -b && vite build`) was not executed.
- `cargo test` / `cargo check` and Rust compilation were not executed; Cargo/rustc are unavailable.
- No Tauri window was launched for screenshot-based visual inspection.
- No live GPU/model engine was available for Adaptive Runtime or generation smoke testing.
- No actual microphone, speaker, Whisper/Piper binary, ComfyUI server, video workflow, or training runtime was connected.
- No clean install, upgrade, NSIS installer, or uninstall test was run.

## Real-device acceptance

`docs/REAL_DEVICE_ACCEPTANCE.md` defines the manual Windows acceptance scenarios for all requested tracks. Those scenarios are not marked passed based on source tests. They require the user's actual running build, local engine/model files, GPU, and available audio/media tools.

## Data-safety boundary

This pass changes only source UI styles, tests, and documentation. No existing model weights, user datasets, adapters, chat history, or runtime profile files were touched.
