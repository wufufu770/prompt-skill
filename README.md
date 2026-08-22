# prompt-skill

IT 项目实现规格生成 skill 体系（opencode Agent Skills）。把一句模糊需求变成**可开工、可验收**的工程规格：像素级、帧级、可验证。

> v2.1 · 14 个领域 skill + 共享内核 · 全量测试通过（静态完整性 / 功能仿真 4/4 PASS）

## 架构

```
skills/
├── it-project-spec-generator/   总纲路由器：识别需求 → 加载对应子 skill
├── _spec-core/                  共享内核（单一事实源，所有子 skill 引用）
│   ├── core-laws.md             七铁律 + 正反例执行法
│   ├── protocol.md              追问分级 / 质量档位 / brownfield / 复盘协议
│   ├── structure.md             输出锚点 / 10章与轻量3章 / 自检清单 / 黄金示例
│   ├── CHANGELOG.md             版本演进记录
│   └── github-research-2026-08.md  GitHub 语料对标报告（19万+ stars 语料）
├── fs-spec-*                    全栈 7 向
│   ├── frontend                 Web 前端：SPA/SSR/组件库/动画/PWA/扩展
│   ├── backend                  后端：REST/GraphQL/gRPC/MQ/认证/支付
│   ├── data-ai                  数据管道/流处理/ML 服务/LLM 应用/RAG
│   ├── mobile                   iOS/Android/RN/Flutter/小程序
│   ├── desktop-cli              Electron/Tauri/WPF/TUI/CLI 工具
│   ├── game                     2D/3D/Web 游戏/VR-AR/物理/音频
│   └── devops                   CI/CD/IaC/K8s/可观测性
└── sec-spec-*                   网络安全 6 向（攻/防/管全覆盖）
    ├── web-pentest              渗透方案/SRC 报告/CNVD 提交（授权红线内置）
    ├── redteam                  内网/AD 攻防/ROE/ATT&CK 映射（ROE 强制）
    ├── detection                检测工程 Sigma/YARA/SIEM/应急响应 PICERL/取证
    ├── appsec                   SDL/威胁建模/代码审计/SAST-DAST-SCA/SBOM
    ├── cloud                    IAM 最小权限/K8s 安全/CIS 基线/零信任
    └── grc                      等保2.0/ISO27001/GDPR/密码学参数/风险登记册
```

## 安装

```bash
# 复制全部 skill 到 opencode 全局技能目录
cp -r skills/* ~/.config/opencode/skills/

# 重启 opencode 会话（技能注册表在会话启动时快照）
```

只装部分领域也可以——子 skill 相互独立，但 `_spec-core` 必须一起带上（七铁律的单一事实源）。

## 设计原则

1. **提示词 = 分布约束器**：规格类 skill 的失效只有五个根因（模糊词/无锚点/无反例/幻觉值/长文遗忘），每个根因都有机械化对策。
2. **共享内核 + 领域薄壳**：铁律与流程只在 `_spec-core` 维护一份，13 个子 skill 只含领域知识。
3. **数字即法律**：版本号 `[已验证]/[待验证]` 双态纪律，禁凭记忆填精确值；验收必须可观测、可自动断言。
4. **安全类强制红线**：无授权不出攻击性细节；ROE/授权范围声明为第一章节。

## 使用

对 opencode 直接说：

- "做一个 React 仪表板" → 自动路由 `fs-spec-frontend`
- "写一个微服务 API 的规范" → 路由 `fs-spec-backend`
- "出个 EduSRC 测试计划和报告模板" → 路由 `sec-spec-web-pentest`
- "我需要一份详细实现规格" → 总纲追问收敛后处理

## License

MIT
