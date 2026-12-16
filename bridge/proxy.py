"""Local HTTPS -> Ollama HTTP reverse proxy for TypeAnything.

TypeAnything 0.8.1 uses a fixed HTTPS port 443. This bridge listens on
https://127.0.0.1:443 and forwards requests to a local Ollama server at
http://127.0.0.1:11434 so translation stays on the local machine.

Environment variables:
  TA_LOCAL_DATA   data directory (default: <repo>/data)
  TA_PROXY_HOST   listen address (default: 127.0.0.1)
  TA_PROXY_PORT   listen port (default: 443)
  TA_OLLAMA_HOST  upstream host (default: 127.0.0.1)
  TA_OLLAMA_PORT  upstream port (default: 11434)
  TA_TLS_CERT     certificate PEM path (default: <data>/cert.pem)
  TA_TLS_KEY      private key PEM path (default: <data>/key.pem)

Only request/response metadata is logged, never prompt or translation text.
"""
import datetime
import http.client
import http.server
import os
import ssl
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("TA_LOCAL_DATA", os.path.join(ROOT, "data"))
LOG = os.path.join(DATA_DIR, "proxy.log")
UPSTREAM_HOST = os.environ.get("TA_OLLAMA_HOST", "127.0.0.1")
UPSTREAM_PORT = int(os.environ.get("TA_OLLAMA_PORT", "11434"))
LISTEN_HOST = os.environ.get("TA_PROXY_HOST", "127.0.0.1")
LISTEN_PORT = int(os.environ.get("TA_PROXY_PORT", "443"))
CERT_FILE = os.environ.get("TA_TLS_CERT", os.path.join(DATA_DIR, "cert.pem"))
KEY_FILE = os.environ.get("TA_TLS_KEY", os.path.join(DATA_DIR, "key.pem"))


def log_line(text):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S ") + text + "\n")
    except OSError:
        pass


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "TypeAnything-Local-Proxy/1.0"

    def log_message(self, fmt, *args):
        pass

    def _read_body(self):
        te = (self.headers.get("Transfer-Encoding") or "").lower()
        if "chunked" in te:
            chunks = []
            while True:
                size_line = self.rfile.readline().strip()
                if not size_line:
                    break
                size = int(size_line.split(b";", 1)[0], 16)
                if size == 0:
                    while True:
                        line = self.rfile.readline()
                        if line in (b"\r\n", b"\n", b""):
                            break
                    break
                chunks.append(self.rfile.read(size))
                self.rfile.read(2)
            return b"".join(chunks)
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length > 0 else b""

    def _send_json(self, status, data):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)
        self.close_connection = True

    def _forward(self):
        started = time.time()
        body = b""
        try:
            body = self._read_body()
        except Exception as exc:
            log_line(f"BODY-ERROR {exc}")
            self._send_json(400, b'{"error":"bad request body"}')
            return

        if self.path.split("?", 1)[0] == "/health":
            self._send_json(200, b'{"status":"ok"}')
            return

        headers = {}
        for key in ("Content-Type", "Accept", "Authorization", "User-Agent"):
            value = self.headers.get(key)
            if value:
                headers[key] = value

        conn = None
        status = 0
        resp_body = b""
        try:
            conn = http.client.HTTPConnection(UPSTREAM_HOST, UPSTREAM_PORT, timeout=120)
            conn.request(self.command, self.path, body=body, headers=headers)
            resp = conn.getresponse()
            status = resp.status
            resp_body = resp.read()
            self.send_response(resp.status, resp.reason)
            ctype = resp.getheader("Content-Type", "application/json")
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(resp_body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(resp_body)
            self.close_connection = True
        except Exception as exc:
            status = 502
            msg = ('{"error":"local translation upstream unavailable: '
                   + str(exc).replace("\\", "\\\\").replace('"', '\\"')
                   + '"}').encode("utf-8")
            try:
                self._send_json(502, msg)
            except OSError:
                pass
            log_line(f"UPSTREAM-ERROR {traceback.format_exc().replace(chr(10), ' | ')}")
        finally:
            if conn is not None:
                conn.close()
            elapsed = time.time() - started
            log_line(f"{self.command} {self.path} req={len(body)}B status={status} "
                     f"resp={len(resp_body)}B elapsed={elapsed:.2f}s client={self.client_address[0]}")

    do_POST = _forward
    do_GET = _forward


class ThreadingHTTPServer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(certfile=CERT_FILE, keyfile=KEY_FILE)
    httpd = ThreadingHTTPServer((LISTEN_HOST, LISTEN_PORT), Handler)
    httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
    log_line(f"START listening https://{LISTEN_HOST}:{LISTEN_PORT} -> "
             f"http://{UPSTREAM_HOST}:{UPSTREAM_PORT}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        log_line("STOP")


if __name__ == "__main__":
    main()
