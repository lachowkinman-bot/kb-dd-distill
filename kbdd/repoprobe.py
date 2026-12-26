# -*- coding: utf-8 -*-
"""Static, read-only repository archive profiler. Never extracts or executes archive code."""
from __future__ import annotations

import json
import re
import zipfile
from collections import Counter
from pathlib import Path

from .common import (
    CODE_EXTENSIONS, SOURCE_TEXT_EXTENSIONS, classify_license_text, now_iso, redact,
    safe_zip_name,
)

try:  # Python 3.11+
    import tomllib  # type: ignore
except Exception:  # pragma: no cover
    tomllib = None

README_RE = re.compile(r"^readme(\.[a-z0-9-]+)?$", re.I)
LICENSE_RE = re.compile(r"^(licen[cs]e|copying)(\.[a-z0-9-]+)?$", re.I)
CODE_SCAN_EXT = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".sh", ".ps1", ".bat", ".cmd"}
BINARY_EXT = {".exe", ".dll", ".so", ".dylib", ".node", ".jar", ".war", ".bin", ".msi", ".dmg", ".apk"}
MANIFEST_DEPTH = 3
MAX_TEXT_READ = 400_000

PATTERNS = {
    "remote_pipe_shell": re.compile(r"(?:curl|wget)[^\n|]{0,200}\|\s*(?:sudo\s+)?(?:sh|bash|zsh|pwsh|powershell)\b", re.I),
    "powershell_encoded": re.compile(r"powershell(?:\.exe)?[^\n]{0,120}-(?:enc|encodedcommand)\b", re.I),
    "dynamic_exec": re.compile(r"\b(?:eval|exec)\s*\(|new\s+Function\s*\("),
    "subprocess_or_shell": re.compile(r"os\.system\s*\(|subprocess\.(?:Popen|run|call|check_output)\s*\(|child_process\.(?:exec|spawn|execSync|spawnSync)\b"),
    "base64_decode": re.compile(r"base64\.b64decode\s*\(|\batob\s*\(|Buffer\.from\([^\n]{0,80}base64"),
}
HOOK_RE = re.compile(r"^(pre|post)?install$|^prepare$|^prepublish(Only)?$", re.I)
URL_RE = re.compile(r"https?://([^\s\)\]\"'<>`]+)", re.I)
LOCAL_HOST_RE = re.compile(r"^(localhost|127\.0\.0\.1|0\.0\.0\.0|.*\.local)$", re.I)
IGNORE_DOMAINS = {"github.com", "raw.githubusercontent.com", "img.shields.io", "shields.io", "badgen.net", "trendshift.io", "pypi.org", "www.npmjs.com", "npmjs.com", "opensource.org", "www.apache.org", "apache.org", "choosealicense.com", "contributor-covenant.org", "www.contributor-covenant.org", "img.youtube.com", "youtube.com", "www.youtube.com", "discord.gg", "discord.com", "x.com", "twitter.com", "arxiv.org", "doi.org", "zenodo.org"}


def _decode(data: bytes) -> str:
    return data.decode("utf-8", errors="replace")


def _read(zf: zipfile.ZipFile, name: str, limit: int = MAX_TEXT_READ) -> str:
    try:
        with zf.open(name, "r") as f:
            return _decode(f.read(limit))
    except Exception:
        return ""


def _line_of(text: str, needle: str) -> int | None:
    if not needle:
        return None
    for i, line in enumerate(text.splitlines(), 1):
        if needle in line:
            return i
    return None


def _find_line_range(text: str, pattern: str):
    m = re.search(pattern, text, re.I)
    if not m:
        return None
    return text.count("\n", 0, m.start()) + 1


