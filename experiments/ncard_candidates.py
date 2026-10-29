"""Evaluate surveyed NCARD compute candidates with the first-principles estimator.

Reads docs/ncard/candidates.json (sourced specifications; null = unknown) and,
for each candidate with a known bandwidth and capacity, finds the fewest cards
that hold the model, then estimates single-stream decode tok/s, total price and
total power. Unknown or assumed inputs are flagged in the output.

Outputs are illustrative calculations, not benchmarks. Vendor tok/s claims in
the catalog are never used as inputs.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from simulator.ncard import CLASSIFICATION, Card, Link, Model, estimate

DEFAULT_CATALOG = Path("docs/ncard/candidates.json")
# Model shapes are assumptions; verify against the model card before relying on them.
MODELS = {
    "moe-120b": Model(120e9, 5.1e9, 0.5, 36, 2880, 2, 73728),
    "dense-8b": Model(8e9, 8e9, 0.5, 32, 4096, 2, 131072),
    "dense-70b": Model(70e9, 70e9, 0.5, 80, 8192, 2, 327680),
}


def required_cards(model: Model, usable_gb: float, context: int, max_cards: int) -> int | None:
    """Fewest cards whose pooled memory holds the weights plus the KV cache."""
    total_gb = (model.total_params * model.bytes_per_param + context * model.kv_bytes_per_token) / 1e9
    for cards in range(1, max_cards + 1):
        if total_gb / cards <= usable_gb and (cards == 1 or cards <= model.layers):
            return cards
    return None


def evaluate(candidate: dict, model: Model, args: argparse.Namespace) -> dict:
    row = dict(name=candidate["name"], category=candidate["category"], flags=[])
    bandwidth, capacity = candidate.get("bandwidth_gbs"), candidate.get("capacity_gb")
    if bandwidth is None or capacity is None:
        row["skipped"] = "bandwidth or capacity unknown"
        return row
    usable = capacity * args.usable_fraction
    cards = required_cards(model, usable, args.context_tokens, args.max_cards)
    if cards is None:
        row["skipped"] = f"model does not fit in {args.max_cards} cards"
        return row
    link_gbs = candidate.get("link_gbs")
    if cards > 1 and link_gbs is None:
        link_gbs = args.assumed_link_gbs
        row["flags"].append("assumed add-in NIC")
    # Weights and KV share one pool, so both tiers use the same bandwidth (no overlap).
    card = Card(usable, bandwidth, usable, bandwidth, args.efficiency, False)
    link = Link(link_gbs or args.assumed_link_gbs, args.link_latency_us)
    result = estimate(model, card, link, cards, "tensor", args.context_tokens)
    price, power = candidate.get("price_usd"), candidate.get("power_w")
    row.update(cards=cards, bandwidth_gbs=bandwidth, capacity_gb=capacity,
               tokens_per_s=result["tokens_per_s"], comm_fraction=result["comm_fraction"],
               total_price_usd=None if price is None else price * cards,
               total_power_w=None if power is None else power * cards)
    row["usd_per_token_s"] = (None if row["total_price_usd"] is None
                              else row["total_price_usd"] / row["tokens_per_s"])
    if price is None:
        row["flags"].append("price unknown")
    return row


def render(document: dict) -> str:
    a = document["assumptions"]
    lines = ["# NCARD candidate evaluation: illustrative estimate", "",
             f"**{CLASSIFICATION}.** Chip specifications come from the cited catalog; everything",
             "else is an assumption listed below. Vendor tok/s claims are not used.", "",
             "## Reproduce", "", "```powershell", document["reproduce"], "```", "",
             "## Assumptions", "", "```json", json.dumps(a, indent=2), "```", ""]
    for model_name, rows in document["results"].items():
        lines += [f"## {model_name}", "",
                  "| Candidate | BW GB/s | Mem GB | Cards | tok/s | Comm % | Total $ | $ per tok/s | Total W | Flags |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
        ranked = sorted(rows, key=lambda r: -r.get("tokens_per_s", -1))
        for r in ranked:
            if "skipped" in r:
                lines.append(f"| {r['name']} | | | | | | | | | skipped: {r['skipped']} |")
                continue
            money = "unknown" if r["total_price_usd"] is None else f"{r['total_price_usd']:,.0f}"
            per = "unknown" if r["usd_per_token_s"] is None else f"{r['usd_per_token_s']:,.0f}"
            watts = "unknown" if r["total_power_w"] is None else f"{r['total_power_w']:,.0f}"
            lines.append(f"| {r['name']} | {r['bandwidth_gbs']:g} | {r['capacity_gb']:g} | {r['cards']} | "
                         f"{r['tokens_per_s']:.1f} | {100 * r['comm_fraction']:.1f} | {money} | {per} | {watts} | "
                         f"{', '.join(r['flags'])} |")
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--models", default=",".join(MODELS), help=f"comma list of {', '.join(MODELS)}")
    parser.add_argument("--context-tokens", type=int, default=8192)
    parser.add_argument("--usable-fraction", type=float, default=0.85,
                        help="assumed share of card memory available to the model")
    parser.add_argument("--efficiency", type=float, default=0.6, help="achievable fraction of peak bandwidth")
    parser.add_argument("--max-cards", type=int, default=16)
    parser.add_argument("--link-latency-us", type=float, default=5, help="assumed one-way latency")
    parser.add_argument("--assumed-link-gbs", type=float, default=12.5,
                        help="payload GB/s when a candidate has no sourced link (100GbE NIC)")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    names = args.models.split(",")
    unknown = [name for name in names if name not in MODELS]
    if unknown:
        parser.error(f"unknown model(s): {', '.join(unknown)}")
    if not 0 < args.usable_fraction <= 1 or not 0 < args.efficiency <= 1:
        parser.error("usable fraction and efficiency must be in (0, 1]")
    if args.max_cards < 1 or args.context_tokens < 0:
        parser.error("max cards must be >= 1 and context tokens >= 0")
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    results = {name: [evaluate(c, MODELS[name], args) for c in catalog["candidates"]] for name in names}
    invocation = list(argv) if argv is not None else sys.argv[1:]
    document = dict(
        classification=CLASSIFICATION,
        reproduce=" ".join(["py -3.11 -m experiments.ncard_candidates", *invocation]),
        assumptions=dict(context_tokens=args.context_tokens, usable_fraction=args.usable_fraction,
                         efficiency=args.efficiency, link_latency_us=args.link_latency_us,
                         assumed_link_gbs=args.assumed_link_gbs, parallelism="tensor",
                         models={name: MODELS[name].__dict__ for name in names}),
        results=results)
    report = render(document)
    if args.json:
        args.json.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    if args.report:
        args.report.write_text(report, encoding="utf-8")
    if not args.json and not args.report:
        print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
