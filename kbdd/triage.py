# -*- coding: utf-8 -*-
"""Classification, rights/risk flags, routing and pilot scope resolution."""
from __future__ import annotations

import fnmatch
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from .common import (
    COPYLEFT_LICENSES, PERMISSIVE_LICENSES, atomic_write_text, dump_json, load_json,
    read_jsonl, write_jsonl,
)

DERIVED_PREFIXES = (
    "知识库资料/SKILL尽调与场景应用/",
    "知识库资料/DSH-plugin审计与选型资料/",
    "知识库资料/Agent开源项目尽调与Team方案/",
    "知识库资料/公益课程资料/",
    "知识库资料/过程咨询/",
)
BOOK_EXT = {".pdf", ".epub", ".mobi", ".azw3"}
RESTRICTED_NAME_RE = re.compile(r"(fanqiang|z-library|clash|v2ray|xray|shadowsocks|freegate|翻墙|科学上网|\bvpn\b)", re.I)
BINARY_ARCHIVE_MARKERS = {".exe", ".dll", ".so", ".dylib", ".msi", ".dmg", ".apk", ".jar"}


def _matcher_list(section):
    out = []
    for x in section or []:
        if isinstance(x, str):
            out.append({"match": x, "reason": ""})
        elif isinstance(x, dict):
            out.append({"match": x.get("match") or x.get("path") or x.get("name"), "reason": x.get("reason", "")})
    return [x for x in out if x.get("match")]


def _match_any(rel_path: str, name: str, patterns):
    for pat in patterns:
        p = pat["match"].replace("\\", "/")
        if fnmatch.fnmatch(rel_path, p) or fnmatch.fnmatch(name, p) or rel_path == p:
            return pat
    return None


def _output_match(rel_path: str, output_groups):
    for grp in output_groups:
        for pat in grp.get("paths", []):
            p = pat.replace("\\", "/")
            if p.endswith("/**"):
                prefix = p[:-3].rstrip("/") + "/"
                if rel_path.startswith(prefix):
                    return grp, pat
            elif fnmatch.fnmatch(rel_path, p) or rel_path == p:
                return grp, pat
    return None, None


def _pref_for_duplicate(it, archive_pats, doc_pats):
    is_pilot = bool(_match_any(it["rel_path"], it["name"], archive_pats) or _match_any(it["rel_path"], it["name"], doc_pats))
    name = it["name"]
    copy_penalty = 1 if re.search(r"\(\d+\)|副本|copy", name, re.I) else 0
    return (0 if is_pilot else 1, copy_penalty, len(it["rel_path"]), it["rel_path"])


