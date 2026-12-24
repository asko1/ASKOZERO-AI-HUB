# Build 84 R5 — verification

Scope: visual cleanup of helper notes in the “Добавить подключение” card.

Changes:
- Removed the separate border/background frame around the helper-note row.
- Removed the vertical separator before the API-key helper note.
- Removed the horizontal separator used between helper notes in the narrow layout.
- Kept helper text, font sizing, content, form fields, and submit behavior unchanged.

Targeted checks:
- Build 84 R5 helper-note regression tests: 2 passed.
- Build 84 R4 helper typography tests: 5 passed.
- Build 84 R3 endpoint form layout tests: 2 passed.
- Total: 9 passed.

Not performed: Windows Tauri/Rust build or visual runtime verification on the user's machine.
