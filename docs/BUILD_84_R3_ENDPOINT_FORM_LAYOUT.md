# Build 84 R3 — Endpoint form layout

## Changes

- The HTTPS / localhost-only helper line below the endpoint URL now uses 8.5px text (up from 7.5px), a 1.4 line-height and the regular secondary-text color.
- The Add Connection action is exactly 33px high, matching the current endpoint form inputs including “Connection note (optional)”.
- The action cell aligns to the bottom of the grid row so the button sits level with the input controls rather than being vertically centered across the label + input block.
- On narrower layouts, the existing responsive breakpoints remain in effect and the action moves to its own row.

## Visual intent (desktop)

| Model name (optional) | API key environment variable | Connection note (optional) | Action |
|---|---|---|---|
| `[____________________]` | `[____________________]` | `[____________________]` | `[ + Add connection ]` |

All four controls occupy one row. The three inputs and the button have equal height. The action label is centered inside the button and the button is centered inside its fourth grid column.

## Scope

CSS-only UI change. No runtime, endpoint, IPC, credential storage, model or training behavior changed.
