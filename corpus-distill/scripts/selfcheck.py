#!/usr/bin/env python3
"""
selfcheck.py —— 把 patterns-rubric 的六维评分表变成可执行的闸门。

rubric §4 的「通用六维评分表」原本只是文字表格和权重，「自评 ≥8.0」没有强制力。
本脚本把**可机器判定**的部分做成硬门（pass/fail），不可自动的部分保留人工。

硬门（任一不过 = 不可交付）：
  G1 红线命中     rubric §3 账目风格红线：正确废话 / 伪造引用 / 绝对化断言 /
                  越界措辞（“摘自语料正文”）
  G2 长度分区     rubric §2 长度分区硬规则（按 prompt 长度给出回复长度上限）
  G3 骨架逃逸     回复与范式卡库里的 A 路骨架高度雷同，且缺 prompt 特有内容
                  —— 即 rubric 反模式里点名的“照抄框架原文当回复等于交付骨架”
  G4 语种匹配     用户语种即回复语种（rubric §2）
  G5 格式规范     rubric §3：账目大数千分位、哈希/ID 禁分隔符、代码块带语言标注

自动评分（只覆盖可判维度，输出的是得分而非裁决）：
  约束遵从 25% / 信息密度 20% / 结构清晰 15% / 准确与诚实 20% / 完整闭环 12% / 语言质感 8%

用法:
    python3 scripts/selfcheck.py --domain code --text "候选回复" [--prompt "原指令"]
                                 [--data paradigms.jsonl] [--json]
退出码: 0 = 硬门全过，2 = 有硬门不过
"""
import argparse
import difflib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
DEFAULT_DATA = os.path.join(PKG, "references", "paradigms.jsonl")

# ---- rubric §3 账目风格红线：可机检的词表与句式 --------------------------------
EMPTY_TALK = [
    "需要注意质量", "建议加强监控", "参考官方文档", "视情况而定",
    "通常来说", "一般来说", "请注意", "以上就是", "希望对你有帮助",
    "综上所述", "总而言之",
]
ABSOLUTE = [
    "一定能", "绝对不会", "永远成立", "从来不会", "100%", "完全杜绝", "彻底解决",
]
FALSE_CLAIM = [
    "摘自语料正文", "摘自原始语料", "原文如下（语料", "语料中明确写道",
]
CITE_TRAP = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
                        r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
SHA_SEP = re.compile(r"\b[0-9a-f]{16}[-‑–—]\b|\b[0-9a-f]{32}[-‑–—]\b")
HASHED = re.compile(r"\b[0-9a-f]{16}\b|\b[0-9a-f]{32}\b|\b[0-9a-f]{64}\b")

# 数字千分位：大数应写成 8,059,967 而不是 8059967
BIG_NUM = re.compile(r"(?<![\d,.])\d{7,}(?![\d,.])")
COMMA_NUM = re.compile(r"\d{1,3}(?:,\d{3})+")

CODE_BLOCK = re.compile(r"^\s*\`\`\`([A-Za-z0-9+#\-]*)\s*$", re.M)

CJK = re.compile(r"[一-鿿]")
LATIN = re.compile(r"[A-Za-z]")


def _lang_of(text):
    c = len(CJK.findall(text or ""))
    l = len(LATIN.findall(text or ""))
    if c >= 8 and c * 2 >= l:
        return "zh"
    if l >= 12 and l * 2 >= c:
        return "en"
    return None


def _norm(text):
    t = re.sub(r"\d+", "#", text or "")
    t = re.sub(r"[^\w#一-鿿]+", "", t.lower())
    return t


def _length_cap(prompt_len):
    """rubric §2 长度分区：返回回复长度上限；prompt 未知返回 None"""
    if prompt_len is None:
        return None
    if prompt_len < 60:
        return 150
    if prompt_len <= 200:
        return 400
    if prompt_len <= 1200:
        return 1200
    return None          # >1200：按分节处理，不做硬上限


