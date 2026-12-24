# Python worker message localization contract

## Version 1

Stable user-facing worker stages use the following JSON fields:

- `messageNamespace`: `askozero.worker-message`
- `messageVersion`: `1`
- `messageKey`: one of the source-controlled identifiers in `src/worker_messages.ts`
- `messageValueA` / `messageValueB`: optional non-negative integer placeholders, maximum `1,000,000`

The Python `emit()` function only attaches the namespace to allow-listed keys. The Native Trainer launch stage uses `trainingNativeEngineLaunching`; its text is localized by the UI and is not hard-coded in Python.
The native journal also uses the same allow-list for `managedServerOomUnloaded`,
which is emitted when inference OOM recovery stops an ASKOZERO-managed local
llama-server. The message tells the user to reduce context/GPU layers before
explicitly starting that server again.
The Rust task bridge repeats the allow-list/version/range validation before it
persists the identifier. The UI repeats the namespace/version/key check before
localizing a live event. Persisted journal records retain optional metadata and
are validated again when read.

## Backward compatibility and privacy

Older worker events without this contract remain readable and retain their
sanitized diagnostic text. Historical journal entries without the new optional
fields are deserialized unchanged; no user journal is rewritten or migrated.
Unknown identifiers and future versions are not interpreted. The raw diagnostic
message is not used as a translation key.

Arbitrary stdout/stderr from third-party model engines, ComfyUI nodes, and
training scripts remains technical log content. ASKOZERO only localizes its own
known stages and task-state summaries; it does not claim to translate arbitrary
third-party output.
