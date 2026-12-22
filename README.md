# krok-token

Turn ordinary text into OpenAI `o200k_base` token IDs from Python. The Rust extension runs on one thread, bundles the vocabulary, and returns a fresh Python list on every call.

```python
import krok_token

enc = krok_token.get_encoding("o200k_base")
text = "Привет, мир! 👋"
print(enc.encode_ordinary(text))
# [23881, 131903, 11, 37934, 0, 61138, 233]
print(enc.count_ordinary(text))
# 7
```

## Performance

On an Apple M3 Pro with CPython 3.13.2, this implementation returned the same 668,057 token IDs as OpenAI tiktoken 0.14.0 across 1,036 synthetic inputs. Two single-threaded runs gave a **6.93× geometric mean speedup** across 21 cases. A separate run on four CPython files ranged from 6.76× to 7.49×. Repeated pieces in the synthetic inputs favor local reuse. Measure your own documents before extrapolating.

![Throughput relative to tiktoken by input type and document size](bench/results/m3-pro/speed.svg)

[Results and methodology](BENCHMARKS.md) · [Where the speedup comes from](bench/STAGES.md) · [Raw timings](bench/results/m3-pro/)

In a separate experiment the full encoder was 4.55× faster than a thin wrapper over GitHub's BPE library. The biggest step was looking up entire text fragments in the vocabulary before attempting any merges.

## Build locally

Use stable Rust with Cargo, a C linker, uv and CPython 3.10 or later. Tested on macOS arm64 with Python 3.13.2 and Rust 1.100.1. From this checkout run the following commands.

```sh
uv sync --locked --no-install-project --python 3.13
source .venv/bin/activate
maturin develop --release --locked
python -c 'import krok_token; print(krok_token.get_encoding("o200k_base").encode_ordinary("Привет, мир! 👋"))'
```

After building, the installed extension can run offline without an API key or third-party Python packages. To create a wheel for the current Python and platform, run `maturin build --release --locked`. The first run of the **reference** implementation in the tests or benchmarks needs network access to cache its vocabulary. If it fails, give `TIKTOKEN_CACHE_DIR` a writable directory and retry with network access.

## Scope

| Call | Behavior |
| --- | --- |
| `get_encoding("o200k_base")` | Reuse the encoder and vocabulary within the interpreter. Other names raise `ValueError`. |
| `encode_ordinary(text)` | Return token IDs for UTF-8 encodable Python strings. The empty string gives `[]`. |
| `count_ordinary(text)` | Return the count while skipping construction of the Python list. |

Special markers such as `<|endoftext|>` are literal text. The API preserves whitespace and Unicode composition. Unpaired surrogates raise a Unicode error. The package covers ordinary text only. Chat templates, special-token policies, decoding, billing and other vocabularies are outside its scope.

## Check compatibility

```sh
python examples/compare.py
python -m pytest -q
KROK_SEED=86333 KROK_CASES=100000 python -m pytest -q tests/test_parity.py
cargo test --locked --lib
```

The example checks a patch and a JSON record against OpenAI tiktoken 0.14.0. Tests compare every ID, verify counts, check UTF-8 vocabulary strings, and probe every Unicode scalar value in a fixed context. These tests cover a finite set of strings. If you find a mismatch, include a minimal public input, both ID lists, the platform and package versions.

## Measure speed

[Benchmark results and method](BENCHMARKS.md) · [Corpus generator](bench/corpora.py) · [Python harness](bench/run.py)

```sh
python bench/run.py measurements/smoke.json --smoke
python bench/run.py measurements/a.json
python bench/run.py measurements/b.json --reverse
python bench/report.py measurements/a.json measurements/b.json --svg measurements/speed.svg
python bench/confirm.py measurements/a.json measurements/b.json
python bench/run.py measurements/cpython.json --real
python bench/diagnose.py measurements/diagnostics.json
python bench/cold.py
```

Choose unused output filenames. Full runs take several minutes. Only the two full synthetic runs feed the chart. The CPython files depend on the local Python installation. The startup and memory probe uses the Unix `resource` module.

## How it works

1. [Split](src/scan.rs) the UTF-8 input into pieces with a specialized scanner. A compile-time table maps Unicode scalar values to the classes used by the vocabulary rules.
2. [Look up](src/engine.rs) complete pieces directly. Single bytes and byte pairs have direct indexes. Longer pieces use a bounded vocabulary table and a byte comparison to disambiguate collisions.
3. For unmatched pieces, use GitHub's backtracking BPE. On inputs of at least 1 KiB, a 256-slot table can reuse repeated merges from the same call. It holds no user text after the call returns.
4. [Return](src/lib.rs) a fresh list using shared immutable Python integers. The integer pool and indexes trade additional memory for lower allocation overhead. The single-threaded implementation holds the GIL during encoding.

## Contributing

See the [contribution guide](CONTRIBUTING.md) for the checks to run and how to report a token mismatch. Changes are listed in the [changelog](CHANGELOG.md).

## License and credits

Original code is available under the [MIT license](LICENSE). See [third-party notices](THIRD_PARTY.md) for dependencies and data provenance.

The extension uses GitHub's MIT-licensed [bpe-openai and bpe](https://github.com/github/rust-gems) for vocabulary data and BPE, [regex-syntax](https://docs.rs/regex-syntax/) for Unicode classes and [PyO3](https://pyo3.rs/) for Python bindings. The [OpenAI o200k_base definition](https://github.com/openai/tiktoken/blob/0.14.0/tiktoken_ext/openai_public.py#L87) specifies the reference dictionary and split rules. The reference package is a development dependency. This independent project has no affiliation with OpenAI or GitHub.

by krok
