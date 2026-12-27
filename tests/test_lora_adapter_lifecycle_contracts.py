from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_lora_tools_are_bundled_for_debug_and_release():
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    config = (ROOT / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8")
    verifier = (ROOT / "tools" / "verify_installed_setup.ps1").read_text(encoding="utf-8-sig")
    assert 'join("lora_adapter_tools.py")' in rust
    assert '"export_lora_adapter"' not in rust  # handler names are registered as identifiers below
    assert "export_lora_adapter, merge_lora_adapter" in rust
    assert '"../python/lora_adapter_tools.py": "python/lora_adapter_tools.py"' in config
    assert "python\\lora_adapter_tools.py" in verifier


def test_lora_commands_use_training_interpreter_and_offline_mode():
    rust = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert "config.training.training_python.trim()" in rust
    assert '.env("HF_HUB_OFFLINE", "1")' in rust
    assert '.env("TRANSFORMERS_OFFLINE", "1")' in rust
    assert "Duration::from_secs(6 * 60 * 60)" in rust


def test_training_ui_exposes_export_and_merge_without_claiming_gguf_output():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    locale = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
    assert 'invoke<{ outputPath?: string }>(command' in app
    assert '"export_lora_adapter"' in app or '"merge_lora_adapter"' in app
    assert "loraExportButton" in app and "loraMergeButton" in app
    assert "not a GGUF file" in locale
    assert "Не является GGUF" in locale or "а не GGUF" in locale


def test_lora_resource_is_not_bundled_as_a_separate_model_or_executable():
    config = (ROOT / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8")
    assert '"../python/lora_adapter_tools.py": "python/lora_adapter_tools.py"' in config
    assert "lora_adapter_tools.exe" not in config
