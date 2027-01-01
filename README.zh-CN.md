# kb-dd-distill

[English](README.md) | 简体中文

**自包含的知识库内容尽调、方法论萃取与 Skill 蒸馏流水线。**

`kb-dd-distill` 把混合本地语料——Markdown、PDF、EPUB、DOCX、报告、开源仓库 zip 与已有尽调成果——编译成可审计交付：只读盘点、权利分级路由、证据型深审报告、复用卡、方法论原子，以及通过确定性闸门的主题 Agent Skill。它把四个既有 Apache-2.0 项目的工作流吸收重写为一个可安装技能，且不依赖任何第三方 Python 或 Node 包。

- **版本**：`1.2.0-rc.2`（2027-01-01，release candidate）—— Capability Card v2（`C/π/T/R` 契约 + `L1/L2_experience_weight` 精度）、质量标签阶梯（`candidate → gates-only → self-evaluated → verified → usage-verified`）、深度预算、版本历史与回滚、不可信来源/提示注入防护、密钥/PII 闸门、34 项离线自检。rc.2 增强 R1 重合诊断（报错行号 + 更强修复指引：改写字段枚举、删除照抄 schema 的文件）与决定性支持率提示：DeepSeek `deepseek-chat` 在冻结样本上 3/3 通过（中文提示词、PEAR 论文、JEV 长书 map-reduce，均 ≤1 次修复），Ollama `qwen2.5:14b` 1/1 通过。**正式 v1.2.0 仍需 10 任务独立语义盲评 + 人工签字、多源 corpus 自动通道、2 个真实 Agent 宿主与 Linux CI；当前为候选版（engineering preview），不声称语义质量已验证。**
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

从 Releases 下载 `kb-dd-distill-1.2.0-rc.2.zip`（v1.2.0-rc.2 pre-release）并解压，然后执行：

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

## 单源快速通道：一篇文章 / 一本书 → 一个可复用 Skill

1.1.0 新增 `kbdd one`，把“只给一个文档文件”的路径做成独立入口，不必手工搭建整库运行。支持单个 `.md`、`.txt`、`.html`、`.htm`、`.pdf`、`.epub`、`.docx`、`.odt` 文件；扫描版 PDF 须先 OCR（`one prepare` 会明确报错，不假装抽取成功）。每次运行使用新的运行目录，源文件复制到运行区 `source/` 作为只读快照，原文件不被修改。

### 模式 A：Agent 宿主（Claude Code / Codex / OpenCode 等）

当加载了本 Skill 的 Agent 收到用户发来的一篇文章或一本书时：

```bash
# 1) 确定性准备（使用新的运行目录）
python kbdd.py one prepare article.md --name my-article-skill --run ./runs/my-article
# 或：python kbdd.py one prepare book.pdf --name my-book-skill --run ./runs/my-book

# 2) Agent 阅读 <run>/work/one/distill_pack.md 与 work/extracted/<source_id>/source.txt，
#    基于 work/one/one_spec.template.json 填写 <run>/one_spec.json

# 3) 构建、过闸门并打包
python kbdd.py one build --run ./runs/my-article
```

`one prepare` 自动完成单源 inventory / triage / Node 抽取，并生成带行号切片、路由提示、权利规则和规格模板的蒸馏包。`one build` 规范化 claims 与方法论原子，自动生成 7 段式单源报告、断言台账、外部 grounding、`NOTICE.md`、`LICENSE`、`VERSION`，随后运行 `dd-check`、`skill-check`（theme + source）、`eval`、`finalize`，最终产出 `skills/<name>/` 与 `skills/<name>.zip`。默认 `--rights R1`：抽取正文会复制到 `work/grounding/r1_sources/` 参与重合检测，生成的 Skill 若与原文连续重合 20 个汉字或 12 个英文词会被 rights 闸门拦截。若用户声明原创或开放许可，可加 `--rights R0 --license-note "..."`。

### 模式 B：纯 CLI + OpenAI-compatible LLM 端点

适用于目标机没有 Agent 宿主、但用户能提供模型 API 的场景（OpenAI、兼容网关、本地 Ollama/vLLM，只要实现 `POST {base_url}/chat/completions`）：

