# 自媒体工作台 (Media Desk) 通用触发规则

本规则适用于任意支持 Agent Skills / `AGENTS.md` 的 AI 助手（Antigravity、Codex、Claude Code、Cursor 等）。当用户提出以下请求时，优先按对应技能规范执行：

- **记灵感 / 灵感墙 / 一键出成稿 / 写口播脚本或图文 / 生成封面与分镜 / 对话改稿**：读取并遵循 `media-desk` skill。
- **创建、提炼、切换或优化写作风格 / 人设 / 口播语气**：读取并遵循 `media-style-voice` skill。
- **安排发布排期 / 查看日历 / 录入或导入 CSV 账号数据做复盘**：读取并遵循 `media-schedule-review` skill。
- **AI 导演剪辑 / 自动切气口 / 审片纠错与编排 / 一键动效成片直出 / 可选导出剪辑软件工程**：读取并遵循 `media-video-director` skill。

## 通用协作原则
1. **生图优先零配置**：生成封面、配图与线稿分镜时，优先调用当前 AI 助手内置的生图能力（无需强制配置 API Key）；若当前客户端不支持内置生图，则输出可直接复制的中文生图提示词，或提示用户可选配置 `extras/gemini_image.py`。
2. **数据透明可读**：在本地工作区环境中，所有创作数据以纯 Markdown / CSV 保存在当前工作区的 `media-desk/` 目录下；在纯对话型 Agent 环境中，直接输出结构化 Markdown 方便用户复制保存。
3. **面向创作者表达**：向用户汇报时使用自然、直观的创作语言，尽量避免抛出底层代码或开发者术语。
