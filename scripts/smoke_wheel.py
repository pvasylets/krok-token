"""Run with python -I in a clean environment containing only the wheel."""
import importlib.util
import importlib.metadata
import pickle
import sys

import krok_token as tiktoken

assert importlib.util.find_spec("tiktoken") is None
meta = importlib.metadata.metadata("krok-token")
assert meta["License-Expression"] == "MIT"
assert not meta.get_all("Requires-Dist")
e = tiktoken.encoding_for_model("gpt-4o-mini")
assert not hasattr(e, "_baseline")
assert pickle.loads(pickle.dumps(e)) is e
text = "Привет, мир! 👋"
ids = e.encode(text)
assert ids == [23881, 131903, 11, 37934, 0, 61138, 233]
assert e.decode(ids) == text
assert e.count_ordinary(text) == 7
assert e.decode_batch(e.encode_batch(["", text])) == ["", text]
assert e.encode("<|endoftext|>", allowed_special="all") == [199999]
try:
    e.encode("<|endoftext|>")
except ValueError:
    pass
else:
    raise AssertionError("Unexpected special token accepted")
print("OK", tiktoken.__version__, sys.version.split()[0], e.name, ids)
