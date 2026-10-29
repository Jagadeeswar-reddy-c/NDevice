# NCARD multi-card decode scaling: illustrative estimate

**First-principles calculation only. No vendor specifications or measurements.**
Every card, link and model value below is a CLI assumption. The default model
shape resembles a 120B mixture-of-experts model with 5.1B active parameters
at 4-bit, 36 layers and hidden size 2,880. Verify these against the actual
model card before relying on them.

## Reproduce

```powershell
py -3.11 -m simulator.ncard --link-latency-us 300 --context-tokens 256,65536
py -3.11 -m simulator.ncard --link-latency-us 5   --context-tokens 256,65536
py -3.11 -m simulator.ncard --link-latency-us 1   --context-tokens 256,65536
py -3.11 -m simulator.ncard --parallelism pipeline --context-tokens 256,65536
py -3.11 -m simulator.ncard --weight-gbs 25 --overlap-tiers --context-tokens 256
```

Defaults: a hypothetical card with a 200 GB/s peak weight tier and KV tier at
60% efficiency, 64 GB weight capacity and 16 GB KV capacity. The link carries
10 GB/s of payload; one-way latency varies by run.

## Results: tensor parallel, tok/s

| Cards | TCP-class 300 µs, 256 ctx | 5 µs, 256 ctx | 5 µs, 65K ctx | 1 µs, 256 ctx | 1 µs, 65K ctx |
|---:|---:|---:|---:|---:|---:|
| 1 | 46.7 | 46.7 | 16.3 | 46.7 | 16.3 |
| 2 | 18.5 | 87.2 | 31.7 | 91.8 | 32.3 |
| 4 | 7.4 | 132.0 | 56.8 | 171.1 | 63.0 |
| 8 | 3.3 | 128.4 | 78.1 | 266.2 | 114.0 |

At 300 µs, 8 cards spend 99% of each token waiting on the link. At 5 µs,
scaling stalls between 4 and 8 cards at short context. At 1 µs, it continues.

## Other runs

- **Pipeline (5 µs, ring):** about 46.7 tok/s at any card count. Pipeline estimates include returning the sampled token to the first card. Each card holds less
  of the model, but one stream still visits every card in turn.
- **NVM weight tier at 25 GB/s, overlapped with the KV tier:** 5.9 / 11.7 /
  22.4 / 37.9 tok/s for 1 / 2 / 4 / 8 cards at 256 tokens of context.

## Limits

The model covers single-stream decode only: no prefill, batching, compute
limits, MoE routing imbalance, sliding-window attention or software overhead.
Ring all-reduce is idealized. The results do not predict any real device.
