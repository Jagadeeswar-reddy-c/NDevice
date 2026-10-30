"""Measure prompt reading (prefill) and prompt-cache reuse through llama-server.

For each document length, sends the document plus question A (cold), then the
same document plus question B. With prompt caching, the second request only
has to read the new tokens. Uses the server's own timings
(prompt_n tokens read, prompt_ms), so network and Python overhead are excluded.

Usage: python prefill_bench.py --server http://127.0.0.1:8081 --text corpus.txt
           [--chars 8000,32000] [--json out.json]
Results describe the given server, model and machine only.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path


def complete(server: str, prompt: str, n_predict: int = 8, cache: bool = True) -> dict:
    body = json.dumps({"prompt": prompt, "n_predict": n_predict, "cache_prompt": cache,
                       "temperature": 0}).encode()
    req = urllib.request.Request(f"{server}/completion", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=3600) as resp:
        return json.loads(resp.read())


def summarize(timings: dict) -> dict:
    """Prompt tokens, time and rate from llama-server timings. Pure, testable."""
    n, ms = timings.get("prompt_n", 0), timings.get("prompt_ms", 0.0)
    return dict(prompt_tokens=n, prompt_s=ms / 1000, prompt_tok_s=(n / (ms / 1000)) if ms > 0 else 0.0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--server", default="http://127.0.0.1:8081")
    parser.add_argument("--text", type=Path, required=True, help="source text for the documents")
    parser.add_argument("--chars", default="8000,32000", help="document lengths in characters")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    source = args.text.read_text(encoding="utf-8", errors="replace")
    results = []
    for chars in (int(c) for c in args.chars.split(",")):
        doc = source[:chars]
        cold = summarize(complete(args.server, f"{doc}\n\nQuestion: What is this text about?\nAnswer:")["timings"])
        warm = summarize(complete(args.server, f"{doc}\n\nQuestion: Name one word from it.\nAnswer:")["timings"])
        row = dict(doc_chars=chars, cold=cold, warm=warm)
        results.append(row)
        print(f"{chars:>6} chars: cold {cold['prompt_tokens']:>5} tok in {cold['prompt_s']:6.1f} s "
              f"({cold['prompt_tok_s']:5.1f} tok/s) | reused: {warm['prompt_tokens']:>4} new tok in "
              f"{warm['prompt_s']:5.2f} s", flush=True)
        time.sleep(0.5)
    if args.json:
        args.json.write_text(json.dumps(dict(classification="measured on the given server and machine only",
                                             server=args.server, results=results), indent=2) + "\n",
                             encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
