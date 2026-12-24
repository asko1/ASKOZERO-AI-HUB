# Backend error contract

## Contract

Tauri command errors remain serialized strings so existing command signatures and callers remain compatible. New or migrated commands return a string with this prefix:

`ASKOZERO_ERROR:` followed by a JSON envelope:

```json
{"namespace":"askozero.command-error","version":1,"code":"not_found"}
```

The envelope contains no native OS error detail, user path, endpoint, API response body, or credential. This is intentional: raw operating-system and remote-service details may contain private information or secrets.

## Error codes

The frontend `src/backend_errors.ts` catalog currently supports 16 stable codes: `invalid_input`, `not_found`, `unsupported`, `permission_denied`, `read_failed`, `write_failed`, `corrupt_data`, `network_unavailable`, `timeout`, `already_running`, `resource_exhausted`, `scan_limit_exceeded`, `rate_limited`, `dependency_missing`, `process_failed`, and `unknown`. Each code has an explicit message in all 15 application locales. Local model scans that exceed the global entry, directory, model-file, depth or 45-second budget map to `scan_limit_exceeded`; unavailable roots map to `not_found`, and unreadable directory enumeration maps to `read_failed`. HTTP 429 and quota failures map to the dedicated `rate_limited` category, distinct from memory/resource exhaustion. Legacy plain-text errors are temporarily classified by conservative patterns; unclassified messages resolve to a generic localized error without echoing their raw content.

## Migration rules

1. Keep Tauri command return shapes unchanged (`Result<T, String>` remains valid).
2. Prefer `command_error(AppErrorCode::...)` for new user-facing failure paths.
3. Do not put filesystem paths, credentials, request bodies, remote response text, or raw exception messages in the envelope.
4. Add a matching localized code if a new error category is required, and update the TypeScript executable contract tests.
5. Keep detailed diagnostic records separate and pass them through the diagnostics redaction layer before persistence.

## Current coverage and limitations

Build 38 also applies bounded file reads to application configuration (32 MiB), chat history (128 MiB), video workflow JSON (16 MiB), image previews (64 MiB), Whisper transcripts (4 MiB), and Piper WAV output (48 MiB). Oversized inputs map to resource exhaustion or an explicit safe diagnostic; source files are not deleted or rewritten.

The shared frontend invocation boundary localizes errors for calls originating in `App.tsx`. New Rust error envelopes are introduced for duplicate request IDs, invalid chat-history payloads, corrupt chat history, unsupported media preview types, restricted media paths, and missing profiles. Other backend failures continue through the temporary legacy classifier. This is a migration step, not a claim that every Rust/Python user-facing string has been converted.

## Worker and native task event namespaces (v1)

Python worker error/frame-error events, plus error-level `log` events, use
`errorNamespace=askozero.worker-error`, `errorVersion=1`, and a stable
`errorCode`. Ordinary information and warning logs do not receive an error code. Native process stderr mirrored into
Tauri task events uses `errorNamespace=askozero.journal-error` with the same
version and code vocabulary. The frontend accepts only these exact namespaces
and version 1 before showing a localized headline. The original sanitized
message remains available in the process journal for diagnosis; ordinary log
and progress events are not rewritten as errors.

Runtime failures are categorized as `resource_exhausted`, `dependency_missing`,
`network_unavailable`, `timeout`, or `process_failed` where their signal is
recognized. The explicit generation smoke-test command now returns a safe
versioned error envelope rather than raw endpoint detail. The local Model Intelligence assessment also carries the Python worker's validated `errorCode` through the Rust/Tauri command boundary and returns the same versioned envelope; if an older worker omits the code, Rust classifies the sanitized message and falls back to `unknown`. Ambiguous model directories and incomplete shard sets are categorized as `invalid_input`. Unknown or future codes fall back
to the localized generic error rather than displaying untrusted raw text.

## Worker progress and task status messages (v1)

Python-worker stages and task-completion summaries now use a separate versioned
message namespace: `messageNamespace=askozero.worker-message`,
`messageVersion=1`, and a whitelisted `messageKey`. Numeric placeholders are
passed as `messageValueA` / `messageValueB` and bounded to 1,000,000. The Rust
task bridge validates the namespace, version, key, and bounds before copying
metadata into the process journal. Unknown keys or versions are treated as
legacy diagnostics and are not interpreted as localized message identifiers.

`JournalEntry.messageKey` and its numeric values are optional serde fields, so
existing journals remain deserializable without migration or rewriting. At read
time, unknown keys and out-of-range values are discarded; original sanitized
message text remains available for diagnostics. The frontend maps the key using
`src/worker_messages.ts` in all 15 locales. Arbitrary engine stdout/stderr and
third-party ComfyUI/training log text remain diagnostic content and are not
misrepresented as translated prose.