def _manifest_summary(entry: str, base: str, text: str):
    out = {"entry": entry, "kind": base.lower(), "name": None, "version": None, "license": None, "install_hooks": [], "dependencies": {}, "notes": [], "evidence_lines": ""}
    lines = text.splitlines()
    if base.lower() == "package.json":
        try:
            j = json.loads(text)
        except Exception:
            j = {}
        out["name"], out["version"], out["license"] = j.get("name"), j.get("version"), j.get("license")
        scripts = j.get("scripts") if isinstance(j.get("scripts"), dict) else {}
        for k, v in scripts.items():
            if HOOK_RE.match(str(k)):
                ln = _line_of(text, f'"{k}"')
                out["install_hooks"].append({"name": k, "line": ln, "command": redact(v, 160)})
        deps = j.get("dependencies") if isinstance(j.get("dependencies"), dict) else {}
        dev = j.get("devDependencies") if isinstance(j.get("devDependencies"), dict) else {}
        out["dependencies"] = {"runtime": len(deps), "dev": len(dev)}
        if out["name"]:
            ln1 = _line_of(text, '"name"') or 1
            ln2 = _line_of(text, '"description"') or min(len(lines), 8)
            out["evidence_lines"] = f"{ln1}-{ln2}"
        return out
    if base.lower() == "pyproject.toml":
        j = {}
        if tomllib:
            try:
                j = tomllib.loads(text)
            except Exception:
                j = {}
        proj = j.get("project", {}) if isinstance(j, dict) else {}
        tool = j.get("tool", {}) if isinstance(j, dict) else {}
        poetry = tool.get("poetry", {}) if isinstance(tool, dict) else {}
        out["name"] = proj.get("name") or poetry.get("name")
        out["version"] = proj.get("version") or poetry.get("version")
        lic = proj.get("license")
        out["license"] = lic.get("text") if isinstance(lic, dict) else (lic or poetry.get("license"))
        deps = proj.get("dependencies") or poetry.get("dependencies") or {}
        if isinstance(deps, list):
            out["dependencies"] = {"runtime": len([d for d in deps if "extra ==" not in str(d)]), "dev": len([d for d in deps if "extra ==" in str(d)])}
        elif isinstance(deps, dict):
            out["dependencies"] = {"runtime": len([k for k in deps if str(k).lower() != "python"]), "dev": 0}
        scripts = tool.get("poetry", {}).get("scripts") if isinstance(tool.get("poetry"), dict) else None
        if isinstance(scripts, dict):
            out["notes"].append("poetry.scripts: " + ", ".join(list(scripts)[:10]))
        if proj.get("scripts"):
            out["notes"].append("project.scripts: " + ", ".join(list(proj["scripts"])[:10]))
        out["evidence_lines"] = f"1-{min(len(lines), 25)}"
        return out
    if base.lower() == "setup.py":
        m = re.search(r"name\s*=\s*[\"']([^\"']+)", text)
        v = re.search(r"version\s*=\s*[\"']([^\"']+)", text)
        out["name"], out["version"] = (m.group(1) if m else None), (v.group(1) if v else None)
        m2 = re.search(r"install_requires\s*=\s*\[(.*?)\]", text, re.S)
        out["dependencies"] = {"runtime": len(re.findall(r"[\"'][^\"']+[\"']", m2.group(1))) if m2 else 0, "dev": 0}
        if re.search(r"cmdclass|install_requires|setuptools", text):
            out["notes"].append("setup.py present")
        out["evidence_lines"] = f"1-{min(len(lines), 20)}"
        return out
    if base.lower().endswith("requirements.txt"):
        reqs = [l.strip() for l in lines if l.strip() and not l.strip().startswith("#")]
        out["dependencies"] = {"runtime": len(reqs), "dev": 0}
        out["evidence_lines"] = f"1-{min(len(lines), 30)}"
        return out
    for label, pat in (("name", r"^\s*name\s*=\s*[\"']([^\"']+)"), ("version", r"^\s*version\s*=\s*[\"']([^\"']+)")):
        m = re.search(pat, text, re.M)
        if m:
            out[label] = m.group(1)
    out["evidence_lines"] = f"1-{min(len(lines), 20)}"
    return out


