from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_runtime_coordinator_gates_only_local_gpu_inference_and_media_worker_lifetime():
    state = (ROOT / "src-tauri" / "src" / "state.rs").read_text(encoding="utf-8")
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert "pub gpu_runtime_gate: Arc<Mutex<()>>" in state
    assert "pub fn profile_uses_local_gpu" in tasks
    assert "profile.compute_device.trim().eq_ignore_ascii_case(\"cpu\")" in tasks
    assert "profile.gpu_layers == 0" in tasks
    assert "state.gpu_runtime_gate.clone().lock_owned().await" in tasks
    assert "start_worker_task_with_gpu_guard" in tasks
    assert "let _gpu_guard = gpu_guard;" in tasks
    # The llama-specific ownership/auto-start policy lives in its dedicated helper;
    # the shared coordinator composes llama and managed audio process handoff.
    suspend = tasks[tasks.index("async fn suspend_managed_llama_servers_for_media"):tasks.index("/// Stops one ACE-Step child owned by ASKOZERO")]
    assert "profile.server_auto_start" in suspend
    assert "profile.provider_id.eq_ignore_ascii_case(\"llama_cpp\")" in suspend
    assert "state.managed_llama_servers.lock().await.remove(&profile.id)" in suspend
    assert "Keep managed_llama_profile_ids intact" in suspend
    coordinator = tasks[tasks.index("pub async fn suspend_managed_gpu_servers_for_media"):tasks.index("fn directory_has_entries")]
    assert "suspend_managed_llama_servers_for_media" in coordinator
    assert "suspend_managed_audio_server_for_gpu_task" in coordinator
    assert "state.gpu_runtime_gate.clone().lock_owned()" in lib
    assert "Remote chat and CPU-only local profiles remain fully concurrent" in lib


def test_runtime_coordinator_covers_chat_summarization_synthesis_and_generation_checks():
    source = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    for function in ("summarize_chat", "chat_stream", "deep_synthesis", "verify_model_generation"):
        start = source.index(f"async fn {function}(")
        tail = source[start:start + 9000]
        assert "profile_uses_local_gpu" in tail or "gpu_runtime_gate" in tail, function


def test_theme_labels_are_clear_in_russian_and_other_languages_remain_localized():
    copy = (ROOT / "src" / "theme_localization.ts").read_text(encoding="utf-8")
    assert "darkEmerald: 'Темная тема'" in copy
    assert "lightBlue: 'Светлая тема'" in copy
    assert "darkEmerald: 'Dark theme'" in copy
    assert "lightBlue: 'Light theme'" in copy


def test_light_theme_parity_overrides_are_scoped_and_cover_core_controls():
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    block = styles[styles.index("/* Build 115 R21 — Light theme parity pass."):]
    assert '.app-shell[data-theme="light-blue"] {' in block
    assert '.app-shell[data-theme="dark-emerald"]' not in block
    for selector in (
        ".panel", ".settings-panel", ".studio-controls", ".studio-results",
        ".training-step-panel", ".voice-tool-card", ".model-catalog-item",
        ".journal-table", ".primary-button", ".secondary-button",
        "input:not([type=\"checkbox\"])", ".theme-choice.selected",
    ):
        assert f'.app-shell[data-theme="light-blue"] {selector}' in block, selector
    assert "#203b55" in block
    assert "#ffffff" in block
