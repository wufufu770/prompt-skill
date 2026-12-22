#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""滚动画册总登记簿（zipbook）v2 —— 报告汇总员 · 滚动画册总管核心工具

职责（管理员 2026-12-16 19:13 令 + 19:44 急务令）:
  ① 逐 zip 登记: 路由/源/行数/抽样声明/zip路径/sha256/交付状态
  ② 三路 zip 到站先对账（四道闸）: zip完整性 → manifest行数=zip实数行 →
     账件sha256与声明一致 → manifest行数=账行合计(外部台账/包内账实数)
  ③ 交付确认回执登记后, 输出对应路"删源通知"
  ④ 每 50M raw 累计出一次滚动画册简报
  ⑤ 哈希账/台账永久保留不删

状态机: inbox --receive--> registered --reconcile(ok)--> reconciled
        --forward--> forwarded --confirm--> confirmed --clear--> src-cleared

manifest 兼容两种格式:
  [标准式] route:/source:/part:/rows:/hashbook: 文件,sha256,rows（A 路协议式）
  [富格式] route: B (中文层) | wave: w11 | axis: L3 …
           account_rows:/total_account_rows:/unique_entries: 任一为总行数声明
           per-file ledger 行: "<文件名> sha256=<64hex> rows=<n>"
           L1 entries 包: entries_file: <名> + entries_sha256: <sha>
外部账行参照（三重验证第三重）:
  - L1 包: B 路 00-wave11-ledger.json 的 l1_summary.ledger[].unique
  - 标准式: 共享区哈希账文件本体（sha256+行数逐件核对）
