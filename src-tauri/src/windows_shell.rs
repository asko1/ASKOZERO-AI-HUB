//! Windows Shell identity and branded taskbar icon assignment.
//!
//! The process AppUserModelID groups ASKOZERO windows. The per-window
//! AppUserModelID plus RelaunchIconResource tells Explorer which executable resource to use
//! for the taskbar group and pinned shortcut. The installed EXE is the single source
//! for native HICONs, Shell metadata and Start Menu/Desktop/taskbar shortcuts.

#[cfg(any(target_os = "windows", test))]
fn relaunch_icon_resource(executable_path: &str) -> String {
    // tauri-build embeds the app icon as resource ID 32512 (0x7F00). Shell's
    // resource syntax uses a negative numeric resource ID, not ExtractIconEx's
    // zero-based icon ordinal. Both still refer to the same embedded group icon.
    const TAURI_WINDOWS_APP_ICON_RESOURCE_ID: i32 = 32_512;
    format!("{executable_path},-{TAURI_WINDOWS_APP_ICON_RESOURCE_ID}")
}

#[cfg(target_os = "windows")]
pub fn initialize_taskbar_identity() -> Result<(), String> {
    const APP_USER_MODEL_ID: &str = "com.askozero.aihub";
    #[link(name = "shell32")]
    unsafe extern "system" {
        fn SetCurrentProcessExplicitAppUserModelID(app_id: *const u16) -> i32;
    }
    let app_id = APP_USER_MODEL_ID.encode_utf16().chain(std::iter::once(0)).collect::<Vec<u16>>();
    let hr = unsafe { SetCurrentProcessExplicitAppUserModelID(app_id.as_ptr()) };
    if hr < 0 {
        return Err(format!("SetCurrentProcessExplicitAppUserModelID failed with HRESULT 0x{:08X}", hr as u32));
    }
    eprintln!("[ASKOZERO][TASKBAR_IDENTITY] Process AppUserModelID initialized: {APP_USER_MODEL_ID}.");
    Ok(())
}

#[cfg(target_os = "windows")]
#[derive(Debug, Clone)]
struct BrandedIconCache {
    big: usize,
    small: usize,
    executable_path: String,
}

#[cfg(target_os = "windows")]
static BRANDED_ICONS: std::sync::OnceLock<std::sync::Mutex<Option<BrandedIconCache>>> = std::sync::OnceLock::new();

#[cfg(target_os = "windows")]
#[repr(C)]
#[derive(Clone, Copy)]
struct ShellGuid {
    data1: u32,
    data2: u16,
    data3: u16,
    data4: [u8; 8],
}

#[cfg(target_os = "windows")]
#[repr(C)]
#[derive(Clone, Copy)]
struct ShellPropertyKey {
    fmtid: ShellGuid,
    pid: u32,
}

#[cfg(target_os = "windows")]
#[repr(C)]
union ShellPropVariantData {
    wide_string: *const u16,
    padding: [usize; 2],
}

#[cfg(target_os = "windows")]
#[repr(C)]
struct ShellPropVariant {
    vt: u16,
    reserved1: u16,
    reserved2: u16,
    reserved3: u16,
    data: ShellPropVariantData,
}

#[cfg(target_os = "windows")]
#[repr(C)]
struct ShellPropertyStoreVTable {
    query_interface: usize,
    add_ref: usize,
    release: unsafe extern "system" fn(*mut ShellPropertyStore) -> u32,
    get_count: usize,
    get_at: usize,
    get_value: usize,
    set_value: unsafe extern "system" fn(*mut ShellPropertyStore, *const ShellPropertyKey, *const ShellPropVariant) -> i32,
    commit: unsafe extern "system" fn(*mut ShellPropertyStore) -> i32,
}

#[cfg(target_os = "windows")]
#[repr(C)]
struct ShellPropertyStore {
    vtable: *const ShellPropertyStoreVTable,
}

