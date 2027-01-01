# -*- coding: utf-8 -*-
"""Deterministic skill gates: lint, ground, rights."""
from __future__ import annotations

import ast
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

from .common import (
    dump_json, ensure_utf8_stdout, load_json, now_iso, read_jsonl, sha256_file,
)
from .ddcheck import cjk_count, en_word_count, quote_over_limit, validate_evidence
from . import contracts

ALLOWED_EXT = {".md", ".json", ".jsonl", ".yaml", ".yml", ".py", ".mjs", ".js", ".cjs", ".txt", ".sh", ".cmd", ".ps1", ".html", ".htm", ".csv", ".toml", ".in", ".cfg", ".gitignore", ""}
BINARY_EXT = {".pdf", ".epub", ".mobi", ".azw3", ".docx", ".pptx", ".exe", ".dmg", ".apk", ".msi", ".mp4", ".mov", ".jpg", ".jpeg", ".png", ".gif", ".webp", ".woff", ".woff2", ".ttf", ".otf", ".ico", ".pyc", ".pyo"}
PLACEHOLDER_RE = re.compile(r"\b(TODO|FIXME|TBD|PLACEHOLDER)\b")
METHOD_RE = re.compile(r"\bM-[A-Z0-9][A-Z0-9-]{2,}\b")
DISALLOWED_LICENSE_RE = re.compile(r"GNU (AFFERO )?GENERAL PUBLIC LICENSE|SPDX-License-Identifier:\s*(A?GPL|LGPL)", re.I)
CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]")
EN_WORD_RE = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")
TEXT_SCAN_EXT = {".md", ".py", ".mjs", ".js", ".json", ".jsonl", ".txt", ".yml", ".yaml", ".html", ".htm", ".sh"}


def _parse_frontmatter(text: str):
    errs = []
    if not text.startswith("---"):
        return {}, text, ["SKILL.md must start with YAML frontmatter delimited by ---"]
    lines = text.splitlines()
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return {}, text, ["SKILL.md frontmatter is not closed with ---"]
    fm_lines = lines[1:end]
    body = "\n".join(lines[end + 1:])
    data = {}
    i = 0
    while i < len(fm_lines):
        line = fm_lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            errs.append(f"frontmatter line {i + 2}: unsupported syntax")
            i += 1
            continue
        key, val = m.group(1), m.group(2).strip()
        if val in {"|", ">", "|-", ">-"}:
            buf = []
            i += 1
            while i < len(fm_lines) and (fm_lines[i].startswith((" ", "\t")) or not fm_lines[i].strip()):
                buf.append(fm_lines[i].strip())
                i += 1
            data[key] = ("\n" if val.startswith("|") else " ").join(x for x in buf if x).strip()
            continue
        if len(val) >= 2 and val[0] == val[-1] and val[0] in {"'", '"'}:
            val = val[1:-1]
        data[key] = val
        i += 1
    return data, body, errs


def _iter_package_files(skill_dir: Path):
    for p in sorted(skill_dir.rglob("*")):
        if p.is_file():
            rel_parts = p.relative_to(skill_dir).parts
            if ".git" in rel_parts:
                continue
            yield p


def _in_fixture_area(rel: str) -> bool:
    r = rel.replace("\\", "/")
    return r.startswith("examples/") or r.startswith("evals/")


def _normalize_for_overlap(text: str, cjk_n=20, en_n=12):
    out = set()
    cjk = "".join(CJK_RUN_RE.findall(text))
    if len(cjk) >= cjk_n:
        for i in range(len(cjk) - cjk_n + 1):
            out.add(("cjk", cjk[i:i + cjk_n]))
    words = EN_WORD_RE.findall(text.lower())
    if len(words) >= en_n:
        for i in range(len(words) - en_n + 1):
            out.add(("en", " ".join(words[i:i + en_n])))
    return out


