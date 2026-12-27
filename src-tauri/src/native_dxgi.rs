//! Native Windows DXGI adapter inventory.
//!
//! This deliberately avoids PowerShell `Add-Type`/CodeDom. Hardware discovery must
//! not depend on TEMP/TMP, a C# compiler, a profile, or the user's PowerShell setup.

use serde::Serialize;
use std::{ffi::c_void, mem, ptr};

const DXGI_ERROR_NOT_FOUND: i32 = 0x887A_0002u32 as i32;
const IDXGI_FACTORY1_IID: Guid = Guid {
    data1: 0x770A_AE78,
    data2: 0xF26F,
    data3: 0x4DBA,
    data4: [0xA8, 0x29, 0x25, 0x3C, 0x83, 0xD1, 0xB3, 0x87],
};
const IDXGI_FACTORY_IID: Guid = Guid {
    data1: 0x1BC6_EA02,
    data2: 0xEF36,
    data3: 0x464F,
    data4: [0xBF, 0x0C, 0x21, 0xCA, 0x39, 0xE5, 0x16, 0x8A],
};

#[repr(C)]
#[derive(Clone, Copy)]
struct Guid {
    data1: u32,
    data2: u16,
    data3: u16,
    data4: [u8; 8],
}

#[repr(C)]
#[derive(Clone, Copy)]
struct Luid {
    low_part: u32,
    high_part: i32,
}

#[repr(C)]
struct DxgiAdapterDesc1 {
    description: [u16; 128],
    vendor_id: u32,
    device_id: u32,
    sub_sys_id: u32,
    revision: u32,
    dedicated_video_memory: usize,
    dedicated_system_memory: usize,
    shared_system_memory: usize,
    adapter_luid: Luid,
    flags: u32,
}

#[repr(C)]
struct DxgiAdapterDesc {
    description: [u16; 128],
    vendor_id: u32,
    device_id: u32,
    sub_sys_id: u32,
    revision: u32,
    dedicated_video_memory: usize,
    dedicated_system_memory: usize,
    shared_system_memory: usize,
    adapter_luid: Luid,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "PascalCase")]
pub struct AdapterMemory {
    pub name: String,
    pub dedicated_video_memory_mb: u64,
    pub vendor_id: u32,
    pub device_id: u32,
    pub enumeration_api: String,
}

type CreateFactoryFn = unsafe extern "system" fn(*const Guid, *mut *mut c_void) -> i32;
type EnumAdaptersFn = unsafe extern "system" fn(*mut c_void, u32, *mut *mut c_void) -> i32;
type GetDesc1Fn = unsafe extern "system" fn(*mut c_void, *mut DxgiAdapterDesc1) -> i32;
type GetDescFn = unsafe extern "system" fn(*mut c_void, *mut DxgiAdapterDesc) -> i32;
type ReleaseFn = unsafe extern "system" fn(*mut c_void) -> u32;

#[link(name = "kernel32")]
extern "system" {
    #[link_name = "LoadLibraryExW"]
    fn load_library_ex_w(file_name: *const u16, file: *mut c_void, flags: u32) -> *mut c_void;
    #[link_name = "GetProcAddress"]
    fn get_proc_address(module: *mut c_void, proc_name: *const i8) -> *mut c_void;
    #[link_name = "FreeLibrary"]
    fn free_library(module: *mut c_void) -> i32;
    #[link_name = "GetLastError"]
    fn get_last_error() -> u32;
}

struct DxgiModule(*mut c_void);

impl DxgiModule {
    fn load() -> Result<Self, String> {
        let name: Vec<u16> = "dxgi.dll".encode_utf16().chain(std::iter::once(0)).collect();
        // LOAD_LIBRARY_SEARCH_SYSTEM32 prevents loading a same-named dxgi.dll
        // from the working directory or an application-controlled search path.
        const LOAD_LIBRARY_SEARCH_SYSTEM32: u32 = 0x0000_0800;
        let module = unsafe { load_library_ex_w(name.as_ptr(), ptr::null_mut(), LOAD_LIBRARY_SEARCH_SYSTEM32) };
        if module.is_null() {
            let error = unsafe { get_last_error() };
            return Err(format!(
                "LoadLibraryExW(dxgi.dll, LOAD_LIBRARY_SEARCH_SYSTEM32) failed with Win32 error {error}"
            ));
        }
        Ok(Self(module))
    }

