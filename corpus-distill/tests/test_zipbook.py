#!/usr/bin/env python3
"""tests/test_zipbook.py —— 四闸账册中枢回归（正向 1 + 负面 3）"""
import gzip
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import zipfile

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZIPBOOK = os.path.join(PKG, "scripts", "zipbook.py")
LAB = "/tmp/corpus-distill-test-zipbook"
RESULTS = []


def case(name, ok, detail=""):
    RESULTS.append(ok)
    print("  [%s] %s%s" % ("PASS" if ok else "FAIL", name, ("  " + detail) if not ok and detail else ""))


def env():
    e = dict(os.environ)
    e["CORPUS_DISTILL_LEDGER"] = os.path.join(LAB, "zip-ledger.tsv")
    e["CORPUS_DISTILL_STATE"] = os.path.join(LAB, "rolling-state.json")
    e["CORPUS_DISTILL_CORPUS_ROOT"] = os.path.join(LAB, "corpus")
    return e


def run(*args):
    p = subprocess.run([sys.executable, ZIPBOOK] + list(args), env=env(),
                       capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr).strip()


def gz(d):
    b = io.BytesIO()
    with gzip.GzipFile(fileobj=b, mode="wb", mtime=0) as f:
        f.write(d)
    return b.getvalue()


def make(zip_name, route, src, part, wave, n, declared=None, lie_sha=False):
    inbox = os.path.join(LAB, "corpus", "rolling-zips", "inbox")
    os.makedirs(inbox, exist_ok=True)
    ent = "\n".join(json.dumps({"id": "e%03d" % i}) for i in range(n)) + "\n"
    eg = gz(ent.encode())
    lg = gz(("\n".join("e%03d\th%03d" % (i, i) for i in range(n)) + "\n").encode())
    sha = "0" * 64 if lie_sha else hashlib.sha256(eg).hexdigest()
    declared = n if declared is None else declared
    m = ("route: %s\nsource: %s\npart: %s\nrows: %d\n"
         "entries_file: entries-%s.jsonl.gz\nentries_sha256: %s\n"
         "ledger: ledger-%s.tsv.gz\n" % (route, src, part, declared, src, sha, src))
    path = os.path.join(inbox, zip_name)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.txt", m)
        z.writestr("entries-%s.jsonl.gz" % src, eg)
        z.writestr("ledger-%s.tsv.gz" % src, lg)
    return path


def main():
    shutil.rmtree(LAB, ignore_errors=True)
    for d in ("corpus/rolling-zips/inbox", "corpus/rolling-zips/delivered"):
        os.makedirs(os.path.join(LAB, d), exist_ok=True)

    print("== 正向 ==")
    p = make("distill-w14-cgood-part01.zip", "c", "good", "01", 14, 5)
    c1, o1 = run("receive", "--zip", p)
    c2, o2 = run("reconcile", "--zip-name", "distill-w14-cgood-part01.zip")
    c3, o3 = run("gate")
    c4, o4 = run("forward", "--zip-name", "distill-w14-cgood-part01.zip")
    c5, o5 = run("confirm", "--zip-name", "distill-w14-cgood-part01.zip")
    case("receive 登记成功", c1 == 0 and "[recv]" in o1, o1[-200:])
    case("reconcile 判零差异", c2 == 0 and "[ok 零差异]" in o2, o2[-300:])
    case("gate 唯一性 CLEAN", c3 == 0 and "CLEAN" in o3, o3[-200:])
    case("forward 推进", c4 == 0 and "已转发" in o4, o4[-200:])
    case("confirm 累计 raw", c5 == 0 and "累计 5" in o5, o5[-200:])

    print("== 负面 ==")
    p = make("distill-w14-crowslie-part01.zip", "c", "rowslie", "01", 14, 5, declared=99)
    run("receive", "--zip", p)
    c, o = run("reconcile", "--zip-name", "distill-w14-crowslie-part01.zip")
    case("谎报行数 → 判 diff 且 exit 3（B4）", c == 3 and "TOTAL-MISMATCH" in o, o[-300:])

    p = make("distill-w14-cshalie-part01.zip", "c", "shalie", "01", 14, 4, lie_sha=True)
    run("receive", "--zip", p)
    c, o = run("reconcile", "--zip-name", "distill-w14-cshalie-part01.zip")
    case("伪造 sha → 判 diff 且 exit 3", c == 3 and "sha-mismatch" in o, o[-300:])

    p1 = make("distill-w11-cdup-part01.zip", "c", "dup", "01", 11, 3)
    run("receive", "--zip", p1)
    p2 = make("distill-w11-cdup-part1.zip", "c", "dup", "1", 11, 3)
    c, o = run("receive", "--zip", p2)
    case("重号投站 → DUP-GATE exit 3", c == 3 and "DUP-GATE" in o, o[-300:])

    print("== 兼容性 ==")
    e = env()
    e["CORPUS_DISTILL_EXIT_ZERO"] = "1"
    p = subprocess.run([sys.executable, ZIPBOOK, "reconcile", "--zip-name",
                        "distill-w14-crowslie-part01.zip"],
                       env=e, capture_output=True, text=True)
    case("CORPUS_DISTILL_EXIT_ZERO=1 恢复 v1 的 exit 0", p.returncode == 0, p.stdout[-200:])

    print()
    print("结果: %d/%d PASS" % (sum(RESULTS), len(RESULTS)))
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
