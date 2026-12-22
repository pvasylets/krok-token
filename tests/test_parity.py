from itertools import zip_longest
import os
import random

import pytest
import tiktoken
import krok_token

ref = tiktoken.get_encoding("o200k_base")
enc = krok_token.get_encoding("o200k_base")

def compare(text, tag):
    expected = ref.encode_ordinary(text)
    actual = enc.encode_ordinary(text)
    if actual != expected:
        first = next(i for i, pair in enumerate(zip_longest(actual, expected)) if pair[0] != pair[1])
        pytest.fail(f"{tag} at token {first}: {text[:250]!r}, got {actual[first:first+5]}, expected {expected[first:first+5]}")
    assert enc.count_ordinary(text) == len(expected), (tag,text[:100])
    assert type(actual) is list

@pytest.mark.parametrize("text", [
    "", "\0", "Привет, мир! 👋", "łódź", "私の名前は", "किताब 👍🏽", "👩🏻‍💻 🇵🇱", "e\u0301 é",
    "ab\t \r\n  \n      \r ///\n/ x", "what's I'm you'VE it'ſ", "AБc中文DE",
    "<|endoftext|><|endofprompt|>", "٢۳Ⅶ45６78", "a" * 8192, " " * 16384, "💚"*1200,
    " #!/usr/bin/env python\nx = 'hello'\n", "{}\r\n\n", "\u0301B\u0301C\u0301DE",
])
def test_examples(text):
    compare(text,"edge")

def test_api():
    with pytest.raises(ValueError):
        krok_token.get_encoding("cl100k_base")
    for x in [None, b"abc", 43]:
        with pytest.raises(TypeError):
            enc.encode_ordinary(x)
    with pytest.raises(UnicodeError):
        enc.encode_ordinary("\ud800")
    ids = enc.encode_ordinary("hello")
    ids.clear()
    compare("hello","fresh list")

def test_random():
    seed = int(os.getenv("KROK_SEED", 43201))
    rng = random.Random(seed)
    alphabet = list("aBZbS'sR_\n\r\t !/1234éąЯю猫💚\0\u2003\u00a0\u0301\u200dĹʰʼ₁¼٣ᄀﾊนִ")
    alphabet += ["'ve", "'LL", "\r\n", "  ", "👨‍👨‍👦", "東京", "🤾🏿", "HTTP", "🫠", "‍"]
    for i in range(int(os.getenv("KROK_CASES", 10000))):
        size = rng.randrange(1,110)
        if i%4==0:
            s = "".join(chr(rng.randrange(128)) for _ in range(size))
        elif i%4==1:
            s = "".join(chr(x) for x in (rng.randrange(0x110000) for _ in range(size)) if not 0xd800<=x<=0xdfff)
        else:
            s = "".join(rng.choices(alphabet,k=size))
        compare(s,(seed,i))
