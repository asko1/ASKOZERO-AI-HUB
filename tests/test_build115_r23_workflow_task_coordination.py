from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_local_workflow_video_and_audio_use_shared_gpu_coordinator_remote_bypasses_it():
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    helper_start = tasks.index("async fn start_local_gpu_workflow_task(")
    helper_end = tasks.index("async fn start_worker_task_with_gpu_guard(", helper_start)
    helper = tasks[helper_start:helper_end]
    assert "state.gpu_runtime_gate.clone().lock_owned().await" in helper
    assert "suspend_managed_gpu_servers_for_media" in helper
    assert "start_worker_task_with_gpu_guard" in helper

    video_start = tasks.index("pub async fn start_video_generation(")
    audio_start = tasks.index("pub async fn start_audio_generation(", video_start)
    stop_start = tasks.index("#[cfg(windows)]", audio_start)
    video = tasks[video_start:audio_start]
    audio = tasks[audio_start:stop_start]
    assert "if local_host" in video
    assert '"video_generation"' in video and "start_local_gpu_workflow_task" in video
    assert "start_worker_task(app, state, \"video_generation\"" in video
    assert "if local" in audio
    assert '"audio_generation"' in audio and "start_local_gpu_workflow_task" in audio
    assert "start_worker_task(app, state, \"audio_generation\"" in audio


def test_video_server_hardware_is_not_mistaken_for_local_device_inventory():
    runtime = (ROOT / "python" / "runtime_intelligence.py").read_text(encoding="utf-8")
    assert 'if bool(requirements.get("serverManaged"))' in runtime
    assert '"route": "server-managed"' in runtime
    assert "server owns its model and device placement" in runtime