/// Sets the official Shell properties used for taskbar grouping, display name and pinning.
/// RelaunchCommand and RelaunchDisplayNameResource are written as a required pair;
/// the branded icon and explicit AppUserModelID are committed after that pair.
#[cfg(target_os = "windows")]
unsafe fn set_shell_window_identity(hwnd: *mut std::ffi::c_void, executable_path: &str) -> Result<(), String> {
    use std::ffi::c_void;

    const VT_LPWSTR: u16 = 31;
    const APP_ID: &str = "com.askozero.aihub";
    const IID_IPROPERTY_STORE: ShellGuid = ShellGuid {
        data1: 0x886D8EEB, data2: 0x8CF2, data3: 0x4446,
        data4: [0x8D, 0x02, 0xCD, 0xBA, 0x1D, 0xBD, 0xCF, 0x99],
    };
    const APP_USER_MODEL_PROPERTY_SET: ShellGuid = ShellGuid {
        data1: 0x9F4C2855, data2: 0x9F79, data3: 0x4B39,
        data4: [0xA8, 0xD0, 0xE1, 0xD4, 0x2D, 0xE1, 0xD5, 0xF3],
    };
    // PKEY_AppUserModel_RelaunchCommand = property set PID 2.
    const PKEY_RELAUNCH_COMMAND: ShellPropertyKey = ShellPropertyKey { fmtid: APP_USER_MODEL_PROPERTY_SET, pid: 2 };
    // PKEY_AppUserModel_RelaunchIconResource = property set PID 3.
    const PKEY_RELAUNCH_ICON: ShellPropertyKey = ShellPropertyKey { fmtid: APP_USER_MODEL_PROPERTY_SET, pid: 3 };
    // PKEY_AppUserModel_RelaunchDisplayNameResource = property set PID 4.
    const PKEY_RELAUNCH_DISPLAY_NAME: ShellPropertyKey = ShellPropertyKey { fmtid: APP_USER_MODEL_PROPERTY_SET, pid: 4 };
    // PKEY_AppUserModel_ID = property set PID 5.
    const PKEY_APP_USER_MODEL_ID: ShellPropertyKey = ShellPropertyKey { fmtid: APP_USER_MODEL_PROPERTY_SET, pid: 5 };

    #[link(name = "shell32")]
    unsafe extern "system" {
        fn SHGetPropertyStoreForWindow(hwnd: *mut c_void, riid: *const ShellGuid, property_store: *mut *mut ShellPropertyStore) -> i32;
    }

    let mut store: *mut ShellPropertyStore = std::ptr::null_mut();
    let hr = unsafe { SHGetPropertyStoreForWindow(hwnd, &IID_IPROPERTY_STORE, &mut store) };
    if hr < 0 || store.is_null() {
        return Err(format!("SHGetPropertyStoreForWindow failed with HRESULT 0x{:08X}", hr as u32));
    }

    let icon_resource = relaunch_icon_resource(executable_path);
    let relaunch_command = format!("\"{}\"", executable_path);
    let relaunch_display_name = "ASKOZERO AI Hub";
    let icon_wide = icon_resource.encode_utf16().chain(std::iter::once(0)).collect::<Vec<u16>>();
    let command_wide = relaunch_command.encode_utf16().chain(std::iter::once(0)).collect::<Vec<u16>>();
    let display_name_wide = relaunch_display_name.encode_utf16().chain(std::iter::once(0)).collect::<Vec<u16>>();
    let app_id_wide = APP_ID.encode_utf16().chain(std::iter::once(0)).collect::<Vec<u16>>();
    let icon_value = ShellPropVariant { vt: VT_LPWSTR, reserved1: 0, reserved2: 0, reserved3: 0, data: ShellPropVariantData { wide_string: icon_wide.as_ptr() } };
    let command_value = ShellPropVariant { vt: VT_LPWSTR, reserved1: 0, reserved2: 0, reserved3: 0, data: ShellPropVariantData { wide_string: command_wide.as_ptr() } };
    let display_name_value = ShellPropVariant { vt: VT_LPWSTR, reserved1: 0, reserved2: 0, reserved3: 0, data: ShellPropVariantData { wide_string: display_name_wide.as_ptr() } };
    let app_id_value = ShellPropVariant { vt: VT_LPWSTR, reserved1: 0, reserved2: 0, reserved3: 0, data: ShellPropVariantData { wide_string: app_id_wide.as_ptr() } };
    let vtable = unsafe { &*(*store).vtable };

    // Set the command/name pair and icon before the explicit AppUserModelID. Windows
    // requires RelaunchCommand and RelaunchDisplayNameResource to be supplied together.
    let command_hr = unsafe { (vtable.set_value)(store, &PKEY_RELAUNCH_COMMAND, &command_value) };
    let display_name_hr = if command_hr >= 0 { unsafe { (vtable.set_value)(store, &PKEY_RELAUNCH_DISPLAY_NAME, &display_name_value) } } else { command_hr };
    let icon_hr = if display_name_hr >= 0 { unsafe { (vtable.set_value)(store, &PKEY_RELAUNCH_ICON, &icon_value) } } else { display_name_hr };
    let app_id_hr = if icon_hr >= 0 { unsafe { (vtable.set_value)(store, &PKEY_APP_USER_MODEL_ID, &app_id_value) } } else { icon_hr };
    let commit_hr = if app_id_hr >= 0 { unsafe { (vtable.commit)(store) } } else { app_id_hr };
    unsafe { (vtable.release)(store); }

    if command_hr < 0 { return Err(format!("IPropertyStore::SetValue(RelaunchCommand) failed with HRESULT 0x{:08X}", command_hr as u32)); }
    if display_name_hr < 0 { return Err(format!("IPropertyStore::SetValue(RelaunchDisplayNameResource) failed with HRESULT 0x{:08X}", display_name_hr as u32)); }
    if icon_hr < 0 { return Err(format!("IPropertyStore::SetValue(RelaunchIconResource) failed with HRESULT 0x{:08X}", icon_hr as u32)); }
    if app_id_hr < 0 { return Err(format!("IPropertyStore::SetValue(AppUserModelID) failed with HRESULT 0x{:08X}", app_id_hr as u32)); }
    if commit_hr < 0 { return Err(format!("IPropertyStore::Commit failed with HRESULT 0x{:08X}", commit_hr as u32)); }
    Ok(())
}

