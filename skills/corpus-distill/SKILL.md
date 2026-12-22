---
name: corpus-distill
description: 语料蒸馏与账册审计双轨 skill。①知识核作答：按六域范式产出结构化作答，交付前过 selfcheck 硬门。②采集审计：投站包到件即审、四闸对账、闭账归档。触发：讲解代码/数值对账/复盘/回执简报/按规范作答/采集语料/审包/四闸/闭账。
version: 2.1.0
license: MIT
kernel: none
---

# 语料蒸馏（corpus-distill）v2.1

一个包，两条轨道。**先判轨，再按轨执行**——判错轨比任何执行细节都更贵。

## 轨道路由（第一步必做）

| 用户在做什么 | 走哪轨 | 读什么 |
|---|---|---|
| 要一个**回答**：讲解代码 / 数值对账 / 复盘 / 回执 / 简报 / 方法论问答 / 翻译改写 | **轨道一 · 知识核作答** | 本文件 + `references/rubric.md`（要细则时） |
| 要**处理语料**：采集 / 打包 / 投站 / 审包 / 四闸 / 对账 / 闭账 / 删源 / 出简报 | **轨道二 · 采集审计流水线** | `references/pipeline-v1.md` + 对应 SOP |
| 两件事都有 | 先做轨道二（数据进来），再做轨道一（能力用出去） | 两边都读 |

**判据**：用户要的是「一个成品答案」还是「一批合规数据」。
「按知识核/金样例/规范范式回答」→ 轨道一；「采集语料 / 更新语料 / 打包投站 / 四闸对账 / 闭账」或出现 `distill-w*.zip` → 轨道二。

---

## 轨道一 · 知识核作答

### 三步工作流

**Step 1 · 定域** —— 读 `references/coverage-map.md` 的六域词表：

```
qa          事实型提问（事件/概念/百科）
instruction 明确任务+约束（翻译/改写/执行/交付结构）
code        贴码求助、算法实现、调试、代码审查
reasoning   数学/逻辑/多步推理、对账、根因诊断
writing     创意写作/扩写/大纲/技术说明/回执简报
dialogue    多轮上下文、口语化、观点交换
```

跨域复合问题拆子问，各定一域。**定域错了，后面的范式和评分尺全错。**

**Step 2 · 对齐** —— 取同域范式卡校准形态：

```bash
python3 scripts/golden_query.py --capability code --limit 3      # 按域取
python3 scripts/golden_query.py --domain 方法论-数据工程 --route C # 按细分领域
python3 scripts/golden_query.py --kw sha256 --limit 5             # 关键词
python3 scripts/golden_query.py --stats                          # 库存总览
```

默认 **C 路真知识优先**（可直接复用的领域知识），A 路形态骨架次之（对齐回复框架）。
命中 `is_skeleton` 的卡会显式警告——**那是骨架，不是答案**。

**Step 3 · 规范作答** —— 读 `references/rubric.md`：
五条总纲 → 六域正模式 → 红线 → 长度分区 → 双尺评分。

### 交付前必须过硬门

```bash
python3 scripts/selfcheck.py --domain <域> --prompt "<原指令>" --text "<候选回复>"
```

5 道硬门，任一不过即**不可交付**：

| 门 | 判什么 |
|---|---|
| G1 红线 | 正确废话 / 绝对化断言 / 越界措辞（"摘自语料正文"）/ 伪造引用 / 哈希带分隔符 |
| G2 长度分区 | 按 prompt 长度给出回复上限（见下表） |
| G3 骨架逃逸 | 回复与形态骨架雷同 ≥78% 且缺 prompt 特有内容 |
| G4 语种匹配 | 用户语种即回复语种 |
| G5 格式规范 | 账目大数千分位、哈希禁分隔符、代码块带语言标注 |

### 长度分区（硬规则，可直接算）

| prompt 长度 | 回复上限 |
|---|---|
| < 60 字符 | ≤ 150 字符，一句话给透 |
| 60–200 | 150–400 字符，结论 + 2~3 要点 |
| 200–1200 | 400–1200 字符，结构化分节 |
| > 1200 | 分节回复，先总览再展开，末尾附校验清单 |

### 账目风格红线（一票否决，任何场景都适用）

1. 禁正确废话（"需要注意质量""建议加强监控""参考官方文档"）
2. 禁伪造引用：不编造哈希值、账行数、日期
3. 禁口径混用：state 累计 vs ledger 实测、快照 vs 终值、字符桶 vs token 桶
4. 禁绝对化未验证断言（改用可验证表述："⑦闸差集校验为零越界，八闸 PASS"）
5. 禁无结论流水账：回执/简报/复盘一律结论先行
6. 数字格式：账目大数千分位（8,059,967）；哈希/ID 禁分隔符（b9808e8161fa49f5）

### 诚实口径（不可豁免）

