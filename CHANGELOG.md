# Changelog

All notable changes to TypeAnything Local Translator are documented here.

## v0.1.0 — 2026-12-16

Initial public release.

- Added a self-contained HTTPS-to-HTTP bridge for TypeAnything's local translation endpoint.
- Added a loopback-only self-signed certificate generator and Windows trust-store instructions.
- Added an Ollama warm-up helper that keeps the selected model loaded.
- Added hardened TypeAnything schema and prompt configuration for local Qwen2.5 use.
- Added Windows console and windowless launchers.
- Added integration tests for health checks, forwarding, chunked request bodies, header filtering, log privacy, unreachable upstream handling, certificate generation, and warm-up requests.
- Added GitHub Actions CI for Windows on Python 3.11, 3.12, and 3.13.
- Added contributing, security, issue-template, and third-party attribution documentation.
