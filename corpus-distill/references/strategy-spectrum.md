# 采集策略谱系 V1 → V5-v2（浓缩提炼版）

> 提炼自 `shared/prompt-skill-语料更新/00-采集策略V1.md` ~ `00-采集策略V5-亿级-v2.md`（原文为口径基准，冲突时以原文为准）。选版原则：**按用户目标量级与口径选最新适用版；每版仅列增量，前版条款默认沿用；口径冻结后冲突回写 V(x).1 修订案，不得中途偷换。**

---

## V1 · 窗口基线版（万级采样）

**适用**：有限时间窗口 W 内采集 1 万+ 提示词/规则样本。

- **格式族 F1–F6**：F1 SKILL.md（1 文件=1 样本）/ F2 IDE 规则文件（.mdc/.cursorrules）/ F3 仓库常驻指令（AGENTS.md/CLAUDE.md，各有各计）/ F4 系统提示词文档 / F5 提示词库条目（README 含 N 条=1+sub_count）/ F6 社区帖（≥10 行或 ≥300 字符规则块才计 1）。
- **计数单元** `(origin_id, file_path)`；展示层转载不重计。
- **去重 D1–D4**：D1 sha256(规范化内容：剥 frontmatter/压空白/lower)；D2 同源 (origin_id,path) 唯一；D3 行集合 Jaccard>0.85 聚簇；D4 全局登记簿 hashes.jsonl 各路前缀写入。
- **内容门 G1**：≥300 字节或 ≥10 非空行；`{{var}}` 占比>30% 纯模板 quarantine。**G2**：lang 字段必填。
- **新鲜度五级核验**：① GitHub API created_at/pushed_at（exact）→ ② commits.atom（**零配额**，支持 ?path= 文件级）→ ③ HTML 搜索过滤（approx）→ ④ 页面显式标签（approx）→ ⑤ web_search recency（approx）。每样本必填 fresh_date/fresh_method/fresh_evidence_url/fresh_confidence 四件套。
- **配额纪律**：atom/tarball/raw 直取零配额；code search 无鉴权降级链（HTML→grep.app→Sourcegraph→清单预消化）；缓存 sha1(url) 命名 24h 禁重抓。
- **路由归属**：样本归格式族所在路由（A=F1，B=F2/F3，C=F4/F5/F6），移交记 `handoff→X`，不得跨族计数。

## V2 · 领域定向版（13 域）

**适用**：每域定向采集。**先做诚实预判（存量机检→底数→缺口声明），再开波。**

- 13 域 = fs-spec×7（backend/data-ai/desktop-cli/devops/frontend/game/mobile）+ sec-spec×6（appsec/cloud/detection/grc/redteam/web-pentest）。
- 存量判别三通道独立（CH1 路径特征 / CH2 关键词元数据 / CH3 内容前 12KB 扫描），词表三档权重，置信分层 H/M/L。
- **单源占比门**：单信源占比 >40% 标「堆积风险」，蒸馏降权（案例：data-ai 名义 8506 中 86% 来自单仓）。
- **fit 门**（关键词相关的下一道闸）：① ≥2 个域特征词命中（通用工程词不作数）+ ② 体裁佐证（确为该域规格/规则，非通用 persona）。
- 硬纪律：**逐域判定不可达时严禁凑数**，给三选口径（窗口放宽/条目级/如实交付）交用户拍板。

## V3 · 放开口径版（质量优先）

**适用**：用户放开硬指标，改为「最大高质量覆盖 + 缺口如实声明」。

- **新鲜度硬门撤销 → 四档排序**：T0=窗口后 > T1=本年内 > T2=前两年 > T3=更早；先判 T0 再判 T1；fresh 四件套照记不撤（证据留痕纪律不废止）。
- **quality_grade 四档**：S 官方/生产级 / A 策展 / B 活跃仓 / C bulk。
- **蒸馏信号门 = 质量 × 新鲜度双因子矩阵**（S×T0 最高；C×T3 不进蒸馏）。
- **载体扩展五类新源型**：harness/框架配置内嵌提示词、产品文档内嵌 system prompt、eval 基准集、工作流模板、论文附录内嵌提示词。
- **论文理念通道**：顶会/高引/权威实验室三项居其一即入池；独立账目（论文→理念→映射 skill 文件），**不进样本计数严禁混算**。

