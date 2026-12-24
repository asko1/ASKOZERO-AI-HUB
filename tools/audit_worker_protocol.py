#!/usr/bin/env python3
"""Fail the build when the Rust/TypeScript/Python Worker IPC contract drifts."""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "contracts" / "worker_protocol.v1.json"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def extract_python_contract(path: Path) -> tuple[str, int, set[str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: dict[str, ast.AST] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in {
                    "WORKER_PROTOCOL_NAMESPACE", "WORKER_PROTOCOL_VERSION", "WORKER_ERROR_CODES"
                }:
                    found[target.id] = node.value
    namespace = ast.literal_eval(found["WORKER_PROTOCOL_NAMESPACE"])
    version = ast.literal_eval(found["WORKER_PROTOCOL_VERSION"])
    codes_node = found["WORKER_ERROR_CODES"]
    if isinstance(codes_node, ast.Call) and codes_node.args:
        codes_value = ast.literal_eval(codes_node.args[0])
    else:
        codes_value = ast.literal_eval(codes_node)
    return namespace, version, set(codes_value)


def extract_rust_error_codes(path: Path) -> set[str]:
    source = path.read_text(encoding="utf-8")
    block = re.search(r"pub\(crate\)\s+fn\s+as_str\s*\(.*?\)\s*->\s*&'static\s+str\s*\{(.*?)\n\s*\}", source, re.S)
    require(block is not None, "Could not locate AppErrorCode::as_str mapping in Rust.")
    return set(re.findall(r"Self::\w+\s*=>\s*\"([a-z_]+)\"", block.group(1)))


def extract_ts_codes(path: Path) -> set[str]:
    source = path.read_text(encoding="utf-8")
    block = re.search(r"export\s+type\s+BackendErrorCode\s*=\s*(.*?);", source, re.S)
    require(block is not None, "Could not locate TypeScript BackendErrorCode union.")
    return set(re.findall(r'"([a-z_]+)"', block.group(1)))


def extract_statuses(path: Path, pattern: str) -> set[str]:
    source = path.read_text(encoding="utf-8")
    block = re.search(pattern, source, re.S)
    require(block is not None, f"Could not locate lifecycle status declaration in {path.name}.")
    return set(re.findall(r'"(starting|ready|busy|error|stopped)"', block.group(1)))


def main() -> int:
    try:
        contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
        namespace = contract["namespace"]
        version = int(contract["version"])
        codes = set(contract["errorCodes"])
        statuses = set(contract["workerStatuses"])

        py_namespace, py_version, py_codes = extract_python_contract(ROOT / "python" / "az_worker.py")
        require((py_namespace, py_version) == (namespace, version), "Python Worker protocol namespace/version differs from JSON contract.")
        require(py_codes == codes, f"Python Worker error codes differ from JSON contract: missing={sorted(codes-py_codes)}, extra={sorted(py_codes-codes)}")

        rust_protocol = (ROOT / "src-tauri" / "src" / "worker_protocol.rs").read_text(encoding="utf-8")
        require(f'WORKER_PROTOCOL_NAMESPACE: &str = "{namespace}"' in rust_protocol, "Rust Worker protocol namespace differs from JSON contract.")
        require(re.search(rf"WORKER_PROTOCOL_VERSION:\s*u64\s*=\s*{version}\s*;", rust_protocol) is not None, "Rust Worker protocol version differs from JSON contract.")
        rust_statuses = extract_statuses(ROOT / "src-tauri" / "src" / "worker_protocol.rs", r"pub\s+fn\s+parse\s*\(.*?\)\s*->\s*Option<Self>\s*\{(.*?)\n\s*\}")
        require(rust_statuses == statuses, f"Rust lifecycle statuses differ from JSON contract: {sorted(rust_statuses)}")

        ts_protocol = (ROOT / "src" / "worker_protocol.ts").read_text(encoding="utf-8")
        require(f'WORKER_PROTOCOL_NAMESPACE = "{namespace}"' in ts_protocol, "TypeScript Worker protocol namespace differs from JSON contract.")
        require(re.search(rf"WORKER_PROTOCOL_VERSION\s*=\s*{version}\s+as\s+const", ts_protocol) is not None, "TypeScript Worker protocol version differs from JSON contract.")
        ts_statuses = extract_statuses(ROOT / "src" / "worker_protocol.ts", r"const\s+LIFECYCLE_STATUSES\s*=\s*new\s+Set<.*?>\s*\(\s*\[(.*?)\]\s*\)")
        require(ts_statuses == statuses, f"TypeScript lifecycle statuses differ from JSON contract: {sorted(ts_statuses)}")

        rust_codes = extract_rust_error_codes(ROOT / "src-tauri" / "src" / "error.rs")
        ts_codes = extract_ts_codes(ROOT / "src" / "backend_errors.ts")
        require(rust_codes == codes, f"Rust error codes differ from JSON contract: missing={sorted(codes-rust_codes)}, extra={sorted(rust_codes-codes)}")
        require(ts_codes == codes, f"TypeScript error codes differ from JSON contract: missing={sorted(codes-ts_codes)}, extra={sorted(ts_codes-codes)}")

        # All direct Rust -> Python worker entry points must carry a request ID
        # and validate the matching response envelope. Task workers are routed
        # through the Rust lifecycle orchestrator, which owns the same rule.
        rust_lib = (ROOT / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
        rust_chat = (ROOT / "src-tauri" / "src" / "chat.rs").read_text(encoding="utf-8")
        rust_tasks = (ROOT / "src-tauri" / "src" / "tasks.rs").read_text(encoding="utf-8")
        require(rust_lib.count('.env("ASKOZERO_REQUEST_ID", &request_id)') >= 2, "Direct Worker commands in Rust lib.rs do not consistently propagate request IDs.")
        require('worker_protocol::is_v1_envelope(&value, Some(&request_id))' in rust_lib, "Rust lib.rs does not validate request-correlated Worker responses.")
        require('.env("ASKOZERO_REQUEST_ID", &request_id)' in rust_chat, "Document extraction does not propagate a Worker request ID.")
        require('crate::worker_protocol::is_v1_envelope(&value, Some(&request_id))' in rust_chat, "Document extraction does not validate its Worker response envelope.")
        require('.env("ASKOZERO_REQUEST_ID", &task_id)' in rust_tasks, "Task orchestrator does not pass its task ID as Worker request correlation.")
        require("handshake_ready" in rust_tasks and "Worker exited without completing the protocol v1 ready handshake." in rust_tasks, "Task orchestrator does not require the Worker ready handshake.")

        print(f"Worker IPC contract synchronized: {namespace} v{version}; {len(codes)} error codes; {len(statuses)} lifecycle states; all direct Worker entry points correlated.")
        return 0
    except (OSError, KeyError, TypeError, ValueError, SyntaxError) as error:
        print(f"Worker IPC contract audit failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
