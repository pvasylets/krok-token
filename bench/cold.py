"""Measure loading in fresh Unix processes with a warm filesystem cache."""
import json
import statistics
import subprocess
import sys

CHILD = """
import importlib, json, resource, sys, time
start = time.perf_counter_ns()
enc = importlib.import_module(sys.argv[1]).get_encoding('o200k_base')
first = enc.encode_ordinary("Привет, мир! 👋")
ms = (time.perf_counter_ns() - start) / 1e6
rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
divisor = 2 ** (20 if sys.platform == 'darwin' else 10)
print(json.dumps(dict(ms=ms, peak_mib=rss / divisor, ids=first)))
"""


def main():
    samples = {"tiktoken": [], "krok_token": []}
    expected = None
    for i in range(9):
        for name in list(samples)[::(-1 if i % 2 else 1)]:
            data = subprocess.check_output([sys.executable, "-c", CHILD, name])
            sample = json.loads(data)
            ids = sample.pop("ids")
            if expected is not None and ids != expected:
                raise ValueError(f"{name} returned {ids}, expected {expected}")
            expected = ids
            samples[name].append(sample)

    result = {}
    for name, rows in samples.items():
        result[name] = {
            "samples": rows,
            "median_ms": statistics.median(row["ms"] for row in rows),
            "median_peak_mib": statistics.median(row["peak_mib"] for row in rows),
        }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
