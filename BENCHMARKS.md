# Encoding benchmark

## Installable wheel

The stable-ABI extension loads the official vocabulary at runtime. On an Apple M3 Pro with CPython 3.13.2, it returned the same IDs as tiktoken 0.14.0 on all inputs below. Both methods return a Python list. The [harness](bench/run.py) checks ordinary and default encoding on marker-free text before timing. These shorter tests use 15 alternating pairs per cell, a 10 ms calibration target and a geometric mean of the per-cell median speed ratios.

| Comparison | Geometric mean | Cells faster |
| --- | ---: | ---: |
| [encode, synthetic seed 20261223](bench/results/m3-pro/pkg-encode.json) | 5.52× | 21/21 |
| [encode, CPython 3.13.2 files](bench/results/m3-pro/pkg-real.json) | 5.80× | 4/4 |

[Startup with ranks cached](bench/results/m3-pro/pkg-cold.json), median of nine processes per implementation. Import through first ordinary encoding took 517.5 ms versus 118.3 ms for tiktoken. Peak RSS at that point was 171.3 versus 98.9 MiB. The native index is built once per process. Short-lived tasks can be slower overall. See [Measure speed](#measure-speed) for the commands.

The [README chart](bench/results/m3-pro/encode.svg) shows the geometric mean of each encoder's median MB/s across the three document sizes per category, rounded to the nearest MB/s. The 5.52× figure uses paired timing ratios across all 21 cases, so it cannot be recovered by dividing rounded bar labels. Run `python bench/plot.py` to regenerate the chart from the [saved timings](bench/results/m3-pro/pkg-encode.json).

## Historical prototype with embedded ranks

The remaining measurements and chart describe revision `4cbf2e8`, which embedded a precomputed index and used a Python-version-specific extension. They do not measure the installable stable-ABI wheel.

On one Apple M3 Pro, krok-token 0.1.0 returned a Python list of token IDs **6.93× faster** than OpenAI tiktoken 0.14.0 across the synthetic matrix. Combined cell speedups ranged from 2.60× to 10.69×. Both implementations used `o200k_base` and `encode_ordinary`. The two runs used fresh Python processes and the same 1,036 documents in opposite cell order.

![Speed ratios on Apple M3 Pro](bench/results/m3-pro/speed.svg)

## What was measured

- macOS on Apple M3 Pro, 18 GB unified memory, CPython 3.13.2, Rust 1.100.1, PyO3 0.27.2, release build with thin LTO. Both paths use one thread. Timings include Python call overhead and materialization and disposal of the result list.
- The [generator](bench/corpora.py) uses seed 86333 after development on seed 43201. The text categories sample small word lists. The code, JSON and Markdown categories use templates with varied field names, numbers and identifiers. The mixed sample contains repeated Unicode sequences. Labels indicate target UTF-8 bytes per document. Within each category the three sizes have 128, 16 and 4 documents respectively.
- Both implementations see the same Python strings. The harness compares every token ID and the separate count before timing. A mismatch aborts the run. The same corpus is traversed repeatedly after warmup. No tokenized input is cached across calls. Repeated pieces **within** long documents benefit from the local reuse table, so results depend on repetition.
- Each cell uses 15 paired series with alternating call order and equal iteration counts within a pair. The target for the faster side is 100 ms. The shortest measured series was 98.4 ms. No samples were dropped. Loading, data generation, and correctness checks are outside the timer.
- For each pair we divide OpenAI time by krok-token time. The median of those ratios is the cell speedup. Each cell has the same weight in the geometric mean. Run A was **6.95× (6.93–6.97×)** and run B was **6.91× (6.87–6.95×)**. The intervals are 95% paired bootstrap estimates from 5,000 resamples within cells. They describe timing variability on these inputs. Changing hardware or workload can change the ranking.

Some individual series fell slightly short of the target. An [independent repeat](bench/results/m3-pro/supplement.json) of every affected cell with a longer loop produced Markdown (64 KiB, 8.35×), English (4 KiB, 6.48×). The original series remain in the headline numbers. Run `python bench/confirm.py bench/results/m3-pro/openai-a.json bench/results/m3-pro/openai-b.json` for this sensitivity check.

## Throughput and dispersion

Each run checked all 668,057 token IDs across 2,410,891 UTF-8 bytes before timing. Rates use decimal megabytes and millions of tokens per second. MAD is the median absolute deviation of the paired speed ratios. The median of ratios can differ from the ratio of the two median rates.

<details><summary>Run A · all 21 cases</summary>

| Input | Size | OpenAI MB/s | krok MB/s | OpenAI Mtok/s | krok Mtok/s | Speedup | MAD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| English | 128 B | 37.8 | 266.9 | 9.35 | 65.95 | 7.06× | 0.034× |
| English | 4 KiB | 44.0 | 287.4 | 10.59 | 69.23 | 6.60× | 0.106× |
| English | 64 KiB | 44.4 | 220.9 | 10.69 | 53.13 | 4.98× | 0.022× |
| JSON | 128 B | 28.8 | 180.0 | 8.99 | 56.12 | 6.24× | 0.035× |
| JSON | 4 KiB | 30.5 | 268.0 | 9.21 | 80.91 | 8.84× | 0.130× |
| JSON | 64 KiB | 31.1 | 287.6 | 9.37 | 86.63 | 9.24× | 0.075× |
| Markdown | 128 B | 30.0 | 261.5 | 8.61 | 75.02 | 8.75× | 0.129× |
| Markdown | 4 KiB | 32.4 | 298.2 | 9.30 | 85.58 | 9.26× | 0.097× |
| Markdown | 64 KiB | 32.7 | 271.7 | 9.42 | 78.16 | 8.35× | 0.098× |
| Python | 128 B | 24.0 | 238.0 | 8.16 | 80.80 | 9.91× | 0.056× |
| Python | 4 KiB | 26.1 | 277.0 | 8.83 | 93.80 | 10.63× | 0.058× |
| Python | 64 KiB | 26.4 | 286.1 | 8.85 | 95.88 | 10.85× | 0.135× |
| Russian | 128 B | 34.0 | 91.3 | 5.57 | 14.98 | 2.69× | 0.013× |
| Russian | 4 KiB | 40.6 | 200.2 | 6.13 | 30.19 | 4.93× | 0.009× |
| Russian | 64 KiB | 41.4 | 270.2 | 6.25 | 40.76 | 6.52× | 0.019× |
| TypeScript | 128 B | 28.7 | 271.9 | 8.47 | 80.41 | 9.51× | 0.082× |
| TypeScript | 4 KiB | 31.1 | 308.7 | 9.16 | 90.93 | 9.93× | 0.099× |
| TypeScript | 64 KiB | 31.5 | 314.8 | 9.17 | 91.57 | 9.99× | 0.082× |
| Unicode | 128 B | 25.6 | 66.1 | 8.46 | 21.82 | 2.60× | 0.012× |
| Unicode | 4 KiB | 27.9 | 134.3 | 9.21 | 44.31 | 4.80× | 0.068× |
| Unicode | 64 KiB | 28.4 | 149.6 | 9.39 | 49.46 | 5.25× | 0.084× |

</details>

<details><summary>Run B · all 21 cases</summary>

| Input | Size | OpenAI MB/s | krok MB/s | OpenAI Mtok/s | krok Mtok/s | Speedup | MAD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| English | 128 B | 37.1 | 260.2 | 9.17 | 64.28 | 7.01× | 0.132× |
| English | 4 KiB | 42.0 | 258.9 | 10.11 | 62.36 | 6.30× | 0.228× |
| English | 64 KiB | 43.7 | 229.0 | 10.52 | 55.08 | 5.24× | 0.043× |
| JSON | 128 B | 28.6 | 177.9 | 8.92 | 55.47 | 6.22× | 0.122× |
| JSON | 4 KiB | 28.7 | 260.1 | 8.67 | 78.53 | 9.05× | 0.315× |
| JSON | 64 KiB | 30.5 | 286.7 | 9.19 | 86.36 | 9.30× | 0.175× |
| Markdown | 128 B | 30.2 | 256.1 | 8.66 | 73.48 | 8.50× | 0.202× |
| Markdown | 4 KiB | 31.9 | 293.9 | 9.17 | 84.35 | 9.19× | 0.165× |
| Markdown | 64 KiB | 31.1 | 254.8 | 8.94 | 73.29 | 8.25× | 0.337× |
| Python | 128 B | 23.3 | 232.3 | 7.91 | 78.87 | 9.90× | 0.352× |
| Python | 4 KiB | 25.1 | 257.5 | 8.51 | 87.19 | 10.22× | 0.166× |
| Python | 64 KiB | 26.0 | 276.0 | 8.73 | 92.50 | 10.53× | 0.281× |
| Russian | 128 B | 32.0 | 85.9 | 5.25 | 14.10 | 2.68× | 0.085× |
| Russian | 4 KiB | 40.1 | 194.1 | 6.04 | 29.26 | 4.87× | 0.109× |
| Russian | 64 KiB | 41.8 | 269.8 | 6.30 | 40.69 | 6.45× | 0.035× |
| TypeScript | 128 B | 28.2 | 266.2 | 8.34 | 78.71 | 9.58× | 0.306× |
| TypeScript | 4 KiB | 30.1 | 301.2 | 8.88 | 88.72 | 9.97× | 0.304× |
| TypeScript | 64 KiB | 31.5 | 311.7 | 9.15 | 90.66 | 9.91× | 0.104× |
| Unicode | 128 B | 25.5 | 66.4 | 8.42 | 21.92 | 2.59× | 0.031× |
| Unicode | 4 KiB | 29.1 | 136.1 | 9.59 | 44.92 | 4.72× | 0.153× |
| Unicode | 64 KiB | 29.1 | 152.3 | 9.61 | 50.36 | 5.27× | 0.052× |

</details>

## Separate check on installed CPython files

These four files come from the standard library in the local CPython 3.13.2 installation. The measurements below use the same timing method, one run, with each complete file as a document. The [raw report](bench/results/m3-pro/cpython.json) includes exact digests. Source files are read locally and are not redistributed.

| File | UTF-8 bytes | OpenAI MB/s | krok-token MB/s | Speedup |
| --- | ---: | ---: | ---: | ---: |
| `LICENSE.txt` | 13,809 | 34.9 | 236.4 | 6.76× |
| `functools.py` | 39,617 | 32.8 | 235.3 | 7.11× |
| `pathlib/_local.py` | 31,412 | 32.4 | 243.8 | 7.49× |
| `json/decoder.py` | 12,872 | 28.7 | 213.2 | 7.37× |

## Where the time goes

The [seven-stage experiment](bench/STAGES.md) compares the GitHub adapter, buffer allocation, scanner, index, local reuse and Python integer pool in a single build. Its largest step was the vocabulary index at 2.37× relative to the preceding stage. This independent run used a shorter timing window and an opt-in build feature.

The [secondary runs](bench/results/m3-pro/diagnostics.json) use shorter 10 ms targets, 15 pairs and the same synthetic matrix. These ratios are separate comparisons and should not be multiplied.

| Reference | Candidate | Geometric mean |
| --- | --- | ---: |
| GitHub bpe-openai 0.3.3 wrapped in PyO3 | Full krok-token path | 4.83× |
| Same optimized Rust path returning a plain Vec through PyO3 | Reusing Python integer objects | 1.36× |
| `len(tiktoken_encoder.encode_ordinary(text))` | `count_ordinary(text)` | 8.84× |

## Startup and peak memory

Nine fresh interpreter processes per implementation, with the vocabulary already available on disk. Median elapsed time from import through the first short encoding, and median peak resident size of the whole process at that point. These figures exclude starting Python itself from elapsed time. The memory figures include its runtime.

| Library | First use | Peak RSS |
| --- | ---: | ---: |
| OpenAI tiktoken | 130.5 ms | 99.8 MiB |
| krok-token | 34.4 ms | 90.3 MiB |

## Reproduce

The original benchmark source and lockfiles are preserved in Git revision `4cbf2e82339b7985c3b331326f836e4fd5e5c8f5`. The later release preparation adds packaging metadata and optional diagnostic paths. For exact source reproduction, build that revision in a fresh checkout.

See the [build and run instructions](#measure-speed). The [raw measurements](bench/results/m3-pro/) include source digests, document digests, byte and token totals, and timings. In each sample the three numbers are iteration count, reference nanoseconds, and candidate nanoseconds. To check the saved measurements from the checkout, use the following command.

```sh
python bench/report.py bench/results/m3-pro/openai-a.json bench/results/m3-pro/openai-b.json
```

Only ordinary UTF-8 text is covered. No inference, API calls, batch parallelism, or generation latency is measured. The suite does not establish a speedup for every language or for other vocabularies.

## Measure speed

Start with the [local build](CONTRIBUTING.md#build-locally).

[Corpus generator](bench/corpora.py) · [Python harness](bench/run.py)

```sh
python bench/run.py measurements/smoke.json --smoke
python bench/run.py measurements/a.json
python bench/run.py measurements/b.json --reverse
python bench/report.py measurements/a.json measurements/b.json --svg measurements/speed.svg
python bench/confirm.py measurements/a.json measurements/b.json
python bench/run.py measurements/cpython.json --real
python bench/run.py measurements/package.json --mode encode --quick --seed 20261223
python bench/run.py measurements/files.json --mode encode --quick --real
python bench/cold.py
```

Choose unused output filenames. Full runs take several minutes. The two full synthetic runs feed measurements/speed.svg. The README chart uses the shorter encode benchmark above. The CPython files depend on the local Python installation. The startup and memory probe uses the Unix `resource` module.
