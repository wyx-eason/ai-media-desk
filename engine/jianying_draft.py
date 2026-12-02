"""可选导出器：将 AI 导演时间轴 (remotion_props.json) 导出为剪映专业版多轨道草稿工程。

特点：
1. 作为 Media Desk 的**可选导出渠道之一**，未安装 pyJianYingDraft 不影响主流程与动效直出；
2. 完整复用 AI 导演审校好的时间轴（主视频推拉景别 + B-roll 画中画 + 标签 + 开场标题 + 高亮字幕）；
3. 保留 Windows 非 C 盘保护机制：默认绝不写入 C 盘，自动探测 D/E/F 等非 C 盘草稿目录并在项目内保留备份。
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

from engine import config

SEC = 1_000_000  # 1 秒 = 1_000_000 微秒


def find_default_jianying_drafts_dir() -> Optional[Path]:
    return config.find_default_jianying_drafts_dir()


def _probe_video_duration_us(video_path: Path) -> int:
    ffprobe = config.resolve_ffprobe_exe()
    if not ffprobe:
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
                str(video_path),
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


def _frames_to_us(frames: int, fps: int = 30) -> int:
    return int(round((frames / max(fps, 1)) * SEC))


def _parse_srt_entries(srt_path: Path) -> list[tuple[int, int, str]]:
    if not srt_path.is_file():
        return []
    text = srt_path.read_text(encoding="utf-8")
    blocks = re.split(r"\r?\n\r?\n", text.strip())
    entries: list[tuple[int, int, str]] = []

    def to_us(ts: str) -> int:
        h, m, rest = ts.split(":")
        s, ms = rest.replace(".", ",").split(",")
        total_ms = (int(h) * 3600 + int(m) * 60 + int(s)) * 1000 + int(ms)
        return total_ms * 1000

    for blk in blocks:
        lines = [l.strip() for l in blk.splitlines() if l.strip()]
        if len(lines) < 3 or "-->" not in lines[1]:
            continue
        start_str, end_str = [p.strip() for p in lines[1].split("-->", 1)]
        start_us = to_us(start_str)
        end_us = to_us(end_str)
        dur_us = max(end_us - start_us, 400_000)
        subtitle_text = " ".join(lines[2:])
        entries.append((start_us, dur_us, subtitle_text))
    return entries


def _resolve_main_video(draft_dir: Path, props: Optional[dict[str, Any]]) -> Optional[Path]:
    draft_jumpcut = draft_dir / "jumpcut.mp4"
    if draft_jumpcut.is_file():
        return draft_jumpcut

    if props and props.get("videoSrc"):
        rel = str(props["videoSrc"]).lstrip("/\\")
        cand = config.REMOTION_PUBLIC_DIR / rel
        if cand.is_file():
            shutil.copy2(cand, draft_jumpcut)
            return draft_jumpcut

    for name in ("raw.mp4", "preview.mp4"):
        cand = draft_dir / name
        if cand.is_file():
            return cand
    return None


def _resolve_broll_image(draft_dir: Path, image_src: str, idx: int) -> Optional[Path]:
    assets_dir = draft_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    raw_path = Path(image_src)
    if raw_path.is_file():
        return raw_path
    in_draft = draft_dir / image_src
    if in_draft.is_file():
        return in_draft

    for ext in ("jpg", "jpeg", "png", "webp"):
        matches = sorted(assets_dir.glob(f"broll-{idx + 1}*.{ext}"))
        if matches:
            return matches[0]

    pub_cand = config.REMOTION_PUBLIC_DIR / image_src.lstrip("/\\")
    if pub_cand.is_file():
        persisted = assets_dir / pub_cand.name
        if not persisted.is_file():
            shutil.copy2(pub_cand, persisted)
        return persisted

    all_brolls: list[Path] = []
    for pat in ("broll-*.jpg", "broll-*.png", "visual-*.jpg", "visual-*.png"):
        all_brolls.extend(sorted(assets_dir.glob(pat)))
    if idx < len(all_brolls):
        return all_brolls[idx]
    return None


def _build_script_from_director_props(
    draft_mod: Any,
    script: Any,
    draft_dir: Path,
    props: dict[str, Any],
) -> dict[str, Any]:
    fps = int(props.get("fps", 30) or 30)
    main_video = _resolve_main_video(draft_dir, props)
    cover_img = draft_dir / "assets" / "cover.jpg"

    stats: dict[str, Any] = {
        "mode": "director_props",
        "main_video": main_video.name if main_video else "",
        "has_raw_video": bool(main_video),
        "cuts_count": 0,
        "brolls_count": 0,
        "captions_count": 0,
    }

    main_track = script.append_track(draft_mod.TrackSpec(draft_mod.TrackType.video, name="main_video"))

    if main_video and main_video.is_file():
        vid_mat = draft_mod.VideoMaterial(str(main_video.resolve()))
        actual_dur_us = min(vid_mat.duration, _probe_video_duration_us(main_video))
        props_dur_us = _frames_to_us(int(props.get("durationInFrames", 0) or 0), fps)
        total_us = min(actual_dur_us, props_dur_us) if props_dur_us > SEC else actual_dur_us

        raw_cuts = props.get("cuts") or []
        parsed_cuts: list[tuple[int, float]] = []
        for c in raw_cuts:
            st = max(0, _frames_to_us(int(c.get("startFrame", 0)), fps))
            zm = float(c.get("zoom", 1.0) or 1.0)
            if st < total_us - 100_000:
                parsed_cuts.append((st, zm))
        parsed_cuts.sort(key=lambda x: x[0])

        clean_cuts: list[tuple[int, float]] = []
        for st, zm in parsed_cuts:
            if not clean_cuts:
                clean_cuts.append((0, zm))
            elif st - clean_cuts[-1][0] >= 300_000:
                clean_cuts.append((st, zm))
        if not clean_cuts:
            clean_cuts = [(0, 1.0)]

        for idx, (st_us, zoom) in enumerate(clean_cuts):
            end_us = clean_cuts[idx + 1][0] if idx + 1 < len(clean_cuts) else total_us
            dur_us = end_us - st_us
            if dur_us < 100_000:
                continue
            tr = draft_mod.Timerange(st_us, dur_us)
            seg = draft_mod.VideoSegment(
                vid_mat,
                target_timerange=tr,
                source_timerange=tr,
                clip_settings=draft_mod.ClipSettings(scale_x=zoom, scale_y=zoom),
            )
            script.add_segment(seg, track=main_track)
            stats["cuts_count"] += 1
    elif cover_img.is_file():
        total_us = 5 * SEC
        seg = draft_mod.VideoSegment(
            str(cover_img.resolve()),
            target_timerange=draft_mod.Timerange(0, total_us),
        )
        script.add_segment(seg, track=main_track)
        stats["cuts_count"] = 1
    else:
        total_us = 10 * SEC

    # 画中画 B-roll 轨（防重叠自动分轨）+ 标签轨
    brolls = props.get("brolls") or []
    pip_tracks: list[tuple[Any, int]] = []
    label_tracks: list[tuple[Any, int]] = []

    for idx, br in enumerate(brolls):
        img_path = _resolve_broll_image(draft_dir, str(br.get("imageSrc", "")), idx)
        if not img_path or not img_path.is_file():
            continue
        start_us = max(0, _frames_to_us(int(br.get("startFrame", 0)), fps))
        dur_us = max(SEC, _frames_to_us(int(br.get("durationFrames", 105)), fps))
        if start_us >= total_us - 300_000:
            continue
        dur_us = min(dur_us, total_us - start_us)

        chosen_pip: Optional[int] = None
        for t_idx, (_, last_end) in enumerate(pip_tracks):
            if start_us >= last_end + 50_000:
                chosen_pip = t_idx
                break
        if chosen_pip is None:
            new_ref = script.append_track(
                draft_mod.TrackSpec(draft_mod.TrackType.video, name=f"broll_pip_{len(pip_tracks) + 1}")
            )
            pip_tracks.append((new_ref, 0))
            chosen_pip = len(pip_tracks) - 1

        pip_ref, _ = pip_tracks[chosen_pip]
        pip_seg = draft_mod.VideoSegment(
            str(img_path.resolve()),
            target_timerange=draft_mod.Timerange(start_us, dur_us),
            clip_settings=draft_mod.ClipSettings(scale_x=0.78, scale_y=0.78, transform_x=0.0, transform_y=0.18),
        )
        try:
            pip_seg.add_animation(draft_mod.IntroType.向上滑动, duration="0.3s")
            pip_seg.add_animation(draft_mod.OutroType.向下滑动, duration="0.25s")
        except Exception:
            pass
        script.add_segment(pip_seg, track=pip_ref)
        pip_tracks[chosen_pip] = (pip_ref, start_us + dur_us)
        stats["brolls_count"] += 1

        label_txt = str(br.get("label", "")).strip()
        if label_txt:
            chosen_lbl: Optional[int] = None
            for t_idx, (_, last_end) in enumerate(label_tracks):
                if start_us >= last_end + 50_000:
                    chosen_lbl = t_idx
                    break
            if chosen_lbl is None:
                lbl_ref = script.append_track(
                    draft_mod.TrackSpec(draft_mod.TrackType.text, name=f"broll_label_{len(label_tracks) + 1}")
                )
                label_tracks.append((lbl_ref, 0))
                chosen_lbl = len(label_tracks) - 1

            lbl_ref, _ = label_tracks[chosen_lbl]
            lbl_seg = draft_mod.TextSegment(
                label_txt,
                draft_mod.Timerange(start_us, dur_us),
                style=draft_mod.TextStyle(
                    size=6.5,
                    bold=True,
                    color=(1.0, 1.0, 1.0),
                    align=1,
                    auto_wrapping=True,
                    max_line_width=0.78,
                ),
                clip_settings=draft_mod.ClipSettings(transform_x=0.0, transform_y=0.58),
                background=draft_mod.TextBackground(
                    color="#1E293B",
                    style=1,
                    alpha=0.88,
                    round_radius=0.35,
                    height=0.14,
                    width=0.22,
                ),
            )
            try:
                lbl_seg.add_animation(draft_mod.TextIntro.向上滑动, duration="0.25s")
                lbl_seg.add_animation(draft_mod.TextOutro.向上溶解, duration="0.2s")
            except Exception:
                pass
            script.add_segment(lbl_seg, track=lbl_ref)
            label_tracks[chosen_lbl] = (lbl_ref, start_us + dur_us)

    # 开场 Hook 标题轨
    title_txt = str(props.get("title", "")).strip()
    if title_txt:
        hook_dur = min(int(3.2 * SEC), total_us)
        if hook_dur >= 800_000:
            hook_track = script.append_track(draft_mod.TrackSpec(draft_mod.TrackType.text, name="hook_title"))
            hook_seg = draft_mod.TextSegment(
                title_txt,
                draft_mod.Timerange(0, hook_dur),
                style=draft_mod.TextStyle(
                    size=9.5,
                    bold=True,
                    color=(1.0, 0.94, 0.45),
                    align=1,
                    auto_wrapping=True,
                    max_line_width=0.80,
                ),
                clip_settings=draft_mod.ClipSettings(transform_x=0.0, transform_y=0.42),
                border=draft_mod.TextBorder(color=(0.0, 0.0, 0.0), width=45.0),
                background=draft_mod.TextBackground(
                    color="#0F172A",
                    style=1,
                    alpha=0.78,
                    round_radius=0.3,
                    height=0.18,
                    width=0.24,
                ),
            )
            try:
                hook_seg.add_animation(draft_mod.TextIntro.向上滑动, duration="0.3s")
                hook_seg.add_animation(draft_mod.TextOutro.向上溶解, duration="0.25s")
            except Exception:
                pass
            script.add_segment(hook_seg, track=hook_track)

    # 字幕轨
    captions = props.get("captions") or []
    if captions:
        cap_track = script.append_track(draft_mod.TrackSpec(draft_mod.TrackType.text, name="captions"))
        prev_end = 0
        for cap in captions:
            txt = str(cap.get("text", "")).strip()
            if not txt:
                continue
            st_us = _frames_to_us(int(cap.get("startFrame", 0)), fps)
            ed_us = _frames_to_us(int(cap.get("endFrame", 0)), fps)
            st_us = max(st_us, prev_end)
            ed_us = min(ed_us, total_us)
            dur_us = ed_us - st_us
            if dur_us < 120_000:
                continue

            has_hl = bool(str(cap.get("highlight", "")).strip())
            color = (1.0, 0.88, 0.25) if has_hl else (1.0, 1.0, 1.0)
            size = 8.4 if has_hl else 7.6

            cap_seg = draft_mod.TextSegment(
                txt,
                draft_mod.Timerange(st_us, dur_us),
                style=draft_mod.TextStyle(
                    size=size,
                    bold=True,
                    color=color,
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

    return stats


def _build_script_fallback(draft_mod: Any, script: Any, draft_dir: Path) -> dict[str, Any]:
    main_video = _resolve_main_video(draft_dir, None)
    cover_img = draft_dir / "assets" / "cover.jpg"
    srt_file = draft_dir / "subtitles.srt"

    stats: dict[str, Any] = {
        "mode": "fallback_raw",
        "main_video": main_video.name if main_video else "",
        "has_raw_video": bool(main_video),
        "cuts_count": 1,
        "brolls_count": 0,
        "captions_count": 0,
    }

    main_track = script.append_track(draft_mod.TrackSpec(draft_mod.TrackType.video, name="main_video"))
    if main_video and main_video.is_file():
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

    assets_dir = draft_dir / "assets"
    broll_files = sorted(assets_dir.glob("broll-*.jpg")) or sorted(assets_dir.glob("visual-*.jpg"))
    if broll_files and total_us > 6 * SEC:
        pip_track = script.append_track(draft_mod.TrackSpec(draft_mod.TrackType.video, name="broll_pip"))
        for idx, img in enumerate(broll_files):
            ratio = 0.22 + (0.55 * idx / max(1, len(broll_files)))
            st_us = int(total_us * ratio)
            dur_us = min(4 * SEC, total_us - st_us)
            if dur_us < SEC:
                continue
            pip_seg = draft_mod.VideoSegment(
                str(img.resolve()),
                target_timerange=draft_mod.Timerange(st_us, dur_us),
                clip_settings=draft_mod.ClipSettings(scale_x=0.78, scale_y=0.78, transform_y=0.18),
            )
            script.add_segment(pip_seg, track=pip_track)
            stats["brolls_count"] += 1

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
) -> dict[str, object]:
    """为指定草稿目录导出多轨道剪映草稿工程（Windows 默认阻止写入 C 盘并在本地保留备份）。"""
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
    folder = draft_mod.DraftFolder(str(primary_root.resolve()))
    script = folder.create_draft(slug, 1080, 1920, fps=30, allow_replace=True)

    props_path = draft_dir / "remotion_props.json"
    if props_path.is_file():
        props = json.loads(props_path.read_text(encoding="utf-8"))
        stats = _build_script_from_director_props(draft_mod, script, draft_dir, props)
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

    synced_to_jianying = jy_root is not None
    return {
        "ok": True,
        "slug": slug,
        "engine": "pyJianYingDraft",
        "mode": stats["mode"],
        "main_video": stats["main_video"],
        "has_raw_video": stats["has_raw_video"],
        "cuts_count": stats["cuts_count"],
        "brolls_count": stats["brolls_count"],
        "captions_count": stats["captions_count"],
        "synced_to_jianying": synced_to_jianying,
        "jianying_dir": str(primary_draft_dir) if synced_to_jianying else "",
        "local_export_dir": str(local_export_dir),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Media Desk 可选剪映草稿工程导出器")
    parser.add_argument("--draft", default="", help="草稿目录名（位于 media-desk/drafts/ 下，留空则自动选最近草稿）")
    parser.add_argument("--jy-root", default="", help="自定义非 C 盘草稿根目录（留空则自动探测）")
    parser.add_argument("--name", default="", help="导出后的草稿名（默认使用草稿目录名）")
    args = parser.parse_args()

    draft_dir = config.resolve_draft_dir(args.draft or None)
    res = generate_jianying_draft(
        draft_dir,
        custom_jy_root=args.jy_root or None,
        draft_name=args.name or None,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
