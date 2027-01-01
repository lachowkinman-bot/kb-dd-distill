# 评测、闸门与复现协议

## 1. 四道闸门

| 闸门 | 命令 | 通过条件 |
|---|---|---|
| dd | `python kbdd.py dd-check --run <RUN>` | 所有 claims 字段合法、决定性断言有可解析证据、claim_id 出现在报告、7 段齐全、方法原子有效 |
| skill (lint) | `python kbdd.py skill-check --skill <DIR> [--run <RUN>]` | frontmatter 仅 name/description、名字匹配目录、正文 ≤500 行、本地链接有效、Python/JS 可编译、无占位标记、无缓存/泄漏文件、NOTICE/LICENSE 必备 |
| skill (ground) | 同上，`--profile theme --run <RUN>` | ≥3 个方法 ID 被引用且都在 method_atoms 中；`work/grounding/<skill>.json` 存在、`excluded_from_distribution=true`、方法 ID 全部覆盖、证据可解析 |
| skill (rights) | 同上，可选 `--r1-dir <DIR>` | 无 copyleft 代码标记；引用块预算合规；与 R1 文本无 ≥20 汉字/≥12 英文词的连续重合；无禁止文件 |
| eval | `python kbdd.py eval --run <RUN>` | 离线 `selftest --full` 通过；dd gate 与所有 skill gates 通过（至少包含 kb-dd-distill 与一个主题 Skill）；`review/ab_eval.json` 至少 3 例且状态为 completed 或如实披露的 self_eval；仅当运行区 `one.json` 的 `mode=single_source` 时，额外允许如实披露的 `not_run`（单源未做 A/B） |

`one build` 默认会执行 `eval` 的离线自检；若外层正在跑 `selftest`（环境变量 `KBDD_IN_SELFTEST=1`）或显式传 `--skip-eval-selftest`，内层 eval 自动跳过 selftest 以免递归，并在 `eval_gate.json` 标 `skipped=true`。`pending` 在任何模式下都不被接受。

`finalize` 还要求 `review/gates/eval_gate.json` 已存在且通过；否则拒绝生成“通过”的复核包。

## 2. 离线 selftest（打包内建）

实现：`evals/run_evals.py`，入口 `python kbdd.py selftest --full --json`。每个用例在临时目录复制合成语料，不访问网络、不读取真实知识库。

覆盖：
- T01 doctor 契约；T02 inventory 计数/归档/去重/排除/只读；T03 triage 路由/权利/重复规范化；T04 文档抽取 + 仓库静态画像；T05–T08 dd-check 黄金通过及三类 fail（无证据、证据不解析、缺段）；T09–T14 skill-check 黄金通过、lint fail、R1 重合 fail、超长引文 fail、二进制泄漏 fail、源码包通过；T15–T17 eval 黄金通过、pending A/B 被拒；T16 finalize 图谱/复核包/只读校验与包摘要一致；T18 install.py 安装干净副本、安装后 doctor 可用且忽略克隆仓库 `.git/`；T19 零第三方依赖；T20 包卫生（无 `__pycache__`/`.pyc`）。
- 单源快速通道（T21–T26）：T21 模式 A `one prepare` → Agent 风格 `one_spec.json` → `one build` 全闸门与 zip；T22 模式 B `one auto` 直连本地 mock OpenAI-compatible 端点（单次调用，检查 Authorization/model/不泄漏 key）；T23 R1 逐字重合的 Skill 在 `one build` 被 rights 拦截；T24 长文强制进入 map-reduce（2 个 map 段 + 1 次 final）并通过；T25 不支持的文件类型与缺失 API key 干净报错；T26 首次规格闸门失败触发一次 LLM 修复并最终通过。selftest 自身不访问外部网络，mock 端点只监听 `127.0.0.1` 随机端口。
- v1.2 契约与安全（T27–T34）：T27 缺失 `contract.pi` 被 contract 闸门拦截；T28 假 `sk-` token 被 secret/PII 闸门拦截且不回显；T29 legacy v1 规格通过但封顶 `gates-only`；T30 quick 深度封顶 `gates-only`、外发端点需 `--allow-external-send`、R0 需 `--license-note`；T31 `--bump-version`+反馈归档历史、`rollback` 恢复旧 zip/manifest 与摘要；T32 合法 `independent_review`+`usage_eval` 达 `usage-verified`；T33 `--max-calls 1` 阻止继续 map 调用；T34 不可信来源被标签隔离且注入文本不进 Skill。共 34 项。

判定：全部用例 PASS 才返回 0；JSON 输出含 `summary.total/pass/fail` 与逐例 `cases`。

## 3. 运行时与降级

- `doctor` 给出 `tier=full | core_only_degraded | blocked`。
- Python ≥3.9 为核心硬要求；Node ≥18 + `lib/extract-text.mjs` 为完整文档抽取要求。
- `selftest --full` 在 Node 可用时要求文档抽取引擎为 `node_extract_text`；无 Node 时允许 `python_text_fallback`，但 doctor 必须标 degraded。
- `pdftotext`/`tesseract` 为可选；缺失不阻断，扫描版 PDF 只做元数据登记。

## 4. 复现承诺

同一版本、同一输入、同一运行时下可复现：

- 文件清单、SHA-256、去重分组、归档指纹、`inventory_digest`、`tree_lite_digest`；
- triage 分级/路由/权利旗标与 pilot 解析结果；
- dd/skill/eval gates 的通过/失败与错误类型；
- 交付目录结构、方法 ID 映射、图谱边关系、复核包中的摘要与命令；
- selftest 34 个用例的通过状态（其中 T22/T24/T26 的 LLM 端点由本地 mock 服务替代，不依赖外部网络或真实 key）。
- 质量标签阶梯：`candidate → gates-only → self-evaluated → verified → usage-verified`；v1.2.0 正式稳定版还必须完成 `review/acceptance_protocol.md` 的真实端点 + 独立评审/人工抽检，否则只能发布 `-rc` / engineering preview。

不承诺逐字复现：Agent 生成的报告文字、方法原子措辞与主题 Skill 正文。质量由四道闸门与 golden/fail 用例约束。

## 5. 评审强度标签

| 标签 | 条件 |
|---|---|
| 自审（确定性） | dd-check + skill-check + selftest 通过；无独立评审；A/B 若为自评须写明 |
| 独立评审（可选加强） | 另由未参与生成的评审者/模型在隔离上下文完成盲评，并把原始记录与摘要纳入复核包 |

不得把自审写成“第三方审计”；不得把 `pending` 写成通过；不得删除失败用例来通过 eval。

## 6. 目标机复现验收步骤

1. 把 `kb-dd-distill/` 复制到目标机或解压源码包。
2. `python install.py --target <技能根目录>`：默认复制到 `<target>/kb-dd-distill`，运行 doctor 与 `selftest --full`，全部通过才返回 0。
3. 在安装目录运行 `python kbdd.py doctor --json` 与 `python kbdd.py selftest --full --json`，核对 `blocking=false`、`summary.fail=0`。
4. 用真实语料重跑 `inventory → triage → dd-check → skill-check → eval → finalize`，对比 `review/review_packet.md` 中的摘要与已知风险。
5. 保留目标机 `env_lock.json`；若运行时版本不同，记录差异并在质量声明中限定。

## 7. 复盘与回归

- 每次真实运行后写 `review/retrospective.md`：失败样本、根因、修复、可回归化条目。
- 修复必须补一个 golden 或 fail 用例到 `evals/`；不得只改文档。
- 已知限制（快照无 git 历史、未联网、未执行目标代码、无法律意见）必须继续在复核包中披露。
