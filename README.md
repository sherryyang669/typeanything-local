# TypeAnything Local Translator

![CI](https://github.com/sherryyang669/typeanything-local/actions/workflows/ci.yml/badge.svg)

[中文文档](README.zh-CN.md)

Run [TypeAnything](https://github.com/HRDAI/TypeAnything) with a **fully local** translation backend on Windows: TypeAnything → HTTPS 127.0.0.1:443 → local Ollama → Qwen2.5.

No cloud translation API key is needed at runtime. The small HTTPS bridge exists because TypeAnything 0.8.1 sends translation requests to HTTPS port 443, while Ollama serves plain HTTP on port 11434.

```
TypeAnything (Weasel/Rime)
        │  HTTPS /v1/chat/completions
        ▼
bridge/proxy.py  https://127.0.0.1:443
        │  HTTP
        ▼
Ollama  http://127.0.0.1:11434
        │
        ▼
qwen2.5:7b (local GPU/CPU)
```

## Features

- Local translation through Ollama's OpenAI-compatible `/v1/chat/completions` endpoint.
- Self-signed localhost certificate generator with `127.0.0.1` + `localhost` SAN.
- Background warm-up keeps the model loaded (`keep_alive=-1`).
- Portable launchers with environment-variable configuration, no machine-specific paths in source.
- Hardened TypeAnything prompt that keeps answers in the target language and avoids copying the Chinese source.
- Request metadata logging only — prompt and translation text are not written to the bridge log.

## Requirements

- Windows 10/11.
- TypeAnything 0.8.1 installed (a Rime/Weasel build with the `typeanything_processor` plugin).
- [Ollama](https://ollama.com/) installed and available as `ollama` (or set `OLLAMA_EXE`).
- Python 3.11+ with the `cryptography` package.
- A model pulled into Ollama. Default: `qwen2.5:7b` (~4.7 GB, Q4). A smaller model such as `qwen2.5:3b` also works, with lower translation quality.
- A graphics driver supported by Ollama for GPU acceleration (CPU inference also works).

## Setup

### 1. Get the project

```powershell
git clone https://github.com/sherryyang669/typeanything-local.git
cd typeanything-local
```

(Or download the repository ZIP from GitHub.)

### 2. Install the certificate dependency and generate the certificate

```powershell
python -m pip install -r requirements.txt
python bridge/make_cert.py
```

This creates `data\cert.pem`, `data\key.pem` and `data\cert.cer`. Keep `key.pem` private; it is excluded by `.gitignore`.

Trust the certificate for the current Windows user:

```powershell
certutil -user -addstore Root data\cert.cer
```

This is a local self-signed certificate, valid for `127.0.0.1` and `localhost`. Remove it later with `certutil -user -delstore Root "<certificate thumbprint>"` if desired.

### 3. Start Ollama and pull a model

```powershell
ollama serve
ollama pull qwen2.5:7b
```

`ollama serve` can run in a terminal for manual testing. On Windows, keep only one Ollama server running. If Ollama is already running as a tray app, the pull command still works.

Set the model name used by the launchers:

```powershell
setx TA_LOCAL_MODEL "qwen2.5:7b"
```

Optional: point the launcher at an executable with a different path and at TypeAnything's install folder:

```powershell
setx OLLAMA_EXE "C:\Path\To\ollama.exe"
setx TYPEANYTHING_DIR "C:\Path\To\TypeAnything"
setx PYTHONW "C:\Path\To\Python\pythonw.exe"
```

If Python's `pyw` command is already on `PATH`, `PYTHONW` can stay unset. The scripts default to `pyw -3`.

### 4. Install the TypeAnything configuration

Back up the existing Rime configuration first, then copy the example files:

```powershell
$rime = "$env:APPDATA\Rime"
Copy-Item "$rime\typeanything.schema.yaml" "$rime\typeanything.schema.yaml.bak" -Force
Copy-Item "$rime\typeanything_prompts.txt" "$rime\typeanything_prompts.txt.bak" -Force
Copy-Item config\typeanything.schema.yaml "$rime\typeanything.schema.yaml" -Force
Copy-Item config\typeanything_prompts.txt "$rime\typeanything_prompts.txt" -Force
```

The schema's `typeanything:` section should contain:

```yaml
typeanything:
  api_key: "ollama-local"
  model: qwen2.5:7b
  host: 127.0.0.1
  path: /v1/chat/completions
  target_lang: English
  temperature: 0.2
```

The example schema assumes the TypeAnything dictionary files (`typeanything.dict.yaml`, `typeanything.prism.bin`, etc.) are already installed by TypeAnything. If you use a different model or target language, edit that section and re-deploy.

### 5. Start the local stack

```powershell
wscript.exe scripts\start-local.vbs
```

or, for visible console output:

```powershell
scripts\start-local.cmd
```

The launcher starts `ollama serve`, the HTTPS bridge, a warm-up request, and TypeAnything's `WeaselServer.exe` when `TYPEANYTHING_DIR` is set.

### 6. Re-deploy TypeAnything and verify

```powershell
Get-Process WeaselServer -ErrorAction SilentlyContinue | Stop-Process -Force
& "$env:TYPEANYTHING_DIR\WeaselDeployer.exe" /deploy
Start-Sleep -Seconds 3
Start-Process "$env:TYPEANYTHING_DIR\WeaselServer.exe"
```

If WeaselDeployer opens configuration dialogs (for example "TypeAnything方案选单设定"), confirm the default choices / click OK so deployment finishes. If `TYPEANYTHING_DIR` is not set, run the deployer from the TypeAnything install directory.

Health checks:

```powershell
curl.exe -k https://127.0.0.1/health
curl.exe http://127.0.0.1:11434/api/tags
```

Expected results: `/health` returns `{"status":"ok"}`; `/api/tags` lists the configured model.

A local chat completion test:

```powershell
$body = @{ model = "qwen2.5:7b"; messages = @(@{ role = "user"; content = "Translate into English: 传统" }); stream = $false; options = @{ temperature = 0.2 } } | ConvertTo-Json -Depth 5
Invoke-RestMethod -Uri "https://127.0.0.1/v1/chat/completions" -Method Post -Body $body -ContentType "application/json" -SkipCertificateCheck
```

On Windows PowerShell 5.1, use `curl.exe -k` with a JSON file instead of `-SkipCertificateCheck`:

```powershell
@'
{"model":"qwen2.5:7b","messages":[{"role":"user","content":"Translate into English: 传统"}],"stream":false}
'@ | Set-Content -Encoding ASCII request.json
curl.exe -k https://127.0.0.1/v1/chat/completions -H "Content-Type: application/json" --data-binary "@request.json"
```

## Testing

The integration tests use ephemeral loopback ports and fake HTTP servers. They do not need Ollama, a model, administrator rights, or port 443.

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

The suite covers health checks, request forwarding, selected-header filtering, chunked request bodies, log privacy, unreachable-upstream errors, certificate generation, and warm-up requests. CI runs the same command on Windows with Python 3.11, 3.12, and 3.13.

## Project layout

```
bridge/proxy.py          TLS reverse proxy (stdlib only)
bridge/make_cert.py      self-signed certificate generator
bridge/warmup.py         keeps the chosen Ollama model loaded
config/                  example TypeAnything schema + hardened prompts
scripts/start-local.vbs  hidden launcher for Windows
scripts/start-local.cmd  console launcher
tests/test_bridge.py     bridge, certificate, and warm-up integration tests
tests/test_launchers.py  Windows launcher configuration checks
.github/workflows/ci.yml  Windows CI for tests and syntax checks
requirements.txt         Python dependency for certificate generation
data/                    generated cert/key/logs (not committed)
```

## Configuration reference

| Variable | Default | Purpose |
|---|---|---|
| `TA_LOCAL_DATA` | `<repo>\data` | Certificate and log directory |
| `TA_LOCAL_MODEL` | `qwen2.5:7b` | Ollama model used for warm-up |
| `TA_PROXY_HOST` / `TA_PROXY_PORT` | `127.0.0.1` / `443` | HTTPS bridge listen address |
| `TA_OLLAMA_HOST` / `TA_OLLAMA_PORT` | `127.0.0.1` / `11434` | Ollama upstream address |
| `TA_TLS_CERT` / `TA_TLS_KEY` | `data\cert.pem` / `data\key.pem` | Certificate paths |
| `OLLAMA_EXE` | `ollama` | Ollama executable |
| `PYTHONW` | `pyw -3` | Python windowless interpreter |
| `TYPEANYTHING_DIR` | unset | Folder containing `WeaselServer.exe` |

## Troubleshooting

- **Port 443 is busy**: stop the other listener or set `TA_PROXY_PORT` and adjust the port expected by TypeAnything (the 0.8.1 build has 443 hard-coded).
- **TLS error in the browser/TypeAnything**: re-run `certutil -user -addstore Root data\cert.cer` and restart the bridge. Confirm `cert.pem` and `key.pem` are the same pair.
- **502 from the bridge**: Ollama is not running or the upstream address is wrong. Check `curl.exe http://127.0.0.1:11434/api/tags`.
- **First translation slow**: the model is loading. Wait for `warmup.log` to show `warmup OK`; keep the model loaded with `OLLAMA_KEEP_ALIVE=-1`.
- **Chinese source copied into the output**: use the included hardened prompts; keep `temperature` low and make sure `target_lang` is `English` (or the desired target).
- **Rime changes not taking effect**: stop `WeaselServer`, run `WeaselDeployer /deploy`, and start `WeaselServer` again.

## Related projects and attribution

- TypeAnything and its prompts/schema are MIT-licensed; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- Rime/Weasel source is not bundled here. Follow its own licenses if you redistribute binaries.
- Ollama and Qwen models have their own licenses; this repository only invokes an installed Ollama runtime.

## License

MIT — see [LICENSE](LICENSE).

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) for the development setup and pull-request checklist. Please report vulnerabilities privately as described in [SECURITY.md](SECURITY.md); never attach keys, tokens, or user translation content to a public issue. Release history is in [CHANGELOG.md](CHANGELOG.md).
