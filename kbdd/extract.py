# -*- coding: utf-8 -*-
"""Controlled extraction: Node document extractor and static repository profiling."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from .common import SKILL_ROOT, dump_json, load_json, now_iso, read_jsonl, sha256_file, ensure_utf8_stdout
from .repoprobe import analyze_repo, write_profile

DOC_EXTS = {".md", ".txt", ".html", ".htm", ".pdf", ".epub", ".docx", ".odt"}
PY_FALLBACK_EXTS = {".md", ".txt", ".html", ".htm"}


def _run_node_extract(src: Path, out_dir: Path, timeout: int = 240):
    node = shutil.which("node")
    extractor = SKILL_ROOT / "lib" / "extract-text.mjs"
    if not node or not extractor.is_file():
        return None, "node_or_extractor_missing"
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [node, str(extractor), str(src), "--out-dir", str(out_dir)]
    try:
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"
    if cp.returncode != 0:
        return None, f"node_exit_{cp.returncode}: {(cp.stderr or cp.stdout or '')[-800:]}"
    manifest = load_json(out_dir / "manifest.json")
    if manifest is None:
        return None, "extractor_manifest_missing"
    manifest["engine"] = "node_extract_text"
    manifest["degraded"] = False
    dump_json(out_dir / "manifest.json", manifest)
    return manifest, None


def _py_fallback(src: Path, out_dir: Path, source_id: str, rel_path: str):
    ext = src.suffix.lower()
    if ext not in PY_FALLBACK_EXTS:
        return None
    raw = src.read_text(encoding="utf-8", errors="replace")
    if ext in {".html", ".htm"}:
        raw = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
        raw = re.sub(r"(?s)<[^>]+>", " ", raw)
        raw = re.sub(r"[ \t]+", " ", raw)
        raw = re.sub(r"\n\s*\n+", "\n\n", raw).strip()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "source.txt").write_text(raw, encoding="utf-8")
    manifest = {
        "engine": "python_text_fallback", "degraded": True, "source_id": source_id,
        "input": rel_path, "chars": len(raw), "lines": raw.count("\n") + 1,
        "note": "Node extractor unavailable or failed; only plain-text formats (.md/.txt/.html) were extracted.",
    }
    dump_json(out_dir / "manifest.json", manifest)
    return manifest


def extract_doc(run_dir: Path, root: Path, src_row: dict, allow_degraded: bool = True):
    sid, rel = src_row["source_id"], src_row["rel_path"]
    src = root / rel
    out_dir = run_dir / "work" / "extracted" / sid
    if not src.is_file():
        return {"source_id": sid, "rel_path": rel, "mode": "doc", "status": "source_missing", "error": str(src)}
    manifest, err = _run_node_extract(src, out_dir)
    engine = "node_extract_text"
    if manifest is None:
        if not allow_degraded:
            return {"source_id": sid, "rel_path": rel, "mode": "doc", "status": "failed", "error": err}
        manifest = _py_fallback(src, out_dir, sid, rel)
        if manifest is None:
            return {"source_id": sid, "rel_path": rel, "mode": "doc", "status": "failed", "error": err}
        engine = "python_text_fallback"
    source_txt = out_dir / "source.txt"
    return {
        "source_id": sid, "rel_path": rel, "mode": "doc", "status": "ok", "engine": engine,
        "degraded": bool(manifest.get("degraded") or engine != "node_extract_text"),
        "chars": len(source_txt.read_text(encoding="utf-8", errors="replace")) if source_txt.is_file() else 0,
        "source_sha256": sha256_file(source_txt) if source_txt.is_file() else None,
        "manifest": "work/extracted/%s/manifest.json" % sid,
        "error": err,
    }


def extract_repo(run_dir: Path, root: Path, src_row: dict):
    sid, rel = src_row["source_id"], src_row["rel_path"]
    src = root / rel
    if not src.is_file():
        return {"source_id": sid, "rel_path": rel, "mode": "repo", "status": "source_missing", "error": str(src)}
    prof = analyze_repo(src, sid, rel)
    prof["archive"]["sha256"] = sha256_file(src)
    write_profile(prof, run_dir / "work" / "repo_profiles")
    return {
        "source_id": sid, "rel_path": rel, "mode": "repo", "status": "ok",
        "license_class": prof["license"]["class"], "file_count": prof["archive"]["file_count"],
        "signals": sum(prof["signal_summary"].values()),
        "profile": "work/repo_profiles/%s.json" % sid,
        "archive_error": prof["archive"].get("error"),
    }


def cmd_extract(args) -> int:
    ensure_utf8_stdout()
    run_dir = Path(args.run).resolve()
    inv = load_json(run_dir / "inventory" / "summary.json")
    if not inv:
        print("ERROR: inventory/summary.json missing; run inventory first")
        return 2
    root = Path(inv["root"])
    rows = read_jsonl(run_dir / "registry" / "sources.jsonl")
    by_id = {r["source_id"]: r for r in rows}
    pilot = load_json(run_dir / "registry" / "pilot_sources.json", {})
    targets = []
    if getattr(args, "all_pilot", False):
        targets = list(pilot.get("deep_dd_archives", [])) + list(pilot.get("deep_dd_docs", []))
    elif getattr(args, "source_id", None):
        if args.source_id not in by_id:
            print(f"ERROR: source_id not found: {args.source_id}")
            return 2
        targets = [by_id[args.source_id]]
    else:
        print("ERROR: provide --source-id or --all-pilot")
        return 2
    results = []
    failed = 0
    for row in targets:
        mode = getattr(args, "mode", "auto") or "auto"
        rel = row["rel_path"]
        if mode == "auto":
            mode = "repo" if rel.lower().endswith(".zip") else "doc"
        if mode == "repo":
            res = extract_repo(run_dir, root, row)
        else:
            res = extract_doc(run_dir, root, row, allow_degraded=True)
        results.append(res)
        if res["status"] != "ok":
            failed += 1
        print(f"{res['status'].upper():7} {mode:4} {res['source_id']} {rel} {res.get('engine', '')} {res.get('error') or ''}".rstrip())
    # merge into extract_summary
    summary_path = run_dir / "work" / "extract_summary.json"
    prev = load_json(summary_path, {"records": []})
    merged = {r["source_id"]: r for r in prev.get("records", [])}
    for r in results:
        merged[r["source_id"]] = r
    dump_json(summary_path, {"updated_at": now_iso(), "records": sorted(merged.values(), key=lambda x: x["source_id"])})
    print(f"extract summary: ok={sum(1 for r in results if r['status']=='ok')} failed={failed}")
    return 0 if failed == 0 else 1
