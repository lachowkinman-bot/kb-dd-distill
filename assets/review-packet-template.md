# 复核包（Review Packet）

- 生成时间：【时间】
- 工具版本：【kb-dd-distill 版本】
- 主题：【主题】
- 自审结论：【PASS / FAIL】
- 评审标签：确定性自审 + 可复跑评测；未达独立第三方审计强度

## 1. 覆盖与只读校验

- 库存文件数 / 体积：【N / 大小】
- 登记条数：【N】
- 整库指纹 / 源目录只读校验：【digest / 通过或失败】
- 分级与路由计数：【JSON 或表】

## 2. 交付物摘要

| 类型 | 名称 | SHA-256 |
|---|---|---|
| source_skill_dir | kb-dd-distill | 【摘要】 |
| skill_dir / skill_zip | 【主题 Skill】 | 【摘要】 |

- 深审报告：【N】份；断言：【N】条；方法论原子：【N】个；图谱节点/边：【N/N】

## 3. 闸门结果

| 闸门 | 结果 | 关键指标 |
|---|---|---|
| dd | 【PASS/FAIL】 | claims / method_atoms |
| skill:kb-dd-distill | 【PASS/FAIL】 | lint / ground / rights |
| skill:【theme】 | 【PASS/FAIL】 | methods / overlap |
| eval | 【PASS/FAIL】 | selftest / A/B 状态与案例数 |

## 4. 已知风险

- 【来源与权利限制】
- 【快照/未联网/未执行代码限制】
- 【复现承诺边界：措辞不逐字，闸门与摘要可复现】
- 【A/B 评审口径】

## 5. 未决项与下一步

- 【编号 / 内容 / 责任方 / 状态】

## 6. 复跑命令

```bash
python kbdd.py doctor --json
python kbdd.py selftest --full
python kbdd.py finalize --run <RUN_DIR>
```
