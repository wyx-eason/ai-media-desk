"""Media Desk V2 交互式分镜门控板生成器 (storyboard.html)。

核心价值（先看样图与分镜，确认后再渲染/导出剪映）：
1. 零外链单文件 HTML，双击即可在浏览器离线打开；
2. 逐段展示口播台词、红字删除线标出被切掉的口误/NG，并支持点击直接试听原片对应区间声音；
3. 按当前视觉预设实时渲染 ScreenFocusCard / DocHighlightCard / SplitCompareCard 的静态样图预览，并支持点击试听绑定 UI 音效；
4. 顶部内置一键视觉预设预览切换器（studio-light <-> minimal-dark），方便创作者直观对比并在对话中拍板。
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path
from typing import Any

if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import config, timeline


def _fmt_sec(sec: float) -> str:
    sec = max(0.0, float(sec))
    m = int(sec // 60)
    s = sec - m * 60
    return f"{m:02d}:{s:05.2f}"


def generate_storyboard_html(draft_dir: Path) -> Path:
    draft_dir = draft_dir.resolve()
    tl = timeline.load_timeline(draft_dir)
    styles = config.list_visual_styles()
    style_map = {str(s["id"]): s for s in styles}
    active_style = str(tl.get("visual_style", "studio-light"))
    if active_style not in style_map and styles:
        active_style = str(styles[0]["id"])

    payload = {
        "timeline": tl,
        "styles": style_map,
        "activeStyle": active_style,
        "slug": draft_dir.name,
    }
    safe_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    page_title = html.escape(f"Media Desk 分镜门控板 · {tl.get('title', draft_dir.name)}")

    doc = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>{page_title}</title>
<style>
  :root {{
    --bg: #F4F5F7;
    --bg-alt: #E9ECF2;
    --card: #FFFFFF;
    --border: rgba(15, 23, 42, 0.10);
    --text: #0F172A;
    --muted: #475569;
    --accent: #2563EB;
    --accent-soft: rgba(37, 99, 235, 0.12);
    --highlight: #F59E0B;
    --highlight-bg: rgba(253, 224, 71, 0.42);
    --shadow: 0 18px 42px rgba(15, 23, 42, 0.10);
    --danger-bg: rgba(239, 68, 68, 0.10);
    --danger-text: #DC2626;
    --radius: 18px;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--bg);
    color: var(--text);
    font-family: "PingFang SC", "Microsoft YaHei", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    transition: background .28s ease, color .28s ease;
    padding-bottom: 92px;
  }}
  body.dark-grid {{
    background-image: radial-gradient(rgba(148, 163, 184, 0.16) 1px, transparent 1px);
    background-size: 22px 22px;
  }}
  .topbar {{
    position: sticky;
    top: 0;
    z-index: 30;
    backdrop-filter: blur(14px);
    background: color-mix(in srgb, var(--card) 86%, transparent);
    border-bottom: 1px solid var(--border);
    padding: 14px 28px;
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
    align-items: center;
    justify-content: space-between;
  }}
  .brand {{ display: flex; flex-direction: column; gap: 4px; }}
  .brand-row {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }}
  .pill {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 700;
    background: var(--accent-soft);
    color: var(--accent);
  }}
  .title {{ font-size: 19px; font-weight: 800; letter-spacing: -0.2px; }}
  .meta {{ font-size: 12.5px; color: var(--muted); display: flex; gap: 14px; flex-wrap: wrap; }}
  .style-switcher {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    background: var(--bg-alt);
    padding: 5px;
    border-radius: 999px;
    border: 1px solid var(--border);
  }}
  .style-btn {{
    border: 0;
    background: transparent;
    color: var(--muted);
    font-size: 13px;
    font-weight: 700;
    padding: 7px 14px;
    border-radius: 999px;
    cursor: pointer;
    transition: all .2s ease;
  }}
  .style-btn.active {{
    background: var(--accent);
    color: #FFFFFF;
    box-shadow: 0 6px 16px color-mix(in srgb, var(--accent) 36%, transparent);
  }}
  .container {{
    max-width: 1220px;
    margin: 26px auto;
    padding: 0 24px;
    display: flex;
    flex-direction: column;
    gap: 20px;
  }}
  .summary-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 14px;
  }}
  .stat-card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 16px 18px;
    box-shadow: var(--shadow);
  }}
  .stat-label {{ font-size: 12px; color: var(--muted); font-weight: 600; }}
  .stat-val {{ font-size: 24px; font-weight: 800; margin-top: 6px; }}
  .section-head {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-top: 6px;
  }}
  .section-head h2 {{ margin: 0; font-size: 16px; font-weight: 800; }}
  .hint {{ font-size: 12.5px; color: var(--muted); }}
  .row-card {{
    display: grid;
    grid-template-columns: minmax(0, 1.18fr) minmax(0, 0.92fr);
    gap: 18px;
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 18px;
    box-shadow: var(--shadow);
  }}
  @media (max-width: 860px) {{
    .row-card {{ grid-template-columns: 1fr; }}
  }}
  .seg-head {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin-bottom: 10px;
    flex-wrap: wrap;
  }}
  .seg-id {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-weight: 800;
    font-size: 14px;
  }}
  .badge-zoom {{
    font-size: 11.5px;
    padding: 3px 9px;
    border-radius: 999px;
    background: var(--bg-alt);
    color: var(--muted);
    font-weight: 700;
  }}
  .time-chip {{
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 12px;
    color: var(--muted);
  }}
  .removed-box {{
    background: var(--danger-bg);
    border: 1px dashed rgba(239, 68, 68, 0.35);
    border-radius: 12px;
    padding: 9px 12px;
    margin-bottom: 10px;
    font-size: 13px;
    color: var(--danger-text);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }}
  .removed-text {{ text-decoration: line-through; opacity: .9; }}
  .script-text {{
    font-size: 15.5px;
    line-height: 1.65;
    font-weight: 600;
    margin: 6px 0 12px;
  }}
  .hl-word {{
    background: var(--highlight-bg);
    padding: 1px 6px;
    border-radius: 6px;
    font-weight: 800;
  }}
  .btn-row {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
  .btn {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    border: 1px solid var(--border);
    background: var(--bg-alt);
    color: var(--text);
    font-size: 12.5px;
    font-weight: 700;
    padding: 7px 13px;
    border-radius: 10px;
    cursor: pointer;
    transition: transform .15s ease, background .15s ease;
  }}
  .btn:hover {{ transform: translateY(-1px); }}
  .btn-primary {{
    background: var(--accent);
    color: #FFF;
    border-color: transparent;
  }}
  .btn-danger-ghost {{
    background: transparent;
    border-color: rgba(239, 68, 68, 0.35);
    color: var(--danger-text);
    padding: 4px 10px;
    font-size: 12px;
  }}
  .visual-col {{
    display: flex;
    flex-direction: column;
    gap: 12px;
    justify-content: center;
  }}
  .empty-visual {{
    border: 1px dashed var(--border);
    border-radius: 14px;
    padding: 20px;
    text-align: center;
    font-size: 13px;
    color: var(--muted);
  }}
  /* 样图预览卡 */
  .preview-shell {{
    border-radius: 14px;
    padding: 12px;
    background: var(--bg-alt);
    border: 1px solid var(--border);
  }}
  .preview-top {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 8px;
    font-size: 12px;
    font-weight: 700;
    color: var(--muted);
  }}
  .mac-dots {{ display: inline-flex; gap: 5px; margin-right: 6px; }}
  .mac-dots span {{ width: 8px; height: 8px; border-radius: 50%; display: inline-block; }}
  .screen-stage {{
    position: relative;
    overflow: hidden;
    border-radius: 10px;
    aspect-ratio: 16 / 10;
    background: #1E293B;
    border: 1px solid var(--border);
  }}
  .screen-stage img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
  }}
  .focus-box {{
    position: absolute;
    border: 2.5px dashed var(--accent);
    border-radius: 10px;
    box-shadow: 0 0 0 9999px rgba(15, 23, 42, 0.32);
    pointer-events: none;
  }}
  .doc-mock {{
    background: var(--card);
    border-radius: 10px;
    padding: 12px 14px;
    border: 1px solid var(--border);
    font-size: 13px;
    line-height: 1.6;
  }}
  .doc-mark {{
    background: var(--highlight-bg);
    padding: 2px 6px;
    border-radius: 5px;
    font-weight: 800;
  }}
  .split-mock {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }}
  .split-pane {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 10px;
    font-size: 12.5px;
  }}
  .split-pane.after {{
    border-color: var(--accent);
    box-shadow: 0 0 0 2px var(--accent-soft);
  }}
  .footer-bar {{
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 40;
    backdrop-filter: blur(14px);
    background: color-mix(in srgb, var(--card) 92%, transparent);
    border-top: 1px solid var(--border);
    padding: 12px 24px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
  }}
  .cmd-pill {{
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 12px;
    background: var(--bg-alt);
    border: 1px solid var(--border);
    padding: 7px 12px;
    border-radius: 10px;
    color: var(--text);
    max-width: 560px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }}
  .toast {{
    position: fixed;
    right: 24px;
    bottom: 78px;
    background: #0F172A;
    color: #F8FAFC;
    padding: 10px 16px;
    border-radius: 10px;
    font-size: 13px;
    font-weight: 700;
    opacity: 0;
    transform: translateY(8px);
    transition: all .22s ease;
    pointer-events: none;
    z-index: 50;
  }}
  .toast.show {{ opacity: 1; transform: translateY(0); }}
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <div class="brand-row">
        <span class="pill">Media Desk V2 · 交互分镜门控板</span>
        <span class="title" id="hdr-title"></span>
      </div>
      <div class="meta" id="hdr-meta"></div>
    </div>
    <div class="style-switcher" id="style-switcher"></div>
  </div>

  <div class="container">
    <div class="summary-grid" id="summary-grid"></div>
    <div class="section-head">
      <h2>分镜时间轴（左：原声试听与口误对照 ｜ 右：动效样图与音效）</h2>
      <span class="hint">先看样图、听原声、选定风格，再 1 秒导出剪映 5.9 无损草稿</span>
    </div>
    <div id="segments-list"></div>
    <div class="section-head" id="standalone-ov-head" style="display:none;">
      <h2>全局透明动效贴片一览</h2>
      <span class="hint">按时间点叠加于剪映画中画覆盖轨（ProRes 4444 透明通道）</span>
    </div>
    <div id="standalone-ov-list"></div>
  </div>

  <div class="footer-bar">
    <div class="cmd-pill" id="cmd-preview"></div>
    <div class="btn-row">
      <button class="btn" onclick="copyCmd('style')">复制换风格指令</button>
      <button class="btn" onclick="copyCmd('overlay')">复制渲染透明贴片命令</button>
      <button class="btn btn-primary" onclick="copyCmd('jianying')">复制 1 秒导剪映草稿命令</button>
    </div>
  </div>

  <video id="media-player" style="display:none;"></video>
  <audio id="sfx-player" style="display:none;"></audio>
  <div class="toast" id="toast"></div>

<script>
const DATA = {safe_json};
let currentStyle = DATA.activeStyle;
let stopTimer = null;

function showToast(msg) {{
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.add('show');
  setTimeout(() => el.classList.remove('show'), 2200);
}}

function fmtSec(s) {{
  s = Math.max(0, Number(s) || 0);
  const m = Math.floor(s / 60);
  const r = (s - m * 60).toFixed(2).padStart(5, '0');
  return `${{String(m).padStart(2, '0')}}:${{r}}`;
}}

function escapeHtml(str) {{
  return String(str || '')
    .replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}}

function playClip(src, startSec, endSec) {{
  const player = document.getElementById('media-player');
  if (stopTimer) {{ clearInterval(stopTimer); stopTimer = null; }}
  const target = src;
  const startPlayback = () => {{
    try {{ player.currentTime = Math.max(0, startSec); }} catch (e) {{}}
    player.play().then(() => {{
      showToast(`正在试听 ${{fmtSec(startSec)}} → ${{fmtSec(endSec)}}`);
      stopTimer = setInterval(() => {{
        if (player.currentTime >= endSec || player.paused) {{
          player.pause();
          clearInterval(stopTimer);
          stopTimer = null;
        }}
      }}, 45);
    }}).catch(() => showToast('无法直接播放该媒体路径（请确保原片位于草稿目录内）'));
  }};
  if (player.getAttribute('data-src') !== target) {{
    player.setAttribute('data-src', target);
    player.src = target;
    player.onloadedmetadata = startPlayback;
  }} else {{
    startPlayback();
  }}
}}

function playSfx(src, label) {{
  const audio = document.getElementById('sfx-player');
  audio.src = src;
  audio.currentTime = 0;
  audio.play()
    .then(() => showToast(`播放 UI 音效：${{label}}`))
    .catch(() => showToast(`未找到音效文件：${{src}}`));
}}

function applyStyle(styleId) {{
  currentStyle = styleId;
  const st = DATA.styles[styleId] || Object.values(DATA.styles)[0];
  if (!st) return;
  const p = st.palette || {{}};
  const root = document.documentElement.style;
  root.setProperty('--bg', p.surface || '#F4F5F7');
  root.setProperty('--bg-alt', p.surfaceAlt || '#E9ECF2');
  root.setProperty('--card', p.cardBg || '#FFFFFF');
  root.setProperty('--border', p.cardBorder || 'rgba(15,23,42,0.10)');
  root.setProperty('--text', p.textPrimary || '#0F172A');
  root.setProperty('--muted', p.textSecondary || '#475569');
  root.setProperty('--accent', p.accent || '#2563EB');
  root.setProperty('--accent-soft', p.accentSoft || 'rgba(37,99,235,0.12)');
  root.setProperty('--highlight', p.highlight || '#F59E0B');
  root.setProperty('--highlight-bg', p.highlightBg || 'rgba(253,224,71,0.42)');
  root.setProperty('--shadow', p.shadow || '0 18px 42px rgba(15,23,42,0.10)');
  document.body.classList.toggle('dark-grid', styleId.includes('dark'));

  document.querySelectorAll('.style-btn').forEach(btn => {{
    btn.classList.toggle('active', btn.dataset.style === styleId);
  }});
  updateCmdBar();
}}

function updateCmdBar() {{
  const slug = DATA.slug;
  document.getElementById('cmd-preview').textContent =
    `当前预览风格：${{currentStyle}} ｜ 落盘：python engine/timeline.py --draft ${{slug}} --action switch-style --style ${{currentStyle}}`;
}}

function copyCmd(kind) {{
  const slug = DATA.slug;
  const cmds = {{
    style: `python engine/timeline.py --draft ${{slug}} --action switch-style --style ${{currentStyle}}`,
    overlay: `python engine/overlay_render.py --draft ${{slug}}`,
    jianying: `python engine/jianying_draft.py --draft ${{slug}}`,
  }};
  const txt = cmds[kind] || '';
  navigator.clipboard?.writeText(txt)
    .then(() => showToast('已复制命令到剪贴板'))
    .catch(() => showToast(txt));
}}

function renderOverlayPreview(ov) {{
  const props = ov.props || {{}};
  const comp = ov.component || 'ScreenFocusCard';
  const sfxName = ov.sfx || 'whoosh';
  const sfxPath = `assets/sfx/${{sfxName}}.wav`;
  const timeTag = `${{fmtSec(ov.timeline_start)}} · ${{(ov.duration || 3).toFixed(1)}}s`;

  let bodyHtml = '';
  if (comp === 'ScreenFocusCard') {{
    const fb = props.focusBox || {{ x: 0.14, y: 0.18, w: 0.72, h: 0.46 }};
    const imgHtml = props.mediaSrc
      ? `<img src="${{escapeHtml(props.mediaSrc)}}" alt="screen" />`
      : `<div style="display:flex;align-items:center;justify-content:center;height:100%;color:#94A3B8;font-size:13px;">录屏局部放大预览区</div>`;
    bodyHtml = `
      <div class="screen-stage">
        ${{imgHtml}}
        <div class="focus-box" style="left:${{fb.x*100}}%;top:${{fb.y*100}}%;width:${{fb.w*100}}%;height:${{fb.h*100}}%;"></div>
      </div>
      <div style="margin-top:8px;font-size:12.5px;font-weight:700;">${{escapeHtml(props.caption || props.windowTitle || '局部聚焦放大')}}</div>`;
  }} else if (comp === 'DocHighlightCard') {{
    const lines = props.lines || ['示例：合同化约束动效物理感与禁用清单'];
    const hl = props.highlight || '';
    const linesHtml = lines.map(l => {{
      const esc = escapeHtml(l);
      if (hl && l.includes(hl)) {{
        return `<div>${{esc.replace(escapeHtml(hl), `<span class="doc-mark">${{escapeHtml(hl)}}</span>`)}}</div>`;
      }}
      return `<div>${{esc}}</div>`;
    }}).join('');
    bodyHtml = `<div class="doc-mock">${{linesHtml}}</div>`;
  }} else if (comp === 'SplitCompareCard') {{
    bodyHtml = `
      <div class="split-mock">
        <div class="split-pane"><strong>${{escapeHtml(props.leftTitle || '改造前')}}</strong><div style="margin-top:4px;color:var(--muted);">${{escapeHtml(props.leftMetric || '')}}</div></div>
        <div class="split-pane after"><strong>${{escapeHtml(props.rightTitle || '改造后')}}</strong><div style="margin-top:4px;color:var(--accent);font-weight:800;">${{escapeHtml(props.rightMetric || '')}}</div></div>
      </div>`;
  }} else if (comp === 'CustomVibeScene') {{
    bodyHtml = `
      <div class="doc-mock" style="border-style:dashed;border-color:var(--accent);">
        <div style="font-weight:800;color:var(--accent);">✨ AGY 现场特调创意动效</div>
        <div style="margin-top:4px;">${{escapeHtml(props.title || props.caption || '一次性定制炸场镜头')}}</div>
        <div style="margin-top:4px;font-size:12px;color:var(--muted);font-family:monospace;">源码：${{escapeHtml(props.sceneFile || '默认槽位')}}</div>
      </div>`;
  }} else if (comp === 'ExternalClip') {{
    bodyHtml = `
      <div class="doc-mock">
        <div style="font-weight:800;">🎬 外部创意片段直挂（OpenMotion / 特效视频）</div>
        <div style="margin-top:4px;font-size:12px;color:var(--muted);font-family:monospace;">${{escapeHtml(ov.rendered_mov || props.mediaSrc || '')}}</div>
      </div>`;
  }}

  return `
    <div class="preview-shell">
      <div class="preview-top">
        <span><span class="mac-dots"><span style="background:#EF4444"></span><span style="background:#F59E0B"></span><span style="background:#10B981"></span></span>${{escapeHtml(comp)}} · ${{escapeHtml(props.badge || '透明贴片')}}</span>
        <span class="time-chip">${{timeTag}}</span>
      </div>
      ${{bodyHtml}}
      <div class="btn-row" style="margin-top:9px;">
        <button class="btn" onclick="playSfx('${{escapeHtml(sfxPath)}}', '${{escapeHtml(sfxName)}}')">🔊 试听音效 (${{escapeHtml(sfxName)}})</button>
        <span class="badge-zoom">${{ov.rendered_mov ? '✅ 已渲染 .mov' : '⏳ 待渲染透明 .mov'}}</span>
      </div>
    </div>`;
}}

function renderBrollPreview(br) {{
  const isImg = (br.kind || 'image') === 'image';
  const media = isImg
    ? `<img src="${{escapeHtml(br.source)}}" alt="broll" />`
    : `<video src="${{escapeHtml(br.source)}}" muted playsinline style="width:100%;height:100%;object-fit:cover;"></video>`;
  return `
    <div class="preview-shell">
      <div class="preview-top">
        <span>🎬 B-roll (${{escapeHtml(br.kind || 'image')}}) · ${{escapeHtml(br.label || br.id)}}</span>
        <span class="time-chip">${{fmtSec(br.timeline_start)}} · ${{(br.duration || 3).toFixed(1)}}s</span>
      </div>
      <div class="screen-stage">${{media}}</div>
    </div>`;
}}

function init() {{
  const tl = DATA.timeline;
  const tracks = tl.tracks || {{}};
  const aroll = tracks.a_roll || [];
  const brolls = tracks.b_roll || [];
  const overlays = tracks.overlay || [];
  const captions = tracks.captions || [];
  const audios = tracks.audio || [];

  document.getElementById('hdr-title').textContent = tl.title || DATA.slug;
  document.getElementById('hdr-meta').innerHTML = `
    <span>草稿：<strong>${{escapeHtml(DATA.slug)}}</strong></span>
    <span>节奏档位：<strong>${{tl.pacing_mode === 'tight' ? '紧凑干货' : '自然呼吸'}}</strong></span>
    <span>画布：${{tl.canvas?.width || 1080}}×${{tl.canvas?.height || 1920}} @ ${{tl.canvas?.fps || 30}}fps</span>
    <span>总时长：<strong>${{fmtSec(tl.duration_sec)}}</strong></span>
  `;

  // 风格切换按钮
  const switcher = document.getElementById('style-switcher');
  Object.values(DATA.styles).forEach(st => {{
    const btn = document.createElement('button');
    btn.className = 'style-btn';
    btn.dataset.style = st.id;
    btn.textContent = st.name || st.id;
    btn.onclick = () => {{
      applyStyle(st.id);
      playSfx('assets/sfx/switch.wav', 'switch');
    }};
    switcher.appendChild(btn);
  }});

  // 汇总指标
  const removedTotal = aroll.reduce((acc, c) => acc + ((c.removed_before || []).length), 0);
  const stats = [
    {{ label: '保留口播片段 (无损)', val: `${{aroll.length}} 段` }},
    {{ label: '自动剔除口误/废词', val: `${{removedTotal}} 处` }},
    {{ label: '透明动效贴片 / B-roll', val: `${{overlays.length}} / ${{brolls.length}}` }},
    {{ label: '自动对齐 UI 音效', val: `${{audios.filter(a => a.role === 'sfx').length}} 个` }},
  ];
  document.getElementById('summary-grid').innerHTML = stats.map(s => `
    <div class="stat-card">
      <div class="stat-label">${{s.label}}</div>
      <div class="stat-val">${{s.val}}</div>
    </div>
  `).join('');

  // 分段列表
  const listEl = document.getElementById('segments-list');
  const matchedOvIds = new Set();
  listEl.innerHTML = aroll.map((clip, idx) => {{
    const removedHtml = (clip.removed_before || []).map(rm => `
      <div class="removed-box">
        <div>
          <strong>已剔除 (${{escapeHtml(rm.reason === 'ng_repeat' ? '口误重说' : '废词')}})：</strong>
          <span class="removed-text">${{escapeHtml(rm.text)}}</span>
        </div>
        <button class="btn btn-danger-ghost" onclick="playClip('${{escapeHtml(rm.source)}}', ${{rm.start}}, ${{rm.end}})">▶ 听删段</button>
      </div>
    `).join('');

    // 匹配该时间段内的高亮词
    const segCaps = captions.filter(c => c.start >= clip.timeline_start - 0.15 && c.start < clip.timeline_end + 0.05);
    let displayText = escapeHtml(clip.text || '（无语音文本）');
    segCaps.forEach(c => {{
      if (c.highlight) {{
        const escHl = escapeHtml(c.highlight);
        displayText = displayText.replace(escHl, `<span class="hl-word">${{escHl}}</span>`);
      }}
    }});

    const segOverlays = overlays.filter(ov => ov.timeline_start >= clip.timeline_start - 0.2 && ov.timeline_start < clip.timeline_end);
    segOverlays.forEach(ov => matchedOvIds.add(ov.id));
    const segBrolls = brolls.filter(br => br.timeline_start >= clip.timeline_start - 0.2 && br.timeline_start < clip.timeline_end);

    const visualCards = [
      ...segOverlays.map(renderOverlayPreview),
      ...segBrolls.map(renderBrollPreview),
    ].join('') || `<div class="empty-visual">本段为纯口播实拍（景别 ${{clip.zoom || 1.0}}x）</div>`;

    return `
      <div class="row-card">
        <div>
          <div class="seg-head">
            <div class="seg-id">
              <span>#${{idx + 1}} · ${{escapeHtml(clip.source)}}</span>
              <span class="badge-zoom">${{(clip.zoom || 1.0) > 1.02 ? `推近 ${{clip.zoom}}x` : '标准 1.0x'}}</span>
            </div>
            <div class="time-chip">源 [${{fmtSec(clip.source_in)}}–${{fmtSec(clip.source_out)}}] → 轴 [${{fmtSec(clip.timeline_start)}}–${{fmtSec(clip.timeline_end)}}]</div>
          </div>
          ${{removedHtml}}
          <div class="script-text">${{displayText}}</div>
          <div class="btn-row">
            <button class="btn btn-primary" onclick="playClip('${{escapeHtml(clip.source)}}', ${{clip.source_in}}, ${{clip.source_out}})">▶ 试听本段原声</button>
            <span class="time-chip">净时长 ${{(clip.source_out - clip.source_in).toFixed(2)}}s</span>
          </div>
        </div>
        <div class="visual-col">${{visualCards}}</div>
      </div>
    `;
  }}).join('');

  // 未落在任何 a_roll 区间内的独立贴片
  const restOvs = overlays.filter(ov => !matchedOvIds.has(ov.id));
  if (restOvs.length) {{
    document.getElementById('standalone-ov-head').style.display = 'flex';
    document.getElementById('standalone-ov-list').innerHTML = restOvs.map(renderOverlayPreview).join('');
  }}

  applyStyle(currentStyle);
}}

init();
</script>
</body>
</html>
"""
    out_path = draft_dir / "storyboard.html"
    out_path.write_text(doc, encoding="utf-8")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 Media Desk V2 交互式分镜门控板 (storyboard.html)")
    parser.add_argument("--draft", default="", help="草稿目录名（留空自动选最近草稿）")
    args = parser.parse_args()

    draft_dir = config.resolve_draft_dir(args.draft or None)
    out = generate_storyboard_html(draft_dir)
    print(f"已生成交互式分镜门控板：{out}")


if __name__ == "__main__":
    main()
