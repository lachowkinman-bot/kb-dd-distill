# -*- coding: utf-8 -*-
"""Deterministic gates for claim ledgers, 7-section DD reports and method atoms."""
from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

from .common import (
    atomic_write_text, dump_json, ensure_utf8_stdout, load_json, now_iso, read_jsonl,
)

VERDICTS = {"supported", "partly_supported", "unsupported", "unverifiable", "not_applicable"}
DECISIVE = {"supported", "partly_supported", "unsupported"}
CONFIDENCE = {"high", "medium", "low"}
CLAIM_TYPES = {"fact", "number", "date", "causal", "value", "definition", "license", "security", "coverage", "other"}
EVIDENCE_KINDS = {"local_file", "archive_entry", "url", "registry", "run_artifact"}
REQUIRED_SECTIONS = [
    ("1", "执行摘要"),
    ("2", "来源与快照状态"),
    ("3", "断言级裁决表"),
    ("4", "交叉验证与复算"),
    ("5", "复用评估与风险旗标"),
    ("6", "待补证与未决清单"),
    ("7", "自检评分"),
]


def cjk_count(s: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", s or ""))


def en_word_count(s: str) -> int:
    return len(re.findall(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)*", s or ""))


def quote_over_limit(text: str, cjk_limit: int = 80, word_limit: int = 50) -> bool:
    if not text:
        return False
    return cjk_count(text) > cjk_limit or en_word_count(text) > word_limit


def _parse_lines(spec):
    if not spec:
        return None, None
    m = re.match(r"^\s*L?(\d+)(?:\s*[-~]\s*L?(\d+))?\s*$", str(spec))
    if not m:
        return None, "bad_line_spec"
    a = int(m.group(1))
    b = int(m.group(2) or a)
    if a < 1 or b < a:
        return None, "bad_line_range"
    return (a, b), None


def _zip_line_count_cached(cache, zpath: Path, entry: str):
    key = (str(zpath), entry)
    if key in cache:
        return cache[key]
    try:
        with zipfile.ZipFile(zpath, "r") as zf:
            info = zf.getinfo(entry)
            if info.file_size > 2_000_000:
                cache[key] = None
                return None
            with zf.open(info, "r") as f:
                data = f.read(2_000_000)
            txt = data.decode("utf-8", errors="replace")
            n = txt.count("\n") + (0 if txt.endswith("\n") else 1)
            cache[key] = n
            return n
    except Exception:
        cache[key] = -1
        return -1


def validate_evidence(ev, root: Path, run_dir: Path, zip_cache=None) -> tuple[bool, str | None]:
    if not isinstance(ev, dict):
        return False, "evidence item is not an object"
    kind = ev.get("kind")
    if kind not in EVIDENCE_KINDS:
        return False, f"unknown evidence kind: {kind}"
    try:
        if kind == "local_file":
            rel = ev.get("path")
            if not rel:
                return False, "local_file missing path"
            p = (root / rel).resolve()
            try:
                p.relative_to(root.resolve())
            except ValueError:
                return False, f"local_file escapes source root: {rel}"
            if not p.is_file():
                return False, f"local_file not found: {rel}"
            if ev.get("lines"):
                rg, err = _parse_lines(ev["lines"])
                if err:
                    return False, f"{rel}: {err}"
                try:
                    txt = p.read_text(encoding="utf-8", errors="replace")
                except OSError as exc:
                    return False, f"{rel}: cannot read: {exc}"
                n = txt.count("\n") + (0 if txt.endswith("\n") else 1)
                if rg[1] > max(1, n):
                    return False, f"{rel}: line range {rg[0]}-{rg[1]} exceeds {n}"
            if ev.get("quote") and quote_over_limit(ev["quote"]):
                return False, f"{rel}: evidence quote exceeds 80 CJK chars or 50 EN words"
            return True, None
        if kind == "archive_entry":
            rel, ent = ev.get("path"), ev.get("entry")
            if not rel or not ent:
                return False, "archive_entry requires path and entry"
            zp = (root / rel).resolve()
            try:
                zp.relative_to(root.resolve())
            except ValueError:
                return False, f"archive path escapes source root: {rel}"
            if not zp.is_file() or not zipfile.is_zipfile(zp):
                return False, f"archive not found or not zip: {rel}"
            with zipfile.ZipFile(zp, "r") as zf:
                names = set(zf.namelist())
            if ent not in names:
                return False, f"archive entry not found: {rel}!{ent}"
            if ev.get("lines"):
                rg, err = _parse_lines(ev["lines"])
                if err:
                    return False, f"{rel}!{ent}: {err}"
                n = _zip_line_count_cached(zip_cache if zip_cache is not None else {}, zp, ent)
                if n == -1:
                    return False, f"cannot read archive entry: {rel}!{ent}"
                if n is not None and rg[1] > max(1, n):
                    return False, f"{rel}!{ent}: line range {rg[0]}-{rg[1]} exceeds {n}"
            if ev.get("quote") and quote_over_limit(ev["quote"]):
                return False, f"{rel}!{ent}: evidence quote exceeds limit"
            return True, None
        if kind == "url":
            url, accessed = ev.get("url"), ev.get("accessed_at")
            if not (isinstance(url, str) and url.startswith(("http://", "https://"))):
                return False, "url evidence requires http(s) url"
            if not accessed:
                return False, "url evidence requires accessed_at"
            if ev.get("quote") and quote_over_limit(ev["quote"]):
                return False, "url evidence quote exceeds 80 CJK chars or 50 EN words"
            return True, None
        if kind == "registry":
            rel = ev.get("path")
            if not rel:
                return False, "registry evidence requires path"
            p = (run_dir / rel).resolve()
            try:
                p.relative_to(run_dir.resolve())
            except ValueError:
                return False, f"registry path escapes run dir: {rel}"
            if not p.is_file():
                return False, f"registry file not found: {rel}"
            if ev.get("id") and str(ev["id"]) not in p.read_text(encoding="utf-8", errors="replace"):
                return False, f"registry id not found: {ev['id']}"
            return True, None
        if kind == "run_artifact":
            rel = ev.get("path")
            if not rel:
                return False, "run_artifact requires path"
            p = (run_dir / rel).resolve()
            try:
                p.relative_to(run_dir.resolve())
            except ValueError:
                return False, f"run_artifact escapes run dir: {rel}"
            if not p.is_file():
                return False, f"run_artifact not found: {rel}"
            if ev.get("lines"):
                rg, err = _parse_lines(ev["lines"])
                if err:
                    return False, f"{rel}: {err}"
                try:
                    txt = p.read_text(encoding="utf-8", errors="replace")
                except OSError as exc:
                    return False, f"{rel}: cannot read: {exc}"
                n = txt.count("\n") + (0 if txt.endswith("\n") else 1)
                if rg[1] > max(1, n):
                    return False, f"{rel}: line range {rg[0]}-{rg[1]} exceeds {n}"
            if ev.get("quote") and quote_over_limit(ev["quote"]):
                return False, f"{rel}: evidence quote exceeds 80 CJK chars or 50 EN words"
            return True, None
    except Exception as exc:
        return False, f"evidence validation error: {type(exc).__name__}: {exc}"
    return False, "unreachable"


def check_report_sections(text: str):
    errors = []
    for num, keyword in REQUIRED_SECTIONS:
        pat = re.compile(r"^##\s+" + re.escape(num) + r"[\.、\s]+.*" + re.escape(keyword), re.M)
        if not pat.search(text):
            errors.append(f"missing required section: ## {num}. {keyword}")
    return errors


def run_dd_check(run_dir: Path, write_gate: bool = True):
    errors, warnings = [], []
    run_dir = run_dir.resolve()
    inv = load_json(run_dir / "inventory" / "summary.json")
    if not inv:
        return {"pass": False, "errors": ["inventory/summary.json missing"], "warnings": []}
    root = Path(inv["root"])
    reg_path = run_dir / "registry" / "sources.jsonl"
    registry_ids = {r["source_id"] for r in read_jsonl(reg_path)} if reg_path.exists() else set()
    if not registry_ids:
        warnings.append("registry/sources.jsonl missing or empty")
    report_dir = run_dir / "reports"
    claim_files = sorted(report_dir.glob("*.claims.jsonl")) if report_dir.exists() else []
    all_claim_ids = set()
    claim_counts = {}
    evidence_count = 0
    zip_cache = {}

    for cf in claim_files:
        slug = cf.name[:-len(".claims.jsonl")]
        report_path = report_dir / f"{slug}.dd.md"
        try:
            claims = read_jsonl(cf)
        except Exception as exc:
            errors.append(f"{cf.name}: {exc}")
            continue
        if not claims:
            errors.append(f"{slug}: empty claims ledger")
            continue
        if not report_path.is_file():
            errors.append(f"{slug}: report missing: reports/{slug}.dd.md")
            report_text = ""
        else:
            report_text = report_path.read_text(encoding="utf-8", errors="replace")
            for e in check_report_sections(report_text):
                errors.append(f"{slug}: {e}")
        for i, c in enumerate(claims, 1):
            cid = str(c.get("claim_id") or "")
            prefix = f"{slug}[{i}] {cid or '?'}"
            if not cid:
                errors.append(f"{prefix}: missing claim_id")
            elif cid in all_claim_ids:
                errors.append(f"{prefix}: duplicate claim_id across ledgers")
            else:
                all_claim_ids.add(cid)
            if report_text and cid and cid not in report_text:
                errors.append(f"{prefix}: claim_id not cited in report")
            for fld in ("source_id", "claim", "claim_type", "verdict", "confidence", "evidence", "notes"):
                if fld not in c:
                    errors.append(f"{prefix}: missing field {fld}")
            verdict = c.get("verdict")
            if verdict not in VERDICTS:
                errors.append(f"{prefix}: invalid verdict: {verdict}")
            if c.get("confidence") not in CONFIDENCE:
                errors.append(f"{prefix}: invalid confidence: {c.get('confidence')}")
            if c.get("claim_type") not in CLAIM_TYPES:
                errors.append(f"{prefix}: invalid claim_type: {c.get('claim_type')}")
            sid = c.get("source_id")
            if registry_ids and sid not in registry_ids and sid != "RUN-LEVEL":
                errors.append(f"{prefix}: source_id not in registry/sources.jsonl: {sid}")
            evs = c.get("evidence")
            if not isinstance(evs, list):
                errors.append(f"{prefix}: evidence must be a list")
                evs = []
            if verdict in DECISIVE and not evs:
                errors.append(f"{prefix}: decisive verdict '{verdict}' has no evidence")
            if verdict in {"unverifiable", "not_applicable"} and not str(c.get("notes") or "").strip():
                errors.append(f"{prefix}: {verdict} requires explanatory notes")
            for j, ev in enumerate(evs):
                ok, err = validate_evidence(ev, root, run_dir, zip_cache)
                if not ok:
                    errors.append(f"{prefix}: evidence[{j}]: {err}")
                else:
                    evidence_count += 1
        claim_counts[slug] = len(claims)

    if not claim_files:
        errors.append("no claim ledgers found in reports/*.claims.jsonl")

    # method atoms
    method_atoms = []
    mp = run_dir / "reuse" / "method_atoms.jsonl"
    if mp.is_file():
        try:
            method_atoms = read_jsonl(mp)
        except Exception as exc:
            errors.append(f"method_atoms.jsonl: {exc}")
            method_atoms = []
        seen = set()
        for i, m in enumerate(method_atoms, 1):
            mid = str(m.get("method_id") or "")
            prefix = f"method[{i}] {mid or '?'}"
            if not re.match(r"^M-[A-Z0-9][A-Z0-9-]{2,}$", mid):
                errors.append(f"{prefix}: method_id must match M-...")
            if mid in seen:
                errors.append(f"{prefix}: duplicate method_id")
            seen.add(mid)
            for fld in ("name", "phase", "when_to_use", "inputs", "steps", "decision_rules", "failure_modes", "claim_refs", "evidence", "reuse_level", "skill_ids"):
                if fld not in m:
                    errors.append(f"{prefix}: missing field {fld}")
            for fld in ("steps", "decision_rules", "failure_modes", "claim_refs", "evidence", "skill_ids"):
                if fld in m and not isinstance(m[fld], list):
                    errors.append(f"{prefix}: {fld} must be a list")
            if not isinstance(m.get("steps"), list) or len(m.get("steps", [])) < 2:
                errors.append(f"{prefix}: steps needs at least 2 entries")
            if not isinstance(m.get("decision_rules"), list) or len(m.get("decision_rules", [])) < 1:
                errors.append(f"{prefix}: decision_rules needs at least 1 entry")
            if m.get("reuse_level") not in {"R0", "R1_desensitized"}:
                errors.append(f"{prefix}: reuse_level must be R0 or R1_desensitized")
            for cr in m.get("claim_refs", []) or []:
                if cr not in all_claim_ids:
                    errors.append(f"{prefix}: claim_ref not found: {cr}")
            if not m.get("claim_refs"):
                errors.append(f"{prefix}: at least one claim_ref required")
            evs = m.get("evidence")
            if not isinstance(evs, list) or not evs:
                errors.append(f"{prefix}: at least one evidence item required")
            else:
                for j, ev in enumerate(evs):
                    ok, err = validate_evidence(ev, root, run_dir, zip_cache)
                    if not ok:
                        errors.append(f"{prefix}: evidence[{j}]: {err}")
                    else:
                        evidence_count += 1

    result = {
        "gate": "dd", "checked_at": now_iso(), "pass": len(errors) == 0,
        "errors": errors, "warnings": warnings,
        "reports": claim_counts, "claims_total": sum(claim_counts.values()),
        "claims_evidence_resolved": evidence_count,
        "method_atoms": len(method_atoms),
        "digest_inputs": {"claim_ids": sorted(all_claim_ids), "method_ids": sorted(m.get("method_id", "") for m in method_atoms)},
    }
    if write_gate:
        gate_dir = run_dir / "review" / "gates"
        gate_dir.mkdir(parents=True, exist_ok=True)
        dump_json(gate_dir / "dd_gate.json", result)
    return result


def cmd_dd_check(args) -> int:
    ensure_utf8_stdout()
    res = run_dd_check(Path(args.run).resolve(), write_gate=True)
    if getattr(args, "json", False):
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"dd-check {'PASS' if res['pass'] else 'FAIL'}: reports={len(res.get('reports', {}))} claims={res.get('claims_total', 0)} evidence_resolved={res.get('claims_evidence_resolved', 0)} method_atoms={res.get('method_atoms', 0)} errors={len(res['errors'])}")
        for e in res["errors"][:50]:
            print("  ERROR:", e)
        if len(res["errors"]) > 50:
            print(f"  ... {len(res['errors']) - 50} more")
        for w in res.get("warnings", []):
            print("  WARN:", w)
    return 0 if res["pass"] else 1
