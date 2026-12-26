#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline contract / golden / fail evals for kb-dd-distill. Standard library only."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_SKILL_DIR = HERE.parent
FIX = HERE / "fixtures"
DEMO = HERE.parent / "examples" / "demo-corpus"


def snapshot_tree(root: Path, skip_parts=("_run",)):
    rows = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if any(part in rel.split("/") for part in skip_parts):
            continue
        rows.append((rel, p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest()))
    return rows


def run_cmd(skill_dir: Path, args, env_extra=None, timeout=240):
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    if env_extra:
        env.update(env_extra)
    cmd = [sys.executable, str(skill_dir / "kbdd.py")] + list(args)
    try:
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace", env=env)
        return cp.returncode, cp.stdout, cp.stderr
    except Exception as exc:
        return 99, "", f"{type(exc).__name__}: {exc}"


def load_json(p: Path, default=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def read_jsonl(p: Path):
    rows = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def copy_replace(src: Path, dst: Path, replacements):
    dst.parent.mkdir(parents=True, exist_ok=True)
    txt = src.read_text(encoding="utf-8")
    for k, v in replacements.items():
        txt = txt.replace(k, v)
    dst.write_text(txt, encoding="utf-8")


def seed_demo_run(run_dir: Path, src_guide: str, src_repo: str):
    for p in sorted(FIX.joinpath("demo-run").rglob("*")):
        if p.is_file():
            rel = p.relative_to(FIX / "demo-run")
            dst = run_dir / rel
            if p.suffix in {".jsonl", ".md", ".json"}:
                copy_replace(p, dst, {"{{SRC_GUIDE}}": src_guide, "{{SRC_REPO}}": src_repo})
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, dst)


