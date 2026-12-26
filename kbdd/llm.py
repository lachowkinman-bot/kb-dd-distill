# -*- coding: utf-8 -*-
"""Optional OpenAI-compatible Chat Completions client for single-source auto distillation.

Only used by `kbdd one auto`. No network calls happen in any other command or in selftest
(selftest uses a local mock HTTP server on 127.0.0.1).
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from .common import load_json, now_iso, redact


class LLMError(RuntimeError):
    pass


def normalize_endpoint(base_url: str) -> str:
    u = (base_url or "").strip().rstrip("/")
    if not u:
        raise LLMError("base_url is empty")
    if not u.startswith(("http://", "https://")):
        raise LLMError("base_url must start with http:// or https://")
    if u.endswith("/chat/completions"):
        return u
    if u.endswith("/v1"):
        return u + "/chat/completions"
    return u + "/v1/chat/completions"


def _http_post_json(url: str, payload: dict, api_key: str, timeout: int):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "kb-dd-distill/1.1"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:800]
        except Exception:
            detail = ""
        if api_key:
            detail = detail.replace(api_key, "[REDACTED]")
        raise LLMError(f"HTTP {exc.code} from LLM endpoint: {detail or exc.reason}") from None
    except Exception as exc:
        raise LLMError(f"LLM request failed: {type(exc).__name__}: {exc}") from None
    try:
        data = json.loads(raw)
    except Exception:
        raise LLMError("LLM endpoint returned non-JSON response: " + raw[:300]) from None
    return data


def chat_completions(base_url: str, model: str, api_key: str, messages: list, timeout: int = 180, max_tokens: int | None = None, temperature: float = 0.2):
    endpoint = normalize_endpoint(base_url)
    payload = {"model": model, "messages": messages, "temperature": temperature}
    if max_tokens:
        payload["max_tokens"] = int(max_tokens)
    data = _http_post_json(endpoint, payload, api_key, timeout)
    choices = data.get("choices") if isinstance(data, dict) else None
    if not isinstance(choices, list) or not choices:
        raise LLMError("LLM response has no choices: " + json.dumps(data, ensure_ascii=False)[:300])
    ch = choices[0] or {}
    msg = ch.get("message") or {}
    content = msg.get("content")
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str):
                parts.append(part["text"])
            elif isinstance(part, str):
                parts.append(part)
        content = "\n".join(parts)
    if content is None and isinstance(ch.get("text"), str):
        content = ch.get("text")
    if not isinstance(content, str) or not content.strip():
        raise LLMError("LLM response content is empty or unsupported shape")
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    return {"content": content, "usage": usage, "endpoint": endpoint, "model": model}


def extract_json(text: str):
    if not isinstance(text, str):
        raise LLMError("JSON output is not text")
    s = text.strip().lstrip("\ufeff")
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", s)
        s = re.sub(r"\s*```$", "", s).strip()
    try:
        return json.loads(s)
    except Exception:
        pass
    start = s.find("{")
    if start < 0:
        raise LLMError("no JSON object found in LLM output")
    try:
        obj, _ = json.JSONDecoder().raw_decode(s[start:])
        if isinstance(obj, (dict, list)):
            return obj
    except Exception:
        pass
    end = s.rfind("}")
    if end > start:
        try:
            return json.loads(s[start:end + 1])
        except Exception as exc:
            raise LLMError("invalid JSON in LLM output: " + str(exc)) from None
    raise LLMError("invalid JSON in LLM output")


def _json_call(base_url, model, api_key, messages, timeout, max_tokens, max_retries, trace):
    last_err = None
    msgs = list(messages)
    for attempt in range(max(0, int(max_retries)) + 1):
        try:
            res = chat_completions(base_url, model, api_key, msgs, timeout=timeout, max_tokens=max_tokens)
            trace["calls"] += 1
            u = res.get("usage") or {}
            for k in ("prompt_tokens", "completion_tokens", "total_tokens"):
                if isinstance(u.get(k), (int, float)):
                    trace["usage"][k] = trace["usage"].get(k, 0) + u[k]
            trace["responses"].append(res["content"])
            try:
                obj = extract_json(res["content"])
                return obj
            except LLMError as exc:
                last_err = exc
                msgs = list(messages) + [{"role": "user", "content": "Your previous output was not valid JSON (" + str(exc) + "). Return ONLY the corrected single JSON object, with no markdown fence or commentary."}]
        except LLMError as exc:
            last_err = exc
            trace["calls"] += 1
            if attempt < max_retries:
                time.sleep(min(2.0, 0.3 * (attempt + 1)))
    raise LLMError(str(last_err) if last_err else "LLM JSON call failed")


CONTENT_TYPES = {
    "A": "操作方法论（可执行步骤 + 完成判据）",
    "B": "技术规范（结构化规则、标准、配置）",
    "C": "思维洞察（判断框架、反直觉观点、视角）",
    "D": "单篇/短文（线索单一）",
    "E": "人文思想（命题、思辨）",
    "F": "创作技法（写作/叙事/风格）",
}


def _line_count(text: str) -> int:
    return text.count("\n") + (0 if text.endswith("\n") else 1)


def _numbered(lines, start_line=1, end_line=None):
    end = len(lines) if end_line is None else min(end_line, len(lines))
    out = []
    for i in range(start_line - 1, end):
        out.append(f"L{i + 1}: {lines[i]}")
    return "\n".join(out)


def split_segments(manifest: dict, source_txt: str, chunk_chars: int, max_segments: int):
    lines = source_txt.splitlines()
    total_lines = max(1, len(lines))
    chunks = (manifest or {}).get("chunks") if isinstance(manifest, dict) else None
    segments = []
    if isinstance(chunks, list) and chunks:
        cur_start, cur_end, cur_len = None, None, 0
        for ch in chunks:
            if not isinstance(ch, dict):
                continue
            try:
                a = int(ch.get("startLine") or 1)
                b = int(ch.get("endLine") or a)
            except Exception:
                continue
            a = max(1, a)
            b = min(total_lines, max(a, b))
            seg_text = "\n".join(lines[a - 1:b])
            if cur_start is None:
                cur_start, cur_end, cur_len = a, b, len(seg_text)
            elif cur_len + len(seg_text) <= chunk_chars:
                cur_end = max(cur_end, b)
                cur_len += len(seg_text)
            else:
                segments.append((cur_start, cur_end))
                cur_start, cur_end, cur_len = a, b, len(seg_text)
        if cur_start is not None:
            segments.append((cur_start, cur_end))
    if not segments:
        cur_start, cur_len = 1, 0
        for i, line in enumerate(lines, 1):
            if cur_len and cur_len + len(line) + 1 > chunk_chars:
                segments.append((cur_start, i - 1))
                cur_start, cur_len = i, 0
            cur_len += len(line) + 1
        if cur_start <= total_lines:
            segments.append((cur_start, total_lines))
    if len(segments) > max_segments:
        raise LLMError(f"source is too long for single-source auto mode: {len(segments)} segments needed (max {max_segments}); raise --max-segments or split the book into parts")
    out = []
    for idx, (a, b) in enumerate(segments, 1):
        out.append({"label": f"S{idx}", "start_line": a, "end_line": b, "chars": sum(len(x) + 1 for x in lines[a - 1:b]), "text": _numbered(lines, a, b)})
    return out


def _spec_instructions(one: dict, manifest: dict, total_lines: int, method_prefix: str, language: str) -> str:
    route = ((manifest or {}).get("route") or {}) if isinstance(manifest, dict) else {}
    rec = route.get("recommended") or "unknown"
    conf = route.get("confidence") or "unknown"
    rights = one.get("rights_level") or "R1"
    reuse_rule = "R1：所有 method_atoms 的 reuse_level 必须是 R1_desensitized；只提炼抽象方法，用原创措辞重写，不复制原文句子或章节结构，不输出逐章摘要。" if rights == "R1" else "R0：method_atoms 的 reuse_level 可用 R0；仍禁止大段照抄原文，引用需标注来源。"
    return f"""你是严谨的知识蒸馏编辑。请把给定的单篇文章/书籍提炼成一个可复用 Agent Skill 的规格 JSON（one_spec）。

