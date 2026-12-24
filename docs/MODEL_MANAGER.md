# Local Model Inventory

The Model Hub includes a read-only local model inventory. It scans only roots
already present in `modelScanPaths`; when none are configured, it asks the user
to select a folder for that scan. The one-time selection is not persisted
implicitly.

The scanner validates no more than 64 roots and 32 KiB per root path before
walking. It is further bounded to 2,000 visited directories, depth 4, and
1,000 recognized model files per request. Duplicate-root identity follows the
filesystem's case rules (case-insensitive on Windows, case-sensitive elsewhere). It canonicalizes paths to deduplicate
overlapping roots, rejects a symlink root before canonicalization, and skips
symlink entries while walking. It reads names, extensions, file sizes, and
modification times only. It does not open model weights, move, rename, delete,
write, or modify discovered files.

Selecting **Use path in active profile** changes only the in-memory profile
draft. The user must explicitly use the existing profile Save action to persist
the path. Discovery does not imply engine compatibility, model loading, or a
successful generation. Those remain separate runtime checks.

## Real generation check

Each model profile can run an explicit generation smoke test. The command starts
an ASKOZERO-managed local llama-server only under the existing managed-server
rules, validates the selected endpoint, and sends a short non-streaming prompt
with a 16-token output limit and a 35-second timeout. The response is bounded
to 128 KiB and is never added to chat history, displayed, or persisted. Only
verification status, selected model identity, response character count, and
elapsed time are returned. A successful model-list probe alone never marks
generation as verified. The UI result is tied to a fingerprint of the current
profile configuration and disappears from view when that configuration no
longer matches.


## Discovery-to-profile safety

AI discovery is evidence collection, not compatibility approval. The Model Hub
may stage an **unsaved** language-model profile draft only when a recognized
`llama-server`, `ollama` executable, or non-image GGUF candidate is found.
Image-model markers (including Flux, Stable Diffusion, SDXL, PixArt, Kolors,
AuraFlow, and related image/video families) are excluded from LLM draft
selection. Safetensors, checkpoint, and generic binary weights are never
assigned to an OpenAI-compatible profile merely because their extension was
recognized. Media engines and model weights remain visible as discovery
results and must be configured in their own settings after compatibility has
been checked.

A Flux GGUF and `sd-cli.exe` may be a valid image-generation pairing for a
compatible build of stable-diffusion.cpp, but discovery must not silently make
that selection or treat it as an LLM connection. The user must explicitly
choose image engine/model settings. Existing persisted values are preserved on
upgrade because ASKOZERO cannot reliably distinguish a value selected
intentionally from one written by an older discovery flow.
