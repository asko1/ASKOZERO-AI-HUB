from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def test_generated_image_viewer_loads_original_file_and_uses_body_portal():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert 'import { createPortal } from "react-dom"' in app
    assert 'await invoke<string>("read_image_preview", { path: item.path })' in app
    assert "item.preview ?? await invoke" not in app
    assert "createPortal(" in app and "document.body" in app
    assert 'className="media-viewer-image"' in app


def test_media_viewer_uses_full_viewport_and_preserves_aspect_ratio():
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    assert ".media-viewer-backdrop { position: fixed; z-index: 9999; inset: 0;" in css
    assert "width: min(98vw, 1800px); height: min(97vh, 1200px);" in css
    assert ".media-viewer-image, .media-viewer-video" in css
    assert "width: 100%; height: 100%;" in css
    assert "object-fit: contain; object-position: center;" in css


def test_windows_taskbar_uses_embedded_exe_icon_for_all_shell_surfaces():
    shell = (ROOT / "src-tauri" / "src" / "windows_shell.rs").read_text(encoding="utf-8")
    hook = (ROOT / "src-tauri" / "nsis" / "installer-hooks.nsh").read_text(encoding="utf-8-sig")
    assert "LoadImageW(module, resource_name, IMAGE_ICON" in shell
    assert "TAURI_WINDOWS_APP_ICON_RESOURCE_ID: usize = 32_512" in shell
    assert 'TAURI_WINDOWS_APP_ICON_RESOURCE_ID: i32 = 32_512' in shell
    assert 'format!("{executable_path},-{TAURI_WINDOWS_APP_ICON_RESOURCE_ID}")' in shell
    assert "set_shell_window_identity(root_hwnd, &icon_cache.executable_path)" in shell
    assert 'CreateShortcut "$2" "$INSTDIR\\${MAINBINARYNAME}.exe" "" "$INSTDIR\\${MAINBINARYNAME}.exe" 0' in hook


def test_release_metadata_is_synchronized():
    manifest = (ROOT / "release_manifest.json").read_text(encoding="utf-8")
    build_info = (ROOT / "src" / "build_info.ts").read_text(encoding="utf-8")
    current_build = re.search(r'APP_DEVELOPMENT_BUILD = "([^"]+)"', build_info).group(1)
    assert f'"development_build": "{current_build}"' in manifest
