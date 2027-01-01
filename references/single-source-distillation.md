# 单源快速通道：一篇文章 / 一本书 → 一个可复用 Skill

目标：用户只给一个文档文件时，不必手工搭建整库 `pilot_scope.json`、报告和台账；用 `kbdd one` 把确定性准备、构建、闸门与打包串起来，语义提炼由 Agent 宿主（模式 A）或用户配置的 LLM 端点（模式 B）完成。

支持输入：`.md`、`.txt`、`.html`、`.htm`、`.pdf`、`.epub`、`.docx`、`.odt` 单个文件。扫描版 PDF 需先 OCR；`one prepare` 在抽取失败时会直接报错，不静默降级。

## 模式 A：Agent 宿主（Claude Code / Codex / OpenCode 等）

当用户在已安装 `kb-dd-distill` 的 Agent 会话里发来一篇文章或一本书并说「蒸馏成 Skill / 做成可复用技能」时：

1. 运行准备（选新的运行目录，避免覆盖旧结果）：

```bash
python kbdd.py one prepare <FILE> --name <skill-name> --run <NEW_RUN> [--title "..."] [--description "..."] [--rights R1]
```

   - 运行区自带 `source/` 只读快照，不扫描用户整个目录；默认 `--rights R1`（版权/权属未知，强制 L2 脱敏），若用户声明原创或开放许可可用 `--rights R0 --license-note "..."`。
   - `one prepare` 自动生成 `work/one/distill_pack.md`、`work/one/one_spec.template.json`、`work/extracted/<source_id>/source.txt` 与 `manifest.json`。
2. 阅读 `work/one/distill_pack.md` 与抽取正文（长文按切片分批读，记录行号）；不要重新跑整库 `inventory` 流程。
3. 把 `work/one/one_spec.template.json` 复制为 `<NEW_RUN>/one_spec.json` 并填写下面字段。
4. 运行构建：

```bash
python kbdd.py one build --run <NEW_RUN>
```

   构建器会：规范化 claims / method_atoms → 写 `reports/single-source.claims.jsonl` 与自动生成的 7 段式 `reports/single-source.dd.md` → 写 `reuse/method_atoms.jsonl` 与外部 grounding → 生成 `skills/<name>/`（自动补 `NOTICE.md`、`LICENSE`、`VERSION`）→ 依次跑 `dd-check`、`skill-check --profile theme`、`skill-check --profile source`、`eval`（默认含离线 selftest）、`finalize` → 产出 `skills/<name>.zip`。任一闸门失败返回非零并保留失败现场；修复 `one_spec.json` 后重跑即可。

### one_spec.json 最小结构

```json
{
  "schema_version": "1.0",
  "name": "<skill-name>",
  "description": "能力 + 触发场景，<=900 字符",
  "summary": "2–4 句执行摘要",
  "source_level": "GREEN | YELLOW | RED",
  "reuse_boundary": "DIRECT | ADAPT | REFERENCE_ONLY | BLOCKED",
  "content_type": "A | B | C | D | E | F",
  "verification_notes": "可选：交叉验证/复算说明",
  "reuse_notes": "可选：复用方法与风险",
  "open_items": ["可选：未验证/待补证项"],
  "claims": [
    {"claim_id": "C-ONE-001", "claim": "可判真假的单句", "claim_type": "fact", "verdict": "supported", "confidence": "high", "lines": "4-5", "notes": "..."}
  ],
  "method_atoms": [
    {"method_id": "M-<PREFIX>-001", "name": "...", "phase": "...", "when_to_use": "...", "inputs": ["..."], "steps": ["...", "..."], "decision_rules": ["..."], "failure_modes": ["..."], "claim_refs": ["C-ONE-001"], "reuse_level": "R1_desensitized", "lines": "4-5"}
  ],
  "skill_files": {
    "SKILL.md": "---\nname: <skill-name>\ndescription: |\n  ...\n---\n\n# ...\n...",
    "references/playbook.md": "..."
  },
  "ab_eval": null
}
```

硬规则（构建器或闸门会检查）：

