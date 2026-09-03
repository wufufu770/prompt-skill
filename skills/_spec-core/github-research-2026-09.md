# GitHub 竞品对标报告 Round 2（2026-09）

> 与 [github-research-2026-08.md](github-research-2026-08.md) 同谱系：Round 1 对标的是提示词语料（cursorrules/LangGPT/泄露系统提示词）；本轮对标 2026 年爆发的**规格驱动开发（SDV）工具链、Agent Skills 生态与 LLM 评测工具**。star 数于 2026-09-04 经抓取核实（n=1），结论属「已吸收假设」，有效性以复盘数据为准。

## 一、格局判断

SDV 已从方法论变成品类：spec-kit（133k stars，v1.0）、OpenSpec（67k）、BMAD（53k）、task-master（28k）、Agent OS（5.4k）+ AWS Kiro（IDE 级）。共识正在形成——**结构化模板 + 控制词（MUST/SHOULD）+ 编号追溯 + 门禁清单 + 澄清协议**，与本项目 2026-08 独立推导出的铁律体系高度同构（互相印证）。差异在：SDV 工具是「仓库改造 CLI 管道」，本项目是「单入口 skill + 共享内核」，形态不同，机制可互相搬运。Skills 生态侧，格式已被 agentskills.io 规范化（anthropics/skills 转示例集），分发出现 skills.sh 与 plugin marketplace 双渠道。评测工具侧，promptfoo（24.8k）的配置即代码 + CI Action 恰好是 ROADMAP P0 evals/ 的现成基座——**不必自研 run.mjs**。

## 二、吸收项（已确认回灌方案）

| # | 来源 | 吸收内容 | 回灌位置 |
|---|------|---------|---------|
| A | promptfoo | evals/ 基座：`promptfooconfig.yaml`（providers/tests/assert）+ `llm-rubric` judge（可指定低价档 judge 模型）+ 官方 `promptfoo-action@v1`（`fail-on-threshold: 80` + `repeat`/`repeat-min-pass` 做通过率基线与抖动兜底） | ROADMAP P0-1：删自研 run.mjs 方案，改 promptfoo；探针仍按 R1–R5 定义，写成 yaml tests |
| B | Anthropic《Demystifying evals》 | 评测方法论：探针从真实失败案例反推（20–50 条是好起点）；每维度用隔离 judge 单独评；judge rubric 内置「证据不足回 Unknown」退路；**评产出不评路径**；正负探针配对（单边评测导致单边优化） | ROADMAP P0-1 判分原则节 + evals/cases 正负例配对纪律 |
| C | obra/superpowers | 技能版 TDD：「NO SKILL WITHOUT A FAILING TEST FIRST」——先无技能跑压测记失败基线（RED），再写最小技能消除失败（GREEN）；description 只写触发条件（"Use when…"开头 + "When NOT to use" 段），写流程摘要会诱导 agent 抄近路跳步 | ROADMAP P0 新增：每个领域薄壳配 2–3 条失败基线探针；lint 候选断言：description 含触发语、不含流程摘要 |
| D | spec-kit | ① `[NEEDS CLARIFICATION: …]` 内联标记：模糊处显式化、可统计、可清零；② clarify 协议：≤5 个高靶向问题、一次一问、选项 A/B/C/D 表格附 trade-off、答案回写正文、残余歧义打 `[ASSUMED]` | protocol.md 追问节升级：追问预算表 + clarify 句式合并；structure.md 元信息区加「待澄清 N 项」计数 |
| E | AWS Kiro | ① EARS 句式 `WHEN <条件/事件> THE SYSTEM SHALL <可观测行为>` 作为验收条目强制句型（补「验收可观测」的句法空缺）；② 需求↔任务双向编号追溯（任务 x.y 尾注 `_Requirements: N.M_`） | core-laws 铁律 5 增补句型模板；structure.md 第 8 章验收清单加追溯列 |
| F | OpenSpec | delta spec + 归档演进：变更提案四件套（proposal/specs/design/tasks）→ 归档合并回主规格。与 `[已验证]/[待验证]` 双态天然互补：delta 期全部「待验证」，归档合并时转「已验证」 | protocol.md Brownfield 节扩展为「规格演进协议」；retro/ 回灌复用同一目录约定 |
| G | agentskills.io 官方规范 | SKILL.md < 500 行、引用一跳直达（references/ 模式 = 本项目 _spec-core 结构的官方背书）、name kebab-case 且与目录同名、跨工具仅六字段有效、`skills-ref validate` 校验器 | lint 断言 5 对齐官方字段约束；CI 追加 `skills-ref validate`（存在则跑）；README 安装节补 `~/.agents/skills/` 标准路径 |
| H | skills.sh + plugin marketplace | 双渠道分发：仓库根即 `npx skills add wufufu770/prompt-skill` 可装（标准布局零改造）；`.claude-plugin/marketplace.json` 打包 14 薄壳为单 plugin，version 字段即发布纪律；README 投 awesome-claude-skills / awesome-agent-skills | ROADMAP P2-8 升级为 P1（零成本、直接扩分发）；与 kernel-version 锚联动 |

