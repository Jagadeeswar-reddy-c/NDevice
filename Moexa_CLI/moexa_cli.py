"""`moexa`: plug-and-use command-line tool for a Moexa device (ADR 0017).

Finds the device by itself, then talks to its OpenAI-compatible API:

    moexa status             device, model and health
    moexa models             models on the device
    moexa run "prompt"       one answer, streamed
    moexa chat               interactive chat (empty line or /exit to quit)
    moexa url                OpenAI-compatible base URL for other tools

Discovery order: --host, then $MOEXA_HOST, then moexa.local, then 10.77.0.1.
Python standard library only; works on Windows, macOS and Linux.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

DEFAULT_PORT = 8080
CANDIDATES = ("moexa.local", "10.77.0.1")


class DeviceError(RuntimeError):
    """The device could not be reached or answered with an error."""


class DeviceLoading(DeviceError):
    """The device answered, but its model is still loading (HTTP 503)."""


def base_url(host: str, port: int = DEFAULT_PORT) -> str:
    """http://host:port, accepting a bare host, host:port or full URL."""
    if host.startswith(("http://", "https://")):
        return host.rstrip("/")
    return f"http://{host}" if ":" in host else f"http://{host}:{port}"


def _request(url: str, payload: dict | None = None, timeout: float = 10.0):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST" if data else "GET",
                                 headers={"Content-Type": "application/json"})
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as exc:
        if exc.code == 503:
            raise DeviceLoading(f"{url} is up but the model is still loading") from exc
        raise DeviceError(f"{url} answered {exc.code} {exc.reason}") from exc
    except (urllib.error.URLError, OSError) as exc:
        raise DeviceError(f"cannot reach {url}: {exc}") from exc


def get_json(url: str, timeout: float = 10.0) -> dict:
    with _request(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def discover(explicit: str | None = None, timeout: float = 1.5) -> str:
    """Return the base URL of the first candidate whose /health answers."""
    candidates = [explicit] if explicit else []
    if os.environ.get("MOEXA_HOST"):
        candidates.append(os.environ["MOEXA_HOST"])
    candidates += [c for c in CANDIDATES if c not in candidates]
    tried = []
    for host in candidates:
        url = base_url(host)
        try:
            get_json(f"{url}/health", timeout=timeout)
            return url
        except DeviceLoading:
            raise DeviceLoading(f"Moexa found at {url}, but the model is still loading. "
                                "Try again in a minute.") from None
        except DeviceError as exc:
            tried.append(str(exc))
    raise DeviceError("no Moexa device found. Is the USB-C cable plugged in?\n  " + "\n  ".join(tried))


def safe_write(out, text: str) -> None:
    """Write text even if the console encoding (e.g. Windows cp1252) lacks a character."""
    try:
        out.write(text)
    except UnicodeEncodeError:
        enc = getattr(out, "encoding", None) or "ascii"
        out.write(text.encode(enc, "replace").decode(enc))


def stream_chat(url: str, messages: list[dict], model: str | None = None, out=None) -> str:
    """Stream a chat completion to `out`; return the full answer text."""
    out = out or sys.stdout
    payload = {"messages": messages, "stream": True}
    if model:
        payload["model"] = model
    answer = []
    with _request(f"{url}/v1/chat/completions", payload, timeout=600) as resp:
        for raw in resp:
            line = raw.decode("utf-8").strip()
            if not line.startswith("data:"):
                continue
            data = line[len("data:"):].strip()
            if data == "[DONE]":
                break
            delta = json.loads(data)["choices"][0].get("delta", {}).get("content") or ""
            if delta:
                answer.append(delta)
                safe_write(out, delta)
                out.flush()
    out.write("\n")
    return "".join(answer)


def cmd_status(url: str, out) -> int:
    out.write(f"device   {url}\n")
    health = get_json(f"{url}/health")
    out.write(f"health   {health.get('status', 'unknown')}\n")
    try:
        status = get_json(f"{url}/moexa/status")
    except DeviceError:
        out.write("details  not available (device status service not running)\n")
        return 0
    for key in ("model", "memory_gb", "memory_available_gb", "ssd", "temperature_c", "decode_tok_s", "uptime_s"):
        if key in status:
            out.write(f"{key:<20} {status[key]}\n")
    return 0


def cmd_models(url: str, out) -> int:
    models = get_json(f"{url}/v1/models").get("data", [])
    if not models:
        out.write("no models on the device\n")
    for m in models:
        out.write(f"{m.get('id', '?')}\n")
    return 0


def cmd_chat(url: str, model: str | None, inp, out) -> int:
    out.write("chat with Moexa; empty line or /exit to quit\n")
    messages: list[dict] = []
    while True:
        out.write("> ")
        out.flush()
        line = inp.readline()
        if not line or line.strip() in ("", "/exit"):
            return 0
        messages.append({"role": "user", "content": line.strip()})
        messages.append({"role": "assistant", "content": stream_chat(url, messages, model, out)})


def main(argv: list[str] | None = None, inp=None, out=None) -> int:
    if out is None:
        # Model output is UTF-8; prefer it over a legacy console code page.
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    inp, out = inp or sys.stdin, out or sys.stdout
    parser = argparse.ArgumentParser(prog="moexa", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", help="device address (default: discover)")
    parser.add_argument("--model", help="model id (default: the device's current model)")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "models", "chat", "url"):
        sub.add_parser(name)
    run = sub.add_parser("run")
    run.add_argument("prompt")
    args = parser.parse_args(argv)
    try:
        url = discover(args.host)
        if args.command == "status":
            return cmd_status(url, out)
        if args.command == "models":
            return cmd_models(url, out)
        if args.command == "url":
            out.write(f"{url}/v1\n")
            return 0
        if args.command == "run":
            stream_chat(url, [{"role": "user", "content": args.prompt}], args.model, out)
            return 0
        return cmd_chat(url, args.model, inp, out)
    except DeviceError as exc:
        sys.stderr.write(f"moexa: {exc}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
