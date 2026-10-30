"""Tests for the Moexa device agent (ADR 0017) against a mock engine."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

sys.dont_write_bytecode = True  # keep __pycache__ out of the OS overlay
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Moexa_OS/overlay/usr/local/lib/moexa"))
import moexa_agent  # noqa: E402


class MockEngine(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/v1/models":
            data = json.dumps({"data": [{"id": "gpt-oss-120b"}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_response(404)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"no")

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for piece in ("hi", " there", f" ({len(body['messages'])} msg)"):
            self.wfile.write(f"data: {json.dumps({'choices': [{'delta': {'content': piece}}]})}\n\n".encode())
            self.wfile.flush()
        self.wfile.write(b"data: [DONE]\n\n")


def serve(handler):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


class AgentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine, cls.engine_url = serve(MockEngine)
        cls.agent, cls.agent_url = serve(moexa_agent.make_handler(cls.engine_url))
        # An agent whose engine is down (a port nothing listens on).
        cls.orphan, cls.orphan_url = serve(moexa_agent.make_handler("http://127.0.0.1:1"))

    @classmethod
    def tearDownClass(cls):
        for s in (cls.engine, cls.agent, cls.orphan):
            s.shutdown()
            s.server_close()

    def get(self, url):
        with urllib.request.urlopen(url, timeout=10) as resp:
            return resp.status, resp.read()

    def test_status_reports_model_and_uptime(self):
        code, body = self.get(f"{self.agent_url}/moexa/status")
        status = json.loads(body)
        self.assertEqual(code, 200)
        self.assertEqual(status["model"], "gpt-oss-120b")
        self.assertGreaterEqual(status["uptime_s"], 0)

    def test_models_are_forwarded(self):
        code, body = self.get(f"{self.agent_url}/v1/models")
        self.assertEqual((code, json.loads(body)["data"][0]["id"]), (200, "gpt-oss-120b"))

    def test_streaming_chat_passes_through(self):
        req = urllib.request.Request(f"{self.agent_url}/v1/chat/completions", method="POST",
                                     data=json.dumps({"messages": [{"role": "user", "content": "x"}],
                                                      "stream": True}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            self.assertEqual(resp.headers["Content-Type"], "text/event-stream")
            text = resp.read().decode()
        pieces = [json.loads(l[5:])["choices"][0]["delta"]["content"]
                  for l in text.splitlines() if l.startswith("data: {")]
        self.assertEqual("".join(pieces), "hi there (1 msg)")
        self.assertIn("data: [DONE]", text)

    def test_engine_errors_and_outages_are_reported(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get(f"{self.agent_url}/nope")
        self.assertEqual(ctx.exception.code, 404)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get(f"{self.orphan_url}/v1/models")
        self.assertEqual(ctx.exception.code, 502)
        self.assertIn("engine not reachable", ctx.exception.read().decode())
        # Status still answers without the engine (model is simply absent).
        code, body = self.get(f"{self.orphan_url}/moexa/status")
        self.assertEqual(code, 200)
        self.assertNotIn("model", json.loads(body))

    def test_linux_readers_on_fixture_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            (t / "meminfo").write_text("MemTotal:       32000000 kB\nMemFree: 1 kB\nMemAvailable:   20000000 kB\n")
            self.assertEqual(moexa_agent.read_meminfo(str(t / "meminfo")),
                             {"memory_gb": 32.8, "memory_available_gb": 20.5})
            for i, milli in enumerate(("45000", "61500")):
                (t / f"thermal_zone{i}").mkdir()
                (t / f"thermal_zone{i}" / "temp").write_text(milli + "\n")
            self.assertEqual(moexa_agent.read_temperature(str(t / "thermal_zone*/temp")), {"temperature_c": 61.5})
            for name, sectors in (("nvme0n1", 976773168), ("nvme1n1", 976773168)):
                (t / name).mkdir()
                (t / name / "size").write_text(f"{sectors}\n")
            self.assertEqual(moexa_agent.read_nvme(str(t / "nvme*n1")), {"ssd": "nvme0n1 500 GB, nvme1n1 500 GB"})
            self.assertEqual(moexa_agent.read_meminfo(str(t / "missing")), {})
            self.assertEqual(moexa_agent.read_temperature(str(t / "none*/temp")), {})


if __name__ == "__main__":
    unittest.main()
