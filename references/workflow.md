# 工作流协议（S0–S7）

## 0.0 单源快速通道（一篇文章 / 一本书）

当输入只有一个文章/书籍文件时，不必手工搭建整库流程，直接走 `kbdd one`（详见 `references/single-source-distillation.md`）：

- **模式 A（Agent 宿主）**：`one prepare <file> --name <name> --run <new_run>` → 读 `work/one/distill_pack.md` 与抽取正文 → 写 `<run>/one_spec.json` → `one build --run <run>`。
- **模式 B（纯 CLI + LLM）**：`one auto <file> --name <name> --run <new_run> --base-url <url> --model <model>`，API key 通过环境变量提供（默认 `KBDD_LLM_API_KEY`）。短文档单次调用；长书按章节分段 map → final 合并；超出段数上限直接报错，不静默截断。
- 两种模式共用 `one build` 的确定性闸门与打包：自动生成 7 段式单源报告、断言台账、grounding、`NOTICE.md`/`LICENSE`/`VERSION`，运行 `dd-check`、`skill-check`（theme + source）、`eval`、`finalize`，产出 `skills/<name>/` 与 `skills/<name>.zip`。
- 单源未做 A/B 时 `review/ab_eval.json` 标 `not_run`（只在 `one.json` 的 `mode=single_source` 下被 eval 接受）；不得伪造对照分数。
- 默认 `--rights R1`；R1 抽取正文会复制到 `work/grounding/r1_sources/` 参与重合检测，Skill 文件必须原创脱敏。

## 0. 角色分离

- **F 取证员**：只记录可观察事实与定位，不评价。
- **D 诊断师**：只写能被证据支持的裁决，每条结论带 `claim_id` 或 `method_id`。
- **A 反方**：对每个候选结论构造至少一个竞争性解释；若竞争性解释更强，改为 `partly_supported` 或 `unverifiable`。
- **版税/权利审计员**：检查 R 等级、引用预算、重合阈值与 NOTICE；不把“脱敏”说成“已获授权”。

同一轮里不要把 F/D/A 混成一段自说自话；先登记证据，再下结论，再反驳一次。

## 1. S0 探测与自检

1. 运行 `python kbdd.py doctor --json --out <RUN>/review/env_lock.json`。
2. `tier=blocked`：只报告缺失项，不继续。
3. `tier=core_only_degraded`：可做 T1/T2 的盘点、仓库静态画像与文本降级抽取；不得声称完整 PDF/EPUB/DOCX 抽取能力。
4. `tier=full`：允许进入完整链路。

## 2. S1 盘点（确定性）

- 只读遍历源目录；排除运行区自身、`.git`、`node_modules`、`__pycache__` 等，并把排除原因写入 `summary.json`。
- 每个纳入文件计算 SHA-256、大小、稳定 `source_id`；zip 读取中央目录、许可证文本和条目清单，但**不解压、不执行**。
- 记录 `inventory_digest`（文件身份）与 `tree_lite_digest`（用于收口时证明源目录未变）。
- 盘点未完成前，不得输出任何“全库覆盖度”结论。

## 3. S2 分诊与路由

- `pilot_scope.json` 指定本轮主题、深审归档、深审文档与已有成果复核范围。
- 重复组先归并：优先选择与 pilot matcher 匹配的副本，其次无副本后缀、路径更短者；其余标 `duplicate_of`。
- 每个 matcher 必须命中且命中规范代表；未命中即失败退出，不允许悄悄缩小范围。
- 所有素材获得 lane、tier、route、rights_level、risk_flags。

## 4. S3 深审

1. 运行 `extract --all-pilot`：文档走 Node 抽取器；仓库只做静态画像（许可、README、清单、安装钩子、静态信号、外部域名、文件结构）。
2. 对每个深审对象写：
   - `reports/<slug>.claims.jsonl`：断言台账，所有决定性裁决必须有可解析证据。
   - `reports/<slug>.dd.md`：固定 7 段，断言 ID 必须全部出现在报告中。
3. 运行 `dd-check`；失败即修复，不带病进入 S4。
4. 已有成果只做方法学口径复核（分母、覆盖、证据链、闸门可复跑性），不重做其原始深审。

## 5. S4 方法论萃取与 S5 蒸馏

- 先把可执行、可判定、可复用的规则抽成方法论原子（`reuse/method_atoms.jsonl`），每个原子至少关联 1 条 claim。
- 再按 `references/distillation-protocol.md` 组织结构化主题 Skill；Skill 中只放抽象规则、决策树、清单与原创脚本。
- 外部 grounding 台账放 `work/grounding/<skill>.json`，标记 `excluded_from_distribution=true`；Skill 包内只出现 `M-...` 引用与来源元数据。

## 6. S6 闸门与评测

1. `dd-check` 通过。
2. 自包含包 `skill-check --profile source --run <RUN>` 通过。
3. 主题 Skill `skill-check --profile theme --run <RUN> [--r1-dir ...]` 通过。
4. 写 `review/ab_eval.json`（真实 A/B 或如实披露的 `self_eval`）。
5. `eval --run <RUN>` 通过；它同时运行离线 `selftest --full` 并验证全部 gate 文件。

## 7. S7 收口与交接

- `finalize` 复算 `tree_lite_digest` 证明源目录只读；对账库存/登记/路由；构建图谱；写 `review_packet` 与 `handoff`。
- 另写 `review/retrospective.md`：本次失败样本、修复、可转成回归题的条目。
- 交付声明必须写明：自审、非独立第三方审计；A/B 口径；无法律意见。

## 8. 失败处理与停止条件

| 情况 | 处理 |
|---|---|
| 缺少 Python ≥3.9 或核心文件缺失 | 阻断，不降级 |
| 缺少 Node 或抽取失败 | `.md/.txt/.html` 可 Python 降级；其他格式标 `degraded`，不声称完整能力 |
| pilot matcher 未命中 | 退出并修正 pilot 范围，不静默继续 |
| 断言无证据/证据不解析 | `dd-check` 失败；改为补证、降级裁决或标 `unverifiable` |
| rights 重合或引文超限 | 重写、抽象化、删引文或转 `REFERENCE_ONLY`；不得调高阈值绕过 |
| A/B 未实际执行 | 状态保持 `pending`，`eval` 不通过；不得伪造评审 |
| 源目录在运行中变化 | 重新盘点并说明原因；不复用旧摘要 |

## 9. 断点续跑

- 所有产物均为确定性文件；命令可重复执行，后一步读取前一步的 `summary.json`、`sources.jsonl`、`pilot_sources.json`。
- 重跑某一步前保留旧 gate 结果用于对比；不要在源目录生成任何缓存。