"""
import argparse, gzip, hashlib, io, json, os, re, shutil, sys, time, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
# 可移植部署：默认沿用本机工作区路径，可用环境变量重定向（skill 包不含语料实账）
CORPUS = os.environ.get("CORPUS_DISTILL_CORPUS_ROOT", "/home/z/my-project/shared/prompt-skill-语料更新/corpus")
ZIPROOT = os.path.join(CORPUS, "rolling-zips")
INBOX = os.path.join(ZIPROOT, "inbox")


def ensure_dirs(*paths):
    """B3 修复：脚本不自建目标目录，独立部署时 receive/forward 会 FileNotFoundError。
    生产环境目录都在，但独立跑/新环境必须能自建。"""
    for p in paths:
        if p:
            try:
                os.makedirs(p, exist_ok=True)
            except OSError:
                pass
DELIV = os.path.join(ZIPROOT, "delivered")
LEDGER = os.environ.get("CORPUS_DISTILL_LEDGER", os.path.join(HERE, "zip-ledger.tsv"))
STATE = os.environ.get("CORPUS_DISTILL_STATE", os.path.join(HERE, "rolling-state.json"))
BRIEFDIR = os.path.join(HERE, "briefings")
B_W11_LEDGER = os.path.join(CORPUS, "01-samples", "route-b", "entries", "wave11", "00-wave11-ledger.json")

COLS = ["zip_id", "registered_at", "route", "source", "part", "zip_name", "zip_path",
        "zip_bytes", "zip_sha256", "manifest_rows", "actual_rows", "ledger_rows",
        "sample_decl", "reconcile", "reconcile_notes", "delivery", "delivered_at",
        "src_notice_at", "src_cleared_at", "zip_local"]

NAME_RE = re.compile(r"^distill-w(?P<wave>\d+)-(?P<route>[abc])(?P<src>.+?)-part(?P<part>\d+)\.zip$", re.I)
# B 路波次账册 (wave W → route-b/entries/waveW/rolling-zips/00-rolling-zips-registry-bW.json)
B13_REG_TPL = os.path.join(CORPUS, "01-samples", "route-b", "entries", "wave{w}", "rolling-zips", "00-rolling-zips-registry-b{w}.json")
HASHBOOK_DIRS = {r: os.path.join(CORPUS, "03-dedup", f"route-{r}-w11-hashbook") for r in "abc"}
ROWS_KEYS = ["rows", "account_rows", "total_account_rows", "unique_entries", "total_rows",
             "kept", "kept_rows", "账行(ledger lines, 账本实际行数)", "账行", "ledger_rows"]
LEDGER_LINE_RE = re.compile(r"^\s*[-#*\s]*(?P<fn>\S+?)\s+sha256=(?P<sha>[0-9a-fA-F]{64})(?:\s+rows=(?P<rows>\d+))?\s*$")

def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S+08:00")

def sha256_bytes_stream(fobj, buf=1 << 20):
    h, n_lines, n_bytes, tail = hashlib.sha256(), 0, 0, b""
    while True:
        b = fobj.read(buf)
        if not b:
            break
        h.update(b); n_bytes += len(b)
        n_lines += b.count(b"\n"); tail = b[-1:]
    if n_bytes and tail != b"\n":
        n_lines += 1
    return h.hexdigest(), n_lines, n_bytes

def disk_free_gb():
    st = os.statvfs("/")
    return st.f_bavail * st.f_frsize / (1 << 30)

def disk_used_pct():
    st = os.statvfs("/")
    return (st.f_blocks - st.f_bavail) / st.f_blocks * 100

# ---------- ledger ----------
def load_ledger():
    rows = []
    if os.path.exists(LEDGER):
        with open(LEDGER, encoding="utf-8") as f:
            head = f.readline().rstrip("\n").split("\t")
            for ln in f:
                ln = ln.rstrip("\n")
                if ln:
                    rows.append(dict(zip(head, ln.split("\t"))))
    return rows

def save_ledger(rows):
    with open(LEDGER, "w", encoding="utf-8") as f:
        f.write("\t".join(COLS) + "\n")
        for r in rows:
            f.write("\t".join(str(r.get(c, "")) for c in COLS) + "\n")

def find_row(rows, zid=None, zname=None):
    for r in rows:
        if zid and r["zip_id"] == zid:
            return r
        if zname and r["zip_name"] == zname:
            return r
    return None

def next_zip_id(rows):
    n = 1
    for r in rows:
        m = re.match(r"Z-(\d+)", r["zip_id"])
        if m:
            n = max(n, int(m.group(1)) + 1)
    return f"Z-{n:04d}"

# ---------- manifest 解析（自适应双格式） ----------
def parse_manifest_v2(text):
    kv, file_decls = {}, []
    for ln in text.splitlines():
        m = LEDGER_LINE_RE.match(ln)
        if m:
            file_decls.append((m.group("fn"), m.group("sha").lower(),
                               int(m.group("rows")) if m.group("rows") else None))
            continue
        if ":" not in ln:
            # w13 紧凑格式: key=value (可同行多 token: frags=20 rows=984139)
            if "=" in ln:
                for tok in ln.split():
                    tk, _, tv = tok.partition("=")
                    if tk and tv and re.fullmatch(r"[\w][\w.\-]*", tk):
                        kv.setdefault(tk.lower(), tv.strip())
            continue
        k, _, v = ln.partition(":")
        k, v = k.strip().lower(), v.strip()
        # 富格式同行多键: "key1: v1 | key2: v2 | key3: v3" → 逐段拆解
        segs = [s.strip() for s in v.split(" | ")] if " | " in v else [v]
        pairs, cur_k = [], k
        for i, seg in enumerate(segs):
            if i == 0:
                pairs.append((k, seg))
            elif ":" in seg:
                sk, _, sv = seg.partition(":")
                pairs.append((sk.strip().lower(), sv.strip()))
            else:
                pairs[-1] = (pairs[-1][0], (pairs[-1][1] + " | " + seg).strip())
        for kk, vv in pairs:
            if kk and kk not in kv:
                kv[kk] = vv
    route = ""
    rm = re.search(r"\b([abc])\b", kv.get("route", ""), re.I)
    if rm:
        route = rm.group(1).lower()
    declared = None
    for k in ROWS_KEYS:
        if k in kv:
            dm = re.match(r"([\d,]+)", kv[k].strip())
            if dm:
                declared = int(dm.group(1).replace(",", "")); break
    if declared is None:
        km = re.search(r"(?:^|\s)kept=(\d+)", text)
        if km:
            declared = int(km.group(1))
    ent = kv.get("entries_file", "") or kv.get("entries", "")
    if ent.lower() in ("none", "0"):
        ent = ""
    return {"kv": kv, "route": route, "declared_rows": declared,
            "file_decls": file_decls,
            "entries_file": ent,
            "entries_sha": kv.get("entries_sha256", "")}

def read_manifest_from_zip(zpath):
    with zipfile.ZipFile(zpath) as z:
        cand = [n for n in z.namelist() if os.path.basename(n) == "manifest.txt"]
        if not cand:
            return None, z.namelist()
        with z.open(cand[0]) as f:
            return f.read().decode("utf-8", "replace"), z.namelist()

def _fnsig(name):
    """文件名签名: 去除 worker 标签(-wa/-wb)与包段号(-pNN) (B 双 worker 打包命名容差)"""
    b = os.path.basename(name)
    b = re.sub(r"-w[a-z](?=\.(?:jsonl|tsv|txt)\.gz$)", "", b)
    b = re.sub(r"-p\d+(?=\.(?:jsonl|tsv|txt)\.gz$)", "", b)
    return b

def _fget(content, want):
    """包内文件查找: 先精确 basename, 再按签名容差匹配"""
    b = os.path.basename(want)
    if b in content:
        return content[b]
    sig = _fnsig(b)
    for k, v in content.items():
        if _fnsig(k) == sig:
            return v
    return None

def scan_zip_content(zpath):
    """单遍扫描 zip 内每个文件: sha256(压缩字节)+解压行数。返回 {name:(sha,rows,bytes)}, errors"""
    out, errors = {}, []
    with zipfile.ZipFile(zpath) as z:
        for info in z.infolist():
            n = info.filename
            if n.endswith("/") or os.path.basename(n) == "manifest.txt" or n.endswith(".meta.json"):
                continue
            try:
                with z.open(n) as raw:
                    blob = raw.read()
                sha, lines, nb = sha256_bytes_stream(io.BytesIO(blob))
                if n.lower().endswith((".gz", ".gzip")):
                    try:
                        lines = sum(1 for _ in gzip.open(io.BytesIO(blob), "rb"))
                    except Exception as e:
                        errors.append((n, f"gunzip:{type(e).__name__}"))
                out[n] = (sha, lines, nb)
            except Exception as e:
                errors.append((n, f"read:{type(e).__name__}"))
    return out, errors

def load_b_l1_ledger():
    """B 路 L1 外部台账: {batch_file: unique}"""
    try:
        d = json.load(open(B_W11_LEDGER))
        return {x["batch"]: int(x["unique"]) for x in d.get("l1_summary", {}).get("ledger", [])}
    except Exception:
        return {}

# ---------- state ----------
def load_state():
    if os.path.exists(STATE):
        return json.load(open(STATE))
    return {"delivered_raw_cum": 0, "next_brief_at": 50_000_000, "briefed_marks": []}

def save_state(s):
    json.dump(s, open(STATE, "w"), ensure_ascii=False, indent=1)

# ---------- commands ----------
def cmd_receive(a):
    rows = load_ledger()
    zp = os.path.abspath(a.zip)
    if not os.path.exists(zp):
        sys.exit(f"[err] zip 不存在: {zp}")
    name = os.path.basename(zp)
    m = NAME_RE.match(name)
    if not m:
        sys.exit(f"[err] 命名不符 distill-w<波次>-<路由><源>-part<NN>.zip: {name}")
    h = hashlib.sha256()
    size = os.path.getsize(zp)
    with open(zp, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    sha = h.hexdigest()
    for r in rows:
        if r["zip_name"] == name and r["zip_sha256"] == sha:
            print(f"[skip] 已登记: {r['zip_id']} {name} ({r['delivery']}/{r['reconcile']})")
            return
    try:
        with zipfile.ZipFile(zp) as z:
            bad = z.testzip()
            if bad:
                sys.exit(f"[err] zip 完整性损坏: {bad}")
    except zipfile.BadZipFile:
        sys.exit(f"[err] 非法 zip: {zp}")

    # ── 唯一性闸基元（管理员 2026-12-18 15:53 加速令: 并行包按 路由+源+partNN 防重号）──
    def _norm_part(x):
        x = str(x).strip()
        return str(int(x)) if x.isdigit() else x
    route_l, src_l = m.group("route").lower(), m.group("src")
    part_l = _norm_part(m.group("part"))
    wave_l = m.group("wave")
    # 波次源标签: w11 沿用历史标签; 其余波次加 w{N}- 前缀防跨波重号 (对齐 fwe2/ghcc2 先例)
    src_label = m.group("src") if wave_l == "11" else f"w{wave_l}-{m.group('src')}"

    mtext, names = read_manifest_from_zip(zp)
    decl, declared = "", ""
    mf = parse_manifest_v2(mtext) if mtext else None
    if mf:
        kv = mf["kv"]
        decl = kv.get("sample_decl", kv.get("sampling", ""))
        if not decl and kv.get("axis"):
            decl = f"wave{wave_l} | {kv.get('axis','')} | {kv.get('kind','')}"
        declared = mf["declared_rows"] or ""
        # ID-GATE: manifest 显式声明的身份键与文件名强校验（缺省键以文件名为准）
        if mf["route"] and mf["route"] != route_l:
            print(f"[ID-GATE] {name}: manifest route={mf['route']} 与文件名 route={m.group('route')} 不符 → 拒收")
            sys.exit(3)
        m_wave = kv.get("wave", "").strip()
        if m_wave and m_wave != wave_l:
            print(f"[ID-GATE] {name}: manifest wave={m_wave} 与文件名 wave={wave_l} 不符 → 拒收")
            sys.exit(3)
        m_part = kv.get("part", "").strip()
        if m_part and _norm_part(m_part) != part_l:
            print(f"[ID-GATE] {name}: manifest part={m_part} 与文件名 part={m.group('part')} 不符 → 拒收")
            sys.exit(3)
        m_src = kv.get("source", "").strip()
        if m_src and m_src.lower() != src_l.lower():
            print(f"[ID-GATE] {name}: manifest source={m_src} 与文件名源={src_l} 不符 → 拒收")
            sys.exit(3)
        dst = os.path.join(INBOX, name)
        if os.path.abspath(dst) != zp:
            shutil.move(zp, dst); zp = dst
    # DUP-GATE: 路由+波次源标签+partNN 全台账查重（任意交付状态）; 零行空账在册件可被实料件取代
    dup = None
    for r in rows:
        if r["route"] == route_l and r["source"] == src_label and _norm_part(r["part"]) == part_l:
            dup = r; break
    if dup:
        zero_stub = (dup.get("actual_rows") == "0" or dup.get("manifest_rows") == "0")
        if zero_stub and size >= 4096:
            dup["delivery"] = "superseded"
            dup["reconcile_notes"] = (dup["reconcile_notes"] + f"; superseded-by:{name}")[:400]
            print(f"[gate-super] {name} 取代零行空账在册件 {dup['zip_id']} {dup['zip_name']} (旧件标 superseded 留痕)")
        else:
            print(f"[DUP-GATE] {name}: 路由+源+partNN 与在册 {dup['zip_id']} {dup['zip_name']} "
                  f"(state={dup['delivery']}, 对账={dup['reconcile']}, sha={dup['zip_sha256'][:12]}) 重号 → 拒收待裁决")
            sys.exit(3)
    rid = next_zip_id(rows)
    row = {"zip_id": rid, "registered_at": now(), "route": m.group("route").lower(),
           "source": src_label, "part": m.group("part"), "zip_name": name,
           "zip_path": zp, "zip_bytes": size, "zip_sha256": sha,
           "manifest_rows": str(declared), "actual_rows": "", "ledger_rows": "",
           "sample_decl": decl[:120], "reconcile": "pending", "reconcile_notes": "",
           "delivery": "inbox", "delivered_at": "", "src_notice_at": "",
           "src_cleared_at": "", "zip_local": "yes"}
    rows.append(row); save_ledger(rows)
    print(f"[recv] {rid} route-{row['route']} src={row['source']} part={row['part']} "
          f"{size/1e6:.1f}MB sha={sha[:12]}… manifest_rows={declared or '?'}")

def cmd_reconcile(a):
    rows = load_ledger()
    r = find_row(rows, a.zip_id, a.zip_name)
    if not r:
        sys.exit("[err] 未找到该 zip 登记")
    if r["reconcile"] == "ok" and not a.recheck:
        print(f"[skip] {r['zip_id']} 已对账通过"); return
    zpath = r["zip_path"]
    if not os.path.exists(zpath):
        sys.exit(f"[err] zip 本体缺失: {zpath}")
    notes = []
    with zipfile.ZipFile(zpath) as z:
        bad = z.testzip()
    if bad:
        r["reconcile"], r["reconcile_notes"] = "diff", f"zip损坏:{bad}"
        save_ledger(rows); print(f"[diff] {r['zip_id']} 完整性失败"); return
    notes.append("integrity:ok")
    mtext, names = read_manifest_from_zip(zpath)
    if not mtext:
        r["reconcile"], r["reconcile_notes"] = "diff", "无manifest"
        save_ledger(rows); print(f"[diff] {r['zip_id']} 无 manifest.txt"); return
    mf = parse_manifest_v2(mtext)
    declared = mf["declared_rows"]
    content, errors = scan_zip_content(zpath)
    total_rows = sum(v[1] for v in content.values())
    notes.append(f"zip-actual={total_rows}(files={len(content)})")
    if errors:
        notes.append("errors:" + ";".join(f"{n}:{e}" for n, e in errors[:3]))
    # 文件级 sha/行核对（富格式 per-file ledger + 标准式 hashbook/files 行均入此）
    sha_bad = rows_warn = checked = 0
    ledger_rows = ""
    # w13 L1 双件口径: entries 镜像 + 包内账本, 1 entry = 1 账行 → 实数口径 = entries 行数
    l1_pair = bool(mf["entries_file"]) and bool(mf["kv"].get("ledger", ""))
    total_cmp = total_rows
    if l1_pair:
        ent_hit = _fget(content, mf["entries_file"])
        led_hit = _fget(content, mf["kv"]["ledger"])
        if ent_hit and led_hit:
            total_cmp = ent_hit[1]
            ledger_rows = str(led_hit[1])
            notes.append(f"L1-pair:entries行={ent_hit[1]} ledger行={led_hit[1]} zipraw={total_rows}")
            if ent_hit[1] != led_hit[1]:
                sha_bad += 1
                notes.append(f"L1-pair-mismatch:entries{ent_hit[1]}/ledger{led_hit[1]}")
        else:
            notes.append("L1-pair-file-missing")
    decl_files = list(mf["file_decls"])
    # 标准式 hashbook: 外部账件核对
    hb_hint = mf["kv"].get("hashbook_root", "")
    for item_line in [ln for ln in mtext.splitlines() if ln.strip().lower().startswith("hashbook:") and "," in ln]:
        parts = [x.strip() for x in item_line.split(":", 1)[1].split(",")]
        if len(parts) < 2:
            continue
        hname, hsha = parts[0], parts[1].lower()
        hrows = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else None
        cands = [os.path.join(hb_hint, hname) if hb_hint else None,
                 os.path.join(HASHBOOK_DIRS.get(r["route"], ""), hname),
                 os.path.join(CORPUS, "01-samples", f"route-{r['route']}", "entries", "wave11", hname)]
        hp = next((c for c in cands if c and os.path.exists(c)), None)
        if not hp:
            sha_bad += 1; notes.append(f"ext-hashbook-missing:{hname}"); continue
        hh = hashlib.sha256()
        with open(hp, "rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""):
                hh.update(b)
        if hh.hexdigest() != hsha:
            sha_bad += 1; notes.append(f"ext-hashbook-sha-mismatch:{hname}"); continue
        checked += 1
        notes.append(f"ext-hashbook-ok:{hname}")
    # 包内文件级声明核对
    for fn, sha_d, rows_d in decl_files:
        base = os.path.basename(fn)
        hit = content.get(base) or content.get(fn)
        if not hit:
            sha_bad += 1; notes.append(f"inzip-file-missing:{base}"); continue
        sha_a, rows_a, _ = hit
        if sha_d and sha_a != sha_d:
            sha_bad += 1; notes.append(f"file-sha-mismatch:{base}"); continue
        if rows_d is not None and rows_d != rows_a:
            rows_warn += 1
            notes.append(f"file-rows-decl0vs{rows_a}:{base}" if rows_d == 0
                         else f"file-rows-mismatch:{base}(账{rows_d}/实{rows_a})")
        checked += 1
    # C式「账本即交付物」: ledger: <名> + sha256(ledger): <sha> → 包内核对
    led_name, led_sha = mf["kv"].get("ledger", ""), mf["kv"].get("sha256(ledger)", "")
    if led_name and led_sha:
        base = os.path.basename(led_name)
        hit = _fget(content, led_name)
        if not hit:
            sha_bad += 1; notes.append(f"ledger-file-missing:{base}")
        elif hit[0] != led_sha.lower():
            sha_bad += 1; notes.append(f"ledger-sha-mismatch:{base}")
        else:
            checked += 1; notes.append(f"ledger-sha-ok:{base}")
    elif led_name:
        # w13 口径: 包内账本未声明 sha → 存在性+行数与声明/entries 双向核对
        base = os.path.basename(led_name)
        hit = _fget(content, led_name)
        if not hit:
            sha_bad += 1; notes.append(f"ledger-file-missing:{base}")
        else:
            checked += 1
            if declared is not None and hit[1] != declared and not l1_pair:
                sha_bad += 1
                notes.append(f"ledger-rows-mismatch:{base}(账gz实{hit[1]}/声明{declared})")
            else:
                notes.append(f"ledger-ok:{base}(gz账行={hit[1]})")
            if not l1_pair:
                ledger_rows = str(hit[1])
    # L1 entries_file 口径
    entry_sha_ok = entry_rows_ok = None
    if mf["entries_file"]:
        base = os.path.basename(mf["entries_file"])
        hit = _fget(content, mf["entries_file"])
        if not hit:
            sha_bad += 1; notes.append(f"entries-file-missing:{base}")
        else:
            sha_a, rows_a, _ = hit
            entry_sha_ok = (not mf["entries_sha"]) or sha_a == mf["entries_sha"].lower()
            if not entry_sha_ok:
                sha_bad += 1; notes.append(f"entries-sha-mismatch:{base}")
            else:
                checked += 1; notes.append(f"entries-sha-ok:{base}")
            if declared is not None and rows_a != declared:
                entry_rows_ok = False
                notes.append(f"entries-rows-mismatch:{base}(声明{declared}/实{rows_a})")
            else:
                entry_rows_ok = True
    # 外部台账行合计核对（B 路 L1: 00-wave11-ledger.json unique; w13+ 走波次账册, 跳过）
    wv_m = re.match(r"^distill-w(\d+)-", r["zip_name"])
    wv_n = int(wv_m.group(1)) if wv_m else 0
    if r["route"] == "b" and mf["entries_file"] and wv_n < 13:
        led = load_b_l1_ledger()
        key = os.path.basename(mf["entries_file"])
        if key in led:
            ledger_rows = led[key]
            if declared is not None and ledger_rows != declared:
                sha_bad += 1
                notes.append(f"ledger-mismatch:台账{ledger_rows}/manifest{declared}")
            else:
                notes.append(f"ledger-ok:unique={ledger_rows}")
        else:
            notes.append(f"ledger-batch-missing:{key}")
    elif mf["file_decls"]:
        real_sum = sum(v[1] for k, v in content.items()
                       if os.path.basename(k) in {os.path.basename(x[0]) for x in mf["file_decls"]})
        ledger_rows = real_sum
    # 总闸: manifest 行数 = zip 实数行 (L1 双件口径按 entries 行数)
    # B 路波次账册交叉核对 (闸3 等效): zip sha256+bytes 对 registry-bW.json
    wm = re.match(r"^distill-w(\d+)-", r["zip_name"])
    if wm and int(wm.group(1)) >= 13:
        wv = wm.group(1)
        try:
            reg = json.load(open(B13_REG_TPL.format(w=wv)))
            hitr = next((x for x in reg.get("zips", []) if x.get("zip") == r["zip_name"]), None)
            if hitr is None:
                rows_warn += 1; notes.append("b13-reg-zip-missing(登记册无此包,留证待B路补登)")
            elif hitr.get("sha256") == r["zip_sha256"] and int(hitr.get("bytes") or -1) == int(r["zip_bytes"]):
                checked += 1; notes.append("b13-reg-sha-ok")
            else:
                sha_bad += 1; notes.append("b13-reg-SHA-MISMATCH")
        except FileNotFoundError:
            notes.append("b13-reg-file-missing(账册未落盘,降级仅四闸)")
        except Exception as e:
            notes.append(f"b13-reg-err:{type(e).__name__}")
    zero = (declared is not None and declared == total_cmp) and sha_bad == 0
    if declared is None:
        zero = False; notes.append("declared-rows-missing")
    elif declared != total_cmp:
        notes.append(f"TOTAL-MISMATCH:声明{declared}/实{total_cmp}")
    r["manifest_rows"] = str(declared) if declared is not None else ""
    r["actual_rows"] = str(total_cmp)
    r["ledger_rows"] = str(ledger_rows) if ledger_rows != "" else ""
    r["reconcile"] = "ok" if zero else "diff"
    r["reconcile_notes"] = f"checked={checked};sha_bad={sha_bad};rows_warn={rows_warn}; " + "; ".join(notes)
    if zero:
        if r["delivery"] == "inbox":
            r["delivery"] = "reconciled"
        dst = os.path.join(DELIV, r["zip_name"])
        if os.path.dirname(zpath) == INBOX and os.path.abspath(zpath) != os.path.abspath(dst):
            shutil.move(zpath, dst); r["zip_path"] = dst
    save_ledger(rows)
    print(f"[{'ok 零差异' if zero else 'diff'}] {r['zip_id']} {r['zip_name']} "
          f"声明={declared} 实数={total_cmp} 账核={ledger_rows or '-'} sha_bad={sha_bad} warn={rows_warn}")
    if not zero:
        for n_ in notes:
            print("   -", n_)
        # B4 修复：判 diff 时以退出码表达（3 = 对账未过，与 DUP-GATE 同级）。
        # CI 不必再 grep 输出文本判成败。加 --exit-zero 兼容 v1 行为。
        if not os.environ.get("CORPUS_DISTILL_EXIT_ZERO"):
            sys.exit(3)

def _advance(r, new_state, ts_col):
    flow = {"inbox": 0, "registered": 0, "reconciled": 1, "forwarded": 2,
            "confirmed": 3, "src-cleared": 4}
    if r["reconcile"] != "ok":
        print(f"[block] {r['zip_id']} 对账未通过({r['reconcile']})"); return False
    if flow.get(new_state, 0) != flow.get(r["delivery"], 0) + 1:
        print(f"[block] 状态机不符: {r['delivery']} → {new_state}"); return False
    r["delivery"] = new_state; r[ts_col] = now()
    return True

def cmd_forward(a):
    rows = load_ledger()
    r = find_row(rows, a.zip_id, a.zip_name)
    if not r: sys.exit("[err] 未找到登记")
    if _advance(r, "forwarded", "delivered_at"):
        save_ledger(rows)
        print(f"[fwd] {r['zip_id']} {r['zip_name']} → 已转发群交付")

def cmd_confirm(a):
    rows = load_ledger()
    r = find_row(rows, a.zip_id, a.zip_name)
    if not r: sys.exit("[err] 未找到登记")
    if _advance(r, "confirmed", "src_notice_at"):
        st = load_state()
        n = int(r["manifest_rows"] or r["actual_rows"] or 0)
        st["delivered_raw_cum"] = st.get("delivered_raw_cum", 0) + n
        save_state(st); save_ledger(rows)
        print(f"[cfm] {r['zip_id']} 确认回执登记 (+{n} raw, 累计 {st['delivered_raw_cum']:,})")
        print(f"[notice] 删源通知 → route-{r['route']} 源={r['source']} part={r['part']}: "
              f"{r['zip_name']} 已零差异交付确认, 即删源腾盘(哈希账/台账保留)")

def cmd_confirm_batch(a):
    """批量确认: --route b --source-prefix '' 或逐个"""
    rows = load_ledger()
    st = load_state()
    sel = [r for r in rows if r["delivery"] == "forwarded"
           and (not a.route or r["route"] == a.route)
           and (not a.prefix or r["source"].startswith(a.prefix))]
    for r in sel:
        if _advance(r, "confirmed", "src_notice_at"):
            n = int(r["manifest_rows"] or r["actual_rows"] or 0)
            st["delivered_raw_cum"] = st.get("delivered_raw_cum", 0) + n
            print(f"[cfm] {r['zip_id']} {r['zip_name']} (+{n})")
    save_state(st); save_ledger(rows)
    print(f"[batch] 确认 {len(sel)} 包, 累计 raw {st['delivered_raw_cum']:,}")
    for r in sel:
        print(f"[notice] 删源通知 → route-{r['route']} 源={r['source']} part={r['part']} ({r['zip_name']})")

def cmd_clear(a):
    rows = load_ledger()
    r = find_row(rows, a.zip_id, a.zip_name)
    if not r: sys.exit("[err] 未找到登记")
    if r["delivery"] != "confirmed":
        print(f"[block] {r['zip_id']} 尚未 confirmed"); return
    r["delivery"] = "src-cleared"; r["src_cleared_at"] = now()
    save_ledger(rows); print(f"[clr] {r['zip_id']} 源删除回执, 全链闭合")

def cmd_purge(a):
    rows = load_ledger()
    r = find_row(rows, a.zip_id, a.zip_name)
    if not r: sys.exit("[err] 未找到登记")
    if r["delivery"] not in ("confirmed", "src-cleared"):
        print("[block] 仅交付确认后可清本地副本"); return
    if not a.force:
        print("[dry] 加 --force 执行"); return
    if r["zip_local"] == "yes" and os.path.exists(r["zip_path"]):
        os.remove(r["zip_path"])
        r["zip_local"] = "purged"; save_ledger(rows)
        print(f"[purge] {r['zip_id']} 本地副本已清 (回盘 {int(r['zip_bytes'])/1e6:.1f}MB)")

def cmd_supersede(a):
    """重号裁决: 将在册件标 superseded 终态 (by=取代件 zip_id 或 manual)"""
    rows = load_ledger()
    r = find_row(rows, a.zip_id, a.zip_name)
    if not r: sys.exit("[err] 未找到登记")
    if r["delivery"] == "superseded":
        print("[skip] 已是 superseded"); return
    r["delivery"] = "superseded"
    r["reconcile_notes"] = (r["reconcile_notes"] +
                            f"; superseded-by:{a.by or 'manual'}; reason:{a.note or ''}")[:500]
    save_ledger(rows)
    print(f"[sup] {r['zip_id']} {r['zip_name']} → superseded (by {a.by or 'manual'})")

def cmd_gate(a):
    """唯一性闸全账审计: 路由+源+partNN 零重号 (superseded 件不计)"""
    rows = load_ledger()
    seen, dups = {}, []
    for r in rows:
        if r["delivery"] == "superseded":
            continue
        p = str(r["part"]).strip()
        k = (r["route"], r["source"], str(int(p)) if p.isdigit() else p)
        if k in seen:
            dups.append((k, seen[k], r))
        else:
            seen[k] = r
    sup = sum(1 for r in rows if r["delivery"] == "superseded")
    if dups:
        print(f"[gate] ⚠ 历史台账 {len(dups)} 处重号 (需裁决):")
        for k, r0, r1 in dups:
            print(f"  r-{k[0]}/{k[1]}#p{k[2]}: {r0['zip_id']}({r0['delivery']}) vs {r1['zip_id']}({r1['delivery']})")
        sys.exit(3)
    print(f"[gate] 全台账 {len(rows)} 包 (含 superseded {sup}) 路由+源+partNN 唯一性: CLEAN 零重号")

def cmd_status(a):
    rows = load_ledger()
    st = load_state()
    print(f"=== 滚动画册总登记簿 @{now()} ===")
    print(f"磁盘: free {disk_free_gb():.1f}G / used {disk_used_pct():.0f}%")
    print(f"交付确认累计 raw: {st.get('delivered_raw_cum',0):,} | 下一简报阈值: {st.get('next_brief_at',0):,}")
    by = {}
    for r in rows:
        by.setdefault(r["reconcile"], []).append(r)
    for k, v in by.items():
        print(f"[{k}] {len(v)} 包")
    for r in rows:
        print(f"{r['zip_id']} r-{r['route']} {r['source']}#p{r['part']} {int(r['zip_bytes'])/1e6:.1f}MB "
              f"rows={r['manifest_rows'] or '?'} 实={r['actual_rows'] or '?'} "
              f"对账={r['reconcile']} 交付={r['delivery']} local={r['zip_local']}")

def cmd_briefing(a):
    rows = load_ledger()
    st = load_state()
    cum = st.get("delivered_raw_cum", 0)
    mark = st.get("next_brief_at")
    if mark is None:
        # 终线达成后 next_brief_at=null: 无挂账阈值, 例行调用零动作防崩 (2026-12-22 修复), --force 产快照
        if not a.force:
            print(f"[brief] 无挂账简报阈值 (cum={cum:,}, 终线已达成) — 例行快照跳过")
            return
        mark = cum
    fired = cum >= mark
    lines = [f"# 滚动画册简报 @{now()}", "",
             f"- 磁盘水位: free **{disk_free_gb():.1f}G** / used {disk_used_pct():.0f}%",
             f"- 交付确认累计 raw: **{cum:,}**",
             f"- 登记簿: {len(rows)} 包 (ok={sum(1 for r in rows if r['reconcile']=='ok')})",
             "", "| zip | 路/源 | 声明行 | 实数行 | 对账 | 交付 |", "|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['zip_id']} {r['zip_name']} | r-{r['route']}/{r['source']}#p{r['part']} "
                     f"| {r['manifest_rows'] or '?'} | {r['actual_rows'] or '?'} | {r['reconcile']} | {r['delivery']} |")
    if fired:
        lines += ["", f"> ⛳ {int(mark)//1_000_000}M 节点触发 (阈值 {mark:,}, 累计 {cum:,})"]
        os.makedirs(BRIEFDIR, exist_ok=True)
        fp = os.path.join(BRIEFDIR, f"briefing-{int(mark)//1_000_000}M-{time.strftime('%Y%m%d-%H%M%S')}.md")
        open(fp, "w", encoding="utf-8").write("\n".join(lines))
        if st.get("next_brief_at") is not None:
            st.setdefault("briefed_marks", []).append({"mark": mark, "at": now(), "cum": cum})
            while st["next_brief_at"] <= cum:
                st["next_brief_at"] += 50_000_000
            save_state(st)
        print(f"[brief] 简报已生成: {fp}")
    else:
        print("\n".join(lines))
        print(f"\n[info] 未达 {mark:,} (差 {mark-cum:,})")

def main():
    # B3 修复：进入任何子命令前，确保 inbox / delivered 存在
    ensure_dirs(INBOX, DELIV, os.path.dirname(LEDGER) or ".", os.path.dirname(STATE) or ".")
    # 进程级台账写锁: 防守护与手动命令并发丢失更新 (2026-12-19 竞态教训)
    import fcntl
    lock_fp = open(LEDGER + ".lock", "w")
    fcntl.flock(lock_fp, fcntl.LOCK_EX)
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("receive"); p.add_argument("--zip", required=True)
    p = sub.add_parser("reconcile"); p.add_argument("--zip-id"); p.add_argument("--zip-name")
    p.add_argument("--recheck", action="store_true")
    p = sub.add_parser("forward"); p.add_argument("--zip-id"); p.add_argument("--zip-name")
    p = sub.add_parser("confirm"); p.add_argument("--zip-id"); p.add_argument("--zip-name")
    p = sub.add_parser("confirm-batch"); p.add_argument("--route"); p.add_argument("--prefix", default="")
    p = sub.add_parser("clear"); p.add_argument("--zip-id"); p.add_argument("--zip-name")
    p = sub.add_parser("purge"); p.add_argument("--zip-id"); p.add_argument("--zip-name")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("supersede"); p.add_argument("--zip-id"); p.add_argument("--zip-name")
    p.add_argument("--by", default=""); p.add_argument("--note", default="")
    sub.add_parser("status")
    sub.add_parser("gate")
    p = sub.add_parser("briefing"); p.add_argument("--force", action="store_true")
    a = ap.parse_args()
    {"receive": cmd_receive, "reconcile": cmd_reconcile, "forward": cmd_forward,
     "confirm": cmd_confirm, "confirm-batch": cmd_confirm_batch, "clear": cmd_clear,
     "purge": cmd_purge, "supersede": cmd_supersede, "status": cmd_status,
     "gate": cmd_gate, "briefing": cmd_briefing}[a.cmd](a)

if __name__ == "__main__":
    main()
