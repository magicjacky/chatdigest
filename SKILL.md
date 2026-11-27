---
name: chatdigest
display_name: "微信群聊万条整理与核验"
display_name_en: "ChatDigest — WeChat Group Analysis & Evidence Workbench"
version: "2.0.0"
license: PolyForm-Noncommercial-1.0.0
author: "丰泽AI"
category: productivity
visibility: "public"
homepage: https://github.com/magicjacky/chatdigest
description: "微信群聊万条整理与核验（ChatDigest v2.0，纯 Python 标准库零外部依赖 + 内置离线 Three.js 三维引擎）。一键把微信原生合并转发或二次合并大卡片（支持 100 至 30000 条消息）递归展平、修复中文乱码、自动量化并折叠刷屏噪音、跨批次去重并保留下次续读锚点；融合训练营干货沉淀与行业社群商业情报看板（重点人物三列卡、左彩边项目玩法地图、机会信号雷达）、客户合同超纲与隐性风控核查、家长群分科作业打卡台账三大场景。内置程序化防编造质量门禁，最终导出带 Three.js 3D 人物星系引力场、动态 SVG 信号分流棱镜与 #Mxxxx 点击查原话的单文件离线 HTML 审阅台及 Obsidian 笔记。"
description_zh: "纯零依赖解析微信合并转发/多层合并大卡片（最多 3 万条），自动去重降噪、支持按需读图、内置防串人防编造核验门禁，导出可点原话溯源的单文件离线 HTML 审阅台与 Obsidian 笔记"
description_en: "Zero-dependency WeChat forwarded ZIP & nested Super-Card parser (up to 30k messages) with deduplication, noise folding, safe media extraction, programmatic anti-hallucination citation gate, and offline interactive HTML workbench"
examples_zh:
  - "用微信群聊万条整理与核验技能，帮我整理这份训练营群聊记录，提炼干货、答疑和所有文档链接"
  - "用微信群聊万条整理与核验技能，结合这份合同帮我核对客户群记录，拆出合同内应做、口头超纲和隐性风控"
  - "用微信群聊万条整理与核验技能，把这几天的家长群消息整理成手机离线可打勾的作业清单和物品提醒"
examples_en:
  - "Use ChatDigest to turn this forwarded WeChat super-card ZIP into a verifiable offline HTML report"
  - "Use ChatDigest with this contract to audit in-scope vs out-of-scope requests and track commitments"
  - "Use ChatDigest to turn this week's school group messages into an offline interactive homework checklist"
---

# 微信群聊万条整理与核验（ChatDigest v2.0）

使用统一单入口命令行 `chatdigest.py`（纯 Python 3.9+ 标准库，**零第三方库安装门槛**）跑通「递归解包展平与去噪分片 → 按场景提炼（含按需读图）→ 程序化防编造核验门禁 → 离线单文件交互审阅台交付」四步闭环。

> **核心铁律**：
> 1. 全程禁止调用任何 Git 命令；全程仅处理用户主动转发或提供的本地归档文件，严禁读取或解密微信本地数据库。
> 2. **无原话编号不下结论**：`<work_dir>/digest.json` 中的每一条结论、关键数字、时间线、问答、超纲判定、承诺、断点与作业项，必须附带至少 1 条真实存在的 `evidence_ids`（如 `["M0142"]`，不带 `#`）；凡涉及具体人名与逐字引文，必须经 `verify` 子命令 100% 校验通过后方可 `export`。
> 3. **数字与链接以脚本为准**：总消息数、噪音占比、发言人数、日期跨度与原聊链接一律由 `<work_dir>/ingest_summary.json` 精确统计，严禁估算或手写虚构链接。

## 0. 一秒环境体检（纯标准库，免 pip 安装）

```bash
python "{skill_dir}/chatdigest.py" doctor
```

返回 `"ok": true`（Python ≥ 3.9）即直接进入第 1 步。

## 1. 递归解包、安全提取附件、降噪去重与低消耗分片

把用户转发进对话框的微信聊天记录归档包（`<input_zip_or_dir>`，支持单次转发卡、二次/多层合并大卡片、3 张并发大卡片最高 30,000 条、文件夹，以及外部导出的归档文本）交给 `ingest`：

```bash
python "{skill_dir}/chatdigest.py" ingest "<input_zip_or_dir>" --work "<work_dir>" --group-name "<群聊名称>"
```