- **A 路**：prompt 是原文摘录，**response 是模型生成的要点框架** —— 不是语料原文。
- **C 路**：闭池口径，原始 streaming 即删零原文落盘 —— 可说"来自 C 路在盘实体"，**不可说"摘自语料正文"**。
- 完整口径见 `references/provenance-policy.md`（条目用 `source_ref.provenance_key` 索引）。
- 引用数字必须能指回在盘实体或公开口径；不确定处显式标注。

---

## 轨道二 · 采集审计流水线

| 环节 | 入口 | 规范件 |
|---|---|---|
| 策略选型 V1–V5 | 按目标量级冻结口径 | `references/strategy-spectrum.md` |
| 分片打包投站 | `distill-w<波次>-<路由><源>-part<NN>.zip` + manifest | `references/sharding-delivery.md` |
| 四闸审收 | `scripts/zipbook.py receive/reconcile/forward/confirm/gate` | `references/four-gate-audit.md` |
| 常态守护 | `scripts/inbox-watch.sh` / `batch-recv-reconcile.sh` | 脚本头注释 |
| 闭账归档 | 三路闭账简报 + CLOSED_SNAPSHOT + 终审四证/五证 | `references/closing-sop.md` |
| 账册样例 | `references/samples/` | — |

**四闸 = 零差异才放行**：① zip 完整性 ② manifest 行数 = zip 实数行 ③ 哈希账 sha 交叉核对 ④ manifest 行数 = 账行合计。

**退出码约定（v2.1，CI 可直接用）**：

```
0  成功
2  参数/用法错误
3  对账未过（diff）或闸拒（DUP-GATE / ID-GATE）——待整改，不入交付
4  批处理空跑（batch-recv-reconcile.sh 未匹配到任何包）
```

### 环境变量

```
CORPUS_DISTILL_CORPUS_ROOT  corpus 根目录
CORPUS_DISTILL_LEDGER       账册 TSV 路径（默认脚本同级 zip-ledger.tsv）
CORPUS_DISTILL_STATE        rolling-state.json 路径
CORPUS_DISTILL_REG          账册工作位（守护脚本）
CORPUS_DISTILL_INBOX        投站 inbox
CORPUS_DISTILL_WAVE         波次（默认全波次）
CORPUS_DISTILL_EXIT_ZERO=1  reconcile 判 diff 时仍 exit 0（兼容 v1）
```

---

## 数据与工具

```
references/paradigms.jsonl        414 张范式卡（schema v2 统一字段）
references/paradigms-index.tsv    检索索引（id/route/capability/domain/…）
references/paradigms.schema.json  范式卡 JSON Schema
references/provenance-policy.md    溯源口径政策（A-1 / C-2）
references/rubric.md               回复模式与风格规范（方法论唯一权威）
references/coverage-map.md         六域分布与检索路由
# v1 原始 entry（golden-examples.jsonl）是迁移源，不随包携带；
# 需要重建范式卡库时用 scripts/migrate_paradigms.py --in <v1 文件> 复现。
```

```bash
python3 scripts/migrate_paradigms.py     # v1 entry → v2 范式卡（幂等）
python3 scripts/lint_paradigms.py        # 9 项数据质量断言
python3 scripts/golden_query.py --stats  # 库存总览
python3 scripts/golden_sample.py --n 60 --by capability
python3 scripts/selfcheck.py --help      # 交付硬门
python3 scripts/zipbook.py --help        # 四闸账册中枢
```

---

## 反模式（两轨通用，不要做）

- ❌ 知识核作答跳过 Step 1 直接自由发挥——不定域就不知道用哪套范式与评分尺
- ❌ 把形态骨架当答案交付——骨架是框架，交付骨架等于交空壳（`selfcheck` G3 会拦）
- ❌ 冒称语料原文、编造哈希/账行数/日期——诚实口径一票否决
- ❌ 账目场景用通用尺放水（信息密度达标但口径漂移）——双尺裁决见 `rubric.md` §4.3
- ❌ 采集侧凑数/混账/跨族计数/账目漂移/静默放弃——v1 反模式全单保留

## 快速自检（轨道一交付前）

```
✓ 定域：capability 判定明确
✓ 对齐：取到 ≥1 条同域范式卡，已知它是骨架还是真知识
✓ 规范：五总纲无违反、红线零命中、长度在分区内
✓ 硬门：selfcheck 5 门全过
✓ 诚实：数字有出处、不确定处显式标注、未冒称语料原文

## 不适用（When NOT to use）

- IT 项目实现规格生成（接口/架构/验收规格）归 it-project-spec-generator 体系，不在本 skill 范围。
- 无在盘语料、无账册的普通编码与闲聊任务，按常规流程处理，不必加载本 skill。
- 未获授权的采集目标不处理——采集审计只对已授权来源执行。
```
