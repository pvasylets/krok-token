# krok-token

Encode, count and decode OpenAI `o200k_base` tokens from Python using a Rust extension. The wheel runs without Rust, tiktoken, an API key or any third-party Python packages. For supported models, change the import and keep the usual calls.

```python
import krok_token as tiktoken

enc = tiktoken.encoding_for_model("gpt-4o-mini")
text = "Привет, мир! 👋"
ids = enc.encode(text)
print(ids)  # [23881, 131903, 11, 37934, 0, 61138, 233]
assert enc.decode(ids) == text
assert enc.count_ordinary(text) == 7
```

## Install a wheel

The [0.1.0 release](https://github.com/pvasylets/krok-token/releases/tag/v0.1.0) includes wheels for standard CPython 3.10+ on macOS Apple Silicon, Linux x86-64 (glibc 2.28+) and Windows x86-64. Let pip select the matching wheel directly from GitHub.

```sh
python -m pip install --no-index --only-binary=:all: --find-links=https://github.com/pvasylets/krok-token/releases/expanded_assets/v0.1.0 krok-token==0.1.0
```

The first call checks for a cached vocabulary, including the tiktoken cache. If needed it downloads the [official rank file](https://openaipublic.blob.core.windows.net/encodings/o200k_base.tiktoken) once, verifies its SHA-256 and caches it in `~/.cache/krok-token`. Only the rank file is requested. Text stays local. To prewarm the cache, run the following command.

```sh
python -c 'import krok_token as k; print(k.get_encoding("o200k_base").encode("hello"))'
# [24912]
```

For offline use set `KROK_TOKEN_VOCAB` to an existing official o200k_base.tiktoken file. A missing or corrupt explicit file fails without downloading. Alternatively set `KROK_TOKEN_CACHE_DIR` to a writable cache directory. A read-only filesystem may cause another download at the next process start.

## Compatibility

| Scenario | Supported calls |
| --- | --- |
| Select | `get_encoding("o200k_base")`, `list_encoding_names()`, `encoding_for_model`, `encoding_name_for_model` |
| Encode | `encode`, `encode_ordinary`, `encode_single_token`, `count_ordinary` |
| Decode | `decode`, `decode_bytes`, `decode_single_token_bytes`, `decode_tokens_bytes` |
| Batch | `encode_batch`, `encode_ordinary_batch`, `decode_batch`, `decode_bytes_batch` |
| Inspect | `name`, `n_vocab`, `max_token_value`, `eot_token`, `special_tokens_set`, `is_special_token` |

`encode` rejects special markers by default. Use `allowed_special="all"` for trusted input or `disallowed_special=()` to encode markers literally. The ordinary methods always treat them literally and require UTF-8 encodable strings. Batches preserve order and run sequentially. Positive `num_threads` values are accepted for compatibility.

The [model mapping](python/krok_token/__init__.py) covers selected o200k_base names and prefixes from tiktoken 0.14.0, including gpt-4o, gpt-4.1 and gpt-5. A prefix match does not establish that a model exists. Unsupported model names raise KeyError and unsupported encodings raise ValueError. Other vocabularies, custom encodings, NumPy APIs, unstable tokens, offsets and tiktoken plugins are outside this subset.

## Performance

A short comparison of `encode` on an Apple M3 Pro with CPython 3.13.2 gave a **5.52× geometric mean speedup** over tiktoken 0.14.0 on 21 synthetic cases. The separate run on four CPython files gave 5.80×. Repeated pieces in synthetic inputs favor local reuse. The local index takes time to build. With ranks on disk, median import through first encode_ordinary was 518 ms versus 118 ms for tiktoken. Reuse an encoder across requests.

[Package measurements](BENCHMARKS.md) · [Earlier optimization experiment](bench/STAGES.md) · [Raw timings](bench/results/m3-pro/)

## Build locally

Use stable Rust with Cargo, a C linker, uv and CPython 3.10 or later. Tested on macOS arm64 with Python 3.13.2 and Rust 1.100.1. From this checkout run the following commands.

```sh
uv sync --locked --no-install-project --python 3.13
source .venv/bin/activate
maturin develop --release --locked
python -c 'import krok_token; print(krok_token.get_encoding("o200k_base").encode_ordinary("Привет, мир! 👋"))'
```

To build a local wheel run `maturin build --release --locked`. For a release candidate follow [the packaging instructions](CONTRIBUTING.md#build-a-wheel). The first use of tiktoken in the comparison tests also needs its rank file.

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
python bench/run.py measurements/package.json --mode encode --quick --seed 20261223
python bench/run.py measurements/files.json --mode encode --quick --real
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

The extension uses GitHub's MIT-licensed [bpe-openai and bpe](https://github.com/github/rust-gems) for the optional benchmark adapter and BPE, [regex-syntax](https://docs.rs/regex-syntax/) for Unicode classes and [PyO3](https://pyo3.rs/) for Python bindings. The [OpenAI o200k_base definition](https://github.com/openai/tiktoken/blob/0.14.0/tiktoken_ext/openai_public.py#L87) specifies the reference dictionary and split rules. The reference package is a development dependency. This independent project has no affiliation with OpenAI or GitHub.

by krok
