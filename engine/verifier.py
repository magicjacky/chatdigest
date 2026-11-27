#!/usr/bin/env python3
"""Deterministic anti-hallucination verifier for ChatDigest v1.2 (pure stdlib).

Programmatically verifies every citation (`evidence_ids`), speaker attribution,
full-span verbatim quote fidelity (head + tail + numeric lock), key-number grounding,
URL ground truth (with safe scheme enforcement), and deterministic stats against
`normalized_messages.jsonl` and `ingest_summary.json` before HTML/Markdown export is allowed.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple


VALID_MODES = {"camp", "client", "parent"}
NUM_TOKEN_RE = re.compile(r"\d+(?:\.\d+)?")
CN_NUM_MAP = {
    "0": "零", "1": "一", "2": "二", "3": "三", "4": "四",
    "5": "五", "6": "六", "7": "七", "8": "八", "9": "九", "10": "十",
}


def _norm_text(s: str) -> str:
    return re.sub(r"[\s`\"'“”‘’「」『』。，、,.:：!！?？;；\-—（）()【】\[\]~～…]+", "", (s or "").lower())


def _norm_url(u: str) -> str:
    return (u or "").strip().rstrip("/")


def _verify_quote_fidelity(quote: str, combined_norm: str) -> Tuple[bool, str]:
    """Prevent both fabricated quotes AND 'copied head + fabricated tail' tampering."""
    qn = _norm_text(quote)
    if not qn or len(qn) < 4:
        return True, ""
    if qn in combined_norm:
        return True, ""

    # Short quote must match verbatim
    if len(qn) <= 14:
        return False, "短引文未在原话中找到一致片段"

    # For longer quotes (possibly with slight ellipsis), check head, tail, and chunk coverage
    head_probe = qn[:10]
    tail_probe = qn[-10:]
    head_ok = head_probe in combined_norm
    tail_ok = tail_probe in combined_norm

    step = 6
    chunks = [qn[i : i + 8] for i in range(0, max(1, len(qn) - 7), step)]
    hit_ratio = sum(1 for c in chunks if c in combined_norm) / len(chunks) if chunks else 0.0

    # Also verify all numbers inside the quote actually exist in source text
    q_nums = set(NUM_TOKEN_RE.findall(quote))
    missing_nums = [num for num in q_nums if num not in combined_norm]

    if missing_nums:
        return False, f"引文中的数字 {missing_nums} 未在原话中出现"
    if head_ok and tail_ok and hit_ratio >= 0.75:
        return True, ""
    return False, f"逐字原话与原文偏差过大（头匹配={head_ok}, 尾匹配={tail_ok}, 命中率={hit_ratio:.0%}）"


def load_messages_by_id(jsonl_path: Path) -> Dict[str, Dict[str, Any]]:
    mapping: Dict[str, Dict[str, Any]] = {}
    with jsonl_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            mapping[row["msg_id"]] = row
    return mapping


def _check_evidence_item(
    item: Any,
    path_label: str,
    msgs: Dict[str, Dict[str, Any]],
    blocking: List[str],
    warnings: List[str],
    speaker_fields: Tuple[str, ...] = ("speaker", "owner", "responder", "asker"),
    quote_fields: Tuple[str, ...] = ("verbatim_quote", "client_quote", "quote"),
) -> int:
    """Validate one claim object; returns count of verified evidence citations."""
    if not isinstance(item, dict):
        blocking.append(f"{path_label}: 必须是 JSON 对象，当前类型为 {type(item).__name__}")
        return 0

    eids = item.get("evidence_ids")
    if not isinstance(eids, list) or not eids:
        blocking.append(f"{path_label}: 缺少原话证据编号 evidence_ids（至少 1 条 msg_id）")
        return 0

    cited_rows: List[Dict[str, Any]] = []
    for eid in eids:
        if not isinstance(eid, str):
            blocking.append(f"{path_label}: evidence_ids 包含非字符串元素 '{eid}'")
            continue
        if eid not in msgs:
            hint = ""
            stripped = eid.lstrip("#").upper()
            if stripped in msgs:
                hint = f"（提示：请去掉 '#' 或统一大写，改写为 '{stripped}'）"
            blocking.append(f"{path_label}: 引用了不存在的消息编号 '{eid}'{hint}")
        else:
            cited_rows.append(msgs[eid])

    if not cited_rows:
        return 0

    # Check speaker attribution fidelity
    cited_senders = {r["sender"] for r in cited_rows}
    cited_blobs = " ".join(f"{r['sender']} {r['content']}" for r in cited_rows)
    for sf in speaker_fields:
        claimed = str(item.get(sf) or "").strip()
        if not claimed or claimed in (
            "群友汇总", "多人", "多位群友", "未知", "待确认", "系统", "全班", "老师/家委",
            "我", "我方", "自己", "全体", "全体学员", "全体成员", "所有人", "大家", "家长", "家长与孩子", "学生",
        ):
            continue
        tokens = [t.strip() for t in re.split(r"[、,，/&\s]+", claimed) if t.strip()]
        matched_any = any(
            (t in cited_senders)
            or any(t in s or s in t for s in cited_senders)
            or (t in cited_blobs)
            for t in tokens
        )
        if not matched_any:
            blocking.append(
                f"{path_label}: 疑似张冠李戴——字段 {sf}='{claimed}'，"
                f"但所引消息 {eids} 的实际发送人为 {sorted(cited_senders)}"
            )

    # Full-span direct quote fidelity check
    combined_norm = _norm_text(" ".join(r["content"] for r in cited_rows))
    for qf in quote_fields:
        q = str(item.get(qf) or "").strip()
        if not q or len(q) < 4:
            continue
        ok, reason = _verify_quote_fidelity(q, combined_norm)
        if not ok:
            blocking.append(f"{path_label}: {qf}='{q[:42]}' 核验未通过——{reason}（所引 {eids}）")

    return len(cited_rows)


def _check_key_number_grounding(
    kn: Dict[str, Any],
    idx: int,
    msgs: Dict[str, Dict[str, Any]],
    summary: Dict[str, Any],
    warnings: List[str],
) -> None:
    """Warn if a numeric key_number value doesn't visibly appear in cited messages or ingest stats."""
    val = str(kn.get("value") or "")
    nums = NUM_TOKEN_RE.findall(val)
    if not nums:
        return
    eids = [e for e in (kn.get("evidence_ids") or []) if isinstance(e, str) and e in msgs]
    if not eids:
        return
    blob = " ".join(
        f"{msgs[e]['timestamp']} {msgs[e]['content']}" for e in eids
    ) + " " + json.dumps(summary.get("stats", {}), ensure_ascii=False)
    blob_compact = blob.replace(",", "").replace("，", "")
    # Match either raw digits, zero-padded date digits, or common Chinese numeral forms
    for num in nums:
        base_int = num.split(".")[0]
        alt_forms = {num, base_int, base_int.lstrip("0") or "0"}
        if base_int in CN_NUM_MAP:
            alt_forms.add(CN_NUM_MAP[base_int])
        # Support e.g. `3万` <-> `30000`
        if base_int.isdigit():
            iv = int(base_int)
            if iv >= 10000 and iv % 10000 == 0:
                alt_forms.add(f"{iv // 10000}万")
            elif iv < 100 and "万" in val:
                alt_forms.add(str(iv * 10000))
        if not any(f in blob_compact for f in alt_forms):
            warnings.append(
                f"key_numbers[{idx}]: 展示数字 '{val}' 中的 '{num}' 未在所引原话 {eids} 中直接出现（如属跨日差值/汇总计算可忽略，否则请复核）"
            )


