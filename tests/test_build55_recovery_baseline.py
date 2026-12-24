from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_main_entry_uses_the_original_direct_react_bootstrap():
    source = (ROOT / "src" / "main.tsx").read_text(encoding="utf-8")
    assert 'import App from "./App";' in source
    assert "ReactDOM.createRoot" in source
    assert "React.lazy" not in source
    assert "get_startup_mode" not in source
    assert "record_startup_stage" not in source


def test_chat_store_initializer_has_no_native_startup_ipc():
    source = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "const [chatStore] = useState(loadChatStore);" in source
    assert "traceStartupStage" not in source
    assert "record_startup_stage" not in source


def test_rust_startup_does_not_register_late_startup_mode_commands():
    source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert "get_startup_mode" not in source
    assert "record_startup_stage" not in source
    assert "struct StartupOptions" not in source


def test_diagnostic_batch_is_ascii_and_opens_the_journal_viewer():
    source = (ROOT / "START_ASKOZERO_WITH_DIAGNOSTICS.bat").read_bytes()
    assert source.startswith(b"@echo off"), "diagnostic BAT must be a plain ASCII batch file, not UTF-16"
    assert b"\x00" not in source, "diagnostic BAT contains NUL bytes; replace any stale UTF-16 copy"
    assert all(byte < 128 for byte in source)
    text = source.decode("ascii")
    assert 'START_ASKOZERO_WITH_DIAGNOSTICS.ps1' in text
    assert 'powershell.exe' in text
    script = (ROOT / "START_ASKOZERO_WITH_DIAGNOSTICS.ps1").read_text(encoding="utf-8")
    assert "processes.jsonl" in script
    assert "ASKOZERO.exe" in script
    assert "Start-Sleep -Milliseconds 450" in script
    assert "Get-Counter" not in script


def test_release_builder_includes_diagnostic_launcher_in_portable_and_root_outputs():
    source = (ROOT / "tools" / "build_release.ps1").read_text(encoding="utf-8")
    assert "START_ASKOZERO_WITH_DIAGNOSTICS.bat" in source
    assert "START_ASKOZERO_WITH_DIAGNOSTICS.ps1" in source
    assert "$stagedDiagnosticLauncher = Join-Path $releaseStagingRoot 'START_ASKOZERO_WITH_DIAGNOSTICS.bat'" in source
    assert "Publish-ReleaseFile -Source $stagedDiagnosticLauncher -Destination (Join-Path $Root 'START_ASKOZERO_WITH_DIAGNOSTICS.bat')" in source
    assert "'START_ASKOZERO_WITH_DIAGNOSTICS.bat')" in source


def test_diagnostic_launcher_is_registered_as_a_tauri_resource():
    import json
    config = json.loads((ROOT / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))
    assert config["bundle"]["resources"].get("../START_ASKOZERO_WITH_DIAGNOSTICS.bat") == "START_ASKOZERO_WITH_DIAGNOSTICS.bat"
    assert config["bundle"]["resources"].get("../START_ASKOZERO_WITH_DIAGNOSTICS.ps1") == "START_ASKOZERO_WITH_DIAGNOSTICS.ps1"
