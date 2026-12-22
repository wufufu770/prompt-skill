# CHANGELOG · corpus-distill

## v2.1.0 数据层重构 + 交付硬门化（2026-12-22）

**定位**：v2.0 是「v1 采集流水线 + v2 知识核」的叠加。本版不拆包、不改两轨职责，
只做三件事：**把数据层的虚高水分挤掉**、**把规范里的评分表变成可执行的闸门**、
**把脚本的静默失败变成显式退出码**。

### 关键发现：A 路的真实模板数是 48，不是 390

v2.0 的 A 路 response 是「形态模板 + 注入的 prompt 片段」拼出来的。清洗掉注入片段后：

- A 路 390 条 entry → **48 张形态范式卡**（前 20 张覆盖 93%）。
- C 路 369 条 entry → **366 张真知识卡**（每条基本唯一，可直接复用参数与口径）。
- 合计 **759 条 entry → 414 张范式卡**。

v2.0 CHANGELOG 宣称的「759 条金样例」被注入碎片虚增了三倍以上。
清洗方法见 `scripts/migrate_paradigms.py`：用 prompt 原文定位删除（LCS + 首词锚定），
不依赖启发式猜测。

### 新增

- `references/paradigms.jsonl` — 414 张范式卡（schema v2 统一字段，替代 v1 双路异构 entry）
- `references/paradigms-index.tsv` — 检索索引（12 列，id/route/capability/domain/quality_tier/
  difficulty/langs/is_skeleton/skeleton_id/…）
- `references/paradigms.schema.json` — 范式卡 JSON Schema（两路统一，15 个属性）
- `references/provenance-policy.md` — 溯源口径政策（A-1 / C-2），把 153 KB 重复口径长句提到包级
- `scripts/migrate_paradigms.py` — v1 entry → v2 范式卡（幂等，带 prompt 注入清洗）
- `scripts/lint_paradigms.py` — 9 项数据质量断言（纯标准库，自带 JSON Schema 子集校验器）
- `scripts/selfcheck.py` — 交付硬门：5 道硬门 + 六维自动评分 + **G3 骨架逃逸检测**
- `manifest.json` — 机器可读模块元数据（module_id / entrypoints / permissions / integrity）
- `tests/` — 23 项回归断言（范式卡与硬门 9 + 四闸 9 + 守护脚本 5）

### 变更

- `SKILL.md` 重写：**单包双轨路由表**置顶（先判轨再执行），description 从 373 字符压到 121，
  五总纲/红线/长度分区/诚实口径内联，细则留在 references。
- `references/patterns-rubric.md` → `references/rubric.md`，新增 §4.5 骨架逃逸（机器可检）。
- `references/golden_query.py` → `scripts/golden_query.py`：数据源换范式卡库，
  **一套参数打通两路**（v1 的 `--capability` 只对 A 路、`--domain` 只对 C 路），
  默认 C 路真知识优先，命中骨架卡显式警告。
- `scripts/golden_sample.py`：数据源换范式卡库，新增 `--real` / `--skeleton`。
- `references/coverage-map.md`：计数口径更新到 414 张卡，补 v2.1 口径变更说明。
- `references/four-gate-audit.md`：账册列数 21 → **20**（原文有误），补 v2.1 脚本行为变更节。

### 修复（脚本层）

| # | 问题 | 现象 | 修法 |
|---|---|---|---|
| B1 | `batch-recv-reconcile.sh` 默认波次硬编码 `w11` | 换批次后**静默空跑**，日志看起来正常 | 默认全波次；一个包都没匹配到时输出 `[WARN]` 并 exit 2 |
| B2 | 两个守护脚本硬编码相对路径 `zip-ledger.tsv` | **忽略 `CORPUS_DISTILL_LEDGER`**，可能与 zipbook 写的账册不是同一份 | 统一从环境变量解析 |
| B3 | `zipbook.py` receive/forward 不自建目标目录 | 独立部署 FileNotFoundError | 启动即 makedirs inbox/delivered/账册目录 |
| B4 | `reconcile` 判 diff 时 exit 0 | CI 只能 grep 输出文本判成败 | 判 diff 时 exit 3（与 DUP-GATE 同级）；`CORPUS_DISTILL_EXIT_ZERO=1` 兼容 v1 |
| B5 | 文档「账册 TSV 21 列」 | 实际 20 列 | 修正 + lint 锁住 |

### 退出码契约（v2.1 新增，CI 可直接用）

```
0  成功
2  参数/用法错误
3  对账未过（diff）或闸拒（DUP-GATE / ID-GATE）——待整改，不入交付
4  批处理空跑（batch-recv-reconcile.sh 未匹配到任何包）
```

### 体积

| | v2.0 | v2.1 |
|---|---|---|
| 数据层 | 842 KB / 759 条 entry | **464 KB / 414 张范式卡** |
| 脚本 | 6 个 | 9 个（新增 migrate / lint / selfcheck） |
| description | 373 字符 | **121 字符** |
| 回归测试 | 无 | **23 项断言** |

### 保留（v2.0 原样）

- `references/pipeline-v1.md`（v1 SKILL.md 全文）、`strategy-spectrum.md`、
  `sharding-delivery.md`、`closing-sop.md`、`samples/` 三件样例
- `scripts/register.py`、`scripts/inbox-watch.sh`（除 B2/B3 两处修正）
- 四闸判据、状态机、账册口径与 v1 反模式清单，全部不动
