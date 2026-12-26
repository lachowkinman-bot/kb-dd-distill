# 方法论萃取与 Skill 蒸馏协议

## 0. 单源入口

当输入只有一篇文章或一个书籍文件时，优先使用 `kbdd one` 单源快速通道（`one prepare` + Agent 写 `one_spec.json` + `one build`，或 `one auto` 接 OpenAI-compatible 端点；详见 `references/single-source-distillation.md`）。单源与整库蒸馏共用同一套方法论原子、skill_files 与闸门契约；区别只是准备、报告生成与打包由 `one` 自动化，A/B 未执行时标 `not_run`。

## 1. 从素材到方法论原子

只有同时满足以下条件的知识才进入 `reuse/method_atoms.jsonl`：

- 可执行：能转化为步骤、检查项或决策规则；
- 有条件：写明何时使用、何时不使用；
- 可复用：脱离原素材的具体人名/案例仍成立；
- 可追溯：至少关联 1 条 `claim_id` 与可解析证据。

字段（JSONL，一行一个）：

- `method_id`：`M-<THEME>-NNN`；全局唯一。
- `name`、`phase`、`when_to_use`。
- `inputs`：列表。
- `steps`：有序列表，至少 2 步，动词开头。
- `decision_rules`：至少 1 条可判定规则。
- `failure_modes`：反模式/失败模式列表。
- `claim_refs`：引用的 claim_id 列表，至少 1 条且在断言台账中存在。
- `evidence`：证据对象列表，至少 1 条且可解析。
- `reuse_level`：`R0` 或 `R1_desensitized`；R1 必须是原创措辞的抽象规则。
- `skill_ids`：使用该原子的主题 Skill 名列表。

## 2. 内容类型路由

先判断素材类型，再选骨架，禁止所有素材套同一模板：

| 类型 | 识别 | 产物骨架 | 阶段切法 | 辅助脚本 |
|---|---|---|---|---|
| A 操作方法论 | 有顺序步骤与完成判据 | 分步工作流 + 决策树 + 检查清单 | 流程依赖 | 一般不配 |
| B 技术规范 | 编号层级、规范措辞、查询需求多 | 核心原则 + 分模块知识库 | 查询意图 | 宜配检索/统计脚本 |
| C 思维洞察 | 判断框架、视角审查、正反思辨 | 视角审查器 + 提问框架 + 正反案例 | 用户带来的判断 | 不配 |
| D 单篇/合集 | 线索单一、无流程 | 轻量单技能 | 场景 | 不配 |
| E 人文思想 | 命题与思辨为主 | 命题库 + 辨析表 | 命题群 | 不配 |
| F 创作技法 | 风格/结构技法密集 | 风格规范 + 模板 + 润色检查 | 技法单元 | 不配 |

混合主题多源合成时，以可执行阶段为骨架；每个阶段标注来源方法原子 ID。

## 3. 主题 Skill 骨架

```text
<theme-skill>/
  SKILL.md              # 仅 name + description frontmatter；正文 <500 行；路由 + 状态机 + 停止条件
  references/           # 每阶段一个专题文件 + 来源署名/source-attribution.md
  scripts/              # 可选：确定性、只读、stdlib 脚本
  evals/cases.json      # 黄金题与预期行为（不含受限原文）
  evals/rubric.md       # 评分维度
  NOTICE.md             # 来源方法署名与权利标记
  LICENSE               # 本技能原创内容的许可
  VERSION
```

硬约束：

- SKILL.md 只放触发描述、路线选择、阶段状态机、门禁与停止条件；细节放 references。
- 至少引用 3 个 `M-...` 方法原子；正文与引用中出现的每个 `M-...` 都必须在 `method_atoms.jsonl` 中存在。
- 不复制来源 README 的段落、标语、章节结构；用原创中文重写为行动规则。
- title/description 必须覆盖真实触发场景，不能写成泛泛的“有帮助的助手”。
- 外部 grounding 台账：`work/grounding/<skill>.json`，包含 `skill`、`method_ids`、`excluded_from_distribution: true`，不进入技能包。
- 若附脚本：只读、stdlib/Node 内置模块、有输入/输出/退出码说明，并由 selftest 至少做一次冒烟运行。

## 4. 蒸馏步骤

1. 列出主题候选素材与已有成果；确定本轮 P0 范围与不处理项。
2. 读完深审报告与断言台账，按阶段聚类方法原子。
3. 写 `reuse/method_atoms.jsonl`，先跑 `dd-check` 确认所有原子证据有效。
4. 写 `reuse/reuse_cards/<slug>.md`：能复用什么、怎么用、限制、权利等级、关联方法原子。
5. 写主题方法手册 `reuse/<theme>-method-playbook.md`，再压缩为 Skill：SKILL.md 只保留状态机与门禁。
6. 放外部 grounding，跑 `skill-check --profile theme --run <RUN>`。
7. 写 `review/ab_eval.json` 并跑 `eval`；未实际盲评就如实写 `self_eval` 与披露，不得冒充独立评审。
8. 打包 zip 并让 `finalize` 记录摘要。

## 5. A/B 协议

- 设计至少 3 个（推荐 6–10 个）贴近真实触发场景的测试题，覆盖不同阶段与易错边界。
- 对照组：仅给模型用户原始问题与必要背景，不给 Skill；实验组：同背景 + 安装主题 Skill。
- 评分维度示例：路线选择、行动可执行性、证据/限制披露、停止条件、权利与安全边界、篇幅效率。
- 盲评：评分者不知道回答来自哪组；无法隔离时只能标 `self_eval` 并在 `disclosure` 说明。
- 记录：`status`、`evaluator`、`disclosure`、`rubric`、逐题 `baseline`/`with_skill` 分数、`winner`、`summary`。
- 不篡改样本、不把 `pending` 改写成通过；失败案例保留并进入复盘/回归题。

## 6. 常见失败模式

- 把摘要当 Skill：只有要点没有状态机、决策规则与完成判据。
- 多源拼贴：阶段之间互相矛盾，没有来源映射与裁决。
- 引用泄漏：为了“更有说服力”复制原文段落或逐章改写。
- 假可执行：脚本不能运行，或依赖目标机不存在的第三方包。
- 自评冒充实测：只有主观描述，没有样例、评分与原始输出。
