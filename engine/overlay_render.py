"""Media Desk V2 透明通道动效贴片渲染器 (overlay_render.py)。

设计要点（针对无独显硬件优化）：
- 不渲染长实拍视频，仅将 `director_timeline.json` 中 `tracks.overlay` 的 3–5 秒高光贴片
  渲染为带 Alpha 透明通道的 QuickTime ProRes 4444 `.mov`（`yuva444p10le`），
  供剪映 5.9 画中画轨或 FFmpeg 直接透明叠加。
- 优先使用 Remotion 4 渲染高帧率物理弹簧动效；
- 若本机尚未安装 Node/Remotion，自动降级为 Pillow + FFmpeg ProRes 4444 透明动画兜底，确保零报错可用。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Optional

if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import config, storyboard, timeline

COMPONENT_TO_COMPOSITION = {
    "ScreenFocusCard": "OverlayScreenFocus",
    "DocHighlightCard": "OverlayDocHighlight",
    "SplitCompareCard": "OverlaySplitCompare",
    "CustomVibeScene": "OverlayCustomVibe",
}

CUSTOM_SLOT_TSX = config.REMOTION_DIR / "src" / "overlays" / "CustomVibeScene.tsx"


def _has_remotion_runtime() -> tuple[Optional[Path], Optional[Path]]:
    node_exe = config.resolve_node_exe()
    cli_js = config.REMOTION_DIR / "node_modules" / "@remotion" / "cli" / "remotion-cli.js"
    if node_exe and node_exe.is_file() and cli_js.is_file():
        return node_exe, cli_js
    return None, None


def _stage_media_to_public(draft_dir: Path, raw_src: str, ov_id: str) -> str:
    """将草稿内的相对图片路径暂存到 remotion-studio/public/current/overlays/ 并返回 staticFile 相对路径。"""
    if not raw_src:
        return ""
    if raw_src.startswith(("http://", "https://", "data:")):
        return raw_src
    src_path = Path(raw_src)
    if not src_path.is_file():
        src_path = draft_dir / raw_src
    if not src_path.is_file():
        return raw_src

    pub_dir = config.REMOTION_PUBLIC_DIR / "current" / "overlays"
    pub_dir.mkdir(parents=True, exist_ok=True)
    dst_name = f"{ov_id}_{src_path.name}"
    shutil.copy2(src_path, pub_dir / dst_name)
    return f"current/overlays/{dst_name}"


def _render_via_remotion(
    node_exe: Path,
    cli_js: Path,
    composition_id: str,
    props: dict[str, Any],
    out_mov: Path,
) -> None:
    out_mov.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tmp:
        json.dump(props, tmp, ensure_ascii=False, indent=2)
        props_file = Path(tmp.name)

    env = os.environ.copy()
    env["PATH"] = f"{node_exe.parent}{os.pathsep}{env.get('PATH', '')}"

    try:
        cmd = [
            str(node_exe),
            str(cli_js),
            "render",
            "src/index.ts",
            composition_id,
            str(out_mov),
            f"--props={props_file}",
            "--codec=prores",
            "--prores-profile=4444",
            "--pixel-format=yuva444p10le",
            "--image-format=png",
        ]
        subprocess.run(cmd, cwd=str(config.REMOTION_DIR), env=env, check=True)
    finally:
        props_file.unlink(missing_ok=True)


def _render_via_ffmpeg_fallback(
    draft_dir: Path,
    ov: dict[str, Any],
    out_mov: Path,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
) -> None:
    """无 Node/Remotion 环境下的 Pillow + FFmpeg ProRes 4444 透明通道兜底渲染。"""
    ffmpeg = config.resolve_ffmpeg_exe()
    if not ffmpeg:
        raise FileNotFoundError("既未安装 Remotion 渲染依赖，也未检测到 FFmpeg，无法渲染透明贴片。")

    from PIL import Image, ImageDraw, ImageFont  # type: ignore

    style = config.load_visual_style(ov.get("style"))
    pal = style.get("palette", {})
    props = ov.get("props") or {}
    dur_s = max(1.0, float(ov.get("duration", 3.5)))
    comp = str(ov.get("component", "ScreenFocusCard"))

    # 绘制一张高精 RGBA 透明卡片静态层，再用 FFmpeg 赋予平滑淡入淡出并编码为 ProRes 4444 透明 .mov
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    def hex_rgba(hx: str, alpha: int = 255) -> tuple[int, int, int, int]:
        hx = hx.lstrip("#")
        if len(hx) == 6:
            return (int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16), alpha)
        return (255, 255, 255, alpha)

    card_bg = hex_rgba(str(pal.get("cardBg", "#FFFFFF")), 248)
    accent = hex_rgba(str(pal.get("accent", "#2563EB")), 255)
    text_primary = hex_rgba(str(pal.get("textPrimary", "#0F172A")), 255)
    text_sec = hex_rgba(str(pal.get("textSecondary", "#475569")), 255)

    font_path = None
    for cand in (
        "C:/Windows/Fonts/msyhbd.ttc",
        "C:/Windows/Fonts/msyh.ttc",
        "/System/Library/Fonts/PingFang.ttc",
    ):
        if Path(cand).is_file():
            font_path = cand
            break

    def get_font(sz: int) -> Any:
        if font_path:
            try:
                return ImageFont.truetype(font_path, sz)
            except Exception:
                pass
        return ImageFont.load_default()

    # 卡片区域
    box = (60, 190, width - 60, 960)
    draw.rounded_rectangle(box, radius=32, fill=card_bg, outline=accent, width=4)

    # 顶栏标题
    header = str(props.get("windowTitle") or props.get("badge") or comp)
    draw.text((100, 224), header, fill=text_sec, font=get_font(28))

    if comp == "ScreenFocusCard" and props.get("mediaSrc"):
        img_p = Path(str(props["mediaSrc"]))
        if not img_p.is_file():
            img_p = draft_dir / str(props["mediaSrc"])
        if img_p.is_file():
            pic = Image.open(img_p).convert("RGBA")
            stage_w, stage_h = (width - 180), 540
            pic = pic.resize((stage_w, stage_h))
            canvas.paste(pic, (90, 285), pic)
            fb = props.get("focusBox") or {"x": 0.14, "y": 0.18, "w": 0.72, "h": 0.46}
            fx1 = 90 + int(stage_w * float(fb.get("x", 0.14)))
            fy1 = 285 + int(stage_h * float(fb.get("y", 0.18)))
            fx2 = fx1 + int(stage_w * float(fb.get("w", 0.72)))
            fy2 = fy1 + int(stage_h * float(fb.get("h", 0.46)))
            draw.rounded_rectangle((fx1, fy1, fx2, fy2), radius=14, outline=accent, width=6)
        caption = str(props.get("caption", ""))
        if caption:
            draw.text((100, 860), caption[:30], fill=text_primary, font=get_font(34))
    elif comp == "DocHighlightCard":
        lines = props.get("lines") or ["Media Desk V2 非破坏性时间轴"]
        y = 310
        for line in lines[:5]:
            draw.text((105, y), str(line)[:34], fill=text_primary, font=get_font(34))
            y += 90
    else:
        draw.text((110, 340), f"{props.get('leftTitle', '改造前')} : {props.get('leftMetric', '')}", fill=text_sec, font=get_font(38))
        draw.text((110, 470), f"{props.get('rightTitle', '改造后')} : {props.get('rightMetric', '')}", fill=accent, font=get_font(46))

    out_mov.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp_png:
        png_path = Path(tmp_png.name)
    try:
        canvas.save(png_path, format="PNG")
        fade_out_st = max(0.2, dur_s - 0.30)
        vf = f"format=rgba,fade=t=in:st=0:d=0.22:alpha=1,fade=t=out:st={fade_out_st:.3f}:d=0.28:alpha=1"
        cmd = [
            str(ffmpeg),
            "-y",
            "-loop",
            "1",
            "-framerate",
            str(fps),
            "-t",
            f"{dur_s:.3f}",
            "-i",
            str(png_path),
            "-vf",
            vf,
            "-c:v",
            "prores_ks",
            "-profile:v",
            "4444",
            "-pix_fmt",
            "yuva444p10le",
            str(out_mov),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    finally:
        png_path.unlink(missing_ok=True)


def render_all_overlays(
    draft_dir: Path,
    force: bool = False,
    prefer_fallback: bool = False,
) -> dict[str, Any]:
    """批量渲染草稿 director_timeline.json 中的所有透明贴片，并回写路径与刷新分镜板。"""
    draft_dir = draft_dir.resolve()
    tl = timeline.load_timeline(draft_dir)
    canvas = tl.get("canvas", {})
    fps = int(canvas.get("fps", 30) or 30)
    width = int(canvas.get("width", 1080) or 1080)
    height = int(canvas.get("height", 1920) or 1920)

    node_exe, cli_js = (None, None) if prefer_fallback else _has_remotion_runtime()
    overlays_dir = draft_dir / "assets" / "overlays"
    overlays_dir.mkdir(parents=True, exist_ok=True)

    rendered_list: list[dict[str, Any]] = []
    tracks_ov = tl.get("tracks", {}).get("overlay", [])

    for idx, ov in enumerate(tracks_ov):
        ov_id = str(ov.get("id") or f"ov-{idx + 1}")
        comp = str(ov.get("component") or "ScreenFocusCard")
        out_mov = overlays_dir / f"{ov_id}.mov"
        rel_mov = out_mov.relative_to(draft_dir).as_posix()

        # 外部创意片段（如 OpenMotion / Veo / 手工特效）直接挂轨，不重复渲染
        if comp == "ExternalClip":
            ext_src = str(ov.get("rendered_mov") or (ov.get("props") or {}).get("mediaSrc") or "").strip()
            if ext_src:
                ov["rendered_mov"] = ext_src
                ov["needs_render"] = False
                rendered_list.append({"id": ov_id, "mov": ext_src, "engine": "external_clip"})
            continue

        comp_id = COMPONENT_TO_COMPOSITION.get(comp, "OverlayScreenFocus")

        if not force and out_mov.is_file() and not ov.get("needs_render"):
            rendered_list.append({"id": ov_id, "mov": rel_mov, "engine": "cached"})
            continue

        dur_s = max(1.0, float(ov.get("duration", 3.5)))
        dur_frames = max(fps, int(round(dur_s * fps)))
        props = dict(ov.get("props") or {})
        props["style"] = str(ov.get("style") or tl.get("visual_style") or "studio-light")
        props["durationInFrames"] = dur_frames
        props["fps"] = fps

        if node_exe and cli_js:
            if props.get("mediaSrc"):
                props["mediaSrc"] = _stage_media_to_public(draft_dir, str(props["mediaSrc"]), ov_id)

            # CustomVibeScene：将草稿中的现场特调 TSX 临时热插拔进 CustomVibeScene.tsx，渲染完自动还原
            backup_tsx: Optional[str] = None
            if comp == "CustomVibeScene" and props.get("sceneFile"):
                scene_path = Path(str(props["sceneFile"]))
                if not scene_path.is_file():
                    scene_path = draft_dir / str(props["sceneFile"])
                if not scene_path.is_file():
                    raise FileNotFoundError(f"未找到定制动效源码文件：{scene_path}")
                backup_tsx = CUSTOM_SLOT_TSX.read_text(encoding="utf-8")
                CUSTOM_SLOT_TSX.write_text(scene_path.read_text(encoding="utf-8"), encoding="utf-8")
            try:
                _render_via_remotion(node_exe, cli_js, comp_id, props, out_mov)
            finally:
                if backup_tsx is not None:
                    CUSTOM_SLOT_TSX.write_text(backup_tsx, encoding="utf-8")
            engine_used = "remotion_custom_vibe" if comp == "CustomVibeScene" else "remotion_prores4444"
        else:
            _render_via_ffmpeg_fallback(draft_dir, ov, out_mov, width=width, height=height, fps=fps)
            engine_used = "ffmpeg_prores4444_fallback"

        ov["rendered_mov"] = rel_mov
        ov["needs_render"] = False
        rendered_list.append({"id": ov_id, "mov": rel_mov, "engine": engine_used})

    timeline.sync_overlay_sfx_track(tl, draft_dir=draft_dir)
    timeline.save_timeline(draft_dir, tl)
    try:
        storyboard.generate_storyboard_html(draft_dir)
    except Exception:
        pass

    return {
        "ok": True,
        "slug": draft_dir.name,
        "rendered_count": len(rendered_list),
        "items": rendered_list,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Media Desk V2 透明通道动效贴片渲染器 (ProRes 4444 .mov)")
    parser.add_argument("--draft", default="", help="草稿目录名（留空自动选最近草稿）")
    parser.add_argument("--force", action="store_true", help="强制重新渲染所有贴片")
    parser.add_argument("--fallback", action="store_true", help="强制使用 FFmpeg 兜底渲染（测试用）")
    args = parser.parse_args()

    draft_dir = config.resolve_draft_dir(args.draft or None)
    res = render_all_overlays(draft_dir, force=args.force, prefer_fallback=args.fallback)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