```bash
export KBDD_LLM_API_KEY="<your-key>"   # 或 --api-key-env 指定其他环境变量名；不要把 key 写进命令行
python kbdd.py one auto article.md --name my-article-skill --run ./runs/my-article-auto \
  --base-url https://api.openai.com/v1 --model <model-id>
# 本地 Ollama 示例：--base-url http://127.0.0.1:11434/v1 --model qwen2.5:14b
```

`one auto` 的行为：

- 用同一套 `one prepare` 准备，调用模型生成 `one_spec.json`，再走同一套 `one build` 闸门与打包；
- **短文档**（≤ `--direct-max-chars`，默认 45,000 字符）单次结构化调用；
- **长书**按抽取出的章节/行范围切成 `--map-chunk-chars`（默认 18,000 字符，最多 `--max-segments` 24 段）分段 map 抽取证据笔记，再一次 final 合并成规格；超出上限直接报错而不是静默截断，请拆书或提高上限（会增加调用与费用）；
- `--repair-attempts 1`：闸门失败时把错误摘要与上一个规格发回模型修复一次；HTTP/JSON 解析错误按 `--max-retries` 重试；
- API key 只从指定的环境变量读取，不写入任何运行区文件；`one.json` 只记录 base URL、模型、调用次数与 token usage；
- **隐私与费用**：只有用户明确运行 `one auto` 时才会把抽取后的文档片段发送到用户指定的端点；需获得用户授权并确认服务商数据条款。其他命令与 `selftest` 全部本地运行，不访问外网（selftest 的 mock 端点只监听 `127.0.0.1`）。

### 单源质量边界

- 只有一个来源，无法交叉验证外部事实；claims 以 `work/extracted/<source_id>/source.txt` 行号定位，真实采用效果等保持 `unverifiable`。
- 两种模式都不会自动执行真实 A/B；除非 `one_spec.json` 自带真实 `ab_eval`，否则构建器写入 `status=not_run` 与明确披露，不伪造基线/实验分数；`eval` 仅对 `one.json` 为 `single_source` 的运行接受 `not_run`。
- 闸门保证 JSON/结构、证据定位、报告 7 段、方法论 grounding 与权利边界，不保证语义层面的必然高质量；对外声称效果前仍需真实试点与 A/B。

### v1.2 契约、质量标签、预算与安全

- **Capability Card v2**：v2.0 `one_spec.json` 要求顶层与每个 method atom 的 `contract` 含非空 `C`（适用条件）、`π`（执行策略）、`T`（终止条件）、`R`（可复用接口）。每个原子声明 `precision`：`L1`（可精确编码的规则/检查）或 `L2_experience_weight`（需 `examples`/`counterexamples` 与 `feedback_requirement` 的效用判断）。L2 占比 >50% 时只能编译为 `advisor`/`coach`/`expert`。模式契约：`coach` 需 `teaching_contract`（diagnosis/practice/rubric/common_errors/fading）；`expert` 需 `behavior_contract`（interaction_rules/corrections）且同时具备 capability+behavior 轨道；`repo_operator` 每个原子需 `validation`+`recovery`。旧 v1 规格仍可构建但最高只能 `gates-only`。
- **可蒸馏性闸门**：v2 需 ≥3 个 method atoms、覆盖 ≥2 个 phase、≥1 个 L1 原子或 validation、决定性断言支持率 ≥0.70、无未解决 `unsupported`；不满足时 `one build` 在 `contract` 阶段失败（`one auto` 可触发一次修复）。
- **质量标签**（不可伪造）：`candidate`（闸门失败）→ `gates-only`（legacy/quick 或无 A/B 记录）→ `self-evaluated`（standard/deep + `self_eval` A/B ≥3 例）→ `verified`（A/B `completed` + 合法 `independent_review`：独立评审、rubric ≥4/5、10 任务 ≥8 胜、trigger recall ≥0.9、near-miss FPR ≤0.1）→ `usage-verified`（合法 `usage_eval`：≥20 任务、0 critical、成功率 +5pp 或持平且成本降 ≥20%、同任务集、随机交替）。标签写入 `one.json`、`skill_manifest.json` 与复核包。
- **深度预算**（`--depth quick|standard|deep`，默认 standard）：`quick` 源 ≤25,000 字符、≤3 次 LLM 调用、最高 `gates-only`；`standard` ≤24 段（每段 18,000 字符）、≤30 次调用，可到 `self-evaluated`/`verified`；`deep` ≤48 段、≤80 次调用，完整验证 + 独立/使用记录可到 `verified`/`usage-verified`。`--max-calls` 等覆盖会记录；超出预算即停止并报错，不静默继续。
- **安全与权利**：来源正文包在 `<untrusted_source>` 标签内，系统提示明确其为数据不是指令；Skill 文件扫描 API key/token/手机号/身份证模式（命中即失败且不回显匹配值）；`--rights R0` 必须提供 `--license-note`（SPDX/许可 URL/原创声明）；非本地 `one auto` 端点必须显式 `--allow-external-send`，本地 127.0.0.1/localhost 不需要。
- **版本与回滚**：`one build --bump-version patch|minor|major`（或 `--feedback-file <jsonl>`）把旧版 zip/manifest 归档到 `skills/history/<name>/<version>.zip`，生成新 `skill_manifest.json`（版本、spec hash、源 hash、闸门/标签、changelog、feedback 引用）并递增 `VERSION`；`one rollback --run <run> --to <version>` 恢复历史 Skill 目录、zip 与 manifest 并写 `review/rollback.json`。

