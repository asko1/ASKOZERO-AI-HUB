from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import az_worker  # noqa: E402


def test_worker_emit_uses_the_versioned_envelope(capsys: pytest.CaptureFixture[str]) -> None:
    az_worker.emit("log", level="info", message="protocol probe")
    lines = [line for line in capsys.readouterr().out.splitlines() if line.strip()]
    assert len(lines) == 1
    message = json.loads(lines[0])
    assert message["protocolNamespace"] == "askozero.worker"
    assert message["protocolVersion"] == 1
    assert message["requestId"]
    assert message["workerId"]
    assert isinstance(message["timestampMs"], int)
    assert message["type"] == "log"


def test_worker_error_always_uses_a_declared_error_code(capsys: pytest.CaptureFixture[str]) -> None:
    az_worker.emit("error", message="probe error", errorCode="forged_code")
    message = json.loads(capsys.readouterr().out.strip())
    assert message["errorNamespace"] == "askozero.worker-error"
    assert message["errorVersion"] == 1
    assert message["errorCode"] in az_worker.WORKER_ERROR_CODES


def test_json_contract_and_python_constants_match() -> None:
    contract = json.loads((ROOT / "contracts" / "worker_protocol.v1.json").read_text(encoding="utf-8"))
    assert contract["namespace"] == az_worker.WORKER_PROTOCOL_NAMESPACE
    assert contract["version"] == az_worker.WORKER_PROTOCOL_VERSION
    assert set(contract["errorCodes"]) == set(az_worker.WORKER_ERROR_CODES)
