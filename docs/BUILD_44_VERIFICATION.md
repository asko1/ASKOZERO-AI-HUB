# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 44 verification

## Change

The user tested Build 43 with the real release build command and reported:

```text
src/App.tsx:455:29 - error TS2552: Cannot find name 'HTMLAsideElement'.
```

Fixed the invalid type in `src/App.tsx`:

```tsx
const sidebarRef = useRef<HTMLElementTagNameMap["aside"] | null>(null);
```

`HTMLElementTagNameMap["aside"]` is the DOM library's canonical element type for `<aside>`. It is accepted by the JSX ref for the aside element and keeps ref/querySelector typing intact. No runtime logic, markup, persistence, model data or user settings changed.

## Regression coverage

Added `test_sidebar_ref_uses_a_real_dom_type_for_aside_elements` in `tests/test_ux_refinement_contracts.py`. It asserts the canonical type mapping is present and the invalid `HTMLAsideElement` identifier is absent from `src/App.tsx`.

## Verification status

| Check | Result |
|---|---:|
| UI/UX contract tests | 9 passed |
| Responsive UI contract tests | 5 passed + 15 subtests |
| Combined targeted UI/UX + responsive tests | 14 passed + 15 subtests |
| Node.js contract suites | 9/9 passed |
| Strict localization audit | 15 locales × 817 UI keys; 0 unused UI keys |
| Project hygiene/resource audit | Passed; 6/6 Tauri resources present |
| Python compileall | Passed |
| Standalone TypeScript DOM type probe | Passed (global TypeScript 5.8.3) |
| Full frontend dependency install | Timed out in this environment |
| Full Python suite | Attempted; did not complete before the 120-second command timeout (no pass result claimed) |
| `npm run build` (`tsc -b && vite build`) | Not run; pinned dependencies could not be installed before timeout |
| Native Windows `BUILD_RELEASE.bat` | Not run |

The source-level fix addresses the reported TypeScript error. The complete user-facing Windows build command must still be rerun to detect any additional type/build errors. Do not treat this source archive as a prebuilt Windows installer.
