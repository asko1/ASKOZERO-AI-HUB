# ADR-0110: Windows Worker process-tree ownership

## Status
Accepted — implemented in Development Build 108; Windows runtime verification pending.

## Context
The application starts long-running Python Workers. Image generation starts a native `sd-cli.exe` descendant through `subprocess.Popen`. Killing only the direct Tokio child does not guarantee that the native engine is terminated, so an orphaned `sd-cli.exe` can continue consuming CPU, RAM or VRAM after the user stops a task. A further race exists if Python starts the engine before Rust assigns the Worker to its Job Object: existing descendants are not retroactively enrolled.

## Decision
Managed Workers start behind an explicit stdin gate. Rust spawns the Worker, immediately creates and assigns a Windows Job Object with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, and only then writes the startup token. If Job Object assignment fails, startup fails closed and no unmanaged generation is allowed to begin.

All descendants inherit the Job Object. On cancellation ASKOZERO invokes `TerminateJobObject`, waits for `QueryInformationJobObject` to report zero active processes, and uses checked `taskkill /PID <worker> /T /F` if termination or the wait fails. The last Job Object handle is also closed through RAII, so unexpected ASKOZERO shutdown does not leave managed engine children behind.

The Python image adapter adds defensive handling for cancellation before process creation and for the check/spawn/register race. On Windows it invokes `taskkill /PID <sd-cli> /T /F`, then verifies the direct child has exited; direct `terminate`/`kill` remains the fallback.

## Consequences
- Stop covers the Python Worker and native children such as `sd-cli.exe`, not merely the parent PID.
- An image engine is not launched at all if ASKOZERO cannot establish process-tree ownership.
- Task finalization waits for the Job Object to become empty (or invokes the explicit fallback on timeout).
- Unexpected app shutdown closes the Job Object and cleans up its remaining descendants.
- Windows behavior still requires validation on the target Windows installation.
