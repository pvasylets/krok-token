"""Compare cumulative encoder variants on identical inputs in one build."""
import argparse
import gc
import hashlib
import json
import math
import platform
import statistics
from pathlib import Path

import krok_token
import tiktoken
from corpora import FINAL, cases, digest
from run import timed

NAMES = ("tiktoken", "adapter", "reserved", "scanner", "index", "reuse", "pool")


def stages():
    enc = krok_token.get_encoding("o200k_base")
    if not hasattr(enc, "_reserved"):
        raise SystemExit("Rebuild with maturin develop --release --locked --features bench-stages")
    return (
        tiktoken.get_encoding("o200k_base").encode_ordinary,
        enc._baseline,
        enc._reserved,
        enc._scanner,
        enc._indexed,
        enc._plain,
        enc.encode_ordinary,
    )


def measure(fns, docs):
    for doc in docs:
        expected = fns[0](doc)
        for name, fn in zip(NAMES[1:], fns[1:]):
            if fn(doc) != expected:
                raise ValueError(f"{name} returned different IDs for {doc[:120]!r}")
    # Each method visits every position once in each direction.
    order = list(range(len(fns)))
    loops = 1
    while (elapsed := timed(fns[-1], docs, loops)) < 2_000_000:
        loops *= 2
    loops = max(1, math.ceil(loops * 8_000_000 / elapsed))
    samples = []
    gc.collect()
    gc.disable()
    try:
        for i in range(len(order)):
            seq = order[i:] + order[:i]
            for indices in (seq, reversed(seq)):
                row = [0] * len(fns)
                for j in indices:
                    row[j] = timed(fns[j], docs, loops)
                samples.append(row)
    finally:
        gc.enable()
    return loops, samples


def ratio(rows, a, b):
    return statistics.geometric_mean(
        statistics.median(row[a] / row[b] for row in cell["ns"]) for cell in rows
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose an unused path")
    fns = stages()
    rows = []
    for kind, size, docs in cases(FINAL):
        loops, samples = measure(fns, docs)
        rows.append(dict(kind=kind, size=size, sha256=digest(docs), loops=loops, ns=samples))
        print(kind, size, "verified", flush=True)
    root = Path(__file__).resolve().parents[1]
    sources = ["build.rs", "Cargo.toml", "Cargo.lock", "pyproject.toml", "src/lib.rs",
               "src/scan.rs", "src/engine.rs", "bench/run.py", "bench/corpora.py", "bench/stages.py"]
    result = dict(seed=FINAL, names=NAMES, python=platform.python_version(),
                  tiktoken=tiktoken.__version__, platform=platform.platform(),
                  files={s: hashlib.sha256((root / s).read_bytes()).hexdigest() for s in sources},
                  rows=rows)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open("x") as out:
        json.dump(result, out, indent=2)
        out.write("\n")
    for j in range(1, len(NAMES)):
        print(NAMES[j], "vs previous", ratio(rows, j - 1, j), "vs OpenAI", ratio(rows, 0, j))
    print("full vs adapter", ratio(rows, 1, 6))
    print("reuse for large inputs", ratio([r for r in rows if r["size"] >= 1024], 4, 5))


if __name__ == "__main__":
    main()