- **增量续读与 0 新增保护**：若 `<work_dir>/checkpoint.json` 已存在，`ingest` 自动跳过上次已读过的重叠消息；若 `<work_dir>/ingest_summary.json` 返回 `"status": "no_new_messages"`（本次全部为已读旧消息），直接友好告知用户「这份记录里的消息上次已全部整理过，保留上次续读锚点未重复计入；如需全量重跑可加 `--no-resume`」，不要强行导出空报告。
- **自动降噪省分**：`<work_dir>/chunks/` 下的阅读分片默认自动折叠连续刷屏噪音（如重复「收到/+1」、纯表情、旧版接龙过程、系统撤回提示），帮大模型省掉 40%–60% 阅读消耗；同时 `<work_dir>/normalized_messages.jsonl`、`<work_dir>/archive.md` 与离线 HTML 审阅台 100% 完整保留全部原消息。
- **附件与按需读图**：压缩包内的图片、PDF、表格等附件会自动安全解压到 `<work_dir>/extracted_media/` 并生成 `<work_dir>/media_manifest.json`（关联对应 `Mxxxx` 编号）。

## 2. 自动匹配三大场景并写出 `<work_dir>/digest.json`（支持大白话与按需读图）

先读 `<work_dir>/ingest_summary.json` 确认总条数、噪音占比、分片数、全量链接列表与附件清单，再按用户大白话意图自动选定场景（无需用户说出英文代号），对照 `references/scene-playbooks.md` 与 `assets/digest.schema.json` 写出 `<work_dir>/digest.json`：

- **训练营 / 社群干货沉淀**（`mode: "camp"`）：用户提到训练营、学习群、行业群、答疑、干货、经验、文档链接、爬楼总结时默认选用；
- **客户 / 项目合同与承诺核查**（`mode: "client"`）：用户提到客户群、甲方、乙方、合同、需求边界、超纲、扯皮、报价、项目交付、或同时上传了合同/需求文档时自动选用；
- **家长群 / 班级作业与通知台账**（`mode: "parent"`）：用户提到家长群、班级群、老师、作业、学具、接龙、缴费、打卡清单时自动选用。

执行细节：
- **大群分片归并（千条至三万条）**：当 `chunks` 数量 > 1 时，按顺序逐片读取 `<work_dir>/chunks/` 下全部分片提炼带 `Mxxxx` 编号的候选要点，最后跨片归并去重写进 `<work_dir>/digest.json`；严禁只读首尾两片漏掉中段消息。
- **按需读图与附件核对**：默认优先处理文字与链接以节省多模态额度；如果用户明确要求「把附件里的关键截图读出来核对」「看看报价图/通知图」，读取 `<work_dir>/media_manifest.json`，使用你的读图/文件阅读能力打开 `<work_dir>/extracted_media/` 下对应的图片或合同附件，将核对出的关键信息绑定到对应图片消息的 `Mxxxx` 编号写入结论。
- **语音提醒**：若 `stats.voice_messages > 0` 且对应消息仅为 `[语音]` 占位，在摘要或提醒中如实告知用户有未转文字语音，下次转发前建议先在微信内点「转文字」。
- **链接与逐字原话规范**：`resources` 里的 `url` 必须原样取自 `<work_dir>/ingest_summary.json` 的 `urls`；`verbatim_quote` 必须完整忠实摘抄原话（不要前半句抄原文、后半句意译改写），`evidence_ids` 统一写标准格式如 `["M0012"]`（不带 `#`）。

## 3. 程序化防编造质量门禁（必跑，未通过禁止导出）

```bash
python "{skill_dir}/chatdigest.py" verify "<work_dir>/digest.json" --work "<work_dir>"
```

检查输出的 `<work_dir>/verify_report.json`：
- 若 `"passed": false`，逐条按 `blocking_errors` 回查对应 `Mxxxx` 原消息修正 `<work_dir>/digest.json`，直到 `blocking_errors` 清零且 `"passed": true`；
- 门禁自动拦截 5 类高发错误：引用不存在的编号、张冠李戴串发言人、全段/后半句篡改逐字原话、虚构或非法协议网址、与脚本精确统计冲突的假数字。

## 4. 导出单文件离线交互 HTML 审阅台与 Obsidian 笔记

```bash
python "{skill_dir}/chatdigest.py" export "<work_dir>/digest.json" --work "<work_dir>" --out "<out_dir>" --portable
```

交付 3 份成品：
- `<out_dir>/<标题>_审阅台.html`：单文件离线交互工作台（WorkBuddy 右侧直接预览，发微信手机端断网打开；支持点击 `#Mxxxx` 弹出前后 3 条上下文、离线防抖秒搜、客户建议回复一键复制、作业/待办进度条本地保存、以及干净打印/存 PDF）；
- `<out_dir>/<标题>_总结.md`：带 YAML 元数据与原话编号的 Obsidian 友好摘要；
- `<out_dir>/<标题>_原文归档.md`：展平去重后的完整可读原文归档。
