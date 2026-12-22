#!/usr/bin/env python3
"""
migrate_paradigms.py —— 把 references/golden/golden-examples.jsonl（v1：759 条双路异构 entry）
迁移为 references/paradigms.jsonl（v2：范式卡，每卡 = 内容本体 pattern + 适用场景 applies_to）。

v1 → v2 的三个关键转换：
  1. entry → card：同骨架的多条 entry 合并成一张卡。实测 A 路 390 条清洗后只对应
     48 张形态范式卡、C 路 369 条对应 366 张真知识卡 → 合并后 414 张卡，信息不丢。
  2. 清洗 prompt 注入：A 路 response 是「模板 + 注入的 prompt 片段」拼出来的
     （如 "…列两个易错边界（如import csv ... read_csv('outpu…）→ 如有更优算法…"）。
     片段是噪声，清洗后 pattern 只留可复用的形态骨架。
  3. 公共口径外提：每条 150-250 字符的口径长句（全库 153 KB、约 90% 重复）
     改为 source_ref.provenance_key 索引 references/provenance-policy.md。

C 路 pattern 原样保留（是真答案，清洗会损坏信息）。

幂等：重复执行输出字节一致。
用法：
    python3 scripts/migrate_paradigms.py [--in FILE] [--out FILE] [--index FILE]
                                         [--max-applies N] [--dry-run]
"""
import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
REF = os.path.join(PKG, "references")

DEFAULT_IN = os.path.join(REF, "golden", "golden-examples.jsonl")
DEFAULT_OUT = os.path.join(REF, "paradigms.jsonl")
DEFAULT_INDEX = os.path.join(REF, "paradigms-index.tsv")

DOMAIN_BY_CAPABILITY = {
    "qa": "知识-通用", "instruction": "指令-通用", "code": "代码-通用",
    "reasoning": "推理-通用", "writing": "写作-通用", "dialogue": "对话-通用",
}

# ---- A 路 pattern 清洗：剥离注入的 prompt 片段 --------------------------------
# 关键：A 路 response 是「模板 + prompt 原文片段」拼出来的，而 prompt 就在同一条记录里。
# 因此用「原文定位删除」而非启发式：
#   1. 把 prompt 与 response 的空白归一后，按 prompt 的长前缀在 response 里定位并删除
#   2. 清掉残留的省略号、悬空括号、破折号残迹
# 3. 兜底：仍带 "…" 的，按标记回溯剔除
_MARKERS = ("（", "(", "如", "for ", "e.g.")
_MAX_LOOKBACK = 240


def _norm_ws(s):
    return re.sub(r"\s+", " ", s or "").strip()


def _looks_like_injection(seg):
    s = seg.strip()
    if len(s) < 10:
        return False
    if any(t in s for t in ("import ", "def ", "SELECT ", "function", "#", "=", "{", "}")):
        return True
    words = s.split()
    if len(words) >= 5 and sum(w.isalpha() for w in words) / max(len(words), 1) > 0.7:
        return True
    return len(s) >= 40


def _balance_brackets(s):
    for op, cl in (("(", ")"), ("（", "）")):
        while s.count(op) > s.count(cl):
            i = s.rfind(op)
            s = s[:i] + s[i + 1:]
    return s


def _strip_ellipsis_injections(s):
    for _ in range(16):
        i = s.find("…")
        if i < 0:
            break
        head = s[:i]
        cands = sorted({head.rfind(m) for m in _MARKERS if head.rfind(m) >= 0})
        hit = -1
        for j in sorted(cands, reverse=True):
            if (i - j) > _MAX_LOOKBACK:
                continue
            if _looks_like_injection(head[j:]):
                hit = j
                break
        if hit < 0:
            nxt = s.find("…", i + 1)
            if nxt < 0:
                break
            s = s[:i] + "…" + s[i + 1:]
            continue
        s = head[:hit] + s[i + 1:]
    return s


def _lcs(a, b, cap=600):
    """最长公共子串（a 的子串且出现在 b 中）——用于精确定位注入的 prompt 片段。
    a 是 prompt（长），b 是 response（短）；长度超上限时跳过，退回前缀锚定。"""
    if not a or not b or len(a) > cap or len(b) > cap:
        return ""
    prev = [0] * (len(b) + 1)
    best, best_end = 0, 0
    for i in range(1, len(a) + 1):
        cur = [0] * (len(b) + 1)
        ai = a[i - 1]
        for j in range(1, len(b) + 1):
            if ai == b[j - 1]:
                cur[j] = prev[j - 1] + 1
                if cur[j] > best:
                    best, best_end = cur[j], i
        prev = cur
    return a[best_end - best:best_end]


