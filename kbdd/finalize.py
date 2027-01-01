# -*- coding: utf-8 -*-
"""Build knowledge index graph, coverage reconciliation, review packet and handoff."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from .common import (
    atomic_write_text, dump_json, ensure_utf8_stdout, human_bytes, load_json, now_iso,
    read_jsonl, sha256_file, write_jsonl, read_version,
)


def _lite_digest(root: Path, items):
    h = hashlib.sha256()
    for it in sorted(items, key=lambda x: x["rel_path"]):
        p = root / it["rel_path"]
        try:
            st = p.lstat()
            size, mtime_ns = int(st.st_size), int(st.st_mtime_ns)
        except OSError:
            size, mtime_ns = -1, -1
        h.update(f"{it['rel_path']}|{size}|{mtime_ns}\n".encode("utf-8"))
    return h.hexdigest()


def _skill_dir_digest(d: Path):
    parts = []
    count = 0
    for p in sorted(d.rglob("*")):
        if p.is_file():
            rp = p.relative_to(d)
            if ".git" in rp.parts:
                continue
            rel = rp.as_posix()
            parts.append(f"{rel}|{sha256_file(p)}")
            count += 1
    return hashlib.sha256("\n".join(sorted(parts)).encode("utf-8")).hexdigest(), count


def build_graph(run_dir: Path, pilot: dict, claims, methods, skill_methods):
    nodes, edges = [], []
    for r in pilot.get("deep_dd_archives", []) + pilot.get("deep_dd_docs", []) + pilot.get("output_review", []):
        nodes.append({"id": r["source_id"], "type": "source", "label": r["rel_path"], "pilot_role": r.get("pilot_role"), "lane": r.get("lane"), "tier": r.get("tier"), "rights_level": r.get("rights_level"), "route": r.get("route")})
    for c in claims:
        cid = c.get("claim_id")
        if not cid:
            continue
        nodes.append({"id": cid, "type": "claim", "label": c.get("claim", "")[:120], "verdict": c.get("verdict"), "confidence": c.get("confidence"), "source_id": c.get("source_id")})
        edges.append({"from": c.get("source_id"), "to": cid, "type": "has_claim"})
    for m in methods:
        mid = m.get("method_id")
        nodes.append({"id": mid, "type": "method", "label": m.get("name", ""), "phase": m.get("phase"), "reuse_level": m.get("reuse_level")})
        for cr in m.get("claim_refs", []) or []:
            edges.append({"from": cr, "to": mid, "type": "supports_method"})
    for skill, mids in skill_methods.items():
        nodes.append({"id": "SKILL:" + skill, "type": "skill", "label": skill})
        for mid in mids:
            edges.append({"from": mid, "to": "SKILL:" + skill, "type": "in_skill"})
    # dedupe edges
    seen, uniq = set(), []
    for e in edges:
        key = (e.get("from"), e.get("to"), e.get("type"))
        if key not in seen:
            seen.add(key)
            uniq.append(e)
    return nodes, uniq


def render_graph_md(nodes, edges, methods, skills):
    nc = Counter(n["type"] for n in nodes)
    ec = Counter(e["type"] for e in edges)
    lines = ["# 知识索引图谱（source → claim → method → skill）", "", "## 规模", "", "| 节点类型 | 数量 |", "|---|---:|"]
    lines += [f"| {k} | {v} |" for k, v in sorted(nc.items())]
    lines += ["", "| 关系 | 数量 |", "|---|---:|"]
    lines += [f"| {k} | {v} |" for k, v in sorted(ec.items())]
    lines += ["", "## 方法论原子到 Skill 的映射", "", "| Skill | 方法论原子 |", "|---|---|"]
    for s, mids in skills.items():
        lines.append(f"| {s} | {', '.join(mids) if mids else '-'} |")
    if not skills:
        lines.append("| - | - |")
    lines += ["", "## 方法论原子清单", "", "| ID | 阶段 | 名称 | 复用等级 | 关联断言 |", "|---|---|---|---|---|"]
    for m in methods:
        lines.append(f"| {m.get('method_id')} | {m.get('phase')} | {m.get('name')} | {m.get('reuse_level')} | {', '.join(m.get('claim_refs', []))} |")
    lines.append("")
    return "\n".join(lines)


def cmd_finalize(args) -> int:
    ensure_utf8_stdout()
    run_dir = Path(args.run).resolve()
    errors, warnings = [], []
    inv = load_json(run_dir / "inventory" / "summary.json")
    if not inv:
        print("ERROR: inventory summary missing")
        return 2
    root = Path(inv["root"])
    items = read_jsonl(run_dir / "inventory" / "items.jsonl")
    rows = read_jsonl(run_dir / "registry" / "sources.jsonl")
    pilot = load_json(run_dir / "registry" / "pilot_sources.json", {})
    claim_files = sorted((run_dir / "reports").glob("*.claims.jsonl"))
    claims = []
    for cf in claim_files:
        claims.extend(read_jsonl(cf))
    methods = read_jsonl(run_dir / "reuse" / "method_atoms.jsonl") if (run_dir / "reuse" / "method_atoms.jsonl").is_file() else []
    skill_methods = {}
    gdir = run_dir / "work" / "grounding"
    if gdir.is_dir():
        for gp in sorted(gdir.glob("*.json")):
            g = load_json(gp, {}) or {}
            if g.get("skill") and isinstance(g.get("method_ids"), list):
                skill_methods[g["skill"]] = g["method_ids"]

    # gate checks
    gate_dir = run_dir / "review" / "gates"
    dd = load_json(gate_dir / "dd_gate.json")
    if not dd or not dd.get("pass"):
        errors.append("dd_gate missing or not pass")
    sgs = sorted(gate_dir.glob("skill_gate_*.json"))
    skill_gates = []
    if not sgs:
        errors.append("no skill gates found")
    for sf in sgs:
        g = load_json(sf, {}) or {}
        skill_gates.append({"skill": g.get("skill"), "pass": g.get("pass"), "package_digest": g.get("package_digest"), "stats": g.get("stats")})
        if not g.get("pass"):
            errors.append(f"skill gate not pass: {sf.name}")
    ev = load_json(gate_dir / "eval_gate.json")
    if not ev or not ev.get("pass"):
        errors.append("eval_gate missing or not pass")

    # coverage reconcile
    if inv["files_total"] != len(items):
        errors.append(f"inventory reconcile failed: summary={inv['files_total']} items={len(items)}")
    if len(rows) != len(items):
        errors.append(f"registry reconcile failed: rows={len(rows)} items={len(items)}")
    if inv["inventory_digest"] != load_json(run_dir / "inventory" / "summary.json").get("inventory_digest"):
        errors.append("inventory digest changed during run")
    cur_lite = _lite_digest(root, items)
    readonly_ok = (cur_lite == inv.get("tree_lite_digest"))
    if not readonly_ok:
        errors.append("source tree lite-digest changed during run (source may have been modified)")

    # graph
    nodes, edges = build_graph(run_dir, pilot, claims, methods, skill_methods)
    graph_dir = run_dir / "graph"
    graph_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(graph_dir / "nodes.jsonl", nodes)
    write_jsonl(graph_dir / "edges.jsonl", edges)
    atomic_write_text(graph_dir / "index.md", render_graph_md(nodes, edges, methods, skill_methods))

    # deliverables
    deliverables = []
    skills_dir = run_dir / "skills"
    if skills_dir.is_dir():
        for d in sorted(skills_dir.iterdir()):
            if d.is_dir() and (d / "SKILL.md").is_file():
                dg, cnt = _skill_dir_digest(d)
                deliverables.append({"kind": "skill_dir", "name": d.name, "path": f"skills/{d.name}", "files": cnt, "sha256": dg})
        for z in sorted(skills_dir.glob("*.zip")):
            deliverables.append({"kind": "skill_zip", "name": z.stem, "path": f"skills/{z.name}", "bytes": z.stat().st_size, "sha256": sha256_file(z)})
    # include source package digest from gate
    for sg in skill_gates:
        if sg.get("skill") == "kb-dd-distill":
            deliverables.append({"kind": "source_skill_dir", "name": "kb-dd-distill", "path": "kb-dd-distill", "sha256": sg.get("package_digest"), "pass": sg.get("pass")})
    src_zip = run_dir / f"kb-dd-distill-{read_version()}.zip"
    if src_zip.is_file():
        deliverables.append({"kind": "source_skill_zip", "name": src_zip.stem, "path": src_zip.name, "bytes": src_zip.stat().st_size, "sha256": sha256_file(src_zip)})

    env_lock = load_json(run_dir / "review" / "env_lock.json", {}) or {}
    open_items = load_json(run_dir / "registry" / "open_items.json", {"items": []}) or {"items": []}
    known_risks = [
        "权属不明电子书仅做登记与 R1/L2 脱敏方法提炼；未对全部 R1 文档做逐页深审，不构成法律意见。",
        "仓库深审基于离线快照与静态画像，未执行目标代码；维护活跃度与真实使用量未联网核验，相关结论为 unverifiable 或受限于快照。",
        "LLM 生成文本不保证逐字复现；可复现的是同一输入下的盘点/去重/闸门结果、交付结构、命令与摘要。",
        "A/B 评测按 review/ab_eval.json 的披露口径执行；无独立第三方评审时仅作为自评证据。",
    ]
    risks_extra = load_json(run_dir / "review" / "known_risks.json", {"items": []}) or {"items": []}
    known_risks = list(risks_extra.get("items", [])) + known_risks

    one_meta = load_json(run_dir / "one.json", {}) or {}
    packet = {
        "schema_version": "2.0",
        "generated_at": now_iso(),
        "tool": {"name": "kb-dd-distill", "version": read_version()},
        "run_dir": str(run_dir),
        "theme": one_meta.get("title") or load_json(run_dir / "registry" / "route_plan.json", {}).get("theme"),
        "single_source": bool(one_meta.get("mode") == "single_source"),
        "skill_version": one_meta.get("skill_version"),
        "skill_mode": one_meta.get("skill_mode") or (one_meta.get("skill_mode") if one_meta else None),
        "depth": one_meta.get("depth"),
        "quality_label": one_meta.get("quality_label") or "self_eval",
        "environment": env_lock,
        "coverage": {
            "files_total": inv["files_total"], "bytes_total": inv["bytes_total"],
            "registry_total": len(rows), "inventory_digest": inv["inventory_digest"],
            "source_readonly_verified": readonly_ok,
            "routes": load_json(run_dir / "registry" / "route_plan.json", {}).get("by_route"),
            "tiers": load_json(run_dir / "registry" / "route_plan.json", {}).get("by_tier"),
        },
        "scope": {
            "deep_dd_archives": [r["rel_path"] for r in pilot.get("deep_dd_archives", [])],
            "deep_dd_docs": [r["rel_path"] for r in pilot.get("deep_dd_docs", [])],
            "output_review_groups": sorted({r.get("review_group") for r in pilot.get("output_review", []) if r.get("review_group")}),
        },
        "artifacts": {
            "reports": [p.name for p in sorted((run_dir / "reports").glob("*.dd.md"))],
            "claims_total": len(claims), "methods_total": len(methods),
            "graph": {"nodes": len(nodes), "edges": len(edges)},
            "method_skills": skill_methods,
            "deliverables": deliverables,
        },
        "gates": {
            "dd": {"pass": bool(dd and dd.get("pass")), "claims_total": dd.get("claims_total") if dd else None, "method_atoms": dd.get("method_atoms") if dd else None},
            "skill": skill_gates,
            "eval": {"pass": bool(ev and ev.get("pass")), "ab_eval": ev.get("ab_eval") if ev else None, "selftest": ev.get("selftest") if ev else None},
        },
        "review_status": {
            "independent_third_party_audit": False,
            "label": "确定性自审 + 可复跑评测；未达独立第三方审计强度",
            "a_b": "see review/ab_eval.json",
        },
        "known_risks": known_risks,
        "open_items": open_items.get("items", []),
        "reproduce_commands": [
            "python kbdd.py doctor --json",
            "python kbdd.py inventory --root <SOURCE_ROOT> --run <RUN_DIR>",
            "python kbdd.py triage --run <RUN_DIR> --pilot <RUN_DIR>/registry/pilot_scope.json",
            "python kbdd.py extract --run <RUN_DIR> --all-pilot",
            "python kbdd.py dd-check --run <RUN_DIR>",
            "python kbdd.py skill-check --skill <RUN_DIR>/skills/ai-kb-engineering --run <RUN_DIR> --profile theme",
            "python kbdd.py eval --run <RUN_DIR>",
            "python kbdd.py finalize --run <RUN_DIR>",
            "python kbdd.py selftest --full",
        ],
        "pass": len(errors) == 0,
        "errors": errors, "warnings": warnings,
    }
    dump_json(run_dir / "review" / "review_packet.json", packet)

    md = []
    extra = f" · 版本 {packet['skill_version']} · 模式 {packet['skill_mode']} · 深度 {packet['depth']} · 质量标签 `{packet['quality_label']}`" if packet.get("single_source") else ""
    md += ["# 复核包（Review Packet）", "", f"- 生成时间：{packet['generated_at']}", f"- 工具：kb-dd-distill {read_version()}", f"- 主题：{packet['theme']}{extra}", f"- 自审结论：**{'PASS' if packet['pass'] else 'FAIL'}** — {packet['review_status']['label']}", ""]
    md += ["## 1. 覆盖与只读校验", "", f"- 库存文件 {inv['files_total']:,} 个 / {human_bytes(inv['bytes_total'])}；登记 {len(rows):,} 条；整库指纹 `{inv['inventory_digest']}`", f"- 源目录只读校验：{'通过（tree_lite_digest 未变）' if readonly_ok else '失败（源目录发生变化）'}", f"- 路由计数：`{json.dumps(packet['coverage']['routes'], ensure_ascii=False)}`", ""]
    md += ["## 2. 交付物摘要", "", "| 类型 | 名称 | SHA-256 |", "|---|---|---|"]
    for d in deliverables:
        md.append(f"| {d['kind']} | {d['name']} | `{d.get('sha256')}` |")
    md += ["", f"- 深审报告：{len(packet['artifacts']['reports'])} 份；断言：{len(claims)} 条；方法论原子：{len(methods)} 个；图谱节点/边：{len(nodes)}/{len(edges)}", ""]
    md += ["## 3. 闸门结果", "", "| 闸门 | 结果 | 关键指标 |", "|---|---|---|"]
    md.append(f"| dd | {'PASS' if packet['gates']['dd']['pass'] else 'FAIL'} | claims={packet['gates']['dd'].get('claims_total')} methods={packet['gates']['dd'].get('method_atoms')} |")
    for sg in skill_gates:
        md.append(f"| skill:{sg['skill']} | {'PASS' if sg.get('pass') else 'FAIL'} | methods={len((sg.get('stats') or {}).get('methods_referenced', []))} overlap={(sg.get('stats') or {}).get('r1_overlap_hits')} |")
    ab = packet["gates"]["eval"].get("ab_eval") or {}
    md.append(f"| eval | {'PASS' if packet['gates']['eval']['pass'] else 'FAIL'} | selftest={'pass' if (packet['gates']['eval'].get('selftest') or {}).get('pass') else 'fail'} ab={ab.get('status')} cases={ab.get('cases')} |")
    md += ["", "## 4. 已知风险", ""] + [f"- {r}" for r in known_risks]
    md += ["", "## 5. 未决项与下一步", ""]
    if open_items.get("items"):
        for it in open_items["items"]:
            md.append(f"- [{it.get('id', '')}] {it.get('item', '')}（owner：{it.get('owner', '待定')}；状态：{it.get('status', 'open')}）")
    else:
        md.append("- 无登记未决项。")
    md += ["", "## 6. 复跑命令", "", "```bash"] + packet["reproduce_commands"] + ["```", ""]
    if errors:
        md += ["## 错误", ""] + [f"- {e}" for e in errors] + [""]
    atomic_write_text(run_dir / "review" / "review_packet.md", "\n".join(md))

    handoff = run_dir / "review" / "handoff.md"
    if not handoff.exists():
        hl = ["# 交接（Handoff）", "", f"- 生成时间：{now_iso()}", f"- 状态：{'可交付' if packet['pass'] else '未通过验收'}", f"- 主题：{packet['theme']}", "", "## 入口", "", "- 运行区：`_KB_DD/`；技能源码包：`_KB_DD/kb-dd-distill/`；主题技能：`_KB_DD/skills/ai-kb-engineering/`", "- 复核包：`review/review_packet.md`", "- 下一步：阅读 `review/review_packet.md` 的未决项与已知风险；在新目标机运行 `install.py` 后执行 `doctor` + `selftest --full`。", ""]
        atomic_write_text(handoff, "\n".join(hl))

    print(f"finalize {'PASS' if packet['pass'] else 'FAIL'}: reports={len(packet['artifacts']['reports'])} claims={len(claims)} methods={len(methods)} graph_nodes={len(nodes)} graph_edges={len(edges)} deliverables={len(deliverables)} errors={len(errors)}")
    for e in errors:
        print("  ERROR:", e)
    return 0 if packet["pass"] else 1
