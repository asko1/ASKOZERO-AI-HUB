# ASKOZERO Worker IPC contract v1

The machine-readable source of truth is `contracts/worker_protocol.v1.json`.
The transport is UTF-8 newline-delimited JSON (NDJSON): one JSON object per
line. Worker stdout is reserved for protocol records; diagnostic text belongs
on stderr.

## Required envelope

Every protocol record must contain:

- `protocolNamespace`: `askozero.worker`
- `protocolVersion`: `1`
- `requestId`: the request correlation ID assigned by Rust and passed through
  `ASKOZERO_REQUEST_ID`
- `workerId`: stable for the lifetime of one Worker process
- `timestampMs`: non-negative Unix timestamp in milliseconds
- `type`: message type such as `worker_status`, `log`, `progress`,
  `capabilities`, `result` or `error`

Unknown optional payload fields are ignored. Unknown protocol versions and
mismatched request IDs are rejected for lifecycle state and trusted error
metadata. Legacy records without a protocol envelope may be retained as
untrusted diagnostics only; they cannot make a process `ready` or supply a
stable Worker error code.

## Lifecycle

The allowed states are `starting`, `ready`, `busy`, `error` and `stopped`.
Rust emits the application event `az:worker-status` with
`eventNamespace=askozero.worker-lifecycle`, `eventVersion=1`, `taskId`,
`taskType`, `requestId`, `status`, `pid`, and optional `workerId`, `errorCode`
and sanitized `diagnostic`.

A protocol mismatch, request-correlation mismatch or output-pipe failure is a
failed Worker task, not a user cancellation. User cancellation is reported
separately by the existing task completion event.

## Errors

Worker failures use `errorNamespace=askozero.worker-error` and
`errorVersion=1`. `errorCode` must be one of the values in the JSON contract.
The original technical message is kept separately from the localized UI
headline, sanitized and bounded before it crosses into the UI.

## Build gate

Both `BUILD_TEST.bat` and `BUILD_RELEASE.bat` run
`tools/audit_worker_protocol.py`. The Release build additionally runs
`tools/verify_release_worker.py` against the actual PyInstaller onedir output
before Tauri packaging. The latter must pass on Windows; a Python source test
is not a substitute for the frozen executable smoke test.
