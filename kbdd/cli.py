# -*- coding: utf-8 -*-
"""Unified CLI for kb-dd-distill."""
from __future__ import annotations

import argparse
import sys

from .common import ensure_utf8_stdout, read_version
from .doctor import cmd_doctor
from .inventory import cmd_inventory
from .triage import cmd_triage
from .extract import cmd_extract
from .ddcheck import cmd_dd_check
from .skillcheck import cmd_skill_check
from .evalcmd import cmd_eval
from .finalize import cmd_finalize


def build_parser():
    p = argparse.ArgumentParser(prog="kbdd", description="kb-dd-distill: knowledge-base due diligence and self-contained distillation pipeline")
    p.add_argument("--version", action="version", version="kb-dd-distill " + read_version())
    sub = p.add_subparsers(dest="command", required=True)

    x = sub.add_parser("doctor", help="probe runtimes and capability tier")
    x.add_argument("--json", action="store_true")
    x.add_argument("--out")
    x.set_defaults(func=cmd_doctor)

    x = sub.add_parser("inventory", help="read-only recursive inventory + archive manifest + dedup")
    x.add_argument("--root", required=True)
    x.add_argument("--run", required=True)
    x.set_defaults(func=cmd_inventory)

    x = sub.add_parser("triage", help="classify, flag, route and resolve pilot scope")
    x.add_argument("--run", required=True)
    x.add_argument("--pilot")
    x.set_defaults(func=cmd_triage)

    x = sub.add_parser("extract", help="controlled document extraction and static repo profiling")
    x.add_argument("--run", required=True)
    x.add_argument("--source-id")
    x.add_argument("--mode", choices=["auto", "doc", "repo"], default="auto")
    x.add_argument("--all-pilot", action="store_true")
    x.set_defaults(func=cmd_extract)

    x = sub.add_parser("dd-check", help="deterministic gate for claim ledgers, reports, method atoms")
    x.add_argument("--run", required=True)
    x.add_argument("--json", action="store_true")
    x.set_defaults(func=cmd_dd_check)

    x = sub.add_parser("skill-check", help="deterministic lint / ground / rights gates for a skill")
    x.add_argument("--skill", required=True)
    x.add_argument("--run")
    x.add_argument("--profile", choices=["auto", "source", "theme"], default="auto")
    x.add_argument("--r1-dir")
    x.add_argument("--out")
    x.add_argument("--json", action="store_true")
    x.set_defaults(func=cmd_skill_check)

    x = sub.add_parser("eval", help="run bundled selftest and validate run-level A/B + gates")
    x.add_argument("--run", required=True)
    x.add_argument("--skip-selftest", action="store_true")
    x.add_argument("--json", action="store_true")
    x.set_defaults(func=cmd_eval)

    x = sub.add_parser("finalize", help="build graph, coverage reconciliation, review packet, handoff")
    x.add_argument("--run", required=True)
    x.set_defaults(func=cmd_finalize)

    x = sub.add_parser("selftest", help="run bundled offline evals")
    x.add_argument("--full", action="store_true", help="include full checks (default runs full unless --quick)")
    x.add_argument("--quick", action="store_true")
    x.add_argument("--json", action="store_true")
    x.set_defaults(func=None)
    return p


def main(argv=None) -> int:
    ensure_utf8_stdout()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "selftest":
        from .evalcmd import run_selftest
        full = not bool(getattr(args, "quick", False))
        res = run_selftest(full=full)
        parsed = res.get("result")
        if getattr(args, "json", False) and parsed:
            import json
            print(json.dumps(parsed, ensure_ascii=False, indent=2))
        else:
            if parsed:
                s = parsed.get("summary", {})
                print(f"selftest {'PASS' if res['pass'] else 'FAIL'}: total={s.get('total')} pass={s.get('pass')} fail={s.get('fail')} full={full}")
                for c in parsed.get("cases", []):
                    print(f"  {'PASS' if c.get('pass') else 'FAIL'} {c.get('id')} {c.get('name')}" + (f" — {c.get('detail')}" if not c.get("pass") and c.get("detail") else ""))
            else:
                print(res.get("output") or res.get("stderr") or "selftest produced no parsable output")
                if res.get("stderr"):
                    print(res["stderr"])
        return 0 if res.get("pass") else 1
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
