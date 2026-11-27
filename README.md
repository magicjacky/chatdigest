<div align="center">

<img src="_icon.svg" alt="ChatDigest" width="76" height="76" />

<h1>ChatDigest · 微信群聊万条整理与核验</h1>

**面向 AI Agent 的微信群聊合规解析、防编造门禁与离线三维审阅台技能（全包 < 0.85 MB · 纯 Python 标准库零依赖）**

不碰微信本地数据库、零封号风险：将微信原生「合并转发 / 二次合并大卡片」（单次最高 30,000 条）一键递归展平、修复中文乱码、自动折叠过半刷屏噪音、跨周自动去重，经 `verify` 防串人防编造门禁逐条校验后，导出内置 **Three.js 3D 星系引力场、动态 SVG 提纯棱镜、全群话题脉络全景与真实微信气泡对话剧场**的单文件离线 HTML 审阅台及 Obsidian 归档笔记。

[![GitHub stars](https://img.shields.io/github/stars/magicjacky/chatdigest?style=flat-square&color=E2B45A&logo=github)](https://github.com/magicjacky/chatdigest/stargazers)
[![WorkBuddy](https://img.shields.io/badge/WorkBuddy-Native%20ZH-0F766E?style=flat-square)](#安装方式)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-Skill-D97757?style=flat-square)](#安装方式)
[![Codex](https://img.shields.io/badge/Codex-Skill-111111?style=flat-square)](#安装方式)
[![Zero Pip Deps](https://img.shields.io/badge/Python%203.9%2B-Pure%20Stdlib-2563EB?style=flat-square&logo=python&logoColor=white)](#核心工程架构)
[![License](https://img.shields.io/badge/License-PolyForm%20Noncommercial%201.0.0-0D7A55?style=flat-square)](LICENSE)

**简体中文** · [English](./README.en.md)

[实测效果展示](#实测效果展示) · [30 秒快速开始](#30-秒快速开始) · [核心工程架构](#核心工程架构) · [三大高频场景适配](#三大高频场景适配) · [命令行与质量门禁](#命令行与质量门禁) · [仓库结构](#仓库结构) · [常见问题](#常见问题) · [许可协议](#许可协议)

</div>

<p align="center">
  <img src="docs/images/hero-3d-galaxy.webp" alt="ChatDigest v2.0 内置 Three.js 三维群聊人物引力网、原话实时播报与全群四大话题脉络全景" width="920" />
</p>

---

## ChatDigest 是什么

`chatdigest` 不是一段容易漏读内层卡片或张冠李戴的裸总结提示词，而是一套把**「零外部依赖解包 + 程序化原话核验门禁 + 单文件离线三维交互审阅台」**写进确定性流水线的 **AI Agent Skill**（全技能包未压缩总体积不到 **0.85 MB**，无需 `pip install` 任何第三方库，也不依赖外网 CDN）：

- **多层合并卡片递归展平与乱码修复（`engine/parser.py`）**：原生兼容电脑/手机微信「合并转发 → 转发到其他应用」生成的 `聊天记录_*.zip`（含文件传输助手二次合并大卡片，单次最高 30,000 条）以及开源 `WeChatBridge` 归档目录；自动修复 CP437 中文文件名乱码、量化折叠重复「收到/+1/表情包/旧版接龙」刷屏噪音（立省 40%–60% 模型上下文消耗），并生成 `checkpoint.json` 跨批次续读锚点自动跳过旧消息。
- **程序化防编造质量门禁（`engine/verifier.py`）**：导出网页前强制逐条核对 `#Mxxxx` 消息编号存在性、发言人归属防串人、首尾逐字引文防篡改、关键数字接地校验与原始 URL 白名单，存在任一阻塞错误即拦停修正。
- **全群话题脉络全景 + 原汁原味微信对话剧场（`assets/workbench_template.html`）**：一屏看清全群讨论占比光谱与核心共识，点击任一脉络卡片即展开当时群里的真实多轮微信气泡现场（自动把夹在中间的刷屏消息收起为可点击核对的折叠胶囊，支持原生 `Ctrl+F` 跨切片搜索）。
- **离线单文件 Three.js 3D 星系与动态 SVG 棱镜（`assets/three.min.js` + `engine/renderer.py`）**：内置「星系引力网 / 解包去噪流 / 时间螺旋轴」三种实时 3D 视图、群内原话实时播报条、动态 SVG 光子分流棱镜与右侧滑出式 `<dialog>` 原话前后文核验抽屉；单文件 `.html` 发回手机浏览器免解压断网直开。

---

## 实测效果展示

以下界面均由 `chatdigest v2.0` 端到端生成并经 `verify` 原话门禁 100% 校验通过：

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/wechat-chat-theater.webp" alt="微信群原话多轮气泡剧场与自动折叠中间刷屏胶囊" width="100%" /><br />
      <sub><b>微信群真实多轮原话气泡剧场</b>（带身份标签、`@提及`高亮，自动折叠中间刷屏消息）</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/evidence-drawer.webp" alt="点击 M0093 编号滑出前后各 3 条原话核验抽屉" width="100%" /><br />
      <sub><b>点击 #Mxxxx 秒弹前后文抽屉</b>（逐字核对原话、时间戳与前后各 3 条真实上下文）</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/people-and-map.webp" alt="重点人物实战战绩三列卡与左彩边项目玩法地图" width="100%" /><br />
      <sub><b>训练营干货 + 社群商业情报合体</b>（重点人物战绩三列卡 · 左彩边玩法路线地图）</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/client-scope-audit.webp" alt="客户交付群合同超纲核查与工期顺延隐性风控台账" width="100%" /><br />
      <sub><b>客户项目群合同超纲与隐性风控台账</b>（标清免费改动的工期顺延隐患 + 一键复制回复）</sub>
    </td>
  </tr>
</table>

<details>
<summary><b>展开查看更多实拍：SVG 动态提纯棱镜顶栏 · 家长群发回手机竖屏离线作业打勾</b></summary>

<br />

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/overview-sankey.webp" alt="SVG 动态信号提纯棱镜与下次续读锚点" width="100%" /><br />
      <sub><b>SVG 动态信号提纯棱镜 + 续读锚点</b>（深空/昼光双主题一键切换，记录最后一条原话防重读）</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/parent-mobile-dual.webp" alt="家长群整理网页发回手机竖屏离线打勾" width="100%" /><br />
      <sub><b>家长群暖橙作业台账手机竖屏直开</b>（出门看必带学具通知 · 晚上写完一科打勾自动存本机）</sub>
    </td>
  </tr>
</table>

</details>

---

## 30 秒快速开始

### 安装方式

#### 方式一：发给桌面 AI Agent 一句话自动安装（推荐 · WorkBuddy / Claude Code / Codex / Cursor）

```text
请帮我在 GitHub 找到开源项目 magicjacky/chatdigest 并安装好技能。
```

#### 方式二：一行命令安装（`npx skills`）

```bash
npx skills add https://github.com/magicjacky/chatdigest --skill chatdigest
```

#### 方式三：WorkBuddy 技能市场一键安装

本仓库已内置 WorkBuddy 原生中文配置（`SKILL.md` 中文元数据、`workbuddy.json` 与 `_icon.svg`）。在 WorkBuddy 技能市场审核上架后，搜索 **「微信群聊万条整理与核验」** 或 **`chatdigest`** 点击安装即可。

#### 方式四：手动放入技能目录（零第三方库，复制即用）

```bash
# WorkBuddy (Windows)
%USERPROFILE%\.workbuddy\skills\chatdigest

# Claude Code / Codex
~/.claude/skills/chatdigest
~/.codex/skills/chatdigest
```

### 突破微信 100 条转发上限（纯官方原生两步法，最高 3 万条）

1. **切百条小卡片**：在电脑微信打开目标大群，右键起始消息点「多选」，滚轮滑屏点击亮起的「选择到这里」勾满 100 条，点「合并转发」发给自己的**「文件传输助手」**（重复几包攒出一列小卡片）。
2. **二次合并直发 Agent**：新建一个独立的「群聊整理」对话窗口；回到「文件传输助手」多选这列小卡片，再次点击底部「合并转发」→ **「其他应用 → 腾讯 WorkBuddy」**（1 张大卡可装 100 张小卡即 10,000 条，单次最多挂 3 张大卡即 **30,000 条**；不满 100 条的小群直接一步手机/电脑转发即可）。
3. **选免费闪电模型跑完 0 积分**：勾选 `微信群聊万条整理与核验` 技能，模型切换为免费的 `Hy4 flash` 或 `DeepSeek-V4.1-Flash`，发送对应场景指令：

```text
# 场景 1：训练营 / 行业社群干货与商业情报沉淀
用微信群聊万条整理与核验技能，帮我整理这份训练营群聊记录：
提炼关键数字速览、重点人物分享与战绩卡、核心玩法与项目地图、值得跟进的机会信号、核心事件时间线、高频答疑 Q&A，以及群里发过的所有飞书文档、表单和回放链接。
所有结论与数字都要带原话编号并核对无误，最后导出带三维星图与动态分流图的离线 HTML 审阅台和 Markdown 笔记。

# 场景 2：客户项目群 + 合同文档核查超纲与隐性风控
用微信群聊万条整理与核验技能，结合我上传的合同文档核查这份客户群聊天记录：
1、逐条标出「合同内应做」「口头新增超纲」「待确认」，附合同条款与原话编号，重点排查表面免费小改动背后的工期或验收隐性风控；
2、整理双方承诺兑现与逾期情况；
3、找出客户态度降温或推脱的原话断点，给出不超过 3 句、不靠降价的直接可发回复；
4、汇总双方人员分工职责表，导出离线 HTML 审阅台。

# 场景 3：班级家长群手机离线作业打卡台账
用微信群聊万条整理与核验技能，帮我整理这份家长群聊天记录：
把刷屏的「收到」和重复的接龙过程折叠掉，按学科和截止时间整理成离线可打勾的作业清单，把明天要带的学具物品、官方缴费链接和最终接龙状态单独列出来。
```

---

## 核心工程架构

| 模块 | 文件路径 | 核心职责与确定性保障 |
|---|---|---|
| **统一单入口 CLI** | `chatdigest.py`<br>`engine/__init__.py` | 纯 Python 3.9+ 标准库实现 `doctor` / `ingest` / `verify` / `export` 四步闭环，内网与无 pip 环境开箱即用 |
| **多层解包与降噪分片器** | `engine/parser.py` | 递归解包嵌套 ZIP/TXT/MD/XML/JSON，修复 CP437 乱码，安全提取附件至 `extracted_media/`，指纹去重、跨周 `checkpoint.json` 续读与连续刷屏折叠分片 |
| **防编造原话核验门禁** | `engine/verifier.py`<br>`assets/digest.schema.json` | 强制核验 `evidence_ids` 存在性、发言人防张冠李戴、逐字引文首尾一致性、关键数字接地与原始 URL 安全协议白名单 |
| **三维星图与原话审阅台** | `engine/renderer.py`<br>`assets/workbench_template.html`<br>`assets/three.min.js` | 内联 Three.js 三维人物星系、动态 SVG 提纯棱镜、全群话题脉络全景、真实微信气泡切片剧场、`<dialog>` 原话前后文抽屉与 Obsidian Markdown 双产出 |

---

## 三大高频场景适配

| 场景模式 | 默认主题气质 | 专属结构化卡片与交互组件 |
|---|---|---|
| **`camp`（训练营 / 行业社群）** | 星曜深空翠青（支持一键切昼光） | 全群脉络光谱 + 微信原话剧场 + 关键数字卡 + 重点人物三列战绩卡 + 左彩边玩法地图 + 机会信号雷达 + 高频答疑 Q&A |
| **`client`（客户 / 合同风控）** | 深海蓝昼光精读（支持切深空） | 合同内/口头超纲/待确认三色核对表 + 工期顺延隐性风控红框预警 + 承诺勾选追踪 + 降温断点诊断与一键复制回复 |
| **`parent`（家长群作业通知）** | 暖橙家校台账（适配 390px 手机竖屏） | 必带学具与缴费通知置顶 + 重复接龙自动去重 + 分科作业打卡清单（SVG 动态环形进度 + `localStorage` 本地保存） |

---

## 命令行与质量门禁

```bash
# 0. 1 秒纯标准库环境体检
python chatdigest.py doctor

# 1. 递归解包多层合并卡片、修复乱码、折叠刷屏分片并记录续读锚点
python chatdigest.py ingest "聊天记录_20261127.zip" --work "./work" --group-name "第8期实战营"

# 2. 运行程序化防编造门禁（拦截空引用、串发言人、篡改原话、伪造链接）
python chatdigest.py verify "./work/digest.json" --work "./work"

# 3. 导出单文件离线三维 HTML 审阅台 + Obsidian 总结与原文归档
python chatdigest.py export "./work/digest.json" --work "./work" --out "./output" --portable
```

---

## 仓库结构

```text
chatdigest/
├─ chatdigest.py                 # 统一单入口 CLI（纯 Python 3.9+ 标准库）
├─ SKILL.md                      # Agent Skill 主规范与 WorkBuddy 中文元数据（v2.0）
├─ workbuddy.json                # WorkBuddy 技能市场展示配置与三场景示例指令
├─ _icon.svg                     # 技能专属矢量图标
├─ LICENSE                       # PolyForm Noncommercial License 1.0.0
├─ engine/
│  ├─ __init__.py                # 版本标识（2.0.0）
│  ├─ parser.py                  # 多层 ZIP/TXT/MD/XML/JSON 解包、乱码修复、去重降噪与分片引擎
│  ├─ verifier.py                # 防编造原话编号、发言人、引文与 URL 白名单核验器
│  └─ renderer.py                # 单文件离线 HTML 审阅台与 Obsidian Markdown 导出器
├─ assets/
│  ├─ digest.schema.json         # 三场景 + 脉络全景 + 原话切片结构化 JSON Schema
│  ├─ three.min.js               # 内置单文件 Three.js 离线三维引擎（零外链 CDN）
│  └─ workbench_template.html    # 3D 星系 + 动态 SVG 棱镜 + 微信原话剧场离线工作台模板
└─ references/
   └─ scene-playbooks.md         # 训练营 / 客户合同 / 家长群分片提炼与防幻觉细则
```

> **WorkBuddy 开放平台打包说明**：提交至 WorkBuddy 技能市场的压缩包严格遵循两级目录规范（不包含 `docs/images/`），打包体积约 **230 KB**（未压缩 < 0.85 MB），纯标准库零外部依赖。

---

## 常见问题

**Q：需要读取微信本地加密数据库或安装第三方插件吗？会不会有封号风险？**
完全不需要。本技能只解析微信客户端官方自带的「多选 → 合并转发 → 转发到其他应用」生成的标准压缩包（同样兼容开源合规桥接工具 `freestylefly/WeChatBridge` 导出的文件），零触碰微信底层目录。

**Q：处理几千条群聊为什么不开启 `computer-use` 自动滚屏采集？**
实测视觉识别自动滚屏每采 100 条需反复截屏约半小时且消耗数百积分，还极易滚过 100 条边界变灰；手动借「文件传输助手」二次合并两三分钟即可转完上千条，配合 `Hy4 flash` 等免费模型全程 **0 积分**。

**Q：群里的长语音和图片附件怎么处理？**
压缩包内的图片和文件会自动安全提取至 `extracted_media/` 并绑定对应 `#Mxxxx` 编号供按需读图核对；未转文字的微信语音在转发包中仅保留占位名，建议重要长语音在转发前先在微信内点一下「转文字」。

---

## 许可协议

本项目采用 **[PolyForm Noncommercial License 1.0.0](LICENSE)** 协议开源：

- 个人日常群聊整理、学习复盘、内部项目管理自用、家长辅导核对及非盈利研究交流**永久免费使用与分享**。
- 未经作者（丰泽AI）书面授权，**禁止任何商业用途与倒卖**（包括售卖技能包、网盘引流倒卖、打包进付费课程/训练营/付费社群、企业商业化部署或套壳收费服务）。
