#!/usr/bin/env python3
"""ChatDigest CLI v2.0 — 微信群聊万条整理与核验（纯 Python 3.9+ 标准库，零外部依赖）."""

from __future__ import annotations

import argparse
import json
import platform
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SKILL_DIR))

from engine import __version__
from engine.parser import ingest_archives
from engine.verifier import verify_digest
from engine.renderer import export_workbench


def cmd_doctor(_args: argparse.Namespace) -> int:
    ver = sys.version_info
    ok = ver >= (3, 9)
    report = {
        "ok": ok,
        "skill": "chatdigest",
        "version": __version__,
        "python": platform.python_version(),
        "os": platform.system(),
        "external_dependencies": "none (pure stdlib)",
        "template_ready": (SKILL_DIR / "assets" / "workbench_template.html").exists(),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if ok else 1


def cmd_ingest(args: argparse.Namespace) -> int:
    work_dir = Path(args.work)
    prev_cp = Path(args.prev_checkpoint) if args.prev_checkpoint else None
    if prev_cp is None and not args.no_resume:
        auto_cp = work_dir / "checkpoint.json"
        if auto_cp.exists():
            prev_cp = auto_cp
    summary = ingest_archives(
        inputs=args.inputs,
        work_dir=work_dir,
        prev_checkpoint_path=prev_cp,
        chunk_chars=args.chunk_chars,
        group_name=args.group_name,
        extract_media=not args.no_extract_media,
        fold_noise_in_chunks=not args.include_noise_in_chunks,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    report = verify_digest(Path(args.digest), Path(args.work))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 2


def cmd_export(args: argparse.Namespace) -> int:
    tpl = SKILL_DIR / "assets" / "workbench_template.html"
    res = export_workbench(
        digest_path=Path(args.digest),
        work_dir=Path(args.work),
        out_dir=Path(args.out),
        template_path=tpl,
        portable=args.portable,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def cmd_package_audit(_args: argparse.Namespace) -> int:
    import re
    files = [
        f for f in sorted(SKILL_DIR.rglob("*"))
        if f.is_file() and "__pycache__" not in f.parts and f.suffix not in (".pyc", ".pyo")
    ]
    rel_set = {f.relative_to(SKILL_DIR).as_posix() for f in files}
    max_depth = max(len(f.relative_to(SKILL_DIR).parts) for f in files)
    total_bytes = sum(f.stat().st_size for f in files)
    missing_refs: list[str] = []
    for md_file in files:
        if md_file.suffix.lower() != ".md":
            continue
        txt = md_file.read_text(encoding="utf-8")
        for m in re.finditer(r"`([^`\n]+)`", txt):
            tok = m.group(1).strip()
            if tok.startswith(("<", "{skill_dir}/", "http://", "https://", "--", "#")):
                continue
            if re.match(r"^[A-Za-z0-9_./-]+\.(py|js|mjs|json|jsonl|html|md|svg|zip|txt)$", tok):
                clean = tok.lstrip("./")
                if clean not in rel_set and not clean.startswith("Three.js"):
                    missing_refs.append(f"{md_file.relative_to(SKILL_DIR).as_posix()}: {tok}")
    passed = max_depth <= 2 and total_bytes < 3 * 1024 * 1024 and not missing_refs
    report = {
        "passed": passed,
        "file_count": len(files),
        "max_depth": max_depth,
        "total_bytes": total_bytes,
        "missing_bundled_refs": missing_refs,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if passed else 2


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="chatdigest.py", description="微信群聊万条整理与核验 v2.0（零依赖纯标准库）")
    sub = p.add_subparsers(dest="command", required=True)

    p_doc = sub.add_parser("doctor", help="1 秒环境体检（纯标准库，无需安装依赖）")
    p_doc.set_defaults(func=cmd_doctor)

    p_ing = sub.add_parser("ingest", help="递归解析微信转发 ZIP/超级卡/TXT/MD/XML/JSON，安全提取附件，去重分片并生成续读锚点")
    p_ing.add_argument("inputs", nargs="+", help="1 个或多个聊天记录 ZIP、TXT、MD、JSON、XML 文件或目录")
    p_ing.add_argument("--work", required=True, help="工作中间目录（输出 normalized_messages.jsonl、chunks/、extracted_media/、checkpoint.json）")
    p_ing.add_argument("--prev-checkpoint", default=None, help="上次续读锚点 checkpoint.json 路径（自动跳过重叠旧消息）")
    p_ing.add_argument("--no-resume", action="store_true", help="忽略 work 目录已有 checkpoint.json，全量重新解析")
    p_ing.add_argument("--chunk-chars", type=int, default=14000, help="每个分片最大字符数（默认 14000，兼容低倍率模型）")
    p_ing.add_argument("--group-name", default=None, help="自定义群聊名称")
    p_ing.add_argument("--no-extract-media", action="store_true", help="仅登记附件清单，不将图片/文件解压到 extracted_media/")
    p_ing.add_argument("--include-noise-in-chunks", action="store_true", help="在 LLM 阅读分片中保留逐条刷屏噪音（默认折叠连续噪音以省约一半 token）")
    p_ing.set_defaults(func=cmd_ingest)

    p_ver = sub.add_parser("verify", help="防编造质量门禁：核验所有原话编号、发言人、全段逐字引文、关键数字与链接")
    p_ver.add_argument("digest", help="AI 生成的结构化 digest.json 路径")
    p_ver.add_argument("--work", required=True, help="ingest 输出的工作目录")
    p_ver.set_defaults(func=cmd_verify)

    p_exp = sub.add_parser("export", help="导出单文件离线交互 HTML 审阅台与 Obsidian Markdown 总结")
    p_exp.add_argument("digest", help="通过 verify 核验的 digest.json 路径")
    p_exp.add_argument("--work", required=True, help="ingest 输出的工作目录")
    p_exp.add_argument("--out", required=True, help="交付成品输出目录")
    p_exp.add_argument("--portable", action="store_true", default=True, help="导出单文件离线 HTML 审阅台（默认开启）")
    p_exp.set_defaults(func=cmd_export)

    p_aud = sub.add_parser("package-audit", help="发布前静态自检：目录层级、体积上限与文档内置文件引用完整性")
    p_aud.set_defaults(func=cmd_package_audit)

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return args.func(args)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
