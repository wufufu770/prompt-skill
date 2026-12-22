# 四闸审计 SOP（zipbook 账册中枢）

> 提炼自总簿册「流程清单.md」与 zipbook v2 实装。四闸 = 每个投站 zip 进入账册前的四道机器判据，全部实跑落账，禁止口头宣布。

---

## 1. 四道闸（零差异才放行）

| 闸 | 判据 | 实现要点 |
|---|---|---|
| ① zip 完整性 | `zipfile` 可开、CRC 全过、含 manifest.txt | 坏件直接挂起整改 |
| ② manifest 行数 = zip 实数行 | 单遍扫描包内每文件：sha256(解压字节) + 行数 | manifest 兼容标准式/富格式/w13 紧凑式（key=value 同行多 token）；行数声明键自适应：rows/account_rows/total_account_rows/unique_entries/kept 等 |
| ③ 哈希账 sha 交叉核对 | 账件 sha256 与声明一致、账行数与声明一致 | 账件本体须可达（共享区或随包）；文件名签名容差（去 worker 标签 -wa/-wb 与包段号 -pNN） |
| ④ manifest 行数 = 账行合计 | 三方对账闭环 | L1 包参照 B 路波次账册 `00-wave11-ledger.json`；标准式参照哈希账文件本体逐件核对 |

任一不符 → `reconcile` 结果标 `diff`，挂起整改不入交付；全过 → 状态机推进。

## 2. 状态机与生命周期

```
inbox --receive--> registered --reconcile(ok)--> reconciled
      --forward--> forwarded --confirm--> confirmed --clear--> src-cleared
                        │                    │
              (在站待用户确认)          purge 本地副本 + 删源令下发
闸拒 exit3 ──→ inbox-dup/ 隔离待裁决
```

- 账册 TSV 20 列（v2.1 实测校正，原文写 21 列有误）：zip_id / registered_at / route / source / part / zip_name / zip_path / zip_bytes / zip_sha256 / manifest_rows / actual_rows / ledger_rows / sample_decl / reconcile / reconcile_notes / delivery / delivered_at / src_notice_at / src_cleared_at / zip_local；
- zip_id 顺序编号 Z-0001 起；delivery 态含 inbox/registered/reconciled/forwarded/confirmed/src-cleared/superseded。

## 3. 核心口径（四条先例）

1. **全账唯一性闸**：路由 + 源 + partNN 三元唯一。重号拒收 exit 3 → `inbox-dup/` 隔离待裁决。`gate` 命令全账实跑，必须 CLEAN 零重号。
2. **0 行空包**：「如实声明入账计 0 行」——如实披露的空包正常入账不影响累计，不阻塞流水线（与路侧「零产出不打包不入账」口径并行）。
3. **supersede 通道**：同号实料件自动取代旧残损件（记录 superseded，不入累计；全案先例 Z-0002 flan#p01）。
4. **删源三件套永留**：哈希账 / 台账 / manifest 不随源件删除，删源只删源件本体，保证全链可追溯。

## 3.1 v2.1 脚本行为变更（CI 化）

- **B3 自建目录**：`zipbook.py` 启动即 `makedirs` inbox / delivered / 账册目录，独立部署不再 FileNotFoundError。
- **B4 退出码**：`reconcile` 判 diff 时 **exit 3**（与 DUP-GATE 同级），CI 不必再 grep 输出文本。
  设 `CORPUS_DISTILL_EXIT_ZERO=1` 可恢复 v1 的 exit 0 行为。
- **B1 波次**：`batch-recv-reconcile.sh` 默认波次由硬编码 `w11` 改为全波次；
  一个包都没匹配到时输出 `[WARN]` 并 **exit 2**，不再静默空跑。
- **B2 账册路径**：两个守护脚本统一从 `CORPUS_DISTILL_LEDGER` 取账册路径，不再硬编码相对路径。

## 4. 命令手册（scripts/zipbook.py）

| 命令 | 参数 | 动作 |
|---|---|---|
| `receive` | --zip | ①闸完整性 + 登记编号入账 |
| `reconcile` | --zip-id / --zip-name | ②③④闸实审，结果写账 |
| `forward` | --zip-id / --zip-name | 四闸零差异 → delivered/，随收货提请发用户 |
| `confirm` / `confirm-batch` | --zip-id / --route + --prefix | 用户确认后逐件落账（累计 raw +N），可按路+前缀批量 |
| `clear` | --zip-id | 删源核验回执 → src-cleared 闭环 |
| `purge` | --zip-id | confirmed 后本地 zip 副本回盘（账行永留） |
| `supersede` | --zip-id | 同号实料件取代旧件 |
| `void` | --zip-id | 作废（误登记） |
| `notice` | --zip-id | 生成对应路删源通知 |
| `gate` | — | 全账唯一性闸实跑 |
| `status` | — | 状态总览 + 磁盘水位 |
| `briefing` | --force | 50M 里程碑简报：rolling-state.json 的 next_brief_at 越线即产 briefings/briefing-\*M-\*.md；无挂账阈值时零动作返回（防 TypeError 刷屏），--force 产快照简报 |

## 5. 守护机制（inbox-watch.sh）

- **单例**：`exec 9>lock` + `flock -n`，防多实例双计；
- **防重计**：同名同 sha = 在册原件残站，跳过；同名异 sha = 交闸裁决，防环境死亡残件重投双计；
- **半写防护**：落盘 20s 内不动（zip 半写期拒审）；
- **心跳**：15 分钟一行 `heartbeat inbox=N free=…`，防日志膨胀；
- **异常熔断**：连续 3 次接收异常 → 隔离 `inbox-dup/` 待人工；
- **简报自动触发**：每轮循环调 `zipbook briefing`，`next_brief_at`（50M 步进）越线即产简报待发。

## 6. 复活对账（batch-recv-reconcile.sh）

环境死亡（存活史 50min~3h 不等）后零账损恢复：账册全落盘 → 重启后跑一轮 `batch-recv-reconcile.sh` 全站盘点（RECEIVE PHASE 补收 → RECONCILE PHASE 对 pending 件补审）→ 与账册基线逐位对齐。

**血泪教训（落码防复发）**：
- 守护与手动命令并发写台账丢更新 → `main()` 入口全局 fcntl 台账写锁；
- 简化版守护误监听非正式 inbox 且未走 zipbook 台账 → 「宣布已入账」实未落账，教训：**正式守护必须监听正式 inbox 且走 zipbook 台账**，误版即停；
- 无挂账阈值时简报触发 `cum >= mark` None 比较刷屏 → `next_brief_at=null` 时例行调用零动作返回。

## 7. 验证方式（任何人可复跑）

```bash
# 累计重算（账册 TSV，confirmed + src-cleared 两态合并口径）
awk -F'\t' 'NR>1 && ($16=="confirmed"||$16=="src-cleared"){T++; TR+=$11} END{printf "%d 件 %d 行\n", T, TR}' zip-ledger.tsv
# 唯一性 gate / 状态总览
python3 scripts/zipbook.py gate && python3 scripts/zipbook.py status
```
