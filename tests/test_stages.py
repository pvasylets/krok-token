"""Check the staged measurements and optionally exercise the intermediate paths."""
import json
from pathlib import Path
import runpy

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_stage_report(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "bench"))
    program = runpy.run_path(str(ROOT / "bench/stages.py"))
    data = json.loads((ROOT / "bench/results/m3-pro/stages.json").read_text())
    assert tuple(data["names"]) == program["NAMES"]
    rows = data["rows"]
    corpus = list(program["cases"](data["seed"]))
    assert len(rows) == len(corpus) == 21
    for cell, (kind, size, docs) in zip(rows, corpus):
        assert (cell["kind"], cell["size"]) == (kind, size)
        assert cell["sha256"] == program["digest"](docs)
        assert cell["loops"] >= 1 and len(cell["ns"]) == 14
        assert all(len(s) == 7 and min(s) > 0 for s in cell["ns"])
    ratio = program["ratio"]
    assert round(ratio(rows, 1, 6), 2) == 4.55
    assert round(ratio(rows, 3, 4), 2) == 2.37


def test_feature_paths(monkeypatch):
    import krok_token
    if not hasattr(krok_token.get_encoding("o200k_base"), "_reserved"):
        pytest.skip("optional bench-stages feature is disabled")
    monkeypatch.syspath_prepend(str(ROOT / "bench"))
    fns = runpy.run_path(str(ROOT / "bench/stages.py"))["stages"]()
    for doc in ["", "Łódź  12345\r\nHello", "東京 Привет 👋" * 250]:
        expected = fns[0](doc)
        for fn in fns[1:]:
            assert fn(doc) == expected
