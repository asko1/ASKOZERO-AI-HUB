"""Build 115 R24 regression contracts for compatible TypeScript device reports."""
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_legacy_and_generic_training_device_reports_share_one_optional_shape():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")

    assert "type TrainingEnvironmentDevice = {" in app
    assert "totalMemoryMb?: number;" in app
    assert "backendId?: string;" in app
    assert "deviceApi?: string;" in app
    assert app.count("cudaDevices?: TrainingEnvironmentDevice[];") == 2
    assert app.count("acceleratorDevices?: TrainingEnvironmentDevice[];") == 2


def test_legacy_backend_fallback_remains_in_training_device_selection():
    app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")

    assert "const availableDevices = engine.environment?.acceleratorDevices ?? engine.environment?.cudaDevices ?? [];" in app
    assert "device.backendId ?? engine.environment?.torchBackend" in app
    assert "device.backendId ?? trainingTorchBackend" in app