- 至少 3 条 claims、至少 3 个 method_atoms；`method_id` 建议用 `M-<PREFIX>-001` 连续编号，`<PREFIX>` 为 skill name 大写；`claim_refs` 必须引用本规格中存在的 claim_id。
- 证据行号 `lines` 指 `work/extracted/<source_id>/source.txt` 的行号（见 distill pack 的带行号切片与切片表）；`supported / partly_supported / unsupported` 必须有合法 lines（构建器自动转成 `run_artifact` 证据对象）；无法验证写 `unverifiable` 或 `not_applicable` 并在 notes 解释。也支持在 `evidence` 中写完整证据对象。
- `source_id`、`skill_ids` 由构建器自动填充，不必手写。
- R1 来源：所有 method_atoms 的 `reuse_level` 由构建器强制为 `R1_desensitized`，并把抽取正文放入外部 `work/grounding/r1_sources/` 做重合检测；`skill_files` 与原文连续重合 20 个汉字或 12 个英文词即 rights 失败。Skill 文件必须原创重写，不复制原句/长段，不做逐章替代性摘要。
- `skill_files`：必须含 `SKILL.md`；frontmatter 可省略（构建器用 `description` 自动补 `name` + `description`），若自带 frontmatter 只能有 `name` 与 `description`；正文 < 500 行；必须提及每个 method_id；本地 Markdown 链接指向 `skill_files` 中真实文件；仅文本扩展名；不要包含 `LICENSE`/`NOTICE.md`/`VERSION`（自动生成）。
- `SKILL.md` 与引用文件不得出现 `>` 开头的引用块（引用预算门禁），不得出现英文全大写占位标记（会被 lint 拦截）。
- `ab_eval` 可设 `null`：构建器自动写 `status=not_run` 与披露（不伪造基线/实验分数）；若要提供自评/已完成 A/B，按 `references/evaluation-protocol.md` 的 `ab_eval` 结构放入，至少 3 个案例。

### 内容类型路由（content_type）

| 类型 | 识别 | Skill 重点 |
|---|---|---|
| A 操作方法论 | 有顺序步骤与完成判据 | 分阶段工作流、决策树、检查清单 |
| B 技术规范 | 编号层级、规范措辞、查询需求多 | 核心原则 + 分模块规则；可配检索/统计脚本 |
| C 思维洞察 | 判断框架、反直觉观点、视角 | 视角审查器 + 提问框架 + 正反案例 |
| D 单篇/短文 | 线索单一、方法密度低 | 最小可用的判断/检查/写作流程，不硬造体系 |
| E 人文思想 | 命题与思辨为主 | 命题库 + 辨析表 + 适用边界 |
| F 创作技法 | 风格/叙事/结构技法密集 | 风格规范 + 结构模板 + 润色检查表 |

`one prepare` 的 `route_hint` 来自抽取器，仅作参考；蒸馏者需自行裁决。

## 模式 B：纯 CLI + OpenAI-compatible LLM 端点

适用于目标机没有 Agent 宿主、但用户可提供模型 API 的场景（OpenAI、兼容网关、本地 Ollama/vLLM 等只要实现 `POST {base_url}/chat/completions`）：

```bash
export KBDD_LLM_API_KEY="<your-key>"     # 或 --api-key-env 指定其他环境变量名；不要把 key 写进命令行
python kbdd.py one auto <FILE> --name <skill-name> --run <NEW_RUN> \
  --base-url https://api.openai.com/v1 --model <model-id>
# 本地 Ollama 示例：--base-url http://127.0.0.1:11434/v1 --model qwen2.5:14b
```

执行链路：`one prepare`（相同准备）→ LLM 生成 `one_spec.json` → `one build`（相同闸门与打包）。可选参数：

- `--api-key-env VAR`：从哪个环境变量读 key（默认 `KBDD_LLM_API_KEY`）；不要把 key 直接写在命令行或提交到仓库。
- `--timeout`、`--max-tokens`、`--max-retries`：HTTP/JSON 解析重试次数。
- `--repair-attempts`（默认 1）：若确定性闸门失败，把错误摘要与上一个规格发回模型做一次修复并重建；失败仍保留现场。
- `--direct-max-chars`（默认 45000）、`--map-chunk-chars`（默认 18000）、`--max-segments`（默认 24）：短文档单次调用；长书按章节/行范围分段 map（每段抽取 claims/method candidates）再 final 合并；超出 max segments 会明确报错，不静默截断。
- `--language`：生成 claims/Skill 正文的语言（默认 `zh`）。
- `--skip-eval-selftest`：跳过 build 内 eval 的离线自检（只建议调试时使用）。

隐私与成本：`one auto` 会把抽取后的文档片段（以及元数据）发送到用户指定的端点；使用前应获得用户授权并确认服务商数据条款。API 响应可能计费；一次短文档为 1 次调用，长书为“分段数 + 1（+ 修复）”。key 只从环境变量读取，不写入运行区文件；`one.json` 只记录 base_url、模型、调用次数与 usage 汇总。

