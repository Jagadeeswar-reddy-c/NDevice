"""MR5-oriented cycle-behavioral controller, not RTL or a hardware measurement.

One outstanding little-endian load/store accesses an x16 NVM array. The model
shows digital control phases and conservative write uncertainty at reset/power
loss. It does not reproduce analog signals, actual bit programming, FPGA timing
closure, CPU coherence, long-term retention, or a DDR/DIMM interface.

Timing minima refer to MR5A16A v1.1 Tables 3.3-3.6 and startup sequencing.
Default margins/clock and the uncertainty policy are explicit assumptions.
The Python array represents simulated nonvolatile cells, not a DRAM cache.
"""
from __future__ import annotations

from dataclasses import dataclass


def _integer(name: str, value: int, minimum: int = 0) -> None:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")


def _boolean(name: str, value: bool) -> None:
    if type(value) is not bool:
        raise ValueError(f"{name} must be bool")


def _ceil_ticks(ns: int, clock: int) -> int:
    return (ns + clock - 1) // clock


@dataclass(frozen=True)
class ControllerConfig:
    capacity_bytes: int = 4 * 2**20
    clock_ns: int = 10
    read_access_ns: int = 35
    read_cycle_ns: int = 35
    write_cycle_ns: int = 35
    write_pulse_ns: int = 20
    write_recovery_ns: int = 20
    turnaround_ns: int = 20
    startup_ns: int = 3_000_000

    def __post_init__(self) -> None:
        _integer("capacity_bytes", self.capacity_bytes, 2)
        if self.capacity_bytes % 2:
            raise ValueError("capacity_bytes must contain whole x16 words")
        _integer("clock_ns", self.clock_ns, 1)
        # The selected write waveform changes address/data when the pulse starts.
        # Its pulse must also cover the 20 ns address-valid-to-write-end minimum.
        minima = dict(read_access_ns=35, read_cycle_ns=35, write_cycle_ns=35,
                      write_pulse_ns=20, write_recovery_ns=12,
                      turnaround_ns=15, startup_ns=2_000_000)
        for name, minimum in minima.items():
            _integer(name, getattr(self, name), minimum)

    @property
    def read_ticks(self) -> int:
        return _ceil_ticks(max(self.read_access_ns, self.read_cycle_ns), self.clock_ns)

    @property
    def write_pulse_ticks(self) -> int:
        return _ceil_ticks(self.write_pulse_ns, self.clock_ns)

    @property
    def write_recovery_ticks(self) -> int:
        return max(_ceil_ticks(self.write_recovery_ns, self.clock_ns),
                   _ceil_ticks(self.write_cycle_ns, self.clock_ns) - self.write_pulse_ticks)


@dataclass(frozen=True)
class BusRequest:
    address: int
    size_bytes: int = 4
    write: bool = False
    data: int = 0


@dataclass(frozen=True)
class Response:
    address: int
    size_bytes: int
    write: bool
    data: int | None
    error: str | None
    known_mask: int


@dataclass(frozen=True)
class Pins:
    word_address: int = 0
    ce_n: bool = True
    oe_n: bool = True
    we_n: bool = True
    lb_n: bool = True
    ub_n: bool = True
    data_oe: bool = False
    dq_out: int | None = None


@dataclass(frozen=True)
class Tick:
    time_ns: int
    phase: str
    pins: Pins
    request_ready: bool
    request_accepted: bool
    response: Response | None
    consumed_response: Response | None


@dataclass(frozen=True)
class ControllerEvent:
    time_ns: int
    kind: str
    address: int | None = None
    byte_enable: int | None = None
    data: int | None = None
    reason: str | None = None