def classify(it: dict, ainfo: dict | None) -> dict:
    rel = it["rel_path"]
    low = rel.lower()
    name = it["name"]
    ext = it["ext"].lower()
    flags = set(it.get("path_flags") or [])
    risk = []
    rights_level, rights_basis = "R1", "third_party_default"
    distill_allowed, desens = True, True

    # restricted / bypass tooling
    if RESTRICTED_NAME_RE.search(name) or RESTRICTED_NAME_RE.search(rel):
        return {
            "lane": "restricted", "tier": "ARCHIVE", "route": "blocked",
            "rights_level": "R2", "rights_basis": "restricted_or_bypass_tooling",
            "distill_allowed": False, "desensitize_required": False,
            "risk_flags": ["restricted_tooling_not_analyzed"],
        }

    if "cache_or_mirror" in flags or "cache_ext" in flags:
        lane = "repo_mirror" if "repo_mirror" in flags else "cache"
        return {
            "lane": lane, "tier": "ARCHIVE", "route": "archive_only",
            "rights_level": "R1", "rights_basis": "mirror_or_cache_snapshot",
            "distill_allowed": False, "desensitize_required": False,
            "risk_flags": ["cache_or_mirror_not_deep_audited"],
        }

    if it["kind_raw"] == "installer":
        return {
            "lane": "installer", "tier": "ARCHIVE", "route": "blocked_execution",
            "rights_level": "R1", "rights_basis": "binary_installer_not_analyzed",
            "distill_allowed": False, "desensitize_required": False,
            "risk_flags": ["binary_not_executed"],
        }

    if ext == ".zip":
        lane, tier, route = "repo", "P2", "repo_dd"
        lic = (ainfo or {}).get("license_class", "Unknown")
        if lic in PERMISSIVE_LICENSES:
            rights_level, rights_basis = "R0", f"archive_license:{lic}"
            distill_allowed, desens = True, False
        elif lic in COPYLEFT_LICENSES:
            rights_level, rights_basis = "R1", f"archive_license:{lic}"
            distill_allowed, desens = False, True
            risk.append("copyleft_license_no_code_reuse")
        elif lic in {"Source-Available", "Proprietary"}:
            rights_level, rights_basis = "R1", f"archive_license:{lic}"
            distill_allowed, desens = False, True
            risk.append("source_available_or_proprietary")
        else:
            rights_level, rights_basis = "R1", f"archive_license:{lic}"
            distill_allowed, desens = False, True
            risk.append("license_unknown_or_missing")
        if not ainfo or ainfo.get("error"):
            risk.append("archive_parse_error")
            route, tier = "archive_only", "P2"
        else:
            if ainfo.get("traversal_entries") or ainfo.get("symlink_entries"):
                risk.append("unsafe_archive_entries")
            if not ainfo.get("has_readme"):
                risk.append("no_readme_in_snapshot")
        if low.startswith("知识库资料/过程咨询/"):
            lane, tier, route = "derived", "P2", "archive_only"
            rights_level, rights_basis = "R1", "derived_tooling_archive"
            distill_allowed, desens = False, False
        return {
            "lane": lane, "tier": tier, "route": route,
            "rights_level": rights_level, "rights_basis": rights_basis,
            "distill_allowed": distill_allowed, "desensitize_required": desens,
            "risk_flags": sorted(set(risk)),
        }

    if any(low.startswith(pfx.lower()) for pfx in DERIVED_PREFIXES):
        return {
            "lane": "derived", "tier": "P2", "route": "archive_only",
            "rights_level": "R1", "rights_basis": "derived_or_existing_output",
            "distill_allowed": False, "desensitize_required": True,
            "risk_flags": ["existing_output_requires_spot_check"],
        }

    if it["kind_raw"] == "document":
        if rel == "知识库资料/知识库盲区审计提示词.md":
            return {
                "lane": "doc", "tier": "P2", "route": "document_dd",
                "rights_level": "R0", "rights_basis": "user_provided_local_method_note",
                "distill_allowed": True, "desensitize_required": False,
                "risk_flags": [],
            }
        if low.startswith("知识库资料/") and ext in BOOK_EXT:
            lane = "book"
        elif ext in {".md", ".txt", ".html", ".htm", ".csv"}:
            lane = "doc"
        else:
            lane = "report"
        rflags = []
        if "anna" in low and "archive" in low:
            rflags.append("rights_unverified_source_channel")
        rflags.append("third_party_document_reference_only")
        return {
            "lane": lane, "tier": "P2", "route": "document_dd_later",
            "rights_level": "R1", "rights_basis": "third_party_document_rights_unknown",
            "distill_allowed": True, "desensitize_required": True,
            "risk_flags": sorted(set(rflags)),
        }

    if it["kind_raw"] == "media":
        return {
            "lane": "asset", "tier": "P2", "route": "archive_only",
            "rights_level": "R1", "rights_basis": "media_asset_rights_unknown",
            "distill_allowed": False, "desensitize_required": False,
            "risk_flags": ["media_asset_not_deep_audited"],
        }

    return {
        "lane": "support", "tier": "ARCHIVE", "route": "archive_only",
        "rights_level": "R1", "rights_basis": "supporting_file_or_mirror",
        "distill_allowed": False, "desensitize_required": False,
        "risk_flags": [],
    }


