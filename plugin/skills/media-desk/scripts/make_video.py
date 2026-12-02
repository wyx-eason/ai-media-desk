"""Media Desk 统一 AI 导演精装渲染与封面合成引擎（跨平台 · 零 Node.js 也能 1:1 复刻精装效果）。

与本地 Remotion (`TalkingHeadVideo.tsx` & `CoverStill.tsx`) **共用同一份 `remotion_props.json` AI 导演单**，
在豆包 / 扣子 / Claude / Codex / Antigravity 任意环境中，实现 1:1 同款精装视觉效果：

1. 统一 AI 导演流程：
   - `--action prepare`：自动语音识别（优先 faster-whisper，无则 FFmpeg 静音检测 / 免拍摄配音）+ 音画同步切气口 + 生成 `remotion_props.json`
   - AI 导演审片：编辑 `remotion_props.json`（纠错字幕、标金黄高亮关键词 `highlight`、排 `brolls` 弹窗时机与标签、设开场 Hook）
   - `--action render`：按审校后的 `remotion_props.json` 渲染 1080×1920 30fps 精装成片：
     * 顶部暖金渐变进度条 (`#F59E0B -> #FDE047`)
     * 前 2.6 秒开场 Hook 卡片（黄底胶囊 `badgeText` + 深色圆角主标题卡，平滑滑入淡出）
     * 切段 `1.0 <-> 1.09` 景别推拉（主视频 / 背景画面）
     * 圆角白框手绘 B-roll 弹窗图卡 + 底部标签条（带平滑滑入动效）
     * 底部圆角深色字幕条 + **句内关键词金黄色高亮 (`#FDE047`)**（避开抖音/小红书底部遮挡区）
     * 片尾 3 秒「可截图收藏要点清单卡」（如导演单配置 `endCard`）
   - `--action cover`：1:1 复刻暖陶红杂志感封面（同时输出小红书 3:4 `cover_xhs.jpg` 与抖音 9:16 `cover_douyin.jpg`），彻底告别 AI 生图文字乱码！
   - `--action demo`：一键串联 `prepare` + `render` + `cover`，首次试跑 1 条命令直出精装成片 + 杂志封面。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any, Optional

from PIL import Image, ImageDraw, ImageFilter, ImageFont

IS_WINDOWS = sys.platform.startswith("win")
IS_MACOS = sys.platform == "darwin"
FPS = 30
WIDTH = 1080
HEIGHT = 1920

HIGHLIGHT_KEYWORDS = [
    "核心", "重点", "关键", "第一步", "第二步", "第三步", "第一个", "第二个", "第三个",
    "省时间", "效率", "翻倍", "方法", "技巧", "步骤", "工具", "模板", "别再", "真正",
    "避坑", "自动", "一键", "AI", "免费", "3分钟", "1分钟", "收藏", "清单",
]


# ---------------------------------------------------------------------------
# 基础工具：FFmpeg / 中文字体自动探测
# ---------------------------------------------------------------------------

def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    raise FileNotFoundError("未检测到 ffmpeg，请先安装 ffmpeg（或 pip install imageio-ffmpeg）。")


def find_ffprobe() -> Optional[str]:
    return shutil.which("ffprobe")


def probe_duration(media_path: Path, ffmpeg: str) -> float:
    ffprobe = find_ffprobe()
    if ffprobe:
        try:
            res = subprocess.run(
                [
                    ffprobe, "-v", "error", "-show_entries", "format=duration",
                    "-of", "default=noprint_wrappers=1:nokey=1", str(media_path),
                ],
                capture_output=True, text=True, check=True,
            )
            val = float(res.stdout.strip())
            if val > 0:
                return val
        except Exception:
            pass
    res = subprocess.run([ffmpeg, "-i", str(media_path)], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr or "")
    if m:
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    return 0.0


_FONT_CACHE: dict[tuple[bool, int], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}
_RESOLVED_FONT_PATH: dict[bool, Optional[str]] = {}


def _find_cjk_font_path(bold: bool = True) -> Optional[str]:
    if bold in _RESOLVED_FONT_PATH:
        return _RESOLVED_FONT_PATH[bold]

    candidates: list[str] = []
    if IS_WINDOWS:
        win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        names = (
            ["msyhbd.ttc", "msyh.ttc", "simhei.ttf", "NotoSansSC-Bold.ttf", "simsun.ttc"]
            if bold
            else ["msyh.ttc", "msyhbd.ttc", "simhei.ttf", "simsun.ttc"]
        )
        candidates.extend(str(win_fonts / n) for n in names)
    elif IS_MACOS:
        candidates.extend([
            "/System/Library/Fonts/PingFang.ttc",
            "/System/Library/Fonts/STHeiti Medium.ttc",
            "/Library/Fonts/Arial Unicode.ttf",
        ])
    else:
        candidates.extend([
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
            "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
            "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
        ])
        if shutil.which("fc-match"):
            try:
                pattern = ":lang=zh:weight=bold" if bold else ":lang=zh"
                res = subprocess.run(["fc-match", "-f", "%{file}\n", pattern], capture_output=True, text=True, timeout=4)
                fc_path = (res.stdout or "").strip().splitlines()[0]
                if fc_path and Path(fc_path).is_file():
                    candidates.insert(0, fc_path)
            except Exception:
                pass

    chosen = None
    for path in candidates:
        if Path(path).is_file():
            chosen = path
            break
    _RESOLVED_FONT_PATH[bold] = chosen
    return chosen


def get_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    key = (bold, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    font_path = _find_cjk_font_path(bold=bold)
    if font_path:
        try:
            f = ImageFont.truetype(font_path, size=size)
            _FONT_CACHE[key] = f
            return f
        except Exception:
            pass
    f = ImageFont.load_default()
    _FONT_CACHE[key] = f
    return f


def _measure_text(draw: ImageDraw.ImageDraw, text: str, font: Any) -> tuple[int, int]:
    bbox = draw.textbbox((0, 0), text, font=font)
    return int(bbox[2] - bbox[0]), int(bbox[3] - bbox[1])


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: Any, max_width: int) -> list[str]:
    if not text:
        return []
    lines: list[str] = []
    cur = ""
    for ch in text:
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        test = cur + ch
        w, _ = _measure_text(draw, test, font)
        if w <= max_width or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines


def _fit_cover_crop(img: Image.Image, target_w: int, target_h: int, pos_y: float = 0.5) -> Image.Image:
    src_w, src_h = img.size
    scale = max(target_w / max(1, src_w), target_h / max(1, src_h))
    new_w = max(target_w, int(round(src_w * scale)))
    new_h = max(target_h, int(round(src_h * scale)))
    resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = (new_w - target_w) // 2
    max_top = max(0, new_h - target_h)
    top = int(round(max_top * pos_y))
    return resized.crop((left, top, left + target_w, top + target_h))


def _round_corners(img: Image.Image, radius: int) -> Image.Image:
    rgba = img.convert("RGBA")
    mask = Image.new("L", rgba.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, rgba.width, rgba.height), radius=radius, fill=255)
    rgba.putalpha(mask)
    return rgba


# ---------------------------------------------------------------------------
# 1:1 复刻 TalkingHeadVideo.tsx 的精装 PNG 图层绘制（极速、零 Node.js）
# ---------------------------------------------------------------------------

def render_progress_bar_png(out_path: Path) -> Path:
    """绘制 1080×8 暖金渐变进度条 (#F59E0B -> #FDE047)。"""
    img = Image.new("RGBA", (WIDTH, 8), (0, 0, 0, 0))
    px = img.load()
    for x in range(WIDTH):
        t = x / max(1, WIDTH - 1)
        r = int(245 + (253 - 245) * t)
        g = int(158 + (224 - 158) * t)
        b = int(11 + (71 - 11) * t)
        for y in range(8):
            px[x, y] = (r, g, b, 255)
    img.save(out_path)
    return out_path


def render_vignette_png(out_path: Path) -> Path:
    """绘制顶部/底部轻微暗角渐变 + 顶部进度条底槽，保证字幕清晰。"""
    img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    top_h = int(HEIGHT * 0.22)
    for y in range(top_h):
        alpha = int(56 * (1.0 - y / max(1, top_h)))
        draw.line([(0, y), (WIDTH, y)], fill=(0, 0, 0, alpha))
    bot_start = int(HEIGHT * 0.64)
    bot_h = HEIGHT - bot_start
    for i in range(bot_h):
        alpha = int(162 * (i / max(1, bot_h)))
        y = bot_start + i
        draw.line([(0, y), (WIDTH, y)], fill=(0, 0, 0, alpha))
    draw.rectangle((0, 0, WIDTH, 8), fill=(255, 255, 255, 42))
    img.save(out_path)
    return out_path


def render_hook_card_png(title: str, badge_text: str, out_path: Path) -> Path:
    """1:1 复刻 TalkingHeadVideo.tsx 开场 Hook 卡片（黄底胶囊 + 深色圆角大字卡）。"""
    canvas = Image.new("RGBA", (WIDTH, 420), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    badge_font = get_font(30, bold=True)
    title_font = get_font(48, bold=True)

    clean_badge = (badge_text or "实用干货").replace("💡", "").strip()
    badge_label = f"●  {clean_badge}"
    bw, bh = _measure_text(draw, badge_label, badge_font)
    pill_w = min(WIDTH - 160, bw + 64)
    pill_h = bh + 28
    pill_x = (WIDTH - pill_w) // 2
    pill_y = 20

    # 阴影层
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.rounded_rectangle((pill_x, pill_y + 8, pill_x + pill_w, pill_y + pill_h + 8), radius=pill_h // 2, fill=(0, 0, 0, 110))

    max_title_w = WIDTH - 200
    title_lines = _wrap_text(draw, title or "实用干货分享", title_font, max_title_w)[:3]
    line_heights = [_measure_text(draw, ln, title_font)[1] for ln in title_lines]
    line_gap = 18
    text_block_h = sum(line_heights) + line_gap * max(0, len(title_lines) - 1)
    card_w = WIDTH - 120
    card_h = text_block_h + 56
    card_x = (WIDTH - card_w) // 2
    card_y = pill_y + pill_h + 20

    sdraw.rounded_rectangle((card_x, card_y + 12, card_x + card_w, card_y + card_h + 12), radius=24, fill=(0, 0, 0, 130))
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))
    canvas.alpha_composite(shadow)

    draw = ImageDraw.Draw(canvas)
    # 黄色胶囊
    draw.rounded_rectangle((pill_x, pill_y, pill_x + pill_w, pill_y + pill_h), radius=pill_h // 2, fill=(253, 224, 71, 255))
    draw.text((pill_x + (pill_w - bw) // 2, pill_y + (pill_h - bh) // 2 - 2), badge_label, font=badge_font, fill=(28, 25, 23, 255))

    # 深色毛玻璃标题卡
    draw.rounded_rectangle(
        (card_x, card_y, card_x + card_w, card_y + card_h),
        radius=24,
        fill=(28, 25, 23, 224),
        outline=(255, 255, 255, 52),
        width=2,
    )
    cy = card_y + 28
    for ln, lh in zip(title_lines, line_heights):
        lw, _ = _measure_text(draw, ln, title_font)
        draw.text((card_x + (card_w - lw) // 2, cy), ln, font=title_font, fill=(250, 248, 245, 255))
        cy += lh + line_gap

    canvas.save(out_path)
    return out_path


def render_broll_card_png(img_path: Path, label: str, out_path: Path) -> Path:
    """1:1 复刻 TalkingHeadVideo.tsx 圆角暖白框手绘 B-roll 弹窗图卡 + 底部标签条。"""
    card_w = WIDTH - 180  # 900px
    pad = 18
    inner_w = card_w - pad * 2
    inner_h = int(round(inner_w * 10 / 16))
    label_h = 68 if label else 0
    card_h = pad * 2 + inner_h + label_h

    canvas = Image.new("RGBA", (WIDTH, card_h + 60), (0, 0, 0, 0))
    card_x = (WIDTH - card_w) // 2
    card_y = 20

    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (card_x, card_y + 16, card_x + card_w, card_y + card_h + 16),
        radius=28,
        fill=(0, 0, 0, 145),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    canvas.alpha_composite(shadow)

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(
        (card_x, card_y, card_x + card_w, card_y + card_h),
        radius=28,
        fill=(250, 248, 245, 255),
        outline=(255, 255, 255, 210),
        width=2,
    )

    with Image.open(img_path) as raw_im:
        cropped = _fit_cover_crop(raw_im.convert("RGB"), inner_w, inner_h, pos_y=0.5)
    rounded_img = _round_corners(cropped, radius=18)
    canvas.alpha_composite(rounded_img, (card_x + pad, card_y + pad))

    if label:
        lbl_font = get_font(32, bold=True)
        clean_lbl = label.replace("📌", "").strip()
        lw, lh = _measure_text(draw, clean_lbl, lbl_font)
        dot_r = 7
        total_w = dot_r * 2 + 14 + lw
        sx = card_x + (card_w - total_w) // 2
        sy = card_y + pad + inner_h + (label_h - lh) // 2 + 2
        draw.ellipse((sx, sy + lh // 2 - dot_r + 2, sx + dot_r * 2, sy + lh // 2 + dot_r + 2), fill=(217, 93, 57, 255))
        draw.text((sx + dot_r * 2 + 14, sy), clean_lbl, font=lbl_font, fill=(41, 37, 36, 255))

    canvas.save(out_path)
    return out_path


def render_caption_png(text: str, highlight: Optional[str], out_path: Path) -> Path:
    """1:1 复刻 TalkingHeadVideo.tsx 底部圆角深色字幕条 + 句内关键词金黄色高亮 (#FDE047)。"""
    strip_h = 240
    canvas = Image.new("RGBA", (WIDTH, strip_h), (0, 0, 0, 0))
    if not text or not text.strip():
        canvas.save(out_path)
        return out_path

    draw = ImageDraw.Draw(canvas)
    font = get_font(46, bold=True)
    max_text_w = WIDTH - 190
    lines = _wrap_text(draw, text.strip(), font, max_text_w)[:2]

    line_sizes = [_measure_text(draw, ln, font) for ln in lines]
    max_lw = max(w for w, _ in line_sizes)
    line_gap = 16
    total_th = sum(h for _, h in line_sizes) + line_gap * max(0, len(lines) - 1)

    box_w = min(WIDTH - 96, max_lw + 72)
    box_h = total_th + 52
    box_x = (WIDTH - box_w) // 2
    box_y = (strip_h - box_h) // 2

    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (box_x, box_y + 8, box_x + box_w, box_y + box_h + 8),
        radius=20,
        fill=(0, 0, 0, 125),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(10))
    canvas.alpha_composite(shadow)

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(
        (box_x, box_y, box_x + box_w, box_y + box_h),
        radius=20,
        fill=(20, 18, 16, 200),
        outline=(255, 255, 255, 42),
        width=2,
    )

    hl = (highlight or "").strip()
    cy = box_y + 22
    for ln, (lw, lh) in zip(lines, line_sizes):
        cx = box_x + (box_w - lw) // 2
        if hl and hl in ln:
            idx = ln.index(hl)
            segs = [
                (ln[:idx], (255, 255, 255, 255)),
                (hl, (253, 224, 71, 255)),
                (ln[idx + len(hl) :], (255, 255, 255, 255)),
            ]
        else:
            segs = [(ln, (255, 255, 255, 255))]

        for part, color in segs:
            if not part:
                continue
            # 轻微文字阴影
            draw.text((cx + 2, cy + 3), part, font=font, fill=(0, 0, 0, 210))
            draw.text((cx, cy), part, font=font, fill=color)
            pw, _ = _measure_text(draw, part, font)
            cx += pw
        cy += lh + line_gap

    canvas.save(out_path)
    return out_path


def render_end_checklist_card_png(title: str, bullets: list[str], out_path: Path) -> Path:
    """绘制片尾 3 秒可截图收藏清单卡（提升收藏率）。"""
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, WIDTH, HEIGHT), fill=(15, 18, 26, 215))

    card_w = WIDTH - 120
    card_x = 60
    card_y = 320
    card_h = 1120

    draw.rounded_rectangle(
        (card_x, card_y, card_x + card_w, card_y + card_h),
        radius=32,
        fill=(249, 246, 240, 255),
        outline=(217, 93, 57, 255),
        width=4,
    )

    tag_font = get_font(28, bold=True)
    h_font = get_font(54, bold=True)
    item_font = get_font(38, bold=True)
    foot_font = get_font(30, bold=False)

    draw.rounded_rectangle((card_x + 56, card_y + 56, card_x + 390, card_y + 114), radius=29, fill=(217, 93, 57, 255))
    draw.text((card_x + 86, card_y + 68), "建议截图保存清单", font=tag_font, fill=(255, 255, 255, 255))

    title_lines = _wrap_text(draw, title or "3 步直接照着做", h_font, card_w - 112)[:2]
    cy = card_y + 150
    for ln in title_lines:
        draw.text((card_x + 56, cy), ln, font=h_font, fill=(20, 23, 31, 255))
        cy += 72

    cy += 24
    draw.line([(card_x + 56, cy), (card_x + card_w - 56, cy)], fill=(214, 206, 196, 255), width=3)
    cy += 44

    for idx, bullet in enumerate(bullets[:4], start=1):
        draw.rounded_rectangle((card_x + 56, cy, card_x + 116, cy + 56), radius=14, fill=(20, 23, 31, 255))
        draw.text((card_x + 74, cy + 7), str(idx), font=item_font, fill=(253, 224, 71, 255))
        wrapped = _wrap_text(draw, bullet, item_font, card_w - 200)[:2]
        by = cy + 4
        for wln in wrapped:
            draw.text((card_x + 138, by), wln, font=item_font, fill=(41, 37, 36, 255))
            by += 52
        cy = max(cy + 110, by + 32)

    draw.text((card_x + 56, card_y + card_h - 86), "Media Desk · 开源自媒体工作台", font=foot_font, fill=(120, 113, 108, 255))
    canvas.save(out_path)
    return out_path


# ---------------------------------------------------------------------------
# 1:1 复刻 CoverStill.tsx 暖陶红杂志感封面合成器
# ---------------------------------------------------------------------------

def render_editorial_cover(
    bg_image: Optional[Path],
    out_path: Path,
    variant: str = "douyin",
    eyebrow: str = "实用效率工作流",
    line1: str = "一个人也能搭的",
    line2_accent: str = "AI",
    line2_suffix: str = " 自媒体工作台",
    subtitle: str = "写稿 · 切气口 · 纠字幕 · 一体化自动出片",
    footer_text: str = "零门槛上手 · 适配主流 AI 助手",
    footer_badge: str = "3 分钟跑通",
) -> Path:
    """1:1 复刻 CoverStill.tsx（暖陶红杂志感竖屏封面：抖音 1080×1920 / 小红书 1080×1440）。"""
    is_douyin = variant == "douyin"
    cw, ch = (1080, 1920) if is_douyin else (1080, 1440)

    if bg_image and bg_image.is_file():
        with Image.open(bg_image) as im:
            base = _fit_cover_crop(im.convert("RGB"), cw, ch, pos_y=0.62 if is_douyin else 0.68).convert("RGBA")
    else:
        base = Image.new("RGBA", (cw, ch), (245, 241, 235, 255))

    # 顶部暖象牙白渐隐（保证杂志大字极度清晰）
    fade = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    fdraw = ImageDraw.Draw(fade)
    top_h = int(ch * (0.45 if is_douyin else 0.48))
    for y in range(top_h):
        ratio = y / max(1, top_h)
        if ratio < 0.55:
            alpha = int(242 - (242 - 210) * (ratio / 0.55))
        else:
            alpha = int(210 * (1.0 - (ratio - 0.55) / 0.45))
        fdraw.line([(0, y), (cw, y)], fill=(249, 246, 240, max(0, alpha)))

    bot_h = int(ch * 0.22)
    for i in range(bot_h):
        alpha = int(138 * (i / max(1, bot_h)))
        y = ch - bot_h + i
        fdraw.line([(0, y), (cw, y)], fill=(15, 18, 24, alpha))
    base.alpha_composite(fade)

    draw = ImageDraw.Draw(base)
    top_y = 132 if is_douyin else 82
    left_x = 72

    # Eyebrow
    eye_font = get_font(30, bold=True)
    draw.ellipse((left_x, top_y + 10, left_x + 14, top_y + 24), fill=(217, 93, 57, 255))
    draw.text((left_x + 28, top_y), eyebrow, font=eye_font, fill=(87, 83, 78, 255))

    # 主标题（左 10px 暖陶红竖线）
    h_size = 96 if is_douyin else 88
    h_font = get_font(h_size, bold=True)
    hl_y = top_y + 62
    line_h = int(h_size * 1.18)

    bar_h = line_h * 2 + 8
    draw.rectangle((left_x, hl_y + 6, left_x + 10, hl_y + bar_h), fill=(217, 93, 57, 255))
    tx = left_x + 36
    draw.text((tx, hl_y), line1[:10], font=h_font, fill=(20, 23, 31, 255))

    # 第 2 行支持暖陶红高亮词
    y2 = hl_y + line_h
    if line2_accent:
        draw.text((tx, y2), line2_accent, font=h_font, fill=(217, 93, 57, 255))
        aw, _ = _measure_text(draw, line2_accent, h_font)
        draw.text((tx + aw, y2), line2_suffix[:10], font=h_font, fill=(20, 23, 31, 255))
    else:
        draw.text((tx, y2), line2_suffix[:10], font=h_font, fill=(20, 23, 31, 255))

    # 副标题
    sub_font = get_font(38 if is_douyin else 35, bold=False)
    draw.text((tx, hl_y + bar_h + 26), subtitle[:24], font=sub_font, fill=(68, 64, 60, 255))

    # 底部深色毛玻璃胶囊条
    pill_h = 98
    pill_y = ch - (110 if is_douyin else 56) - pill_h
    draw.rounded_rectangle(
        (left_x, pill_y, cw - left_x, pill_y + pill_h),
        radius=24,
        fill=(20, 23, 31, 200),
        outline=(255, 255, 255, 46),
        width=2,
    )
    ft_font = get_font(30, bold=True)
    draw.text((left_x + 34, pill_y + 30), footer_text[:20], font=ft_font, fill=(245, 245, 244, 255))

    bd_font = get_font(28, bold=True)
    bw, bh = _measure_text(draw, footer_badge, bd_font)
    b_w = bw + 44
    b_h = bh + 22
    bx = cw - left_x - 24 - b_w
    by = pill_y + (pill_h - b_h) // 2
    draw.rounded_rectangle((bx, by, bx + b_w, by + b_h), radius=b_h // 2, fill=(217, 93, 57, 255))
    draw.text((bx + 22, by + 9), footer_badge, font=bd_font, fill=(255, 255, 255, 255))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    base.convert("RGB").save(out_path, quality=94)
    return out_path


# ---------------------------------------------------------------------------
# 脚本解析 / 自动配音 / AI 导演单 (remotion_props.json) 生成
# ---------------------------------------------------------------------------

def _pick_highlight(sentence: str) -> Optional[str]:
    for kw in HIGHLIGHT_KEYWORDS:
        if kw in sentence:
            return kw
    m = re.search(r"(\d+\s*[个条步招种倍%分钟秒])", sentence)
    return m.group(1) if m else None


def _parse_hook_title(script_path: Path) -> str:
    if not script_path.is_file():
        return "AI 自媒体工作台实测"
    text = script_path.read_text(encoding="utf-8")
    for line in text.splitlines():
        m = re.match(r"^\s*1\.\s*(.+)$", line)
        if m:
            title = re.sub(r"【.*?】|（.*?）", "", m.group(1)).replace("**", "").strip()
            if title:
                first_clause = re.split(r"[！!？?]", title)[0].strip()
                return first_clause if 6 <= len(first_clause) <= 22 else title[:22]
    return "AI 自媒体工作台实测"


def extract_spoken_lines(script_text: str) -> list[str]:
    body = script_text
    for marker in ("## 二、口播脚本", "## 口播脚本", "## 核心脚本", "### 口播脚本"):
        if marker in body:
            body = body.split(marker, 1)[1]
            break
    for end_marker in ("## 三、", "## 发布配套", "## 分镜", "## 配套信息"):
        if end_marker in body:
            body = body.split(end_marker, 1)[0]
            break

    lines: list[str] = []
    for raw in body.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("---") or line.startswith("|"):
            continue
        if re.match(r"^[-*]\s*(封面|简介|标签|标题|时间|时长|预计)", line):
            continue
        line = re.sub(r"`?\[[^\]]*\]`?", "", line)
        line = re.sub(r"（[^）]{1,18}）", "", line)
        line = re.sub(r"^>\s*|^\d+\.\s*", "", line)
        line = line.replace("**", "").replace("*", "").replace("`", "").strip()
        if len(line) < 2:
            continue
        for p in re.split(r"[。！？!?]+", line):
            cleaned = p.strip(" -—：:，,、")
            if len(cleaned) < 2:
                continue
            if len(cleaned) > 16 and "，" in cleaned:
                for sub in cleaned.split("，"):
                    sub = sub.strip(" -—：:，,、")
                    if len(sub) >= 2:
                        lines.append(sub)
            elif len(cleaned) > 16 and "、" in cleaned:
                lines.append(cleaned)
            else:
                lines.append(cleaned)
    return lines[:36]


def _try_edge_tts(lines: list[str], seg_dir: Path, ffmpeg: str, voice: str) -> Optional[list[tuple[Path, float]]]:
    try:
        import edge_tts  # type: ignore
    except ImportError:
        return None

    async def _gen_all() -> None:
        for i, line in enumerate(lines):
            mp3_path = seg_dir / f"seg_{i:03d}.mp3"
            await edge_tts.Communicate(line, voice=voice, rate="+8%").save(str(mp3_path))

    try:
        asyncio.run(_gen_all())
        out: list[tuple[Path, float]] = []
        for i in range(len(lines)):
            mp3 = seg_dir / f"seg_{i:03d}.mp3"
            wav = seg_dir / f"seg_{i:03d}.wav"
            subprocess.run(
                [ffmpeg, "-y", "-i", str(mp3), "-ar", "24000", "-ac", "1", str(wav)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            out.append((wav, probe_duration(wav, ffmpeg) or max(1.4, len(lines[i]) * 0.22)))
        return out
    except Exception:
        return None


def _try_system_tts(lines: list[str], seg_dir: Path, ffmpeg: str) -> Optional[list[tuple[Path, float]]]:
    try:
        if IS_WINDOWS:
            txt_list = seg_dir / "lines.txt"
            txt_list.write_text("\n".join(lines), encoding="utf-8")
            ps = f"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.Rate = 1
$lines = Get-Content -Path "{txt_list}" -Encoding UTF8
for ($i = 0; $i -lt $lines.Count; $i++) {{
    $out = Join-Path "{seg_dir}" ("seg_" + $i.ToString("000") + ".wav")
    $synth.SetOutputToWaveFile($out)
    $synth.Speak($lines[$i])
}}
$synth.Dispose()
"""
            subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
            out: list[tuple[Path, float]] = []
            for i in range(len(lines)):
                wav = seg_dir / f"seg_{i:03d}.wav"
                with wave.open(str(wav), "rb") as wf:
                    dur = wf.getnframes() / float(wf.getframerate())
                out.append((wav, dur))
            return out
        if IS_MACOS and shutil.which("say"):
            out = []
            for i, line in enumerate(lines):
                aiff = seg_dir / f"seg_{i:03d}.aiff"
                wav = seg_dir / f"seg_{i:03d}.wav"
                subprocess.run(["say", "-o", str(aiff), line], check=True)
                subprocess.run(
                    [ffmpeg, "-y", "-i", str(aiff), "-ar", "24000", "-ac", "1", str(wav)],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                out.append((wav, probe_duration(wav, ffmpeg) or max(1.4, len(line) * 0.22)))
            return out
    except Exception:
        return None
    return None


def _concat_wavs(wav_paths: list[Path], out_wav: Path, ffmpeg: str) -> None:
    list_txt = out_wav.parent / "_wav_list.txt"
    list_txt.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in wav_paths), encoding="utf-8")
    subprocess.run(
        [
            ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(list_txt),
            "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def _find_assets(work_dir: Path) -> tuple[Optional[Path], list[Path]]:
    assets_dir = work_dir / "assets"
    search_dirs = [assets_dir, work_dir] if assets_dir.is_dir() else [work_dir]
    exts = {".jpg", ".jpeg", ".png", ".webp"}

    cover: Optional[Path] = None
    brolls: list[Path] = []
    for d in search_dirs:
        for f in sorted(d.iterdir()):
            if not f.is_file() or f.suffix.lower() not in exts:
                continue
            low = f.name.lower()
            if low.startswith(("cover_douyin", "cover_xhs", "_")):
                continue
            if "cover" in low and cover is None:
                cover = f
            elif "storyboard" not in low:
                brolls.append(f)
        if cover or brolls:
            break
    if cover is None and brolls:
        cover = brolls[0]
    return cover, brolls


def _jumpcut_raw_video(raw_path: Path, out_jumpcut: Path, ffmpeg: str) -> tuple[list[dict[str, Any]], float]:
    """优先用 faster-whisper 获取精准句级时间戳；若未安装则降级 FFmpeg silencedetect 切气口。"""
    try:
        import numpy as np  # type: ignore
        from faster_whisper import WhisperModel  # type: ignore

        os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
        os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_wav = Path(tmp.name)
        try:
            subprocess.run(
                [ffmpeg, "-y", "-i", str(raw_path), "-vn", "-ac", "1", "-ar", "16000", "-sample_fmt", "s16", str(tmp_wav)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            with wave.open(str(tmp_wav), "rb") as wf:
                pcm = wf.readframes(wf.getnframes())
            audio_arr = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
        finally:
            tmp_wav.unlink(missing_ok=True)

        model = WhisperModel("base", device="cpu", compute_type="int8")
        segs_iter, info = model.transcribe(
            audio_arr, language="zh", vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 420, "speech_pad_ms": 120},
        )
        raw_segs = [
            {"start": max(0.0, float(s.start)), "end": max(float(s.start) + 0.1, float(s.end)), "text": (s.text or "").strip()}
            for s in segs_iter if (s.text or "").strip()
        ]
        duration = float(getattr(info, "duration", 0.0) or probe_duration(raw_path, ffmpeg))
        merged: list[dict[str, Any]] = []
        for s in raw_segs:
            if merged and (s["start"] - merged[-1]["end"]) < 0.35:
                merged[-1]["end"] = s["end"]
                merged[-1]["sub_segments"].append(s)
            else:
                merged.append({"start": max(0.0, s["start"] - 0.06), "end": min(duration, s["end"] + 0.06), "sub_segments": [s]})
        if not merged:
            merged = [{"start": 0.0, "end": max(1.0, duration), "sub_segments": []}]
    except Exception:
        # 轻量降级：FFmpeg silencedetect（零 Whisper 依赖）
        duration = probe_duration(raw_path, ffmpeg) or 10.0
        detect = subprocess.run(
            [ffmpeg, "-i", str(raw_path), "-af", "silencedetect=noise=-35dB:d=0.45", "-f", "null", "-"],
            capture_output=True, text=True,
        )
        silences: list[tuple[float, float]] = []
        cur_s: Optional[float] = None
        for line in (detect.stderr or "").splitlines():
            ms = re.search(r"silence_start:\s*([\d.]+)", line)
            if ms:
                cur_s = float(ms.group(1))
            me = re.search(r"silence_end:\s*([\d.]+)", line)
            if me and cur_s is not None:
                silences.append((cur_s, float(me.group(1))))
                cur_s = None
        if cur_s is not None:
            silences.append((cur_s, duration))
        merged = []
        cursor = 0.0
        for s0, s1 in silences:
            ed = min(duration, s0 + 0.08)
            if ed - cursor >= 0.25:
                merged.append({"start": max(0.0, cursor - 0.08), "end": ed, "sub_segments": []})
            cursor = max(cursor, s1)
        if duration - cursor >= 0.25:
            merged.append({"start": max(0.0, cursor - 0.08), "end": duration, "sub_segments": []})
        if not merged:
            merged = [{"start": 0.0, "end": duration, "sub_segments": []}]

    # 执行音画同步 Jump Cut 并规范为 1080×1920 30fps
    parts: list[str] = []
    concat_in: list[str] = []
    for i, seg in enumerate(merged):
        s, e = seg["start"], seg["end"]
        parts.append(
            f"[0:v]trim=start={s:.3f}:end={e:.3f},setpts=PTS-STARTPTS,"
            f"fps={FPS},scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT},setsar=1[v{i}];"
        )
        parts.append(f"[0:a]atrim=start={s:.3f}:end={e:.3f},asetpts=PTS-STARTPTS[a{i}];")
        concat_in.append(f"[v{i}][a{i}]")
    parts.append(f"{''.join(concat_in)}concat=n={len(merged)}:v=1:a=1[vout][aout]")
    subprocess.run(
        [
            ffmpeg, "-y", "-i", str(raw_path), "-filter_complex", "".join(parts),
            "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-preset", "fast",
            "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", str(out_jumpcut),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    remapped: list[dict[str, Any]] = []
    cursor = 0.0
    for seg in merged:
        dur = seg["end"] - seg["start"]
        subs = []
        for sub in seg["sub_segments"]:
            rs = max(0.0, sub["start"] - seg["start"])
            re_ = max(rs + 0.1, sub["end"] - seg["start"])
            subs.append({"start": cursor + rs, "end": cursor + re_, "text": sub["text"]})
        remapped.append({"new_start": cursor, "new_end": cursor + dur, "sub_segments": subs})
        cursor += dur
    return remapped, cursor


def prepare_director_props(
    work_dir: Path,
    source_name: str = "raw.mp4",
    audio_path: Optional[Path] = None,
    voice: str = "zh-CN-YunxiNeural",
) -> Path:
    """生成与 Remotion 完全兼容的统一 AI 导演时间轴 `remotion_props.json`。"""
    ffmpeg = find_ffmpeg()
    work_dir = work_dir.resolve()
    work_dir.mkdir(parents=True, exist_ok=True)

    script_path = work_dir / "script.md"
    raw_video = work_dir / source_name
    cover_img, broll_imgs = _find_assets(work_dir)
    title = _parse_hook_title(script_path)

    cuts: list[dict[str, Any]] = []
    captions: list[dict[str, Any]] = []
    video_src = ""
    audio_src = ""

    if raw_video.is_file():
        jumpcut = work_dir / "jumpcut.mp4"
        remapped, total_sec = _jumpcut_raw_video(raw_video, jumpcut, ffmpeg)
        video_src = "jumpcut.mp4"
        for idx, seg in enumerate(remapped):
            cuts.append({"startFrame": int(round(seg["new_start"] * FPS)), "zoom": 1.0 if idx % 2 == 0 else 1.09})
            for sub in seg["sub_segments"]:
                txt = sub["text"].strip()
                if not txt:
                    continue
                sf = int(round(sub["start"] * FPS))
                ef = max(sf + 8, int(round(sub["end"] * FPS)))
                item: dict[str, Any] = {"text": txt, "startFrame": sf, "endFrame": ef}
                hl = _pick_highlight(txt)
                if hl:
                    item["highlight"] = hl
                captions.append(item)
        # 若静音检测降级未产生字幕，用 script.md 按字数比例填充参考字幕供导演微调
        if not captions and script_path.is_file():
            lines = extract_spoken_lines(script_path.read_text(encoding="utf-8"))
            total_chars = max(1, sum(len(l) for l in lines))
            cur = 0.0
            for ln in lines:
                dur = total_sec * (len(ln) / total_chars)
                sf = int(round(cur * FPS))
                ef = max(sf + 8, int(round((cur + dur) * FPS)))
                item = {"text": ln, "startFrame": sf, "endFrame": ef}
                hl = _pick_highlight(ln)
                if hl:
                    item["highlight"] = hl
                captions.append(item)
                cur += dur
    else:
        # 无原片模式：用口播脚本生成配音与精准字幕，供全自动精装演示成片使用
        lines = extract_spoken_lines(script_path.read_text(encoding="utf-8")) if script_path.is_file() else [
            "一句话记灵感，AI 自动帮你写口播稿、做分镜和配图",
            "还能按导演时间轴自动标重点高亮、弹手绘卡片",
            "三分钟直接出一条 1080P 竖屏精装短视频",
        ]
        if not lines:
            lines = ["欢迎体验 Media Desk 自媒体工作台"]

        tmp_tts = work_dir / "_tts_tmp"
        tmp_tts.mkdir(parents=True, exist_ok=True)
        voice_wav = work_dir / "voiceover.wav"

        if audio_path and audio_path.is_file():
            subprocess.run(
                [ffmpeg, "-y", "-i", str(audio_path), "-ar", "24000", "-ac", "1", str(voice_wav)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            total_sec = probe_duration(voice_wav, ffmpeg) or sum(max(1.5, len(l) * 0.22) for l in lines)
            total_chars = max(1, sum(len(l) for l in lines))
            durations = [total_sec * (len(l) / total_chars) for l in lines]
        else:
            segs = _try_edge_tts(lines, tmp_tts, ffmpeg, voice=voice) or _try_system_tts(lines, tmp_tts, ffmpeg)
            if segs:
                _concat_wavs([p for p, _ in segs], voice_wav, ffmpeg)
                durations = [d for _, d in segs]
                total_sec = sum(durations)
            else:
                durations = [max(1.6, len(l) * 0.22) for l in lines]
                total_sec = sum(durations)
                subprocess.run(
                    [ffmpeg, "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", f"{total_sec:.2f}", "-c:a", "pcm_s16le", str(voice_wav)],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
        shutil.rmtree(tmp_tts, ignore_errors=True)
        audio_src = "voiceover.wav"

        cur = 0.0
        for idx, (ln, dur) in enumerate(zip(lines, durations)):
            sf = int(round(cur * FPS))
            ef = max(sf + 10, int(round((cur + dur) * FPS)))
            item = {"text": ln, "startFrame": sf, "endFrame": ef}
            hl = _pick_highlight(ln)
            if hl:
                item["highlight"] = hl
            captions.append(item)
            if idx % 3 == 0:
                cuts.append({"startFrame": sf, "zoom": 1.0 if (idx // 3) % 2 == 0 else 1.08})
            cur += dur

    total_frames = max(FPS * 4, int(round(total_sec * FPS)))
    if not cuts:
        cuts = [{"startFrame": 0, "zoom": 1.0}]

    # 自动分布 B-roll 圆角弹窗卡（跳过前 2.8 秒 Hook 区）
    brolls: list[dict[str, Any]] = []
    if broll_imgs:
        span = max(FPS * 3, min(FPS * 4, int(total_frames * 0.22)))
        for idx, img in enumerate(broll_imgs[:4]):
            rel = img.relative_to(work_dir).as_posix()
            ratio = 0.22 + (0.56 * idx / max(1, min(4, len(broll_imgs))))
            st = max(int(FPS * 2.8), min(max(int(FPS * 2.8), total_frames - span - 15), int(total_frames * ratio)))
            brolls.append({
                "imageSrc": rel,
                "label": f"核心要点 {idx + 1}",
                "startFrame": st,
                "durationFrames": span,
            })

    props: dict[str, Any] = {
        "title": title,
        "badgeText": "实用效率干货",
        "videoSrc": video_src,
        "audioSrc": audio_src,
        "coverBg": cover_img.relative_to(work_dir).as_posix() if cover_img else "",
        "fps": FPS,
        "durationInFrames": total_frames,
        "cuts": cuts,
        "captions": captions,
        "brolls": brolls,
        "cover": {
            "eyebrow": "实用效率工作流",
            "line1": title[:9] if len(title) > 9 else title,
            "line2Accent": "AI",
            "line2Suffix": " 自动出片实测",
            "subtitle": "写稿 · 切气口 · 重点高亮 · 一键成片",
            "footerText": "Media Desk 开源自媒体工作台",
            "footerBadge": "建议收藏",
        },
        "endCard": {
            "enabled": True,
            "durationFrames": FPS * 3,
            "title": "3 步跑通完整工作流",
            "bullets": [
                "发一句话灵感，自动产出标题、口播稿与配图",
                "AI 导演审片纠错字，自动标重点高亮与弹窗时机",
                "一键直出精装竖屏成片，或按需导出剪辑软件工程",
            ],
        },
    }

    props_path = work_dir / "remotion_props.json"
    props_path.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] 已生成统一 AI 导演单：{props_path}（{len(captions)} 条字幕，{len(brolls)} 张 B-roll 弹窗，总时长 {total_sec:.1f}s）")
    return props_path


# ---------------------------------------------------------------------------
# 1:1 精装导演视频渲染器（按 remotion_props.json 渲染 1080×1920 MP4）
# ---------------------------------------------------------------------------

def _resolve_local_file(work_dir: Path, rel_or_abs: str) -> Optional[Path]:
    if not rel_or_abs:
        return None
    p = Path(rel_or_abs)
    if p.is_file():
        return p
    cand = work_dir / rel_or_abs.lstrip("/\\")
    if cand.is_file():
        return cand
    # 兼容 Remotion 风格 current/jumpcut.mp4
    fallback = work_dir / Path(rel_or_abs).name
    if fallback.is_file():
        return fallback
    return None


def _build_demo_backdrop_video(work_dir: Path, cover_bg: Optional[Path], total_s: float, out_mp4: Path, ffmpeg: str) -> None:
    """无真人原片时生成高质感暗色毛玻璃氛围底视频（绝非简陋幻灯片）。"""
    bg_png = out_mp4.parent / "studio_backdrop.png"
    if cover_bg and cover_bg.is_file():
        with Image.open(cover_bg) as im:
            bg = _fit_cover_crop(im.convert("RGB"), WIDTH, HEIGHT, pos_y=0.5)
        bg = bg.filter(ImageFilter.GaussianBlur(14))
        dark = Image.new("RGBA", (WIDTH, HEIGHT), (18, 16, 15, 165))
        bg = bg.convert("RGBA")
        bg.alpha_composite(dark)
        bg.convert("RGB").save(bg_png, quality=92)
    else:
        bg = Image.new("RGB", (WIDTH, HEIGHT), (24, 21, 19))
        draw = ImageDraw.Draw(bg)
        for y in range(HEIGHT):
            t = y / HEIGHT
            c = (int(42 - 22 * t), int(36 - 18 * t), int(32 - 15 * t))
            draw.line([(0, y), (WIDTH, y)], fill=c)
        bg.save(bg_png, quality=92)

    subprocess.run(
        [
            ffmpeg, "-y", "-loop", "1", "-i", str(bg_png),
            "-t", f"{total_s:.2f}", "-r", str(FPS),
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "22", "-pix_fmt", "yuv420p", str(out_mp4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def render_from_director_props(work_dir: Path, out_name: str = "final_video.mp4") -> Path:
    """读取 remotion_props.json，1:1 渲染精装动效竖屏成片（+ 杂志感封面）。"""
    ffmpeg = find_ffmpeg()
    work_dir = work_dir.resolve()
    props_path = work_dir / "remotion_props.json"
    if not props_path.is_file():
        raise FileNotFoundError(f"未找到导演单：{props_path}，请先运行 --action prepare 或 --action demo。")

    props = json.loads(props_path.read_text(encoding="utf-8"))
    fps = int(props.get("fps", FPS) or FPS)
    main_frames = max(fps * 3, int(props.get("durationInFrames", fps * 10)))
    main_sec = main_frames / float(fps)

    end_card_cfg = props.get("endCard") or {}
    end_enabled = bool(end_card_cfg.get("enabled", False))
    end_sec = (int(end_card_cfg.get("durationFrames", fps * 3)) / float(fps)) if end_enabled else 0.0
    total_sec = main_sec + end_sec

    tmp_dir = work_dir / "_render_tmp"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # 1. 解析主视频与音频
    video_file = _resolve_local_file(work_dir, str(props.get("videoSrc", "")))
    audio_file = _resolve_local_file(work_dir, str(props.get("audioSrc", "")))
    cover_bg = _resolve_local_file(work_dir, str(props.get("coverBg", "")))
    if cover_bg is None:
        cover_bg, _ = _find_assets(work_dir)

    if video_file and video_file.is_file():
        # 按 cuts 对主视频应用 1.0 <-> 1.09 推拉景别
        base_video = tmp_dir / "base_cuts.mp4"
        cuts = props.get("cuts") or [{"startFrame": 0, "zoom": 1.0}]
        clean_cuts: list[tuple[float, float]] = []
        for c in sorted(cuts, key=lambda x: int(x.get("startFrame", 0))):
            st = max(0.0, int(c.get("startFrame", 0)) / float(fps))
            zm = float(c.get("zoom", 1.0) or 1.0)
            if not clean_cuts:
                clean_cuts.append((0.0, zm))
            elif st - clean_cuts[-1][0] >= 0.35 and st < main_sec - 0.15:
                clean_cuts.append((st, zm))
        if not clean_cuts:
            clean_cuts = [(0.0, 1.0)]

        vparts: list[str] = []
        vconcat: list[str] = []
        for i, (st, zm) in enumerate(clean_cuts):
            ed = clean_cuts[i + 1][0] if i + 1 < len(clean_cuts) else main_sec
            zw = int(round(WIDTH * zm))
            zh = int(round(HEIGHT * zm))
            vparts.append(
                f"[0:v]trim=start={st:.3f}:end={ed:.3f},setpts=PTS-STARTPTS,"
                f"scale={zw}:{zh}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT}:(iw-{WIDTH})/2:(ih-{HEIGHT})*0.38,setsar=1[v{i}];"
            )
            vconcat.append(f"[v{i}]")
        vparts.append(f"{''.join(vconcat)}concat=n={len(clean_cuts)}:v=1:a=0[vout]")
        subprocess.run(
            [
                ffmpeg, "-y", "-i", str(video_file), "-filter_complex", "".join(vparts),
                "-map", "[vout]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(base_video),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        audio_input = video_file
    else:
        base_video = tmp_dir / "base_backdrop.mp4"
        _build_demo_backdrop_video(work_dir, cover_bg, total_sec, base_video, ffmpeg)
        if not audio_file or not audio_file.is_file():
            audio_file = tmp_dir / "silent.wav"
            subprocess.run(
                [ffmpeg, "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", f"{total_sec:.2f}", "-c:a", "pcm_s16le", str(audio_file)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        audio_input = audio_file

    # 若启用了片尾 3 秒收藏清单卡且原主视频比 total_sec 短，延长末尾定格帧
    if end_enabled and video_file and video_file.is_file():
        ext_video = tmp_dir / "base_extended.mp4"
        subprocess.run(
            [
                ffmpeg, "-y", "-i", str(base_video),
                "-vf", f"tpad=stop_mode=clone:stop_duration={end_sec:.2f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(ext_video),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        base_video = ext_video

    # 2. 预渲染所有精装 RGBA 叠加图层（Pillow 极速渲染，耗时 < 1 秒）
    vignette_png = render_vignette_png(tmp_dir / "vignette.png")
    prog_png = render_progress_bar_png(tmp_dir / "progress.png")
    hook_png = render_hook_card_png(str(props.get("title", "")), str(props.get("badgeText", "")), tmp_dir / "hook.png")

    # B-roll 圆角弹窗卡
    broll_layers: list[tuple[Path, float, float]] = []
    for idx, br in enumerate(props.get("brolls") or []):
        img_p = _resolve_local_file(work_dir, str(br.get("imageSrc", "")))
        if not img_p:
            continue
        st = max(0.0, int(br.get("startFrame", 0)) / float(fps))
        dur = max(1.0, int(br.get("durationFrames", fps * 3)) / float(fps))
        ed = min(main_sec, st + dur)
        if ed <= st + 0.3:
            continue
        card_png = render_broll_card_png(img_p, str(br.get("label", "")), tmp_dir / f"broll_{idx:02d}.png")
        broll_layers.append((card_png, st, ed))

    # 字幕流（concat 拼接所有预渲染好的金黄高亮圆角字幕 PNG，仅占 1 个 FFmpeg 输入！）
    empty_cap_png = render_caption_png("", None, tmp_dir / "cap_empty.png")
    cap_entries: list[tuple[Path, float]] = []
    cap_cursor = 0.0
    captions = sorted(props.get("captions") or [], key=lambda x: int(x.get("startFrame", 0)))
    for idx, cap in enumerate(captions):
        st = max(cap_cursor, int(cap.get("startFrame", 0)) / float(fps))
        ed = min(main_sec, int(cap.get("endFrame", 0)) / float(fps))
        if ed <= st + 0.12:
            continue
        if st - cap_cursor > 0.04:
            cap_entries.append((empty_cap_png, st - cap_cursor))
        c_png = render_caption_png(str(cap.get("text", "")), cap.get("highlight"), tmp_dir / f"cap_{idx:03d}.png")
        cap_entries.append((c_png, ed - st))
        cap_cursor = ed
    if total_sec - cap_cursor > 0.05:
        cap_entries.append((empty_cap_png, total_sec - cap_cursor))
    if not cap_entries:
        cap_entries = [(empty_cap_png, total_sec)]

    cap_list_txt = tmp_dir / "captions_concat.txt"
    cap_lines: list[str] = []
    for png, dur in cap_entries:
        cap_lines.append(f"file '{png.resolve().as_posix()}'")
        cap_lines.append(f"duration {dur:.3f}")
    cap_lines.append(f"file '{cap_entries[-1][0].resolve().as_posix()}'")
    cap_list_txt.write_text("\n".join(cap_lines), encoding="utf-8")

    # 3. 组装单次 FFmpeg 多层精装合成滤镜图
    inputs: list[str] = [
        "-i", str(base_video),        # 0: 主视频
        "-i", str(audio_input),       # 1: 音轨
        "-i", str(vignette_png),      # 2: 暗角 + 进度条底槽
        "-i", str(prog_png),          # 3: 顶部暖金渐变进度条
        "-i", str(hook_png),          # 4: 开场 Hook 卡片
        "-f", "concat", "-safe", "0", "-i", str(cap_list_txt),  # 5: 关键词高亮圆角字幕轨
    ]
    next_idx = 6
    broll_indices: list[tuple[int, float, float]] = []
    for png, st, ed in broll_layers:
        inputs.extend(["-i", str(png)])
        broll_indices.append((next_idx, st, ed))
        next_idx += 1

    end_idx: Optional[int] = None
    if end_enabled:
        end_png = render_end_checklist_card_png(
            str(end_card_cfg.get("title", "3 步跑通完整工作流")),
            list(end_card_cfg.get("bullets") or []),
            tmp_dir / "end_card.png",
        )
        inputs.extend(["-i", str(end_png)])
        end_idx = next_idx
        next_idx += 1

    fchains: list[str] = []
    cur = "[0:v]"
    # 暗角渐变
    fchains.append(f"{cur}[2:v]overlay=0:0[v_vig]")
    cur = "[v_vig]"
    # 顶部动态暖金进度条（从 -W 匀速推进到 0）
    fchains.append(f"{cur}[3:v]overlay=x='-W+W*min(1,t/{total_sec:.3f})':y=0[v_prog]")
    cur = "[v_prog]"
    # 开场 Hook 卡片（前 2.6s，带滑入动效）
    hook_end = min(2.6, main_sec)
    fchains.append(
        f"{cur}[4:v]overlay=x=0:y='118-38*(1-min(1,t/0.26))':enable='between(t,0,{hook_end:.3f})'[v_hook]"
    )
    cur = "[v_hook]"
    # B-roll 圆角弹窗卡（带向上滑入动效）
    for i, (b_idx, st, ed) in enumerate(broll_indices):
        nxt = f"[v_br{i}]"
        fchains.append(
            f"{cur}[{b_idx}:v]overlay=x=0:y='210+64*(1-min(1,(t-{st:.3f})/0.25))':enable='between(t,{st:.3f},{ed:.3f})'{nxt}"
        )
        cur = nxt
    # 底部圆角金黄高亮字幕条（位于底部安全区 y=1480）
    fchains.append(f"{cur}[5:v]overlay=x=0:y=1470:shortest=0[v_cap]")
    cur = "[v_cap]"
    # 片尾 3 秒可截图收藏清单卡
    if end_idx is not None:
        fchains.append(f"{cur}[{end_idx}:v]overlay=0:0:enable='gte(t,{main_sec:.3f})'[v_final]")
        cur = "[v_final]"

    out_mp4 = work_dir / out_name
    cmd = [
        ffmpeg, "-y",
        *inputs,
        "-filter_complex", ";".join(fchains),
        "-map", cur,
        "-map", "1:a?",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(fps),
        "-c:a", "aac", "-b:a", "192k",
        "-af", f"apad=whole_dur={total_sec:.2f}",
        "-t", f"{total_sec:.2f}",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 同步生成两版暖陶红杂志感封面
    render_covers_from_props(work_dir, props)
    shutil.rmtree(tmp_dir, ignore_errors=True)
    print(f"[OK] 已渲染完成精装导演成片：{out_mp4}（1080×1920, {total_sec:.1f}s）")
    return out_mp4


def render_covers_from_props(work_dir: Path, props: Optional[dict[str, Any]] = None) -> tuple[Path, Path]:
    if props is None:
        props_path = work_dir / "remotion_props.json"
        props = json.loads(props_path.read_text(encoding="utf-8")) if props_path.is_file() else {}
    cover_bg = _resolve_local_file(work_dir, str(props.get("coverBg", "")))
    if cover_bg is None:
        cover_bg, _ = _find_assets(work_dir)
    c_cfg = props.get("cover") or {}
    title = str(props.get("title", "AI 自媒体工作台"))

    kw = dict(
        eyebrow=str(c_cfg.get("eyebrow", "实用效率工作流")),
        line1=str(c_cfg.get("line1", title[:9])),
        line2_accent=str(c_cfg.get("line2Accent", "AI")),
        line2_suffix=str(c_cfg.get("line2Suffix", " 自动出片实测")),
        subtitle=str(c_cfg.get("subtitle", "写稿 · 切气口 · 重点高亮 · 一键成片")),
        footer_text=str(c_cfg.get("footerText", "Media Desk 开源自媒体工作台")),
        footer_badge=str(c_cfg.get("footerBadge", "建议收藏")),
    )
    out_dy = render_editorial_cover(cover_bg, work_dir / "cover_douyin.jpg", variant="douyin", **kw)
    out_xhs = render_editorial_cover(cover_bg, work_dir / "cover_xhs.jpg", variant="xhs", **kw)
    print(f"[OK] 已合成杂志感封面：{out_dy.name} (9:16) & {out_xhs.name} (3:4)")
    return out_dy, out_xhs


def main() -> None:
    parser = argparse.ArgumentParser(description="Media Desk 统一 AI 导演精装渲染与封面合成引擎")
    parser.add_argument("--dir", default=".", help="草稿目录（默认当前目录）")
    parser.add_argument(
        "--action",
        choices=("prepare", "render", "cover", "demo"),
        default="demo",
        help="prepare: 生成导演单 remotion_props.json; render: 按导演单渲染成片与封面; cover: 仅合成杂志封面; demo: 一键全跑",
    )
    parser.add_argument("--source", default="raw.mp4", help="真人原片文件名（如有）")
    parser.add_argument("--audio", default="", help="可选：外部配音音频路径（如 Agent 内置 TTS 生成的 mp3/wav）")
    parser.add_argument("--voice", default="zh-CN-YunxiNeural", help="edge-tts 中文音色名称")
    parser.add_argument("--out", default="final_video.mp4", help="输出视频文件名")
    args = parser.parse_args()

    work_dir = Path(args.dir)
    audio_p = Path(args.audio) if args.audio else None

    if args.action == "prepare":
        prepare_director_props(work_dir, source_name=args.source, audio_path=audio_p, voice=args.voice)
    elif args.action == "render":
        render_from_director_props(work_dir, out_name=args.out)
    elif args.action == "cover":
        render_covers_from_props(work_dir)
    else:
        prepare_director_props(work_dir, source_name=args.source, audio_path=audio_p, voice=args.voice)
        render_from_director_props(work_dir, out_name=args.out)


if __name__ == "__main__":
    main()
