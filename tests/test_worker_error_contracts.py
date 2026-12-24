from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_worker_error_contract_has_versioned_codes_and_retains_legacy_message():
    source = (ROOT / "python" / "az_worker.py").read_text(encoding="utf-8")
    assert '"askozero.worker-error"' in source
    assert 'record["errorVersion"] = 1' in source
    assert 'record["errorCode"] = code' in source
    assert 'record.get("message", "")' in source
    assert 'if "asko protector" in value:' in source
    assert 'return "unsafe_path"' in source


def test_rust_stderr_events_use_localizable_journal_error_contract():
    source = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    assert '"askozero.journal-error"' in source
    assert '"errorVersion": if is_error { Some(1u8) } else { None }' in source
    assert '"errorCode": error_code' in source


def test_frontend_accepts_only_supported_versioned_error_namespaces():
    source = (ROOT / "src" / "backend_errors.ts").read_text(encoding="utf-8")
    assert 'value.errorNamespace === "askozero.worker-error"' in source
    assert 'value.errorNamespace === "askozero.journal-error"' in source
    assert "value.errorVersion !== 1" in source
