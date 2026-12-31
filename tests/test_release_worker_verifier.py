from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "verify_release_worker.py"
SPEC = importlib.util.spec_from_file_location("verify_release_worker", SCRIPT)
assert SPEC and SPEC.loader
verifier = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verifier)


class ReleaseWorkerVerifierTests(unittest.TestCase):
    def _layout(self, root: Path) -> tuple[Path, Path, Path]:
        worker_dir = root / "az_worker"
        worker_dir.mkdir(parents=True)
        worker = worker_dir / "az_worker.exe"
        worker.write_bytes(b"test-worker-placeholder")
        trainer = worker_dir / "_internal" / "python" / "native_lora_trainer.py"
        trainer.parent.mkdir(parents=True)
        trainer.write_text("# packaged trainer placeholder\n", encoding="utf-8")
        registry = trainer.with_name("compute_backends.py")
        registry.write_text("# packaged compute backend registry placeholder\n", encoding="utf-8")
        python = root / "python.exe"
        python.write_bytes(b"test-python-placeholder")
        return worker, trainer, python

    @staticmethod
    def _payload(trainer_available: bool = True) -> str:
        return json.dumps({
            "protocolNamespace": "askozero.worker",
            "protocolVersion": 1,
            "requestId": "request-test",
            "workerId": "worker-test",
            "timestampMs": 123,
            "type": "capabilities",
            "qlora": False,
            "resume": True,
            "flags": [],
            "methodChoices": ["LoRA"],
            "optimizerChoices": ["AdamW"],
            "engine": {
                "id": "asko-native-lora-v1",
                "kind": "native",
                "name": "ASKOZERO Built-in Training Engine",
                "trainerAvailable": trainer_available,
            },
        })

    def test_verifier_accepts_a_frozen_worker_with_native_trainer_payload(self):
        with tempfile.TemporaryDirectory() as temp:
            worker, trainer, python = self._layout(Path(temp))
            def complete_with_correlation(*args, **kwargs):
                request_id = kwargs["env"]["ASKOZERO_REQUEST_ID"]
                payload = json.loads(self._payload())
                payload["requestId"] = request_id
                return subprocess.CompletedProcess(args=args[0], returncode=0, stdout=json.dumps(payload), stderr="")
            with patch.object(verifier.subprocess, "run", side_effect=complete_with_correlation) as run:
                verifier.verify(worker, python)
            self.assertEqual(run.call_args.args[0][:2], [str(worker.resolve()), "inspect-pipeline"])
            self.assertTrue(run.call_args.kwargs["env"]["ASKOZERO_REQUEST_ID"])
            self.assertTrue(trainer.is_file())


    def test_verifier_uses_stable_native_engine_id_not_display_name(self):
        with tempfile.TemporaryDirectory() as temp:
            worker, _, python = self._layout(Path(temp))

            def current_registry_payload(*args, **kwargs):
                payload = json.loads(self._payload())
                payload["requestId"] = kwargs["env"]["ASKOZERO_REQUEST_ID"]
                # This is the exact current TrainingEngineRegistry display name.
                payload["engine"]["name"] = "ASKOZERO Built-in Training Engine"
                payload["engine"]["id"] = "asko-native-lora-v1"
                return subprocess.CompletedProcess(args=args[0], returncode=0, stdout=json.dumps(payload), stderr="")

            with patch.object(verifier.subprocess, "run", side_effect=current_registry_payload):
                verifier.verify(worker, python)

    def test_verifier_rejects_unknown_native_engine_id(self):
        with tempfile.TemporaryDirectory() as temp:
            worker, _, python = self._layout(Path(temp))

            def unknown_engine(*args, **kwargs):
                payload = json.loads(self._payload())
                payload["requestId"] = kwargs["env"]["ASKOZERO_REQUEST_ID"]
                payload["engine"]["id"] = "some-other-engine"
                return subprocess.CompletedProcess(args=args[0], returncode=0, stdout=json.dumps(payload), stderr="")

            with patch.object(verifier.subprocess, "run", side_effect=unknown_engine):
                with self.assertRaisesRegex(RuntimeError, "expected id=asko-native-lora-v1"):
                    verifier.verify(worker, python)

    def test_verifier_rejects_missing_compute_backend_registry(self):
        with tempfile.TemporaryDirectory() as temp:
            worker, trainer, python = self._layout(Path(temp))
            trainer.with_name("compute_backends.py").unlink()
            with self.assertRaisesRegex(RuntimeError, "compute backend registry is missing"):
                verifier.verify(worker, python)

    def test_verifier_rejects_protocol_mismatch(self):
        with tempfile.TemporaryDirectory() as temp:
            worker, _, python = self._layout(Path(temp))
            def mismatched_protocol(*args, **kwargs):
                payload = json.loads(self._payload())
                payload["requestId"] = kwargs["env"]["ASKOZERO_REQUEST_ID"]
                payload["protocolVersion"] = 2
                return subprocess.CompletedProcess(args=args[0], returncode=0, stdout=json.dumps(payload), stderr="")
            with patch.object(verifier.subprocess, "run", side_effect=mismatched_protocol):
                with self.assertRaisesRegex(RuntimeError, "protocol v1"):
                    verifier.verify(worker, python)

    def test_verifier_rejects_missing_bundled_native_trainer(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            worker_dir = root / "az_worker"
            worker_dir.mkdir()
            worker = worker_dir / "az_worker.exe"
            worker.write_bytes(b"worker")
            python = root / "python.exe"
            python.write_bytes(b"python")
            with self.assertRaisesRegex(RuntimeError, "entrypoint is missing"):
                verifier.verify(worker, python)

    def test_verifier_rejects_worker_that_cannot_resolve_native_trainer(self):
        with tempfile.TemporaryDirectory() as temp:
            worker, _, python = self._layout(Path(temp))
            def unavailable_trainer(*args, **kwargs):
                payload = json.loads(self._payload(False))
                payload["requestId"] = kwargs["env"]["ASKOZERO_REQUEST_ID"]
                return subprocess.CompletedProcess(args=args[0], returncode=0, stdout=json.dumps(payload), stderr="")
            with patch.object(verifier.subprocess, "run", side_effect=unavailable_trainer):
                with self.assertRaisesRegex(RuntimeError, "cannot resolve"):
                    verifier.verify(worker, python)

    def test_verifier_rejects_nonzero_worker_exit_and_preserves_diagnostics(self):
        with tempfile.TemporaryDirectory() as temp:
            worker, _, python = self._layout(Path(temp))
            completed = subprocess.CompletedProcess(
                args=[str(worker)], returncode=2, stdout="", stderr="frozen worker error"
            )
            with patch.object(verifier.subprocess, "run", return_value=completed):
                with self.assertRaisesRegex(RuntimeError, "frozen worker error"):
                    verifier.verify(worker, python)


if __name__ == "__main__":
    unittest.main()
