"""Remove local workspace paths in maturin's CycloneDX records before signing."""
import argparse
import base64
import csv
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path


def prepare(source, directory):
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / source.name
    with zipfile.ZipFile(source) as wheel:
        files = {name: wheel.read(name) for name in wheel.namelist() if not name.endswith("/")}
    record, = (n for n in files if n.endswith(".dist-info/RECORD"))
    del files[record]
    if any(n.endswith((".tiktoken", ".dict", ".gz", ".pyc")) for n in files):
        raise ValueError("Unexpected data or bytecode in package")
    for name, data in files.items():
        if name.endswith(".cyclonedx.json"):
            # Change identifiers and dependency references together.
            data = re.sub(rb"path\+file:[^#\x22]+#", b"path+file://.#", data)
            json.loads(data)
            files[name] = data
        if any(path in data for path in (b"/Users/", b"/private/tmp/", b"/var/folders/",
                                         b"/home/runner/", b"\\Users\\runner", b"D:\\a\\")):
            raise ValueError(f"Local build path in {name}. Set RUSTFLAGS as in CONTRIBUTING.md.")
    rows = io.StringIO(newline="")
    writer = csv.writer(rows)
    for name, data in files.items():
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
        writer.writerow([name, "sha256=" + digest, len(data)])
    writer.writerow([record, "", ""])
    files[record] = rows.getvalue().encode()
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED) as out:
        for name, data in files.items():
            out.writestr(name, data)
    print(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    prepare(args.source, args.directory)
