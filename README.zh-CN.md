# kb-dd-distill

[English](README.md) | 简体中文

**自包含的知识库内容尽调、方法论萃取与 Skill 蒸馏流水线。**

`kb-dd-distill` 把混合本地语料——Markdown、PDF、EPUB、DOCX、报告、开源仓库 zip 与已有尽调成果——编译成可审计交付：只读盘点、权利分级路由、证据型深审报告、复用卡、方法论原子，以及通过确定性闸门的主题 Agent Skill。它把四个既有 Apache-2.0 项目的工作流吸收重写为一个可安装技能，且不依赖任何第三方 Python 或 Node 包。

- **版本**：`1.0.0`（2026-12-26）
- **许可证**：Apache License 2.0（见 `LICENSE`、`NOTICE.md`，四个上游 NOTICE 全文在 `licenses/`）
- **技能入口**：`SKILL.md`（`name: kb-dd-distill`；兼容 Claude Code / Codex / OpenCode / Agent Skills 风格宿主）
- **运行时**：核心用 Python 3.9+ 标准库；PDF/EPUB/DOCX/ODT/HTML 抽取用 Node.js 18+（只使用 Node 内建模块）。无需 `pip install` 或 `npm install`。
- **用本流水线产出的示范主题技能**：[lachowkinman-bot/ai-kb-engineering](https://github.com/lachowkinman-bot/ai-kb-engineering)

## 为什么需要它

多数知识库工具停在检索或摘要；`kb-dd-distill` 把知识库当作**证据问题**处理：

1. **先盘点再阅读**：在任何内容解释之前，先冻结文件清单、SHA-256、zip 条目、重复组与分母。
2. **权利分级路由**：R0（开放许可/原创）可引用并蒸馏；R1（受版权保护或权属不明）只允许 **L2 版权脱敏**的方法论提炼；R2（绕过/高危工具）只登记风险，不解析、不蒸馏、不执行。
3. **证据型深审**：每条决定性裁决都带可解析定位（本地文件+行号、归档条目+行号、或 URL+访问时间）；无法验证时明确写 `unverifiable` 与缺失证据。
4. **先方法论原子再 Skill**：把步骤、决策规则与失败模式写成 `M-...` 原子并关联断言，再由原子与外部 grounding 编译出主题 Skill，而不是复制原文。
5. **先过闸门再交付**：`dd-check`、`skill-check`（lint / ground / rights）与 `eval` 全部 PASS；`finalize` 才会生成通过的复核包。
6. **可复现安装**：源码 zip 可安装到干净技能目录，自动执行 `doctor` 与 `selftest --full`，检查包卫生与零第三方依赖。

## 工作流（S0–S7）

```text
S0 doctor / selftest --full
 → S1 inventory：只读文件清单、zip 中央目录、指纹、字节级与归档级去重
 → S2 triage：lane / tier / route / 权利等级 / 风险旗标 / pilot 范围；matcher 未命中即失败
 → S3 extract + 深审：7 段式报告 + 断言台账 + dd-check
 → S4 复用卡 + 方法论原子：claim_refs + 可解析证据
 → S5 主题 Skill 蒸馏：外部 grounding 留在 work/，不进技能包
 → S6 skill-check（lint/ground/rights）+ A/B 记录 + eval
 → S7 finalize：source→claim→method→skill 图谱、覆盖度对账、复核包与交接
```

任务分级：**T0** 环境/自检；**T1** 确定性盘点与分诊；**T2** 单文档/单仓库深审；**T3** 主题蒸馏、闸门与验收。

## 安装

### 方式 A：下载 Release 源码包（推荐）

从 Releases 下载 `kb-dd-distill-1.0.0.zip` 并解压，然后执行：

```bash
python kb-dd-distill/install.py --target ~/.agents/skills
```

安装器会把技能复制到 `<target>/kb-dd-distill`，随后运行 `doctor` 与 `selftest --full`；任一失败则返回非零。`--force` 覆盖旧安装，`--dry-run` 仅查看目标路径，`--skip-selftest` 跳过复制后的全量自检。

### 方式 B：克隆仓库

```bash
git clone https://github.com/lachowkinman-bot/kb-dd-distill.git ~/.agents/skills/kb-dd-distill
python ~/.agents/skills/kb-dd-distill/kbdd.py doctor --json
python ~/.agents/skills/kb-dd-distill/kbdd.py selftest --full
```

### 方式 C：在解压目录直接运行

```bash
python kbdd.py doctor --json
python kbdd.py selftest --full
```

`install.py` 与 `kbdd.py` 只用 Python 标准库；`lib/extract-text.mjs` 只用 Node 内建模块。缺少 Node 18+ 时，`doctor` 明确降级为 `core_only_degraded`：`.md/.txt/.html` 仍可抽取，其余文档格式标为降级，不能声称完整支持。

## 在真实语料上运行

所有写入限定在 `<RUN_DIR>`（约定 `_KB_DD/`）；源语料只读，`finalize` 会复算 lite digest 证明源目录未被修改。

```bash
python kbdd.py inventory --root <SOURCE_ROOT> --run <RUN_DIR>
python kbdd.py triage    --run <RUN_DIR> --pilot <RUN_DIR>/registry/pilot_scope.json
python kbdd.py extract   --run <RUN_DIR> --all-pilot
# 撰写 reports/<slug>.dd.md 与 reports/<slug>.claims.jsonl 后：
python kbdd.py dd-check  --run <RUN_DIR>
# 撰写 reuse/method_atoms.jsonl、主题 Skill 与外部 work/grounding/<skill>.json 后：
python kbdd.py skill-check --skill <RUN_DIR>/skills/<theme-skill> --run <RUN_DIR> --profile theme
# 写 review/ab_eval.json 后：
python kbdd.py eval      --run <RUN_DIR>
python kbdd.py finalize  --run <RUN_DIR>
```

`pilot_scope.json` 指定主题、深审归档/文档 matcher（按相对路径或文件名）和已有成果复核文件；任一 matcher 未命中，`triage` 直接失败，不悄悄缩小范围。

### CLI 子命令

| 命令 | 作用 |
|---|---|
| `kbdd doctor` | 探测 Python/Node/抽取器，输出能力 tier 与可选 `env_lock.json` |
| `kbdd inventory` | 只读盘点、zip 中央目录清单、重复组、覆盖度报告 |
| `kbdd triage` | lane/tier/route/权利/风险旗标、重复规范代表、pilot 解析 |
| `kbdd extract` | Node 文档抽取与仓库静态画像（绝不执行目标代码） |
| `kbdd dd-check` | 校验断言台账、7 段式报告与方法论原子 |
| `kbdd skill-check` | 源码/主题 Skill 的 lint / ground / rights 闸门 |
| `kbdd eval` | 运行离线自检并验证运行级闸门与 A/B 记录 |
| `kbdd finalize` | 生成图谱、覆盖度对账、复核包与交接 |
| `kbdd selftest [--full]` | 运行 20 个离线 golden/fail 契约自检 |

## 闸门约束

| 闸门 | 强制内容 |
|---|---|
| `dd-check` | claim_id 唯一；verdict/confidence/type 枚举合法；决定性裁决必须有可解析证据；`unverifiable`/`not_applicable` 必须写原因；claim_id 必须出现在 7 段式报告中；方法论原子必须有 claim_refs、步骤、决策规则与证据 |
| `lint` | `SKILL.md` frontmatter 仅 `name` + `description`；名称与目录一致；正文 ≤500 行；本地链接有效；Python/JS 语法检查；无占位标记；无缓存/二进制/grounding 或原文泄漏 |
| `ground` | 主题 Skill 至少引用 3 个方法论原子；每个 `M-...` 都存在于 method_atoms；外部 `work/grounding/<skill>.json` 标记 `excluded_from_distribution=true` 且覆盖所有引用；证据可解析 |
| `rights` | 必须有 `LICENSE` 与 `NOTICE.md`；源码包必须署名四个上游；代码含 copyleft 标记即失败；引用预算与可选 R1 重合检测（连续 20 汉字 / 12 英文词）违规即失败 |
| `eval` | `selftest --full` 通过；`dd_gate` 与所有 `skill_gate_*.json` 通过（含 `kb-dd-distill` 与主题 Skill）；`review/ab_eval.json` 至少 3 个案例且状态为 `completed` 或如实披露的 `self_eval`（`pending` 被拒） |

### 版权脱敏

- **R0**：开放许可、公版、用户提供；引用标注出处，代码复用须保留 LICENSE/NOTICE。
- **R1**：受版权保护或权属不明（含来源渠道敏感的电子书）；可做本地尽调、方法提炼与蒸馏，但对外产物一律 **L2 脱敏**——原创措辞、通用示例、无长段逐字引用、无逐章替代性摘要、源文件与 grounding 不进 Skill 包。
- **R2**：绕过工具、恶意代码、隐私高危；只登记风险，不解析、不蒸馏、不执行。
- GPL/AGPL/无许可代码只可借鉴抽象方法，不并入代码。
- 脱敏只约束表达层，不改变权属，也不构成法律许可或法律意见；对外分发或商用前请按实际法域复核。

## 离线自检（20 项）

`python kbdd.py selftest --full --json` 在临时目录的合成语料上运行，不访问真实知识库、不联网：

- **T01–T04**：doctor 契约；盘点计数/归档/去重/排除/只读；分诊路由/权利/重复规范化；Node 文档抽取 + 仓库静态画像。
- **T05–T08**：dd-check 黄金通过；无证据决定性断言、证据不解析、缺必需段落三类失败。
- **T09–T14**：主题 Skill 黄金通过；lint 占位符+断链失败；R1 逐字重合失败；超长引用失败；二进制/原文泄漏失败；源码包通过。
- **T15–T17**：eval 黄金通过；finalize 生成图谱/复核包并验证只读与包摘要一致；pending A/B 记录被拒。
- **T18–T20**：`install.py` 安装干净副本且安装后 doctor 可用；零第三方依赖（Python 标准库 + Node 内建模块）；源码包无 `__pycache__`/`.pyc`。

## 仓库结构

```text
kb-dd-distill/
├─ SKILL.md                  # Agent 入口：路由、状态机、停止条件
├─ README.md                 # 英文主页
├─ README.zh-CN.md           # 中文说明（本文件）
├─ VERSION  LICENSE  NOTICE.md
├─ licenses/                 # 四个上游 NOTICE 全文
├─ install.py                # 复制安装 + doctor + selftest 验证
├─ kbdd.py  kbdd.cmd         # 启动入口
├─ kbdd/                     # Python 标准库核心：盘点/分诊/闸门/收口
├─ lib/extract-text.mjs      # 内嵌的零依赖文档抽取器（保留上游 NOTICE）
├─ references/               # 工作流、尽调规则、路由、版权、蒸馏、评测、契约、上游基线
├─ schemas/                  # 盘点、来源登记、断言、方法原子、技能闸门 JSON Schema
├─ assets/                   # 报告、复用卡、方法论原子、复核包与交接模板
├─ evals/                    # 离线自检运行器 + 正反夹具 + 合成运行夹具
└─ examples/demo-corpus/     # 离线自检用合成最小语料
```

## 上游基线与署名

本作品是原创重写，吸收以下四个 **lachowkinman-bot（WenMoo）** 的 Apache-2.0 项目的工作流与契约：

- 基于 **longform-to-skill**（v1.4.7）— https://github.com/lachowkinman-bot/longform-to-skill — 内容类型路由、状态机编译、确定性闸门、A/B 与复盘；`lib/extract-text.mjs` 为其零依赖文档抽取器的内嵌副本。
- 基于 **github-oss-dd**（v1.6.0）— https://github.com/lachowkinman-bot/github-oss-dd — 只读快照、证据化仓库尽调、许可分区、任务分级、确定性本地审查与复核包契约。
- 基于 **wechat-clipping-dd**（v0.3.2）— https://github.com/lachowkinman-bot/wechat-clipping-dd — 断言级尽调、证据台账、复用卡、知识图谱与可续跑交接设计。
- 基于 **twitter-longform-dd**（v2.4.0）— https://github.com/lachowkinman-bot/twitter-longform-dd — 溯源裁决、分母重算、覆盖度诚实、总体验收与自评披露。

四个上游 NOTICE 全文保留在 `licenses/`。非作者分发、改编或商用须保留 `LICENSE`、`NOTICE.md`、这些上游 NOTICE 与署名链接。本包不包含第三方全文、电子书、真实剪藏或受限摘录；`examples/` 与 `evals/` 全部是合成夹具。

## 示范主题技能：ai-kb-engineering

用本流水线产出的主题 Skill 单独发布在 [lachowkinman-bot/ai-kb-engineering](https://github.com/lachowkinman-bot/ai-kb-engineering)。它来自一次混合语料参考运行：6 个开源知识库仓库、1 份用户提供的盲区审计协议，以及对 5 组已有尽调/蒸馏成果的方法学复核。

参考运行证据（本地运行产物不随仓库分发）：8 份 7 段式报告、69 条断言与 193 次证据解析、20 个方法论原子、121 个节点/135 条边的 source→claim→method→skill 图谱，主题 Skill 通过 lint/ground/rights + eval；A/B 记录明确为同一代理 `self_eval`，不是独立盲评。安装主题技能：

```bash
git clone https://github.com/lachowkinman-bot/ai-kb-engineering.git ~/.agents/skills/ai-kb-engineering
```

## 复现承诺与诚实边界

- **同版本、同输入、同运行时下可复现**：盘点计数、SHA-256、重复组、归档指纹、分诊结果、闸门结果、图谱关系、复核包摘要与 20 个自检用例。
- **不承诺逐字复现**：报告、方法论原子与主题 Skill 正文是 Agent/LLM 生成文本，不同运行措辞会变化；质量由闸门与 golden/fail 夹具约束。
- **不声称**：联网核验活跃度/Stars/下载、执行目标代码、复跑外部基准、法律许可或独立第三方审计——除非另附证据并明确披露。
- **降级显式**：无 Node 18+ 时报告 `core_only_degraded`，不声称完整文档抽取。
- **隐私**：全程本地处理；本包不发起网络请求、不发送遥测。

## 许可与引用

Apache License 2.0 — 见 `LICENSE` 与 `NOTICE.md`。建议署名：

```text
Based on kb-dd-distill by lachowkinman-bot — https://github.com/lachowkinman-bot/kb-dd-distill (Apache-2.0)
```