class NvmArray:
    """Simulation cells and byte-knownness, preserved through controller resets.

    Fresh cells are UNKNOWN by default: no factory pattern is invented. An
    initial_value or load() initializes simulation/test state, not real hardware.
    read() returns no integer if any requested byte is unknown. Its known_mask
    marks each known byte with eight set bits at that byte's little-endian offset.
    """

    def __init__(self, capacity_bytes: int, initial_value: int | None = None):
        _integer("capacity_bytes", capacity_bytes, 2)
        if capacity_bytes % 2:
            raise ValueError("capacity_bytes must contain whole x16 words")
        if initial_value is not None:
            _integer("initial_value", initial_value)
            if initial_value > 255:
                raise ValueError("initial_value must fit one byte")
        self.capacity_bytes = capacity_bytes
        self._data = bytearray([initial_value or 0]) * capacity_bytes
        self._known = bytearray([int(initial_value is not None)]) * capacity_bytes

    def _span(self, address: int, size: int, allow_empty: bool = False) -> None:
        _integer("address", address)
        _integer("size", size, 0 if allow_empty else 1)
        if address + size > self.capacity_bytes:
            raise ValueError("span exceeds simulated capacity")

    def load(self, address: int, data: bytes | bytearray) -> None:
        if not isinstance(data, (bytes, bytearray)):
            raise ValueError("load data must be bytes or bytearray")
        self._span(address, len(data), allow_empty=True)
        self._data[address:address + len(data)] = data
        self._known[address:address + len(data)] = b"\x01" * len(data)

    def read_bytes(self, address: int, size: int) -> list[int | None]:
        self._span(address, size)
        return [self._data[index] if self._known[index] else None
                for index in range(address, address + size)]

    def read(self, address: int, size: int) -> tuple[int | None, int]:
        values = self.read_bytes(address, size)
        known_mask = sum(255 << (8 * index) for index, value in enumerate(values) if value is not None)
        data = (sum(value << (8 * index) for index, value in enumerate(values))
                if all(value is not None for value in values) else None)
        return data, known_mask

    def _word_span(self, word_address: int, byte_enable: int) -> int:
        _integer("word_address", word_address)
        if type(byte_enable) is not int or byte_enable not in (1, 2, 3):
            raise ValueError("byte_enable must be 1, 2 or 3")
        address = word_address * 2
        self._span(address, 2)
        return address

    def write_word(self, word_address: int, data: int, byte_enable: int) -> None:
        address = self._word_span(word_address, byte_enable)
        _integer("data", data)
        if data > 65535:
            raise ValueError("word data must fit 16 bits")
        for lane in (0, 1):
            if byte_enable & (1 << lane):
                self._data[address + lane] = (data >> (8 * lane)) & 255
                self._known[address + lane] = 1

    def invalidate_word(self, word_address: int, byte_enable: int) -> None:
        address = self._word_span(word_address, byte_enable)
        for lane in (0, 1):
            if byte_enable & (1 << lane):
                self._known[address + lane] = 0


@dataclass(frozen=True)
class _Beat:
    word_address: int
    byte_enable: int
    data: int


