from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_worker_release_check_uses_stable_native_engine_identity():
    verifier = (ROOT / "tools" / "verify_release_worker.py").read_text(encoding="utf-8")
    runtime = (ROOT / "python" / "training_runtime.py").read_text(encoding="utf-8")
    assert '"id": "asko-native-lora-v1"' in runtime
    assert '"name": "ASKOZERO Built-in Training Engine"' in runtime
    assert 'engine.get("id") != "asko-native-lora-v1"' in verifier
    assert 'engine.get("kind") != "native"' in verifier
    assert 'engine.get("trainerAvailable") is not True' in verifier
    assert 'engine.get("name") != "ASKOZERO Native Trainer"' not in verifier


def test_release_verifier_still_requires_physical_trainer_and_backend_files():
    verifier = (ROOT / "tools" / "verify_release_worker.py").read_text(encoding="utf-8")
    assert 'directory / "_internal" / "python" / "native_lora_trainer.py"' in verifier
    assert 'directory / "_internal" / "python" / "compute_backends.py"' in verifier
    assert "trainer is None" in verifier
    assert "backend_registry is None" in verifier
