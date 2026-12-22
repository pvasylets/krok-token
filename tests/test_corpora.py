import ast
import json
import runpy
from pathlib import Path


def test_corpus_matrix():
    corpus = runpy.run_path(str(Path(__file__).parents[1] / "bench" / "corpora.py"))
    seen = set()
    for kind, size, texts in corpus["cases"](corpus["FINAL"]):
        assert len(texts) == len(set(texts))
        for text in texts:
            if kind == "JSON":
                assert isinstance(json.loads(text), list)
            if kind == "Python":
                ast.parse(text)
        seen.add((kind, size))
    assert len(seen) == 21