## 三、评估后不吸收项（附理由）

| 来源 | 特性 | 不吸收理由 |
|------|------|-----------|
| BMAD-METHOD | 多角色 Agent 流水线（Analyst→PM→Architect→SM→QA） | 上下文膨胀、维护成本高；与「单 skill + 薄壳」哲学冲突。只保留其「每条 AC 必须可测」检查习惯（已有铁律覆盖） |
| task-master | PRD→任务 DAG 执行管理、tag 分支上下文 | 执行侧系统，产出物非规格，越界。仅借「复杂度评分超阈值强制拆分」思想记入 P2 候选 |
| spec-kit | 重型多命令 CLI 管道（specify/plan/tasks/implement…） | skill 体系应单入口多阶段（本项目生成前置已实现等价物） |
| Kiro | Quick Spec 免审批模式、IDE 绑定 | 与门禁理念相悖；绑定宿主违反环境中立原则 |
| OpenSpec | 「no rigid phase gates」哲学 | 门禁是本项目身份；只取其 delta/归档**格式**（F 项），不取其哲学 |
| Braintrust | 商业评测 SaaS | 平台锁定；自托管配置即代码的 promptfoo 更符合开源 CI 场景 |

## 四、对 ROADMAP 的直接影响

1. P0-1 技术栈定案：promptfoo 替代自研 runner，两周落地方案成立（探针 yaml 化后 R1–R5 全部可表达：`contains-all` 做结构断言、`llm-rubric` 做语义断言、`fail-on-threshold` 做基线）。
2. P0 新增一条：description 触发纪律（C 项）——改 14 个薄壳的 description 为纯触发式 + 增 lint 断言。
3. P1 新增：EARS 句式与双向追溯（E 项）并入「跨域合并协议」同一版本实施；规格演进协议（F 项）与 kernel-version 锚同版。
4. P2→P1：分发双渠道（H 项）前置。

## 五、遗留观察

- SDV 共识句式（WHEN/THEN、EARS、MUST）与本项目铁律的等价性可用 evals 做交叉验证：同一需求分别按两套句式生成规格，judge 盲评——若等价，铁律体系获得外部效度证据 [待验证]。
- 2026 arXiv 研究（2601.20404）：常驻指令文件在某些场景反而降低成功率——佐证本项目「内核按需加载、薄壳最小化」方向，但样本域有限 [待验证]。
- Cursor `.mdc` frontmatter 真值表（alwaysApply/globs/description）可作为 structure.md「导出 AI IDE 规则文件」可选项的落地规格：MUST 约束导出为 globs 限定规则而非 alwaysApply，控制常驻上下文成本。
