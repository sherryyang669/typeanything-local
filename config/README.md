# TypeAnything configuration example

Copy these files into your Rime user directory (on Windows usually
`%APPDATA%\Rime`) after backing up the originals:

- `typeanything.schema.yaml`
- `typeanything_prompts.txt`

The schema points TypeAnything at the local HTTPS bridge:

```yaml
typeanything:
  api_key: "ollama-local"
  model: qwen2.5:7b
  host: 127.0.0.1
  path: /v1/chat/completions
  target_lang: English
  temperature: 0.2
```

If you choose a different Ollama model, change `model` here and set
`TA_LOCAL_MODEL` to the same name for the warm-up script. TypeAnything's own
dictionary files must already be installed; this folder only contains the
schema and prompt configuration.