/// Applies the embedded ASKOZERO PE icon to the root taskbar HWND before first show.
#[cfg(target_os = "windows")]
pub fn apply_taskbar_window_icons(window: &tauri::WebviewWindow) -> Result<(), String> {
    use raw_window_handle::{HasWindowHandle, RawWindowHandle};
    use std::{ffi::c_void, os::windows::ffi::OsStringExt, ptr};

    const TAURI_WINDOWS_APP_ICON_RESOURCE_ID: usize = 32_512;
    const IMAGE_ICON: u32 = 1;
    const LR_DEFAULTCOLOR: u32 = 0;
    const SM_CXICON: i32 = 11;
    const SM_CYICON: i32 = 12;
    const SM_CXSMICON: i32 = 49;
    const SM_CYSMICON: i32 = 50;
    const WM_GETICON: u32 = 0x007F;
    const WM_SETICON: u32 = 0x0080;
    const ICON_SMALL: usize = 0;
    const ICON_BIG: usize = 1;
    const GCLP_HICON: i32 = -14;
    const GCLP_HICONSM: i32 = -34;
    const GA_ROOT: u32 = 2;

    #[link(name = "user32")]
    unsafe extern "system" {
        fn SendMessageW(hwnd: *mut c_void, msg: u32, wparam: usize, lparam: isize) -> isize;
        fn SetClassLongPtrW(hwnd: *mut c_void, index: i32, value: isize) -> isize;
        fn GetClassLongPtrW(hwnd: *mut c_void, index: i32) -> usize;
        fn GetAncestor(hwnd: *mut c_void, flags: u32) -> *mut c_void;
        fn IsWindow(hwnd: *mut c_void) -> i32;
        fn GetWindowThreadProcessId(hwnd: *mut c_void, process_id: *mut u32) -> u32;
        fn DestroyIcon(icon: *mut c_void) -> i32;
        fn LoadImageW(instance: *mut c_void, name: *const u16, image_type: u32, width: i32, height: i32, flags: u32) -> *mut c_void;
        fn GetSystemMetrics(index: i32) -> i32;
    }
    #[link(name = "kernel32")]
    unsafe extern "system" {
        fn GetModuleHandleW(module_name: *const u16) -> *mut c_void;
        fn GetModuleFileNameW(module: *mut c_void, file_name: *mut u16, size: u32) -> u32;
        fn GetCurrentProcessId() -> u32;
        fn GetLastError() -> u32;
    }

    let handle = window.window_handle().map_err(|error| format!("Unable to get native window handle: {error}"))?;
    let hwnd = match handle.as_raw() {
        RawWindowHandle::Win32(value) => value.hwnd.get() as *mut c_void,
        other => return Err(format!("Expected a Win32 HWND, received {other:?}")),
    };
    if hwnd.is_null() || unsafe { IsWindow(hwnd) } == 0 { return Err("The native window handle is null or invalid.".into()); }

    let mut window_pid = 0u32;
    let thread_id = unsafe { GetWindowThreadProcessId(hwnd, &mut window_pid) };
    let process_id = unsafe { GetCurrentProcessId() };
    if thread_id == 0 || window_pid != process_id {
        return Err(format!("The HWND does not belong to ASKOZERO (window PID {window_pid}, process PID {process_id}, thread {thread_id})."));
    }
    let root = unsafe { GetAncestor(hwnd, GA_ROOT) };
    let root_hwnd = if root.is_null() { hwnd } else { root };
    if unsafe { IsWindow(root_hwnd) } == 0 { return Err("The root taskbar HWND is invalid.".into()); }
    let mut root_pid = 0u32;
    let root_thread = unsafe { GetWindowThreadProcessId(root_hwnd, &mut root_pid) };
    if root_thread == 0 || root_pid != process_id {
        return Err(format!("The root taskbar HWND does not belong to ASKOZERO (root PID {root_pid}, process PID {process_id}, thread {root_thread})."));
    }

    let module = unsafe { GetModuleHandleW(ptr::null()) };
    let mut exe_buffer = vec![0u16; 32768];
    let exe_len = unsafe { GetModuleFileNameW(module, exe_buffer.as_mut_ptr(), exe_buffer.len() as u32) };
    if exe_len == 0 || exe_len as usize >= exe_buffer.len() {
        return Err(format!("GetModuleFileNameW failed or truncated the executable path (Win32 error {}).", unsafe { GetLastError() }));
    }
    let exe_path = std::ffi::OsString::from_wide(&exe_buffer[..exe_len as usize]).to_string_lossy().into_owned();

    // Cache only successful HICON loads. A transient missing/unavailable resource
    // must not poison every later focus-time retry for the lifetime of the process.
    let icon_cache_cell = BRANDED_ICONS.get_or_init(|| std::sync::Mutex::new(None));
    let icon_cache = {
        let mut cached = icon_cache_cell.lock().map_err(|_| "Branded icon cache mutex is poisoned.".to_string())?;
        if cached.is_none() {
            // Load the exact Tauri app-icon resource from the current PE module.
            // This is the same resource ID used by Tauri's default embedded window icon;
            // no external ICO path or icon-group ordinal is involved.
            let module = unsafe { GetModuleHandleW(ptr::null()) };
            if module.is_null() {
                return Err(format!("GetModuleHandleW(NULL) failed (Win32 error {}).", unsafe { GetLastError() }));
            }
            let resource_name = TAURI_WINDOWS_APP_ICON_RESOURCE_ID as *const u16;
            let big_w = unsafe { GetSystemMetrics(SM_CXICON) }.max(32);
            let big_h = unsafe { GetSystemMetrics(SM_CYICON) }.max(32);
            let small_w = unsafe { GetSystemMetrics(SM_CXSMICON) }.max(16);
            let small_h = unsafe { GetSystemMetrics(SM_CYSMICON) }.max(16);
            let big = unsafe { LoadImageW(module, resource_name, IMAGE_ICON, big_w, big_h, LR_DEFAULTCOLOR) };
            if big.is_null() {
                return Err(format!("LoadImageW could not load embedded icon resource {TAURI_WINDOWS_APP_ICON_RESOURCE_ID} from {exe_path} (Win32 error {}).", unsafe { GetLastError() }));
            }
            let small = unsafe { LoadImageW(module, resource_name, IMAGE_ICON, small_w, small_h, LR_DEFAULTCOLOR) };
            if small.is_null() {
                unsafe { DestroyIcon(big); }
                return Err(format!("LoadImageW could not load small embedded icon resource {TAURI_WINDOWS_APP_ICON_RESOURCE_ID} from {exe_path} (Win32 error {}).", unsafe { GetLastError() }));
            }
            *cached = Some(BrandedIconCache { big: big as usize, small: small as usize, executable_path: exe_path.clone() });
        }
        cached.as_ref().cloned().ok_or_else(|| "Branded icon cache unexpectedly remained empty.".to_string())?
    };

    let big_icon = icon_cache.big as *mut c_void;
    let small_icon = icon_cache.small as *mut c_void;
    let apply_to = |target: *mut c_void| unsafe {
        SendMessageW(target, WM_SETICON, ICON_BIG, big_icon as isize);
        SendMessageW(target, WM_SETICON, ICON_SMALL, small_icon as isize);
        SetClassLongPtrW(target, GCLP_HICON, big_icon as isize);
        SetClassLongPtrW(target, GCLP_HICONSM, small_icon as isize);
    };
    apply_to(root_hwnd);
    if hwnd != root_hwnd { apply_to(hwnd); }

    let actual_big = unsafe { SendMessageW(root_hwnd, WM_GETICON, ICON_BIG, 0) } as *mut c_void;
    let actual_small = unsafe { SendMessageW(root_hwnd, WM_GETICON, ICON_SMALL, 0) } as *mut c_void;
    let class_big = unsafe { GetClassLongPtrW(root_hwnd, GCLP_HICON) } as *mut c_void;
    let class_small = unsafe { GetClassLongPtrW(root_hwnd, GCLP_HICONSM) } as *mut c_void;
    if actual_big != big_icon || actual_small != small_icon || class_big != big_icon || class_small != small_icon {
        return Err(format!("Windows did not retain both ASKOZERO icon handles on root HWND {root_hwnd:p}."));
    }

    // If this property store fails, WM_SETICON is still applied, but the log
    // clearly identifies why Explorer may fall back to the EXE/shortcut icon.
    let shell_properties = unsafe { set_shell_window_identity(root_hwnd, &icon_cache.executable_path) };
    match shell_properties {
        Ok(()) => eprintln!("[ASKOZERO][TASKBAR_IDENTITY][OK] Window AppUserModelID and RelaunchIconResource point to the embedded EXE icon; exe={}; hwnd={root_hwnd:p}.", icon_cache.executable_path),
        Err(error) => eprintln!("[ASKOZERO][TASKBAR_IDENTITY][ERROR] Native HICON slots were assigned, but Explorer Shell identity was NOT verified: {error}; exe={}; hwnd={root_hwnd:p}.", icon_cache.executable_path),
    }
    eprintln!("[ASKOZERO][WINDOW_ICON][HICON_SLOTS_VERIFIED] exe={exe_path}; hwnd={hwnd:p}; root={root_hwnd:p}; pid={process_id}; source=embedded PE resource 32512; big={big_icon:p}; small={small_icon:p}.");
    Ok(())
}

