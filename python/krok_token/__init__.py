"""A Rust-backed subset of the tiktoken API for o200k_base."""
from __future__ import annotations

import re
from functools import lru_cache

from . import _vocab
from ._native import Core as _Core

__version__ = "0.1.0"
__all__ = ["Encoding", "encoding_for_model", "encoding_name_for_model",
           "get_encoding", "list_encoding_names"]

_SPECIAL = {"<|endoftext|>": 199999, "<|endofprompt|>": 200018}
_MARKER = re.compile(r"<\|(?:endoftext|endofprompt)\|>")
_MODELS = ("o1", "o3", "o4-mini", "gpt-4o", "gpt-4.1", "gpt-5")
_PREFIXES = tuple(name + "-" for name in _MODELS) + (
    "gpt-4.5-", "chatgpt-4o-", "ft:gpt-4o",
)


def list_encoding_names() -> list[str]:
    return ["o200k_base"]


def encoding_name_for_model(model_name: str) -> str:
    if model_name in _MODELS or model_name.startswith(_PREFIXES):
        return "o200k_base"
    raise KeyError(f"No supported encoding for {model_name!r}. Only o200k_base is available.")


def encoding_for_model(model_name: str) -> Encoding:
    return get_encoding(encoding_name_for_model(model_name))


@lru_cache(maxsize=1)
def _load() -> Encoding:
    return Encoding(_vocab.load())


def get_encoding(encoding_name: str) -> Encoding:
    if encoding_name != "o200k_base":
        raise ValueError("Only o200k_base is available")
    return _load()


def _batch(fn, items, threads):
    if threads < 1:
        raise ValueError("num_threads must be greater than zero")
    # Keep input order. The current native calls hold the GIL.
    return [fn(item) for item in items]


class Encoding(_Core):
    """Use get_encoding or encoding_for_model to reuse the native index."""

    __slots__ = ()
    name = "o200k_base"
    n_vocab = 200019
    max_token_value = 200018
    eot_token = 199999

    def __repr__(self):
        return "<Encoding 'o200k_base'>"

    def __reduce__(self):
        return get_encoding, (self.name,)

    @property
    def special_tokens_set(self) -> set[str]:
        return set(_SPECIAL)

    def is_special_token(self, token: int) -> bool:
        return token in (199999, 200018)

    def encode(self, text: str, *, allowed_special=frozenset(),
               disallowed_special="all") -> list[int]:
        """Encode a string, rejecting special markers by default."""
        if not isinstance(text, str):
            raise TypeError("text must be str")
        try:
            if disallowed_special == "all" and "<|" not in text:
                return self.encode_ordinary(text)
            allowed = self.special_tokens_set if allowed_special == "all" else set(allowed_special)
            blocked = (self.special_tokens_set - allowed if disallowed_special == "all"
                       else disallowed_special)
            for marker in blocked:
                if marker in text:
                    raise ValueError(f"Encountered text corresponding to disallowed special token {marker!r}")
            if not allowed:
                return self.encode_ordinary(text)
            ids = []
            start = 0
            for match in _MARKER.finditer(text):
                if match[0] in allowed:
                    ids.extend(self.encode_ordinary(text[start:match.start()]))
                    ids.append(_SPECIAL[match[0]])
                    start = match.end()
            ids.extend(self.encode_ordinary(text[start:]))
            return ids
        except UnicodeEncodeError:
            clean = text.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
            return self.encode(clean, allowed_special=allowed_special,
                               disallowed_special=disallowed_special)

    def decode(self, tokens, errors="replace") -> str:
        return self.decode_bytes(tokens).decode("utf-8", errors)

    def encode_single_token(self, text_or_bytes: str | bytes) -> int:
        data = text_or_bytes.encode() if isinstance(text_or_bytes, str) else text_or_bytes
        if data == b"<|endoftext|>":
            return self.eot_token
        if data == b"<|endofprompt|>":
            return self.max_token_value
        return self._single(data)

    def decode_single_token_bytes(self, token: int) -> bytes:
        return self.decode_bytes([token])

    def decode_tokens_bytes(self, tokens) -> list[bytes]:
        return [self.decode_single_token_bytes(t) for t in tokens]

    def encode_batch(self, text, *, num_threads=8, allowed_special=frozenset(),
                     disallowed_special="all") -> list[list[int]]:
        return _batch(lambda s: self.encode(s, allowed_special=allowed_special,
                                            disallowed_special=disallowed_special),
                      text, num_threads)

    def encode_ordinary_batch(self, text, *, num_threads=8) -> list[list[int]]:
        return _batch(self.encode_ordinary, text, num_threads)

    def decode_batch(self, batch, *, errors="replace", num_threads=8) -> list[str]:
        return _batch(lambda ids: self.decode(ids, errors), batch, num_threads)

    def decode_bytes_batch(self, batch, *, num_threads=8) -> list[bytes]:
        return _batch(self.decode_bytes, batch, num_threads)
