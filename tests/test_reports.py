"""Check ratio direction, medians, units and protection against incompatible runs."""
import importlib.util
from pathlib import Path

import pytest

BENCH = Path(__file__).resolve().parents[1] / "bench"


@pytest.fixture
def report(monkeypatch):
    monkeypatch.syspath_prepend(str(BENCH))
    spec = importlib.util.spec_from_file_location("report", BENCH / "report.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_paired_statistics(report):
    samples = [[1, 200, 100], [3, 600, 300], [1, 1300, 100]]
    row = report.summarize(samples, 500, 120)
    assert row["speedup"] == 2
    assert row["reference"]["MB_s"] == pytest.approx(2500)
    assert row["krok"]["tokens_s"] == pytest.approx(1.2e9)
    rows = [{"samples": [[1, 200, 100]] * 15}, {"samples": [[1, 100, 200]] * 15}]
    result = report.aggregate(rows)
    assert result["geomean"] == pytest.approx(1)
    assert result["ci95"] == pytest.approx([1, 1])
    assert result["wins"] == 1


def test_reject_partial_or_mismatched_results(report):
    with pytest.raises(ValueError, match="complete"):
        report.verify({"mode": "count", "corpus": "generated", "pairs": 15, "target_ms": 100})
    with pytest.raises(ValueError, match="seed"):
        report.combine([{"seed": 1}, {"seed": 2}])
