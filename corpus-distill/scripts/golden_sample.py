#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""golden_sample.py · 范式卡分层抽样工具（corpus-distill v2.1）

从合并金样例库做可复现的分层抽样：按 route/capability/tier 任一键分层，
比例分配（proportional）或等额配额（quota），seed 固定可复现。
工作流 Step 2「取金样例对齐」的批量取件入口；也可用于回灌评测集构建。

用法示例:
  python3 scripts/golden_sample.py --n 60 --by capability --seed 20261222          # 六域比例抽样60条
  python3 scripts/golden_sample.py --n 12 --by capability --mode quota            # 六域各2条
  python3 scripts/golden_sample.py --n 30 --by capability --route C               # 只抽C路
  python3 scripts/golden_sample.py --n 20 --by capability --format ids            # 只输出ID清单

数据源优先级: 环境变量 CORPUS_DISTILL_PARADIGMS > GOLDEN_EXAMPLES > 包内 references/paradigms.jsonl
仅依赖 Python 标准库。
"""
import argparse, json, os, random, sys
from collections import defaultdict
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_JSONL = PKG_ROOT / "references" / "paradigms.jsonl"

STRATA_FIELDS = {"route", "capability", "tier"}


def tier_of(r):
    return r.get("quality_tier") or r.get("difficulty") or "-"


def load_rows(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main():
    ap = argparse.ArgumentParser(description="金样例分层抽样（seed 可复现）")
    ap.add_argument("--jsonl", help="金样例 JSONL 路径（默认包内 references/golden/）")
    ap.add_argument("--n", type=int, required=True, help="抽样总条数")
    ap.add_argument("--by", choices=sorted(STRATA_FIELDS), default="capability", help="分层键（默认 capability）")
    ap.add_argument("--mode", choices=["proportional", "quota"], default="proportional",
                    help="proportional=按层占比分配（大数优先取整）；quota=每层等额 n/层数")
    g = ap.add_argument_group("前置过滤（抽样前缩小层池，AND 语义）")
    g.add_argument("--route", choices=["A", "C"])
    g.add_argument("--capability", help="逗号分隔多值")
    g.add_argument("--tier", help="逗号分隔多值（A=S/A/B，C=低/中/高）")
    ap.add_argument("--real", action="store_true", help="只抽真知识卡（排除形态骨架）")
    ap.add_argument("--skeleton", action="store_true", help="只抽形态骨架卡")
    ap.add_argument("--seed", type=int, default=20261222, help="随机种子（默认 20261222，可复现）")
    ap.add_argument("--format", choices=["json", "ids"], default="json", help="ids=仅输出 ID 清单")
    ap.add_argument("--out", help="输出到文件（默认 stdout）")
    args = ap.parse_args()

    path = Path(args.jsonl or os.environ.get("CORPUS_DISTILL_PARADIGMS") or os.environ.get("GOLDEN_EXAMPLES") or DEFAULT_JSONL)
    if not path.exists():
        sys.exit(f"[error] 范式卡库不存在: {path}")
    rows = load_rows(path)

    caps = set(args.capability.split(",")) if args.capability else None
    tiers = set(args.tier.split(",")) if args.tier else None
    pool = [r for r in rows
            if (not args.route or r.get("route") == args.route)
            and (not caps or (r.get("capability") in caps))
            and (not tiers or tier_of(r) in tiers)
            and (not args.real or not r.get("is_skeleton"))
            and (not args.skeleton or r.get("is_skeleton"))]
    if not pool:
        sys.exit("[error] 过滤后池为空，无法抽样")

    strata = defaultdict(list)
    for r in pool:
        key = r.get("route") if args.by == "route" else (
            r.get("capability") if args.by == "capability" else tier_of(r))
        strata[key].append(r)

    n = min(args.n, len(pool))
    rng = random.Random(args.seed)
    keys = sorted(strata)  # 排序保证同 seed 跨平台可复现

    if args.mode == "quota":
        base, extra = divmod(n, len(keys))
        alloc = {k: base for k in keys}
        for k in keys[:extra]:
            alloc[k] += 1
    else:  # proportional：最大余数法
        raw = {k: n * len(v) / len(pool) for k, v in strata.items()}
        alloc = {k: int(raw[k]) for k in keys}
        rema = sorted(keys, key=lambda k: (-(raw[k] - alloc[k]), k))
        for k in rema[: n - sum(alloc.values())]:
            alloc[k] += 1

    picked = []
    for k in keys:
        take = min(alloc[k], len(strata[k]))  # 层池不足则全取
        picked.extend(rng.sample(strata[k], take))

    # 不足额时（层池受限）从剩余池补齐，仍受 seed 控制
    if len(picked) < n:
        rest = [r for r in pool if r not in picked]
        picked.extend(rng.sample(rest, min(n - len(picked), len(rest))))

    picked.sort(key=lambda r: (r.get("route", ""), r["id"]))
    report = [f"# 抽样 {len(picked)} 条 · by={args.by} mode={args.mode} seed={args.seed} 池={len(pool)}"]
    report += [f"#   {k}: 配额 {alloc[k]} 实取 {min(alloc[k], len(strata[k]))}" for k in keys]
    report += [f"#   数据源 {path}"]

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write("\n".join(report) + "\n")
            for r in picked:
                f.write((r["id"] + "\n") if args.format == "ids"
                        else json.dumps(r, ensure_ascii=False) + "\n")
        print(f"[ok] 已写出 {len(picked)} 条 → {args.out}")
    else:
        print("\n".join(report))
        for r in picked:
            print(r["id"] if args.format == "ids" else json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    import signal
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # 守门前置：下游 head/grep 截断管道时静默退出
    main()
