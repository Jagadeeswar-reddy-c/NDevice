"""Reproducible synthetic workloads and CSV traces for illustrative simulation.

CSV columns are exactly ``arrival_ns,address,operation`` with optional
``size_bytes``; their order may vary. Arrival times are integer nanoseconds,
addresses are decimal or ``0x`` hexadecimal bytes, and operations are R or W.
File order is preserved, including unsorted arrivals; the simulator schedules
requests in stable arrival order. Completely empty lines are ignored, while
missing fields and nonempty malformed rows are errors. An empty trace is an
error. These workloads carry assumptions, not physical measurements.
"""

import csv
import math
import random
import re
from fractions import Fraction
from numbers import Real
from pathlib import Path

from .memory_sim import Request


def _integer(name: str, value: int, minimum: int) -> None:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")


def _fraction(name: str, value: float, allow_zero: bool = True) -> None:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a finite number")
    if value > 1 or value < 0 or not math.isfinite(value) or (
        not allow_zero and value == 0
    ):
        lower = "0" if allow_zero else "greater than 0"
        raise ValueError(f"{name} must be finite and between {lower} and 1")


def _trace_integer(value: str, column: str, row_number: int, hex_ok: bool = False) -> int:
    pattern = r"(?:[0-9]+|0[xX][0-9a-fA-F]+)" if hex_ok else r"[0-9]+"
    if not re.fullmatch(pattern, value):
        raise ValueError(f"row {row_number}: {column} must be a nonnegative integer")
    return int(value, 16 if value.lower().startswith("0x") else 10)


def load_trace(path: str | Path, default_size_bytes: int = 64) -> list[Request]:
    """Load a strict CSV trace, preserving file order and validating every row."""
    _integer("default_size_bytes", default_size_bytes, 1)
    required = {"arrival_ns", "address", "operation"}
    permitted = required | {"size_bytes"}
    requests = []
    with open(path, "r", newline="", encoding="utf-8-sig") as source:
        reader = csv.reader(source, strict=True)
        try:
            header = next(reader, None)
            if header is None:
                raise ValueError("row 1: trace must have a header and at least one request")
            if len(header) != len(set(header)):
                raise ValueError("row 1: duplicate CSV header columns")
            if not required.issubset(header) or not set(header).issubset(permitted):
                raise ValueError(
                    "row 1: header must contain arrival_ns,address,operation "
                    "and optionally size_bytes, with no other columns"
                )
            for fields in reader:
                row_number = reader.line_num
                if not fields:
                    continue
                if len(fields) != len(header):
                    raise ValueError(
                        f"row {row_number}: expected {len(header)} fields, got {len(fields)}"
                    )
                values = dict(zip(header, (field.strip() for field in fields)))
                if any(not value for value in values.values()):
                    raise ValueError(f"row {row_number}: fields must not be empty")
                arrival = _trace_integer(values["arrival_ns"], "arrival_ns", row_number)
                address = _trace_integer(values["address"], "address", row_number, hex_ok=True)
                operation = values["operation"].upper()
                if operation not in {"R", "W"}:
                    raise ValueError(f"row {row_number}: operation must be R or W")
                size = (
                    _trace_integer(values["size_bytes"], "size_bytes", row_number)
                    if "size_bytes" in values
                    else default_size_bytes
                )
                if size == 0:
                    raise ValueError(f"row {row_number}: size_bytes must be positive")
                requests.append(Request(arrival, address, operation == "W", size))
        except csv.Error as error:
            raise ValueError(f"row {reader.line_num}: malformed CSV: {error}") from error
    if not requests:
        raise ValueError("trace must contain at least one request")
    return requests


def generate_workload(
    requests: int = 1000,
    write_ratio: float = 0.25,
    locality: str = "uniform",
    working_set_bytes: int = 1048576,
    line_bytes: int = 64,
    arrival_gap_ns: int = 25,
    seed: int = 1,
    hotset_fraction: float = 0.1,
    hot_probability: float = 0.9,
) -> list[Request]:
    """Generate line-size accesses within a finite, line-aligned working set.

    ``write_ratio`` is a Bernoulli probability, so finite traces need not match
    it exactly. Address and write draws use separate seeded random streams,
    making the operation sequence independent of locality settings. Sequential
    addresses wrap at the working-set boundary. A hotspot uses the first
    ``ceil(line_count * hotset_fraction)`` lines (at least one) as its hot set;
    cold draws use the remaining lines. A full-size hot set uses all lines.
    The hot-set fraction uses its displayed decimal meaning: ``0.1`` means one tenth.
    Hot-set rounding uses exact integer arithmetic even for very large sets.
    No generator behavior depends on bank count.
    """
    _integer("requests", requests, 1)
    _integer("working_set_bytes", working_set_bytes, 1)
    _integer("line_bytes", line_bytes, 1)
    _integer("arrival_gap_ns", arrival_gap_ns, 0)
    if type(seed) is not int:
        raise ValueError("seed must be an integer")
    _fraction("write_ratio", write_ratio)
    _fraction("hotset_fraction", hotset_fraction, allow_zero=False)
    _fraction("hot_probability", hot_probability)
    if not isinstance(locality, str) or locality not in {"uniform", "sequential", "hotspot"}:
        raise ValueError("locality must be uniform, sequential, or hotspot")
    if working_set_bytes % line_bytes:
        raise ValueError("working_set_bytes must be a positive whole number of lines")
    line_count = working_set_bytes // line_bytes
    hot_fraction = Fraction(str(hotset_fraction))
    hot_numerator = line_count * hot_fraction.numerator
    hot_lines = max(1, (hot_numerator + hot_fraction.denominator - 1) // hot_fraction.denominator)
    address_random = random.Random(seed)
    write_random = random.Random(seed ^ 0x5A17)
    workload = []
    for index in range(requests):
        if locality == "sequential":
            line = index % line_count
        elif locality == "uniform":
            line = address_random.randrange(line_count)
        elif hot_lines == line_count:
            line = address_random.randrange(line_count)
        elif address_random.random() < hot_probability:
            line = address_random.randrange(hot_lines)
        else:
            line = address_random.randrange(hot_lines, line_count)
        workload.append(
            Request(
                index * arrival_gap_ns,
                line * line_bytes,
                write_random.random() < write_ratio,
                line_bytes,
            )
        )
    return workload
