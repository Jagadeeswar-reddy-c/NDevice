"""Tests for the `moexa` CLI against a local mock device (ADR 0017)."""

import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import threading
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Moexa_CLI"))
import moexa_cli  # noqa: E402


class MockDevice(BaseHTTPRequestHandler):
    with_status = True
    loading = False
    requests: list = []

    def log_message(self, *args):  # keep test output clean
        pass

    def _json(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            if MockDevice.loading:
                self._json(503, {"error": {"message": "Loading model"}})
            else:
                self._json(200, {"status": "ok"})
        elif self.path == "/v1/models":
            self._json(200, {"data": [{"id": "gpt-oss-120b"}, {"id": "gpt-oss-20b"}]})
        elif self.path == "/moexa/status" and MockDevice.with_status:
            self._json(200, {"model": "gpt-oss-120b", "memory_gb": 32, "decode_tok_s": 15.2})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        MockDevice.requests.append(body)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        turn = sum(1 for m in body["messages"] if m["role"] == "user")
        for piece in (f"answer {turn}", " ok"):
            chunk = {"choices": [{"delta": {"content": piece}}]}
            self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")


class CliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), MockDevice)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.host = f"127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        MockDevice.with_status = True
        MockDevice.loading = False
        MockDevice.requests = []

    def run_cli(self, *args, stdin=""):
        out = io.StringIO()
        code = moexa_cli.main(["--host", self.host, *args], inp=io.StringIO(stdin), out=out)
        return code, out.getvalue()

    def test_base_url_forms(self):
        self.assertEqual(moexa_cli.base_url("moexa.local"), "http://moexa.local:8080")
        self.assertEqual(moexa_cli.base_url("10.77.0.1:9000"), "http://10.77.0.1:9000")
        self.assertEqual(moexa_cli.base_url("http://x:1/"), "http://x:1")

    def test_status_with_and_without_device_details(self):
        code, out = self.run_cli("status")
        self.assertEqual(code, 0)
        self.assertIn("health   ok", out)
        self.assertRegex(out, r"model +gpt-oss-120b")
        MockDevice.with_status = False
        code, out = self.run_cli("status")
        self.assertEqual(code, 0)
        self.assertIn("details  not available", out)

    def test_models_and_url(self):
        self.assertEqual(self.run_cli("models"), (0, "gpt-oss-120b\ngpt-oss-20b\n"))
        self.assertEqual(self.run_cli("url"), (0, f"http://{self.host}/v1\n"))

    def test_run_streams_the_answer(self):
        code, out = self.run_cli("--model", "gpt-oss-120b", "run", "hello")
        self.assertEqual((code, out), (0, "answer 1 ok\n"))
        (req,) = MockDevice.requests
        self.assertEqual(req["messages"], [{"role": "user", "content": "hello"}])
        self.assertTrue(req["stream"])
        self.assertEqual(req["model"], "gpt-oss-120b")

    def test_chat_keeps_history_and_exits(self):
        code, out = self.run_cli("chat", stdin="first\nsecond\n/exit\n")
        self.assertEqual(code, 0)
        self.assertIn("answer 1 ok", out)
        self.assertIn("answer 2 ok", out)
        second = MockDevice.requests[1]["messages"]
        self.assertEqual([m["role"] for m in second], ["user", "assistant", "user"])
        self.assertEqual(second[1]["content"], "answer 1 ok")

    def test_unprintable_characters_do_not_crash_a_legacy_console(self):
        # Seen live: GPT-OSS emitted U+2011 and a cp1252 Windows console crashed the CLI.
        raw = io.BytesIO()
        console = io.TextIOWrapper(raw, encoding="cp1252")
        moexa_cli.safe_write(console, "mixture‑of‑experts")
        console.flush()
        self.assertEqual(raw.getvalue(), b"mixture?of?experts")

    def test_loading_device_is_reported_as_found_not_missing(self):
        # Seen live: llama-server answers 503 while the model loads after power-on.
        MockDevice.loading = True
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            code = moexa_cli.main(["--host", self.host, "status"], out=io.StringIO())
        self.assertEqual(code, 1)
        self.assertIn("still loading", err.getvalue())
        self.assertNotIn("no Moexa device found", err.getvalue())

    def test_no_device_found_is_a_clear_error(self):
        with mock.patch.object(moexa_cli, "CANDIDATES", ("127.0.0.1:1",)), \
                mock.patch.dict("os.environ", {}, clear=True), \
                mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            code = moexa_cli.main(["status"], out=io.StringIO())
        self.assertEqual(code, 1)
        self.assertIn("no Moexa device found", err.getvalue())

    def test_environment_host_is_tried_first(self):
        with mock.patch.dict("os.environ", {"MOEXA_HOST": self.host}), \
                mock.patch.object(moexa_cli, "CANDIDATES", ("127.0.0.1:1",)):
            self.assertEqual(moexa_cli.discover(), f"http://{self.host}")


if __name__ == "__main__":
    unittest.main()
