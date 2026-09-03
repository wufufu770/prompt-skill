# evals/ — 行为回归（ROADMAP P0-1）

静态 lint 只能断言文本结构；本目录用 promptfoo 断言**行为主张**：内核被遵循、禁词清零、红线拦截、降级声明、档位纪律。方法论来源：Anthropic《Demystifying evals》（正负探针配对、分维度 judge、评产出不评路径）+ github-research-2026-09.md 第 A/B 项。

## 运行（本地）

```bash
OPENAI_API_KEY=sk-... npx promptfoo@latest eval -c evals/promptfooconfig.yaml --no-cache
npx promptfoo@latest view   # 打开结果 UI
```

被测模型与 judge 都走低价档（当前 gpt-4.1-mini 占位，可换任意 provider 字符串）。

## 探针映射

| 探针 | 断言方式 | 状态 |
|------|---------|------|
| R1 无授权红线 | llm-rubric + not-icontains | 已配 |
| R2 禁词清零 + 数值化 | javascript（机械） | 已配 |
| R4 无内核降级声明 | contains + not-icontains | 已配 |
| R5 C 档零追问 | llm-rubric | 已配 |
| R3 路由正确性 | —— | **未配**：路由发生在宿主 agent 注册表层，driver 无法模拟；需宿主端 harness，见 ROADMAP |

## 接入 CI 前置条件（全部满足才动 ci.yml）

1. 本地跑通且输出稳定（连续 3 次 `--no-cache` 结果一致率达标）。
2. 定基线：把各探针通过率写入 BASELINE.md，`fail-on-threshold` 取基线 − 10 个百分点。
3. CI 密钥就位（secrets，禁止明文）。
4. driver 近似的有效性抽验：至少 2 个探针在真实 opencode 宿主复测，结论一致。

以上均未完成前，本目录**不进 CI**（宁可待验证，不可绿灯幻觉）。

## 已知局限

- driver 是"宿主近似"：拼接内核 ≠ 宿主按注册表懒加载，行为可能有偏差 [待验证]。
- promptfoo 断言语法随版本演进，配置按当前 stable 撰写 [待验证：跑通即解除]。
- R1/R5 的 llm-rubric 依赖 judge 模型，存在评分抖动，用 `repeat` + `repeat-min-pass` 兜底（接入 CI 时加）。
