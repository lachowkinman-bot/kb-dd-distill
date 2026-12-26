# kb-dd-distill

English | [简体中文](README.zh-CN.md)

**Self-contained knowledge-base due-diligence, methodology-extraction and Skill-distillation pipeline.**

`kb-dd-distill` turns a mixed local corpus — Markdown, PDF, EPUB, DOCX, reports, open-source repository zips and existing due-diligence outputs — into auditable deliverables: a read-only inventory, rights-aware triage, evidence-graded due-diligence reports, reuse cards, method atoms and a distilled Agent Skill that passes deterministic gates. It absorbs and rewrites the workflows of four earlier projects into one installable Agent Skill with zero third-party Python or Node packages.

- **Version**: `1.0.0` (2026-12-26)
- **License**: Apache License 2.0 (`LICENSE`, `NOTICE.md`, upstream notices under `licenses/`)
- **Skill entry**: `SKILL.md` (`name: kb-dd-distill`; compatible with Claude Code / Codex / OpenCode / Agent Skills style harnesses)
- **Runtime**: Python 3.9+ standard library for the core; Node.js 18+ for PDF / EPUB / DOCX / ODT / HTML extraction. No `pip install` or `npm install` is required.
- **Showcase skill built with this pipeline**: [lachowkinman-bot/ai-kb-engineering](https://github.com/lachowkinman-bot/ai-kb-engineering)

## Why this exists

Most knowledge-base tooling stops at retrieval or summarization. `kb-dd-distill` treats a knowledge base as an evidence problem:

1. **Inventory before reading** — hash every file, list every zip entry, measure duplicates and freeze the denominator before any content is interpreted.
2. **Rights-aware routing** — classify each item as R0 (open/user-provided), R1 (copyrighted or rights-unclear, eligible only for L2 desensitized method extraction) or R2 (bypass/restricted tooling: register risk only, do not parse or distill).
3. **Evidence-graded due diligence** — every decisive claim carries a resolvable locator (file + line range, archive entry + line range, or URL + access time). Unverifiable claims must say what is missing.
4. **Method atoms before Skills** — executable rules, decision rules and failure modes become `M-...` atoms linked to claims; the Skill is compiled from atoms and external grounding, not from pasted excerpts.
5. **Gates before delivery** — `dd-check`, `skill-check` (lint / ground / rights) and `eval` must all pass; `finalize` refuses to produce a passing review packet otherwise.
6. **Reproducible install** — the source zip installs into a clean skills directory, runs `doctor` and `selftest --full`, and checks package hygiene and zero third-party dependencies.

## Workflow (S0–S7)

```text
S0 doctor / selftest --full
 → S1 inventory (read-only files, zip manifests, fingerprints, exact and archive-level dedup)
 → S2 triage (lane, tier, route, rights level, risk flags, pilot scope; unmatched matchers fail)
 → S3 extract + deep DD (7-section reports + claim ledgers + dd-check)
 → S4 reuse cards + method atoms (claim_refs + resolvable evidence)
 → S5 Skill distillation (theme Skill + external grounding ledger kept outside the package)
 → S6 skill-check (lint / ground / rights) + A/B record + eval
 → S7 finalize (source→claim→method→skill graph, coverage reconciliation, review packet, handoff)
```

Task tiers: **T0** environment/selftest, **T1** deterministic inventory and triage, **T2** single-source or single-repository deep DD, **T3** theme distillation, gates and acceptance.

## Install

### Option A — download a release zip

Download `kb-dd-distill-1.0.0.zip` from the Releases page, unzip it, then:

```bash
python kb-dd-distill/install.py --target ~/.agents/skills
```

The installer copies the skill to `<target>/kb-dd-distill`, runs `doctor` and `selftest --full`, and exits non-zero if either check fails. Use `--force` to replace an existing installation, `--dry-run` to inspect the target path, or `--skip-selftest` for a quick copy.

### Option B — clone this repository

```bash
git clone https://github.com/lachowkinman-bot/kb-dd-distill.git ~/.agents/skills/kb-dd-distill
python ~/.agents/skills/kb-dd-distill/kbdd.py doctor --json
python ~/.agents/skills/kb-dd-distill/kbdd.py selftest --full
```

### Option C — run from the extracted source without installing

```bash
python kbdd.py doctor --json
python kbdd.py selftest --full
```

The installer and `kbdd.py` are pure standard-library Python. The document extractor (`lib/extract-text.mjs`) uses only Node built-in modules. With Node missing, `doctor` degrades explicitly to `core_only_degraded`; plain `.md/.txt/.html` extraction still works, other document formats are marked degraded and must not be claimed as fully supported.

## Quick start on a real corpus

All writes are confined to `<RUN_DIR>` (conventionally `_KB_DD/`). The source corpus is read-only and `finalize` verifies its lite digest did not change.

```bash
python kbdd.py inventory --root <SOURCE_ROOT> --run <RUN_DIR>
python kbdd.py triage    --run <RUN_DIR> --pilot <RUN_DIR>/registry/pilot_scope.json
python kbdd.py extract   --run <RUN_DIR> --all-pilot
# author reports/<slug>.dd.md and reports/<slug>.claims.jsonl, then:
python kbdd.py dd-check  --run <RUN_DIR>
# author reuse/method_atoms.jsonl, theme Skill and external work/grounding/<skill>.json, then:
python kbdd.py skill-check --skill <RUN_DIR>/skills/<theme-skill> --run <RUN_DIR> --profile theme
# record review/ab_eval.json, then:
python kbdd.py eval      --run <RUN_DIR>
python kbdd.py finalize  --run <RUN_DIR>
```

A minimal `pilot_scope.json` selects the theme, deep-DD archives/documents (matcher by relative path or filename) and existing-output review files. Unmatched matchers make `triage` fail rather than silently shrinking scope.

### CLI reference

| Command | Purpose |
|---|---|
| `kbdd doctor` | Probe Python/Node/extractor, emit capability tier and optional `env_lock.json` |
| `kbdd inventory` | Read-only recursive inventory, zip central-directory manifest, duplicate groups, coverage report |
| `kbdd triage` | Lane/tier/route/rights/risk flags, duplicate canonicalization, pilot scope resolution |
| `kbdd extract` | Controlled Node document extraction and static repository profiling (never executes target code) |
| `kbdd dd-check` | Validate claim ledgers, 7-section reports and method atoms against evidence |
| `kbdd skill-check` | Lint / ground / rights gates for a source or theme Skill |
| `kbdd eval` | Run bundled offline selftest and validate run-level gates + A/B record |
| `kbdd finalize` | Build source→claim→method→skill graph, reconcile coverage, write review packet and handoff |
| `kbdd selftest [--full]` | Run the 20 bundled golden/fail contract tests offline |

## What the gates enforce

| Gate | Enforced behavior |
|---|---|
| `dd-check` | Unique claim IDs; allowed verdict/confidence/type enums; decisive verdicts need resolvable evidence; `unverifiable` and `not_applicable` need notes; every claim ID appears in its 7-section report; method atoms require claim refs, steps, decision rules and evidence |
| `lint` | `SKILL.md` uses only `name` + `description` frontmatter; name matches directory; body ≤ 500 lines; local links resolve; Python/JS syntax checks; no placeholder markers; no cache artifacts, binaries or grounding/source text outside `examples/` and `evals/` |
| `ground` | Theme Skill cites at least 3 method atoms; every referenced `M-...` exists; external `work/grounding/<skill>.json` sets `excluded_from_distribution=true` and covers all referenced IDs; evidence resolves |
| `rights` | `LICENSE` + `NOTICE.md` required; source package must credit all four upstream projects; copyleft markers in bundled code fail; quote budget and optional R1 overlap check (20 CJK chars / 12 English words) fail on violation |
| `eval` | `selftest --full` passes; `dd_gate` and every `skill_gate_*.json` pass (including `kb-dd-distill` and a theme Skill); `review/ab_eval.json` has at least 3 cases and status `completed` or honestly disclosed `self_eval` (pending is rejected) |

### Rights and copyright desensitization

- **R0** (open license, public domain, user-provided): cite with attribution; code reuse requires LICENSE evidence and retained NOTICE.
- **R1** (copyrighted or rights-unclear, including ebooks from unverified channels): local due diligence, method extraction and distillation are allowed, but every distributable artifact uses **L2 desensitization** — original wording, generic examples, no long verbatim excerpts, no chapter-style substitute summaries, no source files or grounding in the Skill package.
- **R2** (bypass tooling, malware, high-risk private data): register the risk only; never parse, distill or execute.
- GPL/AGPL/no-license code may inform abstract methods only and is never copied into bundled code.
- Desensitization constrains expression, does not change ownership and is not legal advice; users remain responsible for their jurisdiction before external distribution or commercial use.

## Offline selftest (20 cases)

`python kbdd.py selftest --full --json` runs in a temporary directory on a synthetic demo corpus and never touches a real knowledge base or the network:

- **T01–T04**: doctor contract; inventory counts/archives/dedup/exclusion/read-only; triage routing/rights/duplicate canonicalization; Node document extraction + static repository profiling.
- **T05–T08**: golden dd-check pass; failures for decisive claim without evidence, unresolved evidence, missing required report section.
- **T09–T14**: golden theme Skill pass; lint fail (placeholder + broken link); R1 verbatim overlap fail; long-quote fail; binary/source leak fail; source package passes all gates.
- **T15–T17**: golden eval pass; finalize builds graph/review packet with read-only verification and matching package digest; pending A/B record is rejected.
- **T18–T20**: `install.py` installs a clean copy and installed `doctor` works; zero third-party imports (Python stdlib + Node builtins); no `__pycache__`/`.pyc` in the source package.

## Repository layout

```text
kb-dd-distill/
├─ SKILL.md                  # Agent-facing entry: routes, state machine, stop conditions
├─ README.md                 # English homepage (this file)
├─ README.zh-CN.md           # Chinese README
├─ VERSION  LICENSE  NOTICE.md
├─ licenses/                 # Full upstream NOTICE files
├─ install.py                # Copy/install + doctor + selftest verification
├─ kbdd.py  kbdd.cmd         # Launchers
├─ kbdd/                     # Python stdlib core: CLI, inventory, triage, gates, finalize
├─ lib/extract-text.mjs      # Embedded zero-dependency document extractor (upstream NOTICE retained)
├─ references/               # Workflow, due-diligence rules, routing, copyright, distillation, evaluation, contracts, upstream baseline
├─ schemas/                  # JSON Schemas for inventory, source registry, claims, method atoms, skill gates
├─ assets/                   # Report, reuse-card, method-atom, review-packet and handoff templates
├─ evals/                    # Offline runner + golden/fail fixtures + demo run fixtures
└─ examples/demo-corpus/     # Synthetic minimal corpus for offline selftest
```

## Upstream baseline and attribution

`kb-dd-distill` is an original rewrite that absorbs workflows and contracts from four Apache-2.0 projects by **lachowkinman-bot (WenMoo)**:

- Based on **longform-to-skill** (v1.4.7) — https://github.com/lachowkinman-bot/longform-to-skill — content-type routing, state-machine compilation, deterministic gates, A/B and retrospective discipline. `lib/extract-text.mjs` is an embedded copy of its zero-dependency document extractor.
- Based on **github-oss-dd** (v1.6.0) — https://github.com/lachowkinman-bot/github-oss-dd — read-only snapshots, evidence-backed repository due diligence, license zoning, task tiers, deterministic local review and review-packet contract.
- Based on **wechat-clipping-dd** (v0.3.2) — https://github.com/lachowkinman-bot/wechat-clipping-dd — claim-level due diligence, provenance ledgers, reuse cards, knowledge graph and resumable handoff design.
- Based on **twitter-longform-dd** (v2.4.0) — https://github.com/lachowkinman-bot/twitter-longform-dd — traceability verdicts, denominator recomputation, coverage honesty, overall review and self-evaluation disclosure.

Full upstream NOTICE texts are retained in `licenses/`. Non-author redistribution, adaptation or commercial use must retain `LICENSE`, `NOTICE.md`, those upstream notices and the attribution links. No third-party full texts, ebooks, real clippings or restricted excerpts are bundled; `examples/` and `evals/` contain synthetic fixtures only.

## Showcase: ai-kb-engineering

The theme Skill produced from a reference run is published separately at [lachowkinman-bot/ai-kb-engineering](https://github.com/lachowkinman-bot/ai-kb-engineering). It was distilled from a mixed corpus with this pipeline: 6 open-source knowledge-base repositories, 1 user-provided blind-spot audit protocol, and a methodological review of 5 existing due-diligence/distillation outputs.

Reference run evidence (local run artifacts are not redistributed): 8 seven-section reports, 69 claims with 193 resolved evidence checks, 20 method atoms, a 121-node / 135-edge source→claim→method→skill graph, and a passing theme Skill (lint/ground/rights + eval). Its A/B record is explicitly a same-agent `self_eval`, not an independent blind review. Install the theme Skill with:

```bash
git clone https://github.com/lachowkinman-bot/ai-kb-engineering.git ~/.agents/skills/ai-kb-engineering
```

## Reproducibility and honest limits

- **Deterministic and reproducible for the same version, input and runtime**: inventory counts, SHA-256 values, duplicate groups, archive fingerprints, triage decisions, gate outcomes, graph relations, review-packet digests and the 20 selftest cases.
- **Not guaranteed verbatim**: LLM-authored prose in reports, method atoms and theme Skill bodies varies between runs; quality is enforced by gates and golden/fail fixtures.
- **Not claimed**: network liveness/star/download checks, target-code execution, benchmark reproduction, legal clearance or independent third-party audit unless separately evidenced and disclosed.
- **Runtime degradation is explicit**: without Node 18+ the package reports `core_only_degraded` and does not claim full document extraction.
- **Privacy**: all processing is local; the package performs no network calls and sends no telemetry.

## License and citation

Apache License 2.0 — see `LICENSE` and `NOTICE.md`. Suggested attribution:

```text
Based on kb-dd-distill by lachowkinman-bot — https://github.com/lachowkinman-bot/kb-dd-distill (Apache-2.0)
```
