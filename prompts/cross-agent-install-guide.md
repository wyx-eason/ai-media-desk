# 跨 Agent 安装与试跑指南

**Media Desk** 遵循开放的 Agent Skills 规范，无论你用哪款 AI 助手，最省心的方法都是**直接对它说一句安装指令，并让它顺手跑一个示例**。

---

## 方式 0（最推荐）：一句话让你的 AI 助手自动安装并试跑

把本仓库地址（或下载的 `dist/media-desk-skill.zip`）发给你的 AI 助手，直接发送：

> **「帮我安装 Media Desk 这个自媒体工作台技能，然后用一个示例选题跑通一遍试试看（直接用你自带的画图功能生成封面和配图，不用 API Key）。」**

支持直接对话安装的助手包括：**Antigravity、Codex、Claude Code、Cursor、Trae、豆包桌面/工作区模式**等。

---

## 各平台手动/备选安装入口

### 1. 豆包 / 扣子 (Coze) / ChatGPT / Kimi / 元宝
- **支持上传 Skill ZIP 的入口**：直接上传 `dist/media-desk-skill.zip`（里面已合并为标准单入口 `media-desk/SKILL.md` + `references/`），上传后直接说：“用 Media Desk 跑一个短视频示例试试”。
- **豆包工作区 / 桌面端本地目录**：运行 `python install_skills.py --target doubao`（同步到 `~/.doubao/skills/`），或将 `skills/` 下的 4 个文件夹复制到项目的 `.doubao/skills/` 目录。
- **豆包网页版 / 手机端自定义智能体 / GPTs**：打开 [standalone-agent-prompt.md](standalone-agent-prompt.md)，全选复制粘贴到「人设与回复逻辑」中，开启平台自带画图能力，直接发一句：“帮我用示例选题跑通一遍流程”。

### 2. Antigravity
- Windows 双击 `一键安装技能.bat`（或运行 `python install_skills.py --target antigravity`）。
- 也可直接解压发行包 `dist/media-desk-antigravity-plugin.zip` 到 `~/.gemini/config/plugins/`。

### 3. Codex / Cursor / Trae / OpenCode（标准 Agent Skills）
- **通用 CLI**：`npx skills add wyx-eason/ai-media-desk`
- **本地脚本**：`python install_skills.py --target agents`（安装到 `~/.agents/skills/`）
- **免安装项目级**：直接用客户端打开本仓库目录，会自动读取顶层 `AGENTS.md` 与 `skills/`。

### 4. Claude Code
- `python install_skills.py --target claude`（安装到 `~/.claude/skills/`），或使用 `npx skills add wyx-eason/ai-media-desk`。
