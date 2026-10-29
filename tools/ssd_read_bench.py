"""Measure random read throughput of expert-sized chunks from an SSD (ADR 0014).

Flash expert offload reads whole experts (several MB each) at random offsets,
often several at once (top-k experts per layer). This tool creates a test file,
then reads aligned blocks at deterministic pseudo-random offsets with N
parallel threads, bypassing the OS file cache, and reports GB/s and per-read
latency.

Windows only: it uses CreateFileW with FILE_FLAG_NO_BUFFERING through ctypes
(standard library). Results describe the tested drive only, not an NCARD
device. Use a drive with enough free space; the test file is deleted unless
--keep-file is given.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import statistics
import sys
import threading
import time
from pathlib import Path

ALIGN = 4096
MB = 1024 * 1024


def offsets(file_bytes: int, block_bytes: int, count: int, seed: int) -> list[int]:
    """Deterministic, block-aligned random offsets that fit inside the file. Pure, testable."""
    if block_bytes % ALIGN or block_bytes <= 0:
        raise ValueError("block size must be a positive multiple of 4096")
    slots = file_bytes // block_bytes
    if slots < 1:
        raise ValueError("file is smaller than one block")
    rng = random.Random(seed)
    return [rng.randrange(slots) * block_bytes for _ in range(count)]


def summarize(block_bytes: int, threads: int, latencies_s: list[float], wall_s: float) -> dict:
    """Throughput and latency percentiles for one run. Pure, testable."""
    if not latencies_s or wall_s <= 0:
        raise ValueError("need at least one read and positive wall time")
    ordered = sorted(latencies_s)

    def pct(p: float) -> float:
        return ordered[min(len(ordered) - 1, int(p * len(ordered)))]

    return dict(block_mb=block_bytes / MB, threads=threads, reads=len(ordered),
                gb_per_s=len(ordered) * block_bytes / wall_s / 1e9,
                latency_ms_p50=pct(0.5) * 1e3, latency_ms_p99=pct(0.99) * 1e3,
                latency_ms_mean=statistics.fmean(ordered) * 1e3)


def _windows_reader():
    import ctypes
    from ctypes import wintypes
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                     wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel32.VirtualAlloc.restype = ctypes.c_void_p
    kernel32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
    kernel32.VirtualFree.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD]

    class OVERLAPPED(ctypes.Structure):
        _fields_ = [("Internal", ctypes.c_void_p), ("InternalHigh", ctypes.c_void_p),
                    ("Offset", wintypes.DWORD), ("OffsetHigh", wintypes.DWORD), ("hEvent", wintypes.HANDLE)]

    kernel32.ReadFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
                                  ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(OVERLAPPED)]
    GENERIC_READ, SHARE_READ, OPEN_EXISTING = 0x80000000, 0x1, 3
    NO_BUFFERING, WRITE_THROUGH, INVALID = 0x20000000, 0x80000000, ctypes.c_void_p(-1).value

    def read_all(path: Path, block: int, offs: list[int]) -> list[float]:
        handle = kernel32.CreateFileW(str(path), GENERIC_READ, SHARE_READ, None, OPEN_EXISTING,
                                      NO_BUFFERING | WRITE_THROUGH, None)
        if handle in (None, INVALID):
            raise OSError(ctypes.get_last_error(), "CreateFileW failed")
        buffer = kernel32.VirtualAlloc(None, block, 0x3000, 0x04)  # page-aligned
        done, times = wintypes.DWORD(), []
        try:
            for off in offs:
                ov = OVERLAPPED(Offset=off & 0xFFFFFFFF, OffsetHigh=off >> 32)
                start = time.perf_counter()
                if not kernel32.ReadFile(handle, buffer, block, ctypes.byref(done), ctypes.byref(ov)):
                    raise OSError(ctypes.get_last_error(), "ReadFile failed")
                times.append(time.perf_counter() - start)
                if done.value != block:
                    raise OSError("short read")
        finally:
            kernel32.VirtualFree(buffer, 0, 0x8000)
            kernel32.CloseHandle(handle)
        return times

    return read_all


def create_file(path: Path, size_bytes: int) -> None:
    chunk = os.urandom(64 * MB)  # incompressible data
    with path.open("wb") as handle:
        written = 0
        while written < size_bytes:
            piece = chunk[: min(len(chunk), size_bytes - written)]
            handle.write(piece)
            written += len(piece)
        handle.flush()
        os.fsync(handle.fileno())


def _ints(text: str) -> list[int]:
    return [int(item) for item in text.split(",")]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", type=Path, nargs="+", required=True,
                        help="directory on each drive to test; several directories = reads striped across "
                             "drives, threads spread round-robin (thread i reads drive i mod N)")
    parser.add_argument("--file-gb", type=float, default=8)
    parser.add_argument("--block-mb", type=_ints, default=[1, 4, 16])
    parser.add_argument("--threads", type=_ints, default=[1, 4, 8])
    parser.add_argument("--reads", type=int, default=400, help="reads per thread per run")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--keep-file", action="store_true")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    if sys.platform != "win32":
        parser.error("this tool currently supports Windows unbuffered I/O only")
    read_all = _windows_reader()
    paths = [directory / "ncard-ssd-test.bin" for directory in args.dir]
    if len({p.resolve().drive.upper() for p in paths}) != len(paths):
        parser.error("give one directory per distinct drive")
    size = int(args.file_gb * 1e9) // ALIGN * ALIGN
    for path in paths:
        print(f"creating {size / 1e9:.1f} GB test file at {path} ...", flush=True)
        create_file(path, size)
    results = []
    try:
        for block_mb in args.block_mb:
            block = block_mb * MB
            for threads in args.threads:
                per_thread = [offsets(size, block, args.reads, args.seed * 1000 + i) for i in range(threads)]
                latencies: list[list[float]] = [[] for _ in range(threads)]
                errors: list[BaseException] = []

                def work(i: int) -> None:
                    try:
                        latencies[i] = read_all(paths[i % len(paths)], block, per_thread[i])
                    except BaseException as exc:  # surfaced after join
                        errors.append(exc)

                workers = [threading.Thread(target=work, args=(i,)) for i in range(threads)]
                start = time.perf_counter()
                for w in workers:
                    w.start()
                for w in workers:
                    w.join()
                wall = time.perf_counter() - start
                if errors:
                    raise errors[0]
                r = summarize(block, threads, [t for ts in latencies for t in ts], wall)
                r["drives"] = len(paths)
                results.append(r)
                print(f"block {block_mb:>3} MB  threads {threads:>2}: {r['gb_per_s']:6.2f} GB/s  "
                      f"p50 {r['latency_ms_p50']:7.2f} ms  p99 {r['latency_ms_p99']:7.2f} ms", flush=True)
    finally:
        if not args.keep_file:
            for path in paths:
                path.unlink(missing_ok=True)
    if args.json:
        args.json.write_text(json.dumps(dict(classification="measured on the tested drive(s) only",
                                             drives=[str(d) for d in args.dir],
                                             file_gb=size / 1e9, reads_per_thread=args.reads,
                                             seed=args.seed, results=results), indent=2) + "\n",
                             encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
