#!/usr/bin/env python3
"""
lint_paradigms.py —— 范式卡库的数据质量闸门。纯标准库，零依赖。

断言（9 条）：
  L1 schema 合规      —— 内置 JSON Schema 子集校验器（required/type/enum/pattern/
                         minLength/maxLength/items/additionalProperties/const）
  L2 id 唯一 + 索引一致 —— paradigms-index.tsv 的 id 集合必须与 jsonl 完全相等
  L3 六域齐全          —— 六个 capability 每个至少 1 张卡
  L4 每域有真知识      —— 每个 capability 至少 1 张 C 路 is_skeleton=false 的卡
                         （防止某域退化成纯模板，这是 A 路模板化问题的防线）
  L5 A 路形态正确      —— route=A ⇒ is_skeleton=true 且 pattern 内不得残留 prompt 片段
  L6 pattern 质量      —— 长度 ∈ [20,2000]，不含 TODO/XXX/占位符，不含未清洗的 "…"
  L7 口径完整          —— provenance_note 非空；source_ref.provenance_key 必须在
                         references/provenance-policy.md 中有定义
  L8 适用场景完整      —— applies_to 非空，每条 prompt_excerpt ≤ 240 字符

用法:
    python3 scripts/lint_paradigms.py [--data FILE] [--index FILE]
                                       [--policy FILE] [--json] [--quiet]
退出码: 0 = 全过，1 = 有问题
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
REF = os.path.join(PKG, "references")

DEFAULT_DATA = os.path.join(REF, "paradigms.jsonl")
DEFAULT_INDEX = os.path.join(REF, "paradigms-index.tsv")
DEFAULT_SCHEMA = os.path.join(REF, "paradigms.schema.json")
DEFAULT_POLICY = os.path.join(REF, "provenance-policy.md")

CAPABILITIES = ["qa", "instruction", "code", "reasoning", "writing", "dialogue"]
# 注：刻意不收 “占位/待补/” —— 在 C 路工程域里它们是正常术语
# （如“旧时代 5 件占位”“待补件”），实测会大量误伤。只保留明确的英文标记。
PLACEHOLDERS = re.compile(r"\bTODO\b|\bXXX\b|\bFIXME\b|\bPLACEHOLDER\b", re.I)


# --------------------------------------------------------------------------
# 最小 JSON Schema 子集校验器（只实现本 schema 用到的关键字，避免引入依赖）
# --------------------------------------------------------------------------
def _type_ok(value, expected):
    if isinstance(expected, list):
        return any(_type_ok(value, t) for t in expected)
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "null":
        return value is None
    return True


def validate_schema(obj, schema, path="$"):
    errs = []
    t = schema.get("type")
    if t and not _type_ok(obj, t):
        return ["%s: 类型应为 %s，实为 %s" % (path, t, type(obj).__name__)]
    if "const" in schema and obj != schema["const"]:
        errs.append("%s: 常量应为 %r" % (path, schema["const"]))
    if "enum" in schema and obj not in schema["enum"]:
        errs.append("%s: 值 %r 不在枚举 %s 内" % (path, obj, schema["enum"]))
    if isinstance(obj, str):
        if "pattern" in schema and not re.search(schema["pattern"], obj):
            errs.append("%s: 不匹配 pattern %s（值 %r）" % (path, schema["pattern"], obj[:60]))
        if "minLength" in schema and len(obj) < schema["minLength"]:
            errs.append("%s: 长度 %d < minLength %d" % (path, len(obj), schema["minLength"]))
        if "maxLength" in schema and len(obj) > schema["maxLength"]:
            errs.append("%s: 长度 %d > maxLength %d" % (path, len(obj), schema["maxLength"]))
    if isinstance(obj, (int, float)) and not isinstance(obj, bool):
        if "minimum" in schema and obj < schema["minimum"]:
            errs.append("%s: %r < minimum %r" % (path, obj, schema["minimum"]))
        if "maximum" in schema and obj > schema["maximum"]:
            errs.append("%s: %r > maximum %r" % (path, obj, schema["maximum"]))
    if isinstance(obj, dict):
        for key in schema.get("required", []):
            if key not in obj:
                errs.append("%s: 缺必填字段 %s" % (path, key))
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for key in obj:
                if key not in props:
                    errs.append("%s: 出现未声明字段 %s" % (path, key))
        for key, sub in props.items():
            if key in obj:
                errs.extend(validate_schema(obj[key], sub, "%s.%s" % (path, key)))
    if isinstance(obj, list):
        if "minItems" in schema and len(obj) < schema["minItems"]:
            errs.append("%s: 元素数 %d < minItems %d" % (path, len(obj), schema["minItems"]))
        if "maxItems" in schema and len(obj) > schema["maxItems"]:
            errs.append("%s: 元素数 %d > maxItems %d" % (path, len(obj), schema["maxItems"]))
        if "items" in schema:
            for i, item in enumerate(obj):
                errs.extend(validate_schema(item, schema["items"], "%s[%d]" % (path, i)))
    return errs


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=DEFAULT_DATA)
    ap.add_argument("--index", default=DEFAULT_INDEX)
    ap.add_argument("--schema", default=DEFAULT_SCHEMA)
    ap.add_argument("--policy", default=DEFAULT_POLICY)
    ap.add_argument("--json", action="store_true", help="以 JSON 输出结果")
    ap.add_argument("--quiet", action="store_true", help="只输出问题，不输出通过项")
    args = ap.parse_args()

    cards = []
    with open(args.data, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                cards.append(json.loads(ln))
    schema = json.load(open(args.schema, encoding="utf-8"))

    findings = []   # (rule, card_id, message)
    passed = []

    def ok(rule, msg):
        passed.append((rule, msg))

    def bad(rule, cid, msg):
        findings.append((rule, cid, msg))

    # L1 schema
    n_err = 0
    for c in cards:
        for e in validate_schema(c, schema, c.get("id", "?")):
            bad("L1", c.get("id", "?"), e)
            n_err += 1
    if n_err == 0:
        ok("L1", "schema 合规：%d 张卡全部通过" % len(cards))

    # L2 id 唯一 + 索引一致
    ids = [c["id"] for c in cards]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        for i in sorted(dup):
            bad("L2", i, "id 重复")
    else:
        ok("L2a", "id 唯一：%d 个" % len(set(ids)))
    idx_ids = []
    with open(args.index, encoding="utf-8") as f:
        for i, ln in enumerate(f):
            if i == 0 or not ln.strip():
                continue
            idx_ids.append(ln.rstrip("\n").split("\t")[0])
    missing = set(ids) - set(idx_ids)
    extra = set(idx_ids) - set(ids)
    if missing or extra:
        for i in sorted(missing):
            bad("L2", i, "jsonl 有但索引缺")
        for i in sorted(extra):
            bad("L2", i, "索引有但 jsonl 缺")
    else:
        ok("L2b", "索引 ↔ jsonl id 集合完全一致（%d）" % len(idx_ids))

    # L3 六域齐全
    caps = {c["capability"] for c in cards}
    for cp in CAPABILITIES:
        if cp not in caps:
            bad("L3", "-", "能力域 %s 没有任何卡" % cp)
    if all(cp in caps for cp in CAPABILITIES):
        ok("L3", "六域齐全：%s" % " ".join(sorted(caps)))

    # L4 每域有 C 路真知识
    for cp in CAPABILITIES:
        real = [c for c in cards if c["capability"] == cp
                and c["route"] == "C" and not c["is_skeleton"]]
        if not real:
            bad("L4", "-", "能力域 %s 没有 C 路真知识卡（退化成纯模板）" % cp)
    if not [f for f in findings if f[0] == "L4"]:
        ok("L4", "每域都有 C 路真知识卡")

    # L5 A 路形态正确
    for c in cards:
        if c["route"] == "A" and not c["is_skeleton"]:
            bad("L5", c["id"], "A 路卡必须 is_skeleton=true")
        if c["route"] == "C" and c["is_skeleton"] and c.get("skeleton_id") is None:
            bad("L5", c["id"], "C 路标为骨架但缺 skeleton_id")
    if not [f for f in findings if f[0] == "L5"]:
        ok("L5", "A/C 路的骨架标记自洽")

    # L6 pattern 质量
    for c in cards:
        p = c.get("pattern", "")
        if not (20 <= len(p) <= 2000):
            bad("L6", c["id"], "pattern 长度 %d 不在 [20,2000]" % len(p))
        if PLACEHOLDERS.search(p):
            bad("L6", c["id"], "pattern 含占位符/待补标记")
        if c["route"] == "A" and "…" in p:
            # 只查 A 路：C 路是真答案，省略号可能是数学无穷级数（如 0.05×0.99×…）
            bad("L6", c["id"], "pattern 仍带未清洗的省略号（残留注入片段）")
    if not [f for f in findings if f[0] == "L6"]:
        ok("L6", "pattern 长度与占位符检查通过")

    # L7 口径完整
    policy = open(args.policy, encoding="utf-8").read()
    keys = set(re.findall(r"^###\s+([A-Z]{1,2}-\d{1,2})\b", policy, re.M))
    for c in cards:
        note = c.get("provenance_note") or ""
        if len(note.strip()) < 4:
            bad("L7", c["id"], "provenance_note 过短")
        k = (c.get("source_ref") or {}).get("provenance_key")
        if not k:
            bad("L7", c["id"], "缺 source_ref.provenance_key")
        elif k not in keys:
            bad("L7", c["id"], "provenance_key=%s 在 provenance-policy.md 中无定义" % k)
    if not [f for f in findings if f[0] == "L7"]:
        ok("L7", "口径键均可追溯到 provenance-policy.md（%s）" % ",".join(sorted(keys)))

    # L8 适用场景完整
    for c in cards:
        ap = c.get("applies_to") or []
        if not ap:
            bad("L8", c["id"], "applies_to 为空")
        for i, a in enumerate(ap):
            pe = a.get("prompt_excerpt", "")
            if not pe:
                bad("L8", c["id"], "applies_to[%d] 缺 prompt_excerpt" % i)
            elif len(pe) > 240:
                bad("L8", c["id"], "applies_to[%d] prompt_excerpt 超 240" % i)
    if not [f for f in findings if f[0] == "L8"]:
        ok("L8", "适用场景完整")

    # ---- 输出 ----
    if args.json:
        print(json.dumps({
            "ok": not findings,
            "cards": len(cards),
            "passed": [{"rule": r, "msg": m} for r, m in passed],
            "findings": [{"rule": r, "card": c, "message": m} for r, c, m in findings],
        }, ensure_ascii=False, indent=2))
    else:
        if not args.quiet:
            for r, m in passed:
                print("  [PASS] %s  %s" % (r, m))
        for r, c, m in findings:
            print("  [FAIL] %s  %s  %s" % (r, c, m))
        print()
        print("结果: %d 张卡 | PASS %d 项 | FAIL %d 项"
              % (len(cards), len(passed), len(findings)))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
