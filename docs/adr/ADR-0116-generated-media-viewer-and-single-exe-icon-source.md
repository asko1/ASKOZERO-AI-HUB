# ADR-0116 — Full-size generated-media viewer and one Windows icon source

- Status: Accepted
- Build: 115 R19

## Context

The generated-image viewer was rendered inside the main application DOM tree with a smaller fixed dialog. The image used intrinsic sizing and could be clipped or appear undersized relative to the available display area. Windows also had multiple icon sources: the ICO build asset, a separately copied runtime ICO, window HICONs, Shell relaunch metadata and shortcut icon paths. The executable resource appeared correctly in Task Manager while the taskbar/pinned shortcut could still show a stale or unrelated file-type icon.

## Decision

1. Read the original generated output when opening the viewer; do not treat the result-grid preview cache as the authoritative full-size source.
2. Render the viewer through a React portal to `document.body` so application-shell overflow and stacking contexts cannot constrain the overlay.
3. Use a near-full-viewport dialog with `object-fit: contain`; the viewer may scale the source to the available stage but must never crop or rewrite the original image.
4. Embed the multi-resolution AZ icon in the Windows executable and use `LoadImageW` with Tauri resource ID `32512` on the running executable for large and small native window icons.
5. Set Shell relaunch icon metadata and NSIS shortcut icon paths to the same executable resource. Do not copy a second runtime ICO file into the installation directory.
6. Refresh only the known ASKOZERO pinned shortcut and notify Explorer; do not enumerate or rewrite unrelated pins.

## Consequences

- The original generated image remains the source of truth; preview layout is independent of thumbnail layout.
- Task Manager, taskbar HWND icons, Shell relaunch metadata and created shortcuts use a single embedded icon resource.
- The source ICO remains required during compilation, but no duplicate ICO is required at runtime.
- Existing pins may retain a Windows Explorer icon cache until the old pin is removed and the new Start Menu shortcut is pinned.
- Windows compilation and Explorer verification remain mandatory release acceptance checks; static contracts are not substitutes for those checks.
