# NCARD candidate evaluation: illustrative estimate

**illustrative first-principles estimate; not hardware measurements.** Chip specifications come from the cited catalog; everything
else is an assumption listed below. Vendor tok/s claims are not used.

## Reproduce

```powershell
py -3.11 -m experiments.ncard_candidates --report docs/reports/ncard-candidates.md --json docs/reports/ncard-candidates.json
```

## Assumptions

```json
{
  "context_tokens": 8192,
  "usable_fraction": 0.85,
  "efficiency": 0.6,
  "link_latency_us": 5,
  "assumed_link_gbs": 12.5,
  "parallelism": "tensor",
  "models": {
    "moe-120b": {
      "total_params": 120000000000.0,
      "active_params": 5100000000.0,
      "bytes_per_param": 0.5,
      "layers": 36,
      "hidden": 2880,
      "activation_bytes": 2,
      "kv_bytes_per_token": 73728
    },
    "dense-8b": {
      "total_params": 8000000000.0,
      "active_params": 8000000000.0,
      "bytes_per_param": 0.5,
      "layers": 32,
      "hidden": 4096,
      "activation_bytes": 2,
      "kv_bytes_per_token": 131072
    },
    "dense-70b": {
      "total_params": 70000000000.0,
      "active_params": 70000000000.0,
      "bytes_per_param": 0.5,
      "layers": 80,
      "hidden": 8192,
      "activation_bytes": 2,
      "kv_bytes_per_token": 327680
    }
  }
}
```

## moe-120b

| Candidate | BW GB/s | Mem GB | Cards | tok/s | Comm % | Total $ | $ per tok/s | Total W | Flags |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Apple M5 Ultra (reference) | 1200 | 512 | 1 | 228.3 | 0.0 | unknown | unknown | unknown | price unknown |
| Tenstorrent Wormhole n300 (2 chips) | 576 | 24 | 3 | 222.0 | 32.5 | 4,197 | 19 | 900 |  |
| Tenstorrent Blackhole p150a | 512 | 32 | 3 | 205.4 | 29.7 | 4,197 | 20 | 900 |  |
| Tenstorrent Blackhole p100a | 448 | 28 | 3 | 185.3 | 27.5 | 2,997 | 16 | 900 | assumed add-in NIC |
| Apple M3 Ultra (reference) | 819.2 | 512 | 1 | 155.8 | 0.0 | unknown | unknown | unknown | price unknown |
| Tenstorrent Wormhole n150 | 288 | 12 | 6 | 149.9 | 54.4 | 5,994 | 40 | 960 |  |
| Axelera Europa (1-chip card) | 200 | 16 | 5 | 122.1 | 35.8 | unknown | unknown | 225 | assumed add-in NIC, price unknown |
| Qualcomm Cloud AI 100 Ultra | 548 | 128 | 1 | 104.2 | 0.0 | unknown | unknown | 150 | price unknown |
| NVIDIA Jetson AGX Thor T4000 | 273 | 64 | 2 | 95.4 | 8.1 | 5,998 | 63 | 140 |  |
| Qualcomm Snapdragon X2 Elite Extreme | 228 | 48 | 2 | 81.4 | 6.1 | unknown | unknown | unknown | assumed add-in NIC, price unknown |
| NVIDIA Jetson Orin NX 16GB | 102.4 | 16 | 5 | 75.8 | 22.2 | 4,995 | 66 | 200 | assumed add-in NIC |
| NVIDIA Jetson AGX Orin 64GB | 204.8 | 64 | 2 | 73.6 | 5.5 | 5,998 | 81 | 120 | assumed add-in NIC |
| NVIDIA RTX Spark / N1X (desktop) | 288 | 128 | 1 | 54.8 | 0.0 | unknown | unknown | 140 | price unknown |
| NVIDIA Jetson AGX Thor T5000 | 273 | 128 | 1 | 51.9 | 0.0 | 4,999 | 96 | 130 |  |
| NVIDIA GB10 (DGX Spark) | 273 | 128 | 1 | 51.9 | 0.0 | 6,950 | 134 | 140 |  |
| AMD Ryzen AI Max+ PRO 495 (Gorgon Halo) | 273 | 192 | 1 | 51.9 | 0.0 | unknown | unknown | 120 | price unknown |
| ASUS Ascent GX10 (GB10 OEM) | 273 | 128 | 1 | 51.9 | 0.0 | unknown | unknown | 140 | price unknown |
| AMD Ryzen AI Max+ 395 (Strix Halo) | 256 | 128 | 1 | 48.7 | 0.0 | 4,000 | 82 | 120 |  |
| CIX P1 (Radxa Orion O6, 64 GB) | 100 | 64 | 2 | 37.0 | 2.8 | 898 | 24 | 56 | assumed add-in NIC |
| MediaTek Genio Pro 5100 | 68.3 | 30 | 3 | 36.8 | 5.5 | unknown | unknown | unknown | assumed add-in NIC, price unknown |
| Intel Core Ultra X9 388H (Panther Lake) | 153.6 | 96 | 1 | 29.2 | 0.0 | unknown | unknown | 80 | price unknown |
| Rockchip RK3588 | | | | | | | | | skipped: bandwidth or capacity unknown |
| Qualcomm Dragonwing IQ-9075 | | | | | | | | | skipped: bandwidth or capacity unknown |
| Tiiny AI Pocket Lab (reference) | | | | | | | | | skipped: bandwidth or capacity unknown |
| Axelera Metis (PCIe) | | | | | | | | | skipped: bandwidth or capacity unknown |
| DEEPX DX-M2 | | | | | | | | | skipped: bandwidth or capacity unknown |
| Hailo-10H (M.2) | | | | | | | | | skipped: bandwidth or capacity unknown |
| Intel Crescent Island | | | | | | | | | skipped: bandwidth or capacity unknown |

