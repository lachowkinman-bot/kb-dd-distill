# -*- coding: utf-8 -*-
"""Read-only recursive inventory, archive manifest and exact duplicate detection."""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from .common import (
    SKIP_DIRS, atomic_write_text, canonical_json, classify_license_text, dump_json,
    human_bytes, now_iso, norm_rel, read_jsonl, safe_zip_name, sha256_file,
    sha256_text, write_jsonl,
)

DOC_EXT = {".md", ".txt", ".pdf", ".epub", ".mobi", ".azw3", ".docx", ".pptx", ".doc", ".ppt", ".odt", ".html", ".htm", ".rtf", ".csv"}
ARCHIVE_EXT = {".zip"}
INSTALLER_EXT = {".exe", ".dmg", ".apk", ".msi", ".pkg", ".deb", ".rpm"}
MEDIA_EXT = {".jpg", ".jpeg", ".png", ".svg", ".gif", ".webp", ".mp4", ".mov", ".mkv", ".mp3", ".wav", ".woff", ".woff2", ".ttf", ".otf", ".ico"}
CODE_EXT = {".py", ".mjs", ".js", ".cjs", ".ts", ".tsx", ".jsx", ".json", ".jsonl", ".yaml", ".yml", ".toml", ".sh", ".ps1", ".bat", ".cmd", ".css", ".xml", ".map", ".mts", ".cts", ".go", ".rs", ".java", ".c", ".cc", ".cpp", ".h", ".hpp", ".cs", ".rb", ".php", ".swift", ".kt", ".sql", ".vue", ".svelte", ".lock", ".ipynb"}
CACHE_EXT = {".body", ".etag", ".pyc", ".pyo", ".tmp"}

CACHE_PATH_MARKERS = (
    "/.raw_cache/", "/_corpus-test/", "/_extracted/", "/_grounding/", "/_md/",
    "/_ocr/", "/_ocr-check/", "/_test/", "/_verification/", "/_dist/",
    "/tests/work/", "/__pycache__/", "/repo_content/", "/audit/evidence/",
    "/node_modules/", "/.git/",
)

MANIFEST_NAMES = {"package.json", "pyproject.toml", "setup.py", "setup.cfg", "requirements.txt", "cargo.toml", "go.mod", "composer.json", "gemfile", "pom.xml", "uv.lock", "package-lock.json", "pnpm-lock.yaml"}
README_RE = re.compile(r"^readme(\.[a-z0-9-]+)?$", re.I)
LICENSE_RE = re.compile(r"^(licen[cs]e|copying)(\.[a-z0-9-]+)?$", re.I)


def raw_kind(ext: str) -> str:
    e = ext.lower()
    if e in CACHE_EXT:
        return "cache"
    if e in ARCHIVE_EXT:
        return "archive"
    if e in INSTALLER_EXT:
        return "installer"
    if e in DOC_EXT:
        return "document"
    if e in MEDIA_EXT:
        return "media"
    if e in CODE_EXT:
        return "code_text"
    if e == "":
        return "no_ext"
    return "other"


def path_flags(rel_path: str, ext: str):
    wrapped = "/" + rel_path.lower() + "/"
    flags = []
    if any(m in wrapped for m in CACHE_PATH_MARKERS):
        flags.append("cache_or_mirror")
    if "/repo_content/" in wrapped or "/audit/evidence/" in wrapped or "/.raw_cache/" in wrapped:
        flags.append("repo_mirror")
    if ext.lower() in CACHE_EXT:
        flags.append("cache_ext")
    return sorted(set(flags))


def _read_zip_text(zf: zipfile.ZipFile, info: zipfile.ZipInfo, limit: int = 32768) -> str:
    try:
        with zf.open(info, "r") as f:
            data = f.read(limit)
        return data.decode("utf-8", errors="replace")
    except Exception:
        return ""


