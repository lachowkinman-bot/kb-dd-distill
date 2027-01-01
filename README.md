# kb-dd-distill

English | [简体中文](README.zh-CN.md)

**Self-contained knowledge-base due-diligence, methodology-extraction and Skill-distillation pipeline.**

`kb-dd-distill` turns a mixed local corpus — Markdown, PDF, EPUB, DOCX, reports, open-source repository zips and existing due-diligence outputs — into auditable deliverables: a read-only inventory, rights-aware triage, evidence-graded due-diligence reports, reuse cards, method atoms and a distilled Agent Skill that passes deterministic gates. It absorbs and rewrites the workflows of four earlier projects into one installable Agent Skill with zero third-party Python or Node packages.

- **Version**: `1.2.0-rc.2` (2027-01-01, release candidate) — Capability Card v2 (`C/π/T/R` contract + `L1/L2_experience_weight` precision), quality label ladder (`candidate → gates-only → self-evaluated → verified → usage-verified`), depth budgets, versioned history + rollback, untrusted-source/prompt-injection guard, secret/PII gate, 34 offline evals. rc.2 adds R1 overlap line diagnostics + stronger repair guidance (field-enumeration rewriting, schema-copy file removal) and decisive-support guidance: DeepSeek `deepseek-chat` now passes 3/3 frozen samples (Chinese prompt, PEAR PDF, JEV long book via map-reduce) after ≤1 repair, and Ollama `qwen2.5:14b` passes 1/1. **Stable v1.2.0 is still gated on 10-task independent semantic review + human sign-off, multi-source corpus auto lane, 2 real Agent hosts and Linux CI; until then this is a release candidate (`engineering preview`), not a claim of verified semantic quality.**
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

Download `kb-dd-distill-1.2.0-rc.2.zip` from the Releases page (v1.2.0-rc.2 pre-release), unzip it, then:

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

## Single-source quick lane: one article or book → one reusable Skill

Version 1.1.0 adds `kbdd one`, which packages the single-document path so a user does not hand-build a full-corpus run. Supported inputs: one `.md`, `.txt`, `.html`, `.htm`, `.pdf`, `.epub`, `.docx` or `.odt` file. Scanned PDFs must be OCR'd first; `one prepare` fails clearly instead of pretending the extraction worked. Each run lives in a new directory with its own read-only `source/` snapshot; the original file is never modified.

### Mode A — Agent host (Claude Code / Codex / OpenCode and similar)

Use this when an Agent with filesystem access loads this Skill and the user sends an article or book.

```bash
# 1) deterministic preparation (new or empty run dir)
python kbdd.py one prepare article.md --name my-article-skill --run ./runs/my-article
# or: python kbdd.py one prepare book.pdf --name my-book-skill --run ./runs/my-book

# 2) Agent reads <run>/work/one/distill_pack.md + work/extracted/<source_id>/source.txt,
#    fills <run>/one_spec.json from work/one/one_spec.template.json

# 3) build, gate and package
python kbdd.py one build --run ./runs/my-article
```

`one prepare` runs inventory/triage/Node extraction on the single source, then writes a distill pack with line-numbered slices, route hint, rights rules and the spec template. `one build` normalizes claims and method atoms, auto-generates the 7-section single-source report, external grounding, `NOTICE.md`, `LICENSE` and `VERSION`, then runs `dd-check`, `skill-check` (theme + source), `eval` and `finalize`, and outputs `skills/<name>/` plus `skills/<name>.zip`. R1 (default) sources are copied into external `work/grounding/r1_sources/` so the rights gate rejects any 20-CJK-character / 12-English-word overlap in the generated Skill.

### Mode B — pure CLI + OpenAI-compatible LLM endpoint

Use this when no Agent host is available, but the user can provide a model endpoint and key (OpenAI, a compatible gateway, or local Ollama/vLLM exposing `POST {base_url}/chat/completions`).

```bash
export KBDD_LLM_API_KEY="<your-key>"   # or pass --api-key-env OTHER_ENV_VAR_NAME; never put the key in the command
python kbdd.py one auto article.md --name my-article-skill --run ./runs/my-article-auto \
  --base-url https://api.openai.com/v1 --model <model-id>
# local Ollama example: --base-url http://127.0.0.1:11434/v1 --model qwen2.5:14b
```

What `one auto` does:

- prepares the run with the same `one prepare` logic, asks the model for a `one_spec.json`, then runs the same `one build` gates and packaging;
- **short sources** (≤ `--direct-max-chars`, default 45,000 chars) use one structured call;
- **long books** are split by extracted headings/line ranges into `--map-chunk-chars` segments (default 18,000 chars, max `--max-segments` 24): each segment produces evidence notes, then a final call merges them into the spec. Sources beyond the cap are rejected rather than silently truncated; split the book or raise the cap (more calls/cost);
- `--repair-attempts 1` sends gate errors back to the model once for a corrected spec; JSON/HTTP errors retry per `--max-retries`;
- the API key is read only from the named environment variable and is never written to run artifacts; `one.json` records base URL, model, call count and token usage only;
- **privacy/cost**: only `one auto` sends extracted source segments to the endpoint you configure. Use it only with the user's authorization and after checking the provider's data terms. All other commands, including `selftest`, stay local and make no external network calls.

