#!/usr/bin/env python3
"""tests/test_paradigms.py —— 范式卡库与交付硬门的回归测试"""
import json
import os
import subprocess
import sys

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(PKG, "scripts")
sys.path.insert(0, SCRIPTS)

RESULTS = []


def run(*args):
    p = subprocess.run([sys.executable] + list(args), capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def case(name, ok, detail=""):
    RESULTS.append(ok)
    print("  [%s] %s%s" % ("PASS" if ok else "FAIL", name, ("  " + detail) if not ok and detail else ""))


def main():
    print("== 范式卡库 ==")
    rc, out = run(os.path.join(SCRIPTS, "lint_paradigms.py"), "--quiet")
    case("lint_paradigms 9 项断言全绿", rc == 0, out[-300:])
    if rc != 0:
        print(out[-2000:])

    rc, out = run(os.path.join(SCRIPTS, "golden_query.py"), "--stats")
    case("golden_query --stats 返回 414 张卡", rc == 0 and "总数: 414" in out, out[-200:])

    rc, out = run(os.path.join(SCRIPTS, "golden_sample.py"), "--n", "60",
                  "--by", "capability", "--seed", "20261222")
    case("golden_sample 六域配额抽样", rc == 0 and "抽样 60 条" in out, out[-200:])

    print("== 交付硬门 selfcheck ==")
    rc, out = run(os.path.join(SCRIPTS, "selfcheck.py"), "--domain", "code",
                  "--prompt", "实现一个快速排序函数",
                  "--text", "数据结��先行——数组+交换 → 边界前置——空数组与单元素直接返回。\n\n"
                            "时间复杂度 O(n log n)，空间复杂度 O(log n)。\n\n"
                            "两个易错边界：空数组与重复元素。\n\n"
                            "若输入规模极大可改用三路切分，代价是常数开销更大。")
    case("合规回复 → 硬门全过", rc == 0 and "全部通过" in out, out[-300:])

    rc, out = run(os.path.join(SCRIPTS, "selfcheck.py"), "--domain", "writing",
                  "--prompt", "写一段说明",
                  "--text", "这个方案很好。需要注意质量，建议加强监控。以上就是全部内容。")
    case("红线命中 → G1 不过", rc == 2 and "[FAIL] G1" in out, out[-300:])

    rc, out = run(os.path.join(SCRIPTS, "selfcheck.py"), "--domain", "qa",
                  "--prompt", "解释下",
                  "--text", "该定义摘自语料正文：闭池口径下原始记录即刻删除。")
    case("越界措辞 → G1 不过", rc == 2 and "越界措辞" in out, out[-300:])

    rc, out = run(os.path.join(SCRIPTS, "selfcheck.py"), "--domain", "qa",
                  "--prompt", "是什么",
                  "--text", "很长的回答。" * 40)
    case("长度越界 → G2 不过", rc == 2 and "[FAIL] G2" in out, out[-300:])

    # 骨架照抄：从卡库取一张 A 路卡的 pattern 当回复
    cards = []
    with open(os.path.join(PKG, "references", "paradigms.jsonl"), encoding="utf-8") as f:
        for ln in f:
            if ln.strip():
                cards.append(json.loads(ln))
    sk = [c for c in cards if c["route"] == "A" and c["is_skeleton"]]
    case("卡库含 A 路形态骨架卡（供 G3 检测）", len(sk) >= 10, "仅 %d 张" % len(sk))
    if sk:
        rc, out = run(os.path.join(SCRIPTS, "selfcheck.py"), "--domain", "code",
                      "--prompt", "帮我写一个排序算法", "--text", sk[0]["pattern"])
        case("骨架照抄 → G3 不过", rc == 2 and "[FAIL] G3" in out, out[-300:])

    print()
    print("结果: %d/%d PASS" % (sum(RESULTS), len(RESULTS)))
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
