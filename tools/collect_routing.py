"""Record MoE expert routing from a Hugging Face model as a trace CSV (ADR 0014).

Runs text through the model with teacher forcing (one forward pass per chunk)
and records, for every token and MoE layer, the top-k experts the router
chose. Routing depends only on the token and its preceding context, so this
matches what decoding the same text would route, without the cost of
generating it.

Output feeds `python -m simulator.expert_cache TRACE --experts-per-layer N`.

Requires torch and transformers (see tools/requirements-routing.txt). This is
a development measurement tool, not part of the standard-library simulator.
The trace reflects the given model and text only.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

DEFAULT_MODEL = "allenai/OLMoE-1B-7B-0924"


def write_trace(path: Path, token_layer_experts) -> int:
    """Write (token, layer, experts) rows; return the row count. Pure, testable."""
    count = 0
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["token", "layer", "experts"])
        for token, layer, experts in token_layer_experts:
            writer.writerow([token, layer, " ".join(str(e) for e in experts)])
            count += 1
    return count


def moe_shape(config) -> tuple[int, int]:
    """Return (experts per layer, experts routed per token) from a model config."""
    experts = next((getattr(config, name) for name in ("num_experts", "num_local_experts", "n_routed_experts")
                    if getattr(config, name, None)), None)
    top_k = getattr(config, "num_experts_per_tok", None)
    if not experts or not top_k:
        raise ValueError("model config does not describe an MoE router (num_experts / num_experts_per_tok)")
    return int(experts), int(top_k)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--text-files", type=Path, nargs="+", required=True,
                        help="UTF-8 text to route; mix prose, code and chat for realism")
    parser.add_argument("--max-tokens", type=int, default=20000)
    parser.add_argument("--chunk-tokens", type=int, default=1024)
    parser.add_argument("--device", default="cpu", help="cpu, cuda, or auto (needs accelerate)")
    parser.add_argument("--max-cpu-gb", type=float,
                        help="with --device auto: RAM budget; the rest of the model goes to --offload-folder")
    parser.add_argument("--offload-folder", type=Path, help="disk folder for weights beyond --max-cpu-gb")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if (args.max_cpu_gb is not None or args.offload_folder) and args.device != "auto":
        parser.error("--max-cpu-gb and --offload-folder need --device auto")

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(args.model)
    kwargs = dict(dtype=torch.bfloat16)
    if args.device == "auto":
        kwargs["device_map"] = "auto"
        if args.max_cpu_gb is not None:
            kwargs["max_memory"] = {"cpu": f"{args.max_cpu_gb}GiB"}
        if args.offload_folder:
            args.offload_folder.mkdir(parents=True, exist_ok=True)
            kwargs["offload_folder"] = str(args.offload_folder)
    model = AutoModelForCausalLM.from_pretrained(args.model, **kwargs)
    if args.device != "auto":
        model.to(args.device)
    model.eval()
    experts_per_layer, top_k = moe_shape(model.config)

    text = "\n\n".join(path.read_text(encoding="utf-8") for path in args.text_files)
    ids = tokenizer(text, return_tensors="pt").input_ids[0][: args.max_tokens]
    rows = []
    with torch.no_grad():
        for start in range(0, len(ids), args.chunk_tokens):
            chunk = ids[start:start + args.chunk_tokens].unsqueeze(0).to(model.device)
            output = model(chunk, output_router_logits=True)
            for layer, logits in enumerate(output.router_logits):
                chosen = logits.float().topk(top_k, dim=-1).indices.tolist()
                for offset, experts in enumerate(chosen):
                    rows.append((start + offset, layer, experts))
            print(f"routed {min(start + args.chunk_tokens, len(ids))}/{len(ids)} tokens", flush=True)

    count = write_trace(args.output, rows)
    meta = dict(model=args.model, experts_per_layer=experts_per_layer, top_k=top_k,
                layers=len(output.router_logits), tokens=len(ids), rows=count,
                text_files=[str(p) for p in args.text_files],
                note="teacher-forced routing; each chunk restarts context")
    args.output.with_suffix(".json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
