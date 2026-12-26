# 产物契约

所有 JSON 使用 UTF-8、`ensure_ascii=false`、两空格缩进；JSONL 每行一个 JSON 对象；相对路径统一使用 `/`。

## 1. inventory/

### items.jsonl

`item_id`（`I-` + rel_path sha1 前 12 位）、`rel_path`、`name`、`ext`、`size`、`sha256`、`mtime_ns`、`top_bucket`、`kind_raw`、`path_flags`、`is_symlink`。

### summary.json

`schema_version`、`root`、`scanned_at`、`files_total`、`bytes_total`、`hashed_files`、`errors`、`excluded_dirs`、`by_kind_raw`、`by_bucket`、`archives`、`duplicates`、`inventory_digest`、`tree_lite_digest`。

### archive_manifest.jsonl

每个 zip 一行：`archive_item_id`、`rel_path`、`sha256`、`entry_count`、`file_count`、`uncompressed_bytes`、`compressed_bytes`、`root_prefix`、`license_files`、`license_class`、`has_manifest`、`has_readme`、`fingerprint`、`traversal_entries`、`symlink_entries`、`encrypted_entries`、`error`。

### 其他

- `archive_entries.jsonl`：`archive_item_id`、`archive_rel_path`、`entry`、`size`、`compressed_size`、`crc`、`date_time`、`flags`。
- `duplicates_exact.json`：`groups[{sha256,size,count,items,paths}]`。
- `duplicates_archives.json`：`groups[{archive_fingerprint,count,items,paths,file_count,license_class}]`。
- `coverage.md`：人类可读覆盖度报告。

## 2. registry/

### sources.jsonl

`source_id`、`item_id`、`rel_path`、`name`、`ext`、`size`、`sha256`、`kind_raw`、`lane`、`tier`、`route`、`rights_level`、`rights_basis`、`distill_allowed`、`desensitize_required`、`risk_flags`、`pilot_role`、`review_group`、`duplicate_of`、`archive`。

### route_plan.json

`theme`、`total_sources`、`by_route`、`by_tier`、`by_lane`、`by_rights`、`risk_flags`、`pilot`、`unmatched`。

### pilot_sources.json

`theme`、`deep_dd_archives`、`deep_dd_docs`、`output_review`、`unmatched`；元素为 sources 行的子集。

### risk_register.md / route_plan.md

人类可读摘要；至少列出 R2 项与来源渠道敏感的 R1 电子书。

## 3. reports/

- `<slug>.claims.jsonl`：字段见 `schemas/claim_ledger.schema.json` 与 `references/due-diligence-rules.md`。
- `<slug>.dd.md`：固定 7 段，必须包含所有 claim_id。

## 4. reuse/

- `method_atoms.jsonl`：字段见 `schemas/method_atom.schema.json`。
- `reuse_cards/<slug>.md`：来源摘要、可用方法、限制、权利/复用边界、关联 method_id 与 claim_id。
- `<theme>-method-playbook.md`：按阶段组织的方法手册，是主题 Skill 的来源底稿。

## 5. work/

- `extracted/<source_id>/source.txt`、`manifest.json`（Node 抽取器产物，降级时 `degraded=true`）。
- `repo_profiles/<source_id>.json/.md`：仓库静态画像。
- `grounding/<skill>.json`：`schema_version`、`skill`、`method_ids`、`excluded_from_distribution: true`、`note`。
- `grounding/r1_sources/`（可选）：用于重合检测的 R1 文本；绝不进入技能包或分发包。
- `extract_summary.json`：抽取汇总。

## 6. skills/

- `<skill>/`：主题 Skill 源目录。
- `<skill>.zip`：可分发压缩包；不得含 `work/`、grounding、原文、受限素材。
- 技能门禁写入 `review/gates/skill_gate_<skill>.json`，含 `pass`、`package_digest`、`stats.methods_referenced`、三子闸门结果。

## 7. graph/

- `nodes.jsonl`：`{id,type,label,...}`，type 为 source/claim/method/skill。
- `edges.jsonl`：`{from,to,type}`，type 为 has_claim/supports_method/in_skill。
- `index.md`：统计与方法→Skill 映射表。

## 8. review/

- `env_lock.json`：doctor 输出。
- `gates/dd_gate.json`、`gates/skill_gate_<skill>.json`、`gates/eval_gate.json`。
- `ab_eval.json`：`status`（completed/self_eval/pending）、`evaluator`、`disclosure`、`rubric`、`cases[{case_id,prompt,baseline,with_skill,winner}]`、`summary`。
- `review_packet.json/.md`：环境、覆盖、范围、交付物摘要、闸门结果、已知风险、未决项、复跑命令、pass/errors。
- `handoff.md`：接手入口、状态、下一步、未决项。
- `retrospective.md`：失败样本与回归化记录。
- `known_risks.json`、`registry/open_items.json`（可选输入）：`{"items":[...]}`，finalize 会并入复核包。

## 9. 版本与兼容

- `schema_version` 目前为 `1.0`。
- 新增字段必须向后兼容；删除或改义字段需提升版本并在 `review_packet.md` 写入迁移说明。