def run_all(skill_dir: Path, full: bool):
    cases = []

    def record(cid, name, fn):
        try:
            ok, detail = fn()
        except Exception as exc:
            ok, detail = False, f"unexpected {type(exc).__name__}: {exc}"
        cases.append({"id": cid, "name": name, "pass": bool(ok), "detail": "" if ok else (detail or "failed")})
        return ok

    with tempfile.TemporaryDirectory(prefix="kbdd_selftest_") as td:
        tmp = Path(td)
        corpus = tmp / "corpus"
        shutil.copytree(DEMO, corpus)
        expected_files = sum(1 for p in corpus.rglob("*") if p.is_file())
        snapshot_before = snapshot_tree(corpus)
        run_dir = corpus / "_run"
        state = {}

        def t_doctor():
            out = tmp / "env_lock.json"
            rc, so, se = run_cmd(skill_dir, ["doctor", "--json", "--out", str(out)])
            if rc != 0:
                return False, f"rc={rc} {so} {se}"
            d = load_json(out) or {}
            ok = d.get("blocking") is False and d.get("tier") in {"full", "core_only_degraded"} and d.get("version") == (skill_dir / "VERSION").read_text(encoding="utf-8").strip()
            return ok, f"tier={d.get('tier')} blocking={d.get('blocking')}"
        record("T01", "doctor contract", t_doctor)

        def t_inventory():
            rc, so, se = run_cmd(skill_dir, ["inventory", "--root", str(corpus), "--run", str(run_dir)])
            if rc != 0:
                return False, f"rc={rc} {so} {se}"
            s = load_json(run_dir / "inventory" / "summary.json") or {}
            ok = (s.get("files_total") == expected_files and s.get("hashed_files") == expected_files
                  and s.get("archives", {}).get("count") == 2
                  and s.get("duplicates", {}).get("archive_groups") == 1
                  and s.get("duplicates", {}).get("exact_groups", 0) >= 1
                  and any(e.get("reason") == "run_output_dir" for e in s.get("excluded_dirs", []))
                  and (run_dir / "inventory" / "coverage.md").is_file()
                  and (run_dir / "inventory" / "archive_entries.jsonl").is_file())
            if not ok:
                return False, f"summary mismatch: files={s.get('files_total')} expected={expected_files} archives={s.get('archives')} dups={s.get('duplicates')}"
            if snapshot_tree(corpus) != snapshot_before:
                return False, "source tree changed during inventory"
            state["inventory_digest"] = s.get("inventory_digest")
            return True, ""
        record("T02", "inventory contract + read-only", t_inventory)

        def t_triage():
            rc, so, se = run_cmd(skill_dir, ["triage", "--run", str(run_dir), "--pilot", str(FIX / "demo-pilot.json")])
            if rc != 0:
                return False, f"rc={rc} {so} {se}"
            rows = read_jsonl(run_dir / "registry" / "sources.jsonl")
            by = {r["rel_path"]: r for r in rows}
            pilot = load_json(run_dir / "registry" / "pilot_sources.json") or {}
            ok = (len(pilot.get("deep_dd_archives", [])) == 1 and pilot["deep_dd_archives"][0]["rel_path"] == "repo/demo-repo.zip"
                  and len(pilot.get("deep_dd_docs", [])) == 1 and pilot["deep_dd_docs"][0]["rel_path"] == "docs/guide.md"
                  and len(pilot.get("output_review", [])) == 1 and pilot["output_review"][0]["rel_path"] == "derived/report.md"
                  and by["duplicates/demo-repo-copy.zip"]["lane"] == "duplicate"
                  and by["duplicates/demo-repo-copy.zip"]["duplicate_of"] == by["repo/demo-repo.zip"]["source_id"]
                  and by["restricted/fanqiang-demo.txt"]["rights_level"] == "R2" and by["restricted/fanqiang-demo.txt"]["route"] == "blocked"
                  and by["installer/demo-installer.exe"]["route"] == "blocked_execution"
                  and by["cache/old.body"]["lane"] == "cache"
                  and not (load_json(run_dir / "registry" / "route_plan.json") or {}).get("unmatched"))
            if not ok:
                return False, f"pilot={[x['rel_path'] for x in pilot.get('deep_dd_archives', [])]}, copy={by.get('duplicates/demo-repo-copy.zip', {}).get('duplicate_of')}, restricted={by.get('restricted/fanqiang-demo.txt', {}).get('rights_level')}"
            state["src_guide"] = pilot["deep_dd_docs"][0]["source_id"]
            state["src_repo"] = pilot["deep_dd_archives"][0]["source_id"]
            return True, ""
        record("T03", "triage routing / rights / duplicate canonicalization", t_triage)

        def t_extract():
            rc, so, se = run_cmd(skill_dir, ["extract", "--run", str(run_dir), "--all-pilot"])
            if rc != 0:
                return False, f"rc={rc} {so} {se}"
            prof_p = run_dir / "work" / "repo_profiles" / f"{state['src_repo']}.json"
            prof = load_json(prof_p) or {}
            doc_p = run_dir / "work" / "extracted" / state["src_guide"] / "source.txt"
            man = load_json(run_dir / "work" / "extracted" / state["src_guide"] / "manifest.json") or {}
            ok = (prof.get("license", {}).get("class") == "MIT"
                  and (prof.get("readme") or {}).get("title") == "Demo Repo"
                  and prof.get("signal_summary", {}).get("subprocess_or_shell", 0) >= 1
                  and doc_p.is_file() and doc_p.stat().st_size > 20)
            if not ok:
                return False, f"profile license={prof.get('license')} title={(prof.get('readme') or {}).get('title')} signals={prof.get('signal_summary')} doc={doc_p.exists()}"
            if full:
                node = shutil.which("node")
                if node and man.get("engine") != "node_extract_text":
                    return False, f"Node available but doc extraction engine={man.get('engine')}"
                if not node and not man.get("degraded"):
                    return False, "Node missing but doc extraction not marked degraded"
            return True, ""
        record("T04", "extract: Node doc extraction + static repo profile", t_extract)

        if "src_guide" not in state or "src_repo" not in state:
            cases.append({"id": "T05", "name": "seed golden run", "pass": False, "detail": "triage did not produce source ids"})
            return finish(cases, full)
        seed_demo_run(run_dir, state["src_guide"], state["src_repo"])

        def t_dd_golden():
            rc, so, se = run_cmd(skill_dir, ["dd-check", "--run", str(run_dir)])
            g = load_json(run_dir / "review" / "gates" / "dd_gate.json") or {}
            ok = rc == 0 and g.get("pass") is True and g.get("claims_total") == 7 and g.get("method_atoms") == 3
            return ok, f"rc={rc} claims={g.get('claims_total')} methods={g.get('method_atoms')} errors={g.get('errors', [])[:2]} {se}"
        record("T05", "dd-check golden run passes", t_dd_golden)

        def t_dd_fail_no_evidence():
            bad = tmp / "bad_run_no_evidence"
            shutil.copytree(run_dir, bad)
            cf = bad / "reports" / "demo-guide.claims.jsonl"
            with open(cf, "a", encoding="utf-8") as f:
                f.write(json.dumps({"claim_id": "C-BAD-001", "source_id": state["src_guide"], "claim": "无证据的决定性断言", "claim_type": "fact", "verdict": "supported", "confidence": "high", "evidence": [], "notes": "fixture"}, ensure_ascii=False) + "\n")
            rc, so, se = run_cmd(skill_dir, ["dd-check", "--run", str(bad)])
            return rc == 1 and ("no evidence" in so + se), f"rc={rc} out={(so + se)[-300:]}"
        record("T06", "dd-check fail: decisive claim without evidence", t_dd_fail_no_evidence)

        def t_dd_fail_bad_evidence():
            bad = tmp / "bad_run_evidence"
            shutil.copytree(run_dir, bad)
            cf = bad / "reports" / "demo-guide.claims.jsonl"
            rows = read_jsonl(cf)
            rows[0]["evidence"][0]["path"] = "docs/missing.md"
            cf.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
            rc, so, se = run_cmd(skill_dir, ["dd-check", "--run", str(bad)])
            return rc == 1 and ("not found" in so + se), f"rc={rc} out={(so + se)[-300:]}"
        record("T07", "dd-check fail: unresolved evidence ref", t_dd_fail_bad_evidence)

        def t_dd_fail_section():
            bad = tmp / "bad_run_section"
            shutil.copytree(run_dir, bad)
            rp = bad / "reports" / "demo-guide.dd.md"
            txt = rp.read_text(encoding="utf-8")
            idx = txt.find("## 7. 自检评分")
            rp.write_text(txt[:idx] if idx > 0 else txt, encoding="utf-8")
            rc, so, se = run_cmd(skill_dir, ["dd-check", "--run", str(bad)])
            return rc == 1 and ("missing required section" in so + se), f"rc={rc} out={(so + se)[-300:]}"
        record("T08", "dd-check fail: missing required report section", t_dd_fail_section)

        # theme skill inside run
        shutil.copytree(FIX / "golden-skill", run_dir / "skills" / "golden-skill")

        def t_skill_golden():
            rc, so, se = run_cmd(skill_dir, ["skill-check", "--skill", str(run_dir / "skills" / "golden-skill"), "--run", str(run_dir), "--profile", "theme", "--json"])
            try:
                res = json.loads(so)
            except Exception:
                res = {}
            ok = rc == 0 and res.get("pass") is True and len(res.get("stats", {}).get("methods_referenced", [])) == 3 and all(g.get("status") == "pass" for g in res.get("gates", {}).values())
            return ok, f"rc={rc} errors={res.get('errors', [])[:3]} {se[-200:]}"
        record("T09", "skill-check golden theme skill passes all gates", t_skill_golden)

        def t_skill_fail_lint():
            dst = tmp / "bad-lint-skill"
            shutil.copytree(FIX / "bad-lint-skill", dst)
            rc, so, se = run_cmd(skill_dir, ["skill-check", "--skill", str(dst), "--profile", "theme"])
            txt = so + se
            return rc == 1 and ("placeholder marker" in txt and "broken local link" in txt), f"rc={rc} out={txt[-400:]}"
        record("T10", "skill-check fail: lint placeholder + broken link", t_skill_fail_lint)

        def t_skill_fail_overlap():
            dst = tmp / "bad-overlap-skill"
            shutil.copytree(FIX / "bad-overlap-skill", dst)
            rc, so, se = run_cmd(skill_dir, ["skill-check", "--skill", str(dst), "--profile", "theme", "--r1-dir", str(FIX / "r1_sources")])
            txt = so + se
            return rc == 1 and ("R1 verbatim overlap detected" in txt), f"rc={rc} out={txt[-400:]}"
        record("T11", "skill-check fail: R1 verbatim overlap", t_skill_fail_overlap)

        def t_skill_fail_quote():
            dst = tmp / "bad-quote-skill"
            shutil.copytree(FIX / "bad-quote-skill", dst)
            rc, so, se = run_cmd(skill_dir, ["skill-check", "--skill", str(dst), "--profile", "theme"])
            txt = so + se
            return rc == 1 and ("blockquote exceeds" in txt), f"rc={rc} out={txt[-400:]}"
        record("T12", "skill-check fail: long quote budget", t_skill_fail_quote)

        def t_skill_fail_binary():
            dst = tmp / "golden-skill-with-binary"
            shutil.copytree(FIX / "golden-skill", dst)
            (dst / "SKILL.md").write_text((dst / "SKILL.md").read_text(encoding="utf-8").replace("name: golden-skill", "name: golden-skill-with-binary"), encoding="utf-8")
            (dst / "docs").mkdir()
            (dst / "docs" / "leak.pdf").write_bytes(b"%PDF-1.4 fake")
            rc, so, se = run_cmd(skill_dir, ["skill-check", "--skill", str(dst), "--profile", "theme"])
            txt = so + se
            return rc == 1 and ("disallowed binary" in txt), f"rc={rc} out={txt[-400:]}"
        record("T13", "skill-check fail: binary/source file leak", t_skill_fail_binary)

        def t_skill_source():
            rc, so, se = run_cmd(skill_dir, ["skill-check", "--skill", str(skill_dir), "--run", str(run_dir), "--profile", "source", "--json"])
            try:
                res = json.loads(so)
            except Exception:
                res = {}
            ok = rc == 0 and res.get("pass") is True
            return ok, f"rc={rc} errors={res.get('errors', [])[:5]} {se[-200:]}"
        record("T14", "skill-check source package passes all gates", t_skill_source)

        def t_eval_golden():
            rc, so, se = run_cmd(skill_dir, ["eval", "--run", str(run_dir)], env_extra={"KBDD_EVAL_SKIP_SELFTEST": "1"})
            g = load_json(run_dir / "review" / "gates" / "eval_gate.json") or {}
            return rc == 0 and g.get("pass") is True, f"rc={rc} errors={g.get('errors')} out={(so + se)[-300:]}"
        record("T15", "eval gate golden run passes", t_eval_golden)

        def t_finalize_golden():
            rc, so, se = run_cmd(skill_dir, ["finalize", "--run", str(run_dir)])
            p = load_json(run_dir / "review" / "review_packet.json") or {}
            gate_digest = (load_json(run_dir / "review" / "gates" / "skill_gate_golden-skill.json") or {}).get("package_digest")
            dg = {d.get("name"): d.get("sha256") for d in (p.get("artifacts", {}) or {}).get("deliverables", [])}
            ok = (rc == 0 and p.get("pass") is True and (run_dir / "review" / "review_packet.md").is_file()
                  and (run_dir / "review" / "handoff.md").is_file()
                  and (run_dir / "graph" / "nodes.jsonl").is_file() and (run_dir / "graph" / "edges.jsonl").is_file()
                  and p.get("coverage", {}).get("source_readonly_verified") is True
                  and (run_dir / "graph" / "index.md").is_file()
                  and dg.get("golden-skill") == gate_digest)
            return ok, f"rc={rc} errors={p.get('errors')} digest_match={dg.get('golden-skill') == gate_digest} out={(so + se)[-300:]}"
        record("T16", "finalize builds graph + review packet, read-only verified", t_finalize_golden)

        def t_eval_fail_pending_ab():
            bad = tmp / "bad_run_ab"
            shutil.copytree(run_dir, bad)
            ab = load_json(bad / "review" / "ab_eval.json")
            ab["status"] = "pending"
            (bad / "review" / "ab_eval.json").write_text(json.dumps(ab, ensure_ascii=False, indent=2), encoding="utf-8")
            rc, so, se = run_cmd(skill_dir, ["eval", "--run", str(bad)], env_extra={"KBDD_EVAL_SKIP_SELFTEST": "1"})
            return rc == 1 and ("pending is not accepted" in so + se), f"rc={rc} out={(so + se)[-300:]}"
        record("T17", "eval gate fail: pending A/B record rejected", t_eval_fail_pending_ab)

        def t_install():
            target = tmp / "installed_skills"
            cp = subprocess.run([sys.executable, str(skill_dir / "install.py"), "--target", str(target), "--skip-selftest"], capture_output=True, text=True, timeout=120, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
            inst = target / "kb-dd-distill"
            ok = cp.returncode == 0 and (inst / "kbdd.py").is_file() and (inst / "SKILL.md").is_file() and not (inst / "inventory").exists()
            if ok:
                rc, so, se = run_cmd(inst, ["doctor", "--json"])
                ok = rc == 0 and (load_json_text(so) or {}).get("blocking") is False
            if ok:
                # regression: a cloned repo installed as a skill carries .git/; gates must ignore it
                (inst / ".git").mkdir()
                (inst / ".git" / "junk.pack").write_bytes(b"\x00\x01")
                rc2, so2, se2 = run_cmd(inst, ["skill-check", "--skill", str(inst), "--profile", "source", "--json"])
                g2 = load_json_text(so2) or {}
                ok = rc2 == 0 and g2.get("pass") is True
            return ok, f"rc={cp.returncode} out={(cp.stdout + cp.stderr)[-300:]} skills={locals().get('so2', '')[-200:]}"
        record("T18", "install.py installs clean copy; installed doctor works", t_install)

        def t_zero_dep():
            stdlib = set(getattr(sys, "stdlib_module_names", set())) | {"kbdd", "common", "doctor", "inventory", "triage", "extract", "ddcheck", "skillcheck", "evalcmd", "finalize", "cli", "repoprobe", "__future__"}
            local = {"kbdd", "common", "doctor", "inventory", "triage", "extract", "ddcheck", "skillcheck", "evalcmd", "finalize", "cli", "repoprobe", "kbdd.py", "install.py", "run_evals.py"}
            py_files = list((skill_dir / "kbdd").glob("*.py")) + [skill_dir / "kbdd.py", skill_dir / "install.py", skill_dir / "evals" / "run_evals.py"]
            bad = []
            for p in py_files:
                try:
                    tree = ast.parse(p.read_text(encoding="utf-8"))
                except Exception as exc:
                    bad.append(f"{p.name}: parse {exc}")
                    continue
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for a in node.names:
                            top = a.name.split(".")[0]
                            if top not in stdlib and top not in local:
                                bad.append(f"{p.name}: {a.name}")
                    elif isinstance(node, ast.ImportFrom):
                        if node.level and node.level > 0:
                            continue
                        top = (node.module or "").split(".")[0]
                        if top and top not in stdlib and top not in local:
                            bad.append(f"{p.name}: {node.module}")
            js = (skill_dir / "lib" / "extract-text.mjs").read_text(encoding="utf-8", errors="replace")
            for spec in re.findall(r"from\s+['\"]([^'\"]+)['\"]", js):
                if not spec.startswith("node:"):
                    bad.append(f"extract-text.mjs: {spec}")
            return not bad, "; ".join(bad[:10])
        record("T19", "zero third-party dependencies (Python stdlib + Node builtins)", t_zero_dep)

        def t_hygiene():
            bad = []
            for p in skill_dir.rglob("*"):
                if "__pycache__" in p.parts or p.suffix in {".pyc", ".pyo"}:
                    bad.append(str(p.relative_to(skill_dir)))
            if (DEMO / "_run").exists():
                bad.append("examples/demo-corpus/_run exists")
            return not bad, ", ".join(bad[:5])
        record("T20", "package hygiene: no bytecode cache in source package", t_hygiene)

    return finish(cases, full)


def load_json_text(text: str):
    try:
        return json.loads(text)
    except Exception:
        return None


def finish(cases, full):
    passed = sum(1 for c in cases if c["pass"])
    return {
        "tool": "kb-dd-distill", "full": bool(full),
        "summary": {"total": len(cases), "pass": passed, "fail": len(cases) - passed},
        "cases": cases,
    }


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill-dir", default=str(DEFAULT_SKILL_DIR))
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    res = run_all(Path(args.skill_dir).resolve(), args.full)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"selftest: total={res['summary']['total']} pass={res['summary']['pass']} fail={res['summary']['fail']}")
        for c in res["cases"]:
            print(("PASS " if c["pass"] else "FAIL ") + c["id"] + " " + c["name"] + ("" if c["pass"] else " — " + c["detail"]))
    return 0 if res["summary"]["fail"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
