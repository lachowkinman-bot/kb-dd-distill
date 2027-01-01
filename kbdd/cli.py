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
from .one import cmd_one_prepare, cmd_one_build, cmd_one_auto, cmd_one_rollback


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

    xo = sub.add_parser("one", help="single-source fast lane: one article or book -> one reusable Agent Skill")
    one_sub = xo.add_subparsers(dest="one_cmd", required=True)

    def _add_source_args(sp):
        sp.add_argument("input", help="single article/book file (.md .txt .html .pdf .epub .docx .odt)")
        sp.add_argument("--name", required=True, help="skill name (lowercase letters, digits, hyphens)")
        sp.add_argument("--run", help="new or empty run directory (default: ./_kbdd_runs/<name>)")
        sp.add_argument("--title")
        sp.add_argument("--description", help="skill description fallback if SKILL.md has no frontmatter")
        sp.add_argument("--rights", choices=["R0", "R1"], default="R1", help="R1 (default): copyrighted/unknown, forced L2 desensitization; R0: open/original")
        sp.add_argument("--license-note", help="basis for the rights level (required for --rights R0)")
        sp.add_argument("--depth", choices=["quick", "standard", "deep"], default="standard", help="verification budget/label tier (default: standard)")
        sp.add_argument("--skip-eval-selftest", action="store_true", help="skip the bundled selftest inside build's eval gate")
        sp.add_argument("--json", action="store_true")

    sp = one_sub.add_parser("prepare", help="Agent mode step 1: prepare run dir, extract source and write distill pack + spec template")
    _add_source_args(sp)
    sp.set_defaults(func=cmd_one_prepare)

    sp = one_sub.add_parser("build", help="Agent mode step 2: build Skill from one_spec.json, run all gates, package zip")
    sp.add_argument("--run", required=True)
    sp.add_argument("--bump-version", choices=["patch", "minor", "major"], help="archive current version to skills/history and bump skill version")
    sp.add_argument("--feedback-file", help="JSONL feedback file copied to review/feedback.jsonl; implies patch bump when a prior version exists")
    sp.add_argument("--skip-eval-selftest", action="store_true")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_one_build)

    sp = one_sub.add_parser("rollback", help="restore a previous version archived under skills/history/<name>/")
    sp.add_argument("--run", required=True)
    sp.add_argument("--to", required=True, help="version to restore, e.g. 1.0.0")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_one_rollback)

    sp = one_sub.add_parser("auto", help="CLI-only mode: prepare + call an OpenAI-compatible LLM endpoint + build")
    _add_source_args(sp)
    sp.add_argument("--base-url", default="https://api.openai.com/v1", help="OpenAI-compatible base URL (…/v1) or full /chat/completions endpoint")
    sp.add_argument("--model", required=True, help="model id for chat completions")
    sp.add_argument("--api-key-env", default="KBDD_LLM_API_KEY", help="name of env var holding the API key (never pass the key itself)")
    sp.add_argument("--timeout", type=int, default=180)
    sp.add_argument("--max-tokens", type=int, default=None)
    sp.add_argument("--max-retries", type=int, default=2, help="retries for HTTP/JSON errors per LLM call")
    sp.add_argument("--repair-attempts", type=int, default=1, help="extra LLM repair attempts if deterministic gates fail")
    sp.add_argument("--direct-max-chars", type=int, default=None, help="override depth default for single-shot LLM call")
    sp.add_argument("--map-chunk-chars", type=int, default=None, help="override depth default segment size for map-reduce")
    sp.add_argument("--max-segments", type=int, default=None, help="override depth default max map segments; longer books are rejected rather than truncated")
    sp.add_argument("--max-calls", type=int, default=None, help="hard LLM call budget for this run (depth defaults: quick=3, standard=30, deep=80)")
    sp.add_argument("--allow-external-send", action="store_true", help="required before sending source segments to a non-local endpoint")
    sp.add_argument("--language", default="zh", help="prose language for generated claims/skill content")
    sp.set_defaults(func=cmd_one_auto)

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
