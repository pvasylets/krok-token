"""Paired, single-thread, end-to-end Python API measurements."""
import argparse
import gc
import hashlib
import importlib.metadata
import json
import math
import platform
import random
import statistics
import sys
import time
from itertools import zip_longest
from pathlib import Path

import krok_token
import tiktoken
from corpora import cases, examples, digest, FINAL

median = statistics.median

def validate(data, ref, enc, seed):
    for kind, size, docs in data:
        for index, doc in enumerate(docs):
            expected = ref.encode_ordinary(doc)
            for name in ("encode_ordinary", "encode", "_baseline"):
                if name == "_baseline" and not hasattr(enc, name):
                    continue
                got = getattr(enc, name)(doc)
                if got != expected:
                    pos = next(i for i, pair in enumerate(zip_longest(got, expected)) if pair[0]!=pair[1])
                    raise ValueError(f"{seed=} {kind=} {size=} {index=} {name=} {pos=} {doc[:120]!r} {expected[pos:pos+4]} != {got[pos:pos+4]}")
            if enc.count_ordinary(doc)!=len(expected):
                raise ValueError(f"count mismatch {seed=} {kind=} {size=} {index=}")

def timed(fn, docs, loops):
    start = time.perf_counter_ns()
    for _ in range(loops):
        for doc in docs:
            fn(doc)
    return time.perf_counter_ns()-start

def measure(fns, docs, pairs, floor_ns, reverse):
    for fn in fns:
        timed(fn,docs,1)
    loops=1
    while True:
        t=timed(fns[1],docs,loops)
        if t>=floor_ns/8:
            break
        loops*=max(2,min(64,math.ceil(floor_ns/(8*t))))
    loops=max(1,math.ceil(loops*1.12*floor_ns/t))
    samples=[]
    for i in range(pairs):
        order=[1,0] if (i+reverse)%2 else [0,1]
        pair=[0,0]
        for j in order:
            pair[j]=timed(fns[j],docs,loops)
        samples.append([loops,*pair])
        if min(pair)<floor_ns:
            loops=math.ceil(loops*1.12*floor_ns/min(pair))
    return samples

def summarize(samples, nbytes, ntokens):
    ratios=[a/b for _,a,b in samples]
    row=dict(speedup=median(ratios), mad=median(abs(x-median(ratios)) for x in ratios))
    for j,key in enumerate(("reference","krok"),1):
        seconds=median(s[j]/s[0] for s in samples)*1e-9
        row[key]={"MB_s":nbytes/seconds/1e6,"tokens_s":ntokens/seconds}
    return row

def aggregate(rows):
    rng=random.Random(92667)
    cells=[[a/b for _,a,b in r["samples"]] for r in rows]
    draws=sorted(statistics.geometric_mean(median(rng.choices(c,k=len(c))) for c in cells) for _ in range(5000))
    return dict(geomean=statistics.geometric_mean(map(median,cells)),
                ci95=[draws[125],draws[4874]], wins=sum(median(c)>1 for c in cells), cells=len(cells))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--mode",choices=("openai","adapter","count","encode"),default="openai")
    parser.add_argument("--seed",type=int,default=FINAL)
    parser.add_argument("--smoke",action="store_true",help="quick correctness & timing check only")
    parser.add_argument("--quick",action="store_true",help="15 pairs, 10 ms calibration for package checks")
    parser.add_argument("--reverse",action="store_true",help="reverse corpus order and first pair")
    parser.add_argument("--real",action="store_true",help="measure installed CPython sources separately")
    args=parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output path to preserve measurements")
    ref=tiktoken.get_encoding("o200k_base")
    enc=krok_token.get_encoding("o200k_base")
    data=list(examples() if args.real else cases(args.seed))
    if not data:
        parser.error("No corpus")
    if args.reverse:
        data.reverse()
    validate(data, ref, enc, args.seed)
    print(f"Verified {sum(len(d) for _,_,d in data)} documents",flush=True)
    if args.mode=="count":
        fns=(lambda s:len(ref.encode_ordinary(s)),enc.count_ordinary)
    elif args.mode=="encode":
        fns=(ref.encode,enc.encode)
    elif args.mode=="adapter":
        if not hasattr(enc, "_baseline"):
            parser.error("Rebuild with --features bench-stages for adapter mode")
        fns=(enc._baseline,enc.encode_ordinary)
    else:
        fns=(ref.encode_ordinary,enc.encode_ordinary)
    pairs,ms=(3,2) if args.smoke else (15,10 if args.quick else 100)
    root=Path(__file__).resolve().parents[1]
    files=sorted((root/'src').glob('*.rs'))+[root/n for n in ('build.rs','Cargo.lock','Cargo.toml','pyproject.toml','bench/corpora.py','bench/run.py')]
    files.extend(sorted((root/"python"/"krok_token").glob("*.py")))
    rows=[]
    report=dict(python=sys.version.split()[0],platform=platform.platform(),seed=args.seed,mode=args.mode,
                cpu=platform.machine(), tiktoken=tiktoken.__version__,krok=importlib.metadata.version("krok-token"),
                corpus="stdlib" if args.real else "generated",reverse=args.reverse,
                files={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files},
                target_ms=ms,pairs=pairs,rows=rows)
    args.output.parent.mkdir(exist_ok=True,parents=True)
    for i,(kind, size, docs) in enumerate(data):
        nbytes=sum(len(d.encode()) for d in docs)
        ntokens=sum(len(ref.encode_ordinary(d)) for d in docs)
        gc.collect()
        gc.disable()
        try:
            samples=measure(fns,docs,pairs,ms*10**6,(i+args.reverse)%2)
        finally:
            gc.enable()
        row=dict(kind=kind,size=size,documents=len(docs),sha256=digest(docs),bytes=nbytes,
                 tokens=ntokens,samples=samples,**summarize(samples,nbytes,ntokens))
        rows.append(row)
        print(f"{kind:28s} {size:6d}  {row['speedup']:5.2f}x  {row['krok']['MB_s']:6.1f} MB/s",flush=True)
        args.output.write_text(json.dumps(report,indent=2)+"\n")
    report["summary"]=aggregate(rows)
    args.output.write_text(json.dumps(report,indent=2)+"\n")
    print(report["summary"])

if __name__=="__main__":
    main()