完整规格、字段与失败处理见 `references/single-source-distillation.md` 与 `schemas/one_spec.schema.json`。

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
| `kbdd one prepare` / `one build` / `one auto` / `one rollback` | 单源快速通道：一篇文章/一本书 → v2 Capability Card 规格 → 带版本与回滚的过闸门 Skill zip（Agent 宿主或可选 LLM 端点） |
| `kbdd selftest [--full]` | 运行 34 个离线 golden/fail 契约自检 |

## 闸门约束

| 闸门 | 强制内容 |
|---|---|
| `dd-check` | claim_id 唯一；verdict/confidence/type 枚举合法；决定性裁决必须有可解析证据；`unverifiable`/`not_applicable` 必须写原因；claim_id 必须出现在 7 段式报告中；方法论原子必须有 claim_refs、步骤、决策规则与证据 |
| `lint` | `SKILL.md` frontmatter 仅 `name` + `description`；名称与目录一致；正文 ≤500 行；本地链接有效；Python/JS 语法检查；无占位标记；无缓存/二进制/grounding 或原文泄漏 |
| `ground` | 主题 Skill 至少引用 3 个方法论原子；每个 `M-...` 都存在于 method_atoms；外部 `work/grounding/<skill>.json` 标记 `excluded_from_distribution=true` 且覆盖所有引用；证据可解析 |
| `rights` | 必须有 `LICENSE` 与 `NOTICE.md`；源码包必须署名四个上游；代码含 copyleft 标记即失败；引用预算与可选 R1 重合检测（连续 20 汉字 / 12 英文词）违规即失败 |
| `eval` | `selftest --full` 通过；`dd_gate` 与所有 `skill_gate_*.json` 通过（含 `kb-dd-distill` 与主题 Skill）；`review/ab_eval.json` 至少 3 个案例且状态为 `completed` 或如实披露的 `self_eval`（`pending` 被拒）；仅当 `one.json` 的 `mode=single_source` 时，额外允许如实披露的 `not_run`（单源未做 A/B） |

### 版权脱敏

- **R0**：开放许可、公版、用户提供；引用标注出处，代码复用须保留 LICENSE/NOTICE。
- **R1**：受版权保护或权属不明（含来源渠道敏感的电子书）；可做本地尽调、方法提炼与蒸馏，但对外产物一律 **L2 脱敏**——原创措辞、通用示例、无长段逐字引用、无逐章替代性摘要、源文件与 grounding 不进 Skill 包。
- **R2**：绕过工具、恶意代码、隐私高危；只登记风险，不解析、不蒸馏、不执行。
- GPL/AGPL/无许可代码只可借鉴抽象方法，不并入代码。
- 脱敏只约束表达层，不改变权属，也不构成法律许可或法律意见；对外分发或商用前请按实际法域复核。

