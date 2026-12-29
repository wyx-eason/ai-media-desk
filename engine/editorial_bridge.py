"""Media Desk V3.1 — Unified V2→V3 Editorial Bridge, Audio-First Master & Beat-Sync Pipeline.

Connects V2 non-destructive roughcut (`director_timeline.json`) to V3 editorial
stage rendering (`EditorialStage16x9` / `EditorialVerticalWrap9x16` via Remotion 4,
with automatic fallback to `engine/editorial_render.py`):

1. Audio-first master assembly: trims & concatenates kept A-roll clips from
   `director_timeline.json`, applies optional loudness normalization + speed
   adjustment *before* beat & caption alignment.
2. Automatic `beat_sync.py` integration: extracts speech pauses (`pauses`) and
   energy onsets (`onsets`) from the master voice track and snaps Visual Beat
   boundaries within ±0.25s.
3. Single-style contract enforcement: loads `templates/visual-styles/<style>.json`
   and guarantees all beats obey `allowed_bg` / `allowed_scene_modes` / `allowed_props`.
4. Deterministic validation + contact-sheet generator for `media-critic`.
5. Automatically builds `review.html` (via `engine/review_player.py`) after render.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Optional

if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import beat_sync, config, editorial_render, sfx_library, timeline

DEFAULT_V3_STYLE = "editorial-paper"

STYLE_DEFAULTS: dict[str, dict[str, Any]] = {
    "editorial-paper": {
        "allowed_bg": ["paper", "dark"],
        "forbidden_bg": ["forest"],
        "allowed_scene_modes": ["circle_pip_stage", "spotlight_doc"],
        "forbidden_scene_modes": ["infographic_corner_pip"],
        "allowed_props": [
            "hero_card",
            "calendar_flip",
            "stamp_card",
            "arrow_compare",
            "thought_bubble",
            "spotlight_doc",
        ],
        "beat_cadence_sec": [1.5, 2.5],
        "default_bg": "paper",
        "default_scene_mode": "circle_pip_stage",
    },
    "podcast-collage": {
        "allowed_bg": ["forest", "dark"],
        "forbidden_bg": ["paper"],
        "allowed_scene_modes": ["talking_full", "infographic_corner_pip"],
        "forbidden_scene_modes": ["circle_pip_stage"],
        "allowed_props": ["infographic_collage", "hero_card"],
        "beat_cadence_sec": [2.0, 3.5],
        "default_bg": "forest",
        "default_scene_mode": "infographic_corner_pip",
    },
    "minimal-dark": {
        "allowed_bg": ["dark"],
        "forbidden_bg": ["paper", "forest"],
        "allowed_scene_modes": ["circle_pip_stage", "spotlight_doc"],
        "forbidden_scene_modes": ["infographic_corner_pip"],
        "allowed_props": [
            "hero_card",
            "arrow_compare",
            "stamp_card",
            "spotlight_doc",
        ],
        "beat_cadence_sec": [1.5, 2.5],
        "default_bg": "dark",
        "default_scene_mode": "circle_pip_stage",
    },
}

PROP_SFX_MAP: dict[str, str] = {
    "hero_card": "whoosh",
    "calendar_flip": "tick",
    "stamp_card": "pop",
    "arrow_compare": "switch",
    "thought_bubble": "pop",
    "spotlight_doc": "marker",
    "infographic_collage": "whoosh",
}


def load_v3_style_preset(style_id: str) -> dict[str, Any]:
    """Load style JSON from templates/visual-styles and merge V3 guardrails."""
    sid = (style_id or DEFAULT_V3_STYLE).strip()
    if sid == "studio-light":
        sid = DEFAULT_V3_STYLE
    base = dict(STYLE_DEFAULTS.get(sid, STYLE_DEFAULTS[DEFAULT_V3_STYLE]))
    preset_path = config.TEMPLATES_DIR / "visual-styles" / f"{sid}.json"
    if preset_path.is_file():
        try:
            raw = json.loads(preset_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                merged = dict(base)
                merged.update(raw)
                for key in (
                    "allowed_bg",
                    "forbidden_bg",
                    "allowed_scene_modes",
                    "forbidden_scene_modes",
                    "allowed_props",
                    "beat_cadence_sec",
                ):
                    if key not in merged or not merged[key]:
                        merged[key] = base[key]
                merged["id"] = sid
                return merged
        except Exception:
            pass
    base["id"] = sid
    return base


def _require_ffmpeg() -> str:
    exe = config.resolve_ffmpeg_exe()
    if not exe:
        raise FileNotFoundError("未检测到 FFmpeg，请先安装 FFmpeg 或在 config.json 配置 ffmpeg_exe。")
    return str(exe)


def _resolve_clip_path(draft_dir: Path, src: str) -> Optional[Path]:
    if not src:
        return None
    p = Path(src)
    if p.is_file():
        return p.resolve()
    cand = draft_dir / src
    if cand.is_file():
        return cand.resolve()
    return None


def build_aroll_master(
    draft_dir: Path,
    tl: dict[str, Any],
    *,
    speed: float = 1.0,
    loudnorm: bool = True,
) -> tuple[Optional[Path], Optional[Path], float]:
    """Assemble kept non-destructive A-roll slices into a single synced master MP4 + WAV.

    Follows the Audio-First rule: speed & loudness normalization happen here
    BEFORE beat snapping and caption mapping.
    """
    aroll_clips = tl.get("tracks", {}).get("a_roll", [])
    if not aroll_clips:
        return None, None, 1.0

    ffmpeg = _require_ffmpeg()
    speed = max(0.8, min(1.35, float(speed)))
    out_video = draft_dir / "_v3_aroll_cut.mp4"
    out_wav = draft_dir / "_v3_voice.wav"

    valid_clips: list[tuple[Path, float, float]] = []
    for clip in aroll_clips:
        src_path = _resolve_clip_path(draft_dir, str(clip.get("source", "")))
        if not src_path:
            continue
        s_in = max(0.0, float(clip.get("source_in", 0.0)))
        s_out = max(s_in + 0.08, float(clip.get("source_out", s_in + 1.0)))
        valid_clips.append((src_path, s_in, s_out))

    if not valid_clips:
        return None, None, speed

    with tempfile.TemporaryDirectory(prefix="md_v3_aroll_") as tmp:
        tmp_dir = Path(tmp)
        seg_files: list[Path] = []
        for idx, (src_path, s_in, s_out) in enumerate(valid_clips):
            seg_out = tmp_dir / f"seg_{idx:03d}.mp4"
            dur = max(0.08, s_out - s_in)
            vf_parts = ["fps=30"]
            af_parts: list[str] = []
            if abs(speed - 1.0) > 1e-3:
                vf_parts.append(f"setpts=PTS/{speed:.4f}")
                af_parts.append(f"atempo={speed:.4f}")
            if loudnorm:
                af_parts.append("loudnorm=I=-16:TP=-1.5:LRA=11")

            cmd = [
                ffmpeg,
                "-y",
                "-ss",
                f"{s_in:.4f}",
                "-t",
                f"{dur:.4f}",
                "-i",
                str(src_path),
                "-vf",
                ",".join(vf_parts),
            ]
            if af_parts:
                cmd += ["-af", ",".join(af_parts)]
            cmd += [
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "18",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-b:a",
                "192k",
                str(seg_out),
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            seg_files.append(seg_out)

        concat_txt = tmp_dir / "concat.txt"
        concat_txt.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in seg_files),
            encoding="utf-8",
        )
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_txt),
                "-c",
                "copy",
                "-movflags",
                "+faststart",
                str(out_video),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(out_video),
            "-vn",
            "-ac",
            "2",
            "-ar",
            "48000",
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return out_video, out_wav, speed


def _pick_beat_prop(
    idx: int,
    total: int,
    text: str,
    preset: dict[str, Any],
) -> tuple[str, str, str]:
    """Select (bg, scene_mode, prop) strictly within the locked preset whitelist."""
    allowed_props: list[str] = list(preset["allowed_props"])
    allowed_bg: list[str] = list(preset["allowed_bg"])
    allowed_modes: list[str] = list(preset["allowed_scene_modes"])

    if idx == 0 and "hero_card" in allowed_props:
        prop = "hero_card"
        bg = "dark" if "dark" in allowed_bg else allowed_bg[0]
        mode = "circle_pip_stage" if "circle_pip_stage" in allowed_modes else allowed_modes[0]
        return bg, mode, prop

    # Spotlight document for dense lists / URLs / conclusions
    if (
        "spotlight_doc" in allowed_props
        and "spotlight_doc" in allowed_modes
        and (idx == total - 1 or any(k in text for k in ("清单", "步骤", "公式", "原则", "网站", "工具", "总结")))
    ):
        bg = "dark" if "dark" in allowed_bg else allowed_bg[0]
        return bg, "spotlight_doc", "spotlight_doc"

    if "arrow_compare" in allowed_props and any(k in text for k in ("对比", "以前", "过去", "现在", "换成", "替代", "相比")):
        bg = "paper" if "paper" in allowed_bg else allowed_bg[0]
        mode = "circle_pip_stage" if "circle_pip_stage" in allowed_modes else allowed_modes[0]
        return bg, mode, "arrow_compare"

    if "stamp_card" in allowed_props and any(k in text for k in ("别再", "不要", "避坑", "退", "砍掉", "核心", "关键")):
        bg = "paper" if "paper" in allowed_bg else allowed_bg[0]
        mode = "circle_pip_stage" if "circle_pip_stage" in allowed_modes else allowed_modes[0]
        return bg, mode, "stamp_card"

    if "calendar_flip" in allowed_props and any(k in text for k in ("昨天", "前几天", "一年", "今年", "以前", "最近", "每天")):
        bg = "paper" if "paper" in allowed_bg else allowed_bg[0]
        mode = "circle_pip_stage" if "circle_pip_stage" in allowed_modes else allowed_modes[0]
        return bg, mode, "calendar_flip"

    if "thought_bubble" in allowed_props and any(k in text for k in ("以为", "为什么", "其实", "你想", "问题")):
        bg = "paper" if "paper" in allowed_bg else allowed_bg[0]
        mode = "circle_pip_stage" if "circle_pip_stage" in allowed_modes else allowed_modes[0]
        return bg, mode, "thought_bubble"

    # Cycle non-spotlight props to avoid visual fatigue
    cycle_props = [p for p in allowed_props if p != "spotlight_doc"] or allowed_props
    prop = cycle_props[idx % len(cycle_props)]
    bg = preset.get("default_bg", allowed_bg[0])
    if bg not in allowed_bg:
        bg = allowed_bg[0]
    mode = preset.get("default_scene_mode", allowed_modes[0])
    if mode not in allowed_modes:
        mode = allowed_modes[0]
    return bg, mode, prop


def _build_beats_from_captions(
    captions: list[dict[str, Any]],
    total_dur: float,
    preset: dict[str, Any],
    speed: float = 1.0,
) -> list[dict[str, Any]]:
    cadence = preset.get("beat_cadence_sec", [1.5, 2.5])
    min_sec = float(cadence[0])
    max_sec = float(cadence[1])
    scaled_dur = round(total_dur / speed, 3)

    if not captions:
        # Fallback uniform beats
        step = (min_sec + max_sec) * 0.5
        n = max(1, int(math.ceil(scaled_dur / step)))
        raw_groups: list[tuple[float, float, str]] = []
        for i in range(n):
            s = round(i * step, 3)
            e = round(min(scaled_dur, (i + 1) * step), 3)
            if e > s + 0.15:
                raw_groups.append((s, e, ""))
    else:
        raw_groups = []
        g_start = round(float(captions[0]["start"]) / speed, 3)
        g_end = round(float(captions[0]["end"]) / speed, 3)
        g_texts = [str(captions[0].get("text", "")).strip()]

        for cap in captions[1:]:
            c_start = round(float(cap["start"]) / speed, 3)
            c_end = round(float(cap["end"]) / speed, 3)
            c_text = str(cap.get("text", "")).strip()
            cur_dur = g_end - g_start
            next_dur = c_end - g_start
            if cur_dur < min_sec and next_dur <= max_sec + 0.8:
                g_end = c_end
                if c_text:
                    g_texts.append(c_text)
            else:
                raw_groups.append((g_start, g_end, " ".join(g_texts).strip()))
                g_start, g_end = c_start, c_end
                g_texts = [c_text] if c_text else []
        raw_groups.append((g_start, max(g_end, scaled_dur), " ".join(g_texts).strip()))

    # Make beats contiguous from 0.0 to scaled_dur
    if raw_groups:
        first_s, first_e, first_t = raw_groups[0]
        raw_groups[0] = (0.0, first_e, first_t)
        for i in range(1, len(raw_groups)):
            prev_s, prev_e, prev_t = raw_groups[i - 1]
            cur_s, cur_e, cur_t = raw_groups[i]
            mid = round((prev_e + cur_s) * 0.5, 3) if cur_s > prev_e else cur_s
            raw_groups[i - 1] = (prev_s, mid, prev_t)
            raw_groups[i] = (mid, cur_e, cur_t)
        last_s, _, last_t = raw_groups[-1]
        raw_groups[-1] = (last_s, max(last_s + 0.5, scaled_dur), last_t)

    beats: list[dict[str, Any]] = []
    total = len(raw_groups)
    for idx, (s, e, caption) in enumerate(raw_groups):
        bg, mode, prop = _pick_beat_prop(idx, total, caption, preset)
        short_head = caption[:14] if caption else f"要点 {idx + 1}"
        beat: dict[str, Any] = {
            "id": f"beat-{idx + 1:02d}",
            "start": round(s, 3),
            "end": round(e, 3),
            "bg": bg,
            "scene_mode": mode,
            "prop": prop,
            "caption": caption,
            "sfx": PROP_SFX_MAP.get(prop, "whoosh"),
        }
        if prop == "hero_card":
            beat.update({"headline": caption[:5] if caption else f"要点 {idx + 1}", "subhead": short_head, "tag": f"#{idx + 1}"})
        elif prop == "calendar_flip":
            beat.update({"label": "关键节点", "sub": short_head})
        elif prop == "stamp_card":
            beat.update({"card_title": short_head, "tier": "重点", "stamp": "核心要点"})
        elif prop == "arrow_compare":
            beat.update(
                {
                    "old_title": "传统做法",
                    "old_stamp": "× 耗时",
                    "new_title": short_head,
                    "new_sub": "AI 工作流提效",
                    "new_highlight": "推荐方案",
                    "badge": "升级",
                }
            )
        elif prop == "spotlight_doc":
            beat.update(
                {
                    "doc_url": "media-desk / notes",
                    "doc_heading": short_head,
                    "doc_lines": [f"• {caption or '核心结论与行动步骤'}"],
                }
            )
        elif prop == "infographic_collage":
            beat.update(
                {
                    "pills": ["核心观点", "实操拆解"],
                    "step_from": "旧流程",
                    "step_to": short_head,
                    "collage_label": "V3 信息图",
                }
            )
        beats.append(beat)

    return beats


def mix_voice_sfx_bgm(
    draft_dir: Path,
    voice_wav: Path,
    beats: list[dict[str, Any]],
    *,
    bgm_path: Optional[Path] = None,
    bgm_db: float = -22.0,
    sfx_db: float = -12.0,
) -> Path:
    """Mix master voiceover with beat-aligned UI SFX and optional BGM (-22dB + 3s fade-out)."""
    ffmpeg = _require_ffmpeg()
    sfx_dir = draft_dir / "assets" / "sfx"
    sfx_library.ensure_sfx_pack(sfx_dir)
    out_mix = draft_dir / "_v3_audio_mix.wav"

    inputs: list[str] = ["-i", str(voice_wav)]
    filter_parts: list[str] = ["[0:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[voice]"]
    mix_labels: list[str] = ["[voice]"]
    idx = 1

    # Add beat-aligned UI SFX (skip beat 0 if start == 0.0 to avoid harsh click)
    for b_idx, beat in enumerate(beats):
        sfx_name = str(beat.get("sfx", "")).strip()
        if not sfx_name:
            continue
        sfx_file = sfx_dir / f"{sfx_name}.wav"
        if not sfx_file.is_file():
            continue
        delay_ms = max(0, int(round(float(beat.get("start", 0.0)) * 1000)))
        if b_idx == 0 and delay_ms == 0:
            delay_ms = 60
        inputs += ["-i", str(sfx_file)]
        lbl = f"sfx{idx}"
        filter_parts.append(
            f"[{idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            f"volume={sfx_db:.1f}dB,adelay={delay_ms}|{delay_ms}[{lbl}]"
        )
        mix_labels.append(f"[{lbl}]")
        idx += 1

    total_sec = max((float(b.get("end", 0.0)) for b in beats), default=10.0)
    if bgm_path and bgm_path.is_file():
        inputs += ["-stream_loop", "-1", "-i", str(bgm_path)]
        fade_start = max(0.0, total_sec - 3.0)
        filter_parts.append(
            f"[{idx}:a]atrim=0:{total_sec:.3f},aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            f"volume={bgm_db:.1f}dB,afade=t=out:st={fade_start:.3f}:d=3.0[bgm]"
        )
        mix_labels.append("[bgm]")

    if len(mix_labels) == 1:
        shutil.copy2(voice_wav, out_mix)
        return out_mix

    filter_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0:normalize=0[out]"
    )
    cmd = [
        ffmpeg,
        "-y",
        *inputs,
        "-filter_complex",
        ";".join(filter_parts),
        "-map",
        "[out]",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-c:a",
        "pcm_s16le",
        str(out_mix),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out_mix


def prepare_editorial_timeline(
    draft_dir: Path,
    *,
    style_id: str = DEFAULT_V3_STYLE,
    speed: float = 1.0,
    loudnorm: bool = True,
    snap_sec: float = 0.25,
    bgm_path: Optional[Path] = None,
) -> dict[str, Any]:
    """Build `editorial_timeline.json` from V2 `director_timeline.json` with beat_sync."""
    draft_dir = draft_dir.resolve()
    tl = timeline.load_timeline(draft_dir)
    preset = load_v3_style_preset(style_id)

    aroll_mp4, voice_wav, applied_speed = build_aroll_master(
        draft_dir, tl, speed=speed, loudnorm=loudnorm
    )

    cues: dict[str, list[float]] = {"onsets": [], "pauses": []}
    if voice_wav and voice_wav.is_file():
        cues = beat_sync.detect_audio_cues(voice_wav)
        (draft_dir / "audio_cues.json").write_text(
            json.dumps(cues, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    beats = _build_beats_from_captions(
        tl.get("tracks", {}).get("captions", []),
        float(tl.get("duration_sec", 0.0)),
        preset,
        speed=applied_speed,
    )

    # Prefer natural speech pauses first, then strong energy onsets
    combined_cues = sorted(set(cues.get("pauses", []) + cues.get("onsets", [])))
    if combined_cues and snap_sec > 0:
        beats = beat_sync.snap_beats_to_cues(beats, combined_cues, max_snap_sec=snap_sec)

    audio_mix: Optional[Path] = None
    if voice_wav and voice_wav.is_file():
        audio_mix = mix_voice_sfx_bgm(draft_dir, voice_wav, beats, bgm_path=bgm_path)

    title = str(tl.get("title", draft_dir.name)).strip() or draft_dir.name
    mid = max(1, len(title) // 2)
    title_line1 = title[:mid] if len(title) > 10 else title
    title_line2 = title[mid:] if len(title) > 10 else str(tl.get("badge_text", "Media Desk V3"))

    total_sec = max((float(b["end"]) for b in beats), default=12.0)
    fps = 30
    spec: dict[str, Any] = {
        "schema_version": "3.1",
        "slug": draft_dir.name,
        "title": title,
        "visual_style": preset["id"],
        "width": 1920,
        "height": 1080,
        "fps": fps,
        "durationInFrames": max(30, int(round(total_sec * fps))),
        "speed": applied_speed,
        "aRollSrc": aroll_mp4.name if aroll_mp4 else "",
        "audioSrc": audio_mix.name if audio_mix else (voice_wav.name if voice_wav else ""),
        "titleLine1": title_line1,
        "titleLine2": title_line2,
        "footerTag": f"Media Desk V3 · {preset.get('name', preset['id'])}",
        "beats": beats,
    }

    spec_path = draft_dir / "editorial_timeline.json"
    spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "ok": True,
        "slug": draft_dir.name,
        "visual_style": preset["id"],
        "beats_count": len(beats),
        "cues_pauses": len(cues.get("pauses", [])),
        "cues_onsets": len(cues.get("onsets", [])),
        "duration_sec": round(total_sec, 3),
        "editorial_timeline": str(spec_path),
        "aroll_master": str(aroll_mp4) if aroll_mp4 else "",
        "audio_mix": str(audio_mix) if audio_mix else "",
    }


def validate_editorial_timeline(
    draft_dir: Path,
    *,
    video_path: Optional[Path] = None,
    make_contact_sheet: bool = False,
) -> dict[str, Any]:
    """Deterministic single-style purity + pacing validation for media-critic."""
    spec_path = draft_dir / "editorial_timeline.json"
    if not spec_path.is_file():
        return {"ok": False, "verdict": "FAIL", "errors": [f"未找到 {spec_path.name}"]}

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    style_id = str(spec.get("visual_style", DEFAULT_V3_STYLE))
    preset = load_v3_style_preset(style_id)
    allowed_bg = set(preset["allowed_bg"])
    forbidden_bg = set(preset["forbidden_bg"])
    allowed_modes = set(preset["allowed_scene_modes"])
    forbidden_modes = set(preset["forbidden_scene_modes"])
    allowed_props = set(preset["allowed_props"])

    errors: list[str] = []
    warnings: list[str] = []
    beats = spec.get("beats", [])
    if not beats:
        errors.append("beats 数组为空")

    prev_end = 0.0
    for i, b in enumerate(beats):
        bid = b.get("id", f"beat-{i + 1:02d}")
        s = float(b.get("start", 0.0))
        e = float(b.get("end", 0.0))
        dur = e - s
        bg = str(b.get("bg", ""))
        mode = str(b.get("scene_mode", ""))
        prop = str(b.get("prop", ""))

        if e <= s:
            errors.append(f"{bid}: end({e}) <= start({s})")
        if i > 0 and abs(s - prev_end) > 0.05:
            warnings.append(f"{bid}: 与上一拍存在 {round(s - prev_end, 3)}s 缝隙/重叠")
        if dur > 4.2:
            warnings.append(f"{bid}: 时长 {dur:.2f}s 超过 4.2s，可能存在画面静止疲劳")
        if bg in forbidden_bg or bg not in allowed_bg:
            errors.append(f"{bid}: bg='{bg}' 违反风格 '{style_id}' 白名单 {sorted(allowed_bg)}")
        if mode in forbidden_modes or mode not in allowed_modes:
            errors.append(f"{bid}: scene_mode='{mode}' 违反风格 '{style_id}' 白名单 {sorted(allowed_modes)}")
        if prop and prop not in allowed_props:
            warnings.append(f"{bid}: prop='{prop}' 不在 '{style_id}' 推荐道具列表 {sorted(allowed_props)}")
        prev_end = e

    contact_sheet_path = ""
    if make_contact_sheet and video_path and video_path.is_file() and beats:
        contact_sheet_path = str(generate_critic_contact_sheet(draft_dir, video_path, beats))

    return {
        "ok": len(errors) == 0,
        "verdict": "PASS" if len(errors) == 0 else "FAIL",
        "visual_style": style_id,
        "beats_count": len(beats),
        "errors": errors,
        "warnings": warnings,
        "contact_sheet": contact_sheet_path,
    }


def generate_critic_contact_sheet(
    draft_dir: Path,
    video_path: Path,
    beats: list[dict[str, Any]],
    max_frames: int = 12,
) -> Path:
    """Extract midpoint frames of evenly sampled beats into a grid image for media-critic."""
    ffmpeg = _require_ffmpeg()
    out_jpg = draft_dir / "_critic_contact_sheet.jpg"
    sample_indices = (
        list(range(len(beats)))
        if len(beats) <= max_frames
        else [int(round(i * (len(beats) - 1) / (max_frames - 1))) for i in range(max_frames)]
    )
    cols = min(4, max(1, len(sample_indices)))
    rows = int(math.ceil(len(sample_indices) / cols))

    with tempfile.TemporaryDirectory(prefix="md_critic_") as tmp:
        tmp_dir = Path(tmp)
        frame_files: list[Path] = []
        for k, bi in enumerate(sample_indices):
            b = beats[bi]
            mid_t = (float(b["start"]) + float(b["end"])) * 0.5
            fp = tmp_dir / f"f_{k:02d}.png"
            subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-ss",
                    f"{mid_t:.3f}",
                    "-i",
                    str(video_path),
                    "-frames:v",
                    "1",
                    "-vf",
                    "scale=480:-1",
                    str(fp),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if fp.is_file():
                frame_files.append(fp)

        if not frame_files:
            raise RuntimeError("未能从视频抽取任何质检帧")

        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-i",
                str(tmp_dir / "f_%02d.png"),
                "-filter_complex",
                f"tile={cols}x{rows}:padding=8:margin=8:color=0x111114",
                "-frames:v",
                "1",
                str(out_jpg),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    return out_jpg


def _run_remotion_render(
    draft_dir: Path,
    spec: dict[str, Any],
    out_16x9: Path,
    out_9x16: Optional[Path] = None,
) -> None:
    """Render via Remotion 4 strictly (no silent fallback; raises clear error on failure)."""
    node_exe = config.resolve_node_exe()
    remotion_dir = config.REMOTION_DIR
    if not node_exe:
        raise RuntimeError("未检测到 Node.js 环境，无法使用 Remotion 4 渲染（已禁用静默降级）。")
    if not (remotion_dir / "node_modules").is_dir():
        raise RuntimeError(f"未检测到 {remotion_dir / 'node_modules'}，请先在 remotion-studio 目录安装依赖。")

    stage_rel = Path("_v3_stage") / draft_dir.name
    stage_pub = config.REMOTION_PUBLIC_DIR / stage_rel
    stage_pub.mkdir(parents=True, exist_ok=True)

    remotion_props = dict(spec)
    for key in ("aRollSrc", "audioSrc"):
        val = str(remotion_props.get(key, "")).strip()
        if val:
            src_f = _resolve_clip_path(draft_dir, val)
            if src_f:
                dst_f = stage_pub / src_f.name
                shutil.copy2(src_f, dst_f)
                remotion_props[key] = f"{stage_rel.as_posix()}/{src_f.name}"

    props_file = draft_dir / "_remotion_editorial_props.json"
    props_file.write_text(json.dumps(remotion_props, ensure_ascii=False, indent=2), encoding="utf-8")

    npx_cmd = "npx.cmd" if config.IS_WINDOWS else "npx"
    subprocess.run(
        [
            npx_cmd,
            "remotion",
            "render",
            "src/index.ts",
            "EditorialStage16x9",
            str(out_16x9),
            f"--props={props_file}",
            "--overwrite",
        ],
        cwd=str(remotion_dir),
        check=True,
    )
    if out_9x16 is not None:
        subprocess.run(
            [
                npx_cmd,
                "remotion",
                "render",
                "src/index.ts",
                "EditorialVerticalWrap9x16",
                str(out_9x16),
                f"--props={props_file}",
                "--overwrite",
            ],
            cwd=str(remotion_dir),
            check=True,
        )


def render_editorial_project(
    draft_dir: Path,
    *,
    engine_mode: str = "remotion",
    wrap_vertical: bool = False,
    name: str = "final_editorial",
) -> dict[str, Any]:
    """Render 16:9 (+ optional 9:16 wrap) via Remotion 4 by default and generate `review.html`."""
    draft_dir = draft_dir.resolve()
    spec_path = draft_dir / "editorial_timeline.json"
    if not spec_path.is_file():
        raise FileNotFoundError(f"未找到 {spec_path}，请先执行 --action prepare")

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    val = validate_editorial_timeline(draft_dir)
    if not val["ok"]:
        raise ValueError(f"单风格校验未通过，已中止渲染：{val['errors']}")

    out_16x9 = draft_dir / f"{name}_16x9.mp4"
    out_9x16 = draft_dir / f"{name}_9x16_wrap.mp4" if wrap_vertical else None

    if engine_mode == "remotion":
        _run_remotion_render(draft_dir, spec, out_16x9, out_9x16=out_9x16)
        used_engine = "remotion"
    elif engine_mode == "python":
        audio_src = _resolve_clip_path(draft_dir, str(spec.get("audioSrc", "")))
        editorial_render.render_editorial_16x9(spec, out_16x9, audio_path=audio_src)
        if out_9x16 is not None:
            editorial_render.wrap_vertical_9x16(
                out_16x9,
                out_9x16,
                title_line1=str(spec.get("titleLine1", spec.get("title", "Media Desk V3"))),
                title_line2=str(spec.get("titleLine2", "横屏动效精剪版")),
                footer_tag=str(spec.get("footerTag", "Media Desk V3")),
            )
        used_engine = "python"
    else:
        raise ValueError(f"不支持的渲染引擎：{engine_mode}（仅支持 remotion 或显式指定 python）")

    review_html = ""
    try:
        from engine import review_player

        review_html = str(review_player.generate_review_html(draft_dir, video_path=out_16x9))
    except Exception:
        review_html = ""

    return {
        "ok": True,
        "engine": used_engine,
        "out_16x9": str(out_16x9),
        "out_9x16": str(out_9x16) if out_9x16 else "",
        "review_html": review_html,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Media Desk V3.1 Unified Editorial Bridge")
    parser.add_argument("--draft", default="", help="Draft slug (omit to use latest draft)")
    parser.add_argument(
        "--action",
        choices=("prepare", "render", "validate", "all"),
        default="prepare",
        help="Pipeline action",
    )
    parser.add_argument("--style", default=DEFAULT_V3_STYLE, help="Locked visual style preset ID")
    parser.add_argument("--speed", type=float, default=1.0, help="Audio-first speech speed factor (e.g. 1.03)")
    parser.add_argument("--no-loudnorm", action="store_true", help="Disable FFmpeg loudnorm on A-roll master")
    parser.add_argument("--snap-sec", type=float, default=0.25, help="Max beat_sync snap window in seconds")
    parser.add_argument("--bgm", default="", help="Optional BGM audio path (mixed at -22dB + 3s fade-out)")
    parser.add_argument("--engine", choices=("remotion", "python"), default="remotion", help="Render backend (default: strict remotion, no silent fallback)")
    parser.add_argument("--wrap-vertical", action="store_true", help="Also output 9:16 vertical black-frame wrap")
    parser.add_argument("--name", default="final_editorial", help="Base output filename")
    parser.add_argument("--video", default="", help="Video path for validate --contact-sheet")
    parser.add_argument("--contact-sheet", action="store_true", help="Generate _critic_contact_sheet.jpg in validate")
    args = parser.parse_args()

    draft_dir = config.resolve_draft_dir(args.draft or None)
    bgm_path = Path(args.bgm).expanduser().resolve() if args.bgm else None

    if args.action == "prepare":
        res = prepare_editorial_timeline(
            draft_dir,
            style_id=args.style,
            speed=args.speed,
            loudnorm=not args.no_loudnorm,
            snap_sec=args.snap_sec,
            bgm_path=bgm_path,
        )
    elif args.action == "render":
        res = render_editorial_project(
            draft_dir,
            engine_mode=args.engine,
            wrap_vertical=args.wrap_vertical,
            name=args.name,
        )
    elif args.action == "validate":
        vp = Path(args.video) if args.video else (draft_dir / f"{args.name}_16x9.mp4")
        if not vp.is_absolute():
            vp = draft_dir / vp
        res = validate_editorial_timeline(draft_dir, video_path=vp, make_contact_sheet=args.contact_sheet)
    else:
        prep = prepare_editorial_timeline(
            draft_dir,
            style_id=args.style,
            speed=args.speed,
            loudnorm=not args.no_loudnorm,
            snap_sec=args.snap_sec,
            bgm_path=bgm_path,
        )
        rend = render_editorial_project(
            draft_dir,
            engine_mode=args.engine,
            wrap_vertical=args.wrap_vertical,
            name=args.name,
        )
        val = validate_editorial_timeline(
            draft_dir,
            video_path=Path(rend["out_16x9"]),
            make_contact_sheet=args.contact_sheet,
        )
        res = {"prepare": prep, "render": rend, "validate": val}

    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
