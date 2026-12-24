# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 43 verification

## Scope

Build 43 is an interface/UX refinement over Build 42. The changes focus on responsive navigation, keyboard accessibility, clearer visual hierarchy and more consistent controls. Existing application workflows, configuration formats, model profiles, chat history and user data were not intentionally migrated or rewritten by this UI pass.

## User-facing changes

- Reworked the small-screen navigation into a slide-in drawer up to 900 CSS pixels instead of permanently reserving a narrow sidebar rail.
- Added a dimmed backdrop; clicking it closes the drawer. Escape also closes it.
- Selecting a navigation destination or Settings closes the drawer on tablet/phone widths.
- Added dialog semantics (`role=dialog`, `aria-modal`) while the drawer is open, and hides the closed drawer from assistive technology.
- Makes the application main area inert while the modal drawer is open so keyboard focus cannot move into the obscured workspace.
- Focus moves into the drawer when opened, is trapped with Tab/Shift+Tab, and returns to the menu trigger when closed.
- Added explicit button types and accessible names to navigation, history deletion and Settings actions.
- Refined design tokens, surfaces, spacing, heading hierarchy, panel rhythm, control sizes, focus states and responsive layouts across Chat, Models, Training, Studio, Settings, Voice and Process Journal.
- Preserved direction-aware layout rules and existing reduced-motion preferences.

## Verification executed

| Check | Result |
|---|---:|
| Main Python suite | 280 passed, 38 subtests passed |
| Targeted UI/UX contract tests | 27 passed, 15 subtests passed |
| Node.js contract suites | 9/9 passed |
| Strict localization audit | 15 locales, 817 UI keys per locale, 0 unused UI keys |
| Backend localization | 37 worker keys + 16 stable error codes synchronized |
| JSX literal-copy audit | Passed; no unlocalized hard-coded UI copy |
| Python compileall | Passed |
| TS/TSX syntax transpilation | 14 files, 0 syntax diagnostics (not semantic typecheck) |
| CSS parser | 1,686 rules, 5,165 declarations, 0 parser errors |
| Project hygiene/resource audit | Passed; all 6 Tauri resources present |

## Explicitly not verified

- A native Windows/Tauri visual run or screenshot-based pixel review was not possible in this environment.
- RTL visual acceptance in Arabic, Urdu and Egyptian Arabic still requires native app review at real viewport sizes.
- `tsc --noEmit` semantic typechecking and Vite production bundling remain unverified because project frontend packages are not installed; syntax transpilation does not replace either.
- Cargo/Rust compilation, Tauri linking, PyInstaller, NSIS, Windows installer and upgrade acceptance remain outside this environment.
- No real model, GPU, voice, media or training workflow was changed or re-certified by this UI-only pass.

## Regression coverage

`tests/test_ux_refinement_contracts.py` verifies responsive drawer behavior, ARIA state, modal/inert semantics, Escape handling, focus trap and focus return, shared design tokens, responsive breakpoints and explicit button semantics.

Build 43 is a source development revision, not a certified Windows release or installer.