class Controller:
    """One-outstanding-request behavioral controller for the proposed x16 path.

    step() records post-edge phase, pins, readiness and response. request_accepted
    and consumed_response are handshake events on that edge. A newly generated
    response can be consumed only on a later edge; accepting a new request on
    the response-consumption edge is deliberately unsupported. time_ns points
    to the next edge. Power/reset inputs are sampled digital assumptions.
    """

    def __init__(self, config: ControllerConfig = ControllerConfig(), memory: NvmArray | None = None):
        if not isinstance(config, ControllerConfig):
            raise ValueError("config must be ControllerConfig")
        if memory is not None and (not isinstance(memory, NvmArray)
                                   or memory.capacity_bytes != config.capacity_bytes):
            raise ValueError("memory must be NvmArray with matching capacity")
        self.config = config
        self.memory = memory if memory is not None else NvmArray(config.capacity_bytes)
        self.phase = "OFF"
        self.time_ns = 0
        self.events: list[ControllerEvent] = []
        self._last_power = False
        self._last_reset = False
        self._remaining = 0
        self._request: BusRequest | None = None
        self._response: Response | None = None
        self._beats: list[_Beat] = []
        self._beat_index = 0
        self._last_write: bool | None = None
        self._read_data = 0
        self._read_known = 0

    @property
    def request_ready(self) -> bool:
        return (self.phase == "IDLE" and self._last_power and not self._last_reset
                and self._response is None)

    @property
    def response(self) -> Response | None:
        return self._response

    @property
    def pins(self) -> Pins:
        if self.phase not in ("READ", "WRITE_PULSE", "WRITE_RECOVERY"):
            return Pins()
        beat = self._beats[self._beat_index]
        write = self.phase != "READ"
        pulse = self.phase == "WRITE_PULSE"
        return Pins(word_address=beat.word_address, ce_n=self.phase == "WRITE_RECOVERY",
                    oe_n=write, we_n=not pulse,
                    lb_n=not bool(beat.byte_enable & 1), ub_n=not bool(beat.byte_enable & 2),
                    data_oe=write, dq_out=beat.data if write else None)

    def _event(self, kind: str, address: int | None = None, byte_enable: int | None = None,
               data: int | None = None, reason: str | None = None) -> None:
        self.events.append(ControllerEvent(self.time_ns, kind, address, byte_enable, data, reason))

    def _error(self, request: BusRequest) -> str | None:
        if type(request.address) is not int or request.address < 0:
            return "invalid_address"
        if type(request.size_bytes) is not int or request.size_bytes not in (1, 2, 4):
            return "invalid_size"
        if type(request.write) is not bool:
            return "invalid_operation"
        if request.address % request.size_bytes:
            return "misaligned_address"
        if request.address + request.size_bytes > self.config.capacity_bytes:
            return "out_of_range"
        if request.write and (type(request.data) is not int or request.data < 0
                              or request.data >= 1 << (request.size_bytes * 8)):
            return "invalid_data"
        return None

    def _accept(self, request: BusRequest) -> None:
        self._request = request
        error = self._error(request)
        self._event("request_accepted", request.address if type(request.address) is int else None,
                    reason=error)
        if error is not None:
            self._response = Response(request.address, request.size_bytes, request.write, None, error, 0)
            self.phase = "RESPONSE"
            self._event("response_generated", reason=error)
            return
        words: dict[int, list[int]] = {}
        for offset in range(request.size_bytes):
            address = request.address + offset
            word, lane = divmod(address, 2)
            mask, data = words.get(word, [0, 0])
            mask |= 1 << lane
            if request.write:
                data |= ((request.data >> (8 * offset)) & 255) << (8 * lane)
            words[word] = [mask, data]
        self._beats = [_Beat(word, mask, data) for word, (mask, data) in words.items()]
        self._beat_index = 0
        self._read_data = self._read_known = 0
        if self._last_write is not None and self._last_write != request.write:
            self.phase = "TURNAROUND"
            self._remaining = _ceil_ticks(self.config.turnaround_ns, self.config.clock_ns)
        else:
            self._begin_word()

    def _begin_word(self) -> None:
        request = self._request
        if request is None:
            raise RuntimeError("word without active request")
        self._last_write = request.write
        self.phase = "WRITE_PULSE" if request.write else "READ"
        self._remaining = self.config.write_pulse_ticks if request.write else self.config.read_ticks
        beat = self._beats[self._beat_index]
        self._event("word_started", beat.word_address * 2, beat.byte_enable,
                    beat.data if request.write else None, self.phase)

    def _complete_word(self) -> None:
        request = self._request
        if request is None:
            raise RuntimeError("word completion without request")
        beat = self._beats[self._beat_index]
        if request.write:
            self.memory.write_word(beat.word_address, beat.data, beat.byte_enable)
            self._event("word_committed", beat.word_address * 2, beat.byte_enable, beat.data)
        else:
            values = self.memory.read_bytes(beat.word_address * 2, 2)
            for lane, value in enumerate(values):
                if beat.byte_enable & (1 << lane) and value is not None:
                    offset = beat.word_address * 2 + lane - request.address
                    self._read_data |= value << (8 * offset)
                    self._read_known |= 255 << (8 * offset)
            self._event("word_sampled", beat.word_address * 2, beat.byte_enable)
        self._beat_index += 1
        if self._beat_index < len(self._beats):
            self._begin_word()
        else:
            full = (1 << (8 * request.size_bytes)) - 1
            known = full if request.write else self._read_known
            error = None if known == full else "unknown_data"
            data = self._read_data if not request.write and error is None else None
            self._response = Response(request.address, request.size_bytes, request.write, data, error, known)
            self.phase = "RESPONSE"
            self._event("response_generated", request.address, reason=error)

    def _abort(self, reason: str) -> None:
        # No attempt is made to choose an old/new/partly programmed bit pattern.
        if self.phase in ("WRITE_PULSE", "WRITE_RECOVERY"):
            beat = self._beats[self._beat_index]
            self.memory.invalidate_word(beat.word_address, beat.byte_enable)
            self._event("word_unknown", beat.word_address * 2, beat.byte_enable, reason=reason)
        if self._response is not None:
            self._event("response_lost", self._response.address, reason=reason)
        elif self._request is not None:
            self._event("request_aborted", reason=reason)
        self._request = self._response = None
        self._beats = []
        self._beat_index = self._read_data = self._read_known = 0
        self._last_write = None

    def step(self, request: BusRequest | None = None, response_ready: bool = True,
             power_good: bool = True, reset: bool = False) -> Tick:
        """Advance one sampled clock edge; media survives reset and power-off."""
        if request is not None and not isinstance(request, BusRequest):
            raise ValueError("request must be BusRequest or None")
        for name, value in (("response_ready", response_ready), ("power_good", power_good), ("reset", reset)):
            _boolean(name, value)
        ready_before = self.request_ready
        accepted = False
        consumed = None
        if not power_good:
            if self.phase != "OFF":
                self._abort("power_loss")
                self._event("power_off")
            self.phase = "OFF"
            self._remaining = 0
        elif reset:
            self._abort("reset")
            self.phase = "STARTUP"
            self._remaining = _ceil_ticks(self.config.startup_ns, self.config.clock_ns)
            self._event("reset")
        elif self.phase == "OFF":
            self.phase = "STARTUP"
            self._remaining = _ceil_ticks(self.config.startup_ns, self.config.clock_ns)
            self._event("startup_started")
        else:
            if self._response is not None and response_ready:
                consumed = self._response
                self._event("response_consumed", consumed.address, reason=consumed.error)
                self._request = self._response = None
                self._beats = []
                self.phase = "IDLE"
            elif self.phase in ("STARTUP", "TURNAROUND", "READ", "WRITE_PULSE", "WRITE_RECOVERY"):
                self._remaining -= 1
                if self._remaining == 0:
                    if self.phase == "STARTUP":
                        self.phase = "IDLE"
                        self._event("startup_complete")
                    elif self.phase == "TURNAROUND":
                        self._begin_word()
                    elif self.phase == "WRITE_PULSE":
                        self.phase = "WRITE_RECOVERY"
                        self._remaining = self.config.write_recovery_ticks
                    else:
                        self._complete_word()
            if request is not None and ready_before:
                self._accept(request)
                accepted = True
        self._last_power, self._last_reset = power_good, reset
        tick = Tick(self.time_ns, self.phase, self.pins, self.request_ready,
                    accepted, self._response, consumed)
        self.time_ns += self.config.clock_ns
        return tick

    def fast_forward_startup(self) -> Tick:
        """Skip only inactive STARTUP clocks, assuming continuous power/no reset.

        This is a simulation optimization, not a sensed supply ramp. No active
        operation, response handshake or possible memory change is skipped.
        """
        if self.phase != "STARTUP" or not self._last_power or self._last_reset:
            raise ValueError("fast-forward requires powered STARTUP with reset released")
        self.time_ns += (self._remaining - 1) * self.config.clock_ns
        self._remaining = 1
        return self.step(response_ready=False)
