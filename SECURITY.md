# Security Policy

## Supported versions

The current `main` branch and the latest tagged release receive security fixes.

## Reporting a vulnerability

Use GitHub's private vulnerability reporting on the repository's **Security** tab. If that is not available, contact the maintainer through the GitHub profile `@sherryyang669` and avoid public disclosure until a fix or mitigation is ready.

Please include:

- affected version or commit
- a short description of the impact
- steps to reproduce, if available
- whether a certificate, key, log, or token may be exposed

Do not attach private keys, tokens, or user translation content to a public issue.

## Security boundaries

The local HTTPS bridge is intended to listen on loopback only and forward to a local Ollama server. Keep `TA_PROXY_HOST` and `TA_OLLAMA_HOST` on `127.0.0.1` unless you understand the exposure. The generated certificate is self-signed; trust it only on the machine running the bridge. The bridge logs request metadata and sizes, not prompt or translation bodies.

If you believe a token or private key was committed, revoke or rotate it first, then report the affected commit privately so it can be removed from history.
