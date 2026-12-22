"""Approximate phase costs from nested timing, not a component benchmark."""
from statistics import median
from timeit import repeat
import tiktoken
import krok_token
from corpora import cases, DEV

enc = krok_token.get_encoding("o200k_base")
if not hasattr(enc, "_baseline"):
    raise SystemExit("Rebuild with --features bench-stages")
ref = tiktoken.get_encoding("o200k_base")
for kind, size, docs in cases(DEV):
    if size != 4096:
        continue
    for doc in docs:
        assert ref.encode_ordinary(doc) == enc.encode_ordinary(doc)
    print(kind, end=" ")
    for key in ("_split","_native","_baseline","_scan","_fast_native","_plain","encode_ordinary","count_ordinary","OpenAI"):
        fn = ref.encode_ordinary if key == "OpenAI" else getattr(enc, key, None)
        if fn:
            def batch():
                for text in docs:
                    fn(text)
            us = median(repeat(batch, number=4,repeat=5))*1e6/(4*len(docs))
            print(f"{key}={us:.1f}", end=" ")
    print("us/doc")
