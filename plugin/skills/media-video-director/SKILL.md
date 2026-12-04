---
name: media-video-director
description: AI 视频导演工作流 V2（非破坏性多轨时间轴 + 交互式分镜板门控 + Remotion 透明贴片与 UI 音效 + 剪映 5.9 无损多轨直出）：支持多条实拍口播词级双档粗剪、先看分镜样图并一键切换视觉风格、渲染 ProRes 4444 透明动效贴片，以及 1 秒导出无损剪映多轨草稿或整片直出。
---

# AI 视频导演工作流 V2（非破坏性时间轴 → 分镜门控 → 透明贴片 → 无损剪映/直出）

当用户拍好实拍口播原片（`footage/a-roll/` 多条素材，或单条 `raw.mp4`）与录屏/实拍 B-roll（`footage/b-roll/`），希望自动去口误留呼吸、先在分镜板审片选风格、加上高清局部放大录屏动效与 UI 音效，并 1 秒无损导出剪映 5.9 多轨草稿（或直接渲染成片）时，遵循以下步骤。

## 前置检查与环境自适应

1. 运行环境体检确认可用能力层级：`python engine/doctor.py`
   - **完整本地工作区（存在 `engine/roughcut.py`）**：优先走下方 **V2 标准 5 步非破坏性导演流**。
   - **云端沙盒或无 Node/Remotion 极简环境**：透明贴片 `engine/overlay_render.py` 会自动走 Pillow + FFmpeg ProRes 4444 兜底；整片直出仍兼容 `skills/media-desk/scripts/make_video.py`。

## V2 标准 5 步非破坏性导演流

### 第 1 步：词级双档非破坏性粗剪 + 生成交互分镜板（Roughcut）

将一条或多条口播原片放入 `media-desk/drafts/<slug>/footage/a-roll/`（兼容根目录 `raw.mp4`），录屏截图或实拍空镜放入 `footage/b-roll/`，运行：

```bash
python engine/roughcut.py --draft <slug> --pacing natural --style studio-light
```

- `--pacing natural`（默认·自然呼吸档）：保留 `0.25–0.42s` 自然停顿，重点切除长卡壳、纯废词与相邻口误重说（NG）。需要高密度快节奏时传 `--pacing tight`。
- `--style`：内置 `studio-light`（悬浮浅灰工作室风）与 `minimal-dark`（极简暗黑科技风），可随时切换。

本步**不破坏原片、不耗时烘焙 `jumpcut.mp4`**，直接产出：
- `transcript_words.json`（词级时间戳与删段记录）
- `director_timeline.json`（V2 五轨唯一事实源）
- `style_contract.md`（本期视觉预设 + 动效物理合同 + 负面禁用清单）
- `assets/sfx/*.wav`（10 个内置无版权 UI 交互音效）
- `storyboard.html`（离线可双击打开的交互式分镜门控板）

### 第 2 步：AI 导演审校与分镜门控（先看样图，再渲染）

1. 读取 `director_timeline.json`、`transcript_words.json` 与 `script.md`，以视频导演视角审校：
   - 核对被自动剔除的 `removed_before` 是否有误删，修正字幕同音错字，仅为高价值词添加 `highlight`。
   - 为录屏或重点段落编排 `tracks.overlay` 透明贴片（严格遵循 `style_contract.md` 中的**预备 → 回弹 → 停稳**物理曲线与负面禁用清单），实行 **“固定模板保效率 + AGY 现场特调保惊艳”** 双轨策略：
     - **高频标品（固定 Remotion 组件，改参数秒出）**：
       - `ScreenFocusCard`：录屏局部悬浮放大（必填 `focusBox: {x,y,w,h}` 与 `zoomTo`，严禁小字全屏录屏）
       - `DocHighlightCard`：macOS 文档窗 + 荧光笔划线导读
       - `SplitCompareCard`：前后/效率双卡对比
     - **一次性创意炸场镜头（AGY 现场 Vibe Coding 特调）**：
       - `CustomVibeScene`：当开场或高潮需要独一无二的 3D/概念/隐喻动效时，直接在草稿目录编写 `assets/scenes/<id>.tsx`（导出 `CustomVibeScene` 组件），在 `tracks.overlay` 中填写 `component: "CustomVibeScene"` 与 `props.sceneFile: "assets/scenes/<id>.tsx"`，运行 `overlay_render.py` 即可自动渲染为 3–5 秒 ProRes 4444 透明 `.mov` 并自动还原槽位。
     - **外部创意片段直挂**：`ExternalClip`（直接挂载 OpenMotion / 其他工具生成的 3–5 秒 `.mov`/`.mp4` 到轨道）。
2. 提示用户双击打开 `media-desk/drafts/<slug>/storyboard.html`：
   - 逐段点击试听原声与被删口误；
   - 预览右侧动效样图与绑定 UI 音效；
   - 在右上角实时切换 `studio-light` ↔ `minimal-dark` 对比观感。
3. 若用户决定换风格，执行一键切换并刷新分镜板：

```bash
python engine/timeline.py --draft <slug> --action switch-style --style minimal-dark
python engine/storyboard.py --draft <slug>
```

### 第 3 步：渲染 3–5 秒透明通道动效贴片（无独显极速策略）

仅将确认好的短动效贴片渲染为带 Alpha 透明通道的 QuickTime ProRes 4444 `.mov`（`assets/overlays/*.mov`），**避免 CPU 漫长渲染长实拍视频**：

```bash
python engine/overlay_render.py --draft <slug>
```

### 第 4 步：1 秒无损直出剪映 5.9 多轨草稿（推荐主出口）

```bash
python engine/jianying_draft.py --draft <slug>
# 若已在剪映 5.9 建立个人美颜/调色模板草稿（如 MediaDesk_Master）：
python engine/jianying_draft.py --draft <slug> --template MediaDesk_Master
```

导出结果包含完整五轨且 **100% 非破坏性**：
- `main_aroll`：直接 `source_timerange` 切片多条原始 A-roll（可在剪映中随时拖长边缘拉回气口）
- `broll_pip_*`：视频/图片 B-roll 画中画轨
- `overlay_alpha_*`：透明通道弹簧动效贴片轨
- `hook_title` + `captions`：开场大字与高亮字幕轨
- `audio_sfx_*` / `audio_bgm`：自动对齐贴片节点的 UI 交互音效与 BGM 轨
- **Windows 系统盘保护**：默认严格禁止写入 C 盘，自动写入非 C 盘剪映草稿目录并在 `media-desk/drafts/<slug>/jianying_draft/<slug>` 留存备份。

### 兼容出口：旧版整片直出（TalkingHead / 沙盒兜底）

如需不经剪映直接渲染整条 MP4 成片，仍保留 V1 命令兼容：

```bash
python engine/remotion_edit.py --draft <slug> --source raw.mp4 --action prepare
python engine/remotion_edit.py --draft <slug> --action render-only
```
