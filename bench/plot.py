"""Rebuild the README comparison from the saved Python encode measurements."""
import json
from pathlib import Path
from statistics import geometric_mean, median

ROOT = Path(__file__).resolve().parent / "results" / "m3-pro"
KINDS = ("English", "Russian", "Python", "TypeScript", "JSON", "Markdown", "Unicode")


def chart(report):
    if (report["mode"], report["corpus"], report["cpu"]) != ("encode", "generated", "arm64"):
        raise ValueError("Expected the M3 Pro package benchmark")
    rates = {kind: {} for kind in KINDS}
    ratios = []
    for row in report["rows"]:
        samples = row["samples"]
        if len(samples) != 15 or row["size"] in rates[row["kind"]]:
            raise ValueError("Missing or duplicate measurements")
        rates[row["kind"]][row["size"]] = [
            row["bytes"] * 1000 / median(s[i] / s[0] for s in samples) for i in (1, 2)
        ]
        ratios.append(median(a / b for _, a, b in samples))
    if any(set(group) != {128, 4096, 65536} for group in rates.values()):
        raise ValueError("Expected three sizes per category")

    ink, gray = "#14283d", "#475d72"
    reference, krok = "#6272a5", "#00856d"
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="450" '
        'viewBox="0 0 1120 450" role="img" aria-labelledby="title description">',
        '<title id="title">Warm encode throughput in MB/s</title>',
        '<desc id="description">Geometric mean of median throughput across three input '
        'sizes for each category. Both encoders return identical token IDs.</desc>',
        '<rect width="1120" height="450" fill="#f7fafc" rx="18"/>',
        '<g font-family="Helvetica, Arial, sans-serif">',
    ]

    def label(x, y, value, size, color=ink, weight=400, anchor="start"):
        svg.append(f'<text x="{x}" y="{y:.2f}" fill="{color}" font-size="{size}" '
                   f'font-weight="{weight}" text-anchor="{anchor}">{value}</text>')

    def bar(x, y, w, h, color):
        svg.append(f'<rect x="{x}" y="{y:.2f}" width="{w}" height="{h:.2f}" fill="{color}"/>')

    label(36, 54, "Encoding speed", 35, weight=700)
    label(325, 53, "MB/s  ·  higher is better", 21, gray)
    for x, name, key, color in [(37, "OpenAI tiktoken", "tiktoken", reference),
                                 (318, "krok-token", "krok", krok)]:
        bar(x, 81, 18, 18, color)
        label(x + 29, 97, f'{name} {report[key]}', 21, weight=700)
    label(1081, 65, f"{geometric_mean(ratios):.2f}×", 54, "#006c58", 700, "end")
    label(1081, 97, "geometric mean speedup", 19, gray, anchor="end")

    for tick in range(0, 201, 50):
        y = 382 - 1.15 * tick
        label(68, y + 6, tick, 18, gray, anchor="end")
        bar(82, y, 1002, 1, "#9dabb8" if not tick else "#d7e2ea")
    for pos, (kind, group) in enumerate(rates.items()):
        x = 155 + pos * 143
        for i, color in enumerate((reference, krok)):
            speed = geometric_mean(pair[i] for pair in group.values())
            center = x + (25 if i else -25)
            height = 1.15 * speed
            bar(center - 21, 382 - height, 42, height, color)
            bar(center - 21, 354 - height, 42, 21, "#f7fafc")
            label(center, 372 - height, f"{speed:.0f}", 20, ink, 700, "middle")
        label(x, 415, kind, 21, ink, 700, "middle")
    return "\n".join(svg + ["</g></svg>"]) + "\n"


if __name__ == "__main__":
    data = json.loads((ROOT / "pkg-encode.json").read_text())
    (ROOT / "encode.svg").write_text(chart(data), encoding="utf-8")