### Single-source quality boundaries

- A single source cannot cross-validate external facts; claims cite line numbers in the extracted `work/extracted/<source_id>/source.txt`, and real-world adoption claims stay `unverifiable`.
- Default `--rights R1` forces L2 copyright desensitization. If the user owns the text or it is open-licensed, pass `--rights R0 --license-note "..."`.
- A/B is not executed automatically in either mode. Unless `one_spec.json` carries a real `ab_eval`, the builder records `review/ab_eval.json` with `status=not_run` and an explicit disclosure; `eval` accepts `not_run` only for single-source runs (`one.json` mode `single_source`). No baseline/with-skill scores are fabricated.
- Gates enforce JSON/shape, claim evidence locators, report structure, method-atom grounding and rights rules. They do not guarantee semantic excellence; run a real pilot and A/B before making effectiveness claims.

### v1.2 contract, quality labels, budgets and security

- **Capability Card v2**: a v2.0 `one_spec.json` requires a top-level `skill_contract` and per-method `contract` with non-empty `C` (applicability conditions), `π` (execution policy), `T` (termination conditions) and `R` (reusable interface). Every method atom declares `precision`: `L1` (exactly encodable rule/check) or `L2_experience_weight` (judgment/weight that needs `examples`/`counterexamples` and a `feedback_requirement`). L2-heavy sources (>50% atoms) must compile as `advisor`/`coach`/`expert`, not `operator`/`repo_operator`. Mode contracts: `coach` needs `teaching_contract` (diagnosis/practice/rubric/common_errors/fading); `expert` needs `behavior_contract` (interaction_rules/corrections) plus capability+behavior tracks; `repo_operator` needs `validation` + `recovery` per atom. Legacy v1 specs still build but are capped at `gates-only`.
- **Distillability gate**: v2 requires ≥3 method atoms across ≥2 phases, ≥1 L1 atom or validation, decisive claim support ratio ≥0.70, and no unresolved `unsupported` claim. `one build` fails at the `contract` stage (repairable in `one auto`) when these or contract/precision rules are not met.
- **Quality labels** (never fabricated): `candidate` (gates fail) → `gates-only` (legacy/quick or no A/B record) → `self-evaluated` (standard/deep + self_eval A/B ≥3 cases) → `verified` (A/B `completed` + valid `independent_review`: independent reviewer, rubric ≥4/5, 10 tasks with ≥8 wins, trigger recall ≥0.9, near-miss FPR ≤0.1) → `usage-verified` (valid `usage_eval`: ≥20 tasks, 0 critical events, +5pp success or flat success with ≥20% cost reduction, same task set, randomized). Labels are written to `one.json`, `skill_manifest.json` and the review packet.
- **Depth budgets** (`--depth quick|standard|deep`, default standard): `quick` ≤25,000 source chars, ≤3 LLM calls, label capped at `gates-only`; `standard` ≤24 map segments (18,000 chars each), ≤30 calls, A/B can reach `self-evaluated`/`verified`; `deep` ≤48 segments, ≤80 calls, full verification + independent/usage records can reach `verified`/`usage-verified`. Overrides (`--max-calls`, `--max-segments`, `--direct-max-chars`, `--map-chunk-chars`) are logged; exceeding `--max-calls` stops cleanly with a budget error, never silently continues.
- **Security / rights**: source content is wrapped in `<untrusted_source>` and system prompts state it is data, not instructions; skill files are scanned for API keys/tokens/phone/ID patterns; `--rights R0` requires `--license-note`; non-local `one auto` endpoints require explicit `--allow-external-send`; localhost/127.0.0.1 endpoints do not. Secret/PII gate errors never echo the matched value.
- **Versioning & rollback**: `one build --bump-version patch|minor|major` (or `--feedback-file <jsonl>`) archives the previous zip/manifest under `skills/history/<name>/<version>.zip`, writes a new `skill_manifest.json` (version, spec hash, source hash, gates/label, changelog, feedback reference) and increments `VERSION`; `one rollback --run <run> --to <version>` restores the archived skill directory, zip and manifest and records `review/rollback.json`.

The full spec and failure-handling guide is in `references/single-source-distillation.md` and `schemas/one_spec.schema.json`.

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
| `kbdd one prepare` / `one build` / `one auto` / `one rollback` | Single-source fast lane: one article or book → v2 Capability Card spec → gated, versioned, installable Skill zip (Agent host or optional LLM endpoint) |
| `kbdd selftest [--full]` | Run the 34 bundled golden/fail contract tests offline |

## What the gates enforce