def _load_text_for_overlap(path: Path, limit: int = 1_500_000) -> str:
    try:
        if path.stat().st_size > limit:
            return ""
        return path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def _build_r1_index(r1_dir: Path | None, whitelist):
    if not r1_dir or not r1_dir.is_dir():
        return None
    texts = []
    for p in sorted(r1_dir.rglob("*")):
        if p.is_file() and p.suffix.lower() in {".md", ".txt", ".html", ".htm", ".rst"}:
            texts.append(p)
    if not texts:
        return None
    wl = [w for w in (whitelist or []) if w]
    idx = set()
    for p in texts:
        t = _load_text_for_overlap(p)
        for w in wl:
            t = t.replace(w, " ")
        idx |= _normalize_for_overlap(t)
    return idx


def _overlap_line_numbers(text: str, r1_idx, cjk_n=20, en_n=12):
    """Return {line_no: hits} for normalized n-grams that match the R1 index."""
    hits = {}

    def add(seq, line_of, n, kind):
        for i in range(len(seq) - n + 1):
            if kind == "cjk":
                w = "".join(seq[i:i + n])
            else:
                w = " ".join(seq[i:i + n])
            if (kind, w) in r1_idx:
                ln = line_of[i]
                hits[ln] = hits.get(ln, 0) + 1

    cjk_seq, cjk_lines = [], []
    word_seq, word_lines = [], []
    for li, line in enumerate(text.splitlines(), 1):
        for ch in CJK_RUN_RE.findall(line):
            cjk_seq.append(ch)
            cjk_lines.append(li)
        for w in EN_WORD_RE.findall(line.lower()):
            word_seq.append(w)
            word_lines.append(li)
    add(cjk_seq, cjk_lines, cjk_n, "cjk")
    add(word_seq, word_lines, en_n, "en")
    return hits


def _scan_quotes_and_overlap(skill_dir: Path, r1_idx, r1_dir: Path | None):
    quote_errors, overlap_hits = [], []
    total_cjk, total_words, block_count = 0, 0, 0
    for p in _iter_package_files(skill_dir):
        rel = p.relative_to(skill_dir).as_posix()
        if _in_fixture_area(rel):
            continue
        low = rel.lower()
        if p.suffix.lower() == ".md" and not (low.endswith("license") or low.endswith("license.md") or low.endswith("notice.md")):
            text = _load_text_for_overlap(p)
            lines = text.splitlines()
            blocks, cur = [], []
            for ln in lines:
                if re.match(r"^\s*>\s?", ln):
                    cur.append(re.sub(r"^\s*>\s?", "", ln))
                else:
                    if cur:
                        blocks.append("\n".join(cur))
                        cur = []
            if cur:
                blocks.append("\n".join(cur))
            for b in blocks:
                block_count += 1
                c, w = cjk_count(b), en_word_count(b)
                total_cjk += c
                total_words += w
                if quote_over_limit(b):
                    quote_errors.append(f"{rel}: blockquote exceeds single-quote limit (80 CJK / 50 EN words)")
        if r1_idx and p.suffix.lower() in TEXT_SCAN_EXT and not (low.endswith("license") or low.endswith("notice.md")):
            t = _load_text_for_overlap(p, 2_000_000)
            sh = _normalize_for_overlap(t)
            inter = sh & r1_idx
            if inter:
                kinds = sorted({k for k, _ in inter})
                line_hits = _overlap_line_numbers(t, r1_idx)
                overlap_hits.append({"file": rel, "windows": len(inter), "kinds": kinds, "sample_hash": hashlib.sha256(sorted(v for _, v in inter)[0].encode("utf-8")).hexdigest()[:12], "lines": sorted(line_hits)[:30]})
    if total_cjk > 200 or total_words > 120:
        quote_errors.append(f"total quote budget exceeded: cjk={total_cjk}/200 en_words={total_words}/120")
    return {"blockquotes": block_count, "cjk_chars": total_cjk, "en_words": total_words, "errors": quote_errors}, overlap_hits


