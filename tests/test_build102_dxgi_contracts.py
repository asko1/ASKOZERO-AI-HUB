from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_dxgi_enumeration_uses_native_rust_com_and_legacy_fallback():
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    dxgi = (ROOT / "src-tauri" / "src" / "native_dxgi.rs").read_text(encoding="utf-8")
    assert "mod native_dxgi;" in rust
    assert "spawn_blocking(native_dxgi::enumerate)" in rust
    assert "CreateDXGIFactory1" in dxgi
    assert "CreateDXGIFactory\\0" in dxgi
    assert "LoadLibraryExW" in dxgi and "LOAD_LIBRARY_SEARCH_SYSTEM32" in dxgi
    assert "vtable_method(factory, 12)" in dxgi
    assert "vtable_method(factory, 7)" in dxgi
    assert "DXGI 1.0 EnumAdapters/GetDesc fallback" in dxgi
    assert "DXGI 1.1 EnumAdapters1/GetDesc1" in dxgi
    assert "Add-Type -TypeDefinition" not in rust


def test_dxgi_zero_adapter_diagnostic_reports_hresult_and_both_attempts():
    dxgi = (ROOT / "src-tauri" / "src" / "native_dxgi.rs").read_text(encoding="utf-8")
    assert "DXGI_ERROR_NOT_FOUND" in dxgi
    assert "HRESULT 0x{:08X}" in dxgi
    assert "Native DXGI enumeration returned no adapters. Attempts:" in dxgi


def test_about_and_backend_help_show_current_build_and_dynamic_selection_state():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    catalog = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
    build_info = (ROOT / "src" / "build_info.ts").read_text(encoding="utf-8")
    assert 'APP_DEVELOPMENT_BUILD' in app and 'APP_VERSION' in app and 'from "./build_info";' in app
    assert "{APP_DEVELOPMENT_BUILD}" in app
    import re
    assert re.search(r'^export const APP_DEVELOPMENT_BUILD = "\d+(?: R\d+)?";$', build_info, re.MULTILINE)
    assert "ui.developmentBuildLabel" in app
    assert "ui.mediaComputeBackendAutoStatus" in app
    assert "ui.mediaComputeBackendExplicitStatus" in app
    for key in ("mediaComputeBackendAutoStatus", "mediaComputeBackendExplicitStatus", "developmentBuildLabel"):
        assert f"  {key}: [" in catalog
