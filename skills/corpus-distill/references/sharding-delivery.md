# 分片投站规范（命名 · manifest · 目录 · 哈希账）

> 提炼自滚动画册总登记簿协议与三路投递标准。投站不合规范 = 四闸对账不过，不入交付。

---

## 1. 目录布局（corpus 区）

```
<corpus>/                          # 默认 shared/prompt-skill-语料更新/corpus，可环境变量重定向
├── rolling-zips/
│   ├── inbox/                     # ★ 投站位（守护监听此处）
│   ├── inbox-dup/                 # 唯一性闸拒收隔离区（待裁决）
│   ├── delivered/                 # 四闸通过、待用户确认的在站件
│   └── 00-滚动画册总登记簿协议.md
├── 01-samples/<route>/...         # 样本清单（samples.jsonl + README）
├── 02-raw/<route>/<origin>/...    # 样本正文
├── 03-dedup/                      # hashes.jsonl + 各路哈希账
└── 04-cache/                      # sha1(url) 抓取缓存，24h 有效
```

## 2. zip 命名规范（全局唯一键）

```
distill-w<波次>-<路由><源名>-part<NN>.zip
例：distill-w11-aflan-part01.zip
    distill-w14-bmnbvc-part03.zip
```

- 路由 `a|b|c`；源名小写连字符；part 两位零填充；
- **唯一性三元组 = (route, source, part)**，全账不得重号（gate 实跑 CLEAN）；
- 残件/重投：同名同 sha = 在册残站自动跳过；同名异 sha = 交闸裁决。

## 3. manifest.txt 协议（zip 根目录必含）

标准式（key: value，逐账件一行）：

```
route: a
source: flan
part: 01
rows: 522311
sample_decl: <抽样声明：抽样维度×配比×种子，或"全量">
lineage: <血缘声明：与已采源的派生/重叠关系>
hashbook_root: <哈希账目录提示（可选）>
hashbook: <账文件名>,<sha256>,<rows>     ← 每账件一行，账件本体须可达
files: <zip 内条目文件名>,<rows>          ← 每件一行
```

富格式（B 路中文层等）：`route: B` + `wave:` + `axis: L3` + `account_rows:`（或 `total_account_rows:`/`unique_entries:` 任一为总行数声明）+ 逐账行 `<文件名> sha256=<64hex> rows=<n>`；L1 entries 包：`entries_file:` + `entries_sha256:`。

解析器已自适应三种格式（标准式 / 富格式含同行多键 `k1: v1 | k2: v2` / w13 紧凑式 `key=value`），但**行数声明键必须存在**，否则 ②④ 闸必挂。

## 4. 哈希账规范（路侧落账，先登记后投站）

| 路 | 文件模式 | 内容 |
|---|---|---|
| A | `route-a-hashes-src-<源名>.tsv.gz` | 三列：sha256 + sample_id + dataset_id（32hex） |
| B | `route-b-hashes-src-<源名>.tsv.gz` | 同 A |
| C | `route-c-hashes-src-<源名>-bNN.tsv.gz` | 单列 sha256 前 16hex（64bit 截断），按源+批拆分（≤20 源件/批） |

- 哈希宽度统一按 16hex（64bit）对齐，3 亿规模碰撞期望 <0.002；
- 每账件允许侧车元数据（`*.rows` / `*.meta.json` 含 rows 字段），登记器侧车优先；
- 登记：`python3 scripts/register.py --route a --path <哈希账目录> [--pattern '...']`，幂等（同 file+sha256 跳过），流式数行零内存膨胀，sha256 对 .gz 原字节计算；
- **哈希账/台账/manifest 删源后永留**，源件本体可清。

## 5. 投站后自动流水线（标准路径）

```
投站 inbox
  → inbox-watch.sh 60s 内发现（20s 半写防护后）
  → receive（①闸+登记）
  → reconcile（②③④闸）
  → forward（四闸零差异 → delivered/，汇总员随合并确认批向用户提请收货）
  → 用户确认 → confirm-batch 落账（累计 raw +N）
  → purge 回盘 + 删源令随 confirm 盖章下发 → 路侧删源 → clear 回执 → src-cleared
```

- 闸拒 exit 3 → inbox-dup/ 隔离，等待人工裁决后整改重投；
- reconcile 未过 → 留站整改，对应路由自查重报；
- 无守护时手动逐件执行 `zipbook receive/reconcile/forward`，或 `batch-recv-reconcile.sh` 批量盘点。

## 6. 里程碑简报与磁盘守门

- rolling-state.json：`delivered_raw_cum` 累计、`goal`、`milestone_plan`、`next_brief_at`（50M 步进）、`briefed_marks` 谱系；
- 每 50M raw 自动产 `briefings/briefing-<M>M-<时间戳>.md`（简报要素：已交付 zip 清单 + 累计行数 + 分路构成 + 磁盘水位），汇总员渲染 HTML 发群；
- 磁盘守门线（可按环境调整，默认先例）：gz 总预算 A ≤1.2G / B ≤3G / C ≤5G；硬守门 3~3.5G floor；超线优先 purge confirmed 件回盘。
