# Build 84 R4 verification

## Scope
This update is a UI-only correction to the Model Hub connection form. No endpoint, model-assessment, worker, or training behavior is changed.

## Changes
- The Add connection button now uses a two-row grid: a label-height spacer (22px) followed by a 33px button. This aligns its top and bottom edges with the input controls beside it instead of aligning it with their labels.
- At widths <=1040px, the spacer is removed and the button moves to its own full-width row. At mobile widths it remains full-width.
- The HTTPS/localhost help text increases from 8.5px to 9.5px.
- The two connection-save/security notes increase from 7.5px to 8.5px, gain 1.45 line-height, padding and a 44px minimum height. The parent panel gets more bottom breathing room and can grow with wrapped text.
- Explanatory copy in selected helper, hint and description components is increased by one typographic step. Compact badges, telemetry values and input labels are intentionally excluded.
- Previous Build 84 R1-R3 update instructions are archived; the root BUILD84_UPDATE_INSTRUCTIONS.txt describes only the current build.

## Tests
- Full Python test suite: 448 passed, 38 subtests passed.
- Endpoint layout and typography regression tests are included.
- Responsive rules for desktop/tablet/mobile are covered by source-contract tests.

## Not run in this environment
- Windows Tauri/Rust compilation.
- Vite production build and browser-level visual regression.

These must be verified with BUILD_TEST.bat on Windows before a Release build.