## V4 · 条目级百万级版（1M+）

**适用**：用户要百万级样本。在 V3 之上**叠加**条目级层，不替换。

- **双层样本模型**：文件级（V1–V3 原口径）+ 条目级（数据集/库/套件内 1 条 prompt=1 样本）；两账并存**严禁混算互转**；报告必须分层表述。
- **条目级 schema 追加**：dataset_id / entry_index / provenance（官方页+revision+过滤口径）；条目 sha256 逐条去重，独立条目账。
- **数据集级质量门**（整集定档）：S 学术基准（LMSYS-Chat-1M、WildChat-1M、arena prompts）/ A 人工标注（OpenAssistant、Capybara、Tulu）/ B 大规模真实（UltraChat、OpenHermes、Infinity-Instruct）/ C 合成爬取（evol 系、生成器产物）。
- **正确性过滤**：有元数据者必过滤（WildChat language/toxicity 等，口径逐集写死进 README）；无元数据者 provenance 如实注明「未过滤」，严禁装已清洗。
- **诚实预判模板**：文件级天花板 <10 万不变；1M+ 仅由条目级兑付；名义数不作达标表述。

## V5 / V5-v2 · 亿级/三亿级信源矩阵版

**适用**：亿级以上、多源/来源广/领域广。V5 建 10 源矩阵，V5-v2 扩到 **34 源位（主 25 + 备 9）+ 十域覆盖**。

- **粒度三轴**：L1 条目 / L2 文件 / L3 网页文档；L3 内拆 **L3-D 文档 / L3-P 段落**（arXiv 专用，len≥80 段落化、摘要独立成段、参考文献剔除），**分账严禁混计**。
- **信源矩阵四维评估**：体量/可达性/许可/血缘风险。代表源：A 路 FLAN-v2（唯一 prompt 口径）/ Magpie / CulturaX 多语轴（**zh 子集不采防撞**）；B 路 SkyPile 30–40% / MNBVC 分域 1% 起步；C 路 FineWeb-Edu 18–22% / ghcc / arXiv 段落级 / OpenWebMath / 专利 / 判例。
- **抽样三元组声明**（先声明后开采）：源 URL/分片路径 + 分层键值 + 随机种子 → provenance；严禁无声明抽样、严禁开头截取式抽样；配比上调自下一分片生效，已落盘件照旧入账，**严禁回滚重采**。
- **十域覆盖审计表**：网页/代码/对话/指令/科学/专利/法律/数学/多语/中文，单归属原则（每件按主内容域计一次），跨域件记次级域标签。
- **记账纪律**：哈希账按源拆分（route-X-hashes-src-*.tsv.gz）；gz 预算分级（A ≤1.2G / B ≤3G / C ≤5G）+ 磁盘守门线；streaming 即删；分批 checkpoint 断点续；每 20–30M raw 阶段简报。
- **血缘闸门**（严禁双计）：

| 血缘对 | 处置 |
|---|---|
| FLAN ↔ OpenOrca/SlimOrca/dolphin | 唯一 prompt 口径 + 跨波哈希闸门，重叠只计数不强拦 |
| CulturaX ⊃ mC4/mC2 | CulturaX 为主，mC4 仅未覆盖语种备源；sha256+URL 双键 |
| big_patent ≈ Google Patents 大池 | **二选一单源入账** |
| Pile-of-Law ⊃ Caselaw-Access | doc_id+sha256 双键，只认一处 |
| RedPajama/The-Pile/scientific_papers（arXiv） | 单源入账（RedPajama 轴主用） |
| MNBVC wiki/新闻 ↔ SkyPile/CLUE | sha256 兜底 + 域标注如实 |

## 全谱系通用硬纪律

1. **严禁凑数**：可审计（fresh_evidence_url + sha256 双留痕）是底线；
2. **名义数 ≠ 达标数**：一切达标以去重账目实测为准；
3. **分账分轴**：文件级/条目级、L3-D/L3-P、13 域+通用池，严禁混算；
4. **诚实声明**：每波/每路 README 必含缺口声明；单信源达成率 <50% 或阻断 >2h 换源并声明；
5. **许可纪律**：逐源核查（ODC-BY/CC-BY/研究用途/公共领域照记），许可存疑宁可不用；
6. **指派权分离**：策略文档只拆任务包不指派人员，指派与终裁归管理员/用户。
