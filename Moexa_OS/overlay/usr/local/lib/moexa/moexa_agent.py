"""Moexa device agent: one front door for the laptop (ADR 0017).

Listens on the device's API port, answers /moexa/status itself and forwards
everything else (OpenAI-compatible /v1/*, /health) to the inference engine
running on a local port, streaming responses through unchanged.

Status fields are read from Linux (/proc, /sys) and the engine; fields that
cannot be read on the current host are left out, so the agent also runs on a
development PC for testing.

Usage: moexa_agent.py [--listen 0.0.0.0:8080] [--engine 127.0.0.1:8081]
Prototype in Python (python3-minimal in the image); a C++ port can replace it
behind the same API if its RAM cost matters.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOP_BY_HOP = {"connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade",
              "proxy-authenticate", "proxy-authorization", "content-length"}
STARTED = time.time()


def read_meminfo(path: str = "/proc/meminfo") -> dict:
    """MemTotal and MemAvailable in GB (10^9 bytes), or {} if unavailable."""
    try:
        fields = {}
        for line in Path(path).read_text().splitlines():
            key, _, rest = line.partition(":")
            if key in ("MemTotal", "MemAvailable"):
                fields[key] = int(rest.split()[0]) * 1024 / 1e9  # kB -> GB
        out = {}
        if "MemTotal" in fields:
            out["memory_gb"] = round(fields["MemTotal"], 1)
        if "MemAvailable" in fields:
            out["memory_available_gb"] = round(fields["MemAvailable"], 1)
        return out
    except OSError:
        return {}


def read_temperature(pattern: str = "/sys/class/thermal/thermal_zone*/temp") -> dict:
    """Hottest thermal zone in degrees C, or {}."""
    temps = []
    for path in glob.glob(pattern):
        try:
            temps.append(int(Path(path).read_text().strip()) / 1000)
        except (OSError, ValueError):
            continue
    return {"temperature_c": round(max(temps), 1)} if temps else {}


def read_nvme(pattern: str = "/sys/block/nvme*n1") -> dict:
    """NVMe namespaces with their sizes in GB, or {}."""
    drives = []
    for path in sorted(glob.glob(pattern)):
        try:
            sectors = int(Path(path, "size").read_text().strip())  # 512-byte sectors
            drives.append(f"{os.path.basename(path)} {sectors * 512 / 1e9:.0f} GB")
        except (OSError, ValueError):
            continue
    return {"ssd": ", ".join(drives)} if drives else {}


def engine_model(engine: str) -> dict:
    try:
        with urllib.request.urlopen(f"{engine}/v1/models", timeout=2) as resp:
            models = json.loads(resp.read()).get("data", [])
        return {"model": models[0]["id"]} if models else {}
    except (OSError, ValueError, KeyError, IndexError, urllib.error.URLError):
        return {}


def device_status(engine: str) -> dict:
    status = {"uptime_s": int(time.time() - STARTED)}
    for part in (engine_model(engine), read_meminfo(), read_nvme(), read_temperature()):
        status.update(part)
    return status


def make_handler(engine: str):
    class Agent(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):  # one line per request on stderr
            super().log_message(fmt, *args)

        def _send_json(self, code: int, body: dict) -> None:
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _forward(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else None
            req = urllib.request.Request(f"{engine}{self.path}", data=body, method=self.command)
            if self.headers.get("Content-Type"):
                req.add_header("Content-Type", self.headers["Content-Type"])
            try:
                resp = urllib.request.urlopen(req, timeout=600)
            except urllib.error.HTTPError as exc:
                resp = exc  # forward the engine's own error status and body
            except (urllib.error.URLError, OSError) as exc:
                self._send_json(502, {"error": f"engine not reachable: {exc}"})
                return
            with resp:
                self.send_response(resp.status)
                for key, value in resp.headers.items():
                    if key.lower() not in HOP_BY_HOP:
                        self.send_header(key, value)
                self.end_headers()
                # Close-delimited body (HTTP/1.0 handler), flushed per chunk so
                # streamed tokens reach the laptop as they are generated.
                while True:
                    chunk = resp.read1(65536) if hasattr(resp, "read1") else resp.read(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    self.wfile.flush()

        def do_GET(self):
            if self.path == "/moexa/status":
                self._send_json(200, device_status(engine))
            else:
                self._forward()

        def do_POST(self):
            self._forward()

    return Agent


def parse_addr(text: str) -> tuple[str, int]:
    host, _, port = text.rpartition(":")
    return host or "0.0.0.0", int(port)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--listen", default="0.0.0.0:8080")
    parser.add_argument("--engine", default="127.0.0.1:8081")
    args = parser.parse_args(argv)
    engine = args.engine if args.engine.startswith("http") else f"http://{args.engine}"
    server = ThreadingHTTPServer(parse_addr(args.listen), make_handler(engine))
    print(f"moexa agent on {args.listen}, engine {engine}", flush=True)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
