from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_dxgi_inventory_uses_64_bit_dedicated_video_memory_and_never_promotes_wmi_cap():
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    resources = (ROOT / "src" / "media_resources.ts").read_text(encoding="utf-8")
    types = (ROOT / "src" / "types.ts").read_text(encoding="utf-8")
    assert "IDXGIAdapter1" in rust
    assert "GetDesc1" in rust
    assert "DedicatedVideoMemoryMb" in rust
    assert "CreateDXGIFactory1" in rust
    assert "CreateDXGIFactory(ref iid, out factory)" in rust
    assert "IDXGIFactory1Flat" in rust and "IDXGIFactoryFlat" in rust
    assert "EnumAdapters1(" in rust and "EnumAdapters(" in rust
    assert "HRESULTs are preserved for precise diagnostics" in rust
    assert "DXGI_ERROR_NOT_FOUND" in rust
    assert "No DXGI adapters were returned by either enumeration API" in rust
    assert "EnumerationApi = \"DXGI 1.0 EnumAdapters/GetDesc fallback\"" in rust
    assert "dedicatedVideoMemoryMb = $dedicatedMb" in rust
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


def test_dxgi_enumeration_does_not_hide_unexpected_hresult():
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert "if (hr < 0 || adapter == null) break" not in rust
    assert "EnumAdapters1(\" + index.ToString" in rust
    assert "EnumAdapters(\" + index.ToString" in rust
    assert "HrDescription(hr)" in rust
    assert "IDXGIFactory1::EnumAdapters1(0) returned DXGI_ERROR_NOT_FOUND" in rust
    assert "IDXGIFactory::EnumAdapters(0) returned DXGI_ERROR_NOT_FOUND" in rust
