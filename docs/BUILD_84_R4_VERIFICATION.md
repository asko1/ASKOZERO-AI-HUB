# Build 84 R4 — endpoint form readability verification

## Implementation
- The Add connection button now shares the same grid row as the model-name, API-key and connection-note fields.
- Its wrapper has an explicit 22px label spacer plus a 33px action row (the same height as the three input controls). This replaces the previous `align-items:flex-end` rule, which did not account for the field-label row and caused the button to align too high.
- At widths <=1040px the form moves the action to its own full-width row and removes the spacer; at narrow/mobile widths it remains full-width.
- Endpoint HTTPS/localhost help text changes from 8.5px to 9.5px.
- Connection footer notes change from 7.5px to 8.5px, with 1.45 line-height, 44px minimum height and larger internal padding. The panel adds bottom padding and spacing; its height is content-driven so wrapped notes are not clipped.
- Other explanatory helper/description text is increased by one typographic step in selected semantic components. Status badges, compact telemetry values and input labels are not globally enlarged.

## Automated checks
- Full Python test suite: **450 passed, 38 subtests passed**.
- CSS parsing with tinycss2: **0 top-level parse errors**.
- ZIP integrity: source and patch archives passed `unzip -t`.

## Not performed
- No Windows browser screenshot or Tauri app run is available in this environment. Final visual confirmation must be performed by launching `BUILD_TEST.bat` on Windows at both normal and narrow window widths.
- No Rust or application logic was modified by R4.
