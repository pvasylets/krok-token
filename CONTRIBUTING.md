# Contributing to krok-token

Start with the [local build](README.md#build-locally). Run these commands in the activated environment.

```sh
cargo fmt --check
cargo clippy --locked --all-targets --features bench-stages -- -D warnings
cargo test --locked --lib
maturin develop --release --locked
python -m pytest -q
python examples/compare.py
python bench/run.py measurements/smoke.json --smoke
```

Rebuild after editing Rust. The smoke run checks the pipeline. Use two [full runs](README.md#measure-speed) for performance claims.

## Correctness changes

Reduce a mismatch to a public Python literal, including the original whitespace and Unicode composition. Add it to the parity tests. Check every ID against the pinned tiktoken version and check the count separately. For boundary changes, add a Rust scanner test. The scope is ordinary UTF-8 text with o200k_base.

## Performance changes

Explain which operation gets cheaper and what it costs in memory or complexity. Keep input, thread count, Python return type, machine and build settings fixed across comparisons. Report regressions as well as improvements. Use fresh output filenames and keep the original measurements. Describe any new corpus and its reuse rights. Only share synthetic or redistributable examples.

## Reporting problems

Use a GitHub issue for a reproducible public bug. For a suspected security issue, use private vulnerability reporting on GitHub if enabled. Keep sensitive input out of public issues, logs and benchmark files.