    unsafe fn procedure(&self, name: &'static [u8]) -> Result<*mut c_void, String> {
        debug_assert_eq!(name.last(), Some(&0));
        let procedure = get_proc_address(self.0, name.as_ptr().cast());
        if procedure.is_null() {
            let error = get_last_error();
            return Err(format!(
                "GetProcAddress(dxgi.dll!{}) failed with Win32 error {error}",
                String::from_utf8_lossy(&name[..name.len().saturating_sub(1)])
            ));
        }
        Ok(procedure)
    }
}

impl Drop for DxgiModule {
    fn drop(&mut self) {
        if !self.0.is_null() {
            unsafe {
                free_library(self.0);
            }
        }
    }
}

struct ComPtr(*mut c_void);

impl ComPtr {
    fn new(pointer: *mut c_void) -> Option<Self> {
        (!pointer.is_null()).then_some(Self(pointer))
    }
}

impl Drop for ComPtr {
    fn drop(&mut self) {
        if self.0.is_null() {
            return;
        }
        unsafe {
            let release: ReleaseFn = vtable_method(self.0, 2);
            release(self.0);
        }
    }
}

/// Read a COM method from its ABI-defined vtable slot.
/// The caller must pass a live interface pointer and the exact method type/slot.
unsafe fn vtable_method<T: Copy>(object: *mut c_void, slot: usize) -> T {
    let vtable = *(object as *mut *mut *mut c_void);
    let entry = *vtable.add(slot);
    mem::transmute_copy(&entry)
}

fn hresult_text(operation: &str, hr: i32) -> String {
    format!("{operation} failed with HRESULT 0x{:08X}", hr as u32)
}

fn adapter_name(description: &[u16; 128]) -> String {
    let length = description
        .iter()
        .position(|character| *character == 0)
        .unwrap_or(description.len());
    String::from_utf16_lossy(&description[..length])
        .trim()
        .to_string()
}

unsafe fn enumerate_factory1(factory: *mut c_void, attempts: &mut Vec<String>) -> Vec<AdapterMemory> {
    // IDXGIFactory1 inherits IUnknown (0..2), IDXGIObject (3..6), and
    // IDXGIFactory (7..11); EnumAdapters1 is slot 12.
    let enumerate: EnumAdaptersFn = vtable_method(factory, 12);
    let mut adapters = Vec::new();

    for index in 0..32u32 {
        let mut adapter_pointer = ptr::null_mut();
        let hr = enumerate(factory, index, &mut adapter_pointer);
        if hr == DXGI_ERROR_NOT_FOUND {
            if index == 0 {
                attempts.push(format!(
                    "IDXGIFactory1::EnumAdapters1(0) returned DXGI_ERROR_NOT_FOUND (HRESULT 0x{:08X})",
                    hr as u32
                ));
            }
            break;
        }
        if hr < 0 {
            attempts.push(hresult_text(
                &format!("IDXGIFactory1::EnumAdapters1({index})"),
                hr,
            ));
            break;
        }
        let Some(adapter) = ComPtr::new(adapter_pointer) else {
            attempts.push(format!(
                "IDXGIFactory1::EnumAdapters1({index}) returned S_OK with a null adapter pointer"
            ));
            break;
        };

        // IDXGIAdapter1 inherits IDXGIAdapter (slot 9); GetDesc1 is slot 10.
        let get_desc: GetDesc1Fn = vtable_method(adapter.0, 10);
        let mut description: DxgiAdapterDesc1 = mem::zeroed();
        let desc_hr = get_desc(adapter.0, &mut description);
        if desc_hr < 0 {
            attempts.push(hresult_text(
                &format!("IDXGIAdapter1::GetDesc1({index})"),
                desc_hr,
            ));
            break;
        }

        adapters.push(AdapterMemory {
            name: adapter_name(&description.description),
            dedicated_video_memory_mb: (description.dedicated_video_memory as u64) / 1_048_576,
            vendor_id: description.vendor_id,
            device_id: description.device_id,
            enumeration_api: "DXGI 1.1 EnumAdapters1/GetDesc1".to_string(),
        });
    }

    adapters
}

