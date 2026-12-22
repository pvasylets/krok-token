"""Secondary diagnostics. Keep these out of the primary OpenAI comparison."""
import argparse
import json
from pathlib import Path

import krok_token
import tiktoken

from corpora import FINAL, cases, digest
from run import aggregate, measure, summarize, validate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new file for the results")
    fast = krok_token.get_encoding("o200k_base")
    if not hasattr(fast, "_baseline"):
        parser.error("Rebuild with --features bench-stages")
    ref = tiktoken.get_encoding("o200k_base")
    data = list(cases(FINAL))
    validate(data, ref, fast, FINAL)
    results = {}
    for mode, pair in {
        "adapter": (fast._baseline, fast.encode_ordinary),
        "list_conversion": (fast._plain, fast.encode_ordinary),
        "count": (lambda s: len(ref.encode_ordinary(s)), fast.count_ordinary),
    }.items():
        rows = []
        for i, (kind, size, docs) in enumerate(data):
            size_bytes = sum(len(doc.encode()) for doc in docs)
            total = sum(len(ref.encode_ordinary(doc)) for doc in docs)
            series = measure(pair, docs, 15, 10_000_000, i % 2)
            rows.append(dict(
                kind=kind, size=size, sha256=digest(docs), samples=series,
                **summarize(series, size_bytes, total)
            ))
        results[mode] = dict(summary=aggregate(rows), rows=rows)
        print(mode, results[mode]["summary"], flush=True)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
