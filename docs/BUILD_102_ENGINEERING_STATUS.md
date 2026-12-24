# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 102 R1 Engineering Status

## R1 test-contract correction

The full target-PC Python run reported 560 passed, 1 skipped and one failure: `test_localization_inventory_reflects_current_audit` still expected 983 UI keys from Build 101, while Build 102 regenerated the inventory with 986 keys. R1 updates the expected count to 986 and asserts that it equals the number of `appReferences`. This is a test/documentation correction only; no runtime code, settings schema, model data or user files are changed.

R1 validation in the preparation environment: the complete affected hygiene test file passed (7 tests), Build 100/102 DXGI and localization contract tests passed (41 tests), all 19 Node.js contract suites passed, strict localization audit confirmed 15 locales and 986 keys with no unused keys, and Worker IPC / Project Hygiene audits passed. A fresh complete pytest run exceeded the preparation container time limit at 51%; it is not claimed as fully passed.

## Scope

Build 102 is a corrective source update based on the user-tested Build 101 tree. Its primary objective is to diagnose and recover DXGI adapter enumeration on Windows when the application can identify the GPU through WMI but DXGI 1.1 reports no adapter.

## DXGI adapter inventory changes

- Replaced inherited COM declarations with flattened, ABI-ordered `IDXGIFactory1`, `IDXGIFactory`, `IDXGIAdapter1`, and `IDXGIAdapter` declarations.
- Calls `CreateDXGIFactory1` / `EnumAdapters1` / `GetDesc1` first.
- If no adapter is returned, retries through `CreateDXGIFactory` / `EnumAdapters` / `GetDesc`.
- Both descriptor layouts use `UIntPtr` for `SIZE_T DedicatedVideoMemory`; the 64-bit PowerShell process reads the complete 64-bit value.
- HRESULTs from factory creation, adapter enumeration and descriptor retrieval are preserved. An unexpected error is not silently treated as a normal end-of-enumeration condition.
- If both enumeration APIs fail to return an adapter, the diagnostic includes both attempted APIs and their HRESULT descriptions.
- Successful rows report which enumeration API supplied the descriptor and retain PCI Vendor/Device identity for WMI matching.
- WMI `AdapterRAM` remains diagnostic-only and a saturated 4 GiB value is not promoted to confirmed physical memory.

## UI feedback improvements

- Media Studio backend explanation now reflects the selected request. Auto states that the selected engine controls backend selection and ASKOZERO does not force an API. Explicit selection names the requested backend and explains that effective execution remains unverified until the engine reports it.
- About displays product version `0.9.9` and Development Build `102` separately.

## Data compatibility

No user data schema, model path, profile, endpoint, credential, chat-history, dataset, LoRA adapter, checkpoint, workspace, workflow, log or generated-media data is intentionally migrated, deleted or rewritten. No compute runtime, driver, SDK or ML framework is installed.

## Verification

- Node.js contract suites: 19/19 passed.
- Build 100/102 DXGI source-contract Python tests: 7 passed.
- Localization contract Python tests: 34 passed.
- Strict localization audit: 15 locales, 986 UI keys per locale, placeholder parity, zero unused keys, no visible unlocalized JSX copy.
- Python `compileall`: passed.
- Worker IPC audit: passed (`asko.zero.worker v1`, 17 error codes, 5 lifecycle states).
- Project hygiene audit: passed (99 unique verification reports, 4 migrated Python runtime modules, 10 Tauri resources).
- A broader mixed Python test command exceeded the 180-second execution limit after partial progress; it is not reported as passed.

## Not verified in the preparation environment

- The embedded C# COM interop and PowerShell 5.1 script have not been executed on Windows.
- The DXGI 1.1 and DXGI 1.0 enumeration paths have not been exercised against the user's AMD RX 580 driver.
- Cargo/Rust compilation, MSVC/Tauri packaging, NSIS/installer and a fresh Windows `BUILD_TEST.bat` / `BUILD_RELEASE.bat` run have not been performed here.
- Full frontend `tsc -b` / Vite production build has not been run because the project dependency tree is not installed in this preparation environment.

## Required target-PC acceptance

1. Run `BUILD_TEST.bat` on the target Windows PC and stop on any failure.
2. In Computer Hardware, run Detect and inspect the complete RX 580 DXGI diagnostic.
3. If DXGI 1.1 fails, confirm whether DXGI 1.0 fallback enumerates the adapter. If both fail, provide both HRESULTs shown in the diagnostic.
4. If enumeration succeeds, confirm the adapter name, PCI IDs, API path and `DedicatedVideoMemory` MB. Do not infer the physical VRAM from the model name or WMI cap.
5. Confirm About shows `0.9.9` and Development Build `102`.
6. Confirm Media Studio helper text changes between Auto and explicit backend selection.
7. Run a small image generation and inspect `[BACKEND]` evidence separately from the requested preference.
8. Run `BUILD_RELEASE.bat` only after all automated checks and target-PC Build Test acceptance pass.