## dense-8b

| Candidate | BW GB/s | Mem GB | Cards | tok/s | Comm % | Total $ | $ per tok/s | Total W | Flags |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Apple M5 Ultra (reference) | 1200 | 512 | 1 | 141.9 | 0.0 | unknown | unknown | unknown | price unknown |
| Apple M3 Ultra (reference) | 819.2 | 512 | 1 | 96.9 | 0.0 | unknown | unknown | unknown | price unknown |
| Tenstorrent Wormhole n300 (2 chips) | 576 | 24 | 1 | 68.1 | 0.0 | 1,399 | 21 | 300 |  |
| Qualcomm Cloud AI 100 Ultra | 548 | 128 | 1 | 64.8 | 0.0 | unknown | unknown | 150 | price unknown |
| Tenstorrent Blackhole p150a | 512 | 32 | 1 | 60.5 | 0.0 | 1,399 | 23 | 300 |  |
| Tenstorrent Blackhole p100a | 448 | 28 | 1 | 53.0 | 0.0 | 999 | 19 | 300 |  |
| NVIDIA RTX Spark / N1X (desktop) | 288 | 128 | 1 | 34.1 | 0.0 | unknown | unknown | 140 | price unknown |
| Tenstorrent Wormhole n150 | 288 | 12 | 1 | 34.1 | 0.0 | 999 | 29 | 160 |  |
| NVIDIA Jetson AGX Thor T5000 | 273 | 128 | 1 | 32.3 | 0.0 | 4,999 | 155 | 130 |  |
| NVIDIA Jetson AGX Thor T4000 | 273 | 64 | 1 | 32.3 | 0.0 | 2,999 | 93 | 70 |  |
| NVIDIA GB10 (DGX Spark) | 273 | 128 | 1 | 32.3 | 0.0 | 6,950 | 215 | 140 |  |
| AMD Ryzen AI Max+ PRO 495 (Gorgon Halo) | 273 | 192 | 1 | 32.3 | 0.0 | unknown | unknown | 120 | price unknown |
| ASUS Ascent GX10 (GB10 OEM) | 273 | 128 | 1 | 32.3 | 0.0 | unknown | unknown | 140 | price unknown |
| AMD Ryzen AI Max+ 395 (Strix Halo) | 256 | 128 | 1 | 30.3 | 0.0 | 4,000 | 132 | 120 |  |
| Qualcomm Snapdragon X2 Elite Extreme | 228 | 48 | 1 | 27.0 | 0.0 | unknown | unknown | unknown | price unknown |
| NVIDIA Jetson AGX Orin 64GB | 204.8 | 64 | 1 | 24.2 | 0.0 | 2,999 | 124 | 60 |  |
| Axelera Europa (1-chip card) | 200 | 16 | 1 | 23.7 | 0.0 | unknown | unknown | 45 | price unknown |
| Intel Core Ultra X9 388H (Panther Lake) | 153.6 | 96 | 1 | 18.2 | 0.0 | unknown | unknown | 80 | price unknown |
| NVIDIA Jetson Orin NX 16GB | 102.4 | 16 | 1 | 12.1 | 0.0 | 999 | 82 | 40 |  |
| CIX P1 (Radxa Orion O6, 64 GB) | 100 | 64 | 1 | 11.8 | 0.0 | 449 | 38 | 28 |  |
| MediaTek Genio Pro 5100 | 68.3 | 30 | 1 | 8.1 | 0.0 | unknown | unknown | unknown | price unknown |
| Rockchip RK3588 | | | | | | | | | skipped: bandwidth or capacity unknown |
| Qualcomm Dragonwing IQ-9075 | | | | | | | | | skipped: bandwidth or capacity unknown |
| Tiiny AI Pocket Lab (reference) | | | | | | | | | skipped: bandwidth or capacity unknown |
| Axelera Metis (PCIe) | | | | | | | | | skipped: bandwidth or capacity unknown |
| DEEPX DX-M2 | | | | | | | | | skipped: bandwidth or capacity unknown |
| Hailo-10H (M.2) | | | | | | | | | skipped: bandwidth or capacity unknown |
| Intel Crescent Island | | | | | | | | | skipped: bandwidth or capacity unknown |

