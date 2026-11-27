#!/usr/bin/env python3
"""Universal WeChat forwarded archive & nested super-card parser (pure stdlib).

Handles:
- Native PC/macOS/mobile WeChat merged-forward ZIP archives (`聊天记录_*.zip`),
  including CP437-mangled UTF-8/GB18030 Chinese entry names.
- Multi-layer nested "Super Cards" (多层合并转发大卡片): recursive sub-ZIPs,
  nested sub-TXT files, inline indented/quoted `[聊天记录]` blocks, and XML `<recorditem>`.
- Multiple ZIPs or folders in one run (e.g., 3 Super Cards = up to 30,000 messages).
- WeChatBridge / Obsidian Markdown exports, plain TXT exports (with or without `·` prefix),
  WeChat quote-reply blocks, system notices, and JSON archives.
- Safe media extraction to `<work_dir>/extracted_media/` with Zip Slip protection for on-demand image inspection.
- Deterministic cross-batch deduplication, incremental checkpoint resume (preserving previous anchor on 0-new runs),
  and noise-folded LLM chunks that cut token usage by 40%-60% while keeping 100% raw messages in the HTML workbench.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from dataclasses import dataclass, asdict, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


MAX_ZIP_DEPTH = 5
MAX_EXPANDED_BYTES = 512 * 1024 * 1024  # 512 MB safety cap across large 30k archives
MAX_TEXT_BYTES = 64 * 1024 * 1024
MAX_SINGLE_MEDIA_BYTES = 25 * 1024 * 1024
MAX_TOTAL_MEDIA_BYTES = 200 * 1024 * 1024

URL_RE = re.compile(r"https?://[^\s<>\"'\]）】》」』]+", re.IGNORECASE)
MENTION_RE = re.compile(r"@([^\s@:：,，。！？!?]{1,24})")
HASHTAG_RE = re.compile(r"#([^\s#]{1,24})")

# Native WeChat 4.x forwarded TXT date line: `2026年10月20日 09:00` or `2026-11-23 14:05:12`
DATE_LINE_RE = re.compile(
    r"^(?P<y>\d{4})[年\-/](?P<m>\d{1,2})[月\-/](?P<d>\d{1,2})日?\s+"
    r"(?P<H>\d{1,2}):(?P<M>\d{2})(?::(?P<S>\d{2}))?$"
)

# Standalone date banner lines in some exports (e.g., `—————  2026-11-24  —————` or `2026年11月24日`)
DATE_BANNER_RE = re.compile(
    r"^[—\-=\s]*\d{4}[年\-/]\d{1,2}[月\-/]\d{1,2}日?[—\-=\s]*$"
)

# Single-line header variants:
# `张三 2026-11-23 14:05:12` or `张三(昵称) 2026/11/23 14:05`
INLINE_HEADER_A_RE = re.compile(
    r"^(?P<sender>.+?)\s+(?P<y>\d{4})[年\-/](?P<m>\d{1,2})[月\-/](?P<d>\d{1,2})日?\s+"
    r"(?P<H>\d{1,2}):(?P<M>\d{2})(?::(?P<S>\d{2}))?$"
)
# `[2026-11-23 14:05] 张三: 内容` or `2026-11-23 14:05:12 张三: 内容`
INLINE_HEADER_B_RE = re.compile(
    r"^\[?(?P<y>\d{4})[年\-/](?P<m>\d{1,2})[月\-/](?P<d>\d{1,2})日?\s+"
    r"(?P<H>\d{1,2}):(?P<M>\d{2})(?::(?P<S>\d{2}))?\]?\s+"
    r"(?P<sender>[^:：\n]{1,40})(?:[:：]\s*(?P<rest>.*))?$"
)
# WeChatBridge / Obsidian Markdown header: `**发送者** · 2026-11-23 14:05`
MD_HEADER_RE = re.compile(
    r"^\*\*(?P<sender>.+?)\*\*\s*[·•]\s*"
    r"(?P<y>\d{4})[年\-/](?P<m>\d{1,2})[月\-/](?P<d>\d{1,2})日?\s+"
    r"(?P<H>\d{1,2}):(?P<M>\d{2})(?::(?P<S>\d{2}))?$"
)

ATTACHMENT_TAG_RE = re.compile(
    r"^\[(图片|文件|视频|语音|链接|视频号|小程序|动画表情|合并转发|聊天记录)\]\s*(.*)$"
)
WRAPPER_ONLY_RE = re.compile(r"^\[?(聊天记录|合并转发)\]?(?:\s+.{0,80})?$")

# WeChat system notices (should not pollute preceding human message body)
SYSTEM_NOTICE_RE = re.compile(
    r'^(".*?"|「.*?」|\S{1,24})?(撤回了一条消息|邀请.+加入了群聊|通过扫描.+加入群聊|'
    r'修改群名为.+|移出了群聊|拍了拍.+|开启了群聊邀请确认|已将.+设为群管理员).*$'
)

# WeChat quote-reply separator line (`- - - - - - - - - - - - - - -`)
QUOTE_SEP_RE = re.compile(r"^(?:-\s*){6,}$")

NOISE_ACK_RE = re.compile(
    r"^(\[?(收到|好的|好滴|好哒|OK|ok|Ok|1|666|\+1|谢谢|感谢|谢谢老师|辛苦了|"
    r"收到[，,！!]?\s*谢谢老师|收到[！!]?|厉害|牛|牛逼|牛皮|赞|太强了|学到了|"
    r"已填|已交|已提交|打卡|早|早安|晚安)\]?[！!。.~～\s]*)+$"
)
NOISE_EMOJI_RE = re.compile(r"^(\[[^\[\]]{1,12}\]\s*)+$")
NOISE_CONGRATS_RE = re.compile(
    r"^(@\S+\s*)?(恭喜|祝贺|衷心祝贺|太棒了|膜拜|大佬|沾沾喜气|接好运).{0,26}$"
)
CHAIN_PREFIX_RE = re.compile(r"^#接龙\s*([^\n]{0,40})")

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
DOC_EXTS = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".csv"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".amr", ".silk", ".ogg"}
VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv"}


@dataclass
class RawMessage:
    sender: str
    timestamp: str  # ISO-like `YYYY-MM-DD HH:MM` or `YYYY-MM-DD HH:MM:SS`
    content: str
    source_file: str
    card_depth: int = 0
    kind: str = "message"  # message | nested_message | wrapper_card | system_notice
    msg_type: str = "text"  # text | image | file | video | link | voice | video_channel | card | mixed | system
    attachments: List[str] = field(default_factory=list)
    urls: List[str] = field(default_factory=list)
    mentions: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    is_question: bool = False
    is_noise: bool = False
    noise_reason: str = ""
    fingerprint: str = ""
    msg_id: str = ""


def fix_zip_filename(info: zipfile.ZipInfo) -> str:
    """Repair Chinese filenames mangled as CP437 when UTF-8 flag bit is unset."""
    name = info.filename
    if info.flag_bits & 0x800:
        return name
    try:
        raw = name.encode("cp437")
    except UnicodeEncodeError:
        return name
    for enc in ("utf-8", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return name


def decode_text_bytes(raw: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "gb18030", "utf-16"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def normalize_ts(y: str, m: str, d: str, H: str, M: str, S: Optional[str] = None) -> str:
    yi, mi, di, Hi, Mi = int(y), int(m), int(d), int(H), int(M)
    if S is not None:
        return f"{yi:04d}-{mi:02d}-{di:02d} {Hi:02d}:{Mi:02d}:{int(S):02d}"
    return f"{yi:04d}-{mi:02d}-{di:02d} {Hi:02d}:{Mi:02d}"


def clean_url(url: str) -> str:
    """Trim trailing punctuation while preserving balanced parentheses inside valid URLs."""
    u = url.rstrip(".,;:!?，。；：！？）】》」』'\"")
    while u.endswith(")") and u.count(")") > u.count("("):
        u = u[:-1]
    return u.rstrip(".,;:!?，。；：！？")


def classify_url(url: str) -> str:
    low = url.lower()
    if any(k in low for k in ("feishu.cn", "larkoffice.com", "larksuite.com")):
        if "minutes" in low or "miaoyi" in low:
            return "飞书妙记/回放"
        if "form" in low or "base" in low or "share/base" in low:
            return "飞书表单/多维表"
        return "飞书文档"
    if any(k in low for k in ("docs.qq.com", "doc.weixin.qq.com")):
        return "腾讯/企微文档"
    if "mp.weixin.qq.com" in low:
        return "公众号文章"
    if "weixin.qq.com/sph" in low:
        return "微信视频号"
    if "github.com" in low or "gitee.com" in low:
        return "开源仓库"
    if any(k in low for k in ("pan.baidu.com", "alipan.com", "aliyundrive.com", "quark.cn", "lanzou")):
        return "网盘资源"
    if any(k in low for k in ("bilibili.com", "youtube.com", "youtu.be", "douyin.com", "xiaoeknow.com")):
        return "视频/课程"
    return "网页链接"


def _extract_reply_tail(text: str) -> str:
    """If text is a WeChat quote-reply (`「A: ...」\\n- - - - -\\nreply`), return the reply body."""
    lines = text.splitlines()
    for idx, ln in enumerate(lines):
        if QUOTE_SEP_RE.match(ln.strip()) and idx + 1 < len(lines):
            return "\n".join(lines[idx + 1 :]).strip()
    return text


def enrich_message(msg: RawMessage) -> RawMessage:
    text = msg.content.strip()
    msg.content = text
    urls = [clean_url(u) for u in URL_RE.findall(text)]
    msg.urls = list(dict.fromkeys(u for u in urls if u.lower().startswith(("http://", "https://"))))
    msg.mentions = list(dict.fromkeys(MENTION_RE.findall(text)))
    msg.tags = list(dict.fromkeys(HASHTAG_RE.findall(text)))

    att_types = set()
    atts: List[str] = list(msg.attachments)
    inline_att_re = re.compile(r"\[(图片|文件|视频|语音|链接|视频号|小程序|动画表情|合并转发|聊天记录)\](?:\s*([^\n\[\]]+))?")
    for line in text.splitlines():
        for m in inline_att_re.finditer(line):
            tag, rest = m.group(1), (m.group(2) or "").strip()
            att_types.add(tag)
            if rest and tag in ("图片", "文件", "视频", "语音"):
                atts.append(rest)
    msg.attachments = list(dict.fromkeys(atts))

    if msg.kind == "system_notice":
        msg.msg_type = "system"
        msg.is_question = False
        msg.is_noise = True
        msg.noise_reason = "群系统提示/撤回"
    elif len(text.splitlines()) == 1 and WRAPPER_ONLY_RE.match(text):
        msg.kind = "wrapper_card"
        msg.msg_type = "card"
        msg.is_question = False
        msg.is_noise = False
        msg.noise_reason = ""
    else:
        if msg.card_depth > 0 and msg.kind == "message":
            msg.kind = "nested_message"
        if att_types == {"图片"}:
            msg.msg_type = "image"
        elif att_types == {"文件"}:
            msg.msg_type = "file"
        elif att_types == {"视频"}:
            msg.msg_type = "video"
        elif att_types == {"语音"}:
            msg.msg_type = "voice"
        elif "视频号" in att_types:
            msg.msg_type = "video_channel"
        elif msg.urls or "链接" in att_types:
            msg.msg_type = "link"
        elif att_types:
            msg.msg_type = "mixed"
        else:
            msg.msg_type = "text"

        # Question detection (inspect reply tail first for quote-replies so quoted questions aren't double-counted if reply is an answer)
        effective_text = _extract_reply_tail(text)
        q_markers = ("?", "？", "请问", "怎么", "如何", "为啥", "为什么", "求助", "#提问", "#举手", "有谁知道", "能不能")
        msg.is_question = any(k in effective_text for k in q_markers)

        # Low-signal chatter detection with concrete category (preserved in raw log, quantified in stats)
        compact = re.sub(r"\s+", "", effective_text)
        if not msg.urls and not msg.attachments:
            if SYSTEM_NOTICE_RE.match(text) and len(text) <= 80:
                msg.is_noise = True
                msg.noise_reason = "群系统提示/撤回"
            elif NOISE_EMOJI_RE.match(effective_text):
                msg.is_noise = True
                msg.noise_reason = "纯表情/动图刷屏"
            elif NOISE_ACK_RE.match(effective_text) or (len(compact) <= 2 and effective_text == text):
                msg.is_noise = True
                msg.noise_reason = "重复「收到/+1/666」"
            elif NOISE_CONGRATS_RE.match(effective_text):
                msg.is_noise = True
                msg.noise_reason = "重复祝贺/点赞寒暄"
            else:
                msg.is_noise = False
                msg.noise_reason = ""
        else:
            msg.is_noise = False
            msg.noise_reason = ""

    fp_src = f"{msg.timestamp[:19]}|{msg.sender.strip()}|{re.sub(r'\\s+', ' ', text)}"
    msg.fingerprint = hashlib.sha256(fp_src.encode("utf-8")).hexdigest()[:20]
    return msg


def _detect_two_line_sender(line: str, next_line: str) -> Tuple[Optional[str], int, Optional[re.Match[str]]]:
    """Detect native WeChat 2-line header (`·Sender` or plain `Sender` followed by date line)."""
    dm = DATE_LINE_RE.match(next_line.strip())
    if not dm:
        return None, 0, None

    raw = line.rstrip("\r\n")
    stripped = raw.lstrip(" \t")
    if not stripped:
        return None, 0, None
    indent = len(raw) - len(stripped)
    extra_depth = indent // 2 if indent >= 2 else 0

    if stripped.startswith(("·", "•", "‧")):
        name = stripped[1:].strip()
        if name and len(name) <= 80:
            return name, extra_depth, dm

    # Fallback: plain 2-line sender (no `·` prefix, e.g., some macOS/mobile exports)
    if (
        len(stripped) <= 45
        and not stripped.startswith(("http", "[", "「", "#", ">", "-", "="))
        and not DATE_LINE_RE.match(stripped)
        and not SYSTEM_NOTICE_RE.match(stripped)
        and "：" not in stripped
    ):
        return stripped, extra_depth, dm

    return None, 0, None


def parse_wechat_text(text: str, source_file: str, base_depth: int = 0) -> List[RawMessage]:
    """Parse native WeChat `聊天记录.txt`, inline-nested cards, standard TXT, and Markdown."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    messages: List[RawMessage] = []

    i = 0
    n = len(lines)
    current: Optional[RawMessage] = None
    body_lines: List[str] = []
    last_ts: str = ""

    def flush() -> None:
        nonlocal current, body_lines
        if current is not None:
            while body_lines and not body_lines[0].strip():
                body_lines.pop(0)
            while body_lines and not body_lines[-1].strip():
                body_lines.pop()
            current.content = "\n".join(body_lines)
            if current.content or current.attachments:
                messages.append(enrich_message(current))
        current = None
        body_lines = []

    while i < n:
        line = lines[i]
        stripped = line.strip()

        # Skip decorative card separators or standalone date banners when between messages
        if (stripped in ("---", "----", "------", "==========", "——————") or DATE_BANNER_RE.match(stripped)) and current is None:
            i += 1
            continue

        # Standalone date banner inside stream (flushes current message so banner isn't glued into it)
        if DATE_BANNER_RE.match(stripped) and i + 1 < n and not lines[i + 1].strip():
            flush()
            i += 1
            continue

        # Pattern 1: Native WeChat 2-line header (`·Sender` or `Sender` + next line is timestamp)
        if i + 1 < n:
            sender_cand, extra_depth, dm = _detect_two_line_sender(line, lines[i + 1])
            if sender_cand is not None and dm is not None:
                flush()
                ts = normalize_ts(
                    dm.group("y"), dm.group("m"), dm.group("d"),
                    dm.group("H"), dm.group("M"), dm.group("S"),
                )
                last_ts = ts
                depth = base_depth + extra_depth
                current = RawMessage(
                    sender=sender_cand,
                    timestamp=ts,
                    content="",
                    source_file=source_file,
                    card_depth=depth,
                    kind="nested_message" if depth > 0 else "message",
                )
                i += 2
                continue

        # Pattern 2: WeChatBridge / Obsidian Markdown header (`**Sender** · 2026-11-23 14:05`)
        mm = MD_HEADER_RE.match(stripped)
        if mm:
            flush()
            ts = normalize_ts(
                mm.group("y"), mm.group("m"), mm.group("d"),
                mm.group("H"), mm.group("M"), mm.group("S"),
            )
            last_ts = ts
            current = RawMessage(
                sender=mm.group("sender").strip(),
                timestamp=ts,
                content="",
                source_file=source_file,
                card_depth=base_depth,
                kind="nested_message" if base_depth > 0 else "message",
            )
            i += 1
            continue

        # Pattern 3: Single-line header (`Sender 2026-11-23 14:05:12`)
        ma = INLINE_HEADER_A_RE.match(stripped)
        if ma and len(ma.group("sender").strip()) <= 50 and not stripped.startswith(("http", "来源", "原始消息", "时间")):
            flush()
            ts = normalize_ts(
                ma.group("y"), ma.group("m"), ma.group("d"),
                ma.group("H"), ma.group("M"), ma.group("S"),
            )
            last_ts = ts
            indent = len(line) - len(line.lstrip(" \t"))
            depth = base_depth + (indent // 2 if indent >= 2 else 0)
            current = RawMessage(
                sender=ma.group("sender").strip().lstrip("·• "),
                timestamp=ts,
                content="",
                source_file=source_file,
                card_depth=depth,
                kind="nested_message" if depth > 0 else "message",
            )
            i += 1
            continue

        # Pattern 4: Timestamp-first header (`[2026-11-23 14:05] Sender: text`)
        mb = INLINE_HEADER_B_RE.match(stripped)
        if mb:
            flush()
            ts = normalize_ts(
                mb.group("y"), mb.group("m"), mb.group("d"),
                mb.group("H"), mb.group("M"), mb.group("S"),
            )
            last_ts = ts
            current = RawMessage(
                sender=mb.group("sender").strip(),
                timestamp=ts,
                content="",
                source_file=source_file,
                card_depth=base_depth,
                kind="nested_message" if base_depth > 0 else "message",
            )
            rest = (mb.group("rest") or "").strip()
            if rest:
                body_lines.append(rest)
            i += 1
            continue

        # Standalone WeChat system notice line (separated by blank line or before next header)
        if (
            SYSTEM_NOTICE_RE.match(stripped)
            and len(stripped) <= 80
            and (current is None or (body_lines and not body_lines[-1].strip()))
        ):
            flush()
            messages.append(
                enrich_message(
                    RawMessage(
                        sender="系统提示",
                        timestamp=last_ts or "1970-01-01 00:00",
                        content=stripped,
                        source_file=source_file,
                        card_depth=base_depth,
                        kind="system_notice",
                    )
                )
            )
            i += 1
            continue

        # Body content line
        if current is not None:
            if current.card_depth > base_depth and line.startswith("  "):
                body_lines.append(line.lstrip(" \t"))
            else:
                body_lines.append(line.rstrip())
        i += 1

    flush()
    return messages


def parse_wechat_xml(xml_text: str, source_file: str, base_depth: int = 0) -> List[RawMessage]:
    """Recursively parse WeChat `<recorditem>` / `<dataitem>` XML trees without double-counting nested items."""
    messages: List[RawMessage] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return messages

    visited: set[int] = set()

    def iter_direct_dataitems(elem: ET.Element) -> List[ET.Element]:
        # Direct children under `<datalist>` if present, else direct `<dataitem>` children
        dl = elem.find("datalist")
        if dl is not None:
            return dl.findall("dataitem")
        direct = elem.findall("dataitem")
        if direct:
            return direct
        # Fallback for wrappers like `<recorditem><recordinfo><datalist>...`
        rec = elem.find("recordinfo")
        if rec is not None:
            return iter_direct_dataitems(rec)
        return []

    def walk(elem: ET.Element, depth: int) -> None:
        if depth > MAX_ZIP_DEPTH + 2:
            return
        items = iter_direct_dataitems(elem)
        for item in items:
            obj_id = id(item)
            if obj_id in visited:
                continue
            visited.add(obj_id)

            sender = (item.findtext("sourcename") or item.findtext("sender") or "未知成员").strip()
            ts_raw = (item.findtext("sourcetime") or item.findtext("time") or "").strip()
            desc = (item.findtext("datadesc") or item.findtext("content") or "").strip()
            nested_rec = item.find("recordinfo")
            if nested_rec is None:
                nested_rec = item.find("recorditem")

            ts = ts_raw
            dm = DATE_LINE_RE.match(ts_raw)
            if dm:
                ts = normalize_ts(
                    dm.group("y"), dm.group("m"), dm.group("d"),
                    dm.group("H"), dm.group("M"), dm.group("S"),
                )
            elif not ts:
                ts = "1970-01-01 00:00"

            if nested_rec is not None:
                messages.append(
                    enrich_message(
                        RawMessage(
                            sender=sender,
                            timestamp=ts,
                            content="[聊天记录]",
                            source_file=source_file,
                            card_depth=depth,
                            kind="wrapper_card",
                        )
                    )
                )
                walk(nested_rec, depth + 1)
            elif desc:
                messages.append(
                    enrich_message(
                        RawMessage(
                            sender=sender,
                            timestamp=ts,
                            content=desc,
                            source_file=source_file,
                            card_depth=depth,
                            kind="nested_message" if depth > 0 else "message",
                        )
                    )
                )

    walk(root, base_depth)
    return messages


def parse_json_records(text: str, source_file: str, base_depth: int = 0) -> List[RawMessage]:
    """Parse JSON exports (`messages` list or flat list of dicts, with optional nested children)."""
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return []
    rows = obj.get("messages", []) if isinstance(obj, dict) else (obj if isinstance(obj, list) else [])
    messages: List[RawMessage] = []

    def handle_rows(items: List[Any], depth: int) -> None:
        if depth > MAX_ZIP_DEPTH + 2:
            return
        for it in items:
            if not isinstance(it, dict):
                continue
            sender = str(it.get("sender") or it.get("author") or it.get("nick") or "未知成员").strip()
            ts_raw = str(it.get("timestamp") or it.get("time") or it.get("date") or "").strip()
            content = str(it.get("content") or it.get("text") or it.get("message") or "").strip()
            dm = DATE_LINE_RE.match(ts_raw)
            ts = (
                normalize_ts(dm.group("y"), dm.group("m"), dm.group("d"), dm.group("H"), dm.group("M"), dm.group("S"))
                if dm
                else ts_raw
            )
            children = it.get("children") or it.get("nested") or it.get("records")
            if isinstance(children, list) and children:
                messages.append(
                    enrich_message(
                        RawMessage(
                            sender=sender,
                            timestamp=ts or "1970-01-01 00:00",
                            content=content or "[聊天记录]",
                            source_file=source_file,
                            card_depth=depth,
                            kind="wrapper_card",
                        )
                    )
                )
                handle_rows(children, depth + 1)
            elif content:
                messages.append(
                    enrich_message(
                        RawMessage(
                            sender=sender,
                            timestamp=ts or "1970-01-01 00:00",
                            content=content,
                            source_file=source_file,
                            card_depth=depth,
                            kind="nested_message" if depth > 0 else "message",
                        )
                    )
                )

    handle_rows(rows, base_depth)
    return messages


def _safe_media_filename(base_name: str, archive_path: str) -> str:
    clean = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", base_name).strip(" .")
    if not clean:
        clean = "attachment"
    stem = Path(clean).stem[:40]
    ext = Path(clean).suffix.lower()[:12]
    digest = hashlib.sha256(archive_path.encode("utf-8")).hexdigest()[:8]
    return f"{digest}_{stem}{ext}"


def _classify_media_ext(ext: str) -> str:
    if ext in IMAGE_EXTS:
        return "image"
    if ext in DOC_EXTS:
        return "document"
    if ext in AUDIO_EXTS:
        return "audio"
    if ext in VIDEO_EXTS:
        return "video"
    return "other"


def parse_zip_bytes(
    data: bytes,
    archive_label: str,
    depth: int = 0,
    media_index: Optional[List[Dict[str, Any]]] = None,
    extract_media_dir: Optional[Path] = None,
    media_budget: Optional[Dict[str, int]] = None,
) -> Tuple[List[RawMessage], Dict[str, Any]]:
    """Recursively flatten a WeChat forwarded ZIP archive (supports nested Super Cards & safe media extraction)."""
    if depth > MAX_ZIP_DEPTH:
        return [], {"nested_zips": 0, "sub_transcripts": 0, "media_files": 0, "media_extracted": 0}

    all_msgs: List[RawMessage] = []
    meta = {"nested_zips": 0, "sub_transcripts": 0, "media_files": 0, "media_extracted": 0}
    if media_index is None:
        media_index = []
    if media_budget is None:
        media_budget = {"used_bytes": 0}

    with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
        total_expanded = sum(info.file_size for info in zf.infolist())
        if total_expanded > MAX_EXPANDED_BYTES:
            raise ValueError(f"Archive {archive_label} exceeds safety cap ({total_expanded} bytes).")

        entries: List[Tuple[str, zipfile.ZipInfo]] = []
        for info in zf.infolist():
            if info.is_dir():
                continue
            fixed_name = fix_zip_filename(info).replace("\\", "/").lstrip("/")
            if not fixed_name or ".." in fixed_name.split("/") or fixed_name.startswith("__MACOSX/"):
                continue
            entries.append((fixed_name, info))

        entries.sort(key=lambda pair: (pair[0].count("/"), pair[0]))

        for fixed_name, info in entries:
            low = fixed_name.lower()
            base_name = os.path.basename(fixed_name)
            in_subdir = "/" in fixed_name
            entry_depth = depth + (1 if in_subdir else 0)

            if low.endswith(".zip"):
                meta["nested_zips"] += 1
                sub_bytes = zf.read(info)
                sub_msgs, sub_meta = parse_zip_bytes(
                    sub_bytes,
                    f"{archive_label}/{fixed_name}",
                    depth=depth + 1,
                    media_index=media_index,
                    extract_media_dir=extract_media_dir,
                    media_budget=media_budget,
                )
                all_msgs.extend(sub_msgs)
                for k in meta:
                    meta[k] += sub_meta[k]
            elif low.endswith((".txt", ".md")) and info.file_size <= MAX_TEXT_BYTES:
                raw_text = decode_text_bytes(zf.read(info))
                parsed = parse_wechat_text(raw_text, f"{archive_label}/{fixed_name}", base_depth=entry_depth)
                if parsed:
                    if in_subdir or depth > 0:
                        meta["sub_transcripts"] += 1
                    all_msgs.extend(parsed)
            elif low.endswith(".xml") and info.file_size <= MAX_TEXT_BYTES:
                raw_text = decode_text_bytes(zf.read(info))
                parsed = parse_wechat_xml(raw_text, f"{archive_label}/{fixed_name}", base_depth=entry_depth)
                if parsed:
                    meta["sub_transcripts"] += 1
                    all_msgs.extend(parsed)
            elif low.endswith(".json") and info.file_size <= MAX_TEXT_BYTES:
                raw_text = decode_text_bytes(zf.read(info))
                parsed = parse_json_records(raw_text, f"{archive_label}/{fixed_name}", base_depth=entry_depth)
                if parsed:
                    meta["sub_transcripts"] += 1
                    all_msgs.extend(parsed)
            else:
                meta["media_files"] += 1
                ext = Path(base_name).suffix.lower()
                kind = _classify_media_ext(ext)
                arch_path = f"{archive_label}/{fixed_name}"
                local_path_str = ""
                if (
                    extract_media_dir is not None
                    and info.file_size <= MAX_SINGLE_MEDIA_BYTES
                    and media_budget["used_bytes"] + info.file_size <= MAX_TOTAL_MEDIA_BYTES
                ):
                    extract_media_dir.mkdir(parents=True, exist_ok=True)
                    safe_name = _safe_media_filename(base_name, arch_path)
                    target = (extract_media_dir / safe_name).resolve()
                    if str(target).startswith(str(extract_media_dir.resolve())):
                        target.write_bytes(zf.read(info))
                        media_budget["used_bytes"] += info.file_size
                        meta["media_extracted"] += 1
                        local_path_str = str(target)

                media_index.append(
                    {
                        "name": base_name,
                        "kind": kind,
                        "archive_path": arch_path,
                        "local_path": local_path_str,
                        "size_bytes": info.file_size,
                        "ext": ext,
                    }
                )

    return all_msgs, meta


def discover_inputs(inputs: List[str]) -> List[Path]:
    files: List[Path] = []
    exts = {".zip", ".txt", ".md", ".json", ".xml"}
    for raw in inputs:
        p = Path(raw)
        if not p.exists():
            raise FileNotFoundError(f"Input path does not exist: {raw}")
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            for child in sorted(p.rglob("*")):
                if child.is_file() and child.suffix.lower() in exts:
                    if any(part in ("chunks", "extracted_media", ".chatdigest_work") for part in child.parts):
                        continue
                    if child.name in (
                        "ingest_summary.json",
                        "checkpoint.json",
                        "digest.json",
                        "verify_report.json",
                        "media_manifest.json",
                        "archive.md",
                    ):
                        continue
                    files.append(child)
    return sorted(dict.fromkeys(files))


def ingest_archives(
    inputs: List[str],
    work_dir: Path,
    prev_checkpoint_path: Optional[Path] = None,
    chunk_chars: int = 14000,
    group_name: Optional[str] = None,
    extract_media: bool = True,
    fold_noise_in_chunks: bool = True,
) -> Dict[str, Any]:
    """Ingest one or more WeChat archives/files, deduplicate, extract media, slice chunks, and save checkpoint."""
    work_dir.mkdir(parents=True, exist_ok=True)
    chunks_dir = work_dir / "chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    for old in chunks_dir.glob("chunk_*.txt"):
        old.unlink()

    media_dir = (work_dir / "extracted_media") if extract_media else None

    # Load previous checkpoint fingerprints and anchor if available
    prev_cp_obj: Dict[str, Any] = {}
    prev_fingerprints: set[str] = set()
    prev_last_ts: str = ""
    if prev_checkpoint_path and prev_checkpoint_path.exists():
        try:
            prev_cp_obj = json.loads(prev_checkpoint_path.read_text(encoding="utf-8"))
            prev_fingerprints = set(prev_cp_obj.get("seen_fingerprints", []))
            prev_last_ts = prev_cp_obj.get("last_message", {}).get("timestamp", "")
        except json.JSONDecodeError:
            prev_cp_obj = {}

    input_files = discover_inputs(inputs)
    if not input_files:
        raise ValueError("No supported chat files (.zip/.txt/.md/.json/.xml) found in inputs.")

    raw_msgs: List[RawMessage] = []
    media_index: List[Dict[str, Any]] = []
    media_budget = {"used_bytes": 0}
    archive_meta = {"nested_zips": 0, "sub_transcripts": 0, "media_files": 0, "media_extracted": 0}

    for fpath in input_files:
        suf = fpath.suffix.lower()
        if suf == ".zip":
            msgs, meta = parse_zip_bytes(
                fpath.read_bytes(),
                fpath.name,
                depth=0,
                media_index=media_index,
                extract_media_dir=media_dir,
                media_budget=media_budget,
            )
            raw_msgs.extend(msgs)
            for k in archive_meta:
                archive_meta[k] += meta[k]
        elif suf in (".txt", ".md"):
            raw_msgs.extend(parse_wechat_text(decode_text_bytes(fpath.read_bytes()), fpath.name, base_depth=0))
        elif suf == ".xml":
            raw_msgs.extend(parse_wechat_xml(decode_text_bytes(fpath.read_bytes()), fpath.name, base_depth=0))
        elif suf == ".json":
            raw_msgs.extend(parse_json_records(decode_text_bytes(fpath.read_bytes()), fpath.name, base_depth=0))

    wrapper_cards = [m for m in raw_msgs if m.kind == "wrapper_card"]
    substantive = [m for m in raw_msgs if m.kind != "wrapper_card"]

    # Sort stably by timestamp (preserve original order for identical timestamps)
    indexed = list(enumerate(substantive))
    indexed.sort(key=lambda pair: (pair[1].timestamp or "9999-99-99", pair[0]))

    deduped: List[RawMessage] = []
    seen_in_run: set[str] = set()
    dup_in_run = 0
    skipped_prev = 0

    for _, m in indexed:
        if m.fingerprint in seen_in_run:
            dup_in_run += 1
            continue
        seen_in_run.add(m.fingerprint)
        if m.fingerprint in prev_fingerprints:
            skipped_prev += 1
            continue
        deduped.append(m)

    # Assign sequential deterministic IDs
    width = max(4, len(str(len(deduped))))
    for idx, m in enumerate(deduped, 1):
        m.msg_id = f"M{idx:0{width}d}"

    # Flag superseded intermediate `#接龙` messages as noise (keep only the latest chain per topic!)
    last_chain_idx: Dict[str, int] = {}
    for idx, m in enumerate(deduped):
        cm = CHAIN_PREFIX_RE.match(m.content)
        if cm:
            topic_key = cm.group(1).strip()[:20] or "default"
            if topic_key in last_chain_idx:
                prev_m = deduped[last_chain_idx[topic_key]]
                prev_m.is_noise = True
                prev_m.noise_reason = "旧版重复接龙过程"
            last_chain_idx[topic_key] = idx

    # Link media_index items back to message IDs when attachment names appear in message attachments or text
    media_by_name: Dict[str, List[Dict[str, Any]]] = {}
    for mi in media_index:
        media_by_name.setdefault(mi["name"], []).append(mi)
        mi["msg_ids"] = []
    if media_by_name:
        for m in deduped:
            matched_bases: set[str] = set()
            for att in m.attachments:
                matched_bases.add(os.path.basename(att.replace("\\", "/")))
            for fname in media_by_name:
                if fname and fname in m.content:
                    matched_bases.add(fname)
            for base in matched_bases:
                for mi in media_by_name.get(base, []):
                    if m.msg_id not in mi["msg_ids"]:
                        mi["msg_ids"].append(m.msg_id)
                    if base not in m.attachments:
                        m.attachments.append(base)

    (work_dir / "media_manifest.json").write_text(
        json.dumps(media_index, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Deterministic analytics
    speaker_counter = Counter(m.sender for m in deduped if m.kind != "system_notice")
    daily_counter = Counter(m.timestamp[:10] for m in deduped if len(m.timestamp) >= 10)
    type_counter = Counter(m.msg_type for m in deduped)
    nested_count = sum(1 for m in deduped if m.kind == "nested_message" or m.card_depth > 0)
    question_count = sum(1 for m in deduped if m.is_question)
    noise_counter = Counter(m.noise_reason for m in deduped if m.is_noise and m.noise_reason)
    noise_count = sum(1 for m in deduped if m.is_noise)
    noise_ratio_pct = round(noise_count / len(deduped) * 100, 1) if deduped else 0.0
    signal_count = len(deduped) - noise_count

    # Deterministic URL catalog (zero-loss link harvesting)
    url_map: Dict[str, Dict[str, Any]] = {}
    for m in deduped:
        for u in m.urls:
            if u not in url_map:
                title_hint = re.sub(URL_RE, "", m.content).strip()
                title_hint = re.sub(r"^\[链接\]\s*", "", title_hint).splitlines()[0][:80] if title_hint else ""
                url_map[u] = {
                    "url": u,
                    "category": classify_url(u),
                    "title_hint": title_hint or classify_url(u),
                    "first_msg_id": m.msg_id,
                    "first_sender": m.sender,
                    "first_timestamp": m.timestamp,
                    "mention_count": 1,
                    "msg_ids": [m.msg_id],
                }
            else:
                url_map[u]["mention_count"] += 1
                if m.msg_id not in url_map[u]["msg_ids"]:
                    url_map[u]["msg_ids"].append(m.msg_id)

    urls_list = list(url_map.values())

    # Write normalized_messages.jsonl (100% raw messages preserved)
    jsonl_path = work_dir / "normalized_messages.jsonl"
    with jsonl_path.open("w", encoding="utf-8") as fh:
        for m in deduped:
            fh.write(json.dumps(asdict(m), ensure_ascii=False) + "\n")

    # Write token-budgeted chunks for LLM reading (optionally collapsing consecutive noise to cut token cost ~50%)
    chunk_files: List[Dict[str, Any]] = []
    cur_lines: List[str] = []
    cur_chars = 0
    chunk_idx = 1
    chunk_first_id = ""
    chunk_last_id = ""
    noise_run: List[RawMessage] = []

    def emit_line(line: str, first_id: str, last_id: str) -> None:
        nonlocal cur_lines, cur_chars, chunk_idx, chunk_first_id, chunk_last_id
        if cur_lines and cur_chars + len(line) > chunk_chars:
            cname = f"chunk_{chunk_idx:02d}.txt"
            (chunks_dir / cname).write_text("\n".join(cur_lines) + "\n", encoding="utf-8")
            chunk_files.append(
                {
                    "file": f"chunks/{cname}",
                    "first_id": chunk_first_id,
                    "last_id": chunk_last_id,
                    "chars": cur_chars,
                    "lines": len(cur_lines),
                }
            )
            cur_lines = []
            cur_chars = 0
            chunk_idx += 1
            chunk_first_id = ""
            chunk_last_id = ""
        if not chunk_first_id:
            chunk_first_id = first_id
        chunk_last_id = last_id
        cur_lines.append(line)
        cur_chars += len(line) + 1

    def flush_noise_run() -> None:
        nonlocal noise_run
        if not noise_run:
            return
        if len(noise_run) == 1:
            m0 = noise_run[0]
            emit_line(
                f"[{m0.msg_id}] {m0.timestamp} | {m0.sender} [噪音:{m0.noise_reason}]: {m0.content[:30]}",
                m0.msg_id,
                m0.msg_id,
            )
        else:
            reasons = Counter(x.noise_reason or "刷屏" for x in noise_run).most_common(2)
            r_str = "、".join(f"{r}×{c}" for r, c in reasons)
            emit_line(
                f"[已折叠 {len(noise_run)} 条刷屏噪音：{noise_run[0].msg_id}–{noise_run[-1].msg_id}（{r_str}）]",
                noise_run[0].msg_id,
                noise_run[-1].msg_id,
            )
        noise_run = []

    for m in deduped:
        if fold_noise_in_chunks and m.is_noise:
            noise_run.append(m)
            continue
        flush_noise_run()
        compact_body = m.content.replace("\n", " ⏎ ")
        nested_tag = " [嵌套转发]" if m.card_depth > 0 else ""
        line = f"[{m.msg_id}] {m.timestamp} | {m.sender}{nested_tag}: {compact_body}"
        emit_line(line, m.msg_id, m.msg_id)
    flush_noise_run()

    if cur_lines:
        cname = f"chunk_{chunk_idx:02d}.txt"
        (chunks_dir / cname).write_text("\n".join(cur_lines) + "\n", encoding="utf-8")
        chunk_files.append(
            {
                "file": f"chunks/{cname}",
                "first_id": chunk_first_id,
                "last_id": chunk_last_id,
                "chars": cur_chars,
                "lines": len(cur_lines),
            }
        )

    # Build Obsidian-friendly clean Markdown archive
    resolved_group = group_name or input_files[0].stem
    start_ts = deduped[0].timestamp if deduped else ""
    end_ts = deduped[-1].timestamp if deduped else ""
    days_span = 0
    if start_ts and end_ts:
        try:
            d1 = datetime.strptime(start_ts[:10], "%Y-%m-%d")
            d2 = datetime.strptime(end_ts[:10], "%Y-%m-%d")
            days_span = (d2 - d1).days + 1
        except ValueError:
            days_span = len(daily_counter)

    md_lines = [
        "---",
        f'title: "{resolved_group} 聊天记录归档"',
        "source: WeChat",
        f'time_range: "{start_ts} — {end_ts}"',
        f"message_count: {len(deduped)}",
        f"speaker_count: {len(speaker_counter)}",
        "---",
        "",
        f"# {resolved_group} · 原文归档",
        "",
        f"> 来源文件：{', '.join(p.name for p in input_files)} ｜ 有效消息：{len(deduped)} 条 ｜ 发言人：{len(speaker_counter)} 位 ｜ 时间跨度：{start_ts} — {end_ts}",
        "",
    ]
    for m in deduped:
        badge = " *(嵌套转发)*" if m.card_depth > 0 else ""
        md_lines.append(f"### `{m.msg_id}` · **{m.sender}** · {m.timestamp}{badge}")
        md_lines.append("")
        md_lines.append(m.content)
        md_lines.append("")
    (work_dir / "archive.md").write_text("\n".join(md_lines), encoding="utf-8")

    # Checkpoint: preserve previous anchor when 0 new messages arrive!
    if deduped:
        last_tail = [
            {
                "msg_id": m.msg_id,
                "timestamp": m.timestamp,
                "sender": m.sender,
                "content": m.content[:140],
            }
            for m in deduped[-5:]
        ]
        last_message_obj = last_tail[-1]
        status = "ok"
    else:
        last_tail = prev_cp_obj.get("tail_context", [])
        last_message_obj = prev_cp_obj.get("last_message", {})
        status = "no_new_messages" if skipped_prev > 0 else "empty_input"

    all_seen = sorted(prev_fingerprints | seen_in_run)
    checkpoint = {
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "group_name": resolved_group,
        "source_files": [p.name for p in input_files],
        "total_messages_this_batch": len(deduped),
        "last_message": last_message_obj,
        "tail_context": last_tail,
        "seen_fingerprints": all_seen,
    }
    (work_dir / "checkpoint.json").write_text(json.dumps(checkpoint, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = {
        "status": status,
        "group_name": resolved_group,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "source_files": [p.name for p in input_files],
        "extracted_media_dir": str(media_dir) if (media_dir and media_dir.exists()) else "",
        "stats": {
            "total_messages": len(deduped),
            "wrapper_cards": len(wrapper_cards),
            "nested_messages": nested_count,
            "duplicates_removed": dup_in_run,
            "skipped_by_checkpoint": skipped_prev,
            "speaker_count": len(speaker_counter),
            "days_span": days_span,
            "start_time": start_ts,
            "end_time": end_ts,
            "image_messages": type_counter.get("image", 0),
            "file_messages": type_counter.get("file", 0),
            "video_messages": type_counter.get("video", 0) + type_counter.get("video_channel", 0),
            "voice_messages": type_counter.get("voice", 0),
            "link_count": len(urls_list),
            "question_count": question_count,
            "noise_messages": noise_count,
            "signal_messages": signal_count,
            "noise_ratio_pct": noise_ratio_pct,
            "noise_breakdown": [{"reason": r, "count": c} for r, c in noise_counter.most_common()],
            "nested_zips_unpacked": archive_meta["nested_zips"],
            "sub_transcripts_unpacked": archive_meta["sub_transcripts"],
            "media_files_in_archive": archive_meta["media_files"],
            "media_files_extracted": archive_meta["media_extracted"],
        },
        "top_speakers": [{"speaker": s, "count": c} for s, c in speaker_counter.most_common(15)],
        "daily_counts": [{"date": d, "count": c} for d, c in sorted(daily_counter.items())],
        "urls": urls_list,
        "media_files": media_index[:200],
        "checkpoint": {
            "prev_last_timestamp": prev_last_ts,
            "last_message": last_message_obj,
            "tail_context": last_tail,
        },
        "chunks": chunk_files,
    }
    (work_dir / "ingest_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary
