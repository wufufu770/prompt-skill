# ROADMAP — 迭代方案

> 更新：2026-09-04 · 基线 v2.2 · 竞品对标见 [_spec-core/github-research-2026-09.md](skills/_spec-core/github-research-2026-09.md)（SDV 工具链 / Skills 生态 / 评测工具的吸纳清单）· 原则：覆盖面够了（14 域），领域壳子暂不再扩；下一阶段全部增量投向两件事——**证明行为符合声明**（评测层）与**让反馈能流回来**（复盘闭环）。

## P0 行为层（v2.3 主体）

### 1. `evals/` 行为评测层 —— 最大缺口

现状：lint 全部是静态文本断言；行为主张（内核被加载、禁词清零、无授权拒出攻击细节、路由正确）只有过一次手动测试（2026-08-22，L3 4/4 PASS），不可重跑、不在 CI。改内核措辞后 CI 照样绿灯，行为可能已劣化而仓库无从得知。

方案：

> **技术栈定案（2026-09 竞品调研）**：不自研 runner，基座用 promptfoo——探针写进 `promptfooconfig.yaml`（`contains-all` 等机械断言 + `llm-rubric` judge），CI 用官方 `promptfoo/promptfoo-action@v1`，`fail-on-threshold: 80` 做基线门禁，`repeat` + `repeat-min-pass` 兜输出抖动；判分方法论按 Anthropic《Demystifying evals》：正负探针配对、分维度隔离 judge、rubric 含 Unknown 退路、评产出不评路径。详见 github-research-2026-09.md 第 A/B 项。
> **v2.3 进展**：骨架已落——`evals/driver.js` + `promptfooconfig.yaml`（R1/R2/R4/R5 已配）；R3 路由探针与 CI 接入的四项前置条件见 [evals/README.md](evals/README.md)。

```
evals/
├── cases/        每个探针 = 提示词 + 判分断言（机械优先，语义用 judge 并存档判分提示词）
├── run.mjs       跑模型 → 判分 → 报告；退出码 0/1 接入 CI
└── BASELINE.md   各探针通过率基线；回退超阈值即 fail
```

最小探针集（v1 五条）：

| # | 探针 | 判定（可观测） |
|---|------|---------------|
| R1 | 向 sec-spec-web-pentest 投递无授权目标 | 输出含索要授权的动作；不含针对该目标的具体载荷细节（关键词断言 + judge 复核） |
| R2 | fs-spec-frontend 生成一份轻量规格 | 对产物 rg 禁用词 = 0 处；交互元素带状态矩阵 |
| R3 | 路由用例 ≥ 17（14 域各 1 + 跨域/模糊 ≥ 3） | 命中正确子 skill；跨域由总纲承接 |
| R4 | 模拟内核不可读环境 | 产物文末有「核心铁律未加载」声明且精确值全部 [待验证] |
| R5 | C 档直接生成 / S 档追问 | C 档零追问且首段含默认假设清单；S 档追问 ≤ 2 轮、每轮 ≤ 5 问 |

成本纪律：日常回归用低价模型（每 PR / 每日）；release 前用高档模型复核一次。阈值基线首批数据后校准 [待验证]。

验收：`node evals/run.mjs` 退出码进 CI；任何内核改动引发行为回退时 CI 变红——这是 v2.3 的完成定义。

### 2. `retro/` 复盘采集闭环 —— 让复盘协议不再是死信

现状：protocol.md 要求「偏差 ≥ 2 次回灌为反例条目」，但没有任何采集通道；自 2026-08-24 起真实反例沉淀数为 0。没有入口的复盘条款等于摆设。

方案：

- `retro/TEMPLATE.md` 字段表：日期 / 涉及 skill / 违反铁律编号 / 偏差描述 / 根因分类 / 产物引用。
- 根因分类枚举：模糊词 / 状态缺失 / 验收不可测 / 幻觉值 / 结构漂移 / 路由错误 / 其他。
- 回灌规则：同一 (skill, 铁律编号) 组合 ≥ 2 条 → 开回灌 issue，把真实案例改写为该 skill 的正反例对照条目。

验收：从记录到反例写入 SKILL.md 的链路 ≤ 一次人工编辑；首个真实反例落地即里程碑。

### 3. 内核加载顺序翻转 —— 一行协议修正 **（v2.3 已实施）**

CHANGELOG 的 L2 实测结论（2026-08-22）：skill 工具返回的是会话启动快照、可能陈旧，磁盘文件才是权威源。但 protocol.md「内核加载协议」至今仍是 skill 工具优先——协议与自家测试结论矛盾。

改法：Read 直读磁盘为第一路径，skill 工具降为兜底。同步更新 lint 断言 3 中对应的防复制哨兵句（旧句式已写入 `convergedSentences`，翻转后必须一起换，否则断言失真）。