def scan_archive(path: Path, item_id: str, rel_path: str, entries_out: list):
    info_out = {
        "archive_item_id": item_id,
        "rel_path": rel_path,
        "sha256": None,
        "entry_count": 0,
        "file_count": 0,
        "uncompressed_bytes": 0,
        "compressed_bytes": 0,
        "root_prefix": "",
        "license_files": [],
        "license_class": "Unknown",
        "has_manifest": False,
        "has_readme": False,
        "fingerprint": None,
        "traversal_entries": 0,
        "symlink_entries": 0,
        "encrypted_entries": 0,
        "error": None,
    }
    try:
        if not zipfile.is_zipfile(path):
            info_out["error"] = "not_a_zip"
            return info_out
        with zipfile.ZipFile(path, "r") as zf:
            infos = zf.infolist()
            info_out["entry_count"] = len(infos)
            first_names = [i.filename.replace("\\", "/") for i in infos if not i.is_dir()]
            roots = {n.split("/")[0] for n in first_names if "/" in n}
            info_out["root_prefix"] = next(iter(roots)) if len(roots) == 1 and all("/" in n for n in first_names) else ""
            fp = hashlib.sha256()
            rels = []
            lic_candidates = []
            for zi in infos:
                raw_name = zi.filename
                name, traversal, absolute = safe_zip_name(raw_name)
                if traversal or absolute:
                    info_out["traversal_entries"] += 1
                mode = (zi.external_attr >> 16) & 0o170000
                is_symlink = (mode == 0o120000)
                if is_symlink:
                    info_out["symlink_entries"] += 1
                if zi.flag_bits & 0x1:
                    info_out["encrypted_entries"] += 1
                if zi.is_dir():
                    continue
                info_out["file_count"] += 1
                info_out["uncompressed_bytes"] += zi.file_size
                info_out["compressed_bytes"] += zi.compress_size
                r = name[len(info_out["root_prefix"]) + 1:] if info_out["root_prefix"] and name.startswith(info_out["root_prefix"] + "/") else name
                rels.append((r, zi.file_size, zi.CRC))
                base = os.path.basename(name)
                depth = name.count("/")
                if LICENSE_RE.match(base) and depth <= 3:
                    lic_candidates.append((depth, name, zi))
                if base.lower() in MANIFEST_NAMES:
                    info_out["has_manifest"] = True
                if README_RE.match(base) and depth <= 2:
                    info_out["has_readme"] = True
                entries_out.append({
                    "archive_item_id": item_id,
                    "archive_rel_path": rel_path,
                    "entry": name,
                    "size": zi.file_size,
                    "compressed_size": zi.compress_size,
                    "crc": zi.CRC,
                    "date_time": list(zi.date_time),
                    "flags": [f for f, on in (("traversal", traversal or absolute), ("symlink", is_symlink), ("encrypted", bool(zi.flag_bits & 0x1))) if on],
                })
            for r, size, crc in sorted(rels):
                fp.update(f"{r}|{size}|{crc}\n".encode("utf-8", errors="replace"))
            info_out["fingerprint"] = fp.hexdigest()
            lic_candidates.sort(key=lambda x: (x[0], 0 if "LICENSE" in x[1].upper() else 1, x[1]))
            info_out["license_files"] = [x[1] for x in lic_candidates[:8]]
            for _, name, zi in lic_candidates:
                if zi.file_size <= 200000:
                    txt = _read_zip_text(zf, zi, 40000)
                    if txt.strip():
                        cls = classify_license_text(txt)
                        if cls != "Other" or info_out["license_class"] == "Unknown":
                            info_out["license_class"] = cls
                        if cls != "Other":
                            break
    except Exception as exc:
        info_out["error"] = f"{type(exc).__name__}: {exc}"
    return info_out


