"""Media Desk V3.1 — Offline HTML Video Review Annotator (`review.html`).

Inspired by modern AI editing review loops:
1. Opens locally in any browser (zero external CDN dependencies).
2. Plays the rendered MP4 alongside beat markers from `editorial_timeline.json`.
3. Pause at any frame (`Space`), optionally click the video to pin a `(x%, y%)`
   focal point, pick a category, and write a plain-language revision note.
4. Click `< Previous note` / `Next note >` or any note card to jump & pause at
   its exact timestamp.
5. One-click export `review_notes.json` OR copy a ready-to-paste batch revision
   prompt directly to the AI Agent (`@review_notes.json 按时间顺序逐条修改`).
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path
from typing import Any, Optional

if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import config

VIDEO_CANDIDATES = (
    "final_editorial_16x9.mp4",
    "final_16x9.mp4",
    "final_remotion.mp4",
    "final_editorial_9x16_wrap.mp4",
    "preview.mp4",
)


def _find_default_video(draft_dir: Path) -> Optional[Path]:
    for name in VIDEO_CANDIDATES:
        cand = draft_dir / name
        if cand.is_file():
            return cand
    mp4s = sorted(draft_dir.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
    return mp4s[0] if mp4s else None


def generate_review_html(
    draft_dir: Path,
    *,
    video_path: Optional[Path] = None,
    out_name: str = "review.html",
) -> Path:
    draft_dir = draft_dir.resolve()
    vid = video_path.resolve() if video_path else _find_default_video(draft_dir)
    if not vid or not vid.is_file():
        raise FileNotFoundError(f"在 {draft_dir} 中未找到可审片的 MP4 视频，请通过 --video 指定。")

    try:
        video_rel = vid.relative_to(draft_dir).as_posix()
    except ValueError:
        video_rel = vid.as_uri()

    beats: list[dict[str, Any]] = []
    visual_style = ""
    title = draft_dir.name
    fps = 30
    ed_path = draft_dir / "editorial_timeline.json"
    if ed_path.is_file():
        try:
            ed = json.loads(ed_path.read_text(encoding="utf-8"))
            beats = list(ed.get("beats", []))
            visual_style = str(ed.get("visual_style", ""))
            title = str(ed.get("title", draft_dir.name))
            fps = int(ed.get("fps", 30) or 30)
        except Exception:
            pass

    existing_notes: list[dict[str, Any]] = []
    notes_path = draft_dir / "review_notes.json"
    if notes_path.is_file():
        try:
            raw_notes = json.loads(notes_path.read_text(encoding="utf-8"))
            if isinstance(raw_notes, dict) and isinstance(raw_notes.get("notes"), list):
                existing_notes = raw_notes["notes"]
        except Exception:
            pass

    payload = {
        "draft": draft_dir.name,
        "title": title,
        "video": video_rel,
        "visualStyle": visual_style,
        "fps": fps,
        "beats": beats,
        "initialNotes": existing_notes,
    }
    safe_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    page_title = html.escape(f"Media Desk 审片批注器 · {title}")

    doc = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>{page_title}</title>
<style>
  :root {{
    --bg: #0D0E12;
    --panel: #15171E;
    --panel-alt: #1C1F28;
    --border: rgba(255, 255, 255, 0.09);
    --text: #F4F3EE;
    --muted: #9A9CA8;
    --accent: #E2B86B;
    --accent-soft: rgba(226, 184, 107, 0.16);
    --danger: #EF4444;
    --ok: #34D399;
    --radius: 14px;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--bg);
    color: var(--text);
    font-family: "PingFang SC", "Microsoft YaHei", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    min-height: 100vh;
    display: flex;
    flex-direction: column;
  }}
  header {{
    position: sticky;
    top: 0;
    z-index: 20;
    background: rgba(13, 14, 18, 0.9);
    backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--border);
    padding: 12px 22px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    flex-wrap: wrap;
  }}
  .head-left {{ display: flex; flex-direction: column; gap: 3px; }}
  .head-row {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }}
  .badge {{
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 700;
    background: var(--accent-soft);
    color: var(--accent);
  }}
  .title {{ font-size: 17px; font-weight: 700; }}
  .sub {{ font-size: 12px; color: var(--muted); }}
  .actions {{ display: flex; gap: 8px; flex-wrap: wrap; }}
  button {{
    cursor: pointer;
    border: 1px solid var(--border);
    background: var(--panel-alt);
    color: var(--text);
    padding: 8px 13px;
    border-radius: 10px;
    font-size: 13px;
    font-weight: 600;
    transition: all .15s ease;
  }}
  button:hover {{ border-color: rgba(226, 184, 107, 0.5); }}
  button.primary {{
    background: var(--accent);
    color: #14120E;
    border-color: transparent;
  }}
  button.primary:hover {{ filter: brightness(1.06); }}
  button.ghost {{ background: transparent; color: var(--muted); }}
  main {{
    display: grid;
    grid-template-columns: minmax(0, 1.55fr) minmax(320px, 0.95fr);
    gap: 18px;
    padding: 18px 22px 26px;
    flex: 1;
  }}
  @media (max-width: 980px) {{
    main {{ grid-template-columns: 1fr; }}
  }}
  .stage-card, .side-card {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}
  .video-wrap {{
    position: relative;
    background: #000;
    border-radius: 12px;
    overflow: hidden;
    aspect-ratio: 16 / 9;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  video {{
    width: 100%;
    height: 100%;
    object-fit: contain;
    display: block;
  }}
  .pin-layer {{
    position: absolute;
    inset: 0;
    cursor: crosshair;
  }}
  .pin-dot {{
    position: absolute;
    width: 24px;
    height: 24px;
    margin: -12px 0 0 -12px;
    border-radius: 50%;
    border: 2.5px solid var(--accent);
    background: rgba(226, 184, 107, 0.25);
    box-shadow: 0 0 0 4px rgba(226, 184, 107, 0.18);
    pointer-events: none;
    display: none;
  }}
  .controls-bar {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
    font-size: 13px;
  }}
  .tc {{
    font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
    font-size: 14px;
    font-weight: 700;
    color: var(--accent);
    background: var(--panel-alt);
    padding: 5px 10px;
    border-radius: 8px;
  }}
  .beat-pill {{
    font-size: 12px;
    color: var(--muted);
    background: var(--panel-alt);
    padding: 5px 10px;
    border-radius: 8px;
  }}
  .beat-strip {{
    position: relative;
    height: 24px;
    background: var(--panel-alt);
    border-radius: 8px;
    overflow: hidden;
    display: flex;
    border: 1px solid var(--border);
  }}
  .beat-seg {{
    height: 100%;
    border-right: 1px solid rgba(255,255,255,0.12);
    font-size: 10px;
    color: var(--muted);
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    white-space: nowrap;
    cursor: pointer;
    user-select: none;
  }}
  .beat-seg:hover {{ background: rgba(226, 184, 107, 0.16); color: var(--text); }}
  .beat-seg.active {{ background: rgba(226, 184, 107, 0.28); color: var(--accent); font-weight: 700; }}
  .composer {{
    background: var(--panel-alt);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }}
  .cats {{ display: flex; gap: 6px; flex-wrap: wrap; }}
  .cat-btn {{
    padding: 4px 10px;
    font-size: 12px;
    border-radius: 999px;
    background: transparent;
    color: var(--muted);
  }}
  .cat-btn.active {{
    background: var(--accent-soft);
    color: var(--accent);
    border-color: rgba(226, 184, 107, 0.45);
  }}
  textarea {{
    width: 100%;
    min-height: 70px;
    resize: vertical;
    background: #101218;
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 10px 12px;
    font-size: 13.5px;
    font-family: inherit;
    outline: none;
  }}
  textarea:focus {{ border-color: rgba(226, 184, 107, 0.6); }}
  .composer-foot {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
    font-size: 12px;
    color: var(--muted);
  }}
  .notes-head {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }}
  .notes-list {{
    display: flex;
    flex-direction: column;
    gap: 8px;
    overflow-y: auto;
    max-height: calc(100vh - 210px);
    padding-right: 4px;
  }}
  .note-item {{
    background: var(--panel-alt);
    border: 1px solid var(--border);
    border-radius: 11px;
    padding: 10px 12px;
    cursor: pointer;
    transition: border-color .15s ease, transform .12s ease;
  }}
  .note-item:hover {{ border-color: rgba(226, 184, 107, 0.45); }}
  .note-item.active {{ border-color: var(--accent); background: rgba(226, 184, 107, 0.08); }}
  .note-top {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 5px;
  }}
  .note-tc {{
    font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
    font-size: 12.5px;
    font-weight: 700;
    color: var(--accent);
  }}
  .note-tag {{
    font-size: 11px;
    padding: 2px 7px;
    border-radius: 999px;
    background: rgba(255,255,255,0.07);
    color: var(--muted);
  }}
  .note-text {{ font-size: 13.5px; line-height: 1.5; white-space: pre-wrap; }}
  .note-meta {{ font-size: 11px; color: var(--muted); margin-top: 6px; display: flex; justify-content: space-between; }}
  .del-btn {{
    padding: 2px 7px;
    font-size: 11px;
    color: #F87171;
    border-color: rgba(239, 68, 68, 0.25);
    background: rgba(239, 68, 68, 0.08);
  }}
  .toast {{
    position: fixed;
    right: 22px;
    bottom: 22px;
    background: #1E242E;
    border: 1px solid rgba(52, 211, 153, 0.45);
    color: var(--ok);
    padding: 10px 16px;
    border-radius: 10px;
    font-size: 13px;
    font-weight: 600;
    opacity: 0;
    pointer-events: none;
    transform: translateY(8px);
    transition: all .2s ease;
  }}
  .toast.show {{ opacity: 1; transform: translateY(0); }}
  .kbd {{
    font-family: ui-monospace, monospace;
    font-size: 11px;
    padding: 1px 5px;
    border-radius: 4px;
    border: 1px solid var(--border);
    background: #101218;
    color: var(--text);
  }}
</style>
</head>
<body>
<header>
  <div class="head-left">
    <div class="head-row">
      <span class="badge">Media Desk V3.1 · 审片流</span>
      <span class="title" id="hdrTitle"></span>
      <span class="sub" id="hdrStyle"></span>
    </div>
    <div class="sub">快捷键：<span class="kbd">Space</span> 播放/暂停 · <span class="kbd">←</span>/<span class="kbd">→</span> 微调 0.1s · <span class="kbd">N</span> 打点写意见 · 点击视频画面可标记坐标点</div>
  </div>
  <div class="actions">
    <button id="btnImport" class="ghost">导入 JSON</button>
    <input id="fileImport" type="file" accept="application/json" style="display:none" />
    <button id="btnExport">导出 review_notes.json</button>
    <button id="btnCopyPrompt" class="primary">复制给 AI 的批量修改指令</button>
  </div>
</header>

<main>
  <section class="stage-card">
    <div class="video-wrap">
      <video id="player" controls preload="metadata"></video>
      <div class="pin-layer" id="pinLayer" title="点击画面标记要修改的位置">
        <div class="pin-dot" id="pinDot"></div>
      </div>
    </div>

    <div class="controls-bar">
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
        <span class="tc" id="tcNow">00:00:00</span>
        <span class="beat-pill" id="beatNow">无节拍信息</span>
        <button id="btnStepBack">-0.1s</button>
        <button id="btnStepFwd">+0.1s</button>
        <button id="btnClearPin" class="ghost">清除标点</button>
      </div>
      <div style="display:flex;gap:6px;">
        <button id="btnPrevNote">&lt; 上一条意见</button>
        <button id="btnNextNote">下一条意见 &gt;</button>
      </div>
    </div>

    <div class="beat-strip" id="beatStrip" style="display:none"></div>

    <div class="composer">
      <div class="cats" id="catBar">
        <button class="cat-btn active" data-cat="道具/画面">道具/画面</button>
        <button class="cat-btn" data-cat="文字/排版">文字/排版</button>
        <button class="cat-btn" data-cat="节奏/切镜">节奏/切镜</button>
        <button class="cat-btn" data-cat="字幕/音频">字幕/音频</button>
        <button class="cat-btn" data-cat="风格/配色">风格/配色</button>
      </div>
      <textarea id="noteInput" placeholder="暂停在当前帧，直接写一句人话修改意见（例如：这里卡片字太大遮住头像了 / 这句换成对比卡片 / 切镜慢了半拍）… Ctrl+Enter 快速保存"></textarea>
      <div class="composer-foot">
        <span id="pinHint">未标记画面坐标（可选：直接点击上方视频画面标点）</span>
        <button id="btnAddNote" class="primary">在当前时间码添加意见</button>
      </div>
    </div>
  </section>

  <aside class="side-card">
    <div class="notes-head">
      <strong>审片意见清单（<span id="noteCount">0</span>）</strong>
      <button id="btnClearAll" class="ghost" style="padding:4px 9px;font-size:12px;">清空</button>
    </div>
    <div class="notes-list" id="notesList"></div>
  </aside>
</main>

<div class="toast" id="toast"></div>

<script id="reviewData" type="application/json">{safe_json}</script>
<script>
const DATA = JSON.parse(document.getElementById('reviewData').textContent);
const STORAGE_KEY = 'media_desk_review_v31::' + DATA.draft + '::' + DATA.video;
const FPS = DATA.fps || 30;

const player = document.getElementById('player');
const pinLayer = document.getElementById('pinLayer');
const pinDot = document.getElementById('pinDot');
const pinHint = document.getElementById('pinHint');
const tcNow = document.getElementById('tcNow');
const beatNow = document.getElementById('beatNow');
const beatStrip = document.getElementById('beatStrip');
const noteInput = document.getElementById('noteInput');
const notesList = document.getElementById('notesList');
const noteCount = document.getElementById('noteCount');
const toastEl = document.getElementById('toast');

document.getElementById('hdrTitle').textContent = DATA.title + ' (' + DATA.video + ')';
document.getElementById('hdrStyle').textContent = DATA.visualStyle ? ('锁定风格：' + DATA.visualStyle) : '';
player.src = DATA.video;

let notes = [];
let activeCategory = '道具/画面';
let activeNoteId = null;
let pendingPin = null;

function showToast(msg) {{
  toastEl.textContent = msg;
  toastEl.classList.add('show');
  setTimeout(() => toastEl.classList.remove('show'), 2200);
}}

function fmtTimecode(sec) {{
  sec = Math.max(0, Number(sec) || 0);
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  const f = Math.floor((sec - Math.floor(sec)) * FPS);
  return String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0') + ':' + String(f).padStart(2, '0');
}}

function findBeatAt(sec) {{
  for (let i = 0; i < DATA.beats.length; i++) {{
    const b = DATA.beats[i];
    if (sec >= Number(b.start) && sec < Number(b.end)) return {{ idx: i, beat: b }};
  }}
  return null;
}}

function loadNotes() {{
  try {{
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved) {{
      notes = JSON.parse(saved);
      return;
    }}
  }} catch (e) {{}}
  notes = Array.isArray(DATA.initialNotes) ? DATA.initialNotes.slice() : [];
}}

function saveNotes() {{
  notes.sort((a, b) => a.time_sec - b.time_sec);
  try {{ localStorage.setItem(STORAGE_KEY, JSON.stringify(notes)); }} catch (e) {{}}
  renderNotes();
}}

function renderBeatStrip() {{
  if (!DATA.beats || !DATA.beats.length) return;
  beatStrip.style.display = 'flex';
  const total = Math.max(...DATA.beats.map(b => Number(b.end) || 0), 1);
  beatStrip.innerHTML = '';
  DATA.beats.forEach((b, i) => {{
    const el = document.createElement('div');
    el.className = 'beat-seg';
    el.style.width = (((Number(b.end) - Number(b.start)) / total) * 100) + '%';
    el.textContent = (i + 1) + '·' + (b.prop || '');
    el.title = (b.id || ('beat-' + (i + 1))) + ' (' + fmtTimecode(b.start) + ' - ' + fmtTimecode(b.end) + ') ' + (b.caption || '');
    el.onclick = () => {{ player.currentTime = Number(b.start) + 0.05; player.pause(); }};
    beatStrip.appendChild(el);
  }});
}}

function updatePinUI() {{
  if (!pendingPin) {{
    pinDot.style.display = 'none';
    pinHint.textContent = '未标记画面坐标（可选：直接点击上方视频画面标点）';
  }} else {{
    pinDot.style.display = 'block';
    pinDot.style.left = pendingPin.x_pct + '%';
    pinDot.style.top = pendingPin.y_pct + '%';
    pinHint.textContent = '已标记画面位置：(' + pendingPin.x_pct + '%, ' + pendingPin.y_pct + '%)';
  }}
}}

function renderNotes() {{
  noteCount.textContent = String(notes.length);
  notesList.innerHTML = '';
  if (!notes.length) {{
    notesList.innerHTML = '<div class="sub" style="padding:18px 6px;text-align:center;">暂无修改意见。<br/>播放视频，按 Space 暂停后在左侧输入修改意见即可。</div>';
    return;
  }}
  notes.forEach((n, idx) => {{
    const div = document.createElement('div');
    div.className = 'note-item' + (n.id === activeNoteId ? ' active' : '');
    const pinTxt = n.point ? (' · 标点(' + n.point.x_pct + '%,' + n.point.y_pct + '%)') : '';
    const beatTxt = n.beat_id ? (' · ' + n.beat_id) : '';
    div.innerHTML =
      '<div class="note-top">' +
        '<div><span class="note-tc">#' + (idx + 1) + ' ' + n.timecode + '</span><span class="sub">' + beatTxt + '</span></div>' +
        '<span class="note-tag">' + (n.category || '意见') + '</span>' +
      '</div>' +
      '<div class="note-text"></div>' +
      '<div class="note-meta"><span>' + n.time_sec.toFixed(2) + 's' + pinTxt + '</span><button class="del-btn" data-del="' + n.id + '">删除</button></div>';
    div.querySelector('.note-text').textContent = n.comment;
    div.onclick = (e) => {{
      if (e.target && e.target.dataset && e.target.dataset.del) {{
        notes = notes.filter(x => x.id !== e.target.dataset.del);
        saveNotes();
        return;
      }}
      jumpToNote(n);
    }};
    notesList.appendChild(div);
  }});
}}

function jumpToNote(n) {{
  activeNoteId = n.id;
  player.currentTime = n.time_sec;
  player.pause();
  pendingPin = n.point ? Object.assign({{}}, n.point) : null;
  updatePinUI();
  renderNotes();
}}

function addNote() {{
  const comment = noteInput.value.trim();
  if (!comment) {{ showToast('请先输入修改意见'); noteInput.focus(); return; }}
  const t = Number(player.currentTime || 0);
  const found = findBeatAt(t);
  const item = {{
    id: 'note_' + Date.now() + '_' + Math.random().toString(36).slice(2, 6),
    time_sec: Number(t.toFixed(3)),
    timecode: fmtTimecode(t),
    beat_index: found ? found.idx : null,
    beat_id: found ? (found.beat.id || ('beat-' + String(found.idx + 1).padStart(2, '0'))) : '',
    category: activeCategory,
    point: pendingPin ? Object.assign({{}}, pendingPin) : null,
    comment,
  }};
  notes.push(item);
  activeNoteId = item.id;
  noteInput.value = '';
  pendingPin = null;
  updatePinUI();
  saveNotes();
  showToast('已添加 ' + item.timecode + ' 的修改意见');
}}

function buildExportPayload() {{
  return {{
    schema_version: '3.1',
    draft: DATA.draft,
    title: DATA.title,
    video: DATA.video,
    visual_style: DATA.visualStyle,
    notes: notes.slice().sort((a, b) => a.time_sec - b.time_sec),
  }};
}}

function buildAgentPrompt() {{
  const payload = buildExportPayload();
  const lines = [
    '请按时间顺序逐条修改草稿 `' + payload.draft + '`（视频 `' + payload.video + '`）的以下 ' + payload.notes.length + ' 条审片意见，改完对应 `editorial_timeline.json`（或组件）后重新渲染并自检：',
    '',
  ];
  payload.notes.forEach((n, i) => {{
    const beat = n.beat_id ? (' [' + n.beat_id + ']') : '';
    const pin = n.point ? (' (画面位置 ' + n.point.x_pct + '%, ' + n.point.y_pct + '%)') : '';
    lines.push((i + 1) + '. `' + n.timecode + '` (' + n.time_sec.toFixed(2) + 's)' + beat + ' 【' + n.category + '】' + pin + '：' + n.comment);
  }});
  return lines.join('\\n');
}}

player.addEventListener('timeupdate', () => {{
  const t = player.currentTime || 0;
  tcNow.textContent = fmtTimecode(t);
  const found = findBeatAt(t);
  if (found) {{
    beatNow.textContent = (found.beat.id || ('beat-' + (found.idx + 1))) + ' · ' + (found.beat.prop || '') + ' · ' + (found.beat.bg || '');
    Array.from(beatStrip.children).forEach((el, i) => el.classList.toggle('active', i === found.idx));
  }} else {{
    beatNow.textContent = '无节拍匹配';
  }}
}});

pinLayer.addEventListener('click', (e) => {{
  const rect = pinLayer.getBoundingClientRect();
  const x = Math.max(0, Math.min(100, ((e.clientX - rect.left) / rect.width) * 100));
  const y = Math.max(0, Math.min(100, ((e.clientY - rect.top) / rect.height) * 100));
  pendingPin = {{ x_pct: Number(x.toFixed(1)), y_pct: Number(y.toFixed(1)) }};
  player.pause();
  updatePinUI();
}});

document.getElementById('catBar').addEventListener('click', (e) => {{
  if (e.target && e.target.dataset && e.target.dataset.cat) {{
    activeCategory = e.target.dataset.cat;
    document.querySelectorAll('.cat-btn').forEach(b => b.classList.toggle('active', b === e.target));
  }}
}});

document.getElementById('btnAddNote').onclick = addNote;
document.getElementById('btnClearPin').onclick = () => {{ pendingPin = null; updatePinUI(); }};
document.getElementById('btnStepBack').onclick = () => {{ player.pause(); player.currentTime = Math.max(0, player.currentTime - 0.1); }};
document.getElementById('btnStepFwd').onclick = () => {{ player.pause(); player.currentTime = Math.min(player.duration || 9999, player.currentTime + 0.1); }};

document.getElementById('btnPrevNote').onclick = () => {{
  if (!notes.length) return;
  const idx = notes.findIndex(n => n.id === activeNoteId);
  const prev = idx > 0 ? notes[idx - 1] : notes[notes.length - 1];
  jumpToNote(prev);
}};
document.getElementById('btnNextNote').onclick = () => {{
  if (!notes.length) return;
  const idx = notes.findIndex(n => n.id === activeNoteId);
  const next = idx >= 0 && idx < notes.length - 1 ? notes[idx + 1] : notes[0];
  jumpToNote(next);
}};

document.getElementById('btnClearAll').onclick = () => {{
  if (!notes.length) return;
  if (confirm('确定清空当前视频的全部审片意见吗？')) {{
    notes = [];
    activeNoteId = null;
    saveNotes();
  }}
}};

document.getElementById('btnExport').onclick = () => {{
  const blob = new Blob([JSON.stringify(buildExportPayload(), null, 2)], {{ type: 'application/json' }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'review_notes.json';
  a.click();
  URL.revokeObjectURL(a.href);
  showToast('已导出 review_notes.json');
}};

document.getElementById('btnCopyPrompt').onclick = async () => {{
  if (!notes.length) {{ showToast('请先添加至少 1 条审片意见'); return; }}
  const txt = buildAgentPrompt();
  try {{
    await navigator.clipboard.writeText(txt);
    showToast('已复制 ' + notes.length + ' 条修改指令，直接粘贴给 AI 即可');
  }} catch (e) {{
    prompt('复制下方修改指令给 AI：', txt);
  }}
}};

document.getElementById('btnImport').onclick = () => document.getElementById('fileImport').click();
document.getElementById('fileImport').onchange = (e) => {{
  const f = e.target.files[0];
  if (!f) return;
  const reader = new FileReader();
  reader.onload = () => {{
    try {{
      const obj = JSON.parse(String(reader.result || '{{}}'));
      if (Array.isArray(obj.notes)) {{
        notes = obj.notes;
        saveNotes();
        showToast('已导入 ' + notes.length + ' 条审片意见');
      }}
    }} catch (err) {{ showToast('JSON 解析失败'); }}
  }};
  reader.readAsText(f);
}};

document.addEventListener('keydown', (e) => {{
  const inInput = document.activeElement === noteInput;
  if (inInput) {{
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {{ e.preventDefault(); addNote(); }}
    return;
  }}
  if (e.code === 'Space') {{ e.preventDefault(); player.paused ? player.play() : player.pause(); }}
  else if (e.key === 'ArrowLeft') {{ e.preventDefault(); player.pause(); player.currentTime = Math.max(0, player.currentTime - (e.shiftKey ? 1 : 0.1)); }}
  else if (e.key === 'ArrowRight') {{ e.preventDefault(); player.pause(); player.currentTime = Math.min(player.duration || 9999, player.currentTime + (e.shiftKey ? 1 : 0.1)); }}
  else if (e.key.toLowerCase() === 'n') {{ e.preventDefault(); player.pause(); noteInput.focus(); }}
  else if (e.key.toLowerCase() === 'j') {{ document.getElementById('btnNextNote').click(); }}
  else if (e.key.toLowerCase() === 'k') {{ document.getElementById('btnPrevNote').click(); }}
}});

loadNotes();
renderBeatStrip();
renderNotes();
</script>
</body>
</html>
"""

    out_path = draft_dir / out_name
    out_path.write_text(doc, encoding="utf-8")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Media Desk V3.1 Offline HTML Video Review Annotator")
    parser.add_argument("--draft", default="", help="Draft slug (omit to use latest draft)")
    parser.add_argument("--video", default="", help="Video filename or path (omit to auto-detect)")
    parser.add_argument("--out", default="review.html", help="Output HTML filename inside draft directory")
    args = parser.parse_args()

    draft_dir = config.resolve_draft_dir(args.draft or None)
    vid: Optional[Path] = None
    if args.video:
        p = Path(args.video)
        vid = p if p.is_absolute() else (draft_dir / p)
    out = generate_review_html(draft_dir, video_path=vid, out_name=args.out)
    print(json.dumps({"ok": True, "review_html": str(out)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
