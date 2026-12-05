"""Media Desk V2 非破坏性多轨剪映草稿导出器 (jianying_draft.py)。

V2 核心升级：
1. 优先读取 `director_timeline.json`（完全兼容旧版 `remotion_props.json`）；
2. 非破坏性主轨切片：通过 `source_timerange` 直接切片多条原始 A-roll，无需预烘焙 `jumpcut.mp4`，
   在剪映 5.9 中可随时拖动素材边缘拉回被切掉的呼吸或气口；
3. 五轨齐备：A-roll 主轨 + 视频/图片 B-roll 画中画轨 + ProRes 4444 透明贴片轨 + Hook/字幕轨 + UI 音效/BGM 独立音轨；
4. 支持剪映 5.9 个人模板模式（`--template MediaDesk_Master`），保留个人美颜/调色/滤镜预设；
5. 严格保留 Windows 非 C 盘保护机制与 `jianying_draft/<slug>` 本地备份。
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import config, timeline

SEC = 1_000_000  # 1 秒 = 1_000_000 微秒


def find_default_jianying_drafts_dir() -> Optional[Path]:
    return config.find_default_jianying_drafts_dir()


def _sec_to_us(seconds: float) -> int:
    return max(0, int(round(float(seconds) * SEC)))


def _frames_to_us(frames: int, fps: int = 30) -> int:
    return int(round((frames / max(fps, 1)) * SEC))


def _probe_media_duration_us(media_path: Path) -> int:
    ffprobe = config.resolve_ffprobe_exe()
    if not ffprobe or not media_path.is_file():
        return 60 * SEC
    try:
        res = subprocess.run(
            [
                str(ffprobe),
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(media_path),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        secs = float(res.stdout.strip())
        if secs > 0:
            return int(round(secs * SEC))
    except Exception:
        pass
    return 60 * SEC


def _resolve_draft_media(draft_dir: Path, src: str) -> Optional[Path]:
    if not src:
        return None
    p = Path(src)
    if p.is_file():
        return p.resolve()
    cand = draft_dir / src
    if cand.is_file():
        return cand.resolve()
    pub_cand = config.REMOTION_PUBLIC_DIR / src.lstrip("/\\")
    if pub_cand.is_file():
        return pub_cand.resolve()
    return None


def _alloc_non_overlapping_track(
    draft_mod: Any,
    script: Any,
    pool: list[tuple[Any, int]],
    track_type: Any,
    prefix: str,
    start_us: int,
    gap_us: int = 30_000,
) -> int:
    for idx, (_, last_end) in enumerate(pool):
        if start_us >= last_end + gap_us:
            return idx
    new_ref = script.append_track(draft_mod.TrackSpec(track_type, name=f"{prefix}_{len(pool) + 1}"))
    pool.append((new_ref, 0))
    return len(pool) - 1


def _build_script_from_v2_timeline(
    draft_mod: Any,
    script: Any,
    draft_dir: Path,
    tl: dict[str, Any],
) -> dict[str, Any]:
    tracks = tl.get("tracks") or {}
    aroll_list = tracks.get("a_roll") or []
    broll_list = tracks.get("b_roll") or []
    overlay_list = tracks.get("overlay") or []
    caption_list = tracks.get("captions") or []
    audio_list = tracks.get("audio") or []

    stats: dict[str, Any] = {
        "mode": "v2_nondestructive_timeline",
        "visual_style": tl.get("visual_style", "studio-light"),
        "main_video": aroll_list[0].get("source", "") if aroll_list else "",
        "has_raw_video": bool(aroll_list),
        "cuts_count": 0,
        "brolls_count": 0,
        "overlays_count": 0,
        "sfx_count": 0,
        "captions_count": 0,
    }

    # 1. 主视频轨：非破坏性 source_timerange 切片多条原始 A-roll
    main_track = script.append_track(draft_mod.TrackSpec(draft_mod.TrackType.video, name="main_aroll"))
    video_mat_cache: dict[str, tuple[Any, int]] = {}
    timeline_cursor_us = 0

    for clip in aroll_list:
        media_path = _resolve_draft_media(draft_dir, str(clip.get("source", "")))
        if not media_path:
            continue
        key = str(media_path)
        if key not in video_mat_cache:
            mat = draft_mod.VideoMaterial(key)
            real_dur = min(mat.duration, _probe_media_duration_us(media_path))
            video_mat_cache[key] = (mat, real_dur)
        vid_mat, real_dur_us = video_mat_cache[key]

        src_in_us = _sec_to_us(float(clip.get("source_in", 0.0)))
        src_out_us = _sec_to_us(float(clip.get("source_out", 0.0)))
        src_in_us = min(src_in_us, max(0, real_dur_us - 100_000))
        src_out_us = min(max(src_in_us + 100_000, src_out_us), real_dur_us)
        dur_us = src_out_us - src_in_us
        if dur_us < 80_000:
            continue

        zoom = float(clip.get("zoom", 1.0) or 1.0)
        vol = float(clip.get("volume", 1.0))
        seg = draft_mod.VideoSegment(
            vid_mat,
            target_timerange=draft_mod.Timerange(timeline_cursor_us, dur_us),
            source_timerange=draft_mod.Timerange(src_in_us, dur_us),
            volume=vol,
            clip_settings=draft_mod.ClipSettings(scale_x=zoom, scale_y=zoom),
        )
        script.add_segment(seg, track=main_track)
        timeline_cursor_us += dur_us
        stats["cuts_count"] += 1

    total_us = max(timeline_cursor_us, _sec_to_us(float(tl.get("duration_sec", 0.0))))
    if total_us < SEC:
        cover_img = draft_dir / "assets" / "cover.jpg"
        total_us = 5 * SEC
        if cover_img.is_file():
            script.add_segment(
                draft_mod.VideoSegment(str(cover_img.resolve()), target_timerange=draft_mod.Timerange(0, total_us)),
                track=main_track,
            )

    # 2. 画中画 B-roll 轨（同时支持实拍视频 B-roll 与静态配图）
    pip_tracks: list[tuple[Any, int]] = []
    label_tracks: list[tuple[Any, int]] = []

    for br in broll_list:
        media_path = _resolve_draft_media(draft_dir, str(br.get("source", "")))
        if not media_path:
            continue
        start_us = _sec_to_us(float(br.get("timeline_start", 0.0)))
        dur_us = max(500_000, _sec_to_us(float(br.get("duration", 3.2))))
        if start_us >= total_us - 200_000:
            continue
        dur_us = min(dur_us, total_us - start_us)

        t_idx = _alloc_non_overlapping_track(
            draft_mod, script, pip_tracks, draft_mod.TrackType.video, "broll_pip", start_us
        )
        pip_ref, _ = pip_tracks[t_idx]
        scale = float(br.get("scale", 0.78) or 0.78)
        pos_y = float(br.get("pos_y", 0.18))

        if br.get("kind") == "video":
            mat = draft_mod.VideoMaterial(str(media_path))
            src_in_us = _sec_to_us(float(br.get("source_in", 0.0)))
            clip_dur_us = min(dur_us, max(200_000, mat.duration - src_in_us))
            pip_seg = draft_mod.VideoSegment(
                mat,
                target_timerange=draft_mod.Timerange(start_us, clip_dur_us),
                source_timerange=draft_mod.Timerange(src_in_us, clip_dur_us),
                volume=float(br.get("volume", 0.0)),
                clip_settings=draft_mod.ClipSettings(scale_x=scale, scale_y=scale, transform_x=0.0, transform_y=pos_y),
            )
            dur_us = clip_dur_us
        else:
            pip_seg = draft_mod.VideoSegment(
                str(media_path),
                target_timerange=draft_mod.Timerange(start_us, dur_us),
                clip_settings=draft_mod.ClipSettings(scale_x=scale, scale_y=scale, transform_x=0.0, transform_y=pos_y),
            )

        try:
            pip_seg.add_animation(draft_mod.IntroType.向上滑动, duration="0.28s")
            pip_seg.add_animation(draft_mod.OutroType.向下滑动, duration="0.24s")
        except Exception:
            pass
        script.add_segment(pip_seg, track=pip_ref)
        pip_tracks[t_idx] = (pip_ref, start_us + dur_us)
        stats["brolls_count"] += 1

        label_txt = str(br.get("label", "")).strip()
        if label_txt:
            l_idx = _alloc_non_overlapping_track(
                draft_mod, script, label_tracks, draft_mod.TrackType.text, "broll_label", start_us
            )
            lbl_ref, _ = label_tracks[l_idx]
            lbl_seg = draft_mod.TextSegment(
                label_txt,
                draft_mod.Timerange(start_us, dur_us),
                style=draft_mod.TextStyle(
                    size=6.5, bold=True, color=(1.0, 1.0, 1.0), align=1, auto_wrapping=True, max_line_width=0.78
                ),
                clip_settings=draft_mod.ClipSettings(transform_x=0.0, transform_y=0.58),
                background=draft_mod.TextBackground(
                    color="#1E293B", style=1, alpha=0.88, round_radius=0.35, height=0.14, width=0.22
                ),
            )
            script.add_segment(lbl_seg, track=lbl_ref)
            label_tracks[l_idx] = (lbl_ref, start_us + dur_us)

    # 3. 透明通道动效贴片轨（Remotion / OpenMotion 导出的 ProRes 4444 .mov）
    overlay_tracks: list[tuple[Any, int]] = []
    for ov in overlay_list:
        mov_rel = str(ov.get("rendered_mov", "")).strip()
        if not mov_rel:
            continue
        mov_path = _resolve_draft_media(draft_dir, mov_rel)
        if not mov_path:
            continue
        start_us = _sec_to_us(float(ov.get("timeline_start", 0.0)))
        if start_us >= total_us - 100_000:
            continue
        mat = draft_mod.VideoMaterial(str(mov_path))
        want_dur_us = _sec_to_us(float(ov.get("duration", mat.duration / SEC)))
        dur_us = min(mat.duration, want_dur_us, total_us - start_us)
        if dur_us < 200_000:
            continue

        o_idx = _alloc_non_overlapping_track(
            draft_mod, script, overlay_tracks, draft_mod.TrackType.video, "overlay_alpha", start_us
        )
        ov_ref, _ = overlay_tracks[o_idx]
        ov_seg = draft_mod.VideoSegment(
            mat,
            target_timerange=draft_mod.Timerange(start_us, dur_us),
            source_timerange=draft_mod.Timerange(0, dur_us),
            volume=0.0,
            clip_settings=draft_mod.ClipSettings(scale_x=1.0, scale_y=1.0, transform_x=0.0, transform_y=0.0),
        )
        script.add_segment(ov_seg, track=ov_ref)
        overlay_tracks[o_idx] = (ov_ref, start_us + dur_us)
        stats["overlays_count"] += 1

    # 4. 开场 Hook 标题轨
    title_txt = str(tl.get("title", "")).strip()
    if title_txt:
        hook_dur = min(int(3.0 * SEC), total_us)
        if hook_dur >= 800_000:
            hook_track = script.append_track(draft_mod.TrackSpec(draft_mod.TrackType.text, name="hook_title"))
            hook_seg = draft_mod.TextSegment(
                title_txt,
                draft_mod.Timerange(0, hook_dur),
                style=draft_mod.TextStyle(
                    size=9.4,
                    bold=True,
                    color=(1.0, 0.94, 0.45),
                    align=1,
                    auto_wrapping=True,
                    max_line_width=0.80,
                ),
                clip_settings=draft_mod.ClipSettings(transform_x=0.0, transform_y=0.42),
                border=draft_mod.TextBorder(color=(0.0, 0.0, 0.0), width=45.0),
                background=draft_mod.TextBackground(
                    color="#0F172A", style=1, alpha=0.80, round_radius=0.30, height=0.18, width=0.24
                ),
            )
            try:
                hook_seg.add_animation(draft_mod.TextIntro.向上滑动, duration="0.28s")
                hook_seg.add_animation(draft_mod.TextOutro.向上溶解, duration="0.24s")
            except Exception:
                pass
            script.add_segment(hook_seg, track=hook_track)

    # 5. 字幕轨
    if caption_list:
        cap_track = script.append_track(draft_mod.TrackSpec(draft_mod.TrackType.text, name="captions"))
        prev_end = 0
        for cap in caption_list:
            txt = str(cap.get("text", "")).strip()
            if not txt:
                continue
            st_us = max(_sec_to_us(float(cap.get("start", 0.0))), prev_end)
            ed_us = min(_sec_to_us(float(cap.get("end", 0.0))), total_us)
            dur_us = ed_us - st_us
            if dur_us < 120_000:
                continue
            has_hl = bool(str(cap.get("highlight", "")).strip())
            cap_seg = draft_mod.TextSegment(
                txt,
                draft_mod.Timerange(st_us, dur_us),
                style=draft_mod.TextStyle(
                    size=8.4 if has_hl else 7.6,
                    bold=True,
                    color=(1.0, 0.88, 0.25) if has_hl else (1.0, 1.0, 1.0),
                    align=1,
                    auto_wrapping=True,
                    max_line_width=0.84,
                ),
                clip_settings=draft_mod.ClipSettings(transform_x=0.0, transform_y=-0.62),
                border=draft_mod.TextBorder(color=(0.0, 0.0, 0.0), width=42.0),
            )
            script.add_segment(cap_seg, track=cap_track)
            prev_end = st_us + dur_us
            stats["captions_count"] += 1

    # 6. UI 交互音效 & BGM 独立音轨
    sfx_tracks: list[tuple[Any, int]] = []
    bgm_tracks: list[tuple[Any, int]] = []

    for aud in audio_list:
        aud_path = _resolve_draft_media(draft_dir, str(aud.get("source", "")))
        if not aud_path:
            continue
        start_us = _sec_to_us(float(aud.get("timeline_start", 0.0)))
        if start_us >= total_us - 50_000:
            continue
        mat = draft_mod.AudioMaterial(str(aud_path))
        want_dur_us = _sec_to_us(float(aud.get("duration", mat.duration / SEC)))
        dur_us = min(mat.duration, want_dur_us, total_us - start_us)
        if dur_us < 30_000:
            continue

        role = str(aud.get("role", "sfx")).lower()
        vol = float(aud.get("volume", 0.65 if role == "sfx" else 0.18))
        pool = bgm_tracks if role == "bgm" else sfx_tracks
        prefix = "audio_bgm" if role == "bgm" else "audio_sfx"

        a_idx = _alloc_non_overlapping_track(
            draft_mod, script, pool, draft_mod.TrackType.audio, prefix, start_us, gap_us=10_000
        )
        aud_ref, _ = pool[a_idx]
        aud_seg = draft_mod.AudioSegment(
            mat,
            target_timerange=draft_mod.Timerange(start_us, dur_us),
            source_timerange=draft_mod.Timerange(0, dur_us),
            volume=vol,
        )
        script.add_segment(aud_seg, track=aud_ref)
        pool[a_idx] = (aud_ref, start_us + dur_us)
        stats["sfx_count"] += 1

    return stats


def _parse_srt_entries(srt_path: Path) -> list[tuple[int, int, str]]:
    if not srt_path.is_file():
        return []
    text = srt_path.read_text(encoding="utf-8")
    blocks = re.split(r"\r?\n\r?\n", text.strip())
    entries: list[tuple[int, int, str]] = []

    def to_us(ts: str) -> int:
        h, m, rest = ts.split(":")
        s, ms = rest.replace(".", ",").split(",")
        return ((int(h) * 3600 + int(m) * 60 + int(s)) * 1000 + int(ms)) * 1000

    for blk in blocks:
        lines = [l.strip() for l in blk.splitlines() if l.strip()]
        if len(lines) < 3 or "-->" not in lines[1]:
            continue
        start_str, end_str = [p.strip() for p in lines[1].split("-->", 1)]
        st, ed = to_us(start_str), to_us(end_str)
        entries.append((st, max(ed - st, 400_000), " ".join(lines[2:])))
    return entries


def _build_script_fallback(draft_mod: Any, script: Any, draft_dir: Path) -> dict[str, Any]:
    main_video = next((draft_dir / n for n in ("jumpcut.mp4", "raw.mp4", "preview.mp4") if (draft_dir / n).is_file()), None)
    cover_img = draft_dir / "assets" / "cover.jpg"
    srt_file = draft_dir / "subtitles.srt"

    stats: dict[str, Any] = {
        "mode": "fallback_raw",
        "visual_style": "default",
        "main_video": main_video.name if main_video else "",
        "has_raw_video": bool(main_video),
        "cuts_count": 1,
        "brolls_count": 0,
        "overlays_count": 0,
        "sfx_count": 0,
        "captions_count": 0,
    }
    main_track = script.append_track(draft_mod.TrackSpec(draft_mod.TrackType.video, name="main_video"))
    if main_video:
        vid_mat = draft_mod.VideoMaterial(str(main_video.resolve()))
        total_us = vid_mat.duration
        script.add_segment(
            draft_mod.VideoSegment(vid_mat, target_timerange=draft_mod.Timerange(0, total_us)),
            track=main_track,
        )
    elif cover_img.is_file():
        total_us = 5 * SEC
        script.add_segment(
            draft_mod.VideoSegment(str(cover_img.resolve()), target_timerange=draft_mod.Timerange(0, total_us)),
            track=main_track,
        )
    else:
        total_us = 10 * SEC

    srt_entries = _parse_srt_entries(srt_file)
    if srt_entries:
        cap_track = script.append_track(draft_mod.TrackSpec(draft_mod.TrackType.text, name="captions"))
        prev_end = 0
        for st_us, dur_us, txt in srt_entries:
            st_us = max(st_us, prev_end)
            if st_us >= total_us:
                break
            dur_us = min(dur_us, total_us - st_us)
            if dur_us < 120_000:
                continue
            script.add_segment(
                draft_mod.TextSegment(
                    txt,
                    draft_mod.Timerange(st_us, dur_us),
                    style=draft_mod.TextStyle(size=7.6, bold=True, color=(1.0, 1.0, 1.0), align=1, auto_wrapping=True),
                    clip_settings=draft_mod.ClipSettings(transform_x=0.0, transform_y=-0.62),
                    border=draft_mod.TextBorder(color=(0.0, 0.0, 0.0), width=42.0),
                ),
                track=cap_track,
            )
            prev_end = st_us + dur_us
            stats["captions_count"] += 1
    return stats


def generate_jianying_draft(
    draft_dir: Path,
    custom_jy_root: Optional[str | Path] = None,
    draft_name: Optional[str] = None,
    template_name: Optional[str] = None,
) -> dict[str, object]:
    """导出多轨道非破坏性剪映草稿（Windows 默认阻止写入 C 盘并在本地保留备份）。"""
    try:
        import pyJianYingDraft as draft_mod
    except ImportError as exc:
        raise ImportError(
            "尚未安装可选依赖 pyJianYingDraft。如需导出剪映草稿，请运行：pip install pyJianYingDraft>=0.3.1"
        ) from exc

    cfg = config.load_config()
    allow_c = bool(cfg.get("allow_c_drive_drafts", False))
    draft_dir = draft_dir.resolve()
    if not draft_dir.is_dir():
        raise FileNotFoundError(f"草稿目录不存在：{draft_dir}")

    slug = draft_name.strip() if draft_name and draft_name.strip() else draft_dir.name
    resolved_template = (template_name or str(cfg.get("jianying_template_name", ""))).strip()

    jy_root: Optional[Path] = None
    if custom_jy_root and str(custom_jy_root).strip():
        p = Path(str(custom_jy_root).strip()).expanduser()
        if not allow_c and config.is_windows_c_drive(p):
            raise ValueError(
                "为避免视频缓存塞满系统盘，默认禁止写入 C 盘。"
                "请先在剪映设置中将草稿目录改到 D 盘或 E 盘，再填入该非 C 盘路径（如 D:\\JianyingPro Drafts）。"
            )
        p.mkdir(parents=True, exist_ok=True)
        jy_root = p
    if jy_root is None:
        jy_root = find_default_jianying_drafts_dir()

    local_root = draft_dir / "jianying_draft"
    local_root.mkdir(parents=True, exist_ok=True)
    primary_root = jy_root if jy_root is not None else local_root

    # 加载 V2 timeline（或自动从旧版 remotion_props.json 升维）
    v2_tl: Optional[dict[str, Any]] = None
    if (draft_dir / "director_timeline.json").is_file() or (draft_dir / "remotion_props.json").is_file():
        v2_tl = timeline.load_timeline(draft_dir)

    canvas = (v2_tl or {}).get("canvas", {})
    width = int(canvas.get("width", 1080) or 1080)
    height = int(canvas.get("height", 1920) or 1920)
    fps = int(canvas.get("fps", 30) or 30)

    folder = draft_mod.DraftFolder(str(primary_root.resolve()))
    used_template = ""
    template_skipped_reason = ""
    if resolved_template and folder.has_draft(resolved_template):
        tpl_dir = primary_root / resolved_template
        if config.is_jianying_draft_encrypted(tpl_dir):
            template_skipped_reason = (
                f"模板草稿 {resolved_template} 已被新版剪映加密，已自动改用空白明文草稿导出"
            )
            script = folder.create_draft(slug, width, height, fps=fps, allow_replace=True)
        else:
            try:
                script = folder.duplicate_as_template(resolved_template, slug, allow_replace=True)
                used_template = resolved_template
            except Exception:
                template_skipped_reason = f"模板草稿 {resolved_template} 读取失败，已自动回退为空白明文草稿"
                script = folder.create_draft(slug, width, height, fps=fps, allow_replace=True)
    else:
        script = folder.create_draft(slug, width, height, fps=fps, allow_replace=True)

    if v2_tl is not None:
        stats = _build_script_from_v2_timeline(draft_mod, script, draft_dir, v2_tl)
    else:
        stats = _build_script_fallback(draft_mod, script, draft_dir)

    script.save()

    primary_draft_dir = (primary_root / slug).resolve()
    cover_img = draft_dir / "assets" / "cover.jpg"
    if cover_img.is_file():
        shutil.copy2(cover_img, primary_draft_dir / "draft_cover.jpg")

    local_export_dir = (local_root / slug).resolve()
    if primary_draft_dir != local_export_dir:
        if local_export_dir.exists():
            shutil.rmtree(local_export_dir)
        shutil.copytree(primary_draft_dir, local_export_dir)

    jy_ver = config.detect_jianying_version()
    synced_to_jianying = jy_root is not None
    return {
        "ok": True,
        "slug": slug,
        "engine": "pyJianYingDraft",
        "mode": stats["mode"],
        "visual_style": stats["visual_style"],
        "template_used": used_template,
        "template_skipped_reason": template_skipped_reason,
        "main_video": stats["main_video"],
        "has_raw_video": stats["has_raw_video"],
        "cuts_count": stats["cuts_count"],
        "brolls_count": stats["brolls_count"],
        "overlays_count": stats["overlays_count"],
        "sfx_count": stats["sfx_count"],
        "captions_count": stats["captions_count"],
        "synced_to_jianying": synced_to_jianying,
        "jianying_version": jy_ver.get("version", ""),
        "jianying_full_compatible": jy_ver.get("full_compatible", False),
        "jianying_dir": str(primary_draft_dir) if synced_to_jianying else "",
        "local_export_dir": str(local_export_dir),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Media Desk V2 非破坏性多轨剪映草稿导出器")
    parser.add_argument("--draft", default="", help="草稿目录名（位于 media-desk/drafts/ 下，留空则自动选最近草稿）")
    parser.add_argument("--jy-root", default="", help="自定义非 C 盘草稿根目录（留空则自动探测）")
    parser.add_argument("--name", default="", help="导出后的草稿名（默认使用草稿目录名）")
    parser.add_argument("--template", default="", help="可选：剪映 5.9 个人模板草稿名（如 MediaDesk_Master）")
    args = parser.parse_args()

    draft_dir = config.resolve_draft_dir(args.draft or None)
    res = generate_jianying_draft(
        draft_dir,
        custom_jy_root=args.jy_root or None,
        draft_name=args.name or None,
        template_name=args.template or None,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
