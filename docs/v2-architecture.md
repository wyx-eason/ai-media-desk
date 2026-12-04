# Media Desk V2 架构设计与改造蓝图

> **定位**：个人深度提效 × 开源零门槛分享（L0–L3 四级渐进式能力）
> **核心理念**：文件夹即工程（非破坏性多轨时间轴 `director_timeline.json`）+ 交互式 `storyboard.html` 门控 + 双动效透明贴片（Remotion 标品 / OpenMotion 创意）+ `pyJianYingDraft` 剪映 5.9 无损多轨直出

---

## 一、核心工程约束与原则

1. **无独显友好（CPU + 核显）**
   - 绝不用 Remotion CPU 渲染长实拍视频；长视频装配交给 **剪映 5.9（核显硬件加速）** 或 **FFmpeg（自动探测 `h264_qsv`/`h264_amf`，兜底 `libx264 -preset fast`）**。
   - Remotion / OpenMotion 仅渲染 **3–5 秒透明通道贴片（ProRes 4444 `.mov` / `yuva444p10le`）**，叠放到剪映或 FFmpeg 覆盖轨。
2. **零付费 API Key 优先**
   - 语音识别：`faster-whisper` 本地 CPU `int8` + `word_timestamps=True`。
   - 视觉理解（V2.1）：`PySceneDetect` 切镜头 + FFmpeg 三帧拼图，由当前对话 Agent 直接读图生成 `footage_index.json`（同时支持对标视频 `reference.mp4` 逆向风格提取）。
3. **非破坏性 & 文件夹即工程**
   - 原始实拍与录屏永不被覆盖，剪映草稿通过 `source_timerange` 切片引用原片，允许用户在剪映 5.9 中随时拉回被切掉的气口。
   - Windows 严格保持默认禁止向 C 盘写入剪映草稿（`allow_c_drive_drafts: False`），并始终在 `media-desk/drafts/<slug>/jianying_draft/` 留存备份。

---

## 二、标准草稿目录结构（V2）

```text
media-desk/drafts/<slug>/
├── footage/
│   ├── a-roll/              # 多条真人实拍口播原片（兼容旧版 raw.mp4）
│   └── b-roll/              # 实拍空镜 / 手机拍屏 / 电脑录屏
├── assets/
│   ├── overlays/            # Remotion / OpenMotion 渲染的 3-5s 透明 .mov 贴片
│   ├── sfx/                 # 稿件级自定义音效（默认复用内置 assets/sfx/）
│   └── ref_sheets/          # 关键帧拼图（V2.1）
├── transcript_words.json    # 词级时间戳转录与口误/静音候选
├── footage_index.json       # B-roll 镜头语义索引（V2.1）
├── style_contract.md        # 本期视觉预设 + 动效物理合同 + 负面禁用清单
├── director_timeline.json   # V2 唯一事实源（五轨非破坏性剪辑单）
├── remotion_props.json      # 向后兼容桥接文件（供旧版 TalkingHead / make_video.py 使用）
├── storyboard.html          # 零依赖交互式分镜门控板（试听原声 / 样图预览 / 换风格）
└── jianying_draft/          # 本地安全备份剪映多轨草稿
```

---

## 三、`director_timeline.json` Schema (v2.0)

```json
{
  "schema_version": "2.0",
  "slug": "example-slug",
  "title": "开场 Hook 标题",
  "badge_text": "实测秀",
  "visual_style": "studio-light",
  "pacing_mode": "natural",
  "canvas": { "width": 1080, "height": 1920, "fps": 30 },
  "duration_sec": 42.5,
  "tracks": {
    "a_roll": [
      {
        "id": "aroll-1",
        "source": "footage/a-roll/take1.mp4",
        "source_in": 1.25,
        "source_out": 6.80,
        "timeline_start": 0.0,
        "timeline_end": 5.55,
        "zoom": 1.0,
        "volume": 1.0,
        "text": "保留的口播台词",
        "removed_before": []
      }
    ],
    "b_roll": [
      {
        "id": "broll-1",
        "kind": "image",
        "source": "assets/broll-1.png",
        "timeline_start": 5.0,
        "duration": 3.5,
        "label": "核心图解",
        "volume": 0.0,
        "scale": 0.78,
        "pos_y": 0.18
      }
    ],
    "overlay": [
      {
        "id": "ov-1",
        "component": "ScreenFocusCard",
        "timeline_start": 8.0,
        "duration": 4.0,
        "style": "studio-light",
        "rendered_mov": "assets/overlays/ov-1.mov",
        "sfx": "whoosh",
        "props": {
          "mediaSrc": "footage/b-roll/demo_screen.png",
          "windowTitle": "storyboard.html",
          "badge": "局部聚焦",
          "caption": "1 秒生成无损剪映多轨草稿",
          "focusBox": { "x": 0.15, "y": 0.22, "w": 0.68, "h": 0.42 },
          "zoomTo": 1.45
        }
      }
    ],
    "captions": [
      {
        "id": "cap-1",
        "text": "核心亮点台词",
        "start": 0.2,
        "end": 2.4,
        "highlight": "核心亮点"
      }
    ],
    "audio": [
      {
        "id": "sfx-1",
        "role": "sfx",
        "source": "assets/sfx/whoosh.wav",
        "timeline_start": 8.0,
        "duration": 0.42,
        "volume": 0.65
      }
    ]
  }
}
```

---

## 四、视觉预设与动效物理合同

1. **内置两套主打视觉预设**（位于 `templates/visual-styles/`，初始化复制到 `media-desk/visual-styles/`）：
   - `studio-light`（悬浮浅灰工作室风）：浅灰柔和底板、高对比深炭字、圆角大投影悬浮卡片、活力金/蓝虚线聚焦框。
   - `minimal-dark`（极简暗黑科技风）：深曜石点阵底板、极简细描边圆角卡、暖琥珀/荧光青高亮强调。
2. **动效物理合同**：所有 Remotion 透明贴片统一执行 **预备（Anticipation）→ 弹簧回弹（Overshoot）→ 停稳（Settle）** 三段曲线，禁止匀速硬切。
3. **负面禁用清单**：禁止廉价 3D 塑料高光、禁止无意义持续晃动/旋转、禁止遮挡人物面部核心区、动效必须服务于台词语义。

---

## 五、四阶段里程碑

- **Milestone 1（V2.0 MVP — 已启动）**：`director_timeline.json` 内核 + 词级双档粗剪 + 交互式 `storyboard.html` + UI 音效库 + Remotion 三大透明贴片组件（`ScreenFocusCard` / `DocHighlightCard` / `SplitCompareCard`）+ `pyJianYingDraft` 剪映 5.9 无损多轨导出 + `doctor.py` 版本与核显自检。
- **Milestone 2（V2.1）**：零 Key `footage_indexer.py`（实拍 B-roll 索引 + 对标视频风格逆向）+ 剪映 5.9 个人模板模式 + `ffmpeg_render.py` 核显直出（`loudnorm` + BGM 闪避）。
- **Milestone 3（V2.2）**：接入 `nexu-io/openmotion` + 扩展视觉预设库 + 快照回退。
- **Milestone 4（V2.3）**：纯 Vlog（Type B）故事线模式 + Dashboard/README 更新 + 发行版 ZIP 打包。
