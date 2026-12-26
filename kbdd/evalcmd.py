# -*- coding: utf-8 -*-
"""Evaluation gate: bundled offline selftest plus run-level A/B record validation."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from .common import SKILL_ROOT, dump_json, ensure_utf8_stdout, load_json, now_iso


def run_selftest(full: bool = True, timeout: int = 600):
    script = SKILL_ROOT / "evals" / "run_evals.py"
    if not script.is_file():
        return {"pass": False, "returncode": 2, "output": "evals/run_evals.py missing"}
    cmd = [sys.executable, str(script), "--skill-dir", str(SKILL_ROOT), "--json"]
    if full:
        cmd.append("--full")
    try:
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
    except Exception as exc:
        return {"pass": False, "returncode": 3, "output": f"{type(exc).__name__}: {exc}"}
    out = (cp.stdout or "").strip()
    parsed = None
    try:
        parsed = json.loads(out)
    except Exception:
        parsed = None
    return {"pass": cp.returncode == 0, "returncode": cp.returncode, "output": out, "result": parsed, "stderr": (cp.stderr or "")[-1500:]}


def _validate_ab(ab: dict | None, single_source: bool = False):
    errs = []
    if not isinstance(ab, dict):
        return ["review/ab_eval.json missing"]
    status = ab.get("status")
    allowed = {"completed", "self_eval", "not_run"} if single_source else {"completed", "self_eval"}
    if status not in allowed:
        errs.append("ab_eval.status must be 'completed' or 'self_eval' (pending is not accepted at delivery)" + ("; 'not_run' is accepted only for single-source runs" if single_source else ""))
        return errs
    if status == "not_run":
        disclosure = str(ab.get("disclosure") or "")
        if not disclosure or not any(k in disclosure.lower() for k in ("not executed", "未执行", "未运行", "a/b 未", "not_run")):
            errs.append("ab_eval.status=not_run requires explicit disclosure that A/B was not executed")
        if not ab.get("rubric"):
            errs.append("ab_eval.rubric missing")
        return errs
    if status == "self_eval":
        disclosure = str(ab.get("disclosure") or "")
        if not disclosure or not any(k in disclosure.lower() for k in ("自评", "self")):
            errs.append("self_eval requires explicit disclosure containing 自评/self")
    if not isinstance(ab.get("cases"), list) or len(ab.get("cases", [])) < 3:
        errs.append("ab_eval.cases needs at least 3 evaluated cases")
    else:
        for i, c in enumerate(ab["cases"], 1):
            for k in ("case_id", "baseline", "with_skill", "winner"):
                if k not in c:
                    errs.append(f"ab_eval.cases[{i}] missing {k}")
            if c.get("winner") not in {"skill", "baseline", "tie"}:
                errs.append(f"ab_eval.cases[{i}] invalid winner")
    if not ab.get("rubric"):
        errs.append("ab_eval.rubric missing")
    return errs


def run_eval(run_dir: Path, skip_selftest: bool = False):
    run_dir = run_dir.resolve()
    errors, warnings = [], []
    selftest = None
    if skip_selftest or os.environ.get("KBDD_EVAL_SKIP_SELFTEST") == "1":
        selftest = {"pass": True, "skipped": True, "reason": "KBDD_EVAL_SKIP_SELFTEST=1"}
    else:
        selftest = run_selftest(full=True)
        if not selftest.get("pass"):
            errors.append("bundled selftest --full failed")

    gate_dir = run_dir / "review" / "gates"
    dd = load_json(gate_dir / "dd_gate.json")
    if not dd:
        errors.append("review/gates/dd_gate.json missing; run dd-check first")
    elif not dd.get("pass"):
        errors.append("dd_gate is not pass")

    skill_files = sorted(gate_dir.glob("skill_gate_*.json")) if gate_dir.is_dir() else []
    skill_summaries = []
    if not skill_files:
        errors.append("no skill_gate_*.json found; run skill-check first")
    for sf in skill_files:
        g = load_json(sf, {}) or {}
        skill_summaries.append({"file": sf.name, "skill": g.get("skill"), "pass": g.get("pass"), "package_digest": g.get("package_digest")})
        if not g.get("pass"):
            errors.append(f"{sf.name} is not pass")
    names = {s.get("skill") for s in skill_summaries}
    if "kb-dd-distill" not in names:
        errors.append("skill gate for kb-dd-distill missing")
    theme_skills = [s for s in names if s and s != "kb-dd-distill"]
    if not theme_skills:
        errors.append("no theme skill gate found (e.g. ai-kb-engineering)")

    ab = load_json(run_dir / "review" / "ab_eval.json")
    one_meta = load_json(run_dir / "one.json", {}) or {}
    single_source = bool(one_meta.get("mode") == "single_source")
    errors.extend(_validate_ab(ab, single_source=single_source))

    result = {
        "gate": "eval", "checked_at": now_iso(), "pass": len(errors) == 0,
        "single_source": single_source,
        "errors": errors, "warnings": warnings,
        "selftest": {k: v for k, v in (selftest or {}).items() if k not in {"output", "result"}},
        "selftest_summary": (selftest or {}).get("result", {}).get("summary") if isinstance((selftest or {}).get("result"), dict) else None,
        "dd_gate": {"present": bool(dd), "pass": bool(dd and dd.get("pass"))},
        "skill_gates": skill_summaries,
        "ab_eval": {"status": ab.get("status") if isinstance(ab, dict) else None, "cases": len(ab.get("cases", [])) if isinstance(ab, dict) else 0, "evaluator": ab.get("evaluator") if isinstance(ab, dict) else None},
    }
    gate_dir.mkdir(parents=True, exist_ok=True)
    dump_json(gate_dir / "eval_gate.json", result)
    return result


def cmd_eval(args) -> int:
    ensure_utf8_stdout()
    res = run_eval(Path(args.run).resolve(), skip_selftest=bool(getattr(args, "skip_selftest", False)))
    if getattr(args, "json", False):
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"eval {'PASS' if res['pass'] else 'FAIL'}: selftest={'skip' if res['selftest'].get('skipped') else ('pass' if res['selftest'].get('pass') else 'fail')} dd={'pass' if res['dd_gate']['pass'] else 'fail'} skills={sum(1 for s in res['skill_gates'] if s['pass'])}/{len(res['skill_gates'])} ab={res['ab_eval'].get('status')} cases={res['ab_eval'].get('cases')} errors={len(res['errors'])}")
        for e in res["errors"]:
            print("  ERROR:", e)
    return 0 if res["pass"] else 1
