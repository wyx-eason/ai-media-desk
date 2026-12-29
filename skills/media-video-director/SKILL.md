---
name: media-video-director
description: AI 视频导演工作流 V3.1（非破坏性粗剪 → 音频优先与 beat_sync 气口对齐 → V3 单风格横竖双版渲染 → 本地 HTML 审片批注回流 → 剪映 11.x 无损多轨单向导出）。
---

# AI 视频导演工作流 V3.1

当用户拍好实拍口播原片（`footage/a-roll/` 多条素材，或单条 `raw.mp4`）与录屏/实拍 B-roll（`footage/b-roll/`），希望自动去口误留呼吸、按单一视觉风格高密度编排视觉节拍、输出 16:9 横屏 + 9:16 竖屏套壳成片（或导出剪映明文多轨草稿），并通过本地 HTML 审片器快速打点改片时，遵循以下步骤。

## 前置检查与跨工作区变量

1. 环境体检：`python engine/doctor.py`
2. 跨工作区运行：若在独立创作目录执行，设置 `MEDIA_DESK_WORKSPACE=<当前创作目录>`，并从 `MEDIA_DESK_ENGINE_DIR` 调用脚本。

---

## V3.1 标准 5 步闭环

### 第 1 步：词级非破坏性粗剪 + 人机快速复听（Roughcut）

将口播原片放入 `media-desk/drafts/<slug>/footage/a-roll/`（兼容根目录 `raw.mp4`），录屏或空镜放入 `footage/b-roll/`，运行：

```bash
python engine/roughcut.py --draft <slug> --pacing natural --style editorial-paper
```

- `--pacing natural`（默认·自然呼吸档）：保留 `0.25–0.42s` 自然停顿，切除长卡壳、纯废词与相邻口误重说（NG）。高密度快节奏传 `--pacing tight`。
- 建议创作者打开生成的 `storyboard.html` 快速听一遍被切掉的口误，确认无误删并标出需要重点强调的金句。

### 第 2 步：音频优先 + `beat_sync` 节拍对齐 → 生成 V3 舞台时间轴

运行统一桥接引擎，自动完成：**拼接保留的 A-roll 口播 → 响度统一与可选微调语速（音频优先）→ 提取真实气口与重音（`beat_sync.py`）→ 按锁定风格白名单生成 1.5–2.5s `beats` → 自动挂接 UI 音效与可选 BGM（`-22 dB` + 3 秒淡出）**：

```bash
python engine/editorial_bridge.py --draft <slug> --action prepare --style editorial-paper
# 如需微调语速或配 AI 生成的免版权 BGM：
python engine/editorial_bridge.py --draft <slug> --action prepare --style editorial-paper --speed 1.03 --bgm path/to/bgm.mp3
```

锁定单风格预设（严禁混搭串色，详见 `templates/visual-styles/*.json`）：
- `editorial-paper`（硅基老友 · 纸墨编辑风）
- `podcast-collage`（十字路口 · 播客拼贴风）
- `minimal-dark`（极简暗黑科技风）

产出 `editorial_timeline.json` 与 `audio_cues.json` 后，AI 导演应精修每个 Beat 的道具文案（精炼标题、准确匹配 `hero_card` / `calendar_flip` / `stamp_card` / `arrow_compare` / `thought_bubble` / `spotlight_doc` / `infographic_collage`），避免连续重复道具。

### 第 3 步：渲染 16:9 横屏 + 9:16 竖屏套壳成片（自动生成审片器）

```bash
python engine/editorial_bridge.py --draft <slug> --action render --wrap-vertical
```

- **默认严格走 Remotion 4**（`EditorialStage16x9` + `EditorialVerticalWrap9x16`），**禁止静默降级**，出错直接暴露便于修复（仅在用户显式指定 `--engine python` 时才走轻量 Python 渲染）。
- 渲染完成后**自动生成 `review.html` 离线审片批注器**。

### 第 4 步：AI 抽帧质检 + 创作者 HTML 审片回流闭环

1. **交付前自动质检（`media-critic`）**：
   ```bash
   python engine/editorial_bridge.py --draft <slug> --action validate --contact-sheet
   ```
   校验单风格白名单并输出 `_critic_contact_sheet.jpg`，对照 `templates/visual-styles/critic-rubric.md` 逐格看图验收，通过后再交付。
2. **创作者按帧打点批注（`review.html`）**：
   - 双击打开草稿目录下的 `review.html`（或单独运行 `python engine/review_player.py --draft <slug>`）；
   - 按 `Space` 暂停、点击画面标出位置、写一句人话修改意见；
   - 点击「**导出 `review_notes.json`**」或「**复制给 AI 的批量修改指令**」发回给 Agent，Agent 按时间码顺序逐条精准修改 `editorial_timeline.json` 并重渲。

### 第 5 步：可选 Route 1 出口 — 1 秒无损直出剪映多轨草稿

若创作者希望进剪映手动精修或套用个人美颜/调色模板，随时可从唯一事实源单向导出明文草稿（Windows 默认严格禁止写入 C 盘）：

```bash
# 如需透明通道 ProRes 4444 贴片叠加（ScreenFocusCard / DocHighlightCard / SplitCompareCard / CustomVibeScene）：
python engine/overlay_render.py --draft <slug>
# 导出剪映多轨草稿：
python engine/jianying_draft.py --draft <slug>
```
