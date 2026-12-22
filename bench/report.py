"""Verify independent runs and render the measured ratios without plotting dependencies."""
import argparse
import html
import json
import math
import statistics
from pathlib import Path

from corpora import KINDS, SIZES, cases, digest
from run import aggregate, summarize


def verify(report):
    if (report["mode"], report["corpus"], report["pairs"], report["target_ms"]) != (
        "openai", "generated", 15, 100
    ):
        raise ValueError("Expected a complete OpenAI encode benchmark")
    indexed = {}
    manifest = {(k, n): docs for k, n, docs in cases(report["seed"])}
    for row in report["rows"]:
        key = row["kind"], row["size"]
        docs = manifest.pop(key)
        if digest(docs) != row["sha256"] or len(docs) != row["documents"]:
            raise ValueError(f"Corpus changed: {key}")
        if sum(len(s.encode()) for s in docs) != row["bytes"]:
            raise ValueError(f"Document lengths changed: {key}")
        samples = row["samples"]
        if len(samples) != 15 or any(min(sample) <= 0 for sample in samples):
            raise ValueError(f"Missing measurements: {key}")
        recalculated = summarize(samples, row["bytes"], row["tokens"])
        if any(row[k] != v for k, v in recalculated.items()):
            raise ValueError(f"Summary mismatch: {key}")
        indexed[key] = row
    if manifest or report["summary"] != aggregate(report["rows"]):
        raise ValueError("Incomplete matrix or inconsistent aggregate")
    return indexed


def combine(reports):
    a, b = reports
    for key in ("seed", "files", "krok", "tiktoken", "platform", "python"):
        if a[key] != b[key]:
            raise ValueError(f"Runs differ in {key}")
    if a["reverse"] == b["reverse"]:
        raise ValueError("Use --reverse for the second run")
    one, two = map(verify, reports)
    ratios = {}
    for key in one:
        if one[key]["tokens"] != two[key]["tokens"]:
            raise ValueError(f"Token totals differ: {key}")
        ratios[key] = statistics.geometric_mean([one[key]["speedup"], two[key]["speedup"]])
    return ratios


def chart(reports, ratios, cpu):
    width, height = 1140, 754
    ink, muted, accent = "#162f39", "#47616e", "#096f63"
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        '<title>krok-token relative encoding speed compared with OpenAI tiktoken</title>',
        '<rect width="1140" height="754" fill="#ffffff"/>',
        '<g font-family="Helvetica">',
    ]

    def text(x, y, value, size=17, color=ink, bold=False, align="start"):
        weight = 700 if bold else 400
        svg.append(
            f'<text x="{x}" y="{y}" text-anchor="{align}" font-size="{size}" '
            f'font-weight="{weight}" fill="{color}">{html.escape(value)}</text>'
        )

    def rect(x, y, w, h, color):
        svg.append(f'<rect x="{x}" y="{y}" width="{w:.2f}" height="{h}" fill="{color}"/>')

    a, b = reports
    text(42, 44, "krok-token   /   o200k_base", 19, accent, True)
    text(42, 92, "Encoding speed by document size", 33, ink, True)
    text(42, 128, f"OpenAI tiktoken {a['tiktoken']} = 1×     ·     {cpu}     ·     Python {a['python']}     ·     1 thread", 18, muted)
    text(1096, 82, f"{statistics.geometric_mean(ratios.values()):.2f}×", 49, accent, True, "end")
    text(1096, 114, "Geometric mean", 17, muted, False, "end")
    limit = math.ceil(max(1, max(ratios.values())))
    starts = [238, 532, 826]
    text(42, 184, "Synthetic input", 17, muted, True)
    for x, label in zip(starts, ("~128 bytes", "~4 KiB", "~64 KiB")):
        text(x, 184, label, 17, muted, True)
    for i, kind in enumerate(KINDS):
        y = 201 + i * 57
        if not i % 2:
            rect(28, y, 1084, 57, "#f2f7f7")
        label = {"Unicode": "Unicode + emoji"}.get(kind, kind)
        text(42, y + 35, label, 19, ink, True)
        for x, n in zip(starts, SIZES):
            ratio = ratios[kind, n]
            rect(x, y + 19, 170, 19, "#dee9eb")
            rect(x, y + 19, 170 * ratio / limit, 19, accent if ratio > 1 else "#ba4927")
            rect(x + 170 / limit, y + 14, 2, 29, "#182e3c")
            text(x + 256, y + 35, f"{ratio:.2f}×", 19, ink, True, "end")
    text(42, 640, "Each mark shows 1×. Bars show the geometric mean of two runs with 15 paired timings per cell.", 17, muted)
    text(42, 673, "Both calls return a Python list of token IDs. Timings exclude loading and the separate count-only API.", 17, muted)
    text(42, 714, "   ·   ".join(
        f"Run {i}    {r['summary']['geomean']:.2f}×    (95% CI {r['summary']['ci95'][0]:.2f}–{r['summary']['ci95'][1]:.2f})"
        for i, r in enumerate((a, b), 1)
    ), 18, accent, True)
    return "\n".join(svg + ["</g></svg>"]) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs=2)
    parser.add_argument("--cpu", default="Local CPU")
    parser.add_argument("--svg", type=Path)
    args = parser.parse_args()
    reports = [json.loads(p.read_text()) for p in args.runs]
    ratios = combine(reports)
    for r in reports:
        print(r["summary"])
    for kind in KINDS:
        print(f"{kind:12s}", *(f"{ratios[kind, n]:.2f}×" for n in SIZES))
    print("Combined geometric mean:", statistics.geometric_mean(ratios.values()))
    if args.svg:
        args.svg.parent.mkdir(parents=True, exist_ok=True)
        args.svg.write_text(chart(reports, ratios, args.cpu))


if __name__ == "__main__":
    main()