def run_triage(run_dir: Path, pilot_path: Path | None):
    inv_dir = run_dir / "inventory"
    items = read_jsonl(inv_dir / "items.jsonl")
    archives = {a["archive_item_id"]: a for a in read_jsonl(inv_dir / "archive_manifest.jsonl")}
    dup_doc = load_json(inv_dir / "duplicates_exact.json", {"groups": []})
    pilot = load_json(pilot_path) if pilot_path else None
    if pilot_path and pilot is None:
        raise SystemExit(f"ERROR: pilot file not found: {pilot_path}")
    pilot = pilot or {}
    arch_pats = _matcher_list((pilot.get("deep_dd") or {}).get("archive_matchers"))
    doc_pats = _matcher_list((pilot.get("deep_dd") or {}).get("doc_matchers"))
    output_groups = pilot.get("output_review") or []

    by_id = {it["item_id"]: it for it in items}
    # duplicate canonical map
    dup_of = {}
    for grp in dup_doc.get("groups", []):
        group_items = [by_id[i] for i in grp["items"] if i in by_id]
        if len(group_items) < 2:
            continue
        group_items.sort(key=lambda it: _pref_for_duplicate(it, arch_pats, doc_pats))
        canon = group_items[0]
        for it in group_items[1:]:
            dup_of[it["item_id"]] = canon["item_id"]

    rows = []
    archive_pat_hits = Counter()
    doc_pat_hits = Counter()
    output_hits = defaultdict(list)
    for it in items:
        rec = classify(it, archives.get(it["item_id"]))
        a = archives.get(it["item_id"])
        rec.update({
            "source_id": it["item_id"],
            "item_id": it["item_id"],
            "rel_path": it["rel_path"],
            "name": it["name"],
            "ext": it["ext"],
            "size": it["size"],
            "sha256": it.get("sha256"),
            "kind_raw": it["kind_raw"],
            "pilot_role": None,
            "review_group": None,
            "duplicate_of": dup_of.get(it["item_id"]),
            "archive": {
                "fingerprint": a.get("fingerprint"), "entry_count": a.get("entry_count"),
                "license_class": a.get("license_class"), "has_manifest": a.get("has_manifest"),
                "has_readme": a.get("has_readme"), "error": a.get("error"),
                "traversal_entries": a.get("traversal_entries", 0), "symlink_entries": a.get("symlink_entries", 0),
            } if a else None,
        })
        if it["item_id"] not in dup_of:
            if it["ext"].lower() == ".zip":
                pat = _match_any(it["rel_path"], it["name"], arch_pats)
                if pat:
                    rec.update({"pilot_role": "deep_dd", "tier": "P0", "route": "repo_dd"})
                    archive_pat_hits[pat["match"]] += 1
            pat = _match_any(it["rel_path"], it["name"], doc_pats)
            if pat:
                rec.update({"pilot_role": "deep_dd_doc", "tier": "P0", "route": "document_dd"})
                if pat.get("rights_level") in {"R0", "R1", "R2"}:
                    rec["rights_level"] = pat["rights_level"]
                    rec["rights_basis"] = pat.get("rights_basis") or "pilot_declared_rights"
                    rec["distill_allowed"] = pat.get("rights_level") != "R2"
                    rec["desensitize_required"] = pat.get("desensitize_required", pat.get("rights_level") == "R1")
                doc_pat_hits[pat["match"]] += 1
        # output review applies to primary files even if they look derived (never duplicates/cache)
        if rec["lane"] not in {"cache", "repo_mirror", "duplicate", "restricted", "installer"}:
            grp, pat = _output_match(it["rel_path"], output_groups)
            if grp:
                rec.update({
                    "pilot_role": "output_review", "review_group": grp.get("id", grp.get("label")),
                    "tier": "P0", "route": "output_review", "lane": "derived",
                })
                output_hits[grp.get("id", grp.get("label"))].append(it["rel_path"])
        rows.append(rec)

    # duplicate post-processing
    canon_by_id = {r["item_id"]: r for r in rows}
    for r in rows:
        if r.get("duplicate_of"):
            c = canon_by_id.get(r["duplicate_of"])
            r["tier"], r["route"], r["lane"] = "ARCHIVE", "archive_only", "duplicate"
            r["pilot_role"] = None
            if c:
                r["rights_level"] = c["rights_level"]
                r["rights_basis"] = c["rights_basis"]
                r["distill_allowed"] = c["distill_allowed"]
                r["desensitize_required"] = c["desensitize_required"]
                r["risk_flags"] = sorted(set(r["risk_flags"]) | {"exact_duplicate"})

    # unmatched pilot matchers
    unmatched = []
    for p in arch_pats:
        if archive_pat_hits[p["match"]] == 0:
            unmatched.append({"kind": "archive", "match": p["match"], "reason": "no canonical inventory item matched"})
    for p in doc_pats:
        if doc_pat_hits[p["match"]] == 0:
            unmatched.append({"kind": "doc", "match": p["match"], "reason": "no item matched"})
    for grp in output_groups:
        gid = grp.get("id", grp.get("label"))
        if not output_hits.get(gid):
            unmatched.append({"kind": "output_review", "match": gid, "reason": "no item matched"})

    sources = run_dir / "registry" / "sources.jsonl"
    write_jsonl(sources, rows)

    by_route = Counter(r["route"] for r in rows)
    by_tier = Counter(r["tier"] for r in rows)
    by_lane = Counter(r["lane"] for r in rows)
    by_rights = Counter(r["rights_level"] for r in rows)
    risk_counts = Counter(f for r in rows for f in r.get("risk_flags", []))
    pilot_sources = {
        "theme": pilot.get("theme", ""),
        "deep_dd_archives": [r for r in rows if r.get("pilot_role") == "deep_dd"],
        "deep_dd_docs": [r for r in rows if r.get("pilot_role") == "deep_dd_doc"],
        "output_review": [r for r in rows if r.get("pilot_role") == "output_review"],
        "unmatched": unmatched,
    }
    plan = {
        "schema_version": "1.0",
        "theme": pilot.get("theme", ""),
        "total_sources": len(rows),
        "by_route": dict(sorted(by_route.items())),
        "by_tier": dict(sorted(by_tier.items())),
        "by_lane": dict(sorted(by_lane.items())),
        "by_rights": dict(sorted(by_rights.items())),
        "risk_flags": dict(sorted(risk_counts.items())),
        "pilot": {k: (len(v) if isinstance(v, list) else v) for k, v in pilot_sources.items()},
        "unmatched": unmatched,
    }
    dump_json(run_dir / "registry" / "route_plan.json", plan)
    dump_json(run_dir / "registry" / "pilot_sources.json", pilot_sources)

    md = ["# 分诊与路由计划", "", f"- 主题：{pilot.get('theme', '(未指定)')}", f"- 来源总数：{len(rows):,}", ""]
    md += ["## 分级", "", "| tier | 数量 |", "|---|---:|"]
    md += [f"| {k} | {v:,} |" for k, v in sorted(by_tier.items())]
    md += ["", "## 路由", "", "| route | 数量 |", "|---|---:|"]
    md += [f"| {k} | {v:,} |" for k, v in sorted(by_route.items())]
    md += ["", "## 权利等级", "", "| 等级 | 数量 |", "|---|---:|"]
    md += [f"| {k} | {v:,} |" for k, v in sorted(by_rights.items())]
    md += ["", "## 素材形态", "", "| lane | 数量 |", "|---|---:|"]
    md += [f"| {k} | {v:,} |" for k, v in sorted(by_lane.items())]
    md += ["", "## 示范范围（P0）", "", "### 深审仓库归档", ""]
    for r in pilot_sources["deep_dd_archives"]:
        md.append(f"- `{r['rel_path']}` — {r['source_id']}，{r['rights_basis']}")
    if not pilot_sources["deep_dd_archives"]:
        md.append("- 无")
    md += ["", "### 深审文档", ""]
    for r in pilot_sources["deep_dd_docs"]:
        md.append(f"- `{r['rel_path']}` — {r['source_id']}，{r['rights_basis']}")
    if not pilot_sources["deep_dd_docs"]:
        md.append("- 无")
    md += ["", "### 已有成果复核", ""]
    for g in output_groups:
        gid = g.get("id", g.get("label"))
        md.append(f"- {gid} {g.get('label', '')}：{len(output_hits.get(gid, []))} 个文件")
    if not output_groups:
        md.append("- 无")
    md += ["", "## 待处理", ""]
    if unmatched:
        for u in unmatched:
            md.append(f"- 未匹配：{u['kind']} `{u['match']}` — {u['reason']}")
    else:
        md.append("- 无未匹配的示范 matcher。")
    md += ["", "## 风险旗标计数", ""]
    if risk_counts:
        md += [f"- `{k}`：{v:,}" for k, v in risk_counts.most_common()]
    else:
        md.append("- 无")
    md.append("")
    atomic_write_text(run_dir / "registry" / "route_plan.md", "\n".join(md))

    risk_md = ["# 风险登记摘要", "", "| 风险旗标 | 数量 |", "|---|---:|"]
    risk_md += [f"| {k} | {v:,} |" for k, v in risk_counts.most_common()]
    risk_md += ["", "## 受限（R2，不解析、不蒸馏）", ""]
    restricted = [r for r in rows if r["rights_level"] == "R2"]
    if restricted:
        risk_md += [f"- `{r['rel_path']}` — {', '.join(r['risk_flags'])}" for r in restricted[:100]]
        if len(restricted) > 100:
            risk_md.append(f"- 其余 {len(restricted) - 100} 项见 sources.jsonl")
    else:
        risk_md.append("- 无")
    risk_md += ["", "## 权属待核/仅内部参考电子书（R1 且来源渠道敏感）", ""]
    sensitive = [r for r in rows if "rights_unverified_source_channel" in r.get("risk_flags", []) and r["lane"] != "duplicate"]
    for r in sensitive[:100]:
        risk_md.append(f"- `{r['rel_path']}` — {r['source_id']}（R1，可 L2 脱敏提炼，不可分发原文）")
    if not sensitive:
        risk_md.append("- 无")
    risk_md.append("")
    atomic_write_text(run_dir / "registry" / "risk_register.md", "\n".join(risk_md))

    if unmatched:
        for u in unmatched:
            print(f"ERROR: unmatched pilot matcher: {u['kind']} {u['match']}")
        return 1
    print(f"triage OK: sources={len(rows)} P0={by_tier.get('P0', 0)} deep_dd={len(pilot_sources['deep_dd_archives'])} docs={len(pilot_sources['deep_dd_docs'])} output_review={len(pilot_sources['output_review'])}")
    return 0


def cmd_triage(args) -> int:
    run_dir = Path(args.run).resolve()
    pilot_path = Path(args.pilot).resolve() if getattr(args, "pilot", None) else None
    return run_triage(run_dir, pilot_path)
