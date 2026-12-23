# Where the speedup comes from

Historical data from revision `cd44687` with precomputed ranks. See the [package measurements](../BENCHMARKS.md) for the runtime-loaded version.

For each document, seven Python calls return the same list of token IDs. The first call uses OpenAI tiktoken. The second calls GitHub's tokenizer through a thin PyO3 wrapper. Each subsequent step changes the implementation while keeping the API fixed.

| Path | Change in this step | vs previous | vs tiktoken |
| --- | --- | ---: | ---: |
| tiktoken | OpenAI 0.14.0, encode_ordinary | — | 1.00× |
| adapter | GitHub bpe-openai 0.3.3, same vocabulary | 1.42× | 1.42× |
| reserved | Reserve output capacity and extend the vector in a loop | 1.01× | 1.43× |
| scanner | Switch from regex splitting to a [byte and Unicode scanner](../src/scan.rs) | 1.24× | 1.77× |
| index | [Look up whole pieces](../src/engine.rs) and handle two-byte misses directly | **2.37×** | 4.21× |
| reuse | Reuse repeated BPE results within a single call from 1 KiB | 1.13× | 4.75× |
| pool | Reuse immutable Python integers in a fresh [result list](../src/lib.rs) | 1.36× | **6.46×** |

**The full path was 4.55× faster than the thin GitHub adapter** in this run. The whole-piece index made the largest difference. For instance, if a piece is already one token, a verified match returns its ID without a search for a valid sequence of merges. The lookup compares bytes after hashing. Only pieces that fail the fast checks reach GitHub's backtracking encoder.

## Workload trade-offs

- The index improved all 21 cells, with geometric means of 3.44× on Python, 3.53× on TypeScript and 1.08× on mixed Unicode relative to the preceding scanner stage.
- Reuse improved the geometric mean by 1.20× on the 14 cells with large documents. It cost about 3–6% on the large Python, TypeScript and Markdown cases. The small inputs do not use the table. Small differences there show timing noise and code layout effects.
- Reserving capacity and changing the output loop had little net effect. Ten of 21 cells ran slightly slower.
- The integer pool retains Python objects for the lifetime of the encoder. It reduces per-call allocation at the cost of startup work and memory.

## Reproduce

After [building locally](../CONTRIBUTING.md#build-locally), use a separate build with the optional intermediate methods.

```sh
maturin develop --release --locked --features bench-stages
python -m pytest -q tests/test_stages.py
python bench/stages.py measurements/stages.json
maturin develop --release --locked
```

[Raw timings](results/m3-pro/stages.json) · [Benchmark script](stages.py) · [Primary comparison](../BENCHMARKS.md)

Apple M3 Pro, CPython 3.13.2, one thread, same 1,036 synthetic inputs as the primary runs. Each cell has 14 rounds. Every method visits every position once in each direction. All variants use equal iteration counts within a cell, calibrated for about 8 ms on the last variant. Every ID is checked before timing. Each row in `ns` stores total nanoseconds for each variant in the order listed in `names`.

Each comparison takes the median of paired ratios within each cell, then the geometric mean over equally weighted cells. The columns use direct comparisons. Ratios depend on the order in which changes were introduced, and multiplying the rounded values will not recover the total. The two longer primary runs measured the ordinary build against tiktoken alone. They yielded 6.93× combined. This shorter, instrumented run accounts for the individual changes separately.
