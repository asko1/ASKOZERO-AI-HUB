from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]


def test_document_color_scheme_tracks_application_theme_for_native_webview_popups():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    assert "document.documentElement.style.colorScheme = colorScheme" in app
    assert 'document.documentElement.dataset.theme = theme' in app
    assert 'html[data-theme="light-blue"]' in css and 'color-scheme: light !important' in css
    assert '.app-shell[data-theme="light-blue"] select option' in css
    assert 'option:checked' in css


def test_training_presentation_is_provider_neutral_without_changing_internal_method_ids():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    loc = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
    assert 'ui.trainingAdapterMethodLabel' in app
    assert 'ui.trainingQuantizedAdapterMethodLabel' in app
    assert '"method":"LoRA"' in app or 'method:"LoRA"' in app
    assert '"method":"QLoRA"' in app or 'method:"QLoRA"' in app
    for key in ("trainingNativeEngineNote", "trainingLoraCompatibility", "trainingLoraDescription", "trainingQloraDescription", "trainingQloraUnsupported", "trainingCompatibilityNote", "loraToolsTitle", "loraToolsDescription", "loraMergeFormatNote"):
        line = next(line for line in loc.splitlines() if line.strip().startswith(key + ":"))
        assert "Hugging Face" not in line and "Qwen2" not in line and "LoRA" not in line and "QLoRA" not in line


def test_runtime_cache_paths_are_provider_neutral_and_do_not_create_named_vendor_folder():
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert 'cache.join("model-repositories")' in rust
    assert '("HF_HOME", model_repositories.clone())' in rust
    assert 'let legacy_model_repositories = cache.join("huggingface")' in rust
    assert 'legacy_model_repositories.is_dir()' in rust
    assert 'create_dir_all(legacy_model_repositories)' not in rust


def test_windows_executable_icon_is_explicitly_embedded_and_used_for_taskbar():
    build = (ROOT / "src-tauri" / "build.rs").read_text(encoding="utf-8")
    tauri = json.loads((ROOT / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))
    assert 'WindowsAttributes::new()' in build
    assert '.window_icon_path("icons/icon.ico")' in build
    assert "icons/icon.ico" in tauri["bundle"]["icon"]
    assert (ROOT / "src-tauri" / "icons" / "icon.ico").is_file()


def test_chat_composer_has_visible_light_blue_controls_and_branding():
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert '.app-shell[data-theme="light-blue"] .composer-box:focus-within' in css
    assert '.app-shell[data-theme="light-blue"] .tool-button' in css
    assert '.app-shell[data-theme="light-blue"] .brand-mark' in css
    assert 'className="chat-heading"' in app
