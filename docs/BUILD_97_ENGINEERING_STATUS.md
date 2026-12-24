# Build 97 engineering status — Live Workspace adaptive layout

## Completed in source

- Container-query based layout for embedded and detached Live Workspace.
- Responsive Full/Compact metric arrangements by actual container width and height.
- Explicit no-overlap text behavior: metric labels/values remain on one line; long labels use ellipsis; log content wraps only inside its scroller.
- Embedded panel resize floors adapt to the available main-area size.
- Native detached window and restored geometry minimum are synchronized at 600 x 360 logical pixels.
- Single monitor Worker and shared event stream preserved.

## Preparation-environment checks

- Python 511 passed + 38 subtests.
- Node.js contract suites 14/14 passed.
- Localization 15/15; Worker IPC and Project Hygiene audits passed.
- CSS parse: 1,811 top-level rules, zero syntax errors.
- TSX syntax: zero diagnostics in the three changed frontend source files.

## Acceptance required

- Windows `tsc -b && vite build`, `cargo test`, `cargo check`, MSVC and WebView2.
- Visual testing at 100%, 125%, 150% Windows display scaling and mixed-DPI monitor movement.
- Confirm detached native window can resize/move and remains legible at its minimum size.

## Non-goals

- No new monitoring backend or duplicate Worker.
- No model, endpoint, training or user-data migrations.
- No change to model execution or training behavior.
