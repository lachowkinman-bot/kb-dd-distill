# 内容尽调规则

## 1. 三类深审对象

### 1.1 文档 / 报告 / 书

核对：来源与作者权威性、发布与访问时间、主张—证据链、数字与分母、时间线一致性、利益冲突或立场、时效、权利状态、可复用边界。书籍与受限文档只输出抽象方法与短引文；不得逐章替代原书。

### 1.2 仓库 / 插件 / 源码包

只做离线、静态、只读画像：

1. 快照身份：SHA-256、文件数、根前缀、ZIP 条目时间（仅元数据，不等于提交时间）。
2. 许可：读 LICENSE/COPYING 原文分类；与 package/pyproject/setup 声明交叉核对。
3. 清单与安装钩子：`preinstall/install/postinstall/prepare`、依赖规模；钩子只记录命令摘要。
4. 静态信号：远程脚本管道执行、PowerShell 编码命令、动态 `eval/exec`、子进程调用、base64 解码。**命中不等于恶意**，必须写“线索，需人工结合上下文”。
5. 外部域名：README 与清单中的外链域名计数，仅作数据流向线索。
6. 结构：测试、文档、CI、二进制文件、最大文件。
7. 不能从快照确认的：提交活跃度、贡献者集中度、Stars/下载真实使用、历史漏洞、运行时行为。统一写 `unverifiable` 或列为限制。

### 1.3 已有成果

只做方法学复核：

- 声明的覆盖度/分母是否可对账；
- 结论是否带可定位证据；
- 闸门/评测是否给出可复跑命令与原始结果；
- 未执行、未验证项是否如实披露；
- 不重做其原始深审，不把其结论直接当一手证据。

## 2. 裁决枚举

| 层级 | 枚举 | 含义 |
|---|---|---|
| 来源级 | `GREEN` | 来源、权利与证据链清楚，可进入推荐或复用 |
| 来源级 | `YELLOW` | 有条件可用：需要脱敏、补证、限定场景或适配 |
| 来源级 | `RED` | 不推荐、不可复用或仅作风险登记 |
| 复用边界 | `DIRECT` | 可直接采用/蒸馏（仍须保留署名） |
| 复用边界 | `ADAPT` | 需改写、去依赖或限定场景 |
| 复用边界 | `REFERENCE_ONLY` | 只作参考或 L2 脱敏方法来源，代码/原文不并入 |
| 复用边界 | `BLOCKED` | 不解析、不蒸馏 |
| 断言级 | `supported` | 有充分可定位证据支持 |
| 断言级 | `partly_supported` | 部分成立或需限定条件 |
| 断言级 | `unsupported` | 证据反驳或与事实不符 |
| 断言级 | `unverifiable` | 当前无法验证，必须写明缺什么 |
| 断言级 | `not_applicable` | 观点/价值判断/推测，不做真假裁决 |

置信度只用 `high / medium / low`，并写一句理由或在 notes 中说明。

## 3. 断言台账字段

`reports/<slug>.claims.jsonl` 每行一个 JSON：

- `claim_id`：`C-<SLUG>-NNN`，全局唯一，必须出现在对应报告正文。
- `source_id`：`registry/sources.jsonl` 中的 ID；跨来源汇总可用 `RUN-LEVEL`。
- `claim`：可判真假的单句，不写复合长段。
- `claim_type`：`fact / number / date / causal / value / definition / license / security / coverage / other`。
- `verdict`、`confidence`、`evidence`、`notes`。
- 决定性裁决没有 evidence → dd-check 失败。
- `unverifiable / not_applicable` 必须写 notes 解释原因。

## 4. 证据对象

- 本地文件：`{"kind":"local_file","path":"相对根目录/文件.md","lines":"12-20","note":"..."}`；路径不得逃出根目录；行号必须存在。
- 归档条目：`{"kind":"archive_entry","path":"repo.zip","entry":"root/README.md","lines":"1-30","note":"..."}`；zip 与条目必须存在；行号不得超过条目行数。
- 网络材料：`{"kind":"url":"https://...","accessed_at":"ISO 时间","note":"...","quote":"可选，≤80 汉字/50 英文词"}`；没有实际访问就不得使用。
- 登记表：`{"kind":"registry","path":"registry/sources.jsonl","id":"I-..."}`。
- 运行产物：`{"kind":"run_artifact","path":"work/repo_profiles/I-....json"}`；仅用于确定性画像/统计等聚合证据。

## 5. 报告固定 7 段

`reports/<slug>.dd.md` 必须含以下二级标题（编号与关键词都要匹配）：

1. `## 1. 执行摘要`
2. `## 2. 来源与快照状态`
3. `## 3. 断言级裁决表`
4. `## 4. 交叉验证与复算`
5. `## 5. 复用评估与风险旗标`
6. `## 6. 待补证与未决清单`
7. `## 7. 自检评分`

执行摘要开头给出：来源级结论（GREEN/YELLOW/RED）、复用边界（DIRECT/ADAPT/REFERENCE_ONLY/BLOCKED）、一句限制说明。

## 6. 复算与交叉验证

- 比例、增长率、覆盖率必须写明分子、分母与口径；分母不一致时不得直接比较。
- 数字结论至少两个来源或一次独立重算；不能重算就降级为 `partly_supported` 或 `unverifiable`。
- 许可证：LICENSE 原文优先于元数据字段；二者不一致时标 `YELLOW` 并写冲突。
- 仓库快照与 README 自述不一致时，以可核验的文件事实为准，并记录叙事与事实的差距。

## 7. 红旗与停止条件

- 无许可证/GPL/AGPL 且计划复用代码：停止代码借用，仅可借鉴抽象方法并标 `REFERENCE_ONLY`。
- R2 或绕过工具：只登记，不分析。
- 发现无法定位来源的“决定性结论”：改写为待补证，不带入 Skill。
- 深审工作量超出范围：缩小 pilot，明确声明未覆盖项，不用摘要冒充深审。