硬性规则：
1. 只输出一个 JSON 对象，不要 Markdown 代码块，不要解释。
2. 证据定位：claims 与 method_atoms 使用 `lines` 字段，格式 "起-止"（如 "12-25"），行号是输入文本中显示的行号 L1..L{total_lines}；即使原文是 PDF/EPUB，也必须引用抽取后的 source.txt 行号，不得编造。supported/partly_supported/unsupported 必须有合法 lines；无法验证写 unverifiable、confidence 写清、notes 解释原因。
3. claims 至少 3 条（可包含 1 条 unverifiable 或 not_applicable，但 supported 为主）；claim_type 必须是 fact/number/date/causal/value/definition/license/security/coverage/other 之一；verdict 必须是 supported/partly_supported/unsupported/unverifiable/not_applicable；confidence 必须是 high/medium/low。
4. method_atoms 至少 3 个，method_id 使用 `M-{method_prefix}-001`、`M-{method_prefix}-002`……；每个必须包含 name、phase、when_to_use、inputs（数组）、steps（≥2 条，动词开头）、decision_rules（≥1 条）、failure_modes（数组）、claim_refs（引用本 JSON 中存在的 claim_id）、reuse_level、lines。{reuse_rule}
5. skill_files 是 {{相对路径: 文件内容}} 的映射，必须包含 SKILL.md，建议包含至少 1 个 references/*.md。SKILL.md 的 frontmatter 只能有 name 与 description；name 必须等于 `{one['name']}`，description 要写清能力与触发场景（中英均可，<900 字符）；正文 < 500 行，按状态机/阶段组织（包含各阶段目标、决策规则、停止条件），并在正文或参考文件中逐一提及你生成的每个 method_id。SKILL.md 中的本地 Markdown 链接必须指向 skill_files 中真实存在的文件。不要包含 LICENSE、NOTICE.md、VERSION（构建器会自动添加）。
6. skill_files 内容必须原创重写，不复制来源原文段落；不得出现 > 开头的引用块（引用预算门禁会拦截）；不得出现英文全大写占位词（例如待办标记类词）；只能使用文本扩展名（.md/.txt/.json/.py/.mjs/.js/.sh/.yml/.yaml）。
7. content_type 选择：A 操作方法论 / B 技术规范 / C 思维洞察 / D 单篇 / E 人文思想 / F 创作技法；结合线索类型推荐 {rec}（置信度 {conf}）自行裁决。
8. ab_eval 设为 null（构建器会把单源快速通道标记为 A/B 未执行，不伪造分数）。summary、verification_notes、reuse_notes、open_items 用简洁事实句；写作语言：{language}。
9. 只提炼真正可执行、可判定、可复用的方法；不要写成读书笔记或章节摘要。来源是单篇文章时不要硬造宏大体系；若材料方法密度低，skill_files 仍应给最小可用的判断/写作/检查流程。

JSON 结构：
{{
  "name": "{one['name']}",
  "description": "……",
  "summary": "……",
  "source_level": "GREEN|YELLOW|RED",
  "reuse_boundary": "DIRECT|ADAPT|REFERENCE_ONLY|BLOCKED",
  "content_type": "A|B|C|D|E|F",
  "verification_notes": "……",
  "reuse_notes": "……",
  "open_items": ["……"],
  "claims": [
    {{"claim_id": "C-ONE-001", "claim": "……", "claim_type": "fact", "verdict": "supported", "confidence": "high", "lines": "3-5", "notes": "……"}}
  ],
  "method_atoms": [
    {{"method_id": "M-{method_prefix}-001", "name": "……", "phase": "……", "when_to_use": "……", "inputs": ["……"], "steps": ["……", "……"], "decision_rules": ["……"], "failure_modes": ["……"], "claim_refs": ["C-ONE-001"], "reuse_level": "{'R1_desensitized' if rights == 'R1' else 'R0'}", "lines": "3-5"}}
  ],
  "skill_files": {{
    "SKILL.md": "---\\nname: {one['name']}\\ndescription: |\\n  ……\\n---\\n\\n# ……\\n……",
    "references/playbook.md": "……"
  }},
  "ab_eval": null
}}
"""


def _source_header(one: dict, manifest: dict, source_txt: str, rights: str, language: str) -> str:
    route = ((manifest or {}).get("route") or {}) if isinstance(manifest, dict) else {}
    stats = ((manifest or {}).get("stats") or {}) if isinstance(manifest, dict) else {}
    return "\n".join([
        "【来源元数据】",
        f"- skill name: {one['name']}",
        f"- title: {one.get('title') or one['name']}",
        f"- source file: {one.get('source_file')}",
        f"- source sha256: {one.get('source_sha256')}",
        f"- rights_level: {rights} ({one.get('rights_basis')})",
        f"- extracted source.txt lines: {_line_count(source_txt)}; chars: {len(source_txt)}",
        f"- extractor engine: {((manifest or {}).get('engine') if isinstance(manifest, dict) else 'unknown')}; degraded: {((manifest or {}).get('degraded') if isinstance(manifest, dict) else None)}",
        f"- route hint: {route.get('recommended', 'unknown')} (confidence {route.get('confidence', 'unknown')}): {redact(str(route.get('reason', '')), 400)}",
        f"- stats: {json.dumps(stats, ensure_ascii=False)[:500]}",
        f"- output prose language: {language}",
    ])


def generate_one_spec(run_dir: Path, one: dict, manifest: dict, source_txt: str, *, base_url: str, model: str, api_key: str,
                      timeout: int = 180, max_tokens: int | None = None, max_retries: int = 2,
                      direct_max_chars: int = 45000, map_chunk_chars: int = 18000, max_segments: int = 24, language: str = "zh"):
    run_dir = run_dir.resolve()
    name = one["name"]
    prefix = re.sub(r"[^A-Z0-9]+", "-", name.upper()).strip("-")
    prefix = prefix[:24].strip("-") or "ONE"
    total_chars = len(source_txt)
    total_lines = _line_count(source_txt)
    trace = {"calls": 0, "usage": {}, "responses": []}
    endpoint = normalize_endpoint(base_url)
    if total_chars <= direct_max_chars:
        mode = "direct"
        messages = [
            {"role": "system", "content": _spec_instructions(one, manifest, total_lines, prefix, language)},
            {"role": "user", "content": _source_header(one, manifest, source_txt, one.get("rights_level", "R1"), language) + "\n\n【带行号的抽取正文 source.txt】\n" + _numbered(source_txt.splitlines()) + "\n\n请现在输出 one_spec JSON。"},
        ]
        spec = _json_call(base_url, model, api_key, messages, timeout, max_tokens, max_retries, trace)
        segments = []
    else:
        mode = "map_reduce"
        segments = split_segments(manifest, source_txt, map_chunk_chars, max_segments)
        notes = []
        for seg in segments:
            map_system = (
                "你是方法论蒸馏的证据抽取器。只读给定片段，输出严格 JSON（不要代码块/解释）："
                '{"segment":"' + seg["label"] + '","claims":[{"local_id":"' + seg["label"] + '-C1","claim":"...","claim_type":"fact|number|date|causal|value|definition|license|security|coverage|other","verdict":"supported|partly_supported|unsupported|unverifiable|not_applicable","confidence":"high|medium|low","lines":"起-止","notes":"..."}],'
                '"method_candidates":[{"name":"...","when_to_use":"...","inputs":["..."],"steps":["...","..."],"decision_rules":["..."],"failure_modes":["..."],"claim_refs":["' + seg["label"] + '-C1"],"lines":"起-止"}]}。'
                "规则：lines 使用片段中 L 后的真实行号且落在片段范围内；只记录片段能支持的内容；不要复制长段原文；claims 2–6 条，method_candidates 0–3 个；没有可提炼方法时 method_candidates 为空数组。"
            )
            map_user = _source_header(one, manifest, source_txt, one.get("rights_level", "R1"), language) + f"\n\n【片段 {seg['label']}；全局行 {seg['start_line']}-{seg['end_line']}；字符 {seg['chars']}】\n" + seg["text"] + "\n\n只输出该片段的 JSON。"
            part = _json_call(base_url, model, api_key, [{"role": "system", "content": map_system}, {"role": "user", "content": map_user}], timeout, max_tokens, max_retries, trace)
            notes.append({"segment": seg["label"], "start_line": seg["start_line"], "end_line": seg["end_line"], "notes": part})
        final_messages = [
            {"role": "system", "content": _spec_instructions(one, manifest, total_lines, prefix, language)},
            {"role": "user", "content": _source_header(one, manifest, source_txt, one.get("rights_level", "R1"), language) + "\n\n【分段证据笔记（来自原文各段的中间抽取；最终一行号必须落在 1.." + str(total_lines) + "）】\n" + json.dumps(notes, ensure_ascii=False, indent=1) + "\n\n请合并去重、剔除无证据或空泛内容，输出最终 one_spec JSON。"},
        ]
        spec = _json_call(base_url, model, api_key, final_messages, timeout, max_tokens, max_retries, trace)
        trace["segment_count"] = len(segments)
    if not isinstance(spec, dict):
        raise LLMError("LLM did not return a JSON object for one_spec")
    meta = {
        "schema_version": "1.0",
        "generated_at": now_iso(),
        "authoring": "auto_llm",
        "endpoint": endpoint,
        "base_url": base_url,
        "model": model,
        "mode": mode,
        "direct_max_chars": direct_max_chars,
        "map_chunk_chars": map_chunk_chars,
        "max_segments": max_segments,
        "segment_count": len(segments),
        "calls": trace["calls"],
        "usage": trace["usage"],
        "language": language,
    }
    return spec, meta, trace


def repair_one_spec(one: dict, previous_spec: dict, error_text: str, *, base_url: str, model: str, api_key: str,
                    timeout: int = 180, max_tokens: int | None = None, max_retries: int = 1, language: str = "zh"):
    prefix = re.sub(r"[^A-Z0-9]+", "-", one["name"].upper()).strip("-")[:24].strip("-") or "ONE"
    rights = one.get("rights_level") or "R1"
    system = (
        "你是一个 JSON 修复编辑。上一个 one_spec 未通过确定性闸门。请根据错误信息修复并输出完整的新 one_spec JSON（只输出 JSON，不要代码块/解释）。"
        "保留原有优点；修复所有错误；不得编造不存在的证据行号；不得复制原文长段；R1 素材必须原创脱敏；skill_files 的 SKILL.md frontmatter 只能 name 与 description；"
        "SKILL.md 引用所有 method_id 且本地链接存在；至少 3 个 claims、3 个 method_atoms；ab_eval 设为 null。"
    )
    user = (
        f"【skill name】{one['name']}\n【rights】{rights}\n【language】{language}\n"
        "【闸门错误】\n" + (error_text or "")[-5000:] + "\n\n"
        "【上一个 one_spec】\n" + json.dumps(previous_spec, ensure_ascii=False) + "\n\n"
        f"请输出修复后的完整 one_spec JSON（method_id 前缀使用 M-{prefix}-；不要输出解释）。"
    )
    trace = {"calls": 0, "usage": {}, "responses": []}
    spec = _json_call(base_url, model, api_key, [{"role": "system", "content": system}, {"role": "user", "content": user}], timeout, max_tokens, max_retries, trace)
    if not isinstance(spec, dict):
        raise LLMError("repair did not return a JSON object")
    return spec, {"calls": trace["calls"], "usage": trace["usage"]}