def analyze_repo(archive_path: Path, source_id: str, rel_path: str) -> dict:
    prof = {
        "schema_version": "1.0",
        "source_id": source_id,
        "rel_path": rel_path,
        "generated_at": now_iso(),
        "archive": {"sha256": None, "file_count": 0, "entry_count": 0, "uncompressed_bytes": 0, "compressed_bytes": 0, "root_prefix": "", "error": None},
        "path_safety": {"traversal_entries": [], "symlink_entries": [], "encrypted_entries": 0},
        "license": {"primary_file": None, "class": "Unknown", "files": [], "evidence_lines": "1-12"},
        "manifests": [],
        "readme": None,
        "signals": {},
        "signal_summary": {},
        "external_domains": [],
        "file_stats": {},
        "key_facts": [],
        "limitations": [],
    }
    try:
        if not zipfile.is_zipfile(archive_path):
            prof["archive"]["error"] = "not_a_zip"
            return prof
        with zipfile.ZipFile(archive_path, "r") as zf:
            infos = zf.infolist()
            files = []
            for zi in infos:
                name, traversal, absolute = safe_zip_name(zi.filename)
                mode = (zi.external_attr >> 16) & 0o170000
                if traversal or absolute:
                    prof["path_safety"]["traversal_entries"].append(zi.filename)
                if mode == 0o120000:
                    prof["path_safety"]["symlink_entries"].append(zi.filename)
                if zi.flag_bits & 0x1:
                    prof["path_safety"]["encrypted_entries"] += 1
                if zi.is_dir():
                    continue
                files.append((zi, name))
            names = [n for _, n in files]
            roots = {n.split("/")[0] for n in names if "/" in n}
            root = next(iter(roots)) if len(roots) == 1 and all("/" in n for n in names) else ""
            prof["archive"].update({
                "entry_count": len(infos), "file_count": len(files),
                "uncompressed_bytes": sum(zi.file_size for zi, _ in files),
                "compressed_bytes": sum(zi.compress_size for zi, _ in files),
                "root_prefix": root,
            })
            rel_files = []
            for zi, name in files:
                rel = name[len(root) + 1:] if root and name.startswith(root + "/") else name
                rel_files.append((zi, name, rel))
            ext_counter = Counter(Path(rel).suffix.lower() or "(none)" for _, _, rel in rel_files)
            prof["file_stats"]["by_extension_top"] = dict(ext_counter.most_common(15))
            prof["file_stats"]["tests_count"] = sum(1 for _, _, rel in rel_files if re.search(r"(^|/)(tests?|__tests__)/|(^|/)(test_|.*\.(test|spec)\.)", rel, re.I))
            prof["file_stats"]["docs_files"] = sum(1 for _, _, rel in rel_files if rel.lower().endswith((".md", ".rst", ".mdx")))
            prof["file_stats"]["ci_workflows"] = sum(1 for _, _, rel in rel_files if re.search(r"^\.github/workflows/.+\.ya?ml$", rel, re.I))
            prof["file_stats"]["code_files"] = sum(1 for _, _, rel in rel_files if Path(rel).suffix.lower() in CODE_EXTENSIONS)
            prof["file_stats"]["code_bytes"] = sum(zi.file_size for zi, _, rel in rel_files if Path(rel).suffix.lower() in CODE_EXTENSIONS)
            prof["file_stats"]["largest_files"] = [
                {"entry": name, "size": zi.file_size} for zi, name, _ in sorted(rel_files, key=lambda x: -x[0].file_size)[:10]
            ]
            prof["file_stats"]["binary_files"] = [
                {"entry": name, "size": zi.file_size} for zi, name, rel in rel_files if Path(rel).suffix.lower() in BINARY_EXT
            ][:20]
            top_dirs = Counter(rel.split("/")[0] for _, _, rel in rel_files if "/" in rel)
            prof["file_stats"]["top_dirs"] = dict(top_dirs.most_common(12))
            dates = sorted({tuple(zi.date_time) for zi, _, _ in rel_files if zi.date_time and zi.date_time[0] >= 1980})
            if dates:
                prof["file_stats"]["zip_mtime_min"] = "%04d-%02d-%02d" % dates[0][:3]
                prof["file_stats"]["zip_mtime_max"] = "%04d-%02d-%02d" % dates[-1][:3]
            prof["file_stats"]["uncompressed_bytes"] = prof["archive"]["uncompressed_bytes"]

            # license candidates
            lic = []
            for zi, name, rel in rel_files:
                base = Path(rel).name
                depth = rel.count("/")
                if LICENSE_RE.match(base) and depth <= 2:
                    lic.append((depth, 0 if "LICENSE" in base.upper() else 1, rel, zi))
            lic.sort(key=lambda x: (x[0], x[1], x[2]))
            prof["license"]["files"] = [x[2] for x in lic[:8]]
            for depth, _, rel, zi in lic:
                if zi.file_size > 300_000:
                    continue
                txt = _read(zf, zi.filename, 60000)
                cls = classify_license_text(txt)
                if prof["license"]["primary_file"] is None:
                    prof["license"]["primary_file"] = rel
                    prof["license"]["class"] = cls
                    ln = max(1, min(len(txt.splitlines()), 15))
                    prof["license"]["evidence_lines"] = f"1-{ln}"
                if cls != "Other":
                    prof["license"]["primary_file"] = rel
                    prof["license"]["class"] = cls
                    ln = max(1, min(len(txt.splitlines()), 15))
                    prof["license"]["evidence_lines"] = f"1-{ln}"
                    break

            # manifests
            man = []
            for zi, name, rel in rel_files:
                base = Path(rel).name
                depth = rel.count("/")
                if depth <= MANIFEST_DEPTH and base.lower() in {"package.json", "pyproject.toml", "setup.py", "requirements.txt", "cargo.toml", "go.mod", "composer.json", "gemfile", "pom.xml"}:
                    if zi.file_size > 400_000:
                        continue
                    txt = _read(zf, zi.filename, 200_000)
                    man.append(_manifest_summary(rel, base, txt))
            prof["manifests"] = man[:12]

            # readme
            readmes = []
            for zi, name, rel in rel_files:
                base = Path(rel).name
                if README_RE.match(base) and rel.count("/") <= 1:
                    pri = 0 if base.lower() == "readme.md" else 1
                    readmes.append((rel.count("/"), pri, rel, zi))
            if readmes:
                readmes.sort(key=lambda x: (x[0], x[1], x[2]))
                _, _, rrel, rzi = readmes[0]
                raw = _read(zf, rzi.filename, 350_000)
                lines = raw.splitlines()
                title = None
                for i, line in enumerate(lines, 1):
                    if line.startswith("# "):
                        title = line[2:].strip()
                        break
                headings = [{"line": i, "text": line.strip()} for i, line in enumerate(lines, 1) if re.match(r"^#{1,3}\s+\S", line)][:40]
                opening = []
                for i, line in enumerate(lines, 1):
                    s = line.strip()
                    if not s or s.startswith(("<", "![", "[![", "[![")):
                        continue
                    if s.startswith("#") and len(opening) < 2:
                        continue
                    opening.append({"line": i, "text": redact(s, 260)})
                    if len(opening) >= 10:
                        break
                prof["readme"] = {
                    "entry": rrel, "line_count": len(lines), "title": title,
                    "headings": headings, "opening": opening,
                    "has_install_section": any(re.search(r"install|安装|quick ?start|getting started|setup", h["text"], re.I) for h in headings),
                    "has_usage_section": any(re.search(r"usage|使用|how it works|workflow|features", h["text"], re.I) for h in headings),
                }

            # text scan for signals and URLs
            hits = {k: [] for k in PATTERNS}
            domain_counts = Counter()
            scanned = 0
            for zi, name, rel in rel_files:
                ext = Path(rel).suffix.lower()
                if ext not in CODE_SCAN_EXT and ext not in {".json", ".toml", ".yaml", ".yml", ".md"}:
                    continue
                if zi.file_size > 512_000 or scanned > 5000:
                    continue
                if re.search(r"(^|/)(node_modules|vendor|dist|build|\.git)/", rel, re.I):
                    continue
                scanned += 1
                txt = _read(zf, zi.filename, 500_000)
                for pat_name, rx in PATTERNS.items():
                    if len(hits[pat_name]) >= 8:
                        continue
                    for m in rx.finditer(txt):
                        line_no = txt.count("\n", 0, m.start()) + 1
                        line = txt.splitlines()[line_no - 1] if line_no - 1 < len(txt.splitlines()) else m.group(0)
                        hits[pat_name].append({"entry": rel, "line": line_no, "text": redact(line, 180)})
                        if len(hits[pat_name]) >= 8:
                            break
                if ext in {".md", ".toml", ".json", ".yaml", ".yml"} or rel.count("/") <= 1:
                    for m in URL_RE.finditer(txt):
                        host = m.group(1).split("/")[0].split(":")[0].lower().strip(".")
                        if host and host not in IGNORE_DOMAINS and not LOCAL_HOST_RE.match(host) and "." in host:
                            domain_counts[host] += 1
            prof["signals"] = hits
            prof["signal_summary"] = {k: len(v) for k, v in hits.items()}
            prof["external_domains"] = [{"domain": d, "mentions": c} for d, c in domain_counts.most_common(20)]

            # key facts (each fact has resolvable evidence)
            facts = []
            ev_license = [{"kind": "archive_entry", "path": rel_path, "entry": root + "/" + prof["license"]["primary_file"] if root and prof["license"]["primary_file"] else prof["license"]["primary_file"], "lines": prof["license"]["evidence_lines"]}] if prof["license"]["primary_file"] else []
            facts.append({"key": "license_class", "value": prof["license"]["class"], "evidence": ev_license})
            if prof["readme"]:
                rd = prof["readme"]
                ent = (root + "/" + rd["entry"]) if root else rd["entry"]
                facts.append({"key": "readme_title", "value": rd["title"], "evidence": [{"kind": "archive_entry", "path": rel_path, "entry": ent, "lines": "1-%d" % min(rd["line_count"], 25)}]})
            for m in prof["manifests"]:
                ent = (root + "/" + m["entry"]) if root else m["entry"]
                facts.append({"key": "manifest:" + m["kind"], "value": {"name": m["name"], "version": m["version"], "license": m["license"], "dependencies": m["dependencies"], "install_hooks": [h["name"] for h in m["install_hooks"]]}, "evidence": [{"kind": "archive_entry", "path": rel_path, "entry": ent, "lines": m["evidence_lines"] or "1-10"}]})
            for hook_m in prof["manifests"]:
                for h in hook_m["install_hooks"]:
                    if h.get("line"):
                        ent = (root + "/" + hook_m["entry"]) if root else hook_m["entry"]
                        facts.append({"key": "install_hook:" + h["name"], "value": h["command"], "evidence": [{"kind": "archive_entry", "path": rel_path, "entry": ent, "lines": f"{h['line']}-{h['line']}"}]})
            prof["key_facts"] = facts
    except Exception as exc:
        prof["archive"]["error"] = f"{type(exc).__name__}: {exc}"
    prof["limitations"] = [
        "离线快照静态分析：未执行代码，未安装依赖，未访问外网（除非另附网络证据记录）",
        "ZIP 不包含 git 提交历史；维护活跃度、贡献者集中度与真实下载量不能仅凭快照确认",
        "静态信号仅作线索：命中 eval/subprocess 等模式不等于恶意，需人工结合上下文判定",
        "许可证分类基于 LICENSE 文本启发式识别，不构成法律意见",
    ]
    return prof


