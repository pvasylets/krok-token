# Changelog

## 0.1.0 — Unreleased

- Encode ordinary UTF-8 text with the o200k_base vocabulary from Python.
- Count tokens without allocating a Python list.
- Split text with a dedicated ASCII and Unicode scanner and check whole pieces against the vocabulary before running BPE.
- Include reference comparisons, deterministic corpora and raw single-threaded measurements on Apple M3 Pro.

The initial API handles special-token markers literally. Decoding, other vocabularies and parallel batches are outside this release.
