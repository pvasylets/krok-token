---
name: Token mismatch
about: Report different IDs or counts for ordinary text
title: "Token mismatch on "
---

### Smallest public input

Use a Python string literal or repr so whitespace is visible. Remove secrets and personal data.

### Expected and actual results

Include the first differing index and a few IDs from each list. Compare encode_ordinary on both sides with o200k_base.

### Environment

Include the operating system, CPU architecture, Python version, krok-token revision, tiktoken version and build command.
