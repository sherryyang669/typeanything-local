# Contributing

Thanks for improving TypeAnything Local Translator.

## Development setup

Requirements: Windows 10/11 and Python 3.11 or newer.

```powershell
git clone https://github.com/sherryyang669/typeanything-local.git
cd typeanything-local
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

The test suite uses ephemeral loopback ports and fake HTTP servers. It does not need Ollama, a model download, administrator rights, or port 443. If you change the HTTPS bridge, add or update an integration test.

## Scope

Good pull requests stay focused on the local translation path, certificate handling, Windows launchers, TypeAnything configuration, or operational documentation.

Do not commit:

- generated certificates, private keys, or trust-store exports
- logs, model weights, caches, or build output
- API tokens, personal paths, or real prompts and translations
- TypeAnything/Rime binaries unless the license and distribution plan are discussed first

## Pull request checklist

- Explain the problem and the intended behavior.
- Keep secrets and user content out of logs and tests.
- Run `python -m unittest discover -s tests -v` and include the result.
- Update `README.md` or `CHANGELOG.md` when behavior or configuration changes.
- Keep changes small and avoid unrelated formatting churn.

## Security reports

Do not open a public issue for a vulnerability or a leaked credential. Follow [SECURITY.md](SECURITY.md).
