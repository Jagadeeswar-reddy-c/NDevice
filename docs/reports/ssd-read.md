# Measured SSD random reads of expert-sized chunks

**These are measurements of this PC's drives, not of an NCARD device.** The
run happened 2026-10-29 with `tools/ssd_read_bench.py`: Windows unbuffered
reads (`FILE_FLAG_NO_BUFFERING`), random aligned offsets in an 8 GB
incompressible test file, and 300 reads per thread. Raw results are in
[ssd-read-nvme-c.json](ssd-read-nvme-c.json) and
[ssd-read-sata-l.json](ssd-read-sata-l.json).

## Drives

- **C:** Samsung MZVLB1T0HALR, NVMe (a PCIe 3.0 x4 class drive).
- **L:** Crucial CT480BX500SSD1, SATA.

## NVMe (C:), GB/s (p50 latency)

| Block | 1 thread | 4 threads | 8 threads | 16 threads |
|---:|---:|---:|---:|---:|
| 1 MB | 0.70* (0.48 ms) | 3.35 (1.2 ms) | 3.36 (2.5 ms) | 3.32 (5.0 ms) |
| 4 MB | 2.64–2.90 (1.4–1.5 ms) | 3.37 (4.9 ms) | 3.38 (9.8 ms) | 3.39 (19.5 ms) |
| 16 MB | 3.05 (5.2 ms) | 3.42 (19.4 ms) | 3.43 (38.8 ms) | 3.40 (77.9 ms) |

\* The first run right after the test file was written gave 0.43 GB/s; the
drive was probably still flushing that write. The cell shown is a separate
recheck with a fresh 4 GB file. Single-threaded 1 MB reads stay weak.

## SATA (L:), GB/s

| Block | 1 thread | 4 threads |
|---:|---:|---:|
| 4 MB | 0.38 | 0.52 |
| 16 MB | 0.53 | 0.54 |

## Findings

- **Expert-sized random reads (4–16 MB) run close to the drive's limit,**
  about 3.4 GB/s on this PCIe 3.0 drive, even with only 1–4 reads in flight.
  Random access is not a penalty at this chunk size.
- **Small single reads are inefficient.** Offload software should read at
  least about 4 MB per request or keep several requests in flight.
- **SATA (about 0.54 GB/s) is unsuitable** for flash offload.
- **Not measured:** PCIe 4.0 drives, which vendors specify at about 7 GB/s.
  The v1 estimates' 6 GB/s per Gen4 drive is still an assumption, as are
  multi-drive striping and the CIX P1's own PCIe/NVMe throughput.
