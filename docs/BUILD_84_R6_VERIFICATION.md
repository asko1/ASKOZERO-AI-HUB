# Build 84 R6 — Verification

## Scope
- Changed the left-navigation label for the existing `help` section to `FAQ` in all 15 supported locales.
- Preserved the section ID, route, icon, FAQ content, and localized FAQ explanations.
- Carries forward Build 84 R5 cleanup of decorative lines around endpoint helper notes.
- No model, endpoint, inference, training, or user-data behavior was changed.

## Automated checks performed in the available environment
- Full Python test suite: **453 passed, 38 subtests passed**.
- Strict UI localization audit: **15/15 locales**, 897 UI message keys, no unlocalized UI copy.
- UI locale quality audit: passed; the universal `FAQ` navigation label is explicitly allow-listed only for `application shell / nav.help`.
- Dedicated FAQ navigation label test: passed; exactly 15 locale values and all equal `FAQ`.

## User-reported smoke tests (not CI evidence)
- Five models: user confirmed detection, assessment, and successful use in chat.
- Native Trainer: user confirmed a successful run at the 128-example setting.

## Not verified here
- Windows Rust/Cargo compilation and Tauri build.
- Full Vite production build / TypeScript project type-check (project `node_modules` are not installed in this environment).
- Windows runtime rendering and Release installer.
