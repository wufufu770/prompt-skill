#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""R6 哈希账登记器：扫描 route-*-hashes-src-*.tsv.gz，流式数行 + sha256 指纹，幂等登记。

用法:
  python3 register.py --route a --path <哈希账目录> [--pattern 'route-a-hashes-src-*.tsv.gz']

设计约束:
  - 零全量载入：gzip 流式行计数（行数即账行数，与重提哈希解耦——R6 只登记不重提）;
  - sha256 对 .gz 原字节计算（账件指纹，防重复登记/篡改）;
  - 幂等：registry 已有相同 (file, sha256) 则跳过;
  - 侧车优先：若同目录存在 <file>.rows 或 <file>.meta.json（含 rows 字段）则直接采用。
"""
import argparse, gzip, hashlib, json, os, re, sys, time

REG_COLS = ["registered_at", "route", "source", "batch", "file", "rows", "sha256", "bytes", "status"]
FNAME_RE = re.compile(r"route-(?P<route>[abc])-hashes-src-(?P<src>.+?)(?:-b(?P<batch>\d+))?\.tsv\.gz$")

def parse_name(fn):
    m = FNAME_RE.search(fn)
    if not m:
        return None, "NA"
    src = m.group("src")
    batch = f"b{m.group('batch')}" if m.group("batch") else "NA"
    return src, batch

def sidecar_rows(path):
    r = path + ".rows"
    if os.path.exists(r):
        try:
            return int(open(r).read().strip()), "sidecar"
        except Exception:
            pass
    mj = path + ".meta.json"
    if os.path.exists(mj):
        try:
            d = json.load(open(mj))
            for k in ("rows", "row_count", "lines", "kept"):
                if k in d:
                    return int(d[k]), "sidecar"
        except Exception:
            pass
    return None, "stream"

def count_rows_stream(path):
    n = 0
    with gzip.open(path, "rb") as f:
        for _ in f:
            n += 1
    return n

def sha256_file(path, buf=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(buf)
            if not b:
                break
            h.update(b)
    return h.hexdigest()

def load_registry(reg_path):
    seen, lines = set(), []
    if os.path.exists(reg_path):
        with open(reg_path, encoding="utf-8") as f:
            head = f.readline()
            for ln in f:
                ln = ln.rstrip("\n")
                if not ln:
                    continue
                cols = ln.split("\t")
                lines.append(ln)
                if len(cols) >= 8:
                    seen.add((cols[4], cols[6]))
    return seen, lines

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--route", required=True, choices=["a", "b", "c"])
    ap.add_argument("--path", required=True, help="哈希账所在目录")
    ap.add_argument("--pattern", default=None, help="默认 route-<r>-hashes-src-*.tsv.gz")
    args = ap.parse_args()

    pat = args.pattern or f"route-{args.route}-hashes-src-*.tsv.gz"
    rx = re.compile("^" + re.escape(pat).replace(r"\*", ".*") + "$")
    reg = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"route-{args.route}", "registry.tsv")
    os.makedirs(os.path.dirname(reg), exist_ok=True)
    seen, lines = load_registry(reg)

    files = sorted(fn for fn in os.listdir(args.path) if rx.match(fn))
    if not files:
        print(f"[warn] no files matched {pat} in {args.path}")
    new = skip = 0
    for fn in files:
        p = os.path.join(args.path, fn)
        src, batch = parse_name(fn)
        src = src or "NA"
        sha = sha256_file(p)
        if (fn, sha) in seen:
            skip += 1
            continue
        size = os.path.getsize(p)
        rows, how = sidecar_rows(p)
        status = "ok" if rows is not None else ("stream" if how == "stream" else "no-rows")
        if rows is None:
            rows = count_rows_stream(p)
        ts = time.strftime("%Y-%m-%dT%H:%M:%S+08:00")
        lines.append("\t".join([ts, args.route, src, batch, fn, str(rows), sha, str(size), status]))
        new += 1
        print(f"[reg] route-{args.route} src={src} batch={batch} rows={rows} sha={sha[:12]}… size={size/1e6:.2f}MB {('sidecar' if how=='sidecar' else 'stream-count')}")
    with open(reg, "w", encoding="utf-8") as f:
        f.write("\t".join(REG_COLS) + "\n")
        for ln in lines:
            f.write(ln + "\n")
    print(f"[done] route-{args.route}: new={new} skipped={skip} total={len(lines)} -> {reg}")

if __name__ == "__main__":
    main()
