#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Install kb-dd-distill into an Agent skills directory. Standard library only."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
SRC = Path(__file__).resolve().parent
NAME = "kb-dd-distill"


def _copy_skill(dst: Path):
    def ignore(dirpath, names):
        return [n for n in names if n in {"__pycache__", ".pytest_cache", ".git", ".DS_Store"} or n.endswith((".pyc", ".pyo", ".tmp"))]
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(SRC, dst, ignore=ignore)


def _run_check(installed: Path, args, timeout=600):
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    cp = subprocess.run([sys.executable, str(installed / "kbdd.py")] + args, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace", env=env)
    return cp.returncode, cp.stdout.strip(), cp.stderr.strip()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Install kb-dd-distill into <target>/kb-dd-distill")
    ap.add_argument("--target", default=str(Path.home() / ".agents" / "skills"), help="skills root (default: ~/.agents/skills)")
    ap.add_argument("--force", action="store_true", help="replace an existing installation")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--skip-selftest", action="store_true", help="skip the full offline selftest after install")
    args = ap.parse_args(argv)

    target_root = Path(args.target).expanduser().resolve()
    dst = target_root / NAME
    result = {"installed": False, "source": str(SRC), "target": str(dst), "checks": {}}
    if SRC.resolve() == dst.resolve():
        result["error"] = "source and target are the same directory"
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 2
    if dst.exists() and not args.force:
        result["error"] = "target already exists; use --force to replace"
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 2
    if args.dry_run:
        result["dry_run"] = True
        result["would_install_to"] = str(dst)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    target_root.mkdir(parents=True, exist_ok=True)
    _copy_skill(dst)
    result["installed"] = True

    rc, so, se = _run_check(dst, ["doctor", "--json"], timeout=60)
    try:
        doc = json.loads(so)
    except Exception:
        doc = {}
    result["checks"]["doctor"] = {"returncode": rc, "tier": doc.get("tier"), "blocking": doc.get("blocking"), "version": doc.get("version")}
    ok = rc == 0 and doc.get("blocking") is False

    if not args.skip_selftest:
        rc2, so2, se2 = _run_check(dst, ["selftest", "--full", "--json"], timeout=600)
        try:
            st = json.loads(so2)
            summary = st.get("summary")
        except Exception:
            summary = None
        result["checks"]["selftest"] = {"returncode": rc2, "summary": summary, "stderr": se2[-500:] if rc2 != 0 else ""}
        ok = ok and rc2 == 0 and bool(summary and summary.get("fail") == 0)

    result["pass"] = bool(ok)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
