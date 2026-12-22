import pickle

import pytest
import tiktoken
import krok_token as k
from krok_token import _vocab

ref = tiktoken.get_encoding("o200k_base")
enc = k.get_encoding("o200k_base")


@pytest.mark.parametrize("model", [
    "gpt-4o", "gpt-4o-mini", "gpt-4o-2024-08-06", "gpt-4.1", "gpt-4.1-nano",
    "gpt-5", "gpt-5-mini", "o1", "o3", "o4-mini", "chatgpt-4o-latest",
])
def test_model_lookup(model):
    assert k.encoding_name_for_model(model) == tiktoken.encoding_name_for_model(model)
    assert k.encoding_for_model(model) is enc
    assert k.list_encoding_names() == [enc.name]
    assert pickle.loads(pickle.dumps(enc)) is enc


def test_unknown():
    for model in ["gpt-4", "gpt-3.5-turbo", "unknown", "gpt-oss-20b"]:
        with pytest.raises(KeyError):
            k.encoding_for_model(model)
    with pytest.raises(KeyError):
        enc.decode([199998])
    with pytest.raises(KeyError):
        enc.decode([2**32-1])
    with pytest.raises(KeyError):
        enc.encode_single_token("this is not one token")
    with pytest.raises(KeyError):
        enc.encode_single_token(b"")
    with pytest.raises(ValueError):
        enc.encode_batch([], num_threads=0)


@pytest.mark.parametrize("options", [
    {}, {"allowed_special": "all"}, {"allowed_special": {"<|endoftext|>"}},
    {"disallowed_special": ()}, {"disallowed_special": {"hello"}},
    {"allowed_special": {"<|endofprompt|>"}, "disallowed_special": ()},
    {"allowed_special": "all", "disallowed_special": {"<|endoftext|>"}},
])
def test_marker_policy(options):
    for text in ["", "hi", "hello", "汉字👋", "<|endoftext|>", "abc<|endofprompt|>z",
                 "x<|endoftext|><|endofprompt|>y", "<|other|>", "a\ud800z", "\ud83d\udc4b"]:
        try:
            expected = ref.encode(text, **options)
        except ValueError:
            with pytest.raises(ValueError):
                enc.encode(text, **options)
        else:
            assert enc.encode(text, **options) == expected
            assert enc.decode(expected) == ref.decode(expected)
            assert enc.decode_bytes(expected) == ref.decode_bytes(expected)


def test_batch_and_special_tokens():
    texts = ["Привет!", "a\x00b", "", "東京", "hello<|endoftext|>", "👩🏾‍💻"]
    ids = ref.encode_batch(texts, allowed_special="all")
    assert enc.encode_batch(texts, allowed_special="all") == ids
    assert enc.encode_ordinary_batch(texts) == ref.encode_ordinary_batch(texts)
    assert enc.decode_batch(ids) == texts
    assert enc.decode_bytes_batch(ids) == ref.decode_bytes_batch(ids)
    assert enc.name == ref.name and enc.n_vocab == ref.n_vocab
    assert enc.eot_token == ref.eot_token and enc.max_token_value == ref.max_token_value
    assert enc.special_tokens_set == ref.special_tokens_set
    for row in ids:
        assert enc.decode_tokens_bytes(row) == ref.decode_tokens_bytes(row)
        for token in row:
            assert enc.is_special_token(token) == ref.is_special_token(token)
            assert enc.encode_single_token(ref.decode_single_token_bytes(token)) == token
    partial = [ref.encode_single_token(b"\xff")]
    assert enc.decode(partial) == ref.decode(partial)
    with pytest.raises(UnicodeDecodeError):
        enc.decode(partial, errors="strict")


def test_offline_and_corrupt_files(tmp_path, monkeypatch):
    ranks = _vocab.load()
    monkeypatch.setenv("KROK_TOKEN_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("TIKTOKEN_CACHE_DIR", "")
    monkeypatch.delenv("KROK_TOKEN_VOCAB", raising=False)
    monkeypatch.setattr(_vocab, "_download", lambda: ranks)
    path = tmp_path / _vocab.CACHE_KEY
    path.write_bytes(b"bad")
    assert _vocab.load() == ranks == path.read_bytes()
    monkeypatch.setattr(_vocab, "_download", lambda: pytest.fail("unexpected network"))
    assert _vocab.load() == ranks
    monkeypatch.setenv("KROK_TOKEN_VOCAB", str(path))
    assert _vocab.load() == ranks
    path.write_bytes(b"truncated")
    with pytest.raises(ValueError):
        _vocab.load()
    with pytest.raises(ValueError):
        k.Encoding(b"not ranks")


def test_bad_download(monkeypatch):
    import io
    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **kw: io.BytesIO(b"bad"))
    with pytest.raises(ValueError):
        _vocab._download()


def test_no_connection(monkeypatch):
    import urllib.request

    def offline(*args, **kwargs):
        raise OSError("offline")

    monkeypatch.setattr(urllib.request, "urlopen", offline)
    with pytest.raises(RuntimeError, match="KROK_TOKEN_VOCAB"):
        _vocab._download()
