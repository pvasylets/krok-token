"""Deterministic inputs. No files outside the named public CPython sources."""
import hashlib
import json
import random
import sys
import sysconfig
from pathlib import Path

KINDS = ("English", "Russian", "Python", "TypeScript", "JSON", "Markdown", "Unicode")
SIZES = (128, 4096, 65536)
DEV, FINAL = 43201, 86333
EN = ("The next release needs a smaller index so readers can find archived messages. "
      "When the train rolled into town the streets were still wet from the storm. "
      "Our team decided to measure how much time each request spent waiting for data. "
      "She picked up a pencil and started drawing a map of the harbour at night. "
      "Some changes look good in isolation but make the whole system harder to debug.").split()
RU = ("В воскресенье мы вышли на берег реки и пошли по тропинке через лес. "
      "Первые результаты показали почему приложение медленно открывает большие файлы. "
      "Каждый поезд останавливался на маленькой станции всего на несколько минут. "
      "Редактор попросил автора описать самый сложный случай подробно.").split()
MIXED = "今日は 東京駅 你好 世界 한글 café naïve Straße Łódź Привіт مرحبا परिक्षण שלום é ❄️ 👩🏾‍💻 👨‍👨‍👧‍👦 🚉 🏁 ⚡️ 🧑‍🚀 💙 🎉".split()

def document(kind, size, rng):
    parts, total = [], 0
    while total < size:
        n = rng.randrange(100_000)
        ident = rng.choice(("key", "offset", "items", "timestamp", "price", "requestId"))
        if kind in ("Python", "TypeScript"):
            name = f"get_{ident}_{n}_{len(parts)}"
            if kind == "Python":
                line = f'def {name}(row: dict) -> int:\n    value = row.get("{ident}", {n})\n    return int(value) + {n%17}\n\n'
            else:
                line = f'export function {name}(row: Record<string, number>): number {{\n  return (row.{ident} ?? {n}) + {n%17};\n}}\n'
        elif kind == "JSON":
            line = json.dumps({"id":n, "name":" ".join(rng.choices(EN,k=3)), ident:n%201,
                               "active":bool(n%2), "tags":[ident, str(n)]}, separators=(",",":"))
        elif kind == "Markdown":
            line = f"## {ident} {n}\n\n- **Note** {' '.join(rng.choices(EN,k=7))} \x60{ident}\x60 [docs](https://example.org/{n})\n\n"
        else:
            words = {"English":EN, "Russian":RU, "Unicode":MIXED}[kind]
            line = rng.choice(words) + rng.choice((" ", " ", " ", " ", ", ", ".\n"))
        parts.append(line)
        total += len(line.encode()) + (kind == "JSON")
        if total >= size * .72 and size == 128 and kind in ("JSON", "Python","Markdown","TypeScript"):
            break
    return "[" + ",".join(parts) + "]" if kind == "JSON" else "".join(parts)

def cases(seed):
    for kind in KINDS:
        for size in SIZES:
            rng = random.Random(f"{seed}/{kind}/{size}")
            yield kind, size, [document(kind, size, rng) for _ in range({128:128,4096:16,65536:4}[size])]

def examples():
    # Held apart from the synthetic matrix. Compare digests before combining runs.
    root = Path(sysconfig.get_path("stdlib"))
    for name in ("LICENSE.txt", "functools.py", "pathlib/_local.py", "json/decoder.py"):
        f = root / name
        if f.exists():
            text = f.read_bytes().decode()
            yield f"CPython-{sys.version.split()[0]}/{name}", len(text.encode()), [text]

def digest(docs):
    h = hashlib.sha256()
    for doc in docs:
        b = doc.encode()
        h.update(len(b).to_bytes(8, "little"))
        h.update(b)
    return h.hexdigest()
