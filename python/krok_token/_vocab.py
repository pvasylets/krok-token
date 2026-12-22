"""Load only the public, version-pinned o200k_base rank file."""
import hashlib
import os
import tempfile
from pathlib import Path

URL = "https://openaipublic.blob.core.windows.net/encodings/o200k_base.tiktoken"
DIGEST = "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d"
CACHE_KEY = "fb374d419588a4632f3f557e76b4b70aebbca790"
SIZE = 3613922


def _valid(data):
    return len(data) == SIZE and hashlib.sha256(data).hexdigest() == DIGEST


def _read(path):
    with path.open("rb") as f:
        return f.read(SIZE + 1)


def _download():
    from urllib.request import urlopen

    try:
        with urlopen(URL, timeout=30) as response:
            data = response.read(SIZE + 1)
    except OSError as exc:
        raise RuntimeError(
            f"Cannot download {URL}. Check your connection or set KROK_TOKEN_VOCAB "
            "to a local o200k_base.tiktoken file."
        ) from exc
    if not _valid(data):
        raise ValueError("Invalid o200k_base download. Check the connection and retry.")
    return data


def load():
    local = os.environ.get("KROK_TOKEN_VOCAB")
    if local:
        data = _read(Path(local).expanduser())
        if not _valid(data):
            raise ValueError("KROK_TOKEN_VOCAB does not match the official o200k_base file")
        return data

    cache = os.getenv("KROK_TOKEN_CACHE_DIR")
    directory = Path(cache).expanduser() if cache else Path.home() / ".cache" / "krok-token"
    path = directory / CACHE_KEY
    shared = os.getenv("TIKTOKEN_CACHE_DIR", os.getenv("DATA_GYM_CACHE_DIR"))
    if shared is None:
        shared = os.path.join(tempfile.gettempdir(), "data-gym-cache")
    for candidate in ([path, Path(shared) / CACHE_KEY] if shared else [path]):
        try:
            data = _read(candidate)
        except OSError:
            continue
        if _valid(data):
            return data
    data = _download()
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as tmp:
            tmp.write(data)
        os.replace(tmp.name, path)
    except OSError:
        # A read-only filesystem should not prevent in-memory use.
        pass
    return data
