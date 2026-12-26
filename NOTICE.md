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

## 内容边界

- 本包不包含任何上游长文、电子书正文、真实剪藏、图片或受限摘录；`examples/demo-corpus/` 与 `evals/fixtures/` 均为合成夹具。
- 运行 `kb-dd-distill` 产生的报告、复用卡、方法论原子与主题 Skill 只包含原创分析、抽象规则与必要短引文；带原文位置的 grounding 台账只保留在运行区 `work/grounding/`，不随技能包分发。
- 版权脱敏只约束表达层，不改变原始素材权属，不构成法律许可或法律意见。
