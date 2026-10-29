"""First-principles NCARD decode estimator for one or more networked cards.

Estimates single-stream LLM decode time per token from memory traffic and
inter-card communication. Every input is a CLI assumption; outputs are
illustrative calculations, not benchmarks or measurements of any device.

Per token, a card reads its share of the active weights from the weight tier
and its share of the KV cache from the KV tier. Cards connect through a link
with a one-way latency and a payload bandwidth (e.g. an RDMA-class fabric).

* pipeline: layers are split across cards; one stream visits cards in turn,
  so memory time adds up and each hop carries one activation vector.
* tensor: every layer is split across cards; memory time divides by the card
  count, but each layer needs two ring all-reduces of the activation vector.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

CLASSIFICATION = "illustrative first-principles estimate; not hardware measurements"
GB = 1e9


@dataclass(frozen=True)
class Model:
    total_params: float
    active_params: float
    bytes_per_param: float
    layers: int
    hidden: int
    activation_bytes: float
    kv_bytes_per_token: float  # summed over all layers


@dataclass(frozen=True)
class Card:
    weight_capacity_gb: float
    weight_gbs: float
    kv_capacity_gb: float
    kv_gbs: float
    efficiency: float  # achievable fraction of peak tier bandwidth
    overlap_tiers: bool  # True: weight and KV reads proceed concurrently


@dataclass(frozen=True)
class Link:
    gbs: float
    latency_us: float


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate(model: Model, card: Card, link: Link, cards: int, parallelism: str) -> None:
    _require(cards >= 1, "cards must be >= 1")
    _require(parallelism in ("pipeline", "tensor"), "parallelism must be pipeline or tensor")
    _require(model.total_params > 0 and model.active_params > 0, "parameter counts must be positive")
    _require(model.active_params <= model.total_params, "active params cannot exceed total params")
    _require(model.bytes_per_param > 0 and model.activation_bytes > 0, "byte sizes must be positive")
    _require(model.layers >= 1 and model.hidden >= 1, "layers and hidden must be >= 1")
    _require(model.kv_bytes_per_token >= 0, "kv bytes must be >= 0")
    _require(parallelism != "pipeline" or cards <= model.layers, "pipeline needs cards <= layers")
    _require(card.weight_gbs > 0 and card.kv_gbs > 0, "tier bandwidths must be positive")
    _require(card.weight_capacity_gb >= 0 and card.kv_capacity_gb >= 0, "capacities must be >= 0")
    _require(0 < card.efficiency <= 1, "efficiency must be in (0, 1]")
    _require(cards == 1 or link.gbs > 0, "link bandwidth must be positive for multiple cards")
    _require(link.latency_us >= 0, "link latency must be >= 0")


def estimate(model: Model, card: Card, link: Link, cards: int,
             parallelism: str, context_tokens: int) -> dict:
    """Return per-token time components (seconds) and capacity checks."""
    validate(model, card, link, cards, parallelism)
    _require(context_tokens >= 0, "context tokens must be >= 0")

    weight_read = model.active_params * model.bytes_per_param / cards
    kv_read = context_tokens * model.kv_bytes_per_token / cards
    weight_s = weight_read / (card.weight_gbs * GB * card.efficiency)
    kv_s = kv_read / (card.kv_gbs * GB * card.efficiency)
    per_card_memory_s = max(weight_s, kv_s) if card.overlap_tiers else weight_s + kv_s

    message = model.hidden * model.activation_bytes
    latency_s = link.latency_us * 1e-6
    if cards == 1:
        memory_s, comm_s = per_card_memory_s, 0.0
    elif parallelism == "pipeline":
        # One stream crosses every card in turn; N cards means N-1 hops forward.
        memory_s = per_card_memory_s * cards
        comm_s = (cards - 1) * (latency_s + message / (link.gbs * GB))
    else:
        # Ring all-reduce: 2(N-1) steps of message/N; two per layer (attention, MLP).
        steps = 2 * (cards - 1)
        allreduce_s = steps * (latency_s + message / cards / (link.gbs * GB))
        memory_s = per_card_memory_s
        comm_s = 2 * model.layers * allreduce_s

    weights_per_card_gb = model.total_params * model.bytes_per_param / cards / GB
    kv_per_card_gb = context_tokens * model.kv_bytes_per_token / cards / GB
    token_s = memory_s + comm_s
    return dict(
        cards=cards, parallelism=parallelism, context_tokens=context_tokens,
        weight_bytes_per_token_per_card=weight_read, kv_bytes_per_token_per_card=kv_read,
        memory_s=memory_s, comm_s=comm_s, token_s=token_s,
        tokens_per_s=1 / token_s, comm_fraction=comm_s / token_s,
        weights_per_card_gb=weights_per_card_gb, kv_per_card_gb=kv_per_card_gb,
        fits=weights_per_card_gb <= card.weight_capacity_gb and kv_per_card_gb <= card.kv_capacity_gb,
    )


def _ints(text: str) -> list[int]:
    try:
        values = [int(item) for item in text.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected comma-separated integers") from exc
    if not values or any(value < 1 for value in values):
        raise argparse.ArgumentTypeError("values must be >= 1")
    return values


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    m = parser.add_argument_group("model (assumed; verify against the model card)")
    m.add_argument("--total-params", type=float, default=120e9)
    m.add_argument("--active-params", type=float, default=5.1e9, help="per token (MoE active set)")
    m.add_argument("--bytes-per-param", type=float, default=0.5, help="0.5 = 4-bit weights")
    m.add_argument("--layers", type=int, default=36)
    m.add_argument("--hidden", type=int, default=2880)
    m.add_argument("--activation-bytes", type=float, default=2, help="per activation element")
    m.add_argument("--kv-bytes-per-token", type=float, default=73728, help="summed over all layers")
    c = parser.add_argument_group("card (assumed)")
    c.add_argument("--weight-capacity-gb", type=float, default=64)
    c.add_argument("--weight-gbs", type=float, default=200, help="weight-tier peak GB/s")
    c.add_argument("--kv-capacity-gb", type=float, default=16)
    c.add_argument("--kv-gbs", type=float, default=200, help="KV-tier peak GB/s")
    c.add_argument("--efficiency", type=float, default=0.6, help="achievable fraction of peak")
    c.add_argument("--overlap-tiers", action="store_true", help="weight and KV tiers read concurrently")
    n = parser.add_argument_group("link (assumed)")
    n.add_argument("--link-gbs", type=float, default=10, help="payload GB/s per direction")
    n.add_argument("--link-latency-us", type=float, default=5, help="one-way latency")
    parser.add_argument("--card-counts", type=_ints, default=[1, 2, 4, 8])
    parser.add_argument("--context-tokens", type=_ints, default=[256, 8192, 65536])
    parser.add_argument("--parallelism", choices=("pipeline", "tensor"), default="tensor")
    parser.add_argument("--json", type=Path, help="save assumptions and results as JSON")
    return parser


def run(args: argparse.Namespace) -> dict:
    model = Model(args.total_params, args.active_params, args.bytes_per_param, args.layers,
                  args.hidden, args.activation_bytes, args.kv_bytes_per_token)
    card = Card(args.weight_capacity_gb, args.weight_gbs, args.kv_capacity_gb, args.kv_gbs,
                args.efficiency, args.overlap_tiers)
    link = Link(args.link_gbs, args.link_latency_us)
    results = [estimate(model, card, link, n, args.parallelism, ctx)
               for n in args.card_counts for ctx in args.context_tokens]
    return dict(classification=CLASSIFICATION,
                assumptions=dict(model=asdict(model), card=asdict(card), link=asdict(link)),
                results=results)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        document = run(args)
    except ValueError as exc:
        parser.error(str(exc))
    print(f"{CLASSIFICATION} ({args.parallelism})")
    print(f"{'cards':>5} {'context':>8} {'tok/s':>8} {'comm %':>7} {'GB/card':>8} fits")
    for r in document["results"]:
        print(f"{r['cards']:>5} {r['context_tokens']:>8} {r['tokens_per_s']:>8.2f} "
              f"{100 * r['comm_fraction']:>6.1f}% {r['weights_per_card_gb'] + r['kv_per_card_gb']:>8.1f} "
              f"{'yes' if r['fits'] else 'NO'}")
    if args.json:
        args.json.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
