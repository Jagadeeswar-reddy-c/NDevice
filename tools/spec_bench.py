"""Measure speculative-decoding acceptance with llama.cpp (ADR 0014).

Runs llama.cpp's `llama-speculative-simple` once per (prompt, draft length),
greedy, and parses its summary: tokens generated, tokens drafted and drafts
accepted. Each verification pass yields its accepted drafts plus one token from
the target, so

    passes          = generated - accepted
    tokens per pass = generated / passes

which feeds `simulator.ncard --tokens-per-pass`. Prompts are rendered with the
target model's chat template (Hugging Face tokenizer; needs `transformers`),
because EAGLE-3 drafts are trained on chat-formatted text.

Results describe the given model pair, prompts and settings only. Speeds
printed by llama.cpp on the host PC are not NCARD device measurements.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

_FIELDS = {"n_predict": r"n_predict\s*=\s*(\d+)", "n_drafted": r"n_drafted\s*=\s*(\d+)",
           "n_accept": r"n_accept\s*=\s*(\d+)"}


def parse_summary(log: str) -> dict:
    """Extract generated/drafted/accepted counts from a speculative-simple log. Pure, testable."""
    found = {}
    for key, pattern in _FIELDS.items():
        match = re.findall(pattern, log)
        if not match:
            raise ValueError(f"{key} not found in llama.cpp output")
        found[key] = int(match[-1])
    return found


def pass_stats(n_predict: int, n_drafted: int, n_accept: int) -> dict:
    """Acceptance rate and tokens per verification pass. Pure, testable."""
    if n_predict < 1 or not 0 <= n_accept < n_predict or n_accept > n_drafted:
        raise ValueError("need 0 <= accepted <= drafted and accepted < generated >= 1")
    passes = n_predict - n_accept
    return dict(passes=passes, accept_rate=n_accept / n_drafted if n_drafted else 0.0,
                tokens_per_pass=n_predict / passes)


def combine(runs: list[dict]) -> dict:
    """Pool runs (sum of counts), so long answers weigh more than short ones. Pure, testable."""
    total = {key: sum(r[key] for r in runs) for key in _FIELDS}
    return dict(total, **pass_stats(total["n_predict"], total["n_drafted"], total["n_accept"]))


def render(tokenizer_dir: Path, text: str, reasoning_effort: str) -> str:
    from transformers import AutoTokenizer  # optional dependency, only for prompt rendering
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_dir)
    return tokenizer.apply_chat_template([{"role": "user", "content": text}], tokenize=False,
                                         add_generation_prompt=True, reasoning_effort=reasoning_effort)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--exe", type=Path, required=True, help="llama-speculative-simple executable")
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--draft", type=Path, required=True)
    parser.add_argument("--spec-type", default="draft-eagle3")
    parser.add_argument("--tokenizer-dir", type=Path, required=True, help="target model's Hugging Face directory")
    parser.add_argument("--prompts", type=Path, default=Path(__file__).with_name("spec_prompts.json"))
    parser.add_argument("--draft-lengths", type=lambda t: [int(x) for x in t.split(",")], default=[2, 3, 4, 5])
    parser.add_argument("--max-tokens", type=int, default=256)
    parser.add_argument("--reasoning-effort", default="low")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    prompts = json.loads(args.prompts.read_text(encoding="utf-8"))
    runs = []
    with tempfile.TemporaryDirectory() as tmp:
        for prompt in prompts:
            path = Path(tmp) / f"{prompt['id']}.txt"
            path.write_text(render(args.tokenizer_dir, prompt["text"], args.reasoning_effort), encoding="utf-8")
            for n in args.draft_lengths:
                cmd = [str(args.exe), "-m", str(args.model), "-md", str(args.draft), "--spec-type", args.spec_type,
                       "--spec-draft-n-max", str(n), "--temp", "0", "-n", str(args.max_tokens), "-c", "4096",
                       "-f", str(path)]
                proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
                if proc.returncode != 0:
                    sys.stderr.write(proc.stdout[-2000:] + proc.stderr[-2000:])
                    raise SystemExit(f"llama.cpp failed on {prompt['id']} n={n}")
                counts = parse_summary(proc.stdout + proc.stderr)
                run = dict(prompt=prompt["id"], kind=prompt["kind"], draft_length=n, **counts,
                           **pass_stats(counts["n_predict"], counts["n_drafted"], counts["n_accept"]))
                runs.append(run)
                print(f"{prompt['id']:<20} n={n}: accept {run['accept_rate']:.3f}  "
                      f"tokens/pass {run['tokens_per_pass']:.2f}", flush=True)
    summary = [dict(draft_length=n, **combine([r for r in runs if r["draft_length"] == n]))
               for n in args.draft_lengths]
    print("pooled over prompts (measured on the host PC; acceptance only, not device speed):")
    for s in summary:
        print(f"  n={s['draft_length']}: accept {s['accept_rate']:.3f}  tokens/pass {s['tokens_per_pass']:.2f}")
    if args.json:
        args.json.write_text(json.dumps(dict(
            classification="measured acceptance for the given model pair and prompts; not a device speed",
            model=args.model.name, draft=args.draft.name, spec_type=args.spec_type, temperature=0,
            max_tokens=args.max_tokens, reasoning_effort=args.reasoning_effort,
            summary=summary, runs=runs), indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
