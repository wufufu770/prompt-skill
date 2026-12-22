---
name: corpus-distill
description: 大规模语料采集与审计交付的全流程 skill（语料蒸馏·corpus-distill）。按采集策略 V1–V5 选型定口径，执行「分片打包 → 投站 → 四闸审计 → 确认落账 → 闭账归档」的滚动画册流水线：哈希去重（sha256+Jaccard）、新鲜度四档（T0–T3）、质量分级（S/A/B/C）、manifest 协议、唯一性闸、50M 里程碑简报、删源闭环。当用户说"采集语料 / 更新语料 / 语料入库 / 蒸馏语料 / 打包投站 / 四闸对账 / 滚动画册 / 闭账 / 语料样本要 1M+ / 3 亿级语料 / 样本越多越好越新越权威"，或出现 distill-w*.zip 需要审收登记时，必须触发本 skill。
---

# 语料蒸馏（corpus-distill）· 大规模语料采集-审计-交付流水线

这个 skill 干三件事：

1. **采集策略选型**：按目标量级与口径，从 V1（窗口基线）→ V2（领域定向）→ V3（放开口径）→ V4（条目级百万级）→ V5/V5-v2（亿级/三亿级信源矩阵）中锁定一版口径，全部策略谱系见 `references/strategy-spectrum.md`
2. **分片投站**：按统一命名 + manifest 协议把语料分片打包投递到 inbox，见 `references/sharding-delivery.md`
3. **四闸审计与闭账**：zip 完整性 → manifest=实数 → 哈希账 sha 交叉 → 账行合计，四闸零差异才放行交付；用户确认后落账、purge、删源、闭账归档，见 `references/four-gate-audit.md` 与 `references/closing-sop.md`

不做：语料正文的内容质量人工评审（只做结构化审计与账目闭环）；skill 蒸馏回灌的写作层（那是下游 research 报告的事）。

---

## 何时触发

- "帮我采一批语料 / 更新语料库 / 要 1M 或 3 亿级样本"
- "样本要多源、来源广、领域广、越新越权威"
- "这个 distill-w11-axxx-partNN.zip 帮我审一下 / 入账"
- "四闸对账 / 全站盘点 / 闭账归档 / 删源"
- 任何包名匹配 `distill-w<波次>-<路由><源>-part<NN>.zip` 的文件出现在工作区

---

## 工作流

### Step 1: 定角色与口径（先读策略谱系）

三角色分工：**规划**（拆任务包、写策略，不指派人）→ **采集**（按策略分路 A/B/C 执行）→ **审收**（本 skill 的账册中枢）。

按用户目标选策略版（详表见 `references/strategy-spectrum.md`）：

| 用户口径 | 选版 | 关键机制 |
|---|---|---|
| 有限窗口采样（万级） | V1 | 格式族 F1–F6 计数、D1–D4 去重、新鲜度五级核验 |
| 每域定向（如 13 域 × 1 万） | V2 | 领域词表分区、fit 门、单源占比门；⚠️ 先做诚实预判，严禁凑数 |
| 放开口径（质量优先） | V3 | 硬新鲜门撤销 → T0–T3 四档排序；quality_grade S/A/B/C；质量×新鲜度双因子信号门 |
| 百万级（1M+） | V4 | 叠加条目级样本层（逐条 sha256 去重），文件级/条目级双账分记严禁混算 |
| 亿级/三亿级（多源广域） | V5→V5-v2 | 34 源位矩阵、十域覆盖、L1/L2/L3（D/P）分轴、抽样三元组声明、血缘闸门 |

**选定后即冻结口径**：后续增量口径冲突回写 V(x).1 修订案，不得中途偷换。

### Step 2: 采集与哈希账（路侧执行纪律）

- 三路路由 A/B/C 按格式族归属（F1→A、F2/F3→B、F4/F5/F6→C），样本归格式族所在路由，移交记 `notes=handoff→X`，任何人不得跨族计数；
- 哈希账按源拆分落盘：`route-<路>-hashes-src-<源名>[-bNN].tsv.gz`（A/B 三列 sha256+sample_id+dataset_id；C 路单列 16hex 截断），用 `scripts/register.py` 幂等登记；
- 抽样必须先声明三元组（源 URL/分片路径 + 分层键值 + 随机种子），严禁无声明抽样、严禁开头截取式抽样；配比上调自下一分片生效，已落盘件照旧入账，严禁回滚重采；
- 血缘闸门：派生源（如 FLAN↔OpenOrca/dolphin、CulturaX⊃mC4、big_patent≈Google Patents）按 `references/strategy-spectrum.md` §血缘闸门处置，单源入账或双键兜底，严禁双计；
- 波次纪律：每波 ≤30 分钟时间盒、增量落盘可断点续采、每波 README 必含「信源×实采×新鲜度分布×配额事件×缺口诚实声明」。

### Step 3: 分片打包投站

按 `references/sharding-delivery.md` 全文执行，硬规则：