def clean_pattern(response, prompt=""):
    """把 '模板 + 注入 prompt 片段' 还原为纯模板"""
    s = _norm_ws(response)
    p = _norm_ws(prompt)

    # 1) 原文定位删除。A 路 response 是「模板 + prompt 片段」拼出来的，而 prompt 就在
    #    同一条记录里，因此用原文定位而非启发式：
    #    1a) 首词锚定 —— prompt 常被嵌在句中（"audience for Can you write ..."），
    #        先用 prompt 首词定位，再按公共前缀长度精确切掉；
    #    1b) 前缀候选 —— response 里嵌的可能是 prompt 的空白归一后长前缀；截断点常切在
    #        词中间（p[:60] 末尾 "do" vs 响应里的 "Don"），故同时试词边界回退候选。
    if p:
        head_word = p.split(" ", 1)[0]
        if len(head_word) >= 4:
            at = s.find(head_word)
            if at >= 0:
                n = 0
                for x, y in zip(p, s[at:]):
                    if x != y:
                        break
                    n += 1
                if n >= 12:
                    s = s[:at] + " " + s[at + n:]
        cands = []
        for n in (len(p), 120, 100, 90, 80, 70, 60, 50, 40, 30, 24, 18, 14):
            n = min(n, len(p))
            c = p[:n]
            if len(c) < 10:
                continue
            cands.append(c)
            cut = c.rsplit(" ", 1)[0]
            if len(cut) >= 10 and cut != c:
                cands.append(cut)
        for cand in cands:
            if cand in s:
                s = s.replace(cand, " ")
                break

    # 1c) 最长公共子串精确定位：注入片段未必是 prompt 的前缀（可能是中段或后缀），
    #     LCS 能直接定位到它，删掉即可，不依赖任何启发式。
    if p:
        # 阈值 10 是实测出的安全线：更低的阈值会把模板里的通用词也当残片剔掉，
        # 导致原本相同的模板被拆成不同卡片（实测阈值 4 时 48 种 -> 277 种）。
        frag = _lcs(p, s)
        if len(frag) >= 10:
            s = s.replace(frag, " ")

    # 2) 兜底剔除仍带 "…" 的注入
    s = _strip_ellipsis_injections(s)

    # 3) 清理残迹
    s = s.replace("…", "")
    s = re.sub(r"[-—–]\s*[,，]\s*", "", s)
    s = re.sub(r"[（(]\s*[，,、]\s*[）)]", "", s)
    s = re.sub(r"\s*([，,、;；])\s*\1+", r"\1", s)
    s = re.sub(r"[,，]\s*(?=[，,、;；])", "", s)
    s = _balance_brackets(s)
    s = re.sub(r"\s{2,}", " ", s)
    s = re.sub(r"\s*([，,、;；])\s*$", "", s)
    s = s.strip(" -—–、，,;；")
    return s.strip()


def skeleton_key(pattern):
    return hashlib.sha256(pattern.encode("utf-8")).hexdigest()[:10].upper()


def domain_of(raw_domain, capability):
    d = (raw_domain or "").strip()
    if d:
        return d
    return DOMAIN_BY_CAPABILITY.get(capability, "通用-未分类")


TIER_ORDER = {"S": 0, "A": 1, "B": 2}


