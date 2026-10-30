"""First-principles NCARD decode estimator for one or more networked cards.

Estimates single-stream LLM decode time per token from memory traffic and
inter-card communication. Every input is a CLI assumption; outputs are
illustrative calculations, not benchmarks or measurements of any device.

Per token, a card reads its share of the active weights from the weight tier
and its share of the KV cache from the KV tier. Cards connect through a link
with a one-way latency and a payload bandwidth (e.g. an RDMA-class fabric).

* pipeline: layers are split across cards; one stream visits cards in turn,
  so memory time adds up and each hop carries one activation vector. The
  sampled token then returns to the first card for the next step.
* tensor: every layer is split across cards; memory time divides by the card
  count, but each layer needs two all-reduces of the activation vector.

Topologies:

* ring: the last card links back to the first (a closed loop).
* chain: a daisy chain with open ends (laptop - card 1 - ... - card N); the
  pipeline return path crosses every link back, and all-reduce is a reduce
  along the line followed by a broadcast back, each step carrying the whole
  vector.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

CLASSIFICATION = "illustrative first-principles estimate; not hardware measurements"
GB = 1e9
TOKEN_ID_BYTES = 4  # sampled token sent back to the first card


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
    # Flash expert offload (ADR 0014): the share of active-weight bytes found in
    # DRAM, and the effective flash read rate for the rest. The hit rate is an
    # input to be measured from real routing traces, not derived here.
    dram_hit_rate: float = 1.0
    flash_gbs: float = 0.0
    overlap_flash: bool = False  # True: misses are prefetched while DRAM reads run
    # Speculative decoding: tokens accepted per verification pass, and the weight
    # bytes one pass reads relative to a single token (MoE passes touch more experts).
    tokens_per_pass: float = 1.0
    pass_read_factor: float = 1.0
    # Prefetch accuracy (used with overlap_flash): share of miss bytes predicted in
    # time, and extra flash bytes read for wrong guesses, relative to miss bytes.
    prefetch_coverage: float = 1.0
    prefetch_waste: float = 0.0


@dataclass(frozen=True)
class Link:
    gbs: float
    latency_us: float


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate(model: Model, card: Card, link: Link, cards: int, parallelism: str,
             topology: str = "ring") -> None:
    _require(cards >= 1, "cards must be >= 1")
    _require(parallelism in ("pipeline", "tensor"), "parallelism must be pipeline or tensor")
    _require(topology in ("ring", "chain"), "topology must be ring or chain")
    _require(model.total_params > 0 and model.active_params > 0, "parameter counts must be positive")
    _require(model.active_params <= model.total_params, "active params cannot exceed total params")
    _require(model.bytes_per_param > 0 and model.activation_bytes > 0, "byte sizes must be positive")
    _require(model.layers >= 1 and model.hidden >= 1, "layers and hidden must be >= 1")
    _require(model.kv_bytes_per_token >= 0, "kv bytes must be >= 0")
    _require(parallelism != "pipeline" or cards <= model.layers, "pipeline needs cards <= layers")
    _require(card.weight_gbs > 0 and card.kv_gbs > 0, "tier bandwidths must be positive")
    _require(card.weight_capacity_gb >= 0 and card.kv_capacity_gb >= 0, "capacities must be >= 0")
    _require(0 < card.efficiency <= 1, "efficiency must be in (0, 1]")
    _require(0 <= card.dram_hit_rate <= 1, "DRAM hit rate must be in [0, 1]")
    _require(card.dram_hit_rate == 1 or card.flash_gbs > 0,
             "flash bandwidth must be positive when the DRAM hit rate is below 1")
    _require(card.tokens_per_pass >= 1, "tokens per pass must be >= 1")
    _require(card.pass_read_factor >= 1, "pass read factor must be >= 1")
    _require(0 <= card.prefetch_coverage <= 1, "prefetch coverage must be in [0, 1]")
    _require(card.prefetch_waste >= 0, "prefetch waste must be >= 0")
    _require(cards == 1 or link.gbs > 0, "link bandwidth must be positive for multiple cards")
    _require(link.latency_us >= 0, "link latency must be >= 0")


def estimate(model: Model, card: Card, link: Link, cards: int,
             parallelism: str, context_tokens: int, topology: str = "ring") -> dict:
    """Return per-token time components (seconds) and capacity checks."""
    validate(model, card, link, cards, parallelism, topology)
    _require(context_tokens >= 0, "context tokens must be >= 0")

    # Per verification pass; with tokens_per_pass = 1 this is one ordinary token.
    weight_read = model.active_params * model.bytes_per_param * card.pass_read_factor / cards
    kv_read = context_tokens * model.kv_bytes_per_token / cards
    dram_s = weight_read * card.dram_hit_rate / (card.weight_gbs * GB * card.efficiency)
    flash_s = (weight_read * (1 - card.dram_hit_rate) / (card.flash_gbs * GB)
               if card.dram_hit_rate < 1 else 0.0)
    # Without prefetch, misses are read after the DRAM part (conservative). With
    # prefetch, predicted misses (plus wasted reads) overlap the DRAM part; the
    # unpredicted rest is read on demand afterwards.
    if card.overlap_flash:
        early_s = flash_s * (card.prefetch_coverage + card.prefetch_waste)
        weight_s = max(dram_s, early_s) + flash_s * (1 - card.prefetch_coverage)
    else:
        weight_s = dram_s + flash_s
    kv_s = kv_read / (card.kv_gbs * GB * card.efficiency)
    per_card_memory_s = max(weight_s, kv_s) if card.overlap_tiers else weight_s + kv_s

    message = model.hidden * model.activation_bytes
    latency_s = link.latency_us * 1e-6

    def hop(size: float) -> float:
        return latency_s + size / (link.gbs * GB)

    if cards == 1:
        memory_s, comm_s = per_card_memory_s, 0.0
    elif parallelism == "pipeline":
        # N-1 forward hops; the token returns over 1 link (ring) or N-1 links (chain).
        memory_s = per_card_memory_s * cards
        return_hops = 1 if topology == "ring" else cards - 1
        comm_s = (cards - 1) * hop(message) + return_hops * hop(TOKEN_ID_BYTES)
    else:
        # 2(N-1) sequential steps per all-reduce; two all-reduces per layer.
        # Ring steps carry message/N; chain steps carry the whole message. Two
        # cards on one full-duplex link form a ring either way.
        step_bytes = message / cards if topology == "ring" or cards == 2 else message
        allreduce_s = 2 * (cards - 1) * hop(step_bytes)
        memory_s = per_card_memory_s
        comm_s = 2 * model.layers * allreduce_s

    weights_per_card_gb = model.total_params * model.bytes_per_param / cards / GB
    kv_per_card_gb = context_tokens * model.kv_bytes_per_token / cards / GB
    offloading = card.dram_hit_rate < 1
    # With offload, weights beyond the DRAM budget live on flash.
    weights_on_flash_gb = max(0.0, weights_per_card_gb - card.weight_capacity_gb) if offloading else 0.0
    weights_fit = offloading or weights_per_card_gb <= card.weight_capacity_gb
    # One pass yields tokens_per_pass tokens; communication is per pass as well.
    token_s = (memory_s + comm_s) / card.tokens_per_pass
    return dict(
        cards=cards, parallelism=parallelism, topology=topology, context_tokens=context_tokens,
        weight_bytes_per_token_per_card=weight_read, kv_bytes_per_token_per_card=kv_read,
        memory_s=memory_s, comm_s=comm_s, token_s=token_s,
        tokens_per_s=1 / token_s, comm_fraction=comm_s / (memory_s + comm_s),
        weights_per_card_gb=weights_per_card_gb, kv_per_card_gb=kv_per_card_gb,
        weights_on_flash_gb=weights_on_flash_gb,
        fits=weights_fit and kv_per_card_gb <= card.kv_capacity_gb,
    )


def prefill(model: Model, card: Card, link: Link, cards: int, parallelism: str,
            prompt_tokens: int, tflops: float, compute_efficiency: float,
            topology: str = "ring") -> dict:
    """Time to process a prompt before the first output token (seconds).

    Each card is limited by the slower of compute (2 x active params FLOPs per
    token) and one read of its weight share (with many prompt tokens most MoE
    experts are touched). Communication is added without overlap, which is
    conservative. Pipeline stages run one after another for a single prompt.
    """
    validate(model, card, link, cards, parallelism, topology)
    _require(prompt_tokens >= 1, "prompt tokens must be >= 1")
    _require(tflops > 0 and 0 < compute_efficiency <= 1, "tflops must be > 0, efficiency in (0, 1]")
    flops = 2 * model.active_params * prompt_tokens
    rate = tflops * 1e12 * compute_efficiency
    weights = model.total_params * model.bytes_per_param
    share = 1 if parallelism == "pipeline" else cards  # pipeline: stages are sequential
    compute_s = flops / share / rate
    memory_s = weights / share / (card.weight_gbs * GB * card.efficiency)
    message = prompt_tokens * model.hidden * model.activation_bytes

    def hop(size: float) -> float:
        return link.latency_us * 1e-6 + size / (link.gbs * GB)

    if cards == 1:
        comm_s = 0.0
    elif parallelism == "pipeline":
        return_hops = 1 if topology == "ring" else cards - 1
        comm_s = (cards - 1) * hop(message) + return_hops * hop(TOKEN_ID_BYTES)
    else:
        step_bytes = message / cards if topology == "ring" or cards == 2 else message
        comm_s = 2 * model.layers * 2 * (cards - 1) * hop(step_bytes)
    work_s = max(compute_s, memory_s)
    return dict(prefill_s=work_s + comm_s, compute_s=compute_s, memory_s=memory_s,
                comm_s=comm_s, prefill_comm_fraction=comm_s / (work_s + comm_s))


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
    c.add_argument("--dram-hit-rate", type=float, default=1.0,
                   help="share of active-weight bytes found in DRAM; below 1 enables flash offload")
    c.add_argument("--flash-gbs", type=float, default=0.0, help="effective flash read GB/s for misses")
    c.add_argument("--overlap-flash", action="store_true", help="prefetch misses while DRAM reads run")
    c.add_argument("--prefetch-coverage", type=float, default=1.0,
                   help="with --overlap-flash: share of miss bytes predicted in time (1 = perfect)")
    c.add_argument("--prefetch-waste", type=float, default=0.0,
                   help="with --overlap-flash: wrongly prefetched flash bytes per miss byte")
    c.add_argument("--tokens-per-pass", type=float, default=1.0,
                   help="speculative decoding: accepted tokens per verification pass")
    c.add_argument("--pass-read-factor", type=float, default=1.0,
                   help="weight bytes per pass relative to one token (MoE expert union)")
    n = parser.add_argument_group("link (assumed)")
    n.add_argument("--link-gbs", type=float, default=10, help="payload GB/s per direction")
    n.add_argument("--link-latency-us", type=float, default=5, help="one-way latency")
    c.add_argument("--tflops", type=float, default=50, help="peak dense TFLOPS for prefill math")
    c.add_argument("--compute-efficiency", type=float, default=0.5, help="achievable fraction of TFLOPS")
    parser.add_argument("--prompt-tokens", type=int, help="also estimate prefill (time to first token)")
    parser.add_argument("--card-counts", type=_ints, default=[1, 2, 4, 8])
    parser.add_argument("--context-tokens", type=_ints, default=[256, 8192, 65536])
    parser.add_argument("--parallelism", choices=("pipeline", "tensor"), default="tensor")
    parser.add_argument("--topology", choices=("ring", "chain"), default="ring",
                        help="chain = daisy chain laptop-card1-...-cardN (ADR 0012)")
    parser.add_argument("--json", type=Path, help="save assumptions and results as JSON")
    return parser


def run(args: argparse.Namespace) -> dict:
    model = Model(args.total_params, args.active_params, args.bytes_per_param, args.layers,
                  args.hidden, args.activation_bytes, args.kv_bytes_per_token)
    card = Card(args.weight_capacity_gb, args.weight_gbs, args.kv_capacity_gb, args.kv_gbs,
                args.efficiency, args.overlap_tiers, args.dram_hit_rate, args.flash_gbs,
                args.overlap_flash, args.tokens_per_pass, args.pass_read_factor,
                args.prefetch_coverage, args.prefetch_waste)
    link = Link(args.link_gbs, args.link_latency_us)
    results = [estimate(model, card, link, n, args.parallelism, ctx, args.topology)
               for n in args.card_counts for ctx in args.context_tokens]
    assumptions = dict(model=asdict(model), card=asdict(card), link=asdict(link),
                       parallelism=args.parallelism, topology=args.topology)
    if args.prompt_tokens is not None:
        assumptions.update(prompt_tokens=args.prompt_tokens, tflops=args.tflops,
                           compute_efficiency=args.compute_efficiency)
        for r in results:
            r["prefill"] = prefill(model, card, link, r["cards"], args.parallelism, args.prompt_tokens,
                                   args.tflops, args.compute_efficiency, args.topology)
    return dict(classification=CLASSIFICATION, assumptions=assumptions, results=results)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        document = run(args)
    except ValueError as exc:
        parser.error(str(exc))
    print(f"{CLASSIFICATION} ({args.parallelism}, {args.topology})")
    extra = f" {'prefill s':>9} {'pf comm%':>8}" if args.prompt_tokens is not None else ""
    print(f"{'cards':>5} {'context':>8} {'tok/s':>8} {'comm %':>7} {'GB/card':>8} fits{extra}")
    for r in document["results"]:
        line = (f"{r['cards']:>5} {r['context_tokens']:>8} {r['tokens_per_s']:>8.2f} "
                f"{100 * r['comm_fraction']:>6.1f}% {r['weights_per_card_gb'] + r['kv_per_card_gb']:>8.1f} "
                f"{'yes' if r['fits'] else ' NO'}")
        if "prefill" in r:
            pf = r["prefill"]
            line += f" {pf['prefill_s']:>9.2f} {100 * pf['prefill_comm_fraction']:>7.1f}%"
        print(line)
    if args.json:
        args.json.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
