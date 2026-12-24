from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_all_direct_rust_to_python_worker_calls_propagate_request_correlation() -> None:
    lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    chat = (ROOT / "src-tauri" / "src" / "chat.rs").read_text(encoding="utf-8")
    assert '"ASKOZERO_REQUEST_ID"' in lib
    assert '"ASKOZERO_REQUEST_ID"' in chat
    assert "worker_protocol::is_v1_envelope(&value, Some(&request_id))" in lib
    assert "crate::worker_protocol::is_v1_envelope(&value, Some(&request_id))" in chat
    assert "worker_protocol::is_v1_envelope(&value, Some(&request_id))" in lib.split("async fn inspect_training_pipeline", 1)[1]


def test_worker_orchestrator_requires_ready_handshake_and_distinguishes_protocol_failure_from_cancel() -> None:
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    body = tasks.split("pub async fn start_worker_task", 1)[1].split("/// Build optional llama.cpp flags", 1)[0]
    assert "let mut handshake_ready = false" in body
    assert "status == WorkerLifecycleStatus::Ready" in body
    assert "!handshake_ready" in body
    assert "protocol_failed = true" in body
    assert "canceled = true" in body  # reserved for the explicit cancellation channel
    assert "Worker exited without completing the protocol v1 ready handshake." in body


def test_sqlite_chat_migration_is_one_time_transactional_and_retains_legacy_files() -> None:
    lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    store = (ROOT / "src-tauri" / "src" / "chat_store.rs").read_text(encoding="utf-8")
    loader = lib.split("async fn load_chat_history", 1)[1].split("#[tauri::command]", 1)[0]
    saver = lib.split("async fn save_chat_history", 1)[1].split("#[tauri::command]", 1)[0]
    assert 'join("history.sqlite3")' in loader and 'join("history.sqlite3")' in saver
    assert 'join("history.json")' in loader and 'join("history.json")' in saver
    assert 'with_extension("json.bak")' in loader and 'with_extension("json.bak")' in saver
    assert "legacy_import_completed" in loader and "mark_legacy_import_completed" in loader
    assert "legacy_import_completed" in saver and "mark_legacy_import_completed" in saver
    assert "TransactionBehavior::Immediate" in store
    assert "ON DELETE CASCADE" in store
    assert "payload_json" in store
    assert "std::fs::remove_file" not in loader + saver


def test_worker_protocol_source_of_truth_matches_build_gates_and_documentation() -> None:
    contract = json.loads((ROOT / "contracts" / "worker_protocol.v1.json").read_text(encoding="utf-8"))
    assert contract["namespace"] == "askozero.worker"
    assert contract["version"] == 1
    error_codes = contract["errorCodes"]
    assert len(error_codes) == len(set(error_codes))
    assert "unsafe_path" in error_codes
    assert set(contract["workerStatuses"]) == {"starting", "ready", "busy", "error", "stopped"}
    for script in (ROOT / "tools" / "build_test.ps1", ROOT / "tools" / "build_release.ps1"):
        assert "tools\\audit_worker_protocol.py" in script.read_text(encoding="utf-8-sig")
    release = (ROOT / "tools" / "build_release.ps1").read_text(encoding="utf-8-sig")
    assert "tools\\verify_release_worker.py" in release
    assert (ROOT / "docs" / "WORKER_PROTOCOL_V1.md").is_file()
    assert (ROOT / "docs" / "CHAT_DATABASE.md").is_file()


def test_inference_oom_unloads_only_managed_local_llama_server_and_blocks_auto_restart() -> None:
    lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    state = (ROOT / "src-tauri" / "src" / "state.rs").read_text(encoding="utf-8")
    chat_command = lib.split("async fn chat_stream", 1)[1].split("#[tauri::command]", 1)[0]
    unload = tasks.split("pub async fn unload_managed_profile_server_after_oom", 1)[1].split("pub struct ManagedServerStatus", 1)[0]
    ensure = tasks.split("pub async fn ensure_profile_server", 1)[1].split("pub async fn unload_managed_profile_server_after_oom", 1)[0]
    assert "AppErrorCode::ResourceExhausted" in chat_command
    assert "unload_managed_profile_server_after_oom" in chat_command
    assert "start_training" not in chat_command
    assert "managed_llama_profile_ids" in state
    assert "oom_suspended_profiles" in state
    assert "managed_llama_profile_ids" in unload
    assert "managed_llama_servers" in unload and "child.kill().await" in unload
    assert "is_loopback_host(host)" in unload
    assert "oom_suspended_profiles" in ensure
    assert "should_block_auto_restart_after_oom" in ensure
    assert ensure.index("should_block_auto_restart_after_oom") < ensure.index("let existing_probe")
    assert "нажмите «Запустить сервер»" in ensure
    assert "let newly_suspended" in unload
    assert "stoppedAfterOom" in tasks
    assert "managedServerOomUnloaded" in tasks
    status = tasks.split("pub async fn managed_profile_server_status", 1)[1].split("pub async fn start_managed_profile_server", 1)[0]
    assert '"stoppedAfterOom"' in status
    assert 'if suspended_after_oom { "stoppedAfterOom" }' in status
    errors = (ROOT / "src-tauri" / "src" / "error.rs").read_text(encoding="utf-8")
    for marker in ("cuda_error_out_of_memory", "cublas_status_alloc_failed", "failed to allocate", "not enough memory"):
        assert marker in errors
    ui = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
    locale = (ROOT / "src" / "ui_localization.ts").read_text(encoding="utf-8")
    assert '"stoppedAfterOom"' in ui
    assert "ui.serverStoppedAfterOom" in ui
    assert "serverStoppedAfterOom:" in locale
