"""Exhaustive sets of probes, not an exhaustive test of arbitrary strings."""
import pytest

from test_parity import compare, enc, ref


def test_vocabulary_and_roundtrip():
    # The reference's private vocabulary is deliberately test-only and version pinned.
    count = 0
    for data in ref._mergeable_ranks:
        try:
            text = data.decode()
        except UnicodeDecodeError:
            continue
        compare(text, ("vocabulary", count))
        assert ref.decode_bytes(enc.encode_ordinary(text)) == data
        count += 1
    assert count == 198436


def test_all_scalar_values_in_context():
    # Grouping probes keeps Python call overhead low. Offsets in a failing block
    # are reproducible from its first code point.
    for start in range(0, 0x110000, 512):
        if 0xD800 <= start < 0xE000:
            continue
        text = "".join(" a" + chr(i) + "b" for i in range(start, start + 512))
        compare(text, ("scalar block", hex(start)))


@pytest.mark.parametrize("size", [1023, 1024, 1025, 8192, 65536])
def test_mixed_reuse(size):
    # Same prefix and suffix, different middle. Hash matches must be checked.
    parts = ["Verylong" + "x" * i + "abcdefgh" for i in range(1, 41)]
    parts.extend(["東京", "café", "helloWorldFooBar", "1.5", "🚀"])
    text = " ".join(parts + parts[::-1]) * 50
    compare(text[:size], ("reuse", size))


def test_same_encoding_is_reused():
    assert enc is __import__("krok_token").get_encoding("o200k_base")