- 命名 `distill-w<波次>-<路由><源>-part<NN>.zip`，投递位 `<corpus>/rolling-zips/inbox/`；
- zip 根目录必含 `manifest.txt`（标准式样例见 `references/samples/manifest.example.txt`）：route/source/part/rows/sample_decl/lineage/hashbook 声明逐件一行；
- 同一 (路由, 源, partNN) 三元全局唯一，重号会被唯一性闸拒收隔离。

### Step 4: 四闸审收（到站即审）

核心命令（`scripts/zipbook.py`，账册 TSV + 状态 JSON 全落盘）：

```bash
python3 scripts/zipbook.py receive  --zip <inbox 内的 zip>   # ① 登记编号 Z-NNNN
python3 scripts/zipbook.py reconcile --zip-name <包名>        # ②③④ 四闸实审
python3 scripts/zipbook.py forward  --zip-name <包名>        # 四闸零差异 → delivered/ 待确认
python3 scripts/zipbook.py confirm-batch --route a --prefix distill-w11-a  # 用户确认后逐件落账
python3 scripts/zipbook.py gate       # 全账唯一性闸实跑（路由+源+part 唯一）
python3 scripts/zipbook.py status     # 状态总览
python3 scripts/zipbook.py briefing   # 50M 里程碑简报（next_brief_at 越线自动触发）
python3 scripts/zipbook.py purge --zip-id Z-0042            # 确认后回盘本地副本（账行永留）
```

四闸判据与状态机（inbox→registered→reconciled→forwarded→confirmed→src-cleared）见 `references/four-gate-audit.md`。任一闸不符即 `diff` 挂起整改；重号/身份不符 exit 3 → 隔离 `inbox-dup/` 待裁决。

### Step 5: 常态守护（可选但强烈建议）

```bash
nohup bash scripts/inbox-watch.sh &        # 60s 到包即审守护：receive→reconcile→forward 全自动链
bash scripts/batch-recv-reconcile.sh       # 环境死亡/重启后全站批量盘点补审
```

守护机制：flock 单例防双例、20s 半写防护、同名同 sha 残站跳过、连续 3 次异常隔离待人工、15 分钟心跳、简报自动触发。部署前确认脚本头部路径（支持 `CORPUS_DISTILL_*` 环境变量重定向，详见脚本头注释）。

### Step 6: 确认、闭账与交付

1. **合并确认批到门槛即向用户提请收货**，报清「件数 / 行数 / 分路构成 / 里程碑落点」；
2. 用户确认后 `confirm-batch` 落账（累计 raw +N），`purge` 回盘，删源令随 confirm 盖章下发；
3. 闭账时按 `references/closing-sop.md`：三路各出「闭账简报 + CLOSED_SNAPSHOT 快照 + 闭账日志」，终审四证/五证全绿（批账↔总账逐位 1:1）才定格；
4. 对外报告样本量必须分层表述（文件级 N + 条目级 M + L3-D/L3-P 分轴），任何总量表述注明口径，严禁只报大数。

---

## 核心账册（唯一事实源）

- 账册 TSV `zip-ledger.tsv`（21 列全生命周期）+ 滚动状态 `rolling-state.json` 即唯一事实源，哈希账/台账/manifest 删源后永留，保证全链可追溯；
- 样例（结构与字段说明）见 `references/samples/`：`zip-ledger.sample.tsv`、`rolling-state.sample.json`；
- 全量实账与语料数据体积大（GB 级），**不入本 skill 包**，部署时以 `CORPUS_DISTILL_LEDGER` / `CORPUS_DISTILL_STATE` / `CORPUS_DISTILL_CORPUS_ROOT` 环境变量指向实际账册与语料区即可。

## 反模式（不要做）

- ❌ 凑数：窗口外样本、无新鲜度证据、重复内容充量——全部样本必须 `fresh_evidence_url` + `sha256` 双留痕可审计；
- ❌ 名义数当达标数：数据集名义体量（如 LMSYS 100 万）只作预估，达标只认去重账目实测；
- ❌ 混账：文件级/条目级、L3-D/L3-P、confirmed/src-cleared 分账分轴，严禁混算互转计数；
- ❌ 跨族计数：样本归格式族所在路由，发现渠道不改变归属；
- ❌ 账目漂移：环境死亡重启后必须 `batch-recv-reconcile.sh` 全站盘点补审对齐，禁止「宣布已入账」不落账；
- ❌ 静默放弃：单信源达成率 <50% 或配额阻断 >2h → 写 README 换源并声明缺口，不虚报达成。

## 快速自检（每轮审收后输出）

```
✓ gate：全账唯一性 CLEAN 零重号
✓ 四闸：reconcile ok，manifest_rows = actual_rows = ledger_rows
✓ 累计：confirmed + src-cleared 行数合计 = 账册累计（awk 复算逐位一致）
✓ 磁盘：水位与守门线（如 3.5G/3G floor）在限内
⚠ 待确认批：<件数/行数/前缀>，向用户提请收货
```
