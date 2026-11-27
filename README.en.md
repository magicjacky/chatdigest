<div align="center">

<img src="_icon.svg" alt="ChatDigest" width="76" height="76" />

<h1>ChatDigest · Verifiable WeChat Group Digest & 3D Workbench</h1>

**A zero-dependency Python stdlib AI Agent Skill that turns up to 30,000 natively forwarded WeChat messages into an anti-hallucination verified, single-file offline 3D & SVG interactive HTML workbench (< 0.85 MB total).**

[![GitHub stars](https://img.shields.io/github/stars/magicjacky/chatdigest?style=flat-square&color=E2B45A&logo=github)](https://github.com/magicjacky/chatdigest/stargazers)
[![WorkBuddy](https://img.shields.io/badge/WorkBuddy-Native%20ZH-0F766E?style=flat-square)](#quick-start)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-Skill-D97757?style=flat-square)](#quick-start)
[![Codex](https://img.shields.io/badge/Codex-Skill-111111?style=flat-square)](#quick-start)
[![Zero Pip Deps](https://img.shields.io/badge/Python%203.9%2B-Pure%20Stdlib-2563EB?style=flat-square&logo=python&logoColor=white)](#architecture)
[![License](https://img.shields.io/badge/License-PolyForm%20Noncommercial%201.0.0-0D7A55?style=flat-square)](LICENSE)

[简体中文](./README.md) · **English**

[Showcase](#showcase) · [Quick Start](#quick-start) · [Architecture](#architecture) · [CLI Pipeline](#cli-pipeline) · [Repository Layout](#repository-layout) · [License](#license)

</div>

<p align="center">
  <img src="docs/images/hero-3d-galaxy.webp" alt="ChatDigest v2.0 Three.js 3D speaker galaxy, live verbatim quote ticker, and 4-topic storyline panorama" width="920" />
</p>

---

## What is ChatDigest

`chatdigest` is a deterministic, audit-gated **AI Agent Skill** for digesting large WeChat group chats safely through official native forwarding (no database decryption, zero ban risk, and zero `pip install` dependencies):

- **Recursive Multi-Card Unpacker & Noise Folder (`engine/parser.py`)**: Unpacks nested WeChat `聊天记录_*.zip` archives (up to 30,000 messages via two-step File Transfer Assistant merge-forwarding) and `WeChatBridge` exports, repairs CP437 garbled Chinese filenames, folds repetitive `+1 / received / emoji / chain` noise (saving 40%–60% LLM context tokens), and tracks incremental `checkpoint.json` anchors across weeks.
- **Programmatic Anti-Hallucination Gate (`engine/verifier.py`)**: Blocks export unless every `#Mxxxx` citation exists, speaker attribution matches ground truth, verbatim quotes match head-to-tail, key numbers are grounded, and every URL appears in the raw transcript.
- **Single-File Offline 3D & Verbatim Workbench (`assets/workbench_template.html` + `assets/three.min.js`)**: Bundles a Three.js 3D speaker galaxy & de-noising particle vortex, animated SVG signal-to-noise Sankey prism, macro storyline panorama, authentic WeChat multi-turn bubble theater (with expandable noise folds & `hidden="until-found"` in-page search), and a slide-over `<dialog>` context drawer into a single portable `.html` file plus Obsidian Markdown notes.

---

## Showcase

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/wechat-chat-theater.webp" alt="Authentic WeChat multi-turn dialogue theater with smart noise folding" width="100%" /><br />
      <sub><b>WeChat Verbatim Bubble Theater</b> (Role badges, `@mention` highlights, expandable folded noise pills)</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/evidence-drawer.webp" alt="Slide-over #M0093 verbatim context verification drawer" width="100%" /><br />
      <sub><b>1-Click #Mxxxx Verbatim Context Drawer</b> (Inspects exact quote + ±3 surrounding messages)</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/people-and-map.webp" alt="Key speaker spotlight cards and strategic topic map" width="100%" /><br />
      <sub><b>Bootcamp Digest + Community Intelligence</b> (3-column speaker cards & neon-accented playbook map)</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/client-scope-audit.webp" alt="Client contract scope creep & schedule delay risk audit" width="100%" /><br />
      <sub><b>Client Scope & Hidden Schedule-Risk Audit</b> (Flags verbal scope creep + 1-click reply copy)</sub>
    </td>
  </tr>
</table>

---

## Quick Start

```bash
# Option 1: npx skills
npx skills add https://github.com/magicjacky/chatdigest --skill chatdigest
```

- **Option 2 (Desktop AI Agent — WorkBuddy / Claude Code / Codex / Cursor)**: Send `"请帮我在 GitHub 找到开源项目 magicjacky/chatdigest 并安装好技能。"`
- **Option 3 (WorkBuddy Skill Market)**: Search **`微信群聊万条整理与核验`** or **`chatdigest`**.

---

## Architecture

| Component | Files | Deterministic Guarantees |
|---|---|---|
| **Unified Stdlib CLI** | `chatdigest.py` | Pure Python 3.9+ stdlib (`doctor`, `ingest`, `verify`, `export`) — zero external packages |
| **Recursive Parser** | `engine/parser.py` | Nested ZIP/TXT/MD/XML/JSON unpacking, CP437 filename repair, fingerprint dedup, `checkpoint.json` resume |
| **Citation Gate** | `engine/verifier.py`, `assets/digest.schema.json` | 100% programmatic verification of `#Mxxxx` IDs, speakers, quotes, numbers, and http/https ground-truth URLs |
| **3D & SVG Exporter** | `engine/renderer.py`, `assets/workbench_template.html`, `assets/three.min.js` | Single-file offline HTML workbench (Cosmos Dark & Crisp Light themes) + Obsidian YAML Markdown |

---

## CLI Pipeline

```bash
python chatdigest.py doctor
python chatdigest.py ingest "聊天记录_20261127.zip" --work "./work" --group-name "Bootcamp"
python chatdigest.py verify "./work/digest.json" --work "./work"
python chatdigest.py export "./work/digest.json" --work "./work" --out "./output" --portable
```

---

## Repository Layout

```text
chatdigest/
├─ chatdigest.py · SKILL.md · workbuddy.json · _icon.svg · LICENSE
├─ engine/        (__init__.py, parser.py, verifier.py, renderer.py)
├─ assets/        (digest.schema.json, three.min.js, workbench_template.html)
├─ references/    (scene-playbooks.md)
└─ docs/images/   (GitHub README WebP showcase — excluded from 2-level WorkBuddy Market ZIP)
```

---

## License

Released under the **[PolyForm Noncommercial License 1.0.0](LICENSE)**. Free for personal chat organization, study, internal project tracking, family school-notice checklists, and noncommercial research; commercial resale, paid course/community bundling, or commercial deployment requires written permission from the author (FengzeAI / magicjacky).