def check_skill(skill_dir: Path, run_dir: Path | None = None, profile: str = "auto", r1_dir: Path | None = None):
    skill_dir = skill_dir.resolve()
    run_dir = run_dir.resolve() if run_dir else None
    errors_by_gate = {"lint": [], "ground": [], "rights": [], "contract": []}
    warnings_by_gate = {"lint": [], "ground": [], "rights": [], "contract": []}
    stats = {"files": 0, "skill_md_lines": 0, "methods_referenced": [], "r1_overlap_hits": 0, "blockquotes": 0}

    if not skill_dir.is_dir():
        return {"gate": "skill", "skill": skill_dir.name, "pass": False, "errors": [f"skill dir not found: {skill_dir}"], "gates": {}}
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        errors_by_gate["lint"].append("SKILL.md missing")
        fm, body = {}, ""
    else:
        text = skill_md.read_text(encoding="utf-8", errors="replace")
        fm, body, ferrs = _parse_frontmatter(text)
        errors_by_gate["lint"].extend(ferrs)
        stats["skill_md_lines"] = len(body.splitlines())
        if len(body.splitlines()) > 500:
            errors_by_gate["lint"].append(f"SKILL.md body exceeds 500 lines ({len(body.splitlines())})")
        name = fm.get("name", "")
        desc = fm.get("description", "")
        if not name:
            errors_by_gate["lint"].append("frontmatter missing name")
        elif not re.match(r"^[a-z0-9][a-z0-9-]{1,63}$", name):
            errors_by_gate["lint"].append("name must be lowercase letters, digits and hyphens (2-64 chars)")
        elif name != skill_dir.name:
            errors_by_gate["lint"].append(f"name '{name}' does not match directory '{skill_dir.name}'")
        if not desc:
            errors_by_gate["lint"].append("frontmatter missing description")
        elif len(desc) < 30:
            errors_by_gate["lint"].append("description too short (<30 chars)")
        elif len(desc) > 1024:
            errors_by_gate["lint"].append("description exceeds 1024 chars")
        for k in fm:
            if k not in {"name", "description"}:
                errors_by_gate["lint"].append(f"unsupported frontmatter key: {k} (only name and description allowed)")
        # markdown links
        for m in re.finditer(r"\[[^\]]*\]\(([^)]+)\)", text):
            target = m.group(1).strip().split()[0].strip("<>")
            if not target or target.startswith(("#", "http://", "https://", "mailto:")):
                continue
            target_path = target.split("#", 1)[0]
            if not target_path:
                continue
            if target_path.startswith("/") or ".." in Path(target_path).parts:
                errors_by_gate["lint"].append(f"link escapes skill directory: {target}")
                continue
            if not (skill_dir / target_path).exists():
                errors_by_gate["lint"].append(f"broken local link: {target}")

    pkg_name = (fm.get("name") if skill_md.is_file() else None) or skill_dir.name
    if profile == "auto":
        profile = "source" if pkg_name == "kb-dd-distill" else "theme"

    # file walk / static lint
    total_bytes = 0
    file_digests = []
    py_checked = js_checked = 0
    node = shutil.which("node")
    for p in _iter_package_files(skill_dir):
        rel = p.relative_to(skill_dir).as_posix()
        ext = p.suffix.lower()
        stats["files"] += 1
        total_bytes += p.stat().st_size
        file_digests.append(f"{rel}|{sha256_file(p)}")
        in_fix = _in_fixture_area(rel)
        if "__pycache__" in p.parts or ext in {".pyc", ".pyo"}:
            errors_by_gate["lint"].append(f"cache artifact in package: {rel}")
        if ext in BINARY_EXT and not in_fix:
            errors_by_gate["lint"].append(f"disallowed binary/document file outside examples/evals: {rel}")
            continue
        if ext not in ALLOWED_EXT and ext not in BINARY_EXT and not in_fix:
            warnings_by_gate["lint"].append(f"non-standard file extension: {rel}")
        if not in_fix and ("grounding" in p.name.lower() or p.name.lower() == "source.txt"):
            errors_by_gate["lint"].append(f"grounding/source text must not be packaged: {rel}")
        if ext == ".py":
            try:
                ast.parse(p.read_text(encoding="utf-8", errors="replace"), filename=rel)
                py_checked += 1
            except SyntaxError as exc:
                errors_by_gate["lint"].append(f"python syntax error in {rel}: {exc}")
        elif ext in {".js", ".mjs", ".cjs"} and not in_fix:
            if node:
                try:
                    cp = subprocess.run([node, "--check", str(p)], capture_output=True, text=True, timeout=30, encoding="utf-8", errors="replace")
                    if cp.returncode != 0:
                        errors_by_gate["lint"].append(f"node syntax error in {rel}: {(cp.stderr or '')[-300:]}")
                    else:
                        js_checked += 1
                except Exception as exc:
                    warnings_by_gate["lint"].append(f"node --check failed for {rel}: {exc}")
            else:
                warnings_by_gate["lint"].append("node missing; JS syntax not checked")
        is_core = rel.startswith(("kbdd/", "lib/"))
        if ext in {".py", ".mjs", ".js", ".cjs", ".sh"} and not in_fix and not is_core:
            txt = _load_text_for_overlap(p, 500_000)
            if DISALLOWED_LICENSE_RE.search(txt):
                errors_by_gate["rights"].append(f"copyleft license marker in bundled code: {rel}")
        if ext in {".md", ".txt", ".py", ".mjs", ".js", ".json", ".yml", ".yaml"} and not in_fix and not is_core:
            txt = _load_text_for_overlap(p, 800_000)
            if PLACEHOLDER_RE.search(txt):
                errors_by_gate["lint"].append(f"placeholder marker found in {rel}: {PLACEHOLDER_RE.search(txt).group(0)}")
        if ext in {".md", ".txt", ".py", ".mjs", ".js", ".json", ".jsonl", ".yml", ".yaml", ".sh", ".toml", ".html", ".cfg"} and not in_fix and not is_core:
            txt = _load_text_for_overlap(p, 1_000_000)
            secret_hits = contracts.scan_secret_kinds(txt)
            if secret_hits:
                errors_by_gate["rights"].append(f"possible secret/PII pattern ({','.join(secret_hits)}) found in {rel}")

    # required files / notice
    notice = skill_dir / "NOTICE.md"
    if not notice.is_file() or len(notice.read_text(encoding="utf-8", errors="replace").strip()) < 20:
        errors_by_gate["lint"].append("NOTICE.md missing or too short")
    if not (skill_dir / "LICENSE").is_file():
        errors_by_gate["lint"].append("LICENSE file missing")
    if profile == "source":
        required = ["VERSION", "install.py", "kbdd.py", "kbdd/cli.py", "lib/extract-text.mjs", "evals/run_evals.py", "examples/demo-corpus"]
        for req in required:
            if not (skill_dir / req).exists():
                errors_by_gate["lint"].append(f"required source-package path missing: {req}")
        nt = notice.read_text(encoding="utf-8", errors="replace") if notice.is_file() else ""
        for token in ("longform-to-skill", "github-oss-dd", "wechat-clipping-dd", "twitter-longform-dd", "Apache-2.0"):
            if token not in nt:
                errors_by_gate["lint"].append(f"NOTICE.md missing upstream attribution token: {token}")

    # ground
    method_atoms = []
    if run_dir:
        mp = run_dir / "reuse" / "method_atoms.jsonl"
        if not mp.is_file():
            errors_by_gate["ground"].append("reuse/method_atoms.jsonl missing in run dir")
        else:
            try:
                method_atoms = read_jsonl(mp)
            except Exception as exc:
                errors_by_gate["ground"].append(f"method_atoms.jsonl invalid: {exc}")
        atoms = {m.get("method_id"): m for m in method_atoms}
        referenced = set()
        for p in _iter_package_files(skill_dir):
            rel = p.relative_to(skill_dir).as_posix()
            if _in_fixture_area(rel) or p.suffix.lower() not in TEXT_SCAN_EXT:
                continue
            if p.name in {"LICENSE", "NOTICE.md"}:
                continue
            referenced |= set(METHOD_RE.findall(_load_text_for_overlap(p, 800_000)))
        referenced = sorted(referenced)
        stats["methods_referenced"] = referenced
        for mid in referenced:
            if mid not in atoms:
                errors_by_gate["ground"].append(f"method id referenced but not in method_atoms.jsonl: {mid}")
        if profile == "theme" and len(referenced) < 3:
            errors_by_gate["ground"].append(f"theme skill must reference at least 3 method atoms (found {len(referenced)})")
        gp = run_dir / "work" / "grounding" / f"{pkg_name}.json"
        if profile != "theme" and not gp.is_file():
            warnings_by_gate["ground"].append("source package has no theme grounding ledger; method grounding not applicable")
        elif not gp.is_file():
            errors_by_gate["ground"].append(f"external grounding ledger missing: work/grounding/{pkg_name}.json")
        else:
            g = load_json(gp, {}) or {}
            if g.get("excluded_from_distribution") is not True:
                errors_by_gate["ground"].append("grounding ledger must set excluded_from_distribution=true")
            gids = set(g.get("method_ids") or [])
            missing = sorted(set(referenced) - gids)
            if missing:
                errors_by_gate["ground"].append("grounding ledger missing method ids: " + ", ".join(missing))
            inv = load_json(run_dir / "inventory" / "summary.json", {}) or {}
            root = Path(inv.get("root", ""))
            zcache = {}
            for mid in sorted(gids):
                m = atoms.get(mid)
                if not m:
                    errors_by_gate["ground"].append(f"grounding ledger references unknown method: {mid}")
                    continue
                evs = m.get("evidence") or []
                if not evs and m.get("claim_refs"):
                    pass
                for ev in evs:
                    ok, err = validate_evidence(ev, root, run_dir, zcache)
                    if not ok:
                        errors_by_gate["ground"].append(f"{mid}: evidence invalid: {err}")
            if referenced and gids and not (set(referenced) <= gids):
                errors_by_gate["ground"].append("not every referenced method is grounded in external ledger")
    else:
        warnings_by_gate["ground"].append("no --run supplied; external grounding gate skipped")
        if profile == "theme":
            # still require referenced IDs syntactically; cannot resolve atoms
            pass

    # rights
    r1_effective = r1_dir
    if r1_effective is None and run_dir:
        cand = run_dir / "work" / "grounding" / "r1_sources"
        if cand.is_dir():
            r1_effective = cand
    whitelist = []
    if run_dir:
        wl = load_json(run_dir / "registry" / "rights_whitelist.json", {}) or {}
        whitelist = wl.get("phrases", []) if isinstance(wl, dict) else []
    r1_idx = _build_r1_index(r1_effective, whitelist)
    qstats, overlap_hits = _scan_quotes_and_overlap(skill_dir, r1_idx, r1_effective)
    stats["blockquotes"] = qstats["blockquotes"]
    stats["r1_overlap_hits"] = sum(h["windows"] for h in overlap_hits)
    errors_by_gate["rights"].extend(qstats["errors"])
    for h in overlap_hits:
        lines_txt = ",".join(str(x) for x in h.get("lines", [])[:15])
        errors_by_gate["rights"].append(f"R1 verbatim overlap detected in {h['file']}: {h['windows']} window(s) kinds={','.join(h['kinds'])} sample={h['sample_hash']} lines={lines_txt}")
    rights_meta = {"overlap_status": "checked" if r1_idx is not None else "not_applicable", "r1_files": len(list(r1_effective.rglob("*"))) if r1_effective and r1_effective.is_dir() else 0, "whitelist_phrases": len(whitelist), "quote_budget": {"cjk_chars": qstats["cjk_chars"], "en_words": qstats["en_words"], "blockquotes": qstats["blockquotes"]}}

    # v1.2 contract / precision / mode gate (single-source runs with one_spec.json; legacy v1 accepted with warning)
    contract_meta = {"status": "not_applicable", "spec_schema": None, "skill_mode": None}
    if run_dir:
        one = load_json(run_dir / "one.json", {}) or {}
        spec = load_json(run_dir / "one_spec.json") or load_json(run_dir / "work" / "one" / "one_spec.json")
        if one.get("mode") == "single_source" and isinstance(spec, dict) and pkg_name == one.get("name"):
            try:
                c_errs, c_warn, c_info = contracts.validate_spec_contract(spec, one, spec.get("claims") or [], spec.get("method_atoms") or [])
                errors_by_gate["contract"].extend(c_errs)
                warnings_by_gate["contract"].extend(c_warn)
                contract_meta = {"status": "checked", "spec_schema": c_info.get("spec_schema"), "skill_mode": c_info.get("skill_mode"), "precision_counts": c_info.get("precision_counts"), "l2_heavy": c_info.get("l2_heavy")}
            except Exception as exc:
                errors_by_gate["contract"].append(f"contract gate error: {type(exc).__name__}: {exc}")
                contract_meta = {"status": "error"}
        else:
            warnings_by_gate["contract"].append("contract gate not applicable: no single-source one_spec matching this skill")
    else:
        warnings_by_gate["contract"].append("contract gate not applicable without --run context")

    gates = {}
    for g in ("lint", "ground", "rights", "contract"):
        gates[g] = {"status": "pass" if not errors_by_gate[g] else "fail", "errors": errors_by_gate[g], "warnings": warnings_by_gate[g]}
    all_errors = [f"[{g}] {e}" for g in ("lint", "ground", "rights", "contract") for e in errors_by_gate[g]]
    all_warnings = [f"[{g}] {w}" for g in ("lint", "ground", "rights", "contract") for w in warnings_by_gate[g]]
    result = {
        "gate": "skill", "skill": pkg_name, "profile": profile, "path": str(skill_dir), "checked_at": now_iso(),
        "pass": len(all_errors) == 0, "errors": all_errors, "warnings": all_warnings, "gates": gates,
        "stats": {**stats, "py_checked": py_checked, "js_checked": js_checked, "total_bytes": total_bytes, "rights": rights_meta, "contract": contract_meta},
        "package_digest": hashlib.sha256("\n".join(sorted(file_digests)).encode("utf-8")).hexdigest(),
    }
    return result


