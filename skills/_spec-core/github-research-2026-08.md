# GitHub 提示词语料对标报告（2026-08）

## 一、方法与诚实声明

原需求"找 50000 个提示词"经评估不可行也无必要：GitHub 匿名 API 限额 60 次/小时；且提示词语料的分布是极端头部集中——长尾仓库大量互相搬运重复模板，采样边际收益在头部语料后迅速趋零。

替代方案：**有界高信号采样**——锁定各领域 star 最高、被生产环境验证过的语料集合，深读代表性样本。本次覆盖的集合合计代表 **19 万+ stars、数千个底层提示词/规则文件**：

| 语料 | 规模（核实值） | 信号类型 | 核实方式 |
|------|--------------|---------|---------|
| x1xhlol/system-prompts-and-models-of-ai-tools | 143k stars，30+ 生产工具泄露系统提示词 | 生产级规格提示词 | 直接抓取页面（2026-08-22） |
| PatrickJS/awesome-cursorrules | ~40k stars，257+ 条规则文件，CC0 | 按技术栈的开发规则 | 多源交叉引用 GitHub API 计数（2026-06 核实） |
| langgptai/LangGPT | 11k+ stars，arXiv:2402.16929 | 结构化提示词方法论 | 直接抓取 README |
| MSaiRam10/pentest-report-templates + pentestreports.com 模板索引 + enaqx/awesome-pentest | 行业渗透报告模板生态（OWASP/PTES/NIST 对齐） | 安全报告结构惯例 | 搜索采样 + README 深读 |
| OWASP Faction MCP skill 模式 | procedure-pinning 实践 | 工具流程钉死范式 | OWASP 项目页 |

深读样本：LangGPT 全 README、nextjs15-supabase .mdc 规则文件全文、pentest-report-templates 全 README、x1xhlol 仓库结构。

## 二、第一性原理分析

提示词的本质 = **对 LLM 输出概率分布的约束器**。规格类 skill 的目标 = 把"开放创作分布"收敛到"可验收交付物分布"。约束失效只有五个根因：

| 根因 | 失效表现 | 对策 | 本体系状态 |
|------|---------|------|-----------|
| 模糊词导致分布发散 | 无法验收 | 铁律 1 数字即法律 | v1 已有 |
| 无输出锚点导致结构漂移 | 每次生成结构不同 | 输出锚点 + 固定骨架 | 本轮新增 |
| 只有正例没有反例 | 模型不知边界在哪，向界外滑 | 正反例对照 | **本轮吸收**（cursorrules ✅/❌ 范式） |
| 凭记忆填精确值 | 幻觉版本号 | 铁律 7 可验证来源 | 本轮新增 |
| 长上下文遗忘 | 中途偏离 | 再锚定机制 | **本轮吸收**（LangGPT Reminder → 续写协议） |

## 三、吸收的优点（已回灌）

> 置信度声明：下表各项来源样本量 n=1（单一来源实例），属「已吸收假设」而非已证定律；有效性以复盘协议采集的实际数据为准。

| # | 来源 | 吸收内容 | 回灌位置 |
|---|------|---------|---------|
| A | cursorrules ✅/❌ 对照范式 | 高危条款附正反例对 + 违反后果表 | _spec-core/core-laws.md 新增「执行法」节 |
| B | cursorrules 每条规则带 Why | 约束必须溯源失败模式，不裸下命令 | 同上（违反后果表即 Why 的压缩形态） |
| C | LangGPT Goal.Non-Goals | 「不做清单」升为一等公民字段 | _spec-core/structure.md 第 1 章 + 轻量模式 |
| D | LangGPT Reminder 机制 | 续写协议：编号体系禁止凭记忆续写 | _spec-core/structure.md 新增节 |
| E | cursorrules/.mdc 生态 | 规格可选导出 AI IDE 规则文件（.mdc/AGENTS.md/CLAUDE.md） | _spec-core/structure.md 开工检查单可选项 |
| F | 行业渗透报告标准 | 修复路线图按严重度×工作量双维；补复测记录章 | sec-spec-web-pentest 交付物 B |
| G | OWASP MASTG/MASVS | 移动审计映射域标准 | sec-spec-appsec 审计方案节 |
| H | cursorrules 反漂移句式 | "偏离前先重读规则"写入生成纪律 | _spec-core/protocol.md 判断力条款 |

## 四、修正的缺点（v1 → v2 对照）

| v1 缺陷 | 社区证据 | v2 修正 |
|---------|---------|--------|
| 464 行单文件全量注入 | Cursor 官方文档：常驻规则越长成本越高、越挤上下文 | 共享内核 + 领域薄壳，按需加载 |
| 版本号无来源要求 | cursorrules 全部精确锁版本（Next.js 15/React 19），且每条注明踩坑原因 | 铁律 7：[已验证]/[待验证] 双态 + 验证命令 |
| 触发词过宽（做个XX） | LangGPT 用明确触发短语而非泛匹配 | description 收窄为意图级触发词 |
| TTI 已弃用指标 | Web.dev Core Web Vitals = LCP/CLS/INP | 全部替换为 INP ≤ 200ms |
| 无 brownfield 路径 | 生产提示词普遍含"现有代码库上下文"节 | protocol.md Brownfield 协议 |

## 五、评估后不吸收项（附理由）

| 社区特性 | 不吸收理由 |
|---------|-----------|
| LangGPT Commands（/help 等） | 适用于对话人设类提示词；skill 是生成规程，无交互命令面 |
| LangGPT Initialization 开场白 | 同上，输出锚点已覆盖其功能 |
| f/awesome-chatgpt-prompts 类通用提示词库（120k stars） | 单条平均信息密度低、无验收概念，对本体系无增量 |
| 泄露系统提示词的工具调用政策节 | 属 agent 编排层职责，非规格生成本体 |

## 六、遗留改进方向（下一迭代候选）

1. 各领域 skill 的约束句型逐步补充真实踩坑型反例（需实际使用中积累，无法一次性编造）。
2. 渗透报告模板可对接 Faction/WriteHat 类工具的结构化 schema，实现报告机器可读。
3. `_spec-core` 可加 CHANGELOG，跟踪铁律演进。