def _no_specific_content(text, prompt):
    """回复里是否含 prompt 特有的实质内容（长度≥6 的 prompt 实词）"""
    if not prompt:
        return True
    words = re.findall(r"[A-Za-z]{4,}|[一-鿿]{3,}", prompt)
    stop = {"the", "and", "for", "with", "that", "this", "you", "your", "can", "how",
            "what", "write", "make", "give", "code", "please", "一个", "这个", "如何", "怎么"}
    words = [w for w in words if w.lower() not in stop]
    if not words:
        return True
    low = text.lower()
    hit = sum(1 for w in words if w.lower() in low)
    return hit >= max(1, len(words) // 5)


class Checker(object):
    def __init__(self, domain, text, prompt=None, data=None):
        self.domain = domain
        self.text = text or ""
        self.prompt = prompt
        self.gates = []      # (id, ok, msg)
        self.scores = {}     # dim -> (got, max)
        self.cards = data or []

    def gate(self, gid, ok, msg):
        self.gates.append((gid, bool(ok), msg))
        return ok

    # ---------- 硬门 ----------
    def g1_redlines(self):
        hits = []
        for w in EMPTY_TALK:
            if w in self.text:
                hits.append("正确废话词「%s」" % w)
        for w in ABSOLUTE:
            if w in self.text:
                hits.append("绝对化断言「%s」" % w)
        for w in FALSE_CLAIM:
            if w in self.text:
                hits.append("越界措辞「%s」（rubric 诚实边界：不得声称摘自语料正文）" % w)
        if CITE_TRAP.search(self.text):
            hits.append("疑似伪造引用（UUID 形态的引用）")
        if SHA_SEP.search(self.text):
            hits.append("哈希带分隔符（rubric §3：哈希禁分隔符）")
        self.gate("G1", not hits, "红线命中：" + "；".join(hits) if hits else "无红线命中")

    def g2_length(self):
        cap = _length_cap(len(self.prompt) if self.prompt else None)
        if cap is None:
            self.gate("G2", True, "长度分区：未提供 prompt，跳过（提供 --prompt 可强检）")
            return
        n = len(self.text)
        self.gate("G2", n <= cap,
                  "长度分区：回复 %d 字符，上限 %d（prompt %d 字符）"
                  % (n, cap, len(self.prompt)) if n <= cap else
                  "长度分区越界：回复 %d 字符 > 上限 %d" % (n, cap))

    def g3_skeleton_escape(self):
        if not self.cards:
            self.gate("G3", True, "骨架逃逸：未加载范式卡库，跳过")
            return
        cand = _norm(self.text)
        if not cand:
            self.gate("G3", False, "回复为空")
            return
        best, best_card = 0.0, None
        for c in self.cards:
            if not c.get("is_skeleton"):
                continue
            ratio = difflib.SequenceMatcher(None, cand, _norm(c.get("pattern", ""))).ratio()
            if ratio > best:
                best, best_card = ratio, c
        if best < 0.60:
            self.gate("G3", True, "骨架逃逸：与已知骨架最高相似度 %.0f%%（<60%% 阈值）" % (best * 100))
            return
        has_specific = _no_specific_content(self.text, self.prompt)
        if best >= 0.78 and not has_specific:
            self.gate("G3", False,
                      "骨架逃逸：与范式卡 %s 的骨架相似度 %.0f%%，且未含 prompt 特有内容 —— "
                      "等于交付骨架（rubric 反模式）" % (best_card.get("id"), best * 100))
        else:
            self.gate("G3", True,
                      "骨架逃逸：最高相似度 %.0f%%（卡 %s），但含 prompt 特有内容，按改写通过"
                      % (best * 100, best_card.get("id")))

    def g4_language(self):
        pl = _lang_of(self.prompt) if self.prompt else None
        tl = _lang_of(self.text)
        if not pl or not tl:
            self.gate("G4", True, "语种匹配：信息不足，跳过")
            return
        self.gate("G4", pl == tl, "语种匹配：prompt=%s 回复=%s" % (pl, tl))

    def g5_format(self):
        issues = []
        if BIG_NUM.search(self.text) and not COMMA_NUM.search(self.text):
            issues.append("账目大数未加千分位（rubric §3：账目大数千分位）")
        blocks = CODE_BLOCK.findall(self.text)
        if "\`\`\`" in self.text and blocks and not any(b.strip() for b in blocks):
            issues.append("代码块未标注语言（rubric §2：代码一律 fenced block + 语言标注）")
        self.gate("G5", not issues, "格式规范：" + "；".join(issues) if issues else "格式合规")

    # ---------- 自动评分 ----------
    def score(self):
        t = self.text
        # 约束遵从 25%：长度分区 + 格式
        cap = _length_cap(len(self.prompt) if self.prompt else None)
        c1 = 11 if cap is None else (12 if len(t) <= cap else 4)
        c2 = 13 if (not BIG_NUM.search(t) or COMMA_NUM.search(t)) else 8
        self.scores["约束遵从"] = (c1 + c2, 25)

        # 信息密度 20%：空话命中扣分
        hits = sum(1 for w in EMPTY_TALK if w in t)
        self.scores["信息密度"] = (max(6, 20 - hits * 5), 20)

        # 结构清晰 15%：结论先行 + 有结构标记
        s = 8
        if re.search(r"^\s*(#{1,4}\s|[-*]\s|\d+[.、]\s)", t, re.M):
            s += 4
        if t.strip().split("\n")[0].strip():
            s += 3
        self.scores["结构清晰"] = (min(15, s), 15)

        # 准确与诚实 20%：越界措辞 + 绝对化断言 + 缺出处数字
        h = 20
        for w in FALSE_CLAIM + ABSOLUTE:
            if w in t:
                h -= 6
        if re.search(r"\d{4,}", t) and not re.search(r"(账|行|条|批次|账册|口径|实测|账本)", t):
            h -= 3
        self.scores["准确与诚实"] = (max(5, h), 20)

        # 完整闭环 12%：自检/边界/范围声明
        s = 4
        for kw in ("自检", "边界", "范围", "校验", "口径", "未覆盖", "假设"):
            if kw in t:
                s += 2
        self.scores["完整闭环"] = (min(12, s), 12)

        # 语言质感 8%：长度适中 + 无冗余
        s = 6
        if cap is None or len(t) <= cap:
            s += 2
        self.scores["语言质感"] = (min(8, s), 8)

    def total(self):
        got = sum(v[0] for v in self.scores.values())
        mx = sum(v[1] for v in self.scores.values())
        return got, mx

    def run(self):
        self.g1_redlines()
        self.g2_length()
        self.g3_skeleton_escape()
        self.g4_language()
        self.g5_format()
        self.score()
        return all(ok for _, ok, _ in self.gates)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--text", required=True, help="候选回复正文")
    ap.add_argument("--prompt", help="用户原指令（提供则强检长度分区与语种）")
    ap.add_argument("--domain", default="qa", help="六域之一，用于输出标注")
    ap.add_argument("--data", default=DEFAULT_DATA)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    cards = []
    if os.path.exists(args.data):
        with open(args.data, encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if ln:
                    cards.append(json.loads(ln))

    ck = Checker(args.domain, args.text, args.prompt, cards)
    ok = ck.run()
    got, mx = ck.total()

    if args.json:
        print(json.dumps({
            "domain": args.domain,
            "hard_gates_ok": ok,
            "gates": [{"id": g, "ok": o, "message": m} for g, o, m in ck.gates],
            "auto_score": {k: {"got": v[0], "max": v[1]} for k, v in ck.scores.items()},
            "auto_total": {"got": got, "max": mx,
                           "note": "仅覆盖可自动判定维度，非 rubric 全量评分"},
        }, ensure_ascii=False, indent=2))
    else:
        print("=== selfcheck · domain=%s ===" % args.domain)
        for g, o, m in ck.gates:
            print("  [%s] %s  %s" % ("PASS" if o else "FAIL", g, m))
        print()
        for dim, (g, m) in ck.scores.items():
            print("  %-8s %2d/%2d" % (dim, g, m))
        print("  %-8s %2d/%2d  （仅自动可判维度，非 rubric 全量评分）" % ("合计", got, mx))
        print()
        print("硬门结论: %s" % ("全部通过" if ok else "存在不过项，不可交付"))
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