def build_card(route, key, group, max_applies):
    """group: 同 pattern 的 v1 entry 列表"""
    caps = {r.get("capability") or r.get("task_type") or "qa" for r in group}
    capability = sorted(caps)[0] if len(caps) == 1 else "qa"

    if route == "A":
        pattern = clean_pattern(group[0].get("response") or "", group[0].get("prompt") or "")
        tiers = [r.get("quality_tier") for r in group if r.get("quality_tier")]
        tier = sorted(tiers, key=lambda t: TIER_ORDER.get(t, 9))[0] if tiers else None
        scores = [r.get("quality_score") for r in group if isinstance(r.get("quality_score"), (int, float))]
        score = max(scores) if scores else None
        langs = sorted({r.get("lang") for r in group if r.get("lang") in ("zh", "en")})
        prov = "A 路原文摘录 + 模型生成骨架（口径 A-1）"
        is_skeleton = True
    else:
        pattern = (group[0].get("response") or "").strip()
        tier = None
        score = None
        langs = []
        prov = "C 路在盘实体，闭池口径（口径 C-2）"
        is_skeleton = False

    applies = []
    for r in group:
        src = r.get("source") or {}
        ap = {
            "prompt_excerpt": (r.get("prompt") or "")[:240],
            "dataset": src.get("dataset") or (None if route == "C" else "unknown"),
            "entry_sample_id": src.get("entry_sample_id"),
            "sha256_16": src.get("sha256_16"),
            "lang": r.get("lang"),
            "tier": r.get("quality_tier"),
        }
        if route == "C":
            ap["dataset"] = "routeC-知识核切片"
            ap["note"] = (r.get("source_note") or "")[:160]
        applies.append({k: v for k, v in ap.items() if v is not None})
    applies.sort(key=lambda a: (a.get("lang") or "~", a.get("dataset") or "~",
                                 a.get("prompt_excerpt", "")[:40]))

    first = group[0]
    src0 = first.get("source") or {}
    source_ref = {
        "provenance_key": "A-1" if route == "A" else "C-2",
        "dataset": src0.get("dataset") or ("routeC-知识核切片" if route == "C" else "unknown"),
        "wave": src0.get("wave"),
        "entry_sample_id": src0.get("entry_sample_id"),
        "sha256_16": src0.get("sha256_16"),
        "note": "",
    }
    source_ref = {k: v for k, v in source_ref.items() if v is not None}

    card = {
        "schema_version": 2,
        "id": "PC%s%s" % (route, key),
        "route": route,
        "capability": capability,
        "domain": domain_of(first.get("domain"), capability),
        "quality_tier": tier,
        "difficulty": first.get("difficulty") if route == "C" else None,
        "score": score,
        "langs": langs,
        "pattern": pattern,
        "is_skeleton": is_skeleton,
        "applies_to": applies[:max_applies],
        "provenance_note": prov,
        "source_ref": source_ref,
    }
    if route == "A" and first.get("response_requirements_derived"):
        card["response_requirements_derived"] = first["response_requirements_derived"]
    return card


INDEX_HEADER = ["id", "route", "capability", "domain", "quality_tier", "difficulty",
                "langs", "is_skeleton", "applies", "pattern_chars"]


def index_row(c):
    return [c["id"], c["route"], c["capability"], c["domain"],
            c["quality_tier"] or "", c["difficulty"] or "",
            ",".join(c.get("langs") or []),
            "1" if c["is_skeleton"] else "0",
            str(len(c["applies_to"])), str(len(c["pattern"]))]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", dest="infile", default=DEFAULT_IN)
    ap.add_argument("--out", dest="outfile", default=DEFAULT_OUT)
    ap.add_argument("--index", dest="indexfile", default=DEFAULT_INDEX)
    ap.add_argument("--max-applies", type=int, default=3)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    rows = []
    with open(args.infile, "r", encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                rows.append(json.loads(ln))

    buckets = defaultdict(list)
    for r in rows:
        route = r.get("route") or ("A" if "quality_tier" in r else "C")
        raw = (r.get("response") or "").strip()
        key = skeleton_key(clean_pattern(raw, r.get("prompt") or "") if route == "A" else raw)
        buckets[(route, key)].append(r)

    cards = [build_card(route, key, group, args.max_applies)
             for (route, key), group in buckets.items()]
    order = {"A": 0, "C": 1}
    cards.sort(key=lambda c: (order.get(c["route"], 9), c["capability"], c["domain"], c["id"]))

    out_lines = [json.dumps(c, ensure_ascii=False, sort_keys=True) for c in cards]
    idx_lines = ["\t".join(INDEX_HEADER)] + ["\t".join(index_row(c)) for c in cards]

    by_route = Counter(c["route"] for c in cards)
    by_cap = Counter(c["capability"] for c in cards)
    orig = os.path.getsize(args.infile)
    new = sum(len(l.encode("utf-8")) + 1 for l in out_lines)

    print("迁移完成：")
    print("  输入 %d 条 entry / %.0f KB  →  输出 %d 张范式卡 / %.0f KB (省 %.0f%%)"
          % (len(rows), orig / 1024, len(cards), new / 1024,
             100 - 100 * new / max(orig, 1)))
    print("  按路：A=%d C=%d | 合并掉的重复 entry %d 条"
          % (by_route["A"], by_route["C"], len(rows) - len(cards)))
    print("  按域：" + " ".join("%s=%d" % (k, v) for k, v in sorted(by_cap.items())))

    if args.dry_run:
        print("(dry-run，未写盘)")
        return 0
    os.makedirs(os.path.dirname(args.outfile), exist_ok=True)
    with open(args.outfile, "w", encoding="utf-8") as f:
        f.write("\n".join(out_lines) + "\n")
    with open(args.indexfile, "w", encoding="utf-8") as f:
        f.write("\n".join(idx_lines) + "\n")
    print("  写入 %s" % args.outfile)
    print("  写入 %s" % args.indexfile)
    return 0


if __name__ == "__main__":
    sys.exit(main())