def cmd_skill_check(args) -> int:
    ensure_utf8_stdout()
    skill_dir = Path(args.skill).resolve()
    run_dir = Path(args.run).resolve() if getattr(args, "run", None) else None
    r1_dir = Path(args.r1_dir).resolve() if getattr(args, "r1_dir", None) else None
    res = check_skill(skill_dir, run_dir, getattr(args, "profile", "auto") or "auto", r1_dir)
    if run_dir:
        gate_dir = run_dir / "review" / "gates"
        gate_dir.mkdir(parents=True, exist_ok=True)
        dump_json(gate_dir / f"skill_gate_{res['skill']}.json", res)
    if getattr(args, "out", None):
        dump_json(Path(args.out), res)
    if getattr(args, "json", False):
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"skill-check {'PASS' if res['pass'] else 'FAIL'}: {res['skill']} profile={res.get('profile')} gates=" + ",".join(f"{k}:{v['status']}" for k, v in res.get("gates", {}).items()) + f" methods={len(res.get('stats', {}).get('methods_referenced', []))} overlap_hits={res.get('stats', {}).get('r1_overlap_hits', 0)}")
        for e in res.get("errors", []):
            print("  ERROR:", e)
        for w in res.get("warnings", []):
            print("  WARN:", w)
    return 0 if res.get("pass") else 1
