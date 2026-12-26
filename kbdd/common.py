# -*- coding: utf-8 -*-
"""Shared helpers for kb-dd-distill. Python standard library only."""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
VERSION_FILE = SKILL_ROOT / "VERSION"

TEXT_EXTENSIONS = {
    ".md", ".txt", ".json", ".jsonl", ".yaml", ".yml", ".py", ".mjs", ".js",
    ".cjs", ".ts", ".tsx", ".jsx", ".sh", ".ps1", ".cmd", ".bat", ".toml",
    ".html", ".htm", ".css", ".csv", ".xml", ".ini", ".cfg", ".rst", ".tex",
}
CODE_EXTENSIONS = {
    ".py", ".mjs", ".js", ".cjs", ".ts", ".tsx", ".jsx", ".sh", ".ps1",
    ".cmd", ".bat", ".go", ".rs", ".java", ".c", ".cc", ".cpp", ".h", ".hpp",
    ".cs", ".rb", ".php", ".swift", ".kt", ".sql",
}
SOURCE_TEXT_EXTENSIONS = {".md", ".txt", ".rst", ".html", ".htm", ".py", ".mjs", ".js", ".ts", ".json", ".toml", ".yaml", ".yml"}

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", ".pytest_cache", ".mypy_cache"}

SECRET_PATTERNS = [
    re.compile(r"\b(sk-[A-Za-z0-9_-]{16,})\b"),
    re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,})\b"),
    re.compile(r"\b(AKIA[0-9A-Z]{16})\b"),
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{20,}"),
    re.compile(r"(?i)((?:api[_-]?key|token|secret|password)\s*[:=]\s*)[\"']?([^\s\"']{12,})"),
]


def read_version() -> str:
    try:
        return VERSION_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return "0.0.0"


def now_iso() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8", errors="replace"))


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk_size)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def canonical_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def atomic_write_bytes(path: Path, data: bytes) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp.%d" % os.getpid())
    with open(tmp, "wb") as f:
        f.write(data)
    last = None
    for delay in (0, 0.05, 0.2, 0.5, 1.0):
        if delay:
            time.sleep(delay)
        try:
            os.replace(tmp, path)
            return
        except OSError as exc:  # transient locks on Windows
            last = exc
    try:
        os.unlink(tmp)
    except OSError:
        pass
    raise last


def atomic_write_text(path: Path, text: str) -> None:
    atomic_write_bytes(path, text.encode("utf-8"))


def dump_json(path: Path, obj) -> None:
    atomic_write_text(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def load_json(path: Path, default=None):
    p = Path(path)
    if not p.exists():
        return default
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def write_jsonl(path: Path, rows) -> None:
    lines = []
    for row in rows:
        lines.append(json.dumps(row, ensure_ascii=False, sort_keys=True))
    atomic_write_text(path, ("\n".join(lines) + ("\n" if lines else "")))


def read_jsonl(path: Path):
    p = Path(path)
    if not p.exists():
        return []
    rows = []
    with open(p, "r", encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            s = line.strip()
            if not s:
                continue
            try:
                rows.append(json.loads(s))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{p}:{i}: invalid JSONL: {exc}") from exc
    return rows


def norm_rel(path) -> str:
    return str(path).replace("\\", "/").lstrip("./")


def human_bytes(n) -> str:
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024.0
    return f"{n:.1f} TB"


def redact(text: str, limit: int = 220) -> str:
    s = str(text or "").replace("\r", " ").replace("\n", " ")
    for pat in SECRET_PATTERNS:
        if pat.groups >= 2:
            s = pat.sub(lambda m: (m.group(1) or "") + "[REDACTED]", s)
        else:
            s = pat.sub("[REDACTED]", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit]


def safe_zip_name(name: str):
    """Return (normalized, traversal, absolute)."""
    n = str(name).replace("\\", "/")
    absolute = n.startswith("/") or bool(re.match(r"^[A-Za-z]:", n))
    norm = os.path.normpath(n).replace("\\", "/")
    traversal = norm == ".." or norm.startswith("../") or "/../" in ("/" + norm + "/")
    return norm, traversal, absolute


def classify_license_text(text: str) -> str:
    t = (text or "")[:40000]
    low = t.lower()
    if "gnu affero general public license" in low:
        return "AGPL-3.0"
    if "gnu general public license" in low:
        if "version 3" in low:
            return "GPL-3.0"
        if "version 2" in low:
            return "GPL-2.0"
        return "GPL"
    if "gnu lesser general public license" in low:
        return "LGPL"
    if "apache license" in low and ("version 2.0" in low or "apache license, version 2.0" in low):
        return "Apache-2.0"
    if "mozilla public license" in low:
        return "MPL-2.0"
    if "mit license" in low or "permission is hereby granted, free of charge" in low:
        return "MIT"
    if "redistribution and use in source and binary forms" in low:
        if "neither the name" in low or "may not be used to endorse" in low:
            return "BSD-3-Clause"
        return "BSD-2-Clause"
    if "the unlicense" in low or "this is free and unencumbered software released into the public domain" in low:
        return "Unlicense"
    if "creative commons" in low:
        if "cc0" in low or "public domain dedication" in low:
            return "CC0-1.0"
        if "attribution" in low:
            return "CC-BY"
        return "CC"
    if "business source license" in low or "functional source license" in low:
        return "Source-Available"
    if "all rights reserved" in low and len(t) < 400:
        return "Proprietary"
    return "Other"


PERMISSIVE_LICENSES = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "Unlicense", "CC0-1.0", "0BSD", "Zlib"}
COPYLEFT_LICENSES = {"GPL", "GPL-2.0", "GPL-3.0", "AGPL-3.0", "LGPL", "MPL-2.0"}


def ensure_utf8_stdout():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def line_count_text(text: str) -> int:
    if not text:
        return 0
    return text.count("\n") + (0 if text.endswith("\n") else 1)