def verify_digest(digest_path: Path, work_dir: Path) -> Dict[str, Any]:
    """Run full anti-hallucination verification on digest.json against ground-truth ingest data."""
    blocking: List[str] = []
    warnings: List[str] = []

    summary_path = work_dir / "ingest_summary.json"
    jsonl_path = work_dir / "normalized_messages.jsonl"
    if not summary_path.exists() or not jsonl_path.exists():
        raise FileNotFoundError(f"Missing ingest outputs in {work_dir}. Run `ingest` first.")

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    msgs = load_messages_by_id(jsonl_path)

    try:
        digest = json.loads(digest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        report = {
            "passed": False,
            "mode": "",
            "checked_citations": 0,
            "verified_urls": 0,
            "raw_url_total": len(summary.get("urls", [])),
            "ground_truth_messages": summary["stats"]["total_messages"],
            "blocking_errors": [f"digest.json 不是合法 JSON：{exc}"],
            "warnings": [],
        }
        (work_dir / "verify_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report

    if not isinstance(digest, dict):
        blocking.append("digest.json 顶层必须是 JSON 对象")
        digest = {}

    mode = digest.get("mode", "")
    if mode not in VALID_MODES:
        blocking.append(f"mode 必须是 {sorted(VALID_MODES)} 之一，当前为 '{mode}'")

    if not str(digest.get("title") or "").strip():
        blocking.append("缺少报告标题 title")

    checked_citations = 0
    highlights = digest.get("highlights") or []
    if not isinstance(highlights, list) or not highlights:
        warnings.append("highlights 为空，建议至少提炼 3 条核心结论")
    else:
        for idx, h in enumerate(highlights, 1):
            checked_citations += _check_evidence_item(h, f"highlights[{idx}]", msgs, blocking, warnings)

    if mode == "camp":
        for idx, kp in enumerate(digest.get("key_people") or [], 1):
            checked_citations += _check_evidence_item(kp, f"key_people[{idx}]", msgs, blocking, warnings)
        for idx, tm in enumerate(digest.get("topic_map") or [], 1):
            checked_citations += _check_evidence_item(tm, f"topic_map[{idx}]", msgs, blocking, warnings)
        for idx, sig in enumerate(digest.get("opportunity_signals") or [], 1):
            checked_citations += _check_evidence_item(sig, f"opportunity_signals[{idx}]", msgs, blocking, warnings)
        for idx, qa in enumerate(digest.get("qa_items") or [], 1):
            checked_citations += _check_evidence_item(qa, f"qa_items[{idx}]", msgs, blocking, warnings)
        for idx, m_item in enumerate(digest.get("playbooks") or [], 1):
            checked_citations += _check_evidence_item(m_item, f"playbooks[{idx}]", msgs, blocking, warnings)
        for idx, op in enumerate(digest.get("open_questions") or [], 1):
            checked_citations += _check_evidence_item(op, f"open_questions[{idx}]", msgs, blocking, warnings)

    elif mode == "client":
        for idx, sc in enumerate(digest.get("scope_audit") or [], 1):
            if isinstance(sc, dict):
                verdict = sc.get("verdict")
                if verdict not in ("合同内应做", "口头新增超纲", "存在歧义待确认"):
                    blocking.append(f"scope_audit[{idx}]: verdict 必须为 合同内应做/口头新增超纲/存在歧义待确认")
            checked_citations += _check_evidence_item(sc, f"scope_audit[{idx}]", msgs, blocking, warnings)
        for idx, cm in enumerate(digest.get("commitments") or [], 1):
            checked_citations += _check_evidence_item(cm, f"commitments[{idx}]", msgs, blocking, warnings)
        for idx, bp in enumerate(digest.get("risk_breakpoints") or [], 1):
            checked_citations += _check_evidence_item(bp, f"risk_breakpoints[{idx}]", msgs, blocking, warnings)
        for idx, role in enumerate(digest.get("role_matrix") or [], 1):
            checked_citations += _check_evidence_item(role, f"role_matrix[{idx}]", msgs, blocking, warnings)

    elif mode == "parent":
        for idx, hw in enumerate(digest.get("homework_items") or [], 1):
            checked_citations += _check_evidence_item(hw, f"homework_items[{idx}]", msgs, blocking, warnings)
        for idx, nt in enumerate(digest.get("notices") or [], 1):
            checked_citations += _check_evidence_item(nt, f"notices[{idx}]", msgs, blocking, warnings)

    for idx, act in enumerate(digest.get("action_items") or [], 1):
        checked_citations += _check_evidence_item(act, f"action_items[{idx}]", msgs, blocking, warnings)
    for idx, kn in enumerate(digest.get("key_numbers") or [], 1):
        checked_citations += _check_evidence_item(kn, f"key_numbers[{idx}]", msgs, blocking, warnings)
        if isinstance(kn, dict):
            _check_key_number_grounding(kn, idx, msgs, summary, warnings)
    for idx, tl in enumerate(digest.get("timeline") or [], 1):
        checked_citations += _check_evidence_item(tl, f"timeline[{idx}]", msgs, blocking, warnings)
    for idx, tov in enumerate(digest.get("topic_overview") or [], 1):
        checked_citations += _check_evidence_item(tov, f"topic_overview[{idx}]", msgs, blocking, warnings)
    for idx, th in enumerate(digest.get("chat_threads") or [], 1):
        checked_citations += _check_evidence_item(th, f"chat_threads[{idx}]", msgs, blocking, warnings)
        if isinstance(th, dict):
            rs = str(th.get("range_start") or "").strip()
            re_id = str(th.get("range_end") or "").strip()
            if rs not in msgs or re_id not in msgs:
                blocking.append(f"chat_threads[{idx}]: 对话切片起止编号 '{rs}'..'{re_id}' 必须真实存在于原消息中")
            elif rs > re_id:
                blocking.append(f"chat_threads[{idx}]: range_start '{rs}' 不能晚于 range_end '{re_id}'")

    # URL ground-truth verification (zero fabricated links + safe scheme enforcement)
    raw_urls_norm: Set[str] = {_norm_url(u["url"]) for u in summary.get("urls", [])}
    digest_urls = digest.get("resources") or []
    verified_url_count = 0
    matched_norm_urls: Set[str] = set()
    for idx, res in enumerate(digest_urls, 1):
        if not isinstance(res, dict):
            blocking.append(f"resources[{idx}]: 必须是 JSON 对象")
            continue
        u = str(res.get("url") or "").strip()
        if u:
            if not u.lower().startswith(("http://", "https://")):
                blocking.append(f"resources[{idx}]: 非法链接协议 '{u}'，仅允许 http/https")
            elif _norm_url(u) not in raw_urls_norm:
                blocking.append(f"resources[{idx}]: 链接 '{u}' 未出现在原始聊天记录中（疑似编造或改写）")
            else:
                verified_url_count += 1
                matched_norm_urls.add(_norm_url(u))
        if res.get("evidence_ids"):
            checked_citations += _check_evidence_item(res, f"resources[{idx}]", msgs, blocking, warnings)

    missing_urls = raw_urls_norm - matched_norm_urls
    if missing_urls:
        warnings.append(
            f"原始聊天中共提取到 {len(raw_urls_norm)} 条链接，digest.json 仅手写了 {len(raw_urls_norm) - len(missing_urls)} 条；"
            f"export 阶段将自动补全剩余 {len(missing_urls)} 条脚本原抓链接，确保零遗漏。"
        )

    claimed_stats = digest.get("stats") or {}
    real_total = summary["stats"]["total_messages"]
    if isinstance(claimed_stats, dict) and "total_messages" in claimed_stats and claimed_stats["total_messages"] != real_total:
        blocking.append(
            f"stats.total_messages={claimed_stats['total_messages']} 与脚本精确统计 {real_total} 不一致"
        )

    if checked_citations == 0:
        blocking.append("整份报告没有任何通过校验的原话引用 evidence_ids")

    report = {
        "passed": len(blocking) == 0,
        "mode": mode,
        "checked_citations": checked_citations,
        "verified_urls": verified_url_count,
        "raw_url_total": len(raw_urls_norm),
        "ground_truth_messages": real_total,
        "blocking_errors": blocking,
        "warnings": warnings,
    }
    (work_dir / "verify_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