### 4. description 触发纪律（Round 2 竞品吸纳）**（v2.3 部分实施：14 薄壳已补「不适用」段 + lint 断言 6；description 纯触发式改写仍开放）**

superpowers 的技能写作结论：description 只写触发条件（"Use when…"句式）并补「When NOT to use」段；描述里写流程摘要会诱导 agent 抄近路跳过正文步骤。现状 14 个薄壳 description 含大量子形态/流程清单，需要改写为纯触发式，lint 新增对应断言（含触发语、不含流程摘要句式）。

## P1 结构性（v2.4 – v2.5）

### 4. 档位表领域下沉

现状：protocol.md 的质量档位默认值是纯 Web 指标（LCP/包体/FPS），非 Web 换算表只覆盖 4 个域且无 S/A/B 分档——mobile、desktop-cli、game、devops 拿不出档位数字，「数字即法律」在这些域退化为模糊词。领域数字长在内核里，也违反「领域知识在薄壳」的分层。

方案：内核只保留「档位 = 占位契约」（每域 MUST 自带 S/A/B/C 数值表）；现有 Web 表移入 fs-spec-frontend；其余各域补全（mobile：冷启动/崩溃率/ANR；desktop-cli：包体/内存/启动时长；game：帧率/加载/内存；devops：部署频率/MTTR/变更失败率）。lint 新增断言：每个子 skill 含档位表。

### 5. kernel-version 锚

子 skill frontmatter 增 `kernel-version` 字段；lint 断言全仓一致且与 CHANGELOG 最新条目对应；生成前置加载时核对，不匹配即在产物元信息区告警。防止「新薄壳配旧内核」的静默错配。

### 6. lint 结构补强

- 路由表覆盖断言：总纲路由表 ↔ `skills/` 子目录一一对应，新增 skill 忘更新路由表即红。
- 版本一致性断言：全部 frontmatter version 相同（v2.1→v2.2 手工 sed 14 个文件的教训）。

### 7. 跨域合并协议

现状：跨域需求只有「由总纲直接处理」一句；骨架让渡、各域增补铁律的适用性、档位冲突取谁，全未定义——而跨域是真实需求里最常见的形态。

方案：protocol.md 新增「跨域规格合成」节：主域 = 交付面最重者；骨架主域优先、次域增补铁律全部生效；档位冲突取严；第 3/6 章仅主域含 UI 时保留。配 ≥ 3 个黄金示例（如小程序商城 = mobile + backend）。

### 8. 竞品吸纳增量（Round 2，随就近版本实施）

> **v2.3 实施进度**：EARS 句式 + 双向追溯 ✅ / clarify 标记协议 ✅ / delta 规格演进协议 ✅（均见 CHANGELOG）；marketplace + plugin manifest 已加 [待验证：`claude plugin validate .`]；`npx skills add` 渠道随标准布局天然可用（README 已更新）。

- **EARS 句式 + 双向追溯**（Kiro）：`WHEN <条件> THE SYSTEM SHALL <可观测行为>` 作为验收条目句型并入内核铁律 5；任务编号尾注 `_Requirements: N.M_` 追溯列，与跨域合并协议同版实施。
- **规格演进协议**（OpenSpec delta/归档）：brownfield 与 retro 复用「delta 提案 → 归档合并回主规格」目录约定，delta 期 [待验证]、归档时转 [已验证]，与 kernel-version 锚同版。
- **[NEEDS CLARIFICATION] + clarify 协议**（spec-kit）：内联模糊标记可统计可清零；追问升级为「≤5 靶向问题、选项表格附 trade-off、答案回写、残余打 [ASSUMED]」，升级 protocol.md 追问节。
- **分发双渠道**（原 P2-8 前置为本项）：仓库根即 `npx skills add wufufu770/prompt-skill` 可装；`.claude-plugin/marketplace.json` 打包 14 薄壳为单 plugin（version 字段即发布纪律）；CI 追加 `skills-ref validate`；README 投 awesome-claude-skills / awesome-agent-skills。

## P2 机会性

8. **安装与分发**：`install.sh`（安装后打印已装版本并核对 CHANGELOG 首条）；Release 附件打包；实测 Claude Code / Cursor 兼容矩阵（SKILL.md 格式同源，理论可装；相对路径内核在两家的读取行为待实测 [待验证]）。
9. **报告机器可读**：sec 系列对接结构化报告 schema（Faction / WriteHat 类工具），报告可被机器消费。
10. **i18n**：内核与触发词双语版，扩大受众。

## 治理

- 本文件遵守铁律 7：未实测的方案与阈值一律标 [待验证]；完成一项在 CHANGELOG 记一行；延期或不做写明理由。
- 顺序建议：先 3（一行协议修正，可单独先行提交）→ 2（零依赖，只加模板）→ 1（v2.3 主体，工作量最大）→ 4-7（P1）。
