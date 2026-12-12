import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pixelforge.core.app import AppContext  # noqa: E402


class MemoryCredentials:
    """In-memory stand-in for the OS vault (same interface as CredentialStore)."""

    def __init__(self):
        self.data = {}

    def get(self, pid): return self.data.get(pid)
    def set(self, pid, secret): self.data[pid] = secret
    def delete(self, pid): self.data.pop(pid, None)
    def has(self, pid): return pid in self.data


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    monkeypatch.setenv("PIXELFORGE_HOME", str(tmp_path / "home"))
    c = AppContext.create(tmp_path / "t.db", credentials=MemoryCredentials())
    yield c
    c.db.close()


@pytest.fixture
def fake_server():
    """Serves Ollama-style and OpenAI-style endpoints; records Authorization headers."""
    seen = []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def do_GET(self):
            seen.append(self.headers.get("Authorization"))
            routes = {
                "/api/tags": {"models": [{"name": "llama3:8b"}, {"name": "mistral:7b"}]},
                "/api/version": {"version": "0.5.1"},
                "/v1/models": {"data": [{"id": "gpt-x"}, {"id": "gpt-y"}]},
            }
            if self.path == "/v1/models" and self.headers.get("Authorization") != "Bearer secret":
                self.send_response(401); self.end_headers(); return
            if self.path in routes:
                body = json.dumps(routes[self.path]).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)
            elif self.path == "/notjson":
                self.send_response(200); self.end_headers(); self.wfile.write(b"<html>")
            else:
                self.send_response(404); self.end_headers()

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}", seen
    srv.shutdown()