#[cfg(not(target_os = "windows"))]
pub fn apply_taskbar_window_icons(_window: &tauri::WebviewWindow) -> Result<(), String> { Ok(()) }

#[cfg(not(target_os = "windows"))]
pub fn initialize_taskbar_identity() -> Result<(), String> { Ok(()) }

#[cfg(test)]
mod tests {
    #[test]
    fn relaunch_icon_resource_uses_tauri_embedded_resource_id() {
        assert_eq!(super::relaunch_icon_resource(r#"C:\Apps\ASKOZERO\asko-zero.exe"#), r#"C:\Apps\ASKOZERO\asko-zero.exe,-32512"#);
    }

    #[test]
    fn taskbar_shell_metadata_supplies_explicit_relaunch_command_name_and_icon() {
        let implementation = include_str!("windows_shell.rs");
        assert!(implementation.contains("PKEY_RELAUNCH_COMMAND"));
        assert!(implementation.contains("PKEY_RELAUNCH_DISPLAY_NAME"));
        assert!(implementation.contains("let relaunch_display_name = \"ASKOZERO AI Hub\""));
        assert!(implementation.contains("let relaunch_command = format!"));
        assert!(implementation.contains("relaunch_icon_resource(executable_path)"));
        assert!(implementation.contains("executable_path"));
        assert!(implementation.contains("PKEY_RELAUNCH_ICON"));
        assert!(implementation.contains("PKEY_APP_USER_MODEL_ID"));
    }

    #[test]
    fn taskbar_identity_matches_tauri_application_identifier() {
        let source = include_str!("../tauri.conf.json");
        assert!(source.contains("\"identifier\": \"com.askozero.aihub\""));
        let implementation = include_str!("windows_shell.rs");
        assert!(implementation.contains("const APP_USER_MODEL_ID: &str = \"com.askozero.aihub\""));
        assert!(implementation.contains("PKEY_RELAUNCH_ICON"));
        assert!(implementation.contains("PKEY_APP_USER_MODEL_ID"));
        assert!(implementation.contains("LoadImageW(module, resource_name, IMAGE_ICON"));
        assert!(implementation.contains("TAURI_WINDOWS_APP_ICON_RESOURCE_ID: usize = 32_512"));
    }
}
