from pathlib import Path
import subprocess
import shutil

ROOT = Path(__file__).resolve().parents[1]


def test_backend_error_contract_is_executable_and_covers_all_locales():
    node = shutil.which("node") or shutil.which("node.exe")
    if not node:
        raise AssertionError("Node.js is required to exercise the frontend error catalog")
    result = subprocess.run(
        [node, str(ROOT / "tools" / "test_backend_errors.cjs")],
        cwd=ROOT, capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "15 locales, 17 codes" in result.stdout


def test_tauri_commands_use_versioned_error_envelopes_for_migrated_failures():
    rust_error = (ROOT / "src-tauri" / "src" / "error.rs").read_text(encoding="utf-8")
    rust_lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    frontend = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert '"askozero.command-error"' in rust_error
    assert 'format!("ASKOZERO_ERROR:{payload}")' in rust_error
    assert "command_error(AppErrorCode::InvalidInput)" in rust_lib
    assert "command_error(AppErrorCode::CorruptData)" in rust_lib
    assert "command_error(AppErrorCode::Unsupported)" in rust_lib
    assert "command_error(AppErrorCode::PermissionDenied)" in rust_lib
    assert "command_error(AppErrorCode::NotFound)" in rust_lib
    assert "invoke as tauriInvoke" in frontend
    assert "getBackendErrorMessage(error, configRef.current.language)" in frontend
    bridge = (ROOT / "src" / "bridge.ts").read_text(encoding="utf-8")
    assert "getBackendErrorMessageWithDetail(error, language)" in bridge
    assert "loadAppState(language = \"en\")" in bridge


def test_error_catalog_is_part_of_strict_typescript_catalog_validation():
    script = (ROOT / "tools" / "typecheck_localization.cjs").read_text(encoding="utf-8")
    assert "backend_errors.ts" in script
    docs = (ROOT / "docs" / "BACKEND_ERRORS.md").read_text(encoding="utf-8")
    assert "ASKOZERO_ERROR" in docs


def test_runtime_generation_failures_use_safe_localized_command_envelopes():
    source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    start = source.index("async fn verify_model_generation(")
    end = source.index("#[tauri::command]", start)
    body = source[start:end]
    assert "command_error(AppErrorCode::NotFound)" in body
    assert "command_error_with_detail(AppErrorCode::InvalidInput" in body
    assert "map_err(|error| error::command_error_with_detail(AppErrorCode::classify_message(&error), &error))?" in body
    assert "protect_native_command(async" in body
    assert "Err(error)" in body


def test_worker_progress_message_contract_is_localized_and_versioned():
    node = shutil.which("node") or shutil.which("node.exe")
    assert node, "Node.js is required to exercise the worker localization catalog"
    result = subprocess.run([node, str(ROOT / "tools" / "test_worker_messages.cjs")], cwd=ROOT, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "15 locales, 41 worker keys" in result.stdout
    rust = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    config = (ROOT / "src-tauri" / "src" / "config.rs").read_text(encoding="utf-8")
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert '"askozero.worker-message"' in rust
    assert "message_value_a" in config and "message_value_b" in config
    assert "getWorkerMessage(event" in app
    assert "getWorkerJournalMessage(entry" in app
    assert "getWorkerUiCopy(config.language)" in app
    assert "messageKey: Some(if canceled" in rust or '"taskCancelled"' in rust


def test_worker_journal_message_fields_are_optional_backward_compatible_and_sanitized():
    config = (ROOT / "src-tauri" / "src" / "config.rs").read_text(encoding="utf-8")
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    assert 'pub message_key: Option<String>' in config
    assert 'pub message_value_a: Option<u64>' in config
    assert 'pub message_value_b: Option<u64>' in config
    assert config.count('#[serde(default, skip_serializing_if = "Option::is_none")]') >= 4
    assert 'fn supported_worker_message_key' in tasks
    assert 'fn sanitize_loaded_journal_entry' in tasks
    assert 'journal_records_without_worker_message_fields_remain_compatible' in tasks
    assert 'loaded_journal_rejects_unknown_worker_message_keys_and_bounds_values' in tasks


def test_worker_cleanup_gpu_and_migration_warnings_use_localized_codes():
    worker = (ROOT / "python" / "az_worker.py").read_text(encoding="utf-8")
    rust_tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    rust_lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    assert 'messageKey="diagnosticFileCleanupFailed"' in worker
    assert '"diagnosticFileCleanupFailed"' in rust_tasks
    for code in ("windows_counters", "nvidia_smi", "rocm_smi", "unavailable"):
        assert f'"gpuMessageCode": "{code}"' in worker
    assert "ui.runtimeGpuMemoryDiagnostics" in app
    assert "warning_details" in rust_lib and "MigrationWarning" in rust_lib
    assert "warningDetails" in app and "migrationFileAlreadyExists" in app


def test_missing_resource_legacy_wording_is_classified_as_not_found_in_all_runtime_layers():
    node = shutil.which("node") or shutil.which("node.exe")
    assert node, "Node.js is required to exercise the backend error catalog"
    result = subprocess.run(
        [node, str(ROOT / "tools" / "test_backend_errors.cjs")],
        cwd=ROOT, capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    typescript = (ROOT / "src" / "backend_errors.ts").read_text(encoding="utf-8")
    rust = (ROOT / "src-tauri" / "src" / "error.rs").read_text(encoding="utf-8")
    worker = (ROOT / "python" / "az_worker.py").read_text(encoding="utf-8")
    phrase = "не удалось найти"
    assert phrase in typescript.lower()
    assert phrase in rust.lower()
    assert phrase in worker.lower()
