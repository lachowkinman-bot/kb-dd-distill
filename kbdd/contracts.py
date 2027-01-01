# -*- coding: utf-8 -*-
"""v1.2 contracts: Capability Card v2 (C/pi/T/R + L1/L2), quality labels, depth budgets, secret scan."""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from urllib.parse import urlparse

from .common import canonical_json, load_json, now_iso, read_version

SKILL_MODES = {"operator", "advisor", "coach", "expert", "repo_operator"}
PRECISIONS = {"L1", "L2_experience_weight"}
DEPTHS = {"quick", "standard", "deep"}

DEPTH_CONFIG = {
    "quick": {"direct_max_chars": 25000, "map_chunk_chars": 18000, "max_segments": 1, "max_calls": 3, "allow_verified": False},
    "standard": {"direct_max_chars": 45000, "map_chunk_chars": 18000, "max_segments": 24, "max_calls": 30, "allow_verified": True},
    "deep": {"direct_max_chars": 45000, "map_chunk_chars": 18000, "max_segments": 48, "max_calls": 80, "allow_verified": True},
}
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}

SECRET_PATTERNS = [
    ("api_key_sk", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("bearer_token", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{20,}")),
    ("cn_mobile", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("cn_id", re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")),
    ("generic_secret", re.compile(r"(?i)(?:api[_-]?key|secret|token|password)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{16,}")),
]


def is_v2_spec(spec: dict) -> bool:
    return str((spec or {}).get("schema_version") or "1.0").strip().startswith("2")


def depth_config(depth: str) -> dict:
    return dict(DEPTH_CONFIG.get(depth or "standard", DEPTH_CONFIG["standard"]))


def endpoint_is_local(base_url: str) -> bool:
    try:
        host = (urlparse(base_url).hostname or "").lower()
    except Exception:
        host = ""
    return host in LOCAL_HOSTS


def scan_secret_kinds(text: str):
    hits = []
    s = text or ""
    for name, rx in SECRET_PATTERNS:
        if rx.search(s):
            hits.append(name)
    return sorted(set(hits))


def _nonempty(v) -> bool:
    if v is None:
        return False
    if isinstance(v, str):
        return bool(v.strip())
    if isinstance(v, (list, tuple, set)):
        return len(v) > 0
    if isinstance(v, dict):
        return len(v) > 0
    return bool(v)


def _contract_check(obj, label: str, errs: list):
    if not isinstance(obj, dict):
        errs.append(f"{label}: contract must be an object with C/pi/T/R")
        return
    for k in ("C", "pi", "T", "R"):
        if not _nonempty(obj.get(k)):
            errs.append(f"{label}: contract.{k} is required and non-empty")


def _get_contract(obj):
    c = obj.get("contract") if isinstance(obj, dict) else None
    return c if isinstance(c, dict) else {}


def validate_spec_contract(spec: dict, one: dict, claims: list, methods: list):
    """Return (errors, warnings, info). Legacy v1 specs are accepted but capped at gates-only."""
    errors, warnings = [], []
    v2 = is_v2_spec(spec)
    mode = str(spec.get("skill_mode") or "operator").strip()
    info = {
        "spec_schema": "2.0" if v2 else "1.0-legacy",
        "v2": v2,
        "skill_mode": mode,
        "precision_counts": {"L1": 0, "L2_experience_weight": 0},
    }
    if not v2:
        warnings.append("legacy v1 spec: contract/precision fields not required; quality label capped at gates-only")
        return errors, warnings, info

    if mode not in SKILL_MODES:
        errors.append(f"skill_mode must be one of {sorted(SKILL_MODES)}; got {mode!r}")
    info["skill_mode"] = mode
    _contract_check(spec.get("skill_contract"), "skill_contract", errors)

    if len(methods) < 3:
        errors.append(f"distillable Skill requires at least 3 method atoms; got {len(methods)}")
    phases = {str(m.get("phase") or "").strip() for m in methods if str(m.get("phase") or "").strip()}
    if len(phases) < 2:
        errors.append("method atoms must cover at least 2 distinct phases")

    l1 = 0
    l2 = 0
    l2_uncalibrated = []
    has_validation = False
    for i, m in enumerate(methods, 1):
        mid = str(m.get("method_id") or f"method[{i}]")
        prefix = f"method {mid}"
        _contract_check(_get_contract(m), prefix, errors)
        precision = str(m.get("precision") or "").strip()
        if precision not in PRECISIONS:
            errors.append(f"{prefix}: precision must be L1 or L2_experience_weight; got {precision!r}")
        if precision == "L1":
            l1 += 1
        elif precision == "L2_experience_weight":
            l2 += 1
            ex = m.get("examples") if isinstance(m.get("examples"), list) else []
            cex = m.get("counterexamples") if isinstance(m.get("counterexamples"), list) else []
            fb = m.get("feedback_requirement")
            has_cal = bool(ex or cex or _nonempty(fb))
            if not has_cal:
                l2_uncalibrated.append(mid)
                errors.append(f"{prefix}: L2_experience_weight requires examples, counterexamples or feedback_requirement")
            if len(methods) and l2 * 2 > len(methods) + 1:  # provisional; final ratio checked below
                pass
        steps = m.get("steps") if isinstance(m.get("steps"), list) else []
        if len(steps) < 2:
            errors.append(f"{prefix}: needs at least 2 executable steps")
        dr = m.get("decision_rules") if isinstance(m.get("decision_rules"), list) else []
        if len(dr) < 1:
            errors.append(f"{prefix}: needs at least 1 decision rule")
        fm = m.get("failure_modes") if isinstance(m.get("failure_modes"), list) else []
        t_term = _get_contract(m).get("T")
        if not fm and not _nonempty(t_term):
            errors.append(f"{prefix}: needs at least 1 failure mode or termination condition")
        if isinstance(m.get("validation"), (list, str)) and _nonempty(m.get("validation")):
            has_validation = True

    info["precision_counts"] = {"L1": l1, "L2_experience_weight": l2}
    if l1 < 1 and not has_validation:
        errors.append("at least one L1 method atom or non-empty validation is required for an executable Skill")

    l2_heavy = bool(methods) and (l2 * 2 > len(methods))
    info["l2_heavy"] = l2_heavy
    if l2_heavy:
        if mode not in {"advisor", "coach", "expert"}:
            errors.append("L2-heavy source (>50% L2 atoms) cannot compile as operator/repo_operator; downgrade to advisor/coach/expert")
        for m in methods:
            if str(m.get("precision") or "").strip() != "L2_experience_weight":
                continue
            ex = m.get("examples") if isinstance(m.get("examples"), list) else []
            cex = m.get("counterexamples") if isinstance(m.get("counterexamples"), list) else []
            fb = m.get("feedback_requirement")
            if not (ex or cex):
                errors.append(f"method {m.get('method_id')}: L2-heavy source requires examples or counterexamples")
            if not _nonempty(fb):
                errors.append(f"method {m.get('method_id')}: L2-heavy source requires feedback_requirement")

    # claim evidence ratio (threshold 70%)
    decisive = [c for c in claims if c.get("verdict") in {"supported", "partly_supported", "unsupported"}]
    good = [c for c in decisive if c.get("verdict") in {"supported", "partly_supported"}]
    if not decisive:
        errors.append("no decisive (supported/partly_supported/unsupported) claims: evidence insufficient for distillation")
    else:
        ratio = len(good) / len(decisive)
        info["decisive_claim_support_ratio"] = round(ratio, 4)
        if ratio < 0.7:
            errors.append(f"decisive claim support ratio {ratio:.2f} < 0.70: refuse or supply more evidence")
    for c in claims:
        if c.get("verdict") == "unsupported" and not c.get("resolved"):
            errors.append(f"claim {c.get('claim_id')}: unsupported decisive claim is unresolved")

    # mode-specific contract checks
    if mode == "coach":
        tc = spec.get("teaching_contract")
        if not isinstance(tc, dict):
            errors.append("skill_mode=coach requires teaching_contract {diagnosis, practice, rubric, common_errors, fading}")
        else:
            for k in ("diagnosis", "practice", "rubric", "common_errors", "fading"):
                if not _nonempty(tc.get(k)):
                    errors.append(f"teaching_contract.{k} is required for coach mode")
    elif mode == "expert":
        bc = spec.get("behavior_contract")
        if not isinstance(bc, dict):
            errors.append("skill_mode=expert requires behavior_contract {interaction_rules, corrections}")
        else:
            for k in ("interaction_rules", "corrections"):
                if not _nonempty(bc.get(k)):
                    errors.append(f"behavior_contract.{k} is required for expert mode")
        tracks = {str(m.get("track") or "capability") for m in methods}
        if "capability" not in tracks or "behavior" not in tracks:
            errors.append("skill_mode=expert requires both capability and behavior tracks in method atoms")
    elif mode == "repo_operator":
        for m in methods:
            if not _nonempty(m.get("validation")):
                errors.append(f"method {m.get('method_id')}: repo_operator requires non-empty validation")
            if not _nonempty(m.get("recovery")):
                errors.append(f"method {m.get('method_id')}: repo_operator requires non-empty recovery")
    return errors, warnings, info


def _bullets(v, indent="  "):
    if isinstance(v, list):
        return "\n".join(f"{indent}- {str(x).strip()}" for x in v if str(x).strip()) or f"{indent}- (not specified)"
    if isinstance(v, dict):
        return "\n".join(f"{indent}- **{k}**: {v[k]}" for k in v) or f"{indent}- (not specified)"
    return f"{indent}- {str(v or '').strip() or '(not specified)'}"


def render_contract_doc(spec: dict, claims: list, methods: list, one: dict) -> str:
    mode = str(spec.get("skill_mode") or "operator")
    v2 = is_v2_spec(spec)
    sc = spec.get("skill_contract") if isinstance(spec.get("skill_contract"), dict) else {}
    lines = [
        "# Skill Contract (C / π / T / R)", "",
        f"- Skill: `{one.get('name')}`",
        f"- Skill mode: `{mode}`", f"- Depth: `{one.get('depth', 'standard')}`", f"- Spec schema: {'2.0 Capability Card v2' if v2 else '1.0 legacy (gates-only cap)'}", "",
        "## Top-level contract", "",
        "### C — Applicability Conditions", "", _bullets(sc.get("C") if v2 else "Legacy spec: see capability cards' when_to_use fields."), "",
        "### π — Execution Policy", "", _bullets(sc.get("pi") if v2 else "Legacy spec: see capability cards' decision_rules and steps."), "",
        "### T — Termination Conditions", "", _bullets(sc.get("T") if v2 else "Legacy spec: see capability cards' failure_modes and SKILL.md stop conditions."), "",
        "### R — Reusable Interface", "", _bullets(sc.get("R") if v2 else "Legacy spec: see capability cards' inputs and linked files."), "",
        "## Capability Cards: Precision and Contracts", "",
        "| Method | Precision | Contract (C / π / T / R) | Calibration / Examples |",
        "|---|---|---|---|",
    ]
    for m in methods:
        c = _get_contract(m)
        ct = " / ".join(f"{k}: {str(c.get(k, '—')).replace('|', '/')[:120]}" for k in ("C", "pi", "T", "R"))
        cal = []
        for k in ("examples", "counterexamples", "feedback_requirement"):
            v = m.get(k)
            if _nonempty(v):
                cal.append(k.replace("_", " "))
        lines.append(f"| {m.get('method_id')} {str(m.get('name') or '').replace('|', '/')} | {m.get('precision') or 'legacy'} | {ct or 'legacy fields'} | {', '.join(cal) or '—'} |")
    lines.append("")
    if mode == "coach" and isinstance(spec.get("teaching_contract"), dict):
        tc = spec["teaching_contract"]
        lines += ["## Teaching Contract", ""]
        for k in ("diagnosis", "practice", "rubric", "common_errors", "fading"):
            lines += [f"### {k}", "", _bullets(tc.get(k)), ""]
    if mode == "expert" and isinstance(spec.get("behavior_contract"), dict):
        bc = spec["behavior_contract"]
        lines += ["## Behaviour Contract", ""]
        for k in ("interaction_rules", "corrections"):
            lines += [f"### {k}", "", _bullets(bc.get(k)), ""]
    if mode == "repo_operator":
        lines += ["## Validation and Recovery", "", "| Method | Validation | Recovery |", "|---|---|---|"]
        for m in methods:
            lines.append(f"| {m.get('method_id')} | {str(m.get('validation') or '—').replace('|', '/')[:160]} | {str(m.get('recovery') or '—').replace('|', '/')[:160]} |")
        lines.append("")
    return "\n".join(lines)


def validate_independent_review(obj) -> list:
    errs = []
    if not isinstance(obj, dict):
        return ["independent_review must be an object"]
    if obj.get("independent") is not True or obj.get("not_participated_in_generation") is not True:
        errs.append("independent_review requires independent=true and not_participated_in_generation=true")
    if not _nonempty(obj.get("reviewer")):
        errs.append("independent_review.reviewer is required")
    for k, typ in (("rubric_avg", (int, float)), ("trigger_recall", (int, float)), ("near_miss_fpr", (int, float))):
        if not isinstance(obj.get(k), typ):
            errs.append(f"independent_review.{k} must be numeric")
    for k in ("tasks_total", "wins"):
        if not isinstance(obj.get(k), int):
            errs.append(f"independent_review.{k} must be an integer")
    if obj.get("pass") is not True:
        errs.append("independent_review.pass must be true")
    if isinstance(obj.get("rubric_avg"), (int, float)) and obj["rubric_avg"] < 4.0:
        errs.append("independent_review.rubric_avg must be >= 4.0")
    if isinstance(obj.get("tasks_total"), int) and obj["tasks_total"] < 10:
        errs.append("independent_review.tasks_total must be >= 10")
    if isinstance(obj.get("wins"), int) and obj["wins"] < 8:
        errs.append("independent_review.wins must be >= 8")
    if isinstance(obj.get("trigger_recall"), (int, float)) and obj["trigger_recall"] < 0.9:
        errs.append("independent_review.trigger_recall must be >= 0.9")
    if isinstance(obj.get("near_miss_fpr"), (int, float)) and obj["near_miss_fpr"] > 0.1:
        errs.append("independent_review.near_miss_fpr must be <= 0.1")
    return errs


def validate_usage_eval(obj) -> list:
    errs = []
    if not isinstance(obj, dict):
        return ["usage_eval must be an object"]
    for k in ("tasks_total", "critical_events"):
        if not isinstance(obj.get(k), int):
            errs.append(f"usage_eval.{k} must be an integer")
    for k in ("success_rate_new", "success_rate_current"):
        if not isinstance(obj.get(k), (int, float)):
            errs.append(f"usage_eval.{k} must be numeric")
    if obj.get("same_task_set") is not True or obj.get("randomized") is not True:
        errs.append("usage_eval requires same_task_set=true and randomized=true")
    if obj.get("pass") is not True:
        errs.append("usage_eval.pass must be true")
    if isinstance(obj.get("tasks_total"), int) and obj["tasks_total"] < 20:
        errs.append("usage_eval.tasks_total must be >= 20")
    if isinstance(obj.get("critical_events"), int) and obj["critical_events"] != 0:
        errs.append("usage_eval.critical_events must be 0")
    if isinstance(obj.get("success_rate_new"), (int, float)) and isinstance(obj.get("success_rate_current"), (int, float)):
        gain = obj["success_rate_new"] - obj["success_rate_current"]
        cost_red = obj.get("cost_reduction")
        if not (gain >= 0.05 or (gain >= 0 and isinstance(cost_red, (int, float)) and cost_red >= 0.20)):
            errs.append("usage_eval promotion rule not met (need +5pp success or flat success with >=20% cost reduction)")
    if not _nonempty(obj.get("evaluator")):
        errs.append("usage_eval.evaluator is required")
    return errs


def compute_quality_label(one: dict, spec: dict, gated_ok: bool = True):
    """Ladder: candidate -> gates-only -> self-evaluated -> verified -> usage-verified."""
    if not gated_ok:
        return "candidate"
    if not is_v2_spec(spec):
        return "gates-only"
    depth = str(one.get("depth") or "standard")
    if depth == "quick":
        return "gates-only"
    ab = spec.get("ab_eval")
    ab_status = ab.get("status") if isinstance(ab, dict) else "not_run"
    if ab_status not in {"self_eval", "completed"} or not isinstance(ab.get("cases"), list) or len(ab.get("cases", [])) < 3:
        return "gates-only"
    base = "self_evaluated"
    ind = spec.get("independent_review")
    if ab_status == "completed" and isinstance(ind, dict) and not validate_independent_review(ind) and depth in {"standard", "deep"}:
        base = "verified"
        usage = spec.get("usage_eval")
        if isinstance(usage, dict) and not validate_usage_eval(usage):
            base = "usage-verified"
    return base


def sha256_obj(obj) -> str:
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def build_manifest(one: dict, spec: dict, gate_provisional_ok: bool, version: str, changelog: list, previous_version: str | None = None):
    claims = spec.get("claims") if isinstance(spec.get("claims"), list) else []
    methods = spec.get("method_atoms") if isinstance(spec.get("method_atoms"), list) else []
    p_counts = {"L1": 0, "L2_experience_weight": 0}
    for m in methods:
        p = str(m.get("precision") or "")
        if p in p_counts:
            p_counts[p] += 1
    ab = spec.get("ab_eval")
    manifest = {
        "schema_version": "2.0", "name": one["name"], "version": version,
        "skill_mode": str(spec.get("skill_mode") or "operator"),
        "depth": str(one.get("depth") or "standard"),
        "spec_schema": "2.0" if is_v2_spec(spec) else "1.0-legacy",
        "contract_version": "1.0" if is_v2_spec(spec) else "legacy",
        "quality_label": compute_quality_label(one, spec, gate_provisional_ok),
        "method_count": len(methods), "precision_counts": p_counts,
        "method_ids": [m.get("method_id") for m in methods],
        "spec_sha256": sha256_obj(spec),
        "source": {"title": one.get("title"), "file": one.get("input_name"), "sha256": one.get("source_sha256"), "rights_level": one.get("rights_level"), "rights_basis": one.get("rights_basis")},
        "ab_status": (ab.get("status") if isinstance(ab, dict) else "not_run"),
        "built_with": f"kb-dd-distill {read_version()}", "built_at": now_iso(),
        "previous_version": previous_version, "changelog": changelog,
        "hosts": ["Claude Code", "Codex", "OpenCode", "Agent Skills compatible hosts"],
        "packaged_grounding": False,
    }
    return manifest
