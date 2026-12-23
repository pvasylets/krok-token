# krok-token

`krok-token` is a fast Python alternative to [OpenAI’s tiktoken](https://github.com/openai/tiktoken) for `o200k_base`.
A custom Rust scanner and direct vocabulary lookups speed up encoding while preserving token IDs.

```python
import krok_token

enc = krok_token.get_encoding("o200k_base")
assert enc.encode("hello world") == [24912, 2375]
assert enc.decode([24912, 2375]) == "hello world"

# Or select the encoding by model name.
enc = krok_token.encoding_for_model("gpt-4o-mini")
```

Install from [PyPI](https://pypi.org/project/krok-token/) with Python 3.10+.

```sh
pip install krok-token
```

The first call downloads the vocabulary unless it’s already cached. Text stays on your machine.
See the [supported API and offline setup](https://github.com/pvasylets/krok-token/blob/main/API.md).

## Performance

In our [benchmark](https://github.com/pvasylets/krok-token/blob/main/BENCHMARKS.md#installable-wheel), `krok-token` encoded text **5.52× faster** than `tiktoken` on average after warm-up. Both returned identical token IDs.

![Encoding throughput in MB/s for OpenAI tiktoken and krok-token across seven input types. For Python code, the rates were 23 and 174 MB/s respectively.](https://raw.githubusercontent.com/pvasylets/krok-token/main/bench/results/m3-pro/encode.svg)

The encoder caches repeated pieces within a document and reuses Python integers across calls. Building the index takes time, so reuse the encoder across requests.

## Getting help

[Report an issue](https://github.com/pvasylets/krok-token/issues) · [Contributing](https://github.com/pvasylets/krok-token/blob/main/CONTRIBUTING.md) · [MIT license](https://github.com/pvasylets/krok-token/blob/main/LICENSE)

by krok
