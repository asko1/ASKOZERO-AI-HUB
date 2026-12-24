# ADR-0109: Assign the branded Windows icon before a window becomes visible

- Status: Accepted
- Date: 2026-12-24

## Context

Build 105 already used Tauri's named `tauri-build` executable icon resource and assigned `ICON_BIG`, `ICON_SMALL`, `HICON` and `HICONSM`. The user still reported a generic taskbar icon. Tauri's build/resource contract confirms that `tauri-build` is the intended named resource; therefore repeating the same resource-name lookup was not a sufficient next step.

A remaining lifecycle risk was identified: the main Tauri window used the default visible startup behavior, while native icon assignment happened later in the application setup callback. Windows Explorer can create/cache the taskbar button when a top-level window first becomes visible. The same issue existed for the dynamically created detached window, which was built visible before the direct HWND icon assignment.

The raw window handle also was treated as if it were necessarily the shell-visible top-level HWND. That assumption was not explicitly checked.

## Decision

1. Configure the main window with `visible: false`.
2. In setup, assign the Tauri small icon, resolve and validate the root HWND, set and read back both native icon slots and class icon slots, then show the main window.
3. Reapply and verify the icon immediately after showing, and again on focus.
4. Create the detached Live Workspace hidden, assign and verify its icon, show it, and perform a post-show verification.
5. Verify the HWND belongs to the current ASKOZERO process and log the exact executable path, root HWND, PID, icon resource source, sizes and handles.
6. Preserve non-fatal icon diagnostics: an icon problem must not prevent the application from starting.
7. Do not substitute `IDI_APPLICATION` or another generic Windows icon when the branded resource cannot be loaded.

## Consequences

The Shell-visible taskbar button is now created only after the application has attempted to install the branded icon. Both the wrapper HWND and its resolved root HWND receive the icon when they differ. Startup may show the main window a fraction later, after native initialization. No model, profile, configuration schema, dependency, user-data migration or generated-media path changes.

## Verification boundary

Source contracts verify hidden-before-show ordering, root-HWND validation, process ownership, both native icon slots, read-back checks and the multi-resolution ICO. A Windows Release build and actual Explorer/taskbar observation are still required to prove the visible result on the target machine. If the taskbar remains generic despite successful pre-show/post-show logs, the next investigation must focus on the specific shortcut/AppUserModelID/cache path and compare the installed executable resource; it must not repeat blind icon-slot assignments.
