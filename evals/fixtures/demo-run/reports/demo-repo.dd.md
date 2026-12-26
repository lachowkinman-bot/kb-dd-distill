# Demo Repo · 尽调报告

## 1. 执行摘要

Demo Repo 是一个合成测试仓库，许可证原文为 MIT（C-DEMO-004），清单声明版本 0.1.0（C-DEMO-005）；静态扫描发现 subprocess 信号，但只作线索记录（C-DEMO-006）。真实使用与维护活跃度未核验（C-DEMO-007）。来源级结论：GREEN；复用边界：ADAPT（仅合成样例）。

## 2. 来源与快照状态

- 来源：`repo/demo-repo.zip`；规范代表为去重后的唯一归档。
- 状态：只读静态画像，未执行代码。

## 3. 断言级裁决表

| claim_id | 断言 | 裁决 | 置信度 | 证据 |
|---|---|---|---|---|
| C-DEMO-004 | 采用 MIT 许可证 | supported | high | `demo-repo-main/LICENSE#L1-L5` |
| C-DEMO-005 | 版本 0.1.0，许可证 MIT | supported | high | `demo-repo-main/pyproject.toml#L1-L6` |
| C-DEMO-006 | 存在 subprocess 静态信号 | supported | medium | `src/demo_app/app.py#L1-L6` + 仓库画像 |
| C-DEMO-007 | 真实下载与活跃度未核验 | unverifiable | high | 无网络证据 |

## 4. 交叉验证与复算

- 许可证：LICENSE 正文与 pyproject.toml 声明一致（MIT）。
- 静态信号：源码出现 `subprocess.run`，仅作为需人工复核的信号，不推导恶意结论。

## 5. 复用评估与风险旗标

- 复用边界：ADAPT（合成样例仅用于自检）。
- 风险：仅快照，不含提交历史；subprocess 信号需要结合上下文判断，样例不执行。

## 6. 待补证与未决清单

- C-DEMO-007：若用于真实选型，需补充仓库活跃度、下载量与维护者信息。

## 7. 自检评分

- 4 条断言全部登记；3 条有定位证据；1 条未核验如实说明。
- 结论：golden fixture PASS。
