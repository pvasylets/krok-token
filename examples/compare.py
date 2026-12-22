"""Show the full ID sequence and the first mismatch on two public examples."""
from itertools import zip_longest

import krok_token
import tiktoken


def main():
    encoder = krok_token.get_encoding("o200k_base")
    ref = tiktoken.get_encoding("o200k_base")
    for label, text in (
        ("patch", "-    reject(err)\n+    return reject(err)\n"),
        ("json", '{"city":"Łódź","message":"Привет! 👋"}'),
    ):
        expected = ref.encode_ordinary(text)
        ids = encoder.encode_ordinary(text)
        for i, (a, b) in enumerate(zip_longest(expected, ids)):
            if a != b:
                raise SystemExit(f"{label} mismatch at index {i}: expected {a}, got {b}")
        if len(expected) != encoder.count_ordinary(text):
            raise SystemExit(f"{label} count mismatch")
        print(f"{label} · {len(ids)} tokens · identical IDs\n{ids}")


if __name__ == "__main__":
    main()
