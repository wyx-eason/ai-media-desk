# Media Desk V3 动效物理合同与单风格一致性规范

本规范适用于所有 Remotion V3 横屏舞台组件（`EditorialStage16x9`、`EditorialVerticalWrap9x16`）、透明贴片组件以及自定义 Vibe Motion 场景。

## 1. 单视频单风格一致性合同（严禁混搭串色）
- 每条视频开始编排前，**必须且只能锁定一套视觉预设**（位于 `templates/visual-styles/*.json`）：
  - `editorial-paper`（硅基老友 · 纸墨编辑风）：仅允许 `paper` / `dark` 底色与 `circle_pip_stage` / `spotlight_doc` 镜头，**严禁混入 `forest` 或 `infographic_corner_pip`**。
  - `podcast-collage`（十字路口 · 播客拼贴风）：仅允许 `forest` / `dark` 底色与 `talking_full` / `infographic_corner_pip` 镜头，**严禁混入 `paper` 或 `circle_pip_stage`**。
  - `minimal-dark`（极简暗黑科技风）：适用于代码/终端录屏局部放大。
- 字幕默认采用**克制胶囊风（`restrained-pill`）**，禁用土味大黄字与无意义抖动花字。

## 2. 动效物理合同（拒绝生硬匀速）
- **预备（Anticipation, 3–5 帧）**：入场前微小蓄力或缩放起势。
- **回弹（Overshoot, Spring/GSAP 曲线）**：
  - Remotion Spring：`damping: 12–14, stiffness: 190–215, mass: 0.85–0.95`
  - GSAP / CSS 缓动：`power3.out`（位移滑入）与 `back.out(1.4)`（印章/道具弹出）
- **停稳（Settle）**：道具回弹停稳至少 6 帧后再触发荧光笔划线或局部聚焦放大。
- **声画节拍同步**：接入真实口播或 BGM 时，先运行 `engine/beat_sync.py` 提取停顿点（`pauses`）与重音点（`onsets`），将 Visual Beat 切镜与 UI 音效（`whoosh`/`pop`/`switch`/`marker`）吸附到自然气口或鼓点（`±0.25s` 内）。

## 3. 录屏清晰度与负面禁用清单
- 严禁把整块 1920×1080 桌面直接缩进小框；录屏演示必须局部聚焦放大。
- 禁用廉价 3D 塑料反光、彩虹渐变与无语义关联的持续晃动。
- 禁用遮挡口播人物眼睛/嘴部核心区的卡片。