## dense-70b

| Candidate | BW GB/s | Mem GB | Cards | tok/s | Comm % | Total $ | $ per tok/s | Total W | Flags |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Apple M5 Ultra (reference) | 1200 | 512 | 1 | 19.1 | 0.0 | unknown | unknown | unknown | price unknown |
| Tenstorrent Wormhole n300 (2 chips) | 576 | 24 | 2 | 17.8 | 3.0 | 2,798 | 157 | 600 |  |
| Tenstorrent Wormhole n150 | 288 | 12 | 4 | 16.8 | 8.3 | 3,996 | 238 | 640 |  |
| Tenstorrent Blackhole p150a | 512 | 32 | 2 | 15.9 | 2.6 | 2,798 | 176 | 600 |  |
| Tenstorrent Blackhole p100a | 448 | 28 | 2 | 13.9 | 2.5 | 1,998 | 144 | 600 | assumed add-in NIC |
| Apple M3 Ultra (reference) | 819.2 | 512 | 1 | 13.0 | 0.0 | unknown | unknown | unknown | price unknown |
| Axelera Europa (1-chip card) | 200 | 16 | 3 | 9.2 | 3.2 | unknown | unknown | 135 | assumed add-in NIC, price unknown |
| Qualcomm Cloud AI 100 Ultra | 548 | 128 | 1 | 8.7 | 0.0 | unknown | unknown | 150 | price unknown |
| NVIDIA Jetson Orin NX 16GB | 102.4 | 16 | 3 | 4.8 | 1.7 | 2,997 | 623 | 120 | assumed add-in NIC |
| NVIDIA RTX Spark / N1X (desktop) | 288 | 128 | 1 | 4.6 | 0.0 | unknown | unknown | 140 | price unknown |
| NVIDIA Jetson AGX Thor T5000 | 273 | 128 | 1 | 4.3 | 0.0 | 4,999 | 1,150 | 130 |  |
| NVIDIA Jetson AGX Thor T4000 | 273 | 64 | 1 | 4.3 | 0.0 | 2,999 | 690 | 70 |  |
| NVIDIA GB10 (DGX Spark) | 273 | 128 | 1 | 4.3 | 0.0 | 6,950 | 1,599 | 140 |  |
| AMD Ryzen AI Max+ PRO 495 (Gorgon Halo) | 273 | 192 | 1 | 4.3 | 0.0 | unknown | unknown | 120 | price unknown |
| ASUS Ascent GX10 (GB10 OEM) | 273 | 128 | 1 | 4.3 | 0.0 | unknown | unknown | 140 | price unknown |
| AMD Ryzen AI Max+ 395 (Strix Halo) | 256 | 128 | 1 | 4.1 | 0.0 | 4,000 | 981 | 120 |  |
| Qualcomm Snapdragon X2 Elite Extreme | 228 | 48 | 1 | 3.6 | 0.0 | unknown | unknown | unknown | price unknown |
| NVIDIA Jetson AGX Orin 64GB | 204.8 | 64 | 1 | 3.3 | 0.0 | 2,999 | 920 | 60 |  |
| Intel Core Ultra X9 388H (Panther Lake) | 153.6 | 96 | 1 | 2.4 | 0.0 | unknown | unknown | 80 | price unknown |
| MediaTek Genio Pro 5100 | 68.3 | 30 | 2 | 2.2 | 0.4 | unknown | unknown | unknown | assumed add-in NIC, price unknown |
| CIX P1 (Radxa Orion O6, 64 GB) | 100 | 64 | 1 | 1.6 | 0.0 | 449 | 282 | 28 |  |
| Rockchip RK3588 | | | | | | | | | skipped: bandwidth or capacity unknown |
| Qualcomm Dragonwing IQ-9075 | | | | | | | | | skipped: bandwidth or capacity unknown |
| Tiiny AI Pocket Lab (reference) | | | | | | | | | skipped: bandwidth or capacity unknown |
| Axelera Metis (PCIe) | | | | | | | | | skipped: bandwidth or capacity unknown |
| DEEPX DX-M2 | | | | | | | | | skipped: bandwidth or capacity unknown |
| Hailo-10H (M.2) | | | | | | | | | skipped: bandwidth or capacity unknown |
| Intel Crescent Island | | | | | | | | | skipped: bandwidth or capacity unknown |
