# Build 92 engineering status

## Priority 1 — Resource monitoring
- Monitoring remains opt-in and runs only while the Monitoring page is open.
- VRAM used-only readings are compact in the headline; the “total capacity unavailable” explanation is secondary detail.
- Windows GPU provider identifiers are shortened in the metric card while retaining the complete value as a tooltip.
- WDDM Engine and Adapter Memory CIM queries fail independently; a missing provider does not suppress the other provider.
- PowerShell output parsing tolerates a diagnostic line before a complete JSON payload, and the subprocess remains non-interactive, hidden where supported and time-bounded.
- Unknown readings remain unknown; no guessed GPU load or VRAM total is introduced.

## Priority 2 — Model memory planning
- No behavior change in Build 92. The Build 86 mixed CPU/GPU KV-cache placement estimate and its regression coverage are preserved.

## Priority 3 — LoRA
- No behavior change in Build 92. GGUF attach/detach and PEFT export/merge remain unchanged.

## Priority 4 — Process reliability
- No lifecycle/orchestrator change in Build 92. Build 90 system-monitor process handling is preserved.

## Priority 5 — Windows build reproducibility
- No dependency resolver change in Build 92. Build 88 pip-tools 7.5.2 compatibility and Build 87 lock bootstrapping remain preserved.

## Verification boundary
- Python: 498 passed, 38 subtests passed; focused Worker/Monitoring tests: 50 passed, 23 subtests passed.
- Node.js: 11/11 contract suites passed; localization 15/15; Worker IPC and Project Hygiene audits passed.
- Full `tsc -b && vite build`, PowerShell WDDM execution, Windows Cargo/MSVC and hardware-specific RX 580 telemetry were not run in this preparation environment.