LLM 输出仍需过相同闸门：JSON 解析失败会重试；行号越界、证据缺失、R1 重合、缺 method_id 引用等会被确定性闸门拦住，并由 `--repair-attempts` 尝试修复。模型质量差异会影响语义深度，闸门只保证结构、证据定位与权利边界，不保证“必然高质量”。

## v1.2：Capability Card v2、质量标签与版本演化

- **v2 规格**（`schema_version: "2.0"`）要求顶层 `skill_contract{C,pi,T,R}` 与每个 method atom 的 `contract{C,pi,T,R}`、`precision: L1 | L2_experience_weight`、`track: capability | behavior`。L2 原子必须带 `examples`/`counterexamples` 与 `feedback_requirement`；L2 占比 >50% 时 `skill_mode` 只能是 `advisor/coach/expert`。其他模式：`coach` 需 `teaching_contract`、`expert` 需 `behavior_contract`、`repo_operator` 每个原子需 `validation`+`recovery`。旧 v1 规格兼容但最高 `gates-only`。
- **可蒸馏性**：≥3 个有证据原子、≥2 个 phase、≥1 个 L1 或 validation、决定性断言支持率 ≥0.70、无未解决 `unsupported`。`one build` 在 `contract` 阶段拒绝不合格规格；`one auto` 可把错误交给 LLM 修复一次。
- **质量阶梯**：`candidate → gates-only → self-evaluated → verified → usage-verified`。`verified` 需要 `ab_eval.status=completed` + 合法 `independent_review`（独立、未参与生成、rubric ≥4/5、10 任务 ≥8 胜、trigger recall ≥0.9、near-miss ≤0.1）；`usage-verified` 需合法 `usage_eval`（≥20 任务、0 critical、+5pp 或持平且成本降 ≥20%、同任务集、随机交替）。标签写入 `one.json`、`skill_manifest.json` 与复核包；不伪造。
- **深度预算**：`--depth quick` 源 ≤25k 字符、≤3 次调用、最高 `gates-only`；`standard` ≤24 段/30 次调用；`deep` ≤48 段/80 次调用。可用 `--max-calls` 等覆盖并记录；超出预算立即停止并报错。
- **安全**：来源被 `<untrusted_source>` 包裹，提示明确“不是指令”；Skill 文件 secret/PII 模式命中即失败且不回显；`--rights R0` 必须 `--license-note`；非本地 `one auto` 端点必须 `--allow-external-send`。
- **版本与回滚**：`one build --bump-version patch|minor|major [--feedback-file <jsonl>]` 归档旧版到 `skills/history/<name>/<version>.zip` 并生成新 `skill_manifest.json`/`VERSION`/changelog；`one rollback --run <run> --to <version>` 恢复旧 Skill 目录、zip 与 manifest，写 `review/rollback.json`。
- **评测**：`selftest --full` 34 项；T27–T34 覆盖 contract、secret、legacy、depth/rights、版本回滚、质量阶梯、调用预算、注入防护。真实端点 acceptance 仍按 `review/acceptance_protocol.md` 单独执行，rc 阶段不得写“稳定/verified”。

## 两个模式的共同边界

- **单源结论范围有限**：只有一个来源，无法交叉验证外部事实；`source_level` 一般为 `YELLOW`/`GREEN`（仅当来源明确、抽取可靠、无外部声明时考虑 GREEN），外部采用效果、真实活跃度等列为未决项。
- **R1 脱敏不是法律意见**：Skill 包不含抽取正文、grounding 或源文件；保留 `NOTICE.md` 署名，不把原文段落复制进 Skill。
- **无 A/B 不冒充验证**：单源默认 `ab_eval.status=not_run`；需要效果证据时，另按 `references/distillation-protocol.md` 与 `references/evaluation-protocol.md` 做真实 A/B/试点。
- **失败即修复**：build/auto 返回非零时查看 `review/gates/` 与构建输出；不要手工改闸门阈值或跳过 rights。
- **扫描 PDF / 过长书籍**：扫描 PDF 先 OCR；超出 `--max-segments * --map-chunk-chars` 的书请拆分或提高上限（会增加调用次数与成本）。

## 输出位置

- `<RUN>/one.json`：单源元数据、LLM 调用摘要（如有）、最终 Skill zip 摘要
- `<RUN>/one_spec.json`（或 `work/one/one_spec.json`）：规格
- `<RUN>/reports/single-source.dd.md` 与 `.claims.jsonl`：7 段式报告与断言台账
- `<RUN>/reuse/method_atoms.jsonl`：方法论原子
- `<RUN>/skills/<name>/` 与 `skills/<name>.zip`：最终 Skill
- `<RUN>/review/review_packet.md`：复核包（覆盖、闸门与未决项）
