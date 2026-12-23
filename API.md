# Python API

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

## Installation and offline use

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

## How it works

1. [Split](src/scan.rs) the UTF-8 input into pieces with a specialized scanner. A compile-time table maps Unicode scalar values to the classes used by the vocabulary rules.
2. [Look up](src/engine.rs) complete pieces directly. Single bytes and byte pairs have direct indexes. Longer pieces use a bounded vocabulary table and a byte comparison to disambiguate collisions.
3. For unmatched pieces, use GitHub's backtracking BPE. On inputs of at least 1 KiB, a 256-slot table can reuse repeated merges from the same call. It holds no user text after the call returns.
4. [Return](src/lib.rs) a fresh list using shared immutable Python integers. The integer pool and indexes trade additional memory for lower allocation overhead. The single-threaded implementation holds the GIL during encoding.

## License and credits

Original code is available under the [MIT license](LICENSE). See [third-party notices](THIRD_PARTY.md) for dependencies and data provenance.

The extension uses GitHub's MIT-licensed [bpe-openai and bpe](https://github.com/github/rust-gems) for the optional benchmark adapter and BPE, [regex-syntax](https://docs.rs/regex-syntax/) for Unicode classes and [PyO3](https://pyo3.rs/) for Python bindings. The [OpenAI o200k_base definition](https://github.com/openai/tiktoken/blob/0.14.0/tiktoken_ext/openai_public.py#L87) specifies the reference dictionary and split rules. The reference package is a development dependency. This independent project has no affiliation with OpenAI or GitHub.
