# Build 84 R3 — verification

## Scope

Visual-only endpoint form adjustment.

## Changes

- Endpoint HTTPS/localhost guidance raised from 7.5px to 8.5px (+1px), line height raised to 1.4 and color moved to the standard secondary text token.
- Add Connection button height fixed to 33px, matching adjacent inputs.
- Submit cell bottom-aligns the button with the inputs while keeping its content horizontally centered.
- Existing responsive breakpoints remain unchanged.

## Tests

- `tests/test_build84_r3_endpoint_form_layout.py`: 2 passed.
- `tests/test_build26_regressions.py`, `tests/test_responsive_ui_contracts.py`, `tests/test_model_hub_defaults_and_layout.py`, `tests/test_ux_refinement_contracts.py`: combined with the new tests, 32 passed and 15 subtests passed.
- CSS brace balance: passed.

## Not run

- Cargo/Rust compile and unit tests.
- Full TypeScript type-check/Vite production build.
- Windows Test/Release build.

This change only adjusts CSS and adds a CSS contract test. No Rust, Python, data, runtime, endpoint or training behavior is changed.
