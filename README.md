# 🎬 Media Desk — 开源跨 Agent 自媒体工作台

> **一句话发给你的 AI 助手即可安装并试跑**：记灵感 → 沉淀个人人设 → 一键生成 5 组标题 / 50 秒口播稿 / 分镜表 / 去 AI 味封面配图 → 排期与复盘 → 本地 AI 导演自动切气口并一键动效直出成片（也支持可选导出剪辑软件工程）。

**不绑定任何单一 AI 客户端！** 同时兼容 **豆包 / 扣子 / Antigravity / Codex / Claude Code / Cursor / Trae / ChatGPT / Kimi**。

---

## ⚡ 最简单用法：直接跟你的 AI 助手说一句「帮我安装并跑个例子」

无论你用的是 **豆包、Antigravity、Codex、Claude Code、Cursor 还是 Trae**：

1. 把本仓库链接 `https://github.com/wyx-eason/ai-media-desk`（或下载的压缩包 / `dist/media-desk-skill.zip`）丢给你的 AI 助手。
2. 直接发送这一句话：
   > **「帮我安装 https://github.com/wyx-eason/ai-media-desk 里的 Media Desk 自媒体工作台技能，然后用一个示例选题跑通一遍试试看（直接用你自带的画图功能生成封面和配图，不用 API Key）。」**

仓库根目录的 [AGENTS.md](AGENTS.md) 与技能内置的 `scripts/make_video.py` 支持**跨 Agent 自动安装与完整试跑**：AI 助手读到后会自动完成安装，并当场为你跑通一遍「记灵感 → 写标题/口播脚本/分镜 → 用内置生图出无乱码封面配图 → 自动配音加字幕合成可播放的竖屏成片 `demo_video.mp4`」的完整闭环！

> 💡 **关于生图与 API Key**：
> **默认完全不需要配置任何 API Key！** 强烈建议直接使用你当前 AI 助手**自带的生图能力**（如豆包、Antigravity、Codex、ChatGPT 等自带画图）。如果你确实想在命令行用 API Key 批量生图，我们也保留了可选脚本在 [extras/README.md](extras/README.md)。

---

## ✨ 两种使用层次（按需选择，不被环境劝退）

| 模式 | 你能用到什么 | 需要安装什么 | 适合谁 |
|---|---|---|---|
| **🌱 轻量创作版**<br>（零代码，1 分钟上手） | 灵感墙、个人风格库、5 组标题、45–55 秒口播脚本、分镜表、去 AI 味封面与配图、排期与数据复盘 | **零代码环境、零 API Key**<br>（任意支持 Skill 或对话的 AI 助手） | 所有内容创作者、短视频/图文新手、手机/网页党 |
| **🎬 完整自动化版**<br>（本地出片引擎） | 轻量版全部功能 + **本地可视化工作台** + **原片自动切气口** + **AI 导演审片纠错** + **一键动效成片直出** + **可选导出剪映多轨道工程** | Python 3.10+、FFmpeg、Node.js（动效直出需要） | 希望大幅省掉口播粗剪时间的创作者（Windows 开箱体验最佳，兼顾 macOS） |

---

## 🚀 各平台手动安装速查（如果不想让 AI 自动装）

### 1. 通用命令行一键安装（标准 Agent Skills 生态）
本仓库遵循开放标准，顶层自带 `skills/` 目录，支持直接通过 `skills` CLI 或自带脚本安装：

```bash
# 方式 A：使用 Agent Skills 通用 CLI（适用于 Codex / Claude Code / Cursor 等）
npx skills add wyx-eason/ai-media-desk

# 方式 B：使用仓库自带跨 Agent 安装脚本（支持自动探测 Antigravity / Codex / Claude / 豆包）
python install_skills.py --target auto
```
- **Windows 双击安装**：直接双击项目根目录的 `一键安装技能.bat`。

### 2. 豆包 / 扣子 / Claude 等支持「上传 Skill ZIP」或「智能体指令」的平台
- **支持上传 Skill 压缩包的入口**：直接上传发行包 `dist/media-desk-skill.zip`（运行 `python build_release.py` 可随时重新生成，仅约 10KB）。
- **豆包网页版 / 手机端自定义智能体 / GPTs / Kimi**：全选复制 [prompts/standalone-agent-prompt.md](prompts/standalone-agent-prompt.md) 粘贴到「人设与回复逻辑」，开启自带画图功能即可。
- 更多客户端细节见 [prompts/cross-agent-install-guide.md](prompts/cross-agent-install-guide.md)。

---

## 🎬 开启完整自动化版（本地 AI 导演 + 自动切气口 + 一键出片）

#### 第 1 步：一键环境体检（缺啥提示啥）
- Windows：直接双击 `环境体检.bat`
- 命令行通用：`python engine/doctor.py`