def render_profile_md(prof: dict) -> str:
    lines = [f"# 仓库静态画像 · {prof['rel_path']}", ""]
    a = prof["archive"]
    lines += [f"- source_id：`{prof['source_id']}`", f"- 文件数：{a['file_count']:,}；解压后大小：{a['uncompressed_bytes']:,} 字节；根前缀：`{a['root_prefix']}`", f"- 许可证：**{prof['license']['class']}**（{prof['license'].get('primary_file')}）", f"- 归档异常：{a.get('error') or '无'}；路径穿越条目：{len(prof['path_safety']['traversal_entries'])}；符号链接：{len(prof['path_safety']['symlink_entries'])}", ""]
    rd = prof.get("readme")
    if rd:
        lines += ["## README 摘要", "", f"- 文件：`{rd['entry']}`（{rd['line_count']} 行）", f"- 标题：{rd.get('title') or '(未识别)'}", "- 开头要点："]
        for x in rd.get("opening", [])[:8]:
            lines.append(f"  - L{x['line']}: {x['text']}")
        lines += ["- 主要标题："]
        for h in rd.get("headings", [])[:24]:
            lines.append(f"  - L{h['line']}: {h['text']}")
        lines.append("")
    if prof["manifests"]:
        lines += ["## 清单文件", "", "| 文件 | 名称 | 版本 | 声明许可 | 依赖(运行/开发) | 安装钩子 |", "|---|---|---|---|---|---|"]
        for m in prof["manifests"]:
            hooks = ",".join(h["name"] for h in m["install_hooks"]) or "-"
            lines.append(f"| `{m['entry']}` | {m.get('name') or '-'} | {m.get('version') or '-'} | {m.get('license') or '-'} | {m['dependencies'].get('runtime', 0)}/{m['dependencies'].get('dev', 0)} | {hooks} |")
        lines.append("")
    lines += ["## 静态信号", ""]
    if any(prof["signal_summary"].values()):
        for k, v in prof["signal_summary"].items():
            lines.append(f"- `{k}`：{v} 条")
            for hit in prof["signals"].get(k, [])[:4]:
                lines.append(f"  - `{hit['entry']}:{hit['line']}` — {hit['text']}")
    else:
        lines.append("- 未命中预置静态信号（不等于无风险）")
    lines += ["", "## 外部域名（README/清单，前 15）", ""]
    if prof["external_domains"]:
        lines.append("、".join(f"{x['domain']}({x['mentions']})" for x in prof["external_domains"][:15]))
    else:
        lines.append("- 未提取到")
    fs = prof["file_stats"]
    lines += ["", "## 文件画像", "", f"- 扩展名 Top：`{json.dumps(fs.get('by_extension_top', {}), ensure_ascii=False)}`", f"- 测试相关文件：{fs.get('tests_count', 0)}；Markdown/RST 文档：{fs.get('docs_files', 0)}；CI 工作流：{fs.get('ci_workflows', 0)}；代码文件：{fs.get('code_files', 0)}", f"- 可执行/二进制文件：{len(fs.get('binary_files', []))} 个" + (f"（{', '.join(x['entry'] for x in fs.get('binary_files', [])[:5])}）" if fs.get('binary_files') else ""), f"- ZIP 条目时间范围：{fs.get('zip_mtime_min', 'n/a')} ~ {fs.get('zip_mtime_max', 'n/a')}（仅元数据，不等于发布或提交时间）", ""]
    lines += ["## 限制", ""] + [f"- {x}" for x in prof.get("limitations", [])] + [""]
    return "\n".join(lines)


def write_profile(prof: dict, out_dir: Path):
    from .common import dump_json, atomic_write_text
    out_dir.mkdir(parents=True, exist_ok=True)
    dump_json(out_dir / (prof["source_id"] + ".json"), prof)
    atomic_write_text(out_dir / (prof["source_id"] + ".md"), render_profile_md(prof))
