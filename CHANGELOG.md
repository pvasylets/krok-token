# Changelog

## 0.1.0 — Unreleased

- Install a stable-ABI wheel and load verified o200k_base ranks on demand.
- Select supported models, encode and decode text and bytes, handle special tokens and process ordered batches.
- Count tokens without allocating a Python list.
- Split text with a dedicated ASCII and Unicode scanner and check whole pieces against the vocabulary before running BPE.
- Include reference comparisons, deterministic corpora and raw single-threaded measurements on Apple M3 Pro.

The ordinary methods handle special-token markers literally. Other vocabularies and parallel execution are outside this release.