unsafe fn enumerate_factory0(factory: *mut c_void, attempts: &mut Vec<String>) -> Vec<AdapterMemory> {
    // IDXGIFactory::EnumAdapters is slot 7.
    let enumerate: EnumAdaptersFn = vtable_method(factory, 7);
    let mut adapters = Vec::new();

    for index in 0..32u32 {
        let mut adapter_pointer = ptr::null_mut();
        let hr = enumerate(factory, index, &mut adapter_pointer);
        if hr == DXGI_ERROR_NOT_FOUND {
            if index == 0 {
                attempts.push(format!(
                    "IDXGIFactory::EnumAdapters(0) returned DXGI_ERROR_NOT_FOUND (HRESULT 0x{:08X})",
                    hr as u32
                ));
            }
            break;
        }
        if hr < 0 {
            attempts.push(hresult_text(&format!("IDXGIFactory::EnumAdapters({index})"), hr));
            break;
        }
        let Some(adapter) = ComPtr::new(adapter_pointer) else {
            attempts.push(format!(
                "IDXGIFactory::EnumAdapters({index}) returned S_OK with a null adapter pointer"
            ));
            break;
        };

        // IDXGIAdapter::GetDesc is slot 8.
        let get_desc: GetDescFn = vtable_method(adapter.0, 8);
        let mut description: DxgiAdapterDesc = mem::zeroed();
        let desc_hr = get_desc(adapter.0, &mut description);
        if desc_hr < 0 {
            attempts.push(hresult_text(&format!("IDXGIAdapter::GetDesc({index})"), desc_hr));
            break;
        }

        adapters.push(AdapterMemory {
            name: adapter_name(&description.description),
            dedicated_video_memory_mb: (description.dedicated_video_memory as u64) / 1_048_576,
            vendor_id: description.vendor_id,
            device_id: description.device_id,
            enumeration_api: "DXGI 1.0 EnumAdapters/GetDesc fallback".to_string(),
        });
    }

    adapters
}

/// Enumerate all visible hardware adapters through the Windows DXGI ABI.
/// DXGI's SIZE_T value is retained at pointer width and converted to MB only
/// after it has been read; WMI's capped 32-bit AdapterRAM is not involved.
pub fn enumerate() -> Result<Vec<AdapterMemory>, String> {
    let module = DxgiModule::load()?;
    let mut attempts = Vec::new();

    let create_factory1_pointer = unsafe { module.procedure(b"CreateDXGIFactory1\0") };
    match create_factory1_pointer {
        Ok(pointer) => {
            let create_factory1: CreateFactoryFn = unsafe { mem::transmute_copy(&pointer) };
            let mut factory_pointer = ptr::null_mut();
            let hr = unsafe { create_factory1(&IDXGI_FACTORY1_IID, &mut factory_pointer) };
            if hr >= 0 {
                if let Some(factory) = ComPtr::new(factory_pointer) {
                    let adapters = unsafe { enumerate_factory1(factory.0, &mut attempts) };
                    if !adapters.is_empty() {
                        return Ok(adapters);
                    }
                } else {
                    attempts.push("CreateDXGIFactory1 returned S_OK with a null factory pointer".to_string());
                }
            } else {
                attempts.push(hresult_text("CreateDXGIFactory1", hr));
            }
        }
        Err(error) => attempts.push(error),
    }

    let create_factory0_pointer = unsafe { module.procedure(b"CreateDXGIFactory\0") };
    match create_factory0_pointer {
        Ok(pointer) => {
            let create_factory0: CreateFactoryFn = unsafe { mem::transmute_copy(&pointer) };
            let mut factory_pointer = ptr::null_mut();
            let hr = unsafe { create_factory0(&IDXGI_FACTORY_IID, &mut factory_pointer) };
            if hr >= 0 {
                if let Some(factory) = ComPtr::new(factory_pointer) {
                    let adapters = unsafe { enumerate_factory0(factory.0, &mut attempts) };
                    if !adapters.is_empty() {
                        return Ok(adapters);
                    }
                } else {
                    attempts.push("CreateDXGIFactory returned S_OK with a null factory pointer".to_string());
                }
            } else {
                attempts.push(hresult_text("CreateDXGIFactory", hr));
            }
        }
        Err(error) => attempts.push(error),
    }

    Err(format!(
        "Native DXGI enumeration returned no adapters. Attempts: {}",
        attempts.join(" | ")
    ))
}

#[cfg(test)]
mod tests {
    use super::{adapter_name, hresult_text, DXGI_ERROR_NOT_FOUND};

    #[test]
    fn adapter_name_decodes_utf16_and_stops_at_nul() {
        let mut description = [0u16; 128];
        let encoded: Vec<u16> = "Radeon RX 580 Series".encode_utf16().collect();
        description[..encoded.len()].copy_from_slice(&encoded);
        assert_eq!(adapter_name(&description), "Radeon RX 580 Series");
    }

    #[test]
    fn dxgi_not_found_hresult_is_reported_as_the_expected_status() {
        assert_eq!(DXGI_ERROR_NOT_FOUND as u32, 0x887A0002);
        assert!(hresult_text("EnumAdapters", -1).contains("0xFFFFFFFF"));
    }
}
