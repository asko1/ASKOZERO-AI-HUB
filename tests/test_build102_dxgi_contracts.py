from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_dxgi_enumeration_uses_flattened_interfaces_and_legacy_fallback():
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert "IDXGIFactory1Flat" in rust
    assert "IDXGIFactoryFlat" in rust
    assert "CreateDXGIFactory1" in rust
    assert "CreateDXGIFactory(ref iid, out factory)" in rust
    assert "IDXGIFactory1::EnumAdapters1(" in rust
    assert "IDXGIFactory::EnumAdapters(" in rust
    assert "HrDescription(hr)" in rust
    assert "if (hr < 0 || adapter == null) break" not in rust

def test_dxgi_zero_adapter_diagnostic_reports_both_attempts_and_hresult():
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert "DXGI_ERROR_NOT_FOUND" in rust
    assert "0x" in rust
    assert "Attempts: " in rust
    assert "No DXGI adapters were returned by either enumeration API" in rust

def test_about_and_backend_help_show_current_build_and_dynamic_selection_state():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    catalog = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
    build_info = (ROOT / "src" / "build_info.ts").read_text(encoding="utf-8")
    assert 'import { APP_DEVELOPMENT_BUILD } from "./build_info";' in app
    assert "{APP_DEVELOPMENT_BUILD}" in app
    import re
    assert re.search(r'^export const APP_DEVELOPMENT_BUILD = "\d+";$', build_info, re.MULTILINE)
    assert "ui.developmentBuildLabel" in app
    assert "ui.mediaComputeBackendAutoStatus" in app
    assert "ui.mediaComputeBackendExplicitStatus" in app
    for key in ("mediaComputeBackendAutoStatus", "mediaComputeBackendExplicitStatus", "developmentBuildLabel"):
        assert f"  {key}: [" in catalog
