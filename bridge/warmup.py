"""Wait for local Ollama and load the configured translation model."""
import datetime
import json
import os
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("TA_LOCAL_DATA", os.path.join(ROOT, "data"))
LOG = os.path.join(DATA_DIR, "warmup.log")
MODEL = os.environ.get("TA_LOCAL_MODEL", "qwen2.5:7b")
OLLAMA_URL = os.environ.get("TA_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")


def log(msg):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


def main():
    payload = json.dumps({
        "model": MODEL,
        "prompt": "Ready.",
        "stream": False,
        "keep_alive": -1,
        "options": {"num_predict": 1},
    }).encode("utf-8")
    for attempt in range(90):
        try:
            req = urllib.request.Request(
                OLLAMA_URL + "/api/generate",
                data=payload,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=180) as resp:
                resp.read()
            log(f"warmup OK model={MODEL} attempt={attempt + 1}")
            return 0
        except (OSError, urllib.error.URLError) as exc:
            if attempt == 0 or attempt % 10 == 0:
                log(f"waiting for ollama ({exc})")
            time.sleep(2)
    log(f"warmup FAILED model={MODEL}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
