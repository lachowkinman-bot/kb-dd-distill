# 路由、分级与去重规则

## 1. 素材 lane

| lane | 含义 | 默认动作 |
|---|---|---|
| `repo` | 含代码/清单/README 的源码归档 | 静态画像 → 仓库深审 |
| `doc` | Markdown/TXT/HTML 等方法说明或文章 | 文档抽取 → 断言深审 |
| `book` / `report` | 电子书、白皮书、研究报告 | 登记；P2 以后按需深审；R1 默认脱敏 |
| `derived` | 已有尽调报告、课程、技能包、数据表 | 方法学复核；不重做原始深审 |
| `asset` | 图片、卡片、视频、字体 | 只登记来源与权利，不深读 |
| `cache` / `repo_mirror` | `.body/.etag`、`repo_content`、`audit/evidence`、`_extracted` 等 | 归档，不进入深审 |
| `installer` | `.exe/.dmg/.apk/.msi` 等 | 标记 `binary_not_executed`，不执行 |
| `restricted` | 绕过、代理工具等 R2 名称线索 | 只登记，不解析、不蒸馏 |
| `duplicate` | 与规范代表字节级重复 | 记录 `duplicate_of`，不重复处理 |
| `support` | 其他代码/数据/杂项 | 归档，后续按需 |

## 2. tier 与 route

- **P0**：本轮示范范围（深审归档、深审文档、已有成果复核文件）。
- **P1**：下一批优先候选（例如高价值报告、重要仓库）；triage 可按启发式给出，第一轮默认不深审。
- **P2**：登记备查。
- **ARCHIVE**：只保留清单、不进入内容阅读。
- **P1/P2 不能冒充已深审**；覆盖度陈述必须区分“已登记”“已深审”“已蒸馏”。

route 枚举：

- `repo_dd`、`document_dd`、`output_review`：可进入本轮深审。
- `document_dd_later`：R1/R0 登记，留待后续批次。
- `archive_only`、`blocked_execution`、`blocked`：不深审。

## 3. pilot_scope.json

```json
{
  "theme": "主题名称",
  "deep_dd": {
    "archive_matchers": [{"match": "path/to/repo.zip", "reason": "..."}],
    "doc_matchers": [{"match": "path/to/doc.md", "reason": "..."}]
  },
  "output_review": [
    {"id": "OR-01", "label": "已有成果名称", "paths": ["path/to/report.md", "path/to/dir/**"]}
  ]
}
```

- matcher 按 fnmatch 匹配相对路径或文件名；`dir/**` 匹配整个目录前缀。
- 匹配必须落在去重后的规范代表上；重复副本不会被选为 deep_dd。
- 任一 matcher 无命中、或 output_review 组无命中，`triage` 返回非零。
- `pilot_sources.json` 记录解析后的 source_id 清单，后续 extract 只读取该文件。

## 4. 去重规则

1. **字节级重复**：按 SHA-256 分组，所有副本登记。
2. **内容级重复归档**：去掉公共根前缀后，按 `(相对路径, 大小, CRC)` 排序计算指纹；根目录名不同但内容相同的 zip 归为一组。
3. **规范代表选择顺序**：
   - 匹配 pilot matcher 的成员优先；
   - 无 `(2)`、`副本`、`copy` 等副本后缀优先；
   - 路径更短、字典序更小者优先。
4. 不做模糊相似度自动合并；名称相近但内容指纹不同者分别保留并标注版本差异。

## 5. 任务分级（T0–T3）

| 级别 | 输入 | 动作 | 预算与停止条件 |
|---|---|---|---|
| T0 | 任意环境 | `doctor`、`selftest` | 秒级；blocking 即停 |
| T1 | 根目录 + `pilot_scope.json` | `inventory` → `triage` | 确定性、零 LLM 必填；未命中 matcher 即停 |
| T2 | 单个 pilot 素材 | `extract` → 报告/断言 → `dd-check` | 只读深审；证据不足即降级为 `unverifiable` |
| T3 | T2 产物 + 方法论原子 | 主题 Skill → `skill-check` → `eval` → `finalize` | 任一闸门失败即停；不得带病 finalize |

## 6. 权利等级分诊

- R0：开放许可（MIT/Apache-2.0/BSD 等，需 LICENSE 证据）、公版、用户自产。
- R1：第三方版权作品或权属不明；允许本机尽调与 L2 脱敏提炼，默认需要脱敏，不直接引用长文。
- R2：绕过/恶意/隐私高危/违法线索；只登记风险，不解析、不蒸馏。
- 缓存/镜像只标注快照属性，不因登记而获得任何再分发权。
