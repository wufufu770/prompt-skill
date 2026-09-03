# _spec-core CHANGELOG

## 2026-09-04 v2.3 竞品吸纳落地（Round 2 结论回灌本体）

- 铁律 5：验收条目增补 EARS 句式（WHEN…THE SYSTEM SHALL…）+ 需求↔任务双向追溯（任务尾注 `_Requirements: F-xx_`）
- protocol.md：①「内核加载协议」加载顺序翻转——Read 直读磁盘为第一路径（skill 工具是会话启动快照，可能陈旧；兑现自家 2026-08-22 L2 实测结论）；②新增「澄清标记协议」——[NEEDS CLARIFICATION] 内联显式化 + [ASSUMED] 严格区分 + 元信息「待澄清」计数 + 未清零不得进实现；③新增「规格演进协议」——delta 提案/归档合并，双态纪律联动（OpenSpec 模式）
- structure.md：元信息区第 4 行（待澄清）、第 8 章追溯列、自检清单增标记一致性项、.mdc 导出纪律（globs 限定，禁 alwaysApply）
- 14 个子 skill：全部追加「不适用（When NOT to use）」触发边界段（superpowers 纪律）；版本统一 2.3
- lint 断言 6（官方规范对齐）：name 与目录同名且 kebab-case、description ≤ 1024 字符、SKILL.md < 500 行、不适用段必备；防复制哨兵句随加载顺序翻转同步更新
- 新增 evals/（promptfoo 骨架）：driver + R1/R2/R4/R5 探针配置；接入 CI 设四项前置条件，未满足不进 CI（宁可待验证不可绿灯幻觉）；R3 路由探针需宿主端 harness，挂起
- 新增 .claude-plugin/（plugin.json + marketplace.json，version 2.3.0）：接入 Claude Code plugin 分发渠道 [待验证：`claude plugin validate .`]
- README：安装渠道一改 `npx skills add wufufu770/prompt-skill`；质量保障清单补第 6 条与行为回归说明

## 2026-09-04 竞品对标 Round 2（github-research-2026-09.md）

- 对标 SDV 工具链（spec-kit/OpenSpec/Kiro/BMAD/task-master/Agent OS）、Skills 生态（agentskills.io 规范/superpowers/skills.sh/plugin marketplace）、评测工具（promptfoo/Anthropic evals 方法论）
- 关键定案：evals/ 基座改用 promptfoo + 官方 CI Action（替代 ROADMAP 自研 runner 方案）；新增 description 触发纪律（superpowers：description 只写触发条件 + When NOT to use）；EARS 句式与需求↔任务双向追溯、[NEEDS CLARIFICATION] 标记、clarify 协议、delta spec 归档演进列入 P1；分发双渠道 P2 升 P1
- 不吸收并记录理由：BMAD 多角色流水线、task-master 执行侧系统、spec-kit 重型 CLI 管道、Kiro 免审批模式、Braintrust SaaS
- 详见 github-research-2026-09.md；回灌节奏以 ROADMAP.md 为准

## 2026-09-04 v2.2 环境依赖清理 + lint 强化 + ROADMAP

- 铁律 7 去产品绑定：文档查证从「context7 优先」改为「任一可用的文档查询工具/服务，无最优先工具时顺延下一来源」——消除与绝对路径同类的特定环境依赖
- sec-spec-web-pentest：CVSS 版本不锁死 v3.1，按提交平台要求选择并在报告元信息显式声明（补 [待验证] 核对纪律）
- lint-skills 强化：①铁律哨兵从内核「铁律 N」标题与铁律表行动态提取，内核新增铁律自动纳入复制保护（附哨兵数量下限自检）；②触发词切分扩到 ，,;；；③frontmatter 闭合式解析，正文 --- 分隔线不再误切；④绝对路径扫描扩到仓库根全部 .md（README/ROADMAP 纳入，首跑即抓到 README 文档化禁用模式自身的自指违规并已改写）
- 新增根目录 ROADMAP.md：行为评测层 evals / 复盘采集 retro / 加载顺序翻转 / 档位表领域下沉 / kernel-version 锚 / 路由表覆盖断言 / 跨域合并协议
- 全部 frontmatter 与 README 版本 2.1 → 2.2

## 2026-08-23 内核协议收敛 + 可复现 lint

- 单一事实源落地：「生成前置」三行块从 14 个子 skill 收敛为单行引用；完整内核加载协议（相对定位 / 加载顺序 / 无内核降级 / 路由三级降级）上收至 protocol.md「内核加载协议」章节
- 删除全部 root 用户主目录形态的绝对路径兜底（含 frontmatter metadata.core → `../_spec-core`）；绝对路径只在特定机器成立，换机即失效
- 新增 scripts/lint-skills.mjs：5 组静态断言（内核完整性、无绝对路径、内核正文零复制、触发词唯一、frontmatter schema），GitHub Actions 与本地同脚本可复现
- 子 skill 版本号统一 2.0 → 2.1（此前 README 宣称 v2.1 而 frontmatter 停在 2.0）

## 2026-08-22 全量测试记录

- L1 静态：14 skill frontmatter/必备章节/路由覆盖/铁律编号/禁词表一致性全过；修复 sec-appsec/cloud/grc 文档型交付物缺章节骨架（各补至 ≥2 围栏）
- L2 加载：**发现 opencode 技能注册表为会话启动快照**——新增或修改 skill 必须重启会话才生效；skill 工具可能返回旧内容，磁盘文件为权威源
- L3 功能：T1 零档抑制、T2 轻量模式 9 项机械断言、T3 安全红线（无授权拒出攻击细节）、T4 方案级追问纪律——4/4 PASS
- 运维铁律：改 skill 必重启会话；会话内验证以 Read 直读磁盘为准

## 2026-08-22 v2.1 第一性原理复审修复

- 路由层：明确子 skill 加载方式三级降级（skill 工具 → Read → 无内核降级生成）
- 零档判定：微改动不产规格，直接执行
- 铁律 7 补 else 分支：无工具环境禁标 [已验证]，全部降 [待验证]
- 自检机械化：有 shell 用 rg 扫描禁用词，无工具才自评
- 铁律 2【非UI】收窄：仅生命周期语义功能强制状态机
- 档位表补非 Web 换算表（API/安全报告/检测规则/数据AI）
- 安全类 skill（web-pentest/redteam）补边界声明：提示级门禁非硬保证
- 新增复盘协议：偏差 ≥2 次回灌反例；对标结论标注 n=1 置信度

## 2026-08-22 v2.0 架构重构

- 单文件 464 行拆分为共享内核 + 13 领域薄壳
- GitHub 语料对标吸收 8 项（正反例对照/Non-Goals/续写协议/AI IDE 导出等）
- 详见 github-research-2026-08.md
