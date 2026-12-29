"""Media Desk V3 — 16:9 Editorial Stage Renderer & 9:16 Vertical Wrapper.

Zero-Node / CPU-friendly Python + Pillow + NumPy + FFmpeg renderer inspired by
high-density editorial motion essays (16:9 textured paper/dark-gold stage,
left-side circular talking-head PiP, 1.5–2.5s spring-animated visual beats,
restrained bottom pill captions) plus one-click 9:16 vertical black-frame wrap.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ---------------------------------------------------------------------------
# Spring & Easing Physics (aligned with templates/visual-styles/motion-contract.md)
# ---------------------------------------------------------------------------

def spring_overshoot(t: float, duration: float = 0.45) -> float:
    """Underdamped spring curve with subtle anticipation & overshoot (0 -> 1)."""
    if t <= 0:
        return 0.0
    if t >= duration:
        return 1.0
    x = t / duration
    # Smooth underdamped spring: 1 - e^(-6x) * cos(2.6*pi*x)
    val = 1.0 - math.exp(-6.2 * x) * math.cos(2.3 * math.pi * x)
    return max(0.0, val)


def ease_out_cubic(t: float, duration: float = 0.35) -> float:
    if t <= 0:
        return 0.0
    if t >= duration:
        return 1.0
    x = t / duration
    return 1.0 - (1.0 - x) ** 3


# ---------------------------------------------------------------------------
# Font Loader (Windows Chinese-safe)
# ---------------------------------------------------------------------------

_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}

FONT_CANDIDATES_BOLD = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
]
FONT_CANDIDATES_REG = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\arial.ttf",
]


def get_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    key = ("b" if bold else "r", size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    candidates = FONT_CANDIDATES_BOLD if bold else FONT_CANDIDATES_REG
    for path in candidates:
        if Path(path).is_file():
            font = ImageFont.truetype(path, size)
            _FONT_CACHE[key] = font
            return font
    font = ImageFont.load_default()
    _FONT_CACHE[key] = font
    return font


# ---------------------------------------------------------------------------
# Textured Backdrops (Cached once per run)
# ---------------------------------------------------------------------------

def build_paper_backdrop(w: int, h: int) -> Image.Image:
    """Warm parchment paper texture with subtle radial vignette."""
    rng = np.random.default_rng(42)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - w * 0.5) / (w * 0.55)
    ny = (yy - h * 0.5) / (h * 0.55)
    dist2 = np.clip(nx * nx + ny * ny, 0.0, 1.8)
    vig = 1.0 - 0.14 * dist2

    noise = rng.normal(0.0, 2.8, (h, w, 1)).astype(np.float32)
    base = np.zeros((h, w, 3), dtype=np.float32)
    base[:, :, 0] = 244 * vig
    base[:, :, 1] = 239 * vig
    base[:, :, 2] = 225 * vig
    arr = np.clip(base + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB").convert("RGBA")


def build_dark_backdrop(w: int, h: int) -> Image.Image:
    """Deep charcoal-gold studio backdrop with soft top-center spotlight."""
    rng = np.random.default_rng(7)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - w * 0.52) / (w * 0.45)
    ny = (yy - h * 0.35) / (h * 0.55)
    spot = np.exp(-0.9 * (nx * nx + ny * ny))

    noise = rng.normal(0.0, 1.8, (h, w, 1)).astype(np.float32)
    base = np.zeros((h, w, 3), dtype=np.float32)
    base[:, :, 0] = 16 + 26 * spot
    base[:, :, 1] = 15 + 22 * spot
    base[:, :, 2] = 14 + 14 * spot
    arr = np.clip(base + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB").convert("RGBA")


# ---------------------------------------------------------------------------
# Circular Talking-Head PiP Helper
# ---------------------------------------------------------------------------

def make_circle_mask(size: int) -> Image.Image:
    mask = Image.new("L", (size * 2, size * 2), 0)
    d = ImageDraw.Draw(mask)
    d.ellipse((0, 0, size * 2 - 1, size * 2 - 1), fill=255)
    return mask.resize((size, size), Image.Resampling.LANCZOS)


def build_placeholder_avatar(size: int, t: float) -> Image.Image:
    """Clean studio portrait placeholder when no A-roll video is supplied."""
    img = Image.new("RGBA", (size, size), (232, 229, 222, 255))
    d = ImageDraw.Draw(img)
    # Subtle studio wall gradient circles
    d.ellipse((size * 0.1, size * 0.05, size * 0.9, size * 0.85), fill=(242, 240, 235, 255))
    # Shoulders
    d.ellipse((size * 0.14, size * 0.64, size * 0.86, size * 1.18), fill=(52, 58, 68, 255))
    # Collar
    d.polygon(
        [(size * 0.40, size * 0.68), (size * 0.50, size * 0.82), (size * 0.60, size * 0.68)],
        fill=(245, 245, 245, 255),
    )
    # Head (slight natural breathing bob)
    bob = int(math.sin(t * 2.4) * 2.5)
    d.ellipse((size * 0.31, size * 0.20 + bob, size * 0.69, size * 0.62 + bob), fill=(224, 186, 158, 255))
    # Hair
    d.chord((size * 0.29, size * 0.16 + bob, size * 0.71, size * 0.52 + bob), 180, 360, fill=(36, 32, 30, 255))
    # Eyes & subtle mouth pulse
    d.ellipse((size * 0.40, size * 0.37 + bob, size * 0.44, size * 0.41 + bob), fill=(32, 30, 28, 255))
    d.ellipse((size * 0.56, size * 0.37 + bob, size * 0.60, size * 0.41 + bob), fill=(32, 30, 28, 255))
    mouth_h = 3 + int(abs(math.sin(t * 9.0)) * 5)
    d.rounded_rectangle(
        (size * 0.45, size * 0.49 + bob, size * 0.55, size * 0.49 + bob + mouth_h),
        radius=3,
        fill=(155, 86, 76, 255),
    )
    return img


def composite_circular_pip(
    canvas: Image.Image,
    avatar_img: Image.Image,
    cx: int,
    cy: int,
    diameter: int,
    scale: float,
    circle_mask: Image.Image,
) -> None:
    if scale <= 0.02:
        return
    d_cur = max(16, int(diameter * scale))
    # Soft drop shadow
    shadow = Image.new("RGBA", (d_cur + 60, d_cur + 60), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.ellipse((30, 38, 30 + d_cur, 38 + d_cur), fill=(15, 14, 12, 95))
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))
    canvas.alpha_composite(shadow, (cx - d_cur // 2 - 30, cy - d_cur // 2 - 30))

    # Avatar masked into circle
    av = avatar_img.resize((d_cur, d_cur), Image.Resampling.LANCZOS)
    mask = circle_mask.resize((d_cur, d_cur), Image.Resampling.LANCZOS)
    ring = Image.new("RGBA", (d_cur + 12, d_cur + 12), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.ellipse((0, 0, d_cur + 11, d_cur + 11), fill=(255, 255, 255, 235))
    ring.paste(av, (6, 6), mask)
    canvas.alpha_composite(ring, (cx - (d_cur + 12) // 2, cy - (d_cur + 12) // 2))


# ---------------------------------------------------------------------------
# Card & Shadow Primitives
# ---------------------------------------------------------------------------

def draw_shadowed_card(
    canvas: Image.Image,
    card: Image.Image,
    cx: int,
    cy: int,
    angle: float = 0.0,
    scale: float = 1.0,
    shadow_alpha: int = 85,
) -> None:
    if scale <= 0.02:
        return
    cw = max(8, int(card.width * scale))
    ch = max(8, int(card.height * scale))
    c_img = card.resize((cw, ch), Image.Resampling.LANCZOS)
    if abs(angle) > 0.1:
        c_img = c_img.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)

    # Drop shadow from alpha channel
    pad = 44
    sh = Image.new("RGBA", (c_img.width + pad * 2, c_img.height + pad * 2), (0, 0, 0, 0))
    alpha = c_img.split()[-1]
    dark = Image.new("RGBA", c_img.size, (12, 11, 10, shadow_alpha))
    sh.paste(dark, (pad, pad + 14), alpha)
    sh = sh.filter(ImageFilter.GaussianBlur(16))

    x0 = cx - c_img.width // 2
    y0 = cy - c_img.height // 2
    canvas.alpha_composite(sh, (x0 - pad, y0 - pad))
    canvas.alpha_composite(c_img, (x0, y0))


# ---------------------------------------------------------------------------
# 6 Visual Beat Renderers (Reference 1: 硅基老友 Editorial Style)
# ---------------------------------------------------------------------------

def draw_beat_hero_card(canvas: Image.Image, beat: dict[str, Any], local_t: float) -> None:
    s = spring_overshoot(local_t, 0.45)
    # Left-center gold headline
    draw = ImageDraw.Draw(canvas)
    f_big = get_font(104, bold=True)
    f_sub = get_font(34, bold=True)
    title = beat.get("headline", "H100")
    sub = beat.get("subhead", "NVIDIA · 算力底座")
    tx = int(580 - (1.0 - s) * 40)
    draw.text((tx, 390), title, font=f_big, fill=(214, 178, 112, int(255 * min(1.0, s))))
    draw.text((tx + 6, 515), sub, font=f_sub, fill=(195, 190, 178, int(230 * min(1.0, s))))

    # Right stylized hardware/product card
    card = Image.new("RGBA", (540, 340), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle((0, 0, 539, 339), radius=24, fill=(38, 34, 28, 255), outline=(196, 158, 92, 220), width=3)
    # Inner chip graphic
    cd.rounded_rectangle((170, 85, 370, 255), radius=16, fill=(22, 24, 28, 255), outline=(120, 165, 130, 255), width=3)
    cd.rounded_rectangle((210, 120, 330, 220), radius=10, fill=(48, 52, 58, 255), outline=(214, 178, 112, 255), width=2)
    for i in range(6):
        x = 188 + i * 32
        cd.rectangle((x, 62, x + 12, 85), fill=(214, 178, 112, 220))
        cd.rectangle((x, 255, x + 12, 278), fill=(214, 178, 112, 220))
    cd.text((228, 154), "AI", font=get_font(42, True), fill=(235, 206, 145, 255))
    draw_shadowed_card(canvas, card, 1340, 500, angle=-2.5, scale=0.88 + 0.12 * s)

    # Kraft-paper price tape tag popping in at 0.25s
    s_tag = spring_overshoot(local_t - 0.22, 0.35)
    if s_tag > 0.02:
        tag = Image.new("RGBA", (310, 86), (0, 0, 0, 0))
        td = ImageDraw.Draw(tag)
        td.rounded_rectangle((0, 0, 309, 85), radius=10, fill=(238, 214, 152, 255), outline=(196, 165, 98, 255), width=2)
        tag_text = beat.get("tag", "¥200,000+")
        td.text((34, 20), tag_text, font=get_font(42, True), fill=(58, 36, 18, 255))
        draw_shadowed_card(canvas, tag, 1520, 335, angle=4.5, scale=s_tag)


def draw_beat_calendar(canvas: Image.Image, beat: dict[str, Any], local_t: float) -> None:
    s = spring_overshoot(local_t, 0.42)
    card = Image.new("RGBA", (320, 340), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle((0, 18, 319, 339), radius=34, fill=(255, 255, 255, 255), outline=(228, 223, 212, 255), width=3)
    cd.rounded_rectangle((0, 18, 319, 108), radius=34, fill=(198, 56, 48, 255))
    cd.rectangle((0, 74, 319, 108), fill=(198, 56, 48, 255))
    # Calendar rings
    cd.rounded_rectangle((74, 0, 102, 46), radius=12, fill=(75, 72, 68, 255))
    cd.rounded_rectangle((218, 0, 246, 46), radius=12, fill=(75, 72, 68, 255))
    label = beat.get("label", "前几天")
    sub = beat.get("sub", "换了套餐")
    f_main = get_font(62, True)
    bbox = cd.textbbox((0, 0), label, font=f_main)
    tw = bbox[2] - bbox[0]
    cd.text(((320 - tw) // 2, 155), label, font=f_main, fill=(38, 36, 34, 255))
    f_sub = get_font(26, False)
    sb = cd.textbbox((0, 0), sub, font=f_sub)
    cd.text(((320 - (sb[2] - sb[0])) // 2, 250), sub, font=f_sub, fill=(135, 130, 122, 255))
    draw_shadowed_card(canvas, card, 1140, 505, angle=0.0, scale=s)


def draw_beat_stamp_card(canvas: Image.Image, beat: dict[str, Any], local_t: float) -> None:
    s_card = spring_overshoot(local_t, 0.38)
    card = Image.new("RGBA", (380, 440), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle((0, 0, 379, 439), radius=34, fill=(26, 27, 30, 255), outline=(66, 68, 74, 255), width=3)
    # Minimal emblem
    cd.ellipse((145, 58, 235, 148), outline=(220, 222, 226, 230), width=5)
    cd.text((170, 82), "AI", font=get_font(36, True), fill=(235, 236, 240, 255))
    title = beat.get("card_title", "GPT Pro")
    tier = beat.get("tier", "20X")
    tb = cd.textbbox((0, 0), title, font=get_font(44, True))
    cd.text(((380 - (tb[2] - tb[0])) // 2, 185), title, font=get_font(44, True), fill=(238, 238, 240, 255))
    # Tier pill
    cd.rounded_rectangle((115, 315, 265, 380), radius=18, fill=(46, 48, 54, 255), outline=(95, 98, 106, 255), width=2)
    pb = cd.textbbox((0, 0), tier, font=get_font(36, True))
    cd.text(((380 - (pb[2] - pb[0])) // 2, 326), tier, font=get_font(36, True), fill=(235, 235, 235, 255))

    draw_shadowed_card(canvas, card, 1140, 515, angle=6.5, scale=s_card)

    # Red stamp slams onto card at t = 0.28s
    s_stamp = spring_overshoot(local_t - 0.28, 0.32)
    if s_stamp > 0.02:
        stamp = Image.new("RGBA", (340, 108), (0, 0, 0, 0))
        sd = ImageDraw.Draw(stamp)
        sd.rounded_rectangle((0, 0, 339, 107), radius=14, fill=(252, 245, 244, 248), outline=(204, 48, 42, 255), width=5)
        st_text = beat.get("stamp", "× 已退订")
        sb = sd.textbbox((0, 0), st_text, font=get_font(52, True))
        sd.text(((340 - (sb[2] - sb[0])) // 2, 20), st_text, font=get_font(52, True), fill=(204, 48, 42, 255))
        # Slam from 1.5x down to 1.0x
        slam_scale = 1.45 - 0.45 * min(1.08, s_stamp)
        draw_shadowed_card(canvas, stamp, 1140, 520, angle=6.5, scale=slam_scale, shadow_alpha=70)


def draw_beat_arrow_compare(canvas: Image.Image, beat: dict[str, Any], local_t: float) -> None:
    s = ease_out_cubic(local_t, 0.40)
    # Left old card shifts left
    old_x = int(1140 - 300 * s)
    old_card = Image.new("RGBA", (300, 350), (0, 0, 0, 0))
    od = ImageDraw.Draw(old_card)
    od.rounded_rectangle((0, 0, 299, 349), radius=28, fill=(26, 27, 30, 255), outline=(66, 68, 74, 255), width=3)
    od.text((76, 85), beat.get("old_title", "GPT Pro"), font=get_font(38, True), fill=(220, 220, 224, 255))
    od.rounded_rectangle((36, 155, 264, 225), radius=12, fill=(252, 245, 244, 245), outline=(204, 48, 42, 255), width=4)
    od.text((62, 168), beat.get("old_stamp", "× 已退订"), font=get_font(40, True), fill=(204, 48, 42, 255))
    draw_shadowed_card(canvas, old_card, old_x, 515, angle=5.0, scale=1.0)

    # Animated arrow
    draw = ImageDraw.Draw(canvas)
    arr_p = ease_out_cubic(local_t - 0.15, 0.30)
    if arr_p > 0.02:
        x1 = 1020
        x2 = int(1020 + 130 * arr_p)
        draw.line((x1, 515, x2, 515), fill=(68, 64, 58, 230), width=6)
        if arr_p > 0.7:
            draw.polygon([(x2 + 12, 515), (x2 - 10, 500), (x2 - 10, 530)], fill=(68, 64, 58, 230))

    # Right new webpage pricing card
    s_new = spring_overshoot(local_t - 0.25, 0.42)
    if s_new > 0.02:
        new_card = Image.new("RGBA", (500, 360), (0, 0, 0, 0))
        nd = ImageDraw.Draw(new_card)
        nd.rounded_rectangle((0, 0, 499, 359), radius=24, fill=(255, 255, 255, 255), outline=(216, 214, 208, 255), width=3)
        # Browser dots
        for idx, col in enumerate([(235, 95, 87), (244, 189, 79), (98, 197, 84)]):
            nd.ellipse((24 + idx * 24, 20, 38 + idx * 24, 34), fill=col + (255,))
        nd.line((0, 52, 499, 52), fill=(235, 233, 228, 255), width=2)
        nd.text((34, 78), beat.get("new_title", "Gemini Ultra"), font=get_font(44, True), fill=(32, 34, 40, 255))
        nd.text((34, 142), beat.get("new_sub", "20X 额度 · 含 Flow / Veo / Deep Think"), font=get_font(24, False), fill=(104, 108, 118, 255))
        # Highlight box
        nd.rounded_rectangle((34, 202, 466, 318), radius=16, fill=(246, 249, 255, 255), outline=(66, 133, 244, 220), width=3)
        nd.text((58, 224), beat.get("new_highlight", "升级方案已激活"), font=get_font(34, True), fill=(36, 98, 212, 255))
        nd.text((58, 274), "Full Ecosystem Access", font=get_font(22, False), fill=(110, 128, 165, 255))
        draw_shadowed_card(canvas, new_card, 1455, 515, angle=-1.5, scale=s_new)

        # Red corner ribbon badge
        badge = Image.new("RGBA", (175, 56), (0, 0, 0, 0))
        bd = ImageDraw.Draw(badge)
        bd.rounded_rectangle((0, 0, 174, 55), radius=12, fill=(208, 52, 46, 255))
        bd.text((22, 11), beat.get("badge", "Ultra 20X"), font=get_font(28, True), fill=(255, 255, 255, 255))
        draw_shadowed_card(canvas, badge, 1660, 355, angle=5.0, scale=s_new, shadow_alpha=60)


def draw_beat_thought_bubble(canvas: Image.Image, beat: dict[str, Any], local_t: float) -> None:
    draw = ImageDraw.Draw(canvas)
    # 3 small dotted thought circles from circular PiP (x~520) -> center pill (x~1140)
    dots = [(605, 525, 10, 0.05), (665, 515, 16, 0.14), (740, 505, 24, 0.24)]
    for dx, dy, r, delay in dots:
        sd = spring_overshoot(local_t - delay, 0.28)
        if sd > 0.05:
            rr = int(r * sd)
            draw.ellipse((dx - rr, dy - rr, dx + rr, dy + rr), fill=(255, 255, 255, 235), outline=(195, 188, 172, 255), width=3)

    # Soft rounded pill with rotating 4-point star
    s_pill = spring_overshoot(local_t - 0.20, 0.42)
    if s_pill > 0.02:
        pill = Image.new("RGBA", (540, 310), (0, 0, 0, 0))
        pd = ImageDraw.Draw(pill)
        pd.rounded_rectangle((0, 0, 539, 309), radius=110, fill=(255, 253, 246, 255), outline=(222, 212, 186, 255), width=4)
        # Subtle orbital arcs
        ang = local_t * 65.0
        pd.arc((180, 65, 360, 245), start=ang, end=ang + 115, fill=(208, 174, 104, 235), width=5)
        pd.arc((180, 65, 360, 245), start=ang + 180, end=ang + 295, fill=(208, 174, 104, 235), width=5)
        # 4-point sparkle star in center
        cx, cy = 270, 155
        pts = [
            (cx, cy - 48), (cx + 14, cy - 14),
            (cx + 48, cy), (cx + 14, cy + 14),
            (cx, cy + 48), (cx - 14, cy + 14),
            (cx - 48, cy), (cx - 14, cy - 14),
        ]
        pd.polygon(pts, fill=(66, 133, 244, 255))
        draw_shadowed_card(canvas, pill, 1145, 505, angle=0.0, scale=s_pill)


def draw_beat_spotlight_doc(canvas: Image.Image, beat: dict[str, Any], local_t: float) -> None:
    s = spring_overshoot(local_t, 0.45)
    doc = Image.new("RGBA", (860, 660), (0, 0, 0, 0))
    dd = ImageDraw.Draw(doc)
    dd.rounded_rectangle((0, 0, 859, 659), radius=24, fill=(252, 252, 250, 255), outline=(210, 210, 206, 255), width=3)
    # macOS top bar
    dd.rounded_rectangle((0, 0, 859, 54), radius=24, fill=(240, 240, 238, 255))
    dd.rectangle((0, 32, 859, 54), fill=(240, 240, 238, 255))
    for i, col in enumerate([(235, 95, 87), (244, 189, 79), (98, 197, 84)]):
        dd.ellipse((24 + i * 24, 18, 38 + i * 24, 32), fill=col + (255,))
    dd.text((310, 14), beat.get("doc_url", "one.google.com/ai-ultra"), font=get_font(22, False), fill=(120, 122, 128, 255))

    # Animated yellow highlighter sweeps
    hl1 = ease_out_cubic(local_t - 0.35, 0.45)
    hl2 = ease_out_cubic(local_t - 0.70, 0.45)
    if hl1 > 0.01:
        dd.rounded_rectangle((74, 194, int(74 + 620 * hl1), 246), radius=8, fill=(255, 224, 92, 185))
    if hl2 > 0.01:
        dd.rounded_rectangle((74, 344, int(74 + 540 * hl2), 396), radius=8, fill=(255, 224, 92, 185))

    # Document lines
    dd.text((76, 108), beat.get("doc_heading", "Google AI Ultra · 核心权益"), font=get_font(40, True), fill=(28, 30, 36, 255))
    lines = beat.get(
        "doc_lines",
        [
            "• 25,000 月度 AI Credits（Flow + Veo 3.1）",
            "• 最高额度 Gemini 4 Neon / Deep Think 深度推理",
            "• 完整 Agent 工具链与本地工作流直连能力",
            "• 30TB 云存储 + YouTube Premium 全家桶",
        ],
    )
    y = 200
    for idx, line in enumerate(lines):
        dd.text((80, y), line, font=get_font(30, bold=(idx in (0, 2))), fill=(36, 38, 44, 255))
        y += 75

    draw_shadowed_card(canvas, doc, 960, 500, angle=-1.2, scale=0.92 + 0.08 * s, shadow_alpha=125)


BEAT_DRAWERS = {
    "hero_card": draw_beat_hero_card,
    "calendar_flip": draw_beat_calendar,
    "stamp_card": draw_beat_stamp_card,
    "arrow_compare": draw_beat_arrow_compare,
    "thought_bubble": draw_beat_thought_bubble,
    "spotlight_doc": draw_beat_spotlight_doc,
}


# ---------------------------------------------------------------------------
# Restrained Editorial Pill Caption
# ---------------------------------------------------------------------------

def draw_editorial_caption(canvas: Image.Image, text: str, dark_bg: bool) -> None:
    if not text:
        return
    font = get_font(32, bold=True)
    tmp_draw = ImageDraw.Draw(canvas)
    bbox = tmp_draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    pad_x, pad_y = 28, 12
    pw, ph = tw + pad_x * 2, th + pad_y * 2 + 4
    x0 = (canvas.width - pw) // 2
    y0 = canvas.height - 96

    pill = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pill)
    if dark_bg:
        pd.rounded_rectangle((0, 0, pw - 1, ph - 1), radius=14, fill=(22, 22, 26, 205), outline=(90, 88, 82, 160), width=1)
        fg = (242, 240, 234, 255)
    else:
        pd.rounded_rectangle((0, 0, pw - 1, ph - 1), radius=14, fill=(255, 255, 255, 220), outline=(218, 212, 198, 220), width=1)
        fg = (42, 40, 36, 255)
    pd.text((pad_x, pad_y - 2), text, font=font, fill=fg)
    canvas.alpha_composite(pill, (x0, y0))


# ---------------------------------------------------------------------------
# Main 16:9 Render Pipeline
# ---------------------------------------------------------------------------

def render_editorial_16x9(
    spec: dict[str, Any],
    out_mp4: Path,
    audio_path: Optional[Path] = None,
) -> Path:
    w = int(spec.get("width", 1920))
    h = int(spec.get("height", 1080))
    fps = int(spec.get("fps", 30))
    beats: list[dict[str, Any]] = spec["beats"]
    total_sec = max(float(b["end"]) for b in beats)
    total_frames = int(round(total_sec * fps))

    paper_bg = build_paper_backdrop(w, h)
    dark_bg = build_dark_backdrop(w, h)
    circle_mask = make_circle_mask(340)

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    has_audio = audio_path is not None and audio_path.is_file()
    ff_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps),
        "-i", "-",
    ]
    if has_audio:
        ff_cmd += ["-i", str(audio_path), "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-b:a", "192k", "-shortest"]
    ff_cmd += [
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out_mp4),
    ]
    proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert proc.stdin is not None

    for f_idx in range(total_frames):
        t = f_idx / fps
        cur_beat = next((b for b in beats if float(b["start"]) <= t < float(b["end"])), beats[-1])
        local_t = t - float(cur_beat["start"])
        bg_theme = cur_beat.get("bg", "paper")
        is_dark = bg_theme == "dark"

        canvas = (dark_bg if is_dark else paper_bg).copy()

        # Draw visual beat prop
        drawer = BEAT_DRAWERS.get(cur_beat.get("prop", ""))
        if drawer:
            drawer(canvas, cur_beat, local_t)

        # Draw left circular PiP unless scene_mode == spotlight_doc
        scene_mode = cur_beat.get("scene_mode", "circle_pip_stage")
        if scene_mode == "circle_pip_stage":
            pip_scale = spring_overshoot(t, 0.40) if f_idx < 15 else 1.0
            avatar = build_placeholder_avatar(340, t)
            composite_circular_pip(canvas, avatar, cx=310, cy=515, diameter=340, scale=pip_scale, circle_mask=circle_mask)

        # Bottom restrained pill caption
        draw_editorial_caption(canvas, cur_beat.get("caption", ""), dark_bg=is_dark)

        proc.stdin.write(canvas.convert("RGB").tobytes())

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg failed with exit code {ret}")
    return out_mp4


# ---------------------------------------------------------------------------
# 9:16 Vertical Black-Frame Wrapper (Douyin / WeChat Feed Edition)
# ---------------------------------------------------------------------------

def wrap_vertical_9x16(
    src_16x9: Path,
    out_9x16: Path,
    title_line1: str = "退掉 GPT Pro 20X 后",
    title_line2: str = "我发现了更狠的 AI 玩法",
    footer_tag: str = "Media Desk V3 · 横屏动效实测",
) -> Path:
    """Wrap a 16:9 editorial video into a sleek 1080x1920 black-frame vertical video."""
    vw, vh = 1080, 1920
    bg = Image.new("RGBA", (vw, vh), (7, 7, 9, 255))
    d = ImageDraw.Draw(bg)

    # Top editorial headline
    f_t = get_font(64, bold=True)
    for idx, line in enumerate([title_line1, title_line2]):
        bb = d.textbbox((0, 0), line, font=f_t)
        tw = bb[2] - bb[0]
        col = (245, 243, 238, 255) if idx == 0 else (232, 196, 122, 255)
        d.text(((vw - tw) // 2, 345 + idx * 84), line, font=f_t, fill=col)

    # Subtle divider frame around embedded 16:9 stage (1080x608 at y=656)
    d.rectangle((0, 654, vw - 1, 656 + 608 + 1), outline=(48, 48, 54, 255), width=2)

    # Bottom series metadata
    f_foot = get_font(28, bold=False)
    fb = d.textbbox((0, 0), footer_tag, font=f_foot)
    d.text(((vw - (fb[2] - fb[0])) // 2, 1340), footer_tag, font=f_foot, fill=(145, 142, 136, 255))

    overlay_png = out_9x16.with_suffix(".bg.png")
    bg.convert("RGB").save(overlay_png)

    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", str(overlay_png),
        "-i", str(src_16x9),
        "-filter_complex", "[1:v]scale=1080:608[vid];[0:v][vid]overlay=0:656:shortest=1[out]",
        "-map", "[out]", "-map", "1:a?",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out_9x16),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    overlay_png.unlink(missing_ok=True)
    return out_9x16


# ---------------------------------------------------------------------------
# Built-in 12s Phase-1 Demo Spec
# ---------------------------------------------------------------------------

DEMO_SPEC: dict[str, Any] = {
    "width": 1920,
    "height": 1080,
    "fps": 30,
    "beats": [
        {
            "start": 0.0, "end": 2.0,
            "bg": "dark", "scene_mode": "circle_pip_stage", "prop": "hero_card",
            "headline": "H100", "subhead": "NVIDIA · 算力与模型生态", "tag": "¥200,000+",
            "caption": "我差点没发现，换个思路省下这么多",
        },
        {
            "start": 2.0, "end": 4.0,
            "bg": "paper", "scene_mode": "circle_pip_stage", "prop": "calendar_flip",
            "label": "前几天", "sub": "换了订阅套餐",
            "caption": "前几天，我把 GPT Pro 20X 退了",
        },
        {
            "start": 4.0, "end": 6.0,
            "bg": "paper", "scene_mode": "circle_pip_stage", "prop": "stamp_card",
            "card_title": "GPT Pro", "tier": "20X", "stamp": "× 已退订",
            "caption": "直接把原来的 20X 套餐退订了",
        },
        {
            "start": 6.0, "end": 8.2,
            "bg": "paper", "scene_mode": "circle_pip_stage", "prop": "arrow_compare",
            "old_title": "GPT Pro", "old_stamp": "× 已退订",
            "new_title": "Gemini Ultra", "new_sub": "20X 额度 · Flow / Veo / Agent 全打通",
            "new_highlight": "升级方案已激活", "badge": "Ultra 20X",
            "caption": "换成了 Gemini Ultra 20X 套餐",
        },
        {
            "start": 8.2, "end": 10.0,
            "bg": "paper", "scene_mode": "circle_pip_stage", "prop": "thought_bubble",
            "caption": "本来以为，只是换个大模型",
        },
        {
            "start": 10.0, "end": 12.0,
            "bg": "dark", "scene_mode": "spotlight_doc", "prop": "spotlight_doc",
            "doc_url": "one.google.com/ai-ultra",
            "doc_heading": "Google AI Ultra · 隐藏权益清单",
            "caption": "仔细一研究才发现，它根本不只是模型",
        },
    ],
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Media Desk V3 Editorial 16:9 + 9:16 Renderer")
    parser.add_argument("--spec", type=str, default="", help="Path to editorial_timeline.json (omit for built-in 12s demo)")
    parser.add_argument("--out-dir", type=str, required=True, help="Output directory")
    parser.add_argument("--name", type=str, default="editorial_demo", help="Base filename")
    parser.add_argument("--wrap-vertical", action="store_true", help="Also generate 9:16 black-frame vertical edition")
    args = parser.parse_args()

    spec = json.loads(Path(args.spec).read_text(encoding="utf-8")) if args.spec else DEMO_SPEC
    out_dir = Path(args.out_dir)
    out_16x9 = out_dir / f"{args.name}_16x9.mp4"
    render_editorial_16x9(spec, out_16x9)
    print(f"[OK] 16:9 Editorial MP4: {out_16x9}")

    if args.wrap_vertical:
        out_9x16 = out_dir / f"{args.name}_9x16_wrap.mp4"
        wrap_vertical_9x16(
            out_16x9,
            out_9x16,
            title_line1=str(spec.get("titleLine1", "退掉 GPT Pro 20X 后")),
            title_line2=str(spec.get("titleLine2", "我发现了更狠的 AI 玩法")),
            footer_tag=str(spec.get("footerTag", "Media Desk V3 · 横屏动效实测")),
        )
        print(f"[OK] 9:16 Vertical Wrap MP4: {out_9x16}")


if __name__ == "__main__":
    main()
