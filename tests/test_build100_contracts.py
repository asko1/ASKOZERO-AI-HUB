from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_dxgi_inventory_uses_native_rust_64_bit_dedicated_video_memory_and_never_promotes_wmi_cap():
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    dxgi = (ROOT / "src-tauri" / "src" / "native_dxgi.rs").read_text(encoding="utf-8")
    resources = (ROOT / "src" / "media_resources.ts").read_text(encoding="utf-8")
    types = (ROOT / "src" / "types.ts").read_text(encoding="utf-8")
    assert "mod native_dxgi;" in rust
    assert "spawn_blocking(native_dxgi::enumerate)" in rust
    assert "ASKOZERO_DXGI_ADAPTERS" in rust
    assert "CreateDXGIFactory1" in dxgi and "CreateDXGIFactory\\0" in dxgi
    assert "LoadLibraryExW" in dxgi and "LOAD_LIBRARY_SEARCH_SYSTEM32" in dxgi
    assert "DXGI 1.1 EnumAdapters1/GetDesc1" in dxgi
    assert "DXGI 1.0 EnumAdapters/GetDesc fallback" in dxgi
    assert "dedicated_video_memory: usize" in dxgi
    assert "dedicated_video_memory_mb" in dxgi
    assert "VEN_([0-9A-F]{4})" in rust and "DEV_([0-9A-F]{4})" in rust
    assert "'PCI vendor/device'" in rust
    assert "dedicatedVideoMemoryMb = $dedicatedMb" in rust
    assert "Add-Type -TypeDefinition" not in rust
    assert "PowerShell process bitness" not in rust
    assert "Native DXGI + Windows CIM / Win32_* inventory" in rust
    assert "legacyWmi < 4090" in resources
    assert "dedicatedVideoMemoryMb?: number | null" in types


def test_main_and_detached_live_workspace_use_shared_activity_journal():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    detached = (ROOT / "src" / "LiveWorkspaceWindow.tsx").read_text(encoding="utf-8")
    for token in ("az-live-workspace-activity-state-v1", "az:live-workspace-activity-state", "live-workspace-journal-entry"):
        assert token in app
    for token in ("az-live-workspace-activity-state-v1", "az:live-workspace-activity-state", "live-workspace-popout-journal"):
        assert token in detached
    for task_type in ("image_generation", "video_generation", "network", "voice", "audio_generation"):
        assert f'"{task_type}"' in app
        assert f'"{task_type}"' in detached


def test_generated_image_and_video_results_open_an_in_app_viewer():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    assert 'setMediaViewer({ kind: "image"' in app
    assert 'setMediaViewer({ kind: "video"' in app
    assert 'event.key === "Escape"' in app
    assert "media-viewer-backdrop" in app
    assert ".media-viewer-dialog" in styles


def test_dxgi_enumeration_uses_native_hresult_aware_com_calls_without_codedom():
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    dxgi = (ROOT / "src-tauri" / "src" / "native_dxgi.rs").read_text(encoding="utf-8")
    assert "CreateDXGIFactory1" in dxgi
    assert "CreateDXGIFactory\\0" in dxgi
    assert "vtable_method(factory, 12)" in dxgi
    assert "vtable_method(factory, 7)" in dxgi
    assert "vtable_method(adapter.0, 10)" in dxgi
    assert "vtable_method(adapter.0, 8)" in dxgi
    assert "DXGI_ERROR_NOT_FOUND" in dxgi
    assert "HRESULT 0x{:08X}" in dxgi
    assert "native_dxgi::enumerate" in rust
    assert "spawn_blocking(native_dxgi::enumerate)" in rust
    assert "Add-Type -TypeDefinition" not in rust
    assert "ASKOZERO_DXGI_FAILURE" in rust