def _scan(root: Path, run_dir: Path):
    root = root.resolve()
    run_dir = run_dir.resolve()
    run_rel = None
    try:
        run_rel = run_dir.relative_to(root).as_posix()
    except ValueError:
        run_rel = None

    items = []
    excluded_dirs = []
    errors = []
    archive_rows = []
    archive_entries = []
    t0 = time.time()

    for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        cur = Path(dirpath)
        try:
            cur_rel = cur.relative_to(root).as_posix()
        except ValueError:
            cur_rel = "."
        if cur_rel == ".":
            cur_rel = ""
        kept = []
        for d in sorted(dirnames):
            full = cur / d
            rel = (cur_rel + "/" + d).lstrip("/") if cur_rel else d
            reason = None
            if d in SKIP_DIRS:
                reason = "default_skip_dir"
            elif run_rel and (full.resolve() == run_dir or rel == run_rel):
                reason = "run_output_dir"
            if reason:
                excluded_dirs.append({"path": rel, "reason": reason})
            else:
                kept.append(d)
        dirnames[:] = kept
        for fn in sorted(filenames):
            full = cur / fn
            rel = (cur_rel + "/" + fn) if cur_rel else fn
            rel = rel.replace("\\", "/")
            try:
                st = full.lstat()
                is_link = full.is_symlink()
                size = int(st.st_size)
                mtime_ns = int(st.st_mtime_ns)
            except OSError as exc:
                errors.append({"path": rel, "error": f"stat: {exc}"})
                continue
            ext = Path(fn).suffix.lower()
            if is_link:
                try:
                    sha = sha256_text(os.readlink(full))
                except OSError:
                    sha = None
                flags = ["symlink"]
            else:
                try:
                    sha = sha256_file(full)
                except OSError as exc:
                    sha = None
                    errors.append({"path": rel, "error": f"read: {exc}"})
                flags = []
            flags += path_flags(rel, ext)
            item_id = "I-" + hashlib.sha1(rel.encode("utf-8")).hexdigest()[:12]
            parts = rel.split("/")
            item = {
                "item_id": item_id,
                "rel_path": rel,
                "name": fn,
                "ext": ext,
                "size": size,
                "sha256": sha,
                "mtime_ns": mtime_ns,
                "top_bucket": parts[0] if len(parts) > 1 else "(root)",
                "kind_raw": raw_kind(ext),
                "path_flags": sorted(set(flags)),
                "is_symlink": is_link,
            }
            items.append(item)
            if ext == ".zip" and not is_link:
                ainfo = scan_archive(full, item_id, rel, archive_entries)
                ainfo["sha256"] = sha
                archive_rows.append(ainfo)

    # exact duplicate groups
    by_sha = defaultdict(list)
    for it in items:
        if it.get("sha256"):
            by_sha[it["sha256"]].append(it)
    dup_groups = []
    for sha, group in by_sha.items():
        if len(group) > 1:
            paths = sorted(x["rel_path"] for x in group)
            dup_groups.append({"sha256": sha, "size": group[0]["size"], "count": len(group), "items": sorted(x["item_id"] for x in group), "paths": paths})
    dup_groups.sort(key=lambda g: (-g["size"], g["paths"][0]))

    by_fp = defaultdict(list)
    for a in archive_rows:
        if a.get("fingerprint"):
            by_fp[a["fingerprint"]].append(a)
    dup_archives = []
    for fp, group in by_fp.items():
        if len(group) > 1:
            dup_archives.append({
                "archive_fingerprint": fp,
                "count": len(group),
                "items": sorted(x["archive_item_id"] for x in group),
                "paths": sorted(x["rel_path"] for x in group),
                "file_count": group[0]["file_count"],
                "license_class": group[0]["license_class"],
            })
    dup_archives.sort(key=lambda g: g["paths"][0])

    # stable digests
    h_inv = hashlib.sha256()
    h_lite = hashlib.sha256()
    for it in sorted(items, key=lambda x: x["rel_path"]):
        h_inv.update(f"{it['rel_path']}|{it.get('sha256')}|{it['size']}\n".encode("utf-8"))
        h_lite.update(f"{it['rel_path']}|{it['size']}|{it['mtime_ns']}\n".encode("utf-8"))

    by_kind = Counter(it["kind_raw"] for it in items)
    by_ext = Counter(it["ext"] or "(none)" for it in items)
    by_bucket = Counter(it["top_bucket"] for it in items)
    bytes_bucket = defaultdict(int)
    for it in items:
        bytes_bucket[it["top_bucket"]] += it["size"]
    summary = {
        "schema_version": "1.0",
        "root": str(root),
        "scanned_at": now_iso(),
        "elapsed_seconds": round(time.time() - t0, 2),
        "files_total": len(items),
        "bytes_total": sum(it["size"] for it in items),
        "hashed_files": sum(1 for it in items if it.get("sha256")),
        "errors": errors,
        "excluded_dirs": excluded_dirs,
        "by_kind_raw": dict(sorted(by_kind.items())),
        "by_extension_top": dict(by_ext.most_common(20)),
        "by_bucket": [{"bucket": k, "files": v, "bytes": bytes_bucket[k]} for k, v in by_bucket.most_common()],
        "archives": {
            "count": len(archive_rows),
            "with_errors": sum(1 for a in archive_rows if a.get("error")),
            "entry_rows": len(archive_entries),
            "license_classes": dict(Counter(a["license_class"] for a in archive_rows)),
        },
        "duplicates": {
            "exact_groups": len(dup_groups),
            "exact_redundant_files": sum(g["count"] - 1 for g in dup_groups),
            "exact_redundant_bytes": sum((g["count"] - 1) * g["size"] for g in dup_groups),
            "archive_groups": len(dup_archives),
            "archive_redundant_copies": sum(g["count"] - 1 for g in dup_archives),
        },
        "inventory_digest": h_inv.hexdigest(),
        "tree_lite_digest": h_lite.hexdigest(),
    }
    return items, archive_rows, archive_entries, dup_groups, dup_archives, summary


