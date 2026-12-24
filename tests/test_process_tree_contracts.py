from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_worker_process_tree_uses_a_kill_on_close_job_object():
    process_tree = (ROOT / "src-tauri" / "src" / "process_tree.rs").read_text(encoding="utf-8")
    assert "CreateJobObjectW" in process_tree
    assert "SetInformationJobObject" in process_tree
    assert "JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE" in process_tree
    assert "AssignProcessToJobObject" in process_tree
    assert "TerminateJobObject" in process_tree
    assert "QueryInformationJobObject" in process_tree
    assert "wait_until_empty" in process_tree
    assert "CloseHandle(self.handle" in process_tree


def test_worker_task_keeps_job_until_cancellation_and_finalization():
    tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
    state = (ROOT / "src-tauri" / "src" / "state.rs").read_text(encoding="utf-8")
    assert "ProcessTreeGuard::attach(worker_pid)" in tasks
    assert "ASKOZERO_WORKER_START_GATE" in tasks
    assert "ASKOZERO_START" in tasks
    assert "No unmanaged sd-cli process was started." in tasks
    assert "job.terminate()" in tasks
    assert "wait_until_empty(std::time::Duration::from_secs(8))" in tasks
    assert "terminate_worker_tree_fallback" in tasks
    assert "process_tree: Option<Arc<crate::process_tree::ProcessTreeGuard>>" in state
