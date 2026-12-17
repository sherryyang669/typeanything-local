"""Integration tests for the local HTTPS bridge and warm-up helper.

These tests use ephemeral loopback ports and fake Ollama servers. They do not
need a real Ollama installation, a model, or port 443 to be available.
"""
import http.client
import http.server
import importlib
import ipaddress
import json
import os
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from cryptography import x509

ROOT = Path(__file__).resolve().parents[1]
BRIDGE_DIR = ROOT / "bridge"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

import proxy as proxy_module
import warmup as warmup_module


class FakeOllamaHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    requests = []
    response_status = 200
    response_body = b'{"ok":true}'
    response_content_type = "application/json"

    def _handle(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length > 0 else b""
        type(self).requests.append({
            "method": self.command,
            "path": self.path,
            "headers": {k.lower(): v for k, v in self.headers.items()},
            "body": body,
        })
        self.send_response(type(self).response_status)
        self.send_header("Content-Type", type(self).response_content_type)
        self.send_header("Content-Length", str(len(type(self).response_body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(type(self).response_body)
        self.close_connection = True

    do_GET = _handle
    do_POST = _handle

    def log_message(self, fmt, *args):
        pass


class BridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cert_dir = Path(tempfile.mkdtemp(prefix="ta-cert-"))
        result = subprocess.run(
            [sys.executable, str(BRIDGE_DIR / "make_cert.py"), "--data-dir", str(cls.cert_dir)],
            check=True,
            capture_output=True,
            text=True,
        )
        cls.cert_output = result.stdout
        cls.cert_path = cls.cert_dir / "cert.pem"
        cls.key_path = cls.cert_dir / "key.pem"

    def setUp(self):
        self.data_dir = Path(tempfile.mkdtemp(prefix="ta-data-"))
        FakeOllamaHandler.requests = []
        FakeOllamaHandler.response_status = 200
        FakeOllamaHandler.response_body = b'{"ok":true}'
        FakeOllamaHandler.response_content_type = "application/json"
        self.upstream = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeOllamaHandler)
        self.upstream_thread = threading.Thread(target=self.upstream.serve_forever, daemon=True)
        self.upstream_thread.start()
        upstream_port = self.upstream.server_address[1]

        os.environ["TA_LOCAL_DATA"] = str(self.data_dir)
        os.environ["TA_OLLAMA_HOST"] = "127.0.0.1"
        os.environ["TA_OLLAMA_PORT"] = str(upstream_port)
        os.environ["TA_TLS_CERT"] = str(self.cert_path)
        os.environ["TA_TLS_KEY"] = str(self.key_path)
        os.environ["TA_PROXY_HOST"] = "127.0.0.1"
        os.environ["TA_PROXY_PORT"] = "0"
        self.proxy = importlib.reload(proxy_module)

        self.proxy_server = self.proxy.ThreadingHTTPServer(("127.0.0.1", 0), self.proxy.Handler)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(certfile=str(self.cert_path), keyfile=str(self.key_path))
        self.proxy_server.socket = ctx.wrap_socket(self.proxy_server.socket, server_side=True)
        self.proxy_port = self.proxy_server.server_address[1]
        self.proxy_thread = threading.Thread(target=self.proxy_server.serve_forever, daemon=True)
        self.proxy_thread.start()
        self.log_path = self.data_dir / "proxy.log"

    def tearDown(self):
        if self.proxy_server is not None:
            self.proxy_server.shutdown()
            self.proxy_server.server_close()
            self.proxy_thread.join(timeout=2)
        if self.upstream is not None:
            self.upstream.shutdown()
            self.upstream.server_close()
            self.upstream_thread.join(timeout=2)

    def request(self, method, path, body=None, headers=None, chunked=False):
        headers = headers or {}
        conn = http.client.HTTPSConnection(
            "127.0.0.1", self.proxy_port, timeout=10,
            context=ssl._create_unverified_context(),
        )
        try:
            if chunked:
                chunks = [body[:7], body[7:]]
                conn.request(method, path, body=iter(chunks), headers=headers, encode_chunked=True)
            else:
                conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            response_body = response.read()
            return response.status, dict(response.getheaders()), response_body
        finally:
            conn.close()

    def read_log(self):
        for _ in range(100):
            if self.log_path.exists():
                text = self.log_path.read_text(encoding="utf-8")
                if "POST " in text or "GET " in text or "UPSTREAM-ERROR" in text:
                    return text
            import time
            time.sleep(0.02)
        return self.log_path.read_text(encoding="utf-8") if self.log_path.exists() else ""

    def test_health_check_does_not_call_upstream(self):
        status, headers, body = self.request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Content-Type"), "application/json")
        self.assertEqual(json.loads(body), {"status": "ok"})
        self.assertEqual(FakeOllamaHandler.requests, [])

    def test_post_is_forwarded_with_selected_headers_and_private_logs(self):
        FakeOllamaHandler.response_status = 201
        FakeOllamaHandler.response_body = b'{"translation":"RESPONSE_SECRET"}'
        FakeOllamaHandler.response_content_type = "application/json; charset=utf-8"
        prompt_secret = "PROMPT_SECRET_DO_NOT_LOG"
        body = json.dumps({
            "model": "test-model",
            "messages": [{"role": "user", "content": prompt_secret}],
            "stream": False,
        }).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": "Bearer local-test",
            "User-Agent": "TypeAnything-Test",
            "X-Should-Not-Forward": "drop-me",
        }
        status, response_headers, response_body = self.request(
            "POST", "/v1/chat/completions?request_id=1", body, headers
        )
        self.assertEqual(status, 201)
        self.assertEqual(response_body, FakeOllamaHandler.response_body)
        self.assertEqual(response_headers.get("Content-Type"), "application/json; charset=utf-8")
        self.assertEqual(len(FakeOllamaHandler.requests), 1)
        upstream = FakeOllamaHandler.requests[0]
        self.assertEqual(upstream["method"], "POST")
        self.assertEqual(upstream["path"], "/v1/chat/completions?request_id=1")
        self.assertEqual(upstream["body"], body)
        self.assertEqual(upstream["headers"].get("content-type"), "application/json")
        self.assertEqual(upstream["headers"].get("accept"), "application/json")
        self.assertEqual(upstream["headers"].get("authorization"), "Bearer local-test")
        self.assertEqual(upstream["headers"].get("user-agent"), "TypeAnything-Test")
        self.assertNotIn("x-should-not-forward", upstream["headers"])

        log_text = self.read_log()
        self.assertIn("POST /v1/chat/completions?request_id=1", log_text)
        self.assertNotIn(prompt_secret, log_text)
        self.assertNotIn("RESPONSE_SECRET", log_text)

    def test_chunked_request_body_is_decoded_before_forwarding(self):
        body = b'{"model":"test-model","messages":[{"role":"user","content":"chunked"}]}'
        status, _, _ = self.request(
            "POST", "/v1/chat/completions", body,
            {"Content-Type": "application/json"}, chunked=True,
        )
        self.assertEqual(status, 200)
        self.assertEqual(FakeOllamaHandler.requests[0]["body"], body)

    def test_unreachable_upstream_returns_502_json(self):
        self.upstream.shutdown()
        self.upstream.server_close()
        self.upstream_thread.join(timeout=2)
        self.upstream = None
        status, headers, body = self.request(
            "POST", "/v1/chat/completions", b"{}", {"Content-Type": "application/json"}
        )
        self.assertEqual(status, 502)
        self.assertEqual(headers.get("Content-Type"), "application/json")
        payload = json.loads(body)
        self.assertIn("local translation upstream unavailable", payload["error"])
        self.assertIn("UPSTREAM-ERROR", self.read_log())

    def test_malformed_content_length_returns_400(self):
        context = ssl._create_unverified_context()
        raw = socket.create_connection(("127.0.0.1", self.proxy_port), timeout=10)
        with context.wrap_socket(raw, server_hostname="127.0.0.1") as conn:
            conn.sendall(
                b"POST /v1/chat/completions HTTP/1.1\r\n"
                b"Host: 127.0.0.1\r\n"
                b"Content-Length: not-a-number\r\n"
                b"Connection: close\r\n\r\n"
            )
            data = b""
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                data += chunk
        self.assertTrue(data.startswith(b"HTTP/1.1 400"), data[:80])
        self.assertIn(b'"error":"bad request body"', data)
        self.assertEqual(FakeOllamaHandler.requests, [])

    def test_make_cert_generates_loopback_certificate(self):
        self.assertIn("Generated:", self.cert_output)
        self.assertTrue(self.cert_path.is_file())
        self.assertTrue(self.key_path.is_file())
        cert = x509.load_pem_x509_certificate(self.cert_path.read_bytes())
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        self.assertIn(x509.DNSName("localhost"), san)
        self.assertIn(x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")), san)


class WarmupTests(unittest.TestCase):
    def setUp(self):
        FakeOllamaHandler.requests = []
        FakeOllamaHandler.response_status = 200
        FakeOllamaHandler.response_body = b'{"done":true}'
        self.upstream = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeOllamaHandler)
        self.upstream_thread = threading.Thread(target=self.upstream.serve_forever, daemon=True)
        self.upstream_thread.start()
        self.data_dir = Path(tempfile.mkdtemp(prefix="ta-warmup-"))
        os.environ["TA_LOCAL_DATA"] = str(self.data_dir)
        os.environ["TA_OLLAMA_URL"] = "http://127.0.0.1:%d" % self.upstream.server_address[1]
        os.environ["TA_LOCAL_MODEL"] = "test-model"
        self.warmup = importlib.reload(warmup_module)

    def tearDown(self):
        self.upstream.shutdown()
        self.upstream.server_close()
        self.upstream_thread.join(timeout=2)

    def test_warmup_requests_model_with_keep_alive(self):
        self.assertEqual(self.warmup.main(), 0)
        self.assertEqual(len(FakeOllamaHandler.requests), 1)
        request = FakeOllamaHandler.requests[0]
        self.assertEqual(request["path"], "/api/generate")
        payload = json.loads(request["body"])
        self.assertEqual(payload["model"], "test-model")
        self.assertEqual(payload["keep_alive"], -1)
        self.assertEqual(payload["options"], {"num_predict": 1})
        log_text = (self.data_dir / "warmup.log").read_text(encoding="utf-8")
        self.assertIn("warmup OK model=test-model", log_text)


if __name__ == "__main__":
    unittest.main()
