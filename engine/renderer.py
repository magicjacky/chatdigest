#!/usr/bin/env python3
"""Offline single-file interactive HTML workbench & Obsidian Markdown exporter (v1.2)."""

from __future__ import annotations

import hashlib
import html
import json
import re
from pathlib import Path
from typing import Any, Dict, List


def _slugify(name: str) -> str:
    cleaned = re.sub(r"[\\/:*?\"<>|\s]+", "_", (name or "chat_digest").strip())
    return cleaned[:48] or "chat_digest"


def _norm_url(u: str) -> str:
    return (u or "").strip().rstrip("/")


def _is_safe_http_url(u: str) -> bool:
    return (u or "").strip().lower().startswith(("http://", "https://"))


def _merge_resources(digest_resources: List[Dict[str, Any]], raw_urls: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Keep curated descriptions from digest.json and auto-fill any missed ground-truth URLs."""
    by_norm_url: Dict[str, Dict[str, Any]] = {}
    raw_by_norm = {_norm_url(u["url"]): u for u in raw_urls}
    merged: List[Dict[str, Any]] = []

    for r in digest_resources:
        u = (r.get("url") or "").strip()
        if u and not _is_safe_http_url(u):
            continue
        nu = _norm_url(u)
        raw = raw_by_norm.get(nu, {})
        item = {
            "category": r.get("category") or raw.get("category") or "网页链接",
            "title": r.get("title") or raw.get("title_hint") or u,
            "url": raw.get("url") or u,
            "note": r.get("note") or "",
            "sender": r.get("sender") or raw.get("first_sender") or "",
            "evidence_ids": r.get("evidence_ids") or raw.get("msg_ids") or [],
            "curated": True,
        }
        if nu:
            by_norm_url[nu] = item
        merged.append(item)

    for u_item in raw_urls:
        u = u_item["url"]
        nu = _norm_url(u)
        if nu not in by_norm_url and _is_safe_http_url(u):
            merged.append(
                {
                    "category": u_item.get("category") or "网页链接",
                    "title": u_item.get("title_hint") or u,
                    "url": u,
                    "note": "脚本自动补全（原文出现）",
                    "sender": u_item.get("first_sender") or "",
                    "evidence_ids": u_item.get("msg_ids") or [u_item.get("first_msg_id", "")],
                    "curated": False,
                }
            )
    return merged


def render_markdown_digest(payload: Dict[str, Any]) -> str:
    """Export an Obsidian-ready Markdown summary with exact msg_id citations."""
    d = payload["digest"]
    s = payload["summary"]
    st = s["stats"]
    vr = payload["verify"]
    mode = d.get("mode", "camp")
    mode_label = {"camp": "训练营 / 社群干货沉淀", "client": "客户 / 项目需求与承诺核查", "parent": "家长群作业与通知台账"}.get(mode, mode)

    lines: List[str] = [
        "---",
        f'title: "{d.get("title", s.get("group_name", "群聊总结"))}"',
        "source: WeChat",
        f'mode: "{mode}"',
        f'time_range: "{st.get("start_time", "")} — {st.get("end_time", "")}"',
        f"message_count: {st.get('total_messages', 0)}",
        f"noise_ratio_pct: {st.get('noise_ratio_pct', 0)}",
        f"speaker_count: {st.get('speaker_count', 0)}",
        f"verified_citations: {vr.get('checked_citations', 0)}",
        "---",
        "",
        f"# {d.get('title', s.get('group_name', '群聊总结'))}",
        "",
        f"> 模式：{mode_label} ｜ 有效消息：**{st.get('total_messages', 0)}** 条（其中刷屏噪音 **{st.get('noise_messages', 0)}** 条，阅读量直降 **{st.get('noise_ratio_pct', 0)}%**）｜ 发言人：**{st.get('speaker_count', 0)}** 位 ｜ 跨度：**{st.get('days_span', 0)}** 天（{st.get('start_time', '')} — {st.get('end_time', '')}）",
        f"> 核验门禁：已校验 **{vr.get('checked_citations', 0)}** 处原话编号，0 处串人，0 条伪造链接。",
        "",
    ]

    if d.get("executive_summary"):
        lines.extend(["## 一句话总览", "", d["executive_summary"], ""])

    if d.get("topic_overview"):
        lines.extend(["## 全群内容脉络总览（大致聊了什么）", ""])
        for tov in d["topic_overview"]:
            eids_s = " ".join(f"`{x}`" for x in (tov.get("evidence_ids") or []))
            span_s = f"｜{tov['msg_span']}" if tov.get("msg_span") else ""
            lines.append(
                f"- **{tov.get('title', '')}**（占比 **{tov.get('share_pct', 0)}%**{span_s}）：{tov.get('summary', '')} {eids_s}"
            )
        lines.append("")

    if d.get("chat_threads"):
        msgs_by_id = {m["id"]: m for m in payload.get("messages", [])}
        msg_list = payload.get("messages", [])
        idx_by_id = {m["id"]: i for i, m in enumerate(msg_list)}
        lines.extend(["## 群聊关键对话原话现场（具体聊了什么）", ""])
        for th in d["chat_threads"]:
            lines.append(f"### {th.get('topic', '对话切片')}（`{th.get('range_start', '')}` — `{th.get('range_end', '')}`）")
            if th.get("context_note"):
                lines.append(f"> {th['context_note']}")
            lines.append("")
            s_i = idx_by_id.get(th.get("range_start", ""))
            e_i = idx_by_id.get(th.get("range_end", ""))
            if s_i is not None and e_i is not None and s_i <= e_i:
                sub = msg_list[s_i : e_i + 1]
                k = 0
                while k < len(sub):
                    m = sub[k]
                    if m.get("n"):
                        j = k + 1
                        while j < len(sub) and sub[j].get("n"):
                            j += 1
                        lines.append(f"- *(已自动折叠中间 {j - k} 条刷屏消息 `{m['id']}..{sub[j-1]['id']}`)*")
                        k = j
                    else:
                        star = " ★" if m["id"] in (th.get("evidence_ids") or []) else ""
                        c_flat = str(m.get("c") or "").replace("\n", " ")
                        lines.append(f"- `{m['id']}` **{m['s']}**（{m['t']}）{star}：「{c_flat}」")
                        k += 1
            lines.append("")

    if d.get("key_numbers"):
        lines.append("## 关键数字速览")
        lines.append("")
        for kn in d["key_numbers"]:
            eids_s = " ".join(f"`{x}`" for x in (kn.get("evidence_ids") or []))
            note_s = f"（{kn['note']}）" if kn.get("note") else ""
            lines.append(f"- **{kn.get('value', '')}** — {kn.get('label', '')}{note_s} {eids_s}")
        lines.append("")

    last_msg = s.get("checkpoint", {}).get("last_message") or {}
    if last_msg:
        lines.extend(
            [
                "## 下次续读锚点",
                "",
                f"- 最后一条：`{last_msg.get('msg_id', '')}` · **{last_msg.get('sender', '')}** · {last_msg.get('timestamp', '')}",
                f"- 原文：`{last_msg.get('content', '')}`",
                "",
            ]
        )

    def fmt_eids(eids: List[str]) -> str:
        return " ".join(f"`{x}`" for x in (eids or []))

    if d.get("highlights"):
        lines.append("## 核心结论")
        lines.append("")
        for i, h in enumerate(d["highlights"], 1):
            spk = f"（{h['speaker']}）" if h.get("speaker") else ""
            lines.append(f"{i}. **{h.get('title', '')}**{spk}：{h.get('detail', '')} {fmt_eids(h.get('evidence_ids', []))}")
        lines.append("")

    if d.get("timeline"):
        lines.extend(["## 核心事件时间线", ""])
        for tl in d["timeline"]:
            lines.append(f"- **{tl.get('time', '')}**｜**{tl.get('title', '')}**：{tl.get('detail', '')} {fmt_eids(tl.get('evidence_ids', []))}")
        lines.append("")

    if mode == "camp":
        if d.get("key_people"):
            lines.extend(["## 重点人物 · 核心分享与实战提纯", ""])
            for kp in d["key_people"]:
                lines.append(f"### {kp.get('speaker', '')}（{kp.get('role', '')}）{fmt_eids(kp.get('evidence_ids', []))}")
                for pt in kp.get("points") or []:
                    lines.append(f"- {pt}")
                lines.append("")
        if d.get("topic_map"):
            lines.extend(["## 重点玩法与项目风口地图", ""])
            for i, tm in enumerate(d["topic_map"], 1):
                pill = f"｜{tm['metric_pill']}" if tm.get("metric_pill") else ""
                lines.append(f"{i}. **{tm.get('title', '')}**（{tm.get('subtitle', '')}{pill}）：{tm.get('summary', '')} {fmt_eids(tm.get('evidence_ids', []))}")
            lines.append("")
        if d.get("qa_items"):
            lines.extend(["## 高频答疑精华", ""])
            for qa in d["qa_items"]:
                tag = f"[{qa['category']}] " if qa.get("category") else ""
                lines.append(f"- **Q：{tag}{qa.get('question', '')}**")
                lines.append(f"  - A（{qa.get('responder', '群友')}）：{qa.get('answer', '')} {fmt_eids(qa.get('evidence_ids', []))}")
            lines.append("")
        if d.get("playbooks"):
            lines.extend(["## 可直接照做的经验与方法", ""])
            for pb in d["playbooks"]:
                lines.append(f"### {pb.get('title', '')}（{pb.get('speaker', '')}）")
                lines.append("")
                lines.append(f"{pb.get('steps', '')} {fmt_eids(pb.get('evidence_ids', []))}")
                lines.append("")
        if d.get("opportunity_signals"):
            lines.extend(["## 值得跟进的需求与机会信号", ""])
            for sig in d["opportunity_signals"]:
                lines.append(f"- **[{sig.get('category', '信号')}]** {sig.get('signal', '')} → **{sig.get('action', '')}** {fmt_eids(sig.get('evidence_ids', []))}")
            lines.append("")
        if d.get("open_questions"):
            lines.extend(["## 未解决提问 / 待跟进", ""])
            for oq in d["open_questions"]:
                lines.append(f"- {oq.get('question', '')}（提问：{oq.get('asker', '')}，状态：{oq.get('status', '待回复')}）{fmt_eids(oq.get('evidence_ids', []))}")
            lines.append("")

    elif mode == "client":
        if d.get("scope_audit"):
            lines.extend(
                [
                    "## 需求边界核对（合同内 vs 口头超纲）",
                    "",
                    "| 判定 | 需求事项 | 合同条款 / 依据 | 原话佐证 |",
                    "|---|---|---|---|",
                ]
            )
            for sc in d["scope_audit"]:
                q = sc.get("verbatim_quote", "").replace("|", "\\|")
                hr = f" ⚠️ 隐性风控：{sc['hidden_risk']}" if sc.get("hidden_risk") else ""
                lines.append(
                    f"| **{sc.get('verdict', '')}** | {sc.get('item', '')}{hr} | {sc.get('basis', '')} | {q} {fmt_eids(sc.get('evidence_ids', []))} |"
                )
            lines.append("")
        if d.get("commitments"):
            lines.extend(["## 承诺与回应追踪", ""])
            for cm in d["commitments"]:
                lines.append(
                    f"- **[{cm.get('status', '')}]** {cm.get('owner', '')}：{cm.get('content', '')}"
                    f"（截止：{cm.get('deadline', '未明确')}）{fmt_eids(cm.get('evidence_ids', []))}"
                )
            lines.append("")
        if d.get("risk_breakpoints"):
            lines.extend(["## 风险与态度降温断点", ""])
            for bp in d["risk_breakpoints"]:
                lines.append(
                    f"- **{bp.get('stage', '')}**（{bp.get('speaker', '')}）：「{bp.get('verbatim_quote', '')}」→ 建议：{bp.get('suggested_reply', '')} {fmt_eids(bp.get('evidence_ids', []))}"
                )
            lines.append("")
        if d.get("role_matrix"):
            lines.extend(["## 参与人员分工表", "", "| 成员 | 角色 | 负责事项 | 原话编号 |", "|---|---|---|---|"])
            for rm in d["role_matrix"]:
                lines.append(
                    f"| {rm.get('owner', '')} | {rm.get('role', '')} | {rm.get('responsibilities', '')} | {fmt_eids(rm.get('evidence_ids', []))} |"
                )
            lines.append("")

    elif mode == "parent":
        if d.get("homework_items"):
            lines.extend(["## 作业清单（按学科与截止时间）", ""])
            for hw in d["homework_items"]:
                lines.append(
                    f"- [ ] **[{hw.get('subject', '综合')}]** {hw.get('task', '')}"
                    f"（截止：{hw.get('due', '今日')}｜发布：{hw.get('speaker', '')}）{fmt_eids(hw.get('evidence_ids', []))}"
                )
            lines.append("")
        if d.get("notices"):
            lines.extend(["## 班级通知 / 需备物品 / 接龙提醒", ""])
            for nt in d["notices"]:
                lines.append(
                    f"- **[{nt.get('category', '通知')}]** {nt.get('title', '')}：{nt.get('detail', '')}"
                    f"（截止：{nt.get('deadline', '见详情')}）{fmt_eids(nt.get('evidence_ids', []))}"
                )
            lines.append("")

    if d.get("action_items"):
        lines.extend(["## 下一步行动清单", ""])
        for act in d["action_items"]:
            lines.append(f"- [ ] **{act.get('owner', '我')}**：{act.get('task', '')}（{act.get('priority', '常规')}）{fmt_eids(act.get('evidence_ids', []))}")
        lines.append("")

    resources = payload["resources"]
    if resources:
        lines.extend(["## 文档与链接资源总表", "", "| 类别 | 名称 | 链接 | 分享人 | 原话编号 |", "|---|---|---|---|---|"])
        for r in resources:
            link_md = f"[打开]({r['url']})" if r.get("url") else "群内文件"
            lines.append(f"| {r.get('category', '')} | {r.get('title', '').replace('|', ' ')} | {link_md} | {r.get('sender', '')} | {fmt_eids(r.get('evidence_ids', []))} |")
        lines.append("")

    return "\n".join(lines)


def export_workbench(
    digest_path: Path,
    work_dir: Path,
    out_dir: Path,
    template_path: Path,
    portable: bool = True,
) -> Dict[str, Any]:
    """Build single-file offline HTML workbench and Obsidian Markdown summary."""
    summary_path = work_dir / "ingest_summary.json"
    jsonl_path = work_dir / "normalized_messages.jsonl"
    verify_path = work_dir / "verify_report.json"

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    digest = json.loads(digest_path.read_text(encoding="utf-8"))
    verify_report = json.loads(verify_path.read_text(encoding="utf-8")) if verify_path.exists() else {}

    if not verify_report.get("passed"):
        raise RuntimeError(
            "Verification gate has not passed. Run `chatdigest.py verify` and fix all blocking_errors first."
        )

    messages: List[Dict[str, Any]] = []
    with jsonl_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            messages.append(
                {
                    "id": row["msg_id"],
                    "t": row["timestamp"],
                    "s": row["sender"],
                    "c": row["content"],
                    "k": row["kind"],
                    "mt": row["msg_type"],
                    "q": bool(row.get("is_question")),
                    "n": bool(row.get("is_noise")),
                    "u": row.get("urls") or [],
                    "a": row.get("attachments") or [],
                    "d": row.get("card_depth", 0),
                }
            )

    merged_resources = _merge_resources(digest.get("resources") or [], summary.get("urls") or [])
    report_seed = f"{digest.get('mode','')}|{digest.get('title','')}|{summary.get('group_name','')}|{summary['stats'].get('end_time','')}|{len(messages)}"
    report_id = hashlib.sha256(report_seed.encode("utf-8")).hexdigest()[:12]

    payload = {
        "report_id": report_id,
        "digest": digest,
        "summary": summary,
        "verify": verify_report,
        "resources": merged_resources,
        "messages": messages,
    }

    md_text = render_markdown_digest(payload)
    payload["markdown_export"] = md_text

    out_dir.mkdir(parents=True, exist_ok=True)
    slug = _slugify(digest.get("title") or summary.get("group_name") or "wechat_digest")
    html_name = f"{slug}_审阅台.html" if portable else f"{slug}_workbench.html"
    md_name = f"{slug}_总结.md"
    archive_out = out_dir / f"{slug}_原文归档.md"

    tpl = template_path.read_text(encoding="utf-8")
    three_js_path = template_path.parent / "three.min.js"
    three_js_code = three_js_path.read_text(encoding="utf-8") if three_js_path.exists() else ""
    # Safely embed JSON inside <script> (escape </script>, HTML comments, and JS line separators)
    json_blob = (
        json.dumps(payload, ensure_ascii=False)
        .replace("</", "<\\/")
        .replace("<!--", "<\\!--")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
    safe_title = html.escape(str(digest.get("title") or "微信群聊审阅台"), quote=True)
    html_text = (
        tpl.replace("__THREE_MIN_JS__", lambda: three_js_code)
        if False
        else tpl.replace("__CHATDIGEST_PAYLOAD__", json_blob)
        .replace("__PAGE_TITLE__", safe_title)
        .replace("/*__THREE_MIN_JS__*/", three_js_code)
    )

    html_path = out_dir / html_name
    md_path = out_dir / md_name
    html_path.write_text(html_text, encoding="utf-8")
    md_path.write_text(md_text, encoding="utf-8")

    raw_archive = work_dir / "archive.md"
    if raw_archive.exists():
        archive_out.write_text(raw_archive.read_text(encoding="utf-8"), encoding="utf-8")

    return {
        "report_id": report_id,
        "html_path": str(html_path),
        "html_bytes": html_path.stat().st_size,
        "markdown_path": str(md_path),
        "archive_path": str(archive_out) if archive_out.exists() else "",
        "messages_embedded": len(messages),
        "resources_total": len(merged_resources),
    }