按提示补齐本地依赖（已全部提供国内高速镜像）：
```bash
# 1. 语音识别与核心依赖
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt

# 2. FFmpeg（Windows 一行命令，装完重启终端）
winget install Gyan.FFmpeg
# macOS：brew install ffmpeg

# 3. 如需一键动效成片直出，安装 Node.js (LTS) 后执行：
cd remotion-studio
npm install --registry=https://registry.npmmirror.com
cd ..
```

#### 第 2 步：启动本地可视化工作台
- Windows：双击 `启动工作台.bat`（自动打开 `http://localhost:8765`，不用时双击 `停止工作台.bat`）
- macOS / Linux：`./start_dashboard.sh`

#### 第 3 步：跑通一条 50 秒口播视频
1. 让 AI 助手根据灵感生成成稿和配图，把录好的原片重命名为 `raw.mp4` 放入 `media-desk/drafts/<项目名>/`。
2. 对 AI 助手说：`帮我把最新草稿的 raw.mp4 做成 AI 导演时间轴，审片纠错后一键直出动效成片`。
3. **同一份导演编排，两种出口任选**：
   - **主出口（一键动效直出）**：自动加开场 Hook、重点词高亮弹跳字幕、景别推拉与手绘配图弹窗，直接产出 `final_remotion.mp4`。
   - **可选出口（导出剪辑软件多轨道工程）**：如需继续加美颜、滤镜或热门 BGM，可在工作台一键导出为剪映专业版多轨道草稿（**Windows 默认严格跳过 C 盘，自动探测 D/E 盘并在本地留备份，绝不撑爆系统盘**）。

---

## 📋 常见踩坑 FAQ

1. **国内首次运行语音识别下载模型慢/连不上？**
   - 代码已内置国内镜像 `HF_ENDPOINT=https://hf-mirror.com`，首次会自动缓存约 140MB 的 `base` 模型，之后永久离线运行。也可在工作台「环境体检与设置」切换到 `tiny`（约 75MB）。
2. **导出剪映草稿时提示“禁止写入 C 盘”？**
   - 为避免视频缓存塞满 C 盘，Windows 下默认阻止写入 C 盘。请在剪映设置中把草稿路径改到 D/E 盘（如 `D:\JianyingPro Drafts`），并在工作台设置页填入即可。未配置时也会安全备份到草稿目录的 `jianying_draft/` 中。
3. **不想装 Node.js / Python，只想要写稿、分镜和封面可以吗？**
   - 完全可以！直接使用上面的 **🌱 轻量创作版**，零环境安装，手机和网页都能用。

---

## 🗂️ 仓库目录一览

```text
media-desk/
├── AGENTS.md                        # 跨 Agent 自动安装与首跑协议
├── skills/                          # 符合 Agent Skills 开放标准的 4 套顶层技能（支持 npx skills add）
│   ├── media-desk/                  # 灵感墙 + 一键成稿 + 去 AI 味视觉物料
│   ├── media-style-voice/           # 个人写作人设与风格库
│   ├── media-schedule-review/       # 发布排期 + CSV/截图数据复盘
│   └── media-video-director/        # AI 导演审片 + 动效直出 / 可选工程导出
├── plugin/                          # Antigravity 原生插件清单与资源
├── prompts/                         # 豆包 / 扣子 / GPTs 单文件提示词与跨平台指引
├── dist/                            # 一键打包生成的通用单包 Skill ZIP & 插件 ZIP
├── engine/                          # 本地引擎（doctor 体检 / config 探测 / 粗剪 / 看板服务）
├── ui/                              # 本地可视化工作台页面 (dashboard.html)
├── remotion-studio/                 # 竖屏口播动效 & 杂志感封面渲染模板
├── templates/                       # 干净的工作区空模板（首次运行自动初始化）
├── extras/                          # 可选增强：独立 API Key 生图脚本（大多数人不需要）
├── install_skills.py                # 跨 Agent 一键安装脚本
├── build_release.py                 # 发行 ZIP 打包脚本
└── 一键安装技能.bat / 环境体检.bat / 启动工作台.bat / 停止工作台.bat
```

---

## 📸 3 秒可截图收藏清单

- **一句话自动装（推荐）**：把仓库或 `media-desk-skill.zip` 发给你的 AI 助手（豆包 / Antigravity / Codex / Claude / Cursor）→ 说「帮我安装 Media Desk 技能并跑个例子试试」。
- **零安装网页/手机党**：复制 `prompts/standalone-agent-prompt.md` → 贴进豆包 / 扣子 / GPTs 人设框 → 开自带画图直接用。
- **本地自动切气口 & 一键出片**：双击 `环境体检.bat` 补齐缺失项 → 双击 `启动工作台.bat` 打开 `http://localhost:8765`。

## 📄 开源协议

[MIT License](LICENSE)
