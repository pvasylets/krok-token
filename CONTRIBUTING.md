# Contributing to krok-token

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

Run these commands in the activated environment.

```sh
cargo fmt --check
cargo clippy --locked --all-targets --features bench-stages -- -D warnings
cargo test --locked --lib
maturin develop --release --locked
python -m pytest -q
KROK_SEED=86333 KROK_CASES=100000 python -m pytest -q tests/test_parity.py
python examples/compare.py
python bench/run.py measurements/smoke.json --smoke
```

Rebuild after editing Rust. The smoke run checks the pipeline. Use two [full runs](BENCHMARKS.md#measure-speed) for performance claims.

The example checks a patch and a JSON record against OpenAI tiktoken 0.14.0. Tests compare every ID, verify counts, check UTF-8 vocabulary strings, and probe every Unicode scalar value in a fixed context. These tests cover a finite set of strings. If you find a mismatch, include a minimal public input, both ID lists, the platform and package versions.

## Correctness changes

Reduce a mismatch to a public Python literal, including the original whitespace and Unicode composition. Add it to the parity tests. Check every ID against the pinned tiktoken version and check the count separately. For boundary changes, add a Rust scanner test. Include the special-token policy when reporting an encode mismatch.

## Performance changes

Explain which operation gets cheaper and what it costs in memory or complexity. Keep input, thread count, Python return type, machine and build settings fixed across comparisons. Report regressions as well as improvements. Use fresh output filenames and keep the original measurements. Describe any new corpus and its reuse rights. Only share synthetic or redistributable examples.

## Reporting problems

Use a GitHub issue for a reproducible public bug. For a suspected security issue, use private vulnerability reporting on GitHub if enabled. Keep sensitive input out of public issues, logs and benchmark files.

## Build a wheel

Use a fresh output directory for each candidate. Run the following commands in the activated environment on macOS or Linux.

```sh
export RUSTFLAGS="--remap-path-prefix=${CARGO_HOME:-$HOME/.cargo}=/cargo --remap-path-prefix=$PWD=/src --remap-path-prefix=${RUSTUP_HOME:-$HOME/.rustup}=/rustup"
maturin build --release --locked --out target/raw
python scripts/prepare_wheel.py target/raw/*.whl dist
python -m venv target/isolated
target/isolated/bin/python -m pip install --no-index dist/*.whl
target/isolated/bin/python -I scripts/smoke_wheel.py
```

The preparation script normalizes local paths in the dependency inventory and rewrites RECORD before signing. Keep the optional `bench-stages` feature disabled for distribution. It links a benchmark-only adapter with embedded ranks. The wheels workflow creates tested artifacts for review and has no publishing permissions.
