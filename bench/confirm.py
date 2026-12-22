"""Independently recheck any cell with a sub-target series. Preserve the originals."""
import argparse
import json
import math
from pathlib import Path

import krok_token
import tiktoken
from corpora import cases, digest
from run import summarize, timed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs=2)
    args = parser.parse_args()
    fns = (
        tiktoken.get_encoding("o200k_base").encode_ordinary,
        krok_token.get_encoding("o200k_base").encode_ordinary,
    )
    results = []
    for label, path in zip("ab", args.runs):
        data = json.loads(path.read_text())
        if data["mode"] != "openai" or data["corpus"] != "generated":
            parser.error("Use the two complete synthetic OpenAI reports")
        indexed = {(k, n): docs for k, n, docs in cases(data["seed"])}
        for row in data["rows"]:
            times = [min(sample[1:]) / 1e6 for sample in row["samples"]]
            if min(times) >= data["target_ms"]:
                continue
            docs = indexed[row["kind"], row["size"]]
            if digest(docs) != row["sha256"]:
                raise ValueError("Corpus changed")
            for doc in docs:
                if fns[0](doc) != fns[1](doc):
                    raise ValueError("Token mismatch")
            loops = math.ceil(max(
                s[0] * data["target_ms"] * 1.5 / t for s, t in zip(row["samples"], times)
            ))
            samples = []
            for i in range(15):
                elapsed = [0, 0]
                for j in ([1, 0] if i % 2 else [0, 1]):
                    elapsed[j] = timed(fns[j], docs, loops)
                samples.append([loops, *elapsed])
            stats = summarize(samples, row["bytes"], row["tokens"])
            results.append(dict(
                run=label, kind=row["kind"], size=row["size"], sha256=row["sha256"],
                samples=samples, **stats
            ))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