| Gate | Enforced behavior |
|---|---|
| `dd-check` | Unique claim IDs; allowed verdict/confidence/type enums; decisive verdicts need resolvable evidence; `unverifiable` and `not_applicable` need notes; every claim ID appears in its 7-section report; method atoms require claim refs, steps, decision rules and evidence |
| `lint` | `SKILL.md` uses only `name` + `description` frontmatter; name matches directory; body ≤ 500 lines; local links resolve; Python/JS syntax checks; no placeholder markers; no cache artifacts, binaries or grounding/source text outside `examples/` and `evals/` |
| `ground` | Theme Skill cites at least 3 method atoms; every referenced `M-...` exists; external `work/grounding/<skill>.json` sets `excluded_from_distribution=true` and covers all referenced IDs; evidence resolves |
| `rights` | `LICENSE` + `NOTICE.md` required; source package must credit all four upstream projects; copyleft markers in bundled code fail; quote budget and optional R1 overlap check (20 CJK chars / 12 English words) fail on violation |
| `eval` | `selftest --full` passes; `dd_gate` and every `skill_gate_*.json` pass (including `kb-dd-distill` and a theme Skill); `review/ab_eval.json` has at least 3 cases and status `completed` or honestly disclosed `self_eval` (pending is rejected); only runs with `one.json` `mode=single_source` may use the disclosed `not_run` status when A/B was not executed |

### Rights and copyright desensitization

- **R0** (open license, public domain, user-provided): cite with attribution; code reuse requires LICENSE evidence and retained NOTICE.
- **R1** (copyrighted or rights-unclear, including ebooks from unverified channels): local due diligence, method extraction and distillation are allowed, but every distributable artifact uses **L2 desensitization** — original wording, generic examples, no long verbatim excerpts, no chapter-style substitute summaries, no source files or grounding in the Skill package.
- **R2** (bypass tooling, malware, high-risk private data): register the risk only; never parse, distill or execute.
- GPL/AGPL/no-license code may inform abstract methods only and is never copied into bundled code.
- Desensitization constrains expression, does not change ownership and is not legal advice; users remain responsible for their jurisdiction before external distribution or commercial use.

## Offline selftest (34 cases)

`python kbdd.py selftest --full --json` runs in a temporary directory on a synthetic demo corpus and never touches a real knowledge base or the network:

- **T01–T04**: doctor contract; inventory counts/archives/dedup/exclusion/read-only; triage routing/rights/duplicate canonicalization; Node document extraction + static repository profiling.
- **T05–T08**: golden dd-check pass; failures for decisive claim without evidence, unresolved evidence, missing required report section.
- **T09–T14**: golden theme Skill pass; lint fail (placeholder + broken link); R1 verbatim overlap fail; long-quote fail; binary/source leak fail; source package passes all gates.
- **T15–T17**: golden eval pass; finalize builds graph/review packet with read-only verification and matching package digest; pending A/B record is rejected.
- **T18–T20**: `install.py` installs a clean copy, installed `doctor` works, and gates ignore a cloned repo's `.git/`; zero third-party imports (Python stdlib + Node builtins); no `__pycache__`/`.pyc` in the source package.
- **T21–T26 (single-source lane)**: Agent-mode `one prepare` → `one_spec.json` → `one build` passes all gates and creates a zip; `one auto` against a local mock OpenAI-compatible endpoint (single call, Authorization/model asserted, key never written); R1 verbatim overlap in a generated Skill is rejected; long source forced through map-reduce (2 map segments + 1 final call); unsupported input type and missing API key fail cleanly; a failing first spec triggers one LLM repair attempt and passes. The mock endpoint listens on `127.0.0.1` only; selftest never calls an external network.
- **T27–T34 (v1.2 contracts & security)**: missing `contract.pi` rejected before packaging; fake `sk-` token rejected by secret gate without echoing the token; legacy v1 spec still builds but is capped at `gates-only`; `depth=quick` caps a self-eval spec at `gates-only`, external endpoints require `--allow-external-send`, and `--rights R0` requires `--license-note`; version bump archives history + feedback and `one rollback` restores the old zip/manifest; `independent_review` + `usage_eval` yields `usage-verified`; `--max-calls 1` stops map-reduce budget cleanly; prompt guard delimits untrusted source and injected text never reaches the generated skill.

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
├─ kbdd/                     # Python stdlib core: CLI, inventory, triage, gates, finalize, one.py single-source lane, llm.py optional client
├─ lib/extract-text.mjs      # Embedded zero-dependency document extractor (upstream NOTICE retained)
├─ references/               # Workflow, due-diligence rules, routing, copyright, distillation, single-source guide, evaluation, contracts, upstream baseline
├─ schemas/                  # JSON Schemas for inventory, source registry, claims, method atoms, skill gates, one_spec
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
- **Privacy**: all processing is local and sends no telemetry. The only network path is `kbdd one auto`, which the user must explicitly invoke with their own OpenAI-compatible `--base-url` and API-key environment variable; it sends extracted source segments to that endpoint. `selftest` uses a loopback mock server only.

## License and citation

Apache License 2.0 — see `LICENSE` and `NOTICE.md`. Suggested attribution:

```text
Based on kb-dd-distill by lachowkinman-bot — https://github.com/lachowkinman-bot/kb-dd-distill (Apache-2.0)
```
