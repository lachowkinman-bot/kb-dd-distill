# 上游基线：吸收了什么、重写了什么

核对日期：2026-12-26。四个参考仓库均由 lachowkinman-bot（WenMoo）以 Apache-2.0 发布；完整 NOTICE 存于 `licenses/`。

| 上游 | 基线版本 | 吸收的原则/机制 | 本包中的落点 |
|---|---|---|---|
| longform-to-skill | v1.4.7（本地副本） | 内容类型路由、状态机而非摘要、零依赖抽取、三道确定性闸门、A/B 双盲、复盘回归 | `lib/extract-text.mjs` 直接内嵌；`references/distillation-protocol.md`、`evaluation-protocol.md`、`kbdd/skillcheck.py`、`kbdd/evalcmd.py` |
| github-oss-dd | v1.6.0 | 只读快照、证据化仓库尽调、许可证分区、任务分级、确定性本地自审、复核包契约 | `kbdd/repoprobe.py`、`triage.py`、`finalize.py`、`references/routing-and-tiers.md` |
| wechat-clipping-dd | v0.3.2 | 本地 Markdown 队列、主张级三轴尽调、证据登记、复用资产卡、知识图谱、可续跑与交接 | `ddcheck.py`、`method_atoms`、`graph`、`review_packet` 与四类台账 |
| twitter-longform-dd | v2.4.0 | 断言溯源、分母重算、重复与覆盖度诚实、总体复核、再冻结与自评口径 | 断言裁决枚举、证据对象、覆盖度对账、`tree_lite_digest` 只读校验、`evalcmd.py` |

## 新写部分

- 统一 CLI `kbdd` 与 S0–S7 状态机（Python 标准库）。
- 混合语料盘点：全量文件指纹、zip 中央目录与条目清单、许可证识别、精确重复与归档指纹去重、pilot matcher 规范代表选择。
- 权利分级（R0/R1/R2）与 L2 版权脱敏闸门：引用预算、CJK 20 字 / 英文 12 词重合检测、白名单、包卫生。
- 仓库静态画像：许可/README/清单/安装钩子/静态信号/外部域名/文件结构，不执行代码。
- 方法原子 → 主题 Skill → 外部 grounding → 图谱 → 复核包的完整契约。
- 离线 `selftest` 34 个用例与合成 demo 语料；目标机安装验证。
- 单源快速通道 `kbdd one`（`prepare` / `build` / `auto` / `rollback`）：一篇文章或一本书 → 一个可安装、可版本化的 Skill；模式 A（Agent 宿主）与模式 B（可选 OpenAI-compatible LLM 端点、长书 map-reduce、失败修复、A/B `not_run` 如实披露）。
- v1.2 设计吸收（按“优中选优”原则择优，不整体搬运代码）：Cangjie-Skill（MIT，13,962★）的 Capability Bundle / capability schema 字段语义与 `run_output_evals.py` / `run_trigger_evals.py` 断言/触发算法（标准库重写）；sybil-solutions/skill-distill（MIT，1,670★）的教师–学生 acceptance/checks 协议；Nuwa-Skill（MIT，41,281★）的独立保真评分卡/封存题与 quality_check 结构检查思路；COLLEAGUE.SKILL（MIT，27,429★，LICENSE 已核对）的版本归档/回滚与双轨思路；Teacher-to-Skills（Apache-2.0，504★）的 mastery/graduation 政策；xskill（MIT，133★）的轨迹原子/反馈晋级；AREX-Skill（Apache-2.0，362★）的 repo capability 结构；SkillAlchemy（MIT，535★）的 quick/standard/deep；skill-distillation 方法论的 `(C,π,T,R)` 与 L1/L2。pydstl 未检出 LICENSE 且依赖 pydantic-ai/sqlite-vec/sentence-transformers/Python≥3.12，只借 `add_evidence()`/`distill()` API 设计，不取代码/依赖；skillrl 仅参考。所有直接适配/吸收均登记于 `NOTICE.md` 与本节，新增实现用 Python 标准库。

## 明确未照搬

- 不照搬任何上游的真实语料、showcase 文章内容或示例报告。
- 不实现平台抓取、登录/付费墙绕过、网络爬虫或自动发帖。
- 不执行目标仓库代码或依赖安装，不做网络活跃度自动判定；需要时另附带 `accessed_at` 的网络证据。
- 不把四个上游合并为四套并行 CLI；只保留一套 `kbdd` 命令和一套台账。

## 许可义务

分发或商用本包时保留根目录 `LICENSE`、`NOTICE.md` 与 `licenses/` 下四份上游 NOTICE 全文，并保留 `lib/extract-text.mjs` 原文件头。对主题 Skill 的来源署名写入其 `NOTICE.md`。