## 离线自检（34 项）

`python kbdd.py selftest --full --json` 在临时目录的合成语料上运行，不访问真实知识库、不联网：

- **T01–T04**：doctor 契约；盘点计数/归档/去重/排除/只读；分诊路由/权利/重复规范化；Node 文档抽取 + 仓库静态画像。
- **T05–T08**：dd-check 黄金通过；无证据决定性断言、证据不解析、缺必需段落三类失败。
- **T09–T14**：主题 Skill 黄金通过；lint 占位符+断链失败；R1 逐字重合失败；超长引用失败；二进制/原文泄漏失败；源码包通过。
- **T15–T17**：eval 黄金通过；finalize 生成图谱/复核包并验证只读与包摘要一致；pending A/B 记录被拒。
- **T18–T20**：`install.py` 安装干净副本、安装后 doctor 可用且闸门忽略克隆仓库的 `.git/`；零第三方依赖（Python 标准库 + Node 内建模块）；源码包无 `__pycache__`/`.pyc`。
- **T21–T26（单源快速通道）**：T21 模式 A `one prepare` → `one_spec.json` → `one build` 全闸门与 zip；T22 模式 B `one auto` 连接本地 mock OpenAI-compatible 端点（单次调用，断言 Authorization/model 且 key 不写入产物）；T23 生成 Skill 与 R1 原文逐字重合被 rights 拦截；T24 长文强制 map-reduce（2 段 map + 1 次 final）通过；T25 不支持的文件类型与缺失 API key 干净报错；T26 首次规格闸门失败触发一次 LLM 修复并最终通过。mock 端点仅监听 `127.0.0.1`，selftest 不访问外网。
- **T27–T34（v1.2 契约与安全）**：T27 缺 `contract.pi` 在打包前被拒；T28 假 `sk-` token 被密钥闸门拦截且不回显；T29 legacy v1 规格仍可构建但最高 `gates-only`；T30 `depth=quick` 将自评规格压回 `gates-only`、外发端点需 `--allow-external-send`、`--rights R0` 需 `--license-note`；T31 `--bump-version`+反馈归档历史、`one rollback` 恢复旧 zip/manifest；T32 独立评审+使用记录达到 `usage-verified`；T33 `--max-calls 1` 在 map-reduce 中干净停止；T34 不可信来源被标签隔离且注入文本不进入生成 Skill。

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
├─ kbdd/                     # Python 标准库核心：盘点/分诊/闸门/收口，one.py 单源快速通道，llm.py 可选客户端
├─ lib/extract-text.mjs      # 内嵌的零依赖文档抽取器（保留上游 NOTICE）
├─ references/               # 工作流、尽调规则、路由、版权、蒸馏、单源指南、评测、契约、上游基线
├─ schemas/                  # 盘点、来源登记、断言、方法原子、技能闸门、one_spec JSON Schema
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

- **同版本、同输入、同运行时下可复现**：盘点计数、SHA-256、重复组、归档指纹、分诊结果、闸门结果、图谱关系、复核包摘要与 26 个自检用例（T22/T24/T26 的模型端点由本地 mock 服务替代）。
- **不承诺逐字复现**：报告、方法论原子与主题 Skill 正文是 Agent/LLM 生成文本，不同运行措辞会变化；质量由闸门与 golden/fail 夹具约束。
- **不声称**：联网核验活跃度/Stars/下载、执行目标代码、复跑外部基准、法律许可或独立第三方审计——除非另附证据并明确披露。
- **降级显式**：无 Node 18+ 时报告 `core_only_degraded`，不声称完整文档抽取。
- **隐私**：默认全程本地处理、不发送遥测。唯一网络路径是用户明确调用的 `kbdd one auto`：它会把抽取后的文档片段发送到用户通过 `--base-url` 指定的 OpenAI-compatible 端点；`selftest` 只用 `127.0.0.1` 上的本地 mock 服务。

## 许可与引用

Apache License 2.0 — 见 `LICENSE` 与 `NOTICE.md`。建议署名：

```text
Based on kb-dd-distill by lachowkinman-bot — https://github.com/lachowkinman-bot/kb-dd-distill (Apache-2.0)
```
