# ASKOZERO AI Hub 0.9.9 Pre-Release — Development Build 59

## Purpose

Build 58 still terminated on the Tokio worker thread with `STATUS_STACK_OVERFLOW` in the user's Windows development run. This confirms that boxing selected inner async blocks was insufficient to keep the runtime's worker stack within budget.

## Changes

1. Install a process-lifetime custom Tokio multi-thread runtime before constructing the Tauri builder. Worker threads use an explicit 8 MiB stack instead of Tokio's documented 2 MiB default. The runtime is retained in a static `OnceLock` so the handle installed into Tauri never outlives its runtime.
2. Construct `tauri::generate_context!()` on a dedicated 8 MiB thread. This separately protects the Windows process entry thread from stack-heavy generated context initialization.
3. Reserve an 8 MiB Windows executable stack for debug and release binaries through the Tauri build script.
4. Add source-level regression contracts for all three stack budgets and runtime installation.
5. Retain all Build 58 functional changes: monitoring opt-in, no implicit local model start at startup, heap-backed large async command operations, iterative JSON sanitizer, localization and existing feature modules.

## Why both stack changes are present

The earlier Windows dump showed a stack overflow on the main thread. The Build 58 development run then reported `thread 'tokio-rt-worker' has overflowed its stack`. These are distinct thread classes. Build 59 therefore covers three budgets independently: the Windows process executable stack, the Tauri context-construction thread, and Tokio runtime worker threads.

The 8 MiB executable/worker/context stacks are mitigations for the proven stack budget mismatch, not proof that all generated futures are optimally sized. The previously identified oversized async command futures should still be reduced as follow-up code hygiene.

## Verification boundary

- Source-contract checks can verify that the custom runtime and context thread are wired into the source.
- This environment does not provide the Windows MSVC toolchain or the user's Windows runtime; Cargo compilation, `BUILD_TEST.bat`, and live Windows startup are not certified here.
- Build 59 must pass the user's `BUILD_TEST.bat` run before `BUILD_RELEASE.bat` is allowed.

## Build 59.1 compiler correction

The first Windows `cargo test` for Build 59 reported E0271 at the context-thread `join()` call because a function item returning `!` was passed directly to `unwrap_or_else`, whose closure must return `tauri::Context<tauri::Wry>`. Build 59.1 wraps `resume_unwind` in a closure with an explicit `tauri::Context<tauri::Wry>` return type. This addresses that compiler diagnostic only; the Rust build and stack-safety runtime behavior must be re-tested on Windows.
