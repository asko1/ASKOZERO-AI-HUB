# Security Policy

Do not publish API keys, tokens, private model URLs, personal file paths, or unredacted diagnostic logs.

For vulnerabilities, use GitHub's private vulnerability reporting if enabled for this repository. Do not open a public issue containing an exploitable vulnerability.


## Diagnostic log handling

Managed `llama-server` stdout and stderr are captured through bounded line readers and sanitized before being persisted. Individual lines are limited to 64 KiB; oversized lines are replaced with a truncation marker. Diagnostic sanitization removes common API keys, bearer/basic authorization values, passwords, cookies, session identifiers, private keys, and webhook/signing secrets. This is defense in depth, not a guarantee that every vendor-specific secret format is recognized; do not intentionally print credentials into application logs.
