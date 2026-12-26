# -*- coding: utf-8 -*-
"""Environment probe and capability tiering."""
from __future__ import annotations

import json
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .common import SKILL_ROOT, dump_json, now_iso, read_version, sha256_file, ensure_utf8_stdout


def _version(cmd, args=("--version",), timeout=10):
    exe = shutil.which(cmd) if not isinstance(cmd, (list, tuple)) else None
    if cmd is None:
        return None, None
    if exe is None and isinstance(cmd, str):
        return None, None
    argv = [exe] + list(args) if exe else list(cmd)
    try:
        cp = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
        out = (cp.stdout or "") + "\n" + (cp.stderr or "")
        m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", out)
        ver = ".".join(x for x in m.groups() if x is not None) if m else None
        return (exe or argv[0]), ver
    except Exception:
        return (exe or argv[0] if isinstance(cmd, str) else argv[0]), None


def probe_environment() -> dict:
    py_ver = platform.python_version()
    py_ok = sys.version_info >= (3, 9)
    node_path, node_ver = _version("node")
    node_major = int(node_ver.split(".")[0]) if node_ver and node_ver.split(".")[0].isdigit() else 0
    node_ok = bool(node_path and node_major >= 18)
    extractor = SKILL_ROOT / "lib" / "extract-text.mjs"
    extractor_ok = extractor.is_file()
    pdftotext, pdftotext_ver = _version("pdftotext", ("-v",))
    tesseract, tesseract_ver = _version("tesseract", ("--version",))

    missing_required = []
    if not py_ok:
        missing_required.append("python>=3.9")
    if not (SKILL_ROOT / "SKILL.md").is_file():
        missing_required.append("SKILL.md")
    if not (SKILL_ROOT / "kbdd" / "cli.py").is_file():
        missing_required.append("kbdd/cli.py")

    degraded_paths = []
    if not node_ok or not extractor_ok:
        degraded_paths.append("doc_extraction: Node.js >=18 + lib/extract-text.mjs missing; PDF/EPUB/DOCX/ODT extraction degrades to Python text fallback (.md/.txt/.html only)")
    if not pdftotext and not tesseract:
        degraded_paths.append("ocr: pdftotext and tesseract absent; scanned PDFs are metadata-only (not blocking)")

    if missing_required:
        tier = "blocked"
    elif degraded_paths and not (node_ok and extractor_ok):
        tier = "core_only_degraded"
    else:
        tier = "full"

    return {
        "tool": "kb-dd-distill",
        "version": read_version(),
        "checked_at": now_iso(),
        "platform": {"os": platform.system(), "release": platform.release(), "machine": platform.machine()},
        "python": {"executable": sys.executable, "version": py_ver, "ok": py_ok},
        "node": {"path": node_path, "version": node_ver, "ok": node_ok},
        "extractor": {"path": "lib/extract-text.mjs", "exists": extractor_ok, "sha256": sha256_file(extractor) if extractor_ok else None},
        "optional": {
            "pdftotext": {"path": pdftotext, "version": pdftotext_ver},
            "tesseract": {"path": tesseract, "version": tesseract_ver},
        },
        "missing_required": missing_required,
        "degraded_paths": degraded_paths,
        "blocking": bool(missing_required),
        "tier": tier,
        "capabilities": {
            "core_inventory_triage_dd_gates": bool(py_ok and not missing_required),
            "doc_extraction_full": bool(node_ok and extractor_ok),
            "document_formats_full": ["md", "txt", "html", "epub", "docx", "odt", "pdf"] if node_ok and extractor_ok else ["md", "txt", "html"],
            "repo_static_profile": bool(py_ok),
            "network_free_selftest": bool(py_ok),
            "full_offline_quality_claim": bool(tier == "full"),
        },
    }


def cmd_doctor(args) -> int:
    ensure_utf8_stdout()
    info = probe_environment()
    if getattr(args, "out", None):
        dump_json(Path(args.out), info)
    if getattr(args, "json", False):
        print(json.dumps(info, ensure_ascii=False, indent=2))
    else:
        print(f"kb-dd-distill {info['version']} | tier={info['tier']} | python={info['python']['version']} node={info['node']['version']}")
        if info["blocking"]:
            print("BLOCKING: " + ", ".join(info["missing_required"]))
        for d in info["degraded_paths"]:
            print("DEGRADED: " + d)
        if not info["degraded_paths"] and not info["blocking"]:
            print("OK: full offline capability available")
    return 1 if info["blocking"] else 0
