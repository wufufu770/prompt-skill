# 溯源口径政策（provenance-policy）

> corpus-distill v2.1 · references/②号件
> 作用：把公共的溯源口径从每条条目里提到包级，条目只留差异信息。
> 收益：v1 每条携带 150-250 字符的口径长句，全库占 153 KB 且约 90% 重复；
> v2 改为 source_ref.provenance_key 索引本文，条目内只留 ≤160 字符摘要。

---

## 口径条目

### A-1 · 对话/指令侧形态范式

- **prompt 来源**：在盘实体原文摘录（系统抽样，未改写）。可通过
  source_ref.entry_sample_id + source_ref.sha256_16 回溯抽样池。
- **response 来源**：**模型生成的示范性要点框架**，非语料原文。
- **使用限制**：response 是**形态骨架**，用于对齐回复框架（结论先行 / 三段式 / 清单自检），
  **不得**当作成品答案照抄交付。同一骨架的多条实例共享 skeleton_id。
- **诚实边界**：任何情况下不得声称回复内容摘自语料正文。

### C-2 · 工程/账目侧领域知识

- **来源**：C 路知识核切片（闭账简报 / OPS 备忘 / collector 脚本 / 账册 meta / 路线 README / HF 公开口径）。
- **闭池口径**：原始 streaming **即删零原文落盘**，因此**不存原文哈希**，
  source_ref.sha256_16 与 entry_sample_id 恒为 null。
- **response 性质**：一次性真答案（369 条中 366 条骨架唯一），可直接复用其中的参数、算法与口径。
- **诚实边界**：可声称「来自 C 路在盘实体」，不可声称「摘自语料正文」。

---

## 迁移映射（v1 → v2）

| v1 字段 | v2 位置 | 处理 |
|---|---|---|
| A 路 provenance_note（长句） | source_ref.provenance_key=A-1 + 短摘要 | 公共口径抽到本文 |
| A 路 source 对象 | source_ref（dataset/wave/entry_sample_id/sha256_16） | 原样保留 |
| C 路 source_note（长句） | source_ref.provenance_key=C-2 + 短摘要 | 公共口径抽到本文 |
| A 路 quality_tier | quality_tier | 原样 |
| C 路 difficulty | difficulty | 原样 |
| A 路 quality_score | score | 原样 |
| C 路（无） | quality_tier / score = null | 不臆造 |
| A 路 lang | lang | 原样 |
| C 路（无 lang） | lang = null | 闭池未记录，不臆造 |

> 注：C-1 编号已废弃（v2.1 草稿期曾使用），现行有效 key 为 **A-1 / C-2**。
