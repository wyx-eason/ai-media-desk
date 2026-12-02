---
name: media-video-director
description: AI 视频导演工作流（统一导演时间轴 + 一键动效成片直出 / 可选剪辑软件工程导出）：结合本地 faster-whisper 语音识别与 FFmpeg 音画同步切气口，在对话中完成审片纠错、重点高亮、景别推拉与配图弹窗编排，支持直接渲染动效成片或按需导出多轨道剪辑工程。
---

# AI 视频导演工作流（统一编排 → 一键直出 / 可选工程导出）

当用户拍好口播原片（`raw.mp4`），希望自动切气口、纠错字幕、编排景别推拉与配图弹窗，并一键输出成片（或按需导出为剪辑软件工程继续精修）时，遵循以下步骤。

## 前置检查与环境自适应（沙盒零依赖兜底 + 完整本地引擎）

先判断当前环境，**确保在任何 Agent（含豆包/扣子/Claude/Codex 沙盒）都能真正产出可播放的 MP4 成片**：

- **场景 A（云端/桌面 Agent 沙盒，或本机未安装 Node.js / Remotion）**：
  - 直接使用技能自带的 **1:1 精装导演渲染器 `scripts/make_video.py`**（仅依赖 Python + Pillow + FFmpeg，与 Remotion 共用同一份 `remotion_props.json`）：
    1. 生成导演单：`python scripts/make_video.py --dir <草稿目录> --action prepare`（有 `raw.mp4` 自动切气口，无则自动生成配音样片；如 Agent 自带 TTS，可传 `--audio voice.mp3`）
    2. 按下方第 2 步亲自审校编辑 `remotion_props.json`（纠错、金黄高亮词、B-roll 弹窗、片尾收藏卡、封面大字）
    3. 1:1 精装渲染成片 + 杂志感封面：`python scripts/make_video.py --dir <草稿目录> --action render --out final_video.mp4`
- **场景 B（完整本地工作区，存在 `engine/remotion_edit.py` 且已拍好 `raw.mp4`）**：
  1. 确认目标草稿目录 `media-desk/drafts/<slug>/` 下存在原片（默认为 `raw.mp4`）。
  2. 如为首次运行本地剪辑，先执行环境体检确认依赖已就绪：`python engine/doctor.py`。
  3. 确认存在 `engine/remotion_edit.py`；若需要直接渲染动效成片，需确保 `remotion-studio/node_modules` 已安装，按下方标准 4 步导演流程执行。

## 标准 4 步导演流程

### 第 1 步：语音听写与音画同步切气口（Prepare）

运行命令，提取语音时间戳、同步删去长静音气口、生成 `jumpcut.mp4` 与初版统一导演时间轴：

```bash
python engine/remotion_edit.py --draft <slug> --source raw.mp4 --action prepare
```

这一步会产出：
- `media-desk/drafts/<slug>/jumpcut.mp4`（已音画同步切气口、规范为 1080×1920 30fps）
- `media-desk/drafts/<slug>/remotion_props.json`（统一 AI 导演时间轴，所有出片方式共用同一份编排）

> 注：如果省略 `--draft`，脚本会自动选取最近修改的草稿目录。国内网络环境下默认已自动启用 HuggingFace 镜像源，首次运行会自动下载语音识别模型。

### 第 2 步：AI 导演审片与编排（核心）

读取以下文件，以**视频导演**视角亲自审校并直接编辑 `media-desk/drafts/<slug>/remotion_props.json`：
1. 读取 `media-desk/drafts/<slug>/remotion_props.json`
2. 对照 `media-desk/drafts/<slug>/script.md`（核对专有名词与段落逻辑）
3. 检查 `media-desk/drafts/<slug>/assets/` 下的配图（如 `broll-1-*.jpg`、`broll-2-*.jpg`、`visual-*.png`）

导演审校清单：
- **字幕纠错与精简**：修正语音识别的同音错别字，合并过碎短句，让每屏字幕自然好读。
- **开场 Hook 卡片**：精炼 `title`（10–20 字、一眼抓人）与 `badgeText`（简洁主题标签）。
- **重点词高亮**：仅为有核心信息量的句子设置 `highlight`（2–5 个关键词，不滥标）。
- **景别推拉节奏（`cuts`）**：每隔 6–10 秒或在观点转折处切换 `1.0 ↔ 1.09` 景别，消除呆板感。
- **B-roll 配图对齐（`brolls`）**：将每张配图的 `startFrame` 精准对齐到对应口播句，`durationFrames` 建议 90–120 帧（3–4 秒），写清贴合画面的 `label`，避免多张图卡重叠。

编辑完成后，将最新 `remotion_props.json` 同步写入 `remotion-studio/src/defaultProps.json`。

### 第 3 步：可视化预览与对话微调（可选）

如需在浏览器实时拖动时间轴检查画面节奏，可启动本地预览工作台：

```bash
python engine/remotion_edit.py --action studio
```

向用户用通俗语言汇报导演编排要点（例如：纠正了哪几个错字、配图分别放在第几秒、哪里做了推近）。用户提出任何调整（如“第二张配图提前 2 秒”“把某句字幕缩短”），直接修改 `remotion_props.json` 并同步到 `remotion-studio/src/defaultProps.json` 即可。

### 第 4 步：一键出片（主出口直出 / 可选二次精修导出）

两种出口共用同一份审校好的 `remotion_props.json`，**不会覆盖你的导演修改**：

#### 主出口：一键动效成片直出（推荐默认）

使用 `render-only` 保留所有导演审校结果，直接渲染 1080×1920 成片（不要重新运行 `--action render`，否则会重跑语音识别覆盖手改结果）：

```bash
python engine/remotion_edit.py --draft <slug> --action render-only
```

成片输出路径：`media-desk/drafts/<slug>/final_remotion.mp4`。

#### 可选出口：导出外部剪辑软件多轨道工程（如剪映专业版草稿）

仅当用户希望在专业剪辑软件中继续加美颜、滤镜、热门 BGM 或硬件加速导出时运行：

```bash
python engine/jianying_draft.py --draft <slug>
```

- **系统盘保护规则**：在 Windows 上，脚本会自动探测非 C 盘草稿目录（或读取 `config.json` / `JIANYING_DRAFTS_DIR`），**默认严格禁止写入 C 盘**，避免视频缓存撑爆系统盘；同时一定会在 `media-desk/drafts/<slug>/jianying_draft/<slug>` 保留本地工程备份。
- 如未自动探测到非 C 盘目录，提示用户在剪辑软件设置中将草稿位置改至 D 盘或 E 盘，再通过 `--jy-root "D:\JianyingPro Drafts"` 或在工作台网页设置中保存即可。
