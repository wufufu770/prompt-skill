#!/usr/bin/env python3
"""
golden_query.py —— 范式卡检索（v2.1）

v1 → v2 的变化：
  1. 数据源从 golden-examples.jsonl（entry，两路异构）换成 paradigms.jsonl（范式卡，
     schema v2 统一字段）。检索参数一套打通两路：
       v1: --capability 六域（A 路）/ --domain 细分（仅 C 路），两套语义
       v2: --capability 六域（两路）/ --domain 细分（两路，A 路为 <族>-通用）
  2. 默认排序改为「C 路真知识优先」——C 路是可直接复用的领域知识，
     A 路是形态范式（骨架）。检索结果里 is_skeleton=true 的卡会显式警告。
  3. --stats 库存总览按范式卡口径重算。

用法:
    python3 scripts/golden_query.py --stats
    python3 scripts/golden_query.py --capability code --limit 3
    python3 scripts/golden_query.py --domain 方法论-数据工程 --route C
    python3 scripts/golden_query.py --kw sha256 --limit 5
    python3 scripts/golden_query.py --id PCC1234567890
"""
import argparse
import json
import os
import re
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
DEFAULT_DATA = os.path.join(PKG, "references", "paradigms.jsonl")

CAPABILITIES = ["qa", "instruction", "code", "reasoning", "writing", "dialogue"]
SKELETON_WARN = "⚠ 这是形态范式骨架（pattern 是要点框架），不是成品答案，禁止照抄交付。"


def load(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                rows.append(json.loads(ln))
    return rows


def sort_key(c):
    """C 路真知识优先 → 同路按 capability/domain/id 稳定排序"""
    return (0 if (c["route"] == "C" and not c["is_skeleton"]) else 1,
            c["route"], c["capability"], c["domain"], c["id"])


def filter_cards(cards, args):
    out = cards
    if args.capability:
        out = [c for c in out if c["capability"] == args.capability]
    if args.domain:
        out = [c for c in out if args.domain in c["domain"]]
    if args.route:
        out = [c for c in out if c["route"] == args.route.upper()]
    if args.tier:
        out = [c for c in out if c.get("quality_tier") == args.tier.upper()]
    if args.difficulty:
        out = [c for c in out if c.get("difficulty") == args.difficulty]
    if args.lang:
        out = [c for c in out if args.lang in (c.get("langs") or [])]
    if args.real:
        out = [c for c in out if not c["is_skeleton"]]
    if args.skeleton:
        out = [c for c in out if c["is_skeleton"]]
    if args.id:
        out = [c for c in out if args.id in c["id"]]
    if args.kw:
        kw = args.kw.lower()
        def hit(c):
            hay = " ".join([c.get("pattern", ""), c.get("domain", ""),
                             c.get("provenance_note", ""),
                             " ".join(a.get("prompt_excerpt", "") for a in c.get("applies_to", [])),
                             (c.get("source_ref") or {}).get("dataset", "") or ""]).lower()
            return kw in hay
        out = [c for c in out if hit(c)]
    return out


def print_stats(cards):
    by_route = Counter(c["route"] for c in cards)
    real = [c for c in cards if not c["is_skeleton"]]
    print("总数: %d" % len(cards))
    print("路由:   " + "  ".join("%s:%d" % (k, v) for k, v in sorted(by_route.items())))
    print("知识层: 真知识 %d 张 | 形态骨架 %d 张"
          % (len(real), len(cards) - len(real)))
    caps = Counter(c["capability"] for c in cards)
    print("能力域: " + " ".join("%s:%d" % (k, caps.get(k, 0)) for k in CAPABILITIES))
    tiers = Counter(c.get("quality_tier") for c in cards if c.get("quality_tier"))
    diffs = Counter(c.get("difficulty") for c in cards if c.get("difficulty"))
    print("质量档: " + (" ".join("%s:%d" % (k, v) for k, v in sorted(tiers.items())) or "(无)"))
    print("难度:   " + (" ".join("%s:%d" % (k, v) for k, v in sorted(diffs.items())) or "(无)"))
    langs = Counter()
    for c in cards:
        for l in (c.get("langs") or []):
            langs[l] += 1
    print("语种:   " + (" ".join("%s:%d" % (k, v) for k, v in sorted(langs.items())) or "(闭池未记录)"))
    dom = Counter(c["domain"] for c in cards)
    print("细分领域(前10): " + "  ".join("%s:%d" % (k, v) for k, v in dom.most_common(10)))


def print_card(c, verbose=False):
    flag = "" if not c["is_skeleton"] else "  [形态范式]"
    print("")
    print("── %s  route=%s  %s%s  语种=%s  档=%s  难度=%s  适用=%d"
          % (c["id"], c["route"], c["capability"], flag,
             "/".join(c.get("langs") or []) or "-",
             c.get("quality_tier") or "-", c.get("difficulty") or "-",
             len(c.get("applies_to") or [])))
    print("   领域: %s" % c["domain"])
    if c["is_skeleton"]:
        print("   " + SKELETON_WARN)
    print("   pattern: %s" % c["pattern"])
    for a in (c.get("applies_to") or [])[:2]:
        pe = a.get("prompt_excerpt", "").replace("\n", " ")
        print("   适用例: %s%s" % (pe[:110], "…" if len(pe) > 110 else ""))
    if verbose:
        print("   口径: %s" % c["provenance_note"])
        print("   来源: %s" % json.dumps(c.get("source_ref"), ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=DEFAULT_DATA)
    ap.add_argument("--capability", choices=CAPABILITIES)
    ap.add_argument("--domain", help="细分领域（两路通用，A 路形如 代码-通用）")
    ap.add_argument("--route", choices=["A", "C"])
    ap.add_argument("--tier", help="质量档 S/A/B")
    ap.add_argument("--difficulty", help="难度 低/中/高")
    ap.add_argument("--lang", help="zh/en")
    ap.add_argument("--kw", help="关键词（pattern/领域/适用例/来源）")
    ap.add_argument("--id", help="卡 id 前缀")
    ap.add_argument("--real", action="store_true", help="只要真知识（排除形态骨架）")
    ap.add_argument("--skeleton", action="store_true", help="只要形态骨架")
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--stats", action="store_true", help="库存总览")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    if not os.path.exists(args.data):
        err = "[err] 找不到范式卡库 %s；先跑 scripts/migrate_paradigms.py" % args.data
        print(err, file=sys.stderr)
        return 2

    cards = load(args.data)

    if args.stats:
        print_stats(cards)
        return 0

    hits = filter_cards(cards, args)
    hits.sort(key=sort_key)
    total = len(hits)
    hits = hits[:max(0, args.limit)]

    print("# 命中 %d 条（显示前 %d 条）· 数据源 %s"
          % (total, len(hits), args.data))
    if total:
        real_n = sum(1 for c in filter_cards(cards, args) if not c["is_skeleton"])
        print("# 其中真知识 %d 张优先展示" % real_n)
    for c in hits:
        print_card(c, args.verbose)
    return 0


if __name__ == "__main__":
    sys.exit(main())