def render_coverage(summary: dict) -> str:
    lines = []
    lines.append("# 全库盘点与覆盖度报告")
    lines.append("")
    lines.append(f"- 扫描时间：{summary['scanned_at']}")
    lines.append(f"- 根目录：`{summary['root']}`")
    lines.append(f"- 纳入文件：**{summary['files_total']:,}** 个，合计 **{human_bytes(summary['bytes_total'])}**")
    lines.append(f"- 成功读取并计算 SHA-256：{summary['hashed_files']:,} 个；读取错误：{len(summary['errors'])} 个")
    lines.append(f"- 整库指纹（inventory_digest）：`{summary['inventory_digest']}`")
    lines.append("")
    lines.append("## 1. 按一级桶分布")
    lines.append("")
    lines.append("| 桶 | 文件数 | 体积 |")
    lines.append("|---|---:|---:|")
    for b in summary["by_bucket"]:
        lines.append(f"| {b['bucket']} | {b['files']:,} | {human_bytes(b['bytes'])} |")
    lines.append("")
    lines.append("## 2. 文件形态")
    lines.append("")
    lines.append("| kind_raw | 数量 |")
    lines.append("|---|---:|")
    for k, v in summary["by_kind_raw"].items():
        lines.append(f"| {k} | {v:,} |")
    lines.append("")
    lines.append("## 3. 归档与重复")
    lines.append("")
    a = summary["archives"]
    d = summary["duplicates"]
    lines.append(f"- zip 归档：{a['count']} 个（解析异常 {a['with_errors']} 个，条目行 {a['entry_rows']:,} 条）")
    lines.append(f"- 归档许可证分类：{json.dumps(a['license_classes'], ensure_ascii=False)}")
    lines.append(f"- 字节级完全重复：{d['exact_groups']} 组，冗余 {d['exact_redundant_files']} 个文件 / {human_bytes(d['exact_redundant_bytes'])}")
    lines.append(f"- 内容指纹重复归档：{d['archive_groups']} 组，冗余 {d['archive_redundant_copies']} 个归档")
    lines.append("")
    lines.append("## 4. 排除目录与口径")
    lines.append("")
    lines.append("以下目录未计入扫描，原因逐条登记：")
    lines.append("")
    for e in summary["excluded_dirs"]:
        lines.append(f"- `{e['path']}` — {e['reason']}")
    if not summary["excluded_dirs"]:
        lines.append("- 无")
    lines.append("")
    lines.append("口径说明：所有纳入文件只读扫描并计算 SHA-256；zip 只读取中央目录与许可证文本，不解压、不执行其中代码；符号链接不跟随。`.body/.etag`、仓库镜像、审计证据与缓存计入库存并单独标记，后续分诊只归档、不进入深审。")
    lines.append("")
    return "\n".join(lines) + "\n"


def cmd_inventory(args) -> int:
    root = Path(args.root).resolve()
    run_dir = Path(args.run).resolve()
    if not root.is_dir():
        print(f"ERROR: root not found: {root}")
        return 2
    out_dir = run_dir / "inventory"
    out_dir.mkdir(parents=True, exist_ok=True)
    items, archive_rows, archive_entries, dup_groups, dup_archives, summary = _scan(root, run_dir)
    write_jsonl(out_dir / "items.jsonl", items)
    write_jsonl(out_dir / "archive_manifest.jsonl", archive_rows)
    write_jsonl(out_dir / "archive_entries.jsonl", archive_entries)
    dump_json(out_dir / "duplicates_exact.json", {"groups": dup_groups})
    dump_json(out_dir / "duplicates_archives.json", {"groups": dup_archives})
    dump_json(out_dir / "summary.json", summary)
    atomic_write_text(out_dir / "coverage.md", render_coverage(summary))
    print(f"inventory OK: files={summary['files_total']} bytes={human_bytes(summary['bytes_total'])} archives={summary['archives']['count']} exact_dup_groups={summary['duplicates']['exact_groups']} archive_dup_groups={summary['duplicates']['archive_groups']} digest={summary['inventory_digest'][:16]}")
    return 0
