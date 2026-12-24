from __future__ import annotations

import io
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import image_runtime
from image_runtime import LocalImageEngine


class _FakeProcess:
    def __init__(self, *, on_create=None):
        self.pid = 42424
        self.returncode = None
        self.stdout = io.StringIO("")
        self.terminated = False
        if on_create:
            on_create()

    def poll(self):
        return self.returncode

    def terminate(self):
        self.terminated = True
        self.returncode = -15

    def kill(self):
        self.terminated = True
        self.returncode = -9

    def wait(self, timeout=None):
        if self.returncode is None:
            raise subprocess.TimeoutExpired("fake-sd-cli", timeout)
        return self.returncode


def test_cancel_before_sdcli_spawn_never_creates_process(monkeypatch, tmp_path: Path):
    engine = LocalImageEngine(tmp_path)
    engine._cancelled = True

    def unexpected_spawn(*_args, **_kwargs):
        raise AssertionError("sd-cli must not start after cancellation")

    monkeypatch.setattr(image_runtime.subprocess, "Popen", unexpected_spawn)
    result = engine._run_streaming_proc(["sd-cli.exe"], tmp_path)
    assert result == (-1, "", "cancelled")


def test_cancel_racing_with_process_creation_terminates_new_sdcli(monkeypatch, tmp_path: Path):
    engine = LocalImageEngine(tmp_path)
    created = []
    taskkill_calls = []

    def spawn(*_args, **_kwargs):
        # This fake represents only the native image engine process. Do not let
        # subprocess.run() use the same Popen patch for its taskkill helper:
        # Python 3.11's subprocess.run() expects Popen's context-manager API.
        proc = _FakeProcess(on_create=lambda: setattr(engine, "_cancelled", True))
        created.append(proc)
        return proc

    def taskkill(args, **kwargs):
        taskkill_calls.append((args, kwargs))
        # Simulate taskkill /T /F successfully terminating sd-cli and children.
        created[0].terminated = True
        created[0].returncode = -9
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(image_runtime.subprocess, "Popen", spawn)
    monkeypatch.setattr(image_runtime.sys, "platform", "win32")
    monkeypatch.setattr(image_runtime.subprocess, "run", taskkill)

    result = engine._run_streaming_proc(["sd-cli.exe"], tmp_path)

    assert len(created) == 1
    assert len(taskkill_calls) == 1
    assert taskkill_calls[0][0][-2:] == ["/T", "/F"]
    assert "/PID" in taskkill_calls[0][0]
    assert created[0].terminated is True
    assert result[0] == -9
    assert result[2] == "cancelled"


def test_windows_termination_uses_taskkill_tree_switches(monkeypatch):
    proc = _FakeProcess()
    calls = []

    def run(args, **kwargs):
        calls.append((args, kwargs))
        proc.returncode = 1
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(image_runtime.sys, "platform", "win32")
    monkeypatch.setattr(image_runtime.subprocess, "run", run)
    assert LocalImageEngine._terminate_process_tree(proc) is None
    assert len(calls) == 1
    assert calls[0][0][-2:] == ["/T", "/F"]
    assert "/PID" in calls[0][0]
