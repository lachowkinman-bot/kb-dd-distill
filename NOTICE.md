# NOTICE

**kb-dd-distill** — 自包含知识库内容尽调、方法论萃取与蒸馏流水线
Copyright 2026 kb-dd-distill contributors

本作品依 **Apache License, Version 2.0** 授权，全文见同目录 `LICENSE`。

## 上游方法与署名

本作品吸收并重写了以下四个公开作品的工作流、规则与契约（均为 Apache-2.0，作者 **lachowkinman-bot / WenMoo**）：

- Based on **longform-to-skill** by lachowkinman-bot — https://github.com/lachowkinman-bot/longform-to-skill （基线 v1.4.7；`lib/extract-text.mjs` 为该仓库零依赖文档抽取器的吸收内嵌版本，保留原文件头部与许可）
- Based on **github-oss-dd** by lachowkinman-bot — https://github.com/lachowkinman-bot/github-oss-dd （基线 v1.6.0；吸收其证据化仓库尽调、任务路由、确定性本地审计与复核包契约）
- Based on **wechat-clipping-dd** by lachowkinman-bot — https://github.com/lachowkinman-bot/wechat-clipping-dd （基线 v0.3.2；吸收其断点队列、主张级三轴尽调、复用资产卡、知识图谱与方法论）
- Based on **twitter-longform-dd** by lachowkinman-bot — https://github.com/lachowkinman-bot/twitter-longform-dd （基线 v2.4.0；吸收其溯源断言、分母重算、覆盖度诚实、总体验收与再冻结纪律）

四个上游仓库的 NOTICE 全文保留在 `licenses/`：

- `licenses/NOTICE-longform-to-skill.txt`
- `licenses/NOTICE-github-oss-dd.txt`
- `licenses/NOTICE-wechat-clipping-dd.txt`
- `licenses/NOTICE-twitter-longform-dd.txt`

除 `lib/extract-text.mjs` 外，`kbdd/`、`install.py`、`schemas/`、`references/`、`assets/`、`evals/` 与 `examples/` 为本作品新写。非作者本人分发、改编或商用本作品时，须保留本 NOTICE、`LICENSE` 及上述上游署名与链接，不得移除或改写署名信息。

## v1.2 设计与协议来源（择优吸收，不整体 vendoring）

以下项目用于 v1.2 的设计/算法语义吸收（标准库重写，未复制其源文件；其余项目仅作方法论参考）：

- **Cangjie-Skill** by kangarooking — https://github.com/kangarooking/cangjie-skill — MIT；Capability Bundle / capability schema 字段语义、输出/触发评测算法语义。
- **sybil-solutions/skill-distill** by Sybil Solutions — https://github.com/sybil-solutions/skill-distill — MIT；教师–学生 acceptance/checks 协议。
- **Nuwa-Skill** by alchaincyf — https://github.com/alchaincyf/nuwa-skill — MIT；独立保真评分卡、封存题与结构检查思路。
- **COLLEAGUE.SKILL / Distilly** by titanwings — https://github.com/titanwings/colleague-skill — MIT；版本归档/回滚与能力+行为双轨字段思路。
- **Teacher-to-Skills** by JuneYaooo — https://github.com/JuneYaooo/teacher-to-skills — Apache-2.0；mastery/graduation 政策。
- **xskill** by SkillNerds — https://github.com/SkillNerds/xskill — MIT；轨迹原子与反馈晋级思路。
- **AREX-Skill** by VectorSpaceLab — https://github.com/VectorSpaceLab/AREX-Skill — Apache-2.0；repo capability 结构与能力族索引。
- **SkillAlchemy** by agentsope — https://github.com/agentsope/SkillAlchemy — MIT；quick/standard/deep 深度分层思路。
- **skill-distillation（SkillHub 方法论）** — `(C, π, T, R)` 契约与 L1/L2 可蒸馏精度；**pydstl**（未检出 LICENSE，仅借 API 设计）；**skillrl**（仅参考，不作依赖）。

这些项目的版权归各自作者所有；本条登记用于署名与溯源，不代表其作者为本作品背书。如后续直接适配任何上游代码文件，将同时保留对应 LICENSE 全文与文件头声明。

## 内容边界

- 本包不包含任何上游长文、电子书正文、真实剪藏、图片或受限摘录；`examples/demo-corpus/` 与 `evals/fixtures/` 均为合成夹具。
- 运行 `kb-dd-distill` 产生的报告、复用卡、方法论原子与主题 Skill 只包含原创分析、抽象规则与必要短引文；带原文位置的 grounding 台账只保留在运行区 `work/grounding/`，不随技能包分发。
- 版权脱敏只约束表达层，不改变原始素材权属，不构成法律许可或法律意见。
