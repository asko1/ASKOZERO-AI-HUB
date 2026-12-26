# Security Policy

ASKOZERO is a local AI workspace that can also connect to user-configured local or remote services. Treat model files, prompts, endpoint credentials, workflow inputs, and diagnostic logs as potentially sensitive.

## Reporting a vulnerability

Please do not publish an exploitable vulnerability in a public issue or pull request.

If GitHub private vulnerability reporting is enabled for this repository, use the repository's **Security → Report a vulnerability** option. If private reporting is unavailable, contact the repository owner privately through GitHub before sharing technical details publicly.

Include the affected version/build, operating system, prerequisites, reproducible steps, impact, and any relevant sanitized logs. Do not attach live credentials, private model URLs, personal paths, or unredacted user data.

## Data handling guidance

- Do not publish API keys, tokens, passwords, cookies, session identifiers, private keys, certificates, or private endpoint URLs.
- Do not commit model weights, datasets, LoRA adapters, checkpoints, chat histories, generated media, user workspaces, or personal diagnostic logs.
- Use environment variables for endpoint secrets where the relevant adapter supports that configuration. Store the secret value in the user's environment; do not put it in source control or screenshots.
- Before sharing a diagnostic bundle, inspect it for local paths, account names, endpoint addresses, prompts, and other identifying or confidential data.

## Diagnostic logging: important scope boundaries

ASKOZERO has bounded and sanitized diagnostic paths, but sanitization is **defense in depth**, not a guarantee that every secret or personal value will be recognized.

The Runtime QA registry, process-journal events, and Python Worker event payloads are sanitized before they are cached, persisted, or emitted to the frontend. The sanitization covers common patterns such as URL user information, Bearer/Basic authorization values, API keys, access tokens, passwords, client secrets, signatures, cookies, and session identifiers. Diagnostic messages are length-bounded.

**Important exception in this build:** managed `llama-server` stdout/stderr is redirected to its dedicated `llama-*.log` file and is outside the same sanitizer path. Inspect these files manually before sharing them. Do not intentionally print credentials or private data from an engine into its output.

Some logs can still contain ordinary local file paths, executable names, model identifiers, prompts, or endpoint metadata depending on the operation. Redaction rules cannot reliably identify every vendor-specific secret format. Never assume a log is safe to publish merely because it was created by ASKOZERO.

## Local and remote processing

- Local model inventory scans only roots selected/configured for that operation and reads file metadata; it does not open, move, rename, delete, or rewrite discovered model files.
- A configured remote model endpoint, ComfyUI server, or other external service receives the data required for the operation the user starts. Verify that service and its privacy policy before sending prompts, attachments, images, or other content.
- Third-party engines, models, custom nodes, and external trainer scripts are not audited or made safe by ASKOZERO. Install them only from sources you trust.

## Supported versions

Security reports should identify the exact application version and development build shown in About. ASKOZERO is currently a pre-release project; fixes may first appear in a later development build.
