"""Illustrative word-transfer arithmetic for parallel nonvolatile devices.

Inputs describe an assumed device data path; defaults are assumptions, not a
vendor specification or physical measurement. Chips in a bank operate in
parallel to widen one beat. Cycles are serialized for each request, with an
optional clock-rounding assumption and one controller overhead per request.

The derived service time already includes the modeled device word transfers.
Use ``bus_gbps=None`` when passing it to the main simulator unless a separate
transfer path is deliberately modeled, to avoid counting the same device bus
twice. This helper does not model queues, bank scheduling, electrical behavior,
host protocols, retention, recovery, or DDR/DIMM compatibility.
"""

from __future__ import annotations

from dataclasses import dataclass
import math


def _integer(name: str, value: int, minimum: int = 1) -> None:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")


def _operation(write: bool) -> None:
    if type(write) is not bool:
        raise ValueError("write must be a bool")


@dataclass(frozen=True)
class ParallelTiming:
    """Map request bytes to serialized cycles of an assumed parallel device bank."""

    data_width_bits: int = 16
    chips_per_bank: int = 1
    read_cycle_ns: int = 35
    write_cycle_ns: int = 35
    controller_clock_ns: int | None = None
    controller_overhead_ns: int = 0

    def __post_init__(self) -> None:
        for name in ("data_width_bits", "chips_per_bank", "read_cycle_ns", "write_cycle_ns"):
            _integer(name, getattr(self, name))
        if self.data_width_bits % 8:
            raise ValueError("data_width_bits must be a multiple of 8")
        if self.controller_clock_ns is not None:
            _integer("controller_clock_ns", self.controller_clock_ns)
        _integer("controller_overhead_ns", self.controller_overhead_ns, 0)

    @property
    def bytes_per_beat(self) -> int:
        """Combined bytes transferred by simultaneously operating chips."""
        return self.data_width_bits // 8 * self.chips_per_bank

    def cycle_ns(self, write: bool = False) -> int:
        """Round one read/write cycle up to the assumed controller clock, if set."""
        _operation(write)
        cycle = self.write_cycle_ns if write else self.read_cycle_ns
        clock = self.controller_clock_ns
        return cycle if clock is None else (cycle + clock - 1) // clock * clock

    def service_ns(self, size_bytes: int, address: int = 0, write: bool = False) -> int:
        """Total word-transfer service, including beats touched by an unaligned span."""
        _integer("size_bytes", size_bytes)
        _integer("address", address, 0)
        _operation(write)
        beat = self.bytes_per_beat
        beats = (address % beat + size_bytes + beat - 1) // beat
        return beats * self.cycle_ns(write) + self.controller_overhead_ns

    def raw_payload_gbps(self, write: bool = False) -> float:
        """Ideal decimal GB/s from beat width/cycle; excludes per-request overhead."""
        cycle = self.cycle_ns(write)
        try:
            rate = self.bytes_per_beat / cycle
        except OverflowError as exc:
            raise ValueError("derived raw payload rate exceeds finite numeric range") from exc
        if not math.isfinite(rate):
            raise ValueError("derived raw payload rate exceeds finite numeric range")
        return rate

    def capacity_bytes(self, device_capacity_bytes: int, banks: int = 1) -> int:
        """Arithmetic capacity of the assumed chips and banks, without host claims."""
        _integer("device_capacity_bytes", device_capacity_bytes)
        _integer("banks", banks)
        return device_capacity_bytes * self.chips_per_bank * banks
