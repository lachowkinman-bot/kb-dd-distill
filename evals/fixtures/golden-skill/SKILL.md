---
name: golden-skill
description: 合成黄金测试技能，用于验证 kb-dd-distill 的四道闸门与离线自检链路，不用于真实任务。
---

# Golden Skill

这是用于离线自检的合成技能。按状态机执行并在每一步留下证据。

## 使用步骤

1. 盘点素材（M-DEMO-001）。
2. 为结论附上可定位证据（M-DEMO-002）。
3. 核对许可证原文（M-DEMO-003）。

详细规则见 [playbook](references/playbook.md)，辅助脚本见 [helper.py](scripts/helper.py)。

## 停止条件

缺少证据时停止裁决并写入待补证清单。
