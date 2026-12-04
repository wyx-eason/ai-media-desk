# Media Desk 工作区与自动安装协议 (AGENTS.md)

本文件适用于所有 AI 助手（**豆包桌面/工作模式、Antigravity、Codex、Claude Code、Cursor、Trae、OpenCode、扣子等**）。

---

## 🤖 当用户说「帮我安装这个插件/技能，然后跑一个例子试一下」时，请按以下 2 步自动执行

### 第 1 步：自动安装技能（按你当前所处环境自适应）
1. **如果你有本地终端 / 文件写入权限**：
   - 优先执行仓库根目录的 `python install_skills.py --target auto`（或对应目标：`antigravity` / `agents` / `claude` / `doubao` / `all`）。
   - 如果不方便运行 Python，直接将仓库顶层 `skills/` 目录下的 4 个文件夹（`media-desk`、`media-style-voice`、`media-schedule-review`、`media-video-director`）复制到你所在客户端的技能目录（例如 `~/.gemini/config/plugins/media-desk/skills/`、`~/.agents/skills/`、`~/.claude/skills/` 或项目 `.doubao/skills/`）。
2. **如果你是纯对话 / 云端智能体（无本地文件系统）**：
   - 直接读取并遵循本仓库 `skills/` 下的 4 份 `SKILL.md`（或 `prompts/standalone-agent-prompt.md`），并回复用户“已加载 Media Desk 全部创作规则，直接开始试跑”。

### 第 2 步：立即跑通一个 1 分钟完整试跑 Demo（脚本 + 图片 + 可播放 MP4 成片，零 API Key）
安装/加载完成后，**不要停在“只写完稿子和画完图”**，直接用一个直观的示例选题（如：`普通人每天用 AI 省出 1 小时的 3 个小习惯`）帮用户跑通完整闭环：
1. **记入灵感墙**：生成 `IDEA-001`（若在本地工作区，写入 `media-desk/ideas.md`）。
2. **一键出成稿**：生成 5 组不同套路的候选标题 + 1 份 45–55 秒口播脚本（含 0–3 秒钩子与片尾 3 秒可截图清单卡）+ 分镜表。
3. **调用你自带的生图能力（零 API Key、纯画面无乱码）**：直接生成 1 张自然光生活感竖屏封面图 + 1 张手绘简笔画 B-roll 配图（提示词明确要求无文字，避免错字乱码）。
4. **必须按 AI 导演流程渲染出精装竖屏成片 `final_video.mp4` + 杂志感封面**：
   - 运行 `python skills/media-desk/scripts/make_video.py --dir <草稿目录> --action prepare` 生成 `remotion_props.json`（若你自带 TTS 配音，先生成 `voice.mp3` 再加 `--audio voice.mp3`）；
   - 亲自审校 `remotion_props.json`（精炼开场 Hook 标题、为关键句标 `highlight` 金黄高亮词、精准对齐 `brolls` 弹窗时机与标签、填好 `cover` 和片尾 3 秒 `endCard` 清单）；
   - 运行 `python skills/media-desk/scripts/make_video.py --dir <草稿目录> --action render --out final_video.mp4`，一次性产出带顶部进度条、开场 Hook 卡片、圆角 B-roll 弹窗、金黄高亮字幕和片尾收藏清单卡的 1080×1920 精装视频，以及 `cover_douyin.jpg` / `cover_xhs.jpg` 两张暖陶红杂志感封面！
5. **友好收尾**：简短汇报已产出的脚本、精装视频 `final_video.mp4` 与杂志感封面，并问用户：“这就是 Media Desk 完整版的效果！发我你的真实选题（或直接丢一段你录的 `raw.mp4`），咱们马上正式出片！”

---

## 技能路由（标准顶层 `skills/` 目录）

- **记灵感 / 一键出成稿 / 写口播脚本或图文 / 生成封面与分镜 / 对话改稿** → [skills/media-desk/SKILL.md](skills/media-desk/SKILL.md)
- **创建、提炼、切换或优化个人写作风格 / 人设** → [skills/media-style-voice/SKILL.md](skills/media-style-voice/SKILL.md)
- **安排发布排期 / 录入或导入 CSV 数据做复盘** → [skills/media-schedule-review/SKILL.md](skills/media-schedule-review/SKILL.md)
- **AI 导演审片剪辑 / 自动切气口 / 动效成片直出 / 可选导出剪辑工程** → [skills/media-video-director/SKILL.md](skills/media-video-director/SKILL.md)

## 常用本地引擎命令（完整版按需使用）

- 环境体检：`python engine/doctor.py`
- 启动可视化工作台：`python engine/dashboard_server.py`（访问 `http://localhost:8765`）
- 语音识别与切气口：`python engine/remotion_edit.py --draft <slug> --source raw.mp4 --action prepare`
- 按导演编排一键直出动效成片：`python engine/remotion_edit.py --draft <slug> --action render-only`
- 可选导出剪映多轨道工程：`python engine/jianying_draft.py --draft <slug>`（Windows 默认严格跳过 C 盘）

## 插件维护同步约定

- 本仓库维护技能时，以顶层 `skills/` 为单一数据源，修改后同步到 `plugin/skills/` 即可（如工作区 `.agents/plugins/media-desk` 已联接到本仓库 `plugin/`，则实时生效，无需重复拷贝到全局目录）。
