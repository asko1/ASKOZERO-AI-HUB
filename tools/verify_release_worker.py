#!/usr/bin/env python3
"""Smoke-test the frozen ASKOZERO Worker before it is embedded in a Release build.

This test intentionally does not require the ML packages to be installed in the
build virtual environment. It verifies the executable protocol and, critically,
that the Native Trainer Python entrypoint is present in PyInstaller's onedir data.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import uuid
from pathlib import Path


def _trainer_candidates(worker: Path) -> list[Path]:
    directory = worker.parent
    return [
        directory / "_internal" / "python" / "native_lora_trainer.py",
        directory / "python" / "native_lora_trainer.py",
        directory / "_internal" / "native_lora_trainer.py",
    ]


def _compute_backend_candidates(worker: Path) -> list[Path]:
    directory = worker.parent
    return [
        directory / "_internal" / "python" / "compute_backends.py",
        directory / "python" / "compute_backends.py",
        directory / "_internal" / "compute_backends.py",
    ]


def _last_capabilities(stdout: str) -> dict | None:
    for line in reversed(stdout.splitlines()):
        try:
            value = json.loads(line)
        except (TypeError, ValueError):
            continue
        if isinstance(value, dict) and value.get("type") == "capabilities":
            return value
    return None


def verify(worker: Path, training_python: Path) -> None:
    worker = worker.expanduser().resolve()
    training_python = training_python.expanduser().resolve()
    if not worker.is_file():
        raise RuntimeError(f"Frozen Worker executable is missing: {worker}")
    if not training_python.is_file():
        raise RuntimeError(f"Build Python interpreter is missing: {training_python}")

    trainer = next((path for path in _trainer_candidates(worker) if path.is_file()), None)
    if trainer is None:
        expected = " | ".join(str(path) for path in _trainer_candidates(worker))
        raise RuntimeError(f"Bundled Native Trainer entrypoint is missing. Checked: {expected}")
    backend_registry = next((path for path in _compute_backend_candidates(worker) if path.is_file()), None)
    if backend_registry is None:
        expected = " | ".join(str(path) for path in _compute_backend_candidates(worker))
        raise RuntimeError(f"Vendor-neutral compute backend registry is missing from the frozen Worker. Checked: {expected}")

    request_id = uuid.uuid4().hex
    command = [str(worker), "inspect-pipeline", "--training-python", str(training_python)]
    environment = dict(__import__("os").environ)
    environment["ASKOZERO_REQUEST_ID"] = request_id
    try:
        completed = subprocess.run(
            command,
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Frozen Worker compatibility smoke test timed out after 60 seconds.") from exc
    except OSError as exc:
        raise RuntimeError(f"Could not start frozen Worker: {exc}") from exc

    payload = _last_capabilities(completed.stdout or "")
    if completed.returncode != 0:
        diagnostic = ((completed.stderr or "") + "\n" + (completed.stdout or "")).strip()
        raise RuntimeError(
            f"Frozen Worker exited with code {completed.returncode}.\n{diagnostic[-12000:]}"
        )
    if payload is None:
        diagnostic = ((completed.stderr or "") + "\n" + (completed.stdout or "")).strip()
        raise RuntimeError(f"Frozen Worker did not return a capabilities record.\n{diagnostic[-12000:]}")

    if payload.get("protocolNamespace") != "askozero.worker" or payload.get("protocolVersion") != 1:
        raise RuntimeError("Frozen Worker did not return the supported askozero.worker protocol v1 envelope.")
    if payload.get("requestId") != request_id or not isinstance(payload.get("workerId"), str) or not payload.get("workerId"):
        raise RuntimeError("Frozen Worker did not preserve the request ID or worker identity in its response.")
    if not isinstance(payload.get("timestampMs"), int) or payload.get("timestampMs", -1) < 0:
        raise RuntimeError("Frozen Worker returned an invalid protocol timestamp.")

    engine = payload.get("engine")
    if not isinstance(engine, dict):
        raise RuntimeError("Frozen Worker returned capabilities without an engine object.")

    # The display name is intentionally user-facing and has changed to
    # "ASKOZERO Built-in Training Engine". It is not a stable release contract.
    # Validate the immutable engine ID plus its native kind and resolved entrypoint.
    if engine.get("kind") != "native" or engine.get("id") != "asko-native-lora-v1":
        raise RuntimeError(
            "Frozen Worker did not resolve the built-in native training engine "
            f"(expected id=asko-native-lora-v1, kind=native; got "
            f"id={engine.get('id')!r}, kind={engine.get('kind')!r})."
        )
    if engine.get("trainerAvailable") is not True:
        raise RuntimeError("Frozen Worker cannot resolve the bundled Native Trainer entrypoint.")
    if payload.get("methodChoices") != ["LoRA"]:
        raise RuntimeError("Frozen Worker returned an unexpected Native Trainer method contract.")
    if payload.get("optimizerChoices") != ["AdamW"]:
        raise RuntimeError("Frozen Worker returned an unexpected Native Trainer optimizer contract.")

    print("Release Worker smoke test: PASS")
    print(f"Worker: {worker}")
    print(f"Native Trainer entrypoint: {trainer.resolve()}")
    print(f"Compute backend registry: {backend_registry.resolve()}")
    print("Protocol: askozero.worker v1 · inspect-pipeline -> capabilities")
    print(f"Engine: {engine.get('name') or 'ASKOZERO Built-in Training Engine'} ({engine.get('id')})")
    print("Methods: LoRA | Optimizer: AdamW")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", required=True, type=Path)
    parser.add_argument("--training-python", required=True, type=Path)
    args = parser.parse_args()
    try:
        verify(args.worker, args.training_python)
    except Exception as exc:
        print(f"Release Worker smoke test: FAIL\n{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
