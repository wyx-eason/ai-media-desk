"""Media Desk V2 词级双档非破坏性粗剪引擎 (roughcut.py)。

相较 V1 的核心升级：
1. 多条实拍口播摄取：支持 `footage/a-roll/` 下多条原片（兼容旧版 `raw.mp4` / `preview.mp4`）；
2. 词级转录：开启 faster-whisper `word_timestamps=True`（CPU int8），输出 `transcript_words.json`；
3. 双档节奏模式：
   - `natural`（默认·自然呼吸档）：保留 0.25–0.42s 自然呼吸停顿，仅切除长卡壳、明显废词及相邻 NG 重复重说句；
   - `tight`（紧凑干货档）：强去气口，适合快节奏干货输出；
4. 完全非破坏性：默认不重编码烘焙 `jumpcut.mp4`，直接输出 `director_timeline.json`、
   `style_contract.md`、内置 UI 音效与交互式 `storyboard.html` 分镜门控板。
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any, Optional

import numpy as np

if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import config, remotion_edit, sfx_library, timeline

config.apply_runtime_env()

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".m4v", ".avi", ".webm"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}

FILLER_ONLY_PATTERNS = {
    "嗯",
    "呃",
    "额",
    "啊",
    "那个",
    "就是",
    "然后",
    "呃那个",
    "嗯那个",
    "哎",
}

PACING_PRESETS: dict[str, dict[str, Any]] = {
    "natural": {
        "label": "自然呼吸（保留自然停顿，仅删长卡壳与口误重说）",
        "vad_min_silence_ms": 620,
        "vad_speech_pad_ms": 180,
        "merge_gap_sec": 0.58,
        "pad_before_sec": 0.10,
        "pad_after_sec": 0.14,
    },
    "tight": {
        "label": "紧凑干货（强去气口，节奏密集）",
        "vad_min_silence_ms": 360,
        "vad_speech_pad_ms": 100,
        "merge_gap_sec": 0.30,
        "pad_before_sec": 0.05,
        "pad_after_sec": 0.06,
    },
}


def _normalize_zh_text(text: str) -> str:
    return re.sub(r"[\s，。！？、；：“”‘’\"',.!?;:（）()【】\[\]-]+", "", text).lower()


def _is_pure_filler(text: str) -> bool:
    norm = _normalize_zh_text(text)
    if not norm:
        return True
    return norm in FILLER_ONLY_PATTERNS


def _is_ng_repeat(prev_text: str, next_text: str) -> bool:
    """判断前一句是否为后一句的口误/NG 重说（高相似或前句为后句的残缺前缀重起）。"""
    a = _normalize_zh_text(prev_text)
    b = _normalize_zh_text(next_text)
    if len(a) < 3 or len(b) < 3:
        return False
    # 1. 前句明显短于后句，且开头 4+ 字完全一致（典型说一半卡壳重来）
    if len(a) <= len(b) + 2 and len(a) >= 4:
        prefix_len = min(len(a), 6)
        if b.startswith(a[:prefix_len]) and len(a) <= int(len(b) * 0.85):
            return True
    # 2. 两句文本高度相似（完整重说了一遍，通常保留后一遍）
    ratio = difflib.SequenceMatcher(None, a, b).ratio()
    if ratio >= 0.72 and len(b) >= len(a) * 0.8:
        return True
    return False


def _probe_media_info(media_path: Path) -> dict[str, Any]:
    ffprobe = config.resolve_ffprobe_exe()
    info = {"duration": 0.0, "width": 1080, "height": 1920, "fps": 30.0}
    if not ffprobe or not media_path.is_file():
        return info
    try:
        res = subprocess.run(
            [
                str(ffprobe),
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height,r_frame_rate:format=duration",
                "-of",
                "json",
                str(media_path),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        data = json.loads(res.stdout)
        fmt_dur = float(data.get("format", {}).get("duration", 0.0) or 0.0)
        info["duration"] = fmt_dur
        streams = data.get("streams") or []
        if streams:
            st = streams[0]
            info["width"] = int(st.get("width", 1080) or 1080)
            info["height"] = int(st.get("height", 1920) or 1920)
            rate = str(st.get("r_frame_rate", "30/1"))
            if "/" in rate:
                num, den = rate.split("/", 1)
                if float(den) > 0:
                    info["fps"] = round(float(num) / float(den), 2)
    except Exception:
        pass
    return info


def discover_aroll_sources(draft_dir: Path, source_name: Optional[str] = None) -> list[Path]:
    """发现草稿中的 A-roll 原片（优先 footage/a-roll/ 多条原片，兼容旧版 raw.mp4）。"""
    if source_name:
        direct = draft_dir / source_name
        if direct.is_file():
            return [direct]
        in_aroll = draft_dir / "footage" / "a-roll" / source_name
        if in_aroll.is_file():
            return [in_aroll]
        raise FileNotFoundError(f"未找到指定源视频：{source_name}")

    aroll_dir = draft_dir / "footage" / "a-roll"
    if aroll_dir.is_dir():
        found = sorted(p for p in aroll_dir.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTS)
        if found:
            return found

    for fallback in ("raw.mp4", "preview.mp4"):
        cand = draft_dir / fallback
        if cand.is_file():
            return [cand]

    raise FileNotFoundError(
        f"未在 {draft_dir} 找到实拍口播视频。请将原片放入 footage/a-roll/ 目录（支持多条素材），或命名为 raw.mp4 放在草稿根目录。"
    )


def _extract_audio_16k_float32(video_path: Path) -> np.ndarray:
    ffmpeg = config.resolve_ffmpeg_exe()
    if not ffmpeg:
        raise FileNotFoundError("未检测到 FFmpeg，请先运行 python engine/doctor.py 查看安装指引。")
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_wav = Path(tmp.name)
    try:
        subprocess.run(
            [
                str(ffmpeg),
                "-y",
                "-i",
                str(video_path),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-sample_fmt",
                "s16",
                str(tmp_wav),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        with wave.open(str(tmp_wav), "rb") as wf:
            pcm = wf.readframes(wf.getnframes())
        return np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
    finally:
        tmp_wav.unlink(missing_ok=True)


def transcribe_video_words(
    video_path: Path,
    pacing_mode: str = "natural",
    model_size: Optional[str] = None,
    whisper_model: Any = None,
) -> dict[str, Any]:
    """对单条视频进行词级时间戳转录，返回结构化句子、词列表与静音/口误标注。"""
    preset = PACING_PRESETS.get(pacing_mode, PACING_PRESETS["natural"])
    cfg = config.apply_runtime_env()
    resolved_model = model_size or str(cfg.get("whisper_model", "base"))

    if whisper_model is None:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise ImportError(
                "尚未安装 faster-whisper。请运行：pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt"
            ) from exc
        whisper_model = WhisperModel(resolved_model, device="cpu", compute_type="int8")

    audio_array = _extract_audio_16k_float32(video_path)
    segments_iter, info = whisper_model.transcribe(
        audio_array,
        language="zh",
        vad_filter=True,
        vad_parameters={
            "min_silence_duration_ms": int(preset["vad_min_silence_ms"]),
            "speech_pad_ms": int(preset["vad_speech_pad_ms"]),
        },
        word_timestamps=True,
        initial_prompt="以下是一段清晰自然的中文普通话短视频口播分享。",
    )

    sentences: list[dict[str, Any]] = []
    for seg in segments_iter:
        txt = (seg.text or "").strip()
        if not txt:
            continue
        words_list = []
        for w in getattr(seg, "words", None) or []:
            w_txt = str(getattr(w, "word", "") or "").strip()
            if not w_txt:
                continue
            words_list.append(
                {
                    "word": w_txt,
                    "start": round(max(0.0, float(w.start)), 4),
                    "end": round(max(float(w.start) + 0.02, float(w.end)), 4),
                    "prob": round(float(getattr(w, "probability", 1.0) or 1.0), 3),
                }
            )
        sentences.append(
            {
                "start": round(max(0.0, float(seg.start)), 4),
                "end": round(max(float(seg.start) + 0.1, float(seg.end)), 4),
                "text": txt,
                "words": words_list,
                "keep": True,
                "drop_reason": "",
            }
        )

    duration = float(getattr(info, "duration", 0.0) or 0.0)
    if duration <= 0.0:
        duration = _probe_media_info(video_path)["duration"] or 1.0

    # 自动标记纯废词 & 相邻 NG 重说句
    for i, sent in enumerate(sentences):
        if _is_pure_filler(sent["text"]):
            sent["keep"] = False
            sent["drop_reason"] = "filler"
            continue
        if i + 1 < len(sentences) and _is_ng_repeat(sent["text"], sentences[i + 1]["text"]):
            sent["keep"] = False
            sent["drop_reason"] = "ng_repeat"

    # 安全兜底：如果全被标删，至少保留所有原句
    if sentences and not any(s["keep"] for s in sentences):
        for s in sentences:
            s["keep"] = True
            s["drop_reason"] = ""

    return {
        "source": str(video_path.name),
        "duration": round(duration, 4),
        "pacing_mode": pacing_mode,
        "sentences": sentences,
    }


def _collect_initial_broll_and_overlays(
    draft_dir: Path,
    total_sec: float,
    visual_style: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """扫描草稿中的 b-roll 媒体：
    - `assets/broll-*` / `visual-*` -> b_roll 静态图轨
    - `footage/b-roll/*` -> 视频或高清晰录屏图，图片/录屏默认挂载 `ScreenFocusCard` 透明贴片建议
    """
    broll_tracks: list[dict[str, Any]] = []
    overlay_tracks: list[dict[str, Any]] = []

    assets_dir = draft_dir / "assets"
    if assets_dir.is_dir():
        img_cands: list[Path] = []
        for pat in ("broll-*.jpg", "broll-*.jpeg", "broll-*.png", "broll-*.webp", "visual-*.jpg", "visual-*.png"):
            img_cands.extend(sorted(assets_dir.glob(pat)))
        seen: set[Path] = set()
        unique_imgs = [c for c in img_cands if not (c in seen or seen.add(c))]
        for idx, img in enumerate(unique_imgs):
            rel = img.resolve().relative_to(draft_dir.resolve()).as_posix()
            start_s = min(max(2.5, total_sec * (0.20 + 0.55 * idx / max(1, len(unique_imgs)))), max(0.5, total_sec - 3.2))
            broll_tracks.append(
                {
                    "id": f"broll-{idx + 1}",
                    "kind": "image",
                    "source": rel,
                    "timeline_start": round(start_s, 3),
                    "duration": round(min(3.6, max(1.8, total_sec - start_s)), 3),
                    "label": f"核心图解 {idx + 1}",
                    "volume": 0.0,
                    "scale": 0.78,
                    "pos_y": 0.18,
                }
            )

    broll_footage_dir = draft_dir / "footage" / "b-roll"
    if broll_footage_dir.is_dir():
        items = sorted(
            p for p in broll_footage_dir.iterdir() if p.is_file() and p.suffix.lower() in (VIDEO_EXTS | IMAGE_EXTS)
        )
        style_data = config.load_visual_style(visual_style)
        default_sfx = style_data.get("defaultSfx", {})
        for idx, item in enumerate(items):
            rel = item.resolve().relative_to(draft_dir.resolve()).as_posix()
            start_s = min(max(3.0, total_sec * (0.25 + 0.50 * idx / max(1, len(items)))), max(0.5, total_sec - 3.5))
            dur_s = round(min(4.0, max(2.2, total_sec - start_s)), 3)
            if item.suffix.lower() in IMAGE_EXTS:
                # 录屏截图自动用 ScreenFocusCard 悬浮局部放大卡片展示
                overlay_tracks.append(
                    {
                        "id": f"ov-screen-{idx + 1}",
                        "component": "ScreenFocusCard",
                        "timeline_start": round(start_s, 3),
                        "duration": dur_s,
                        "style": visual_style,
                        "sfx": default_sfx.get("ScreenFocusCard", "whoosh"),
                        "rendered_mov": "",
                        "needs_render": True,
                        "props": {
                            "mediaSrc": rel,
                            "windowTitle": item.stem,
                            "badge": "实操聚焦",
                            "caption": f"关键界面放大演示 · {item.stem}",
                            "focusBox": {"x": 0.14, "y": 0.18, "w": 0.72, "h": 0.46},
                            "zoomTo": 1.38,
                        },
                    }
                )
            else:
                broll_tracks.append(
                    {
                        "id": f"broll-vid-{idx + 1}",
                        "kind": "video",
                        "source": rel,
                        "source_in": 0.0,
                        "timeline_start": round(start_s, 3),
                        "duration": dur_s,
                        "label": item.stem,
                        "volume": 0.0,
                        "scale": 0.82,
                        "pos_y": 0.14,
                    }
                )

    return broll_tracks, overlay_tracks


def build_nondestructive_roughcut(
    draft_dir: Path,
    source_name: Optional[str] = None,
    pacing_mode: str = "natural",
    visual_style: Optional[str] = None,
    model_size: Optional[str] = None,
    skip_transcribe: bool = False,
) -> dict[str, Any]:
    """执行 V2 非破坏性粗剪：产出 transcript_words.json + director_timeline.json + storyboard.html。"""
    draft_dir = draft_dir.resolve()
    draft_dir.mkdir(parents=True, exist_ok=True)
    preset = PACING_PRESETS.get(pacing_mode, PACING_PRESETS["natural"])
    cfg = config.load_config()
    resolved_style = (visual_style or str(cfg.get("default_visual_style", "studio-light"))).strip() or "studio-light"

    sources = discover_aroll_sources(draft_dir, source_name=source_name)
    transcript_file = draft_dir / "transcript_words.json"

    if skip_transcribe and transcript_file.is_file():
        transcript_doc = json.loads(transcript_file.read_text(encoding="utf-8"))
        take_results = transcript_doc.get("takes", [])
    else:
        from faster_whisper import WhisperModel

        resolved_model = model_size or str(cfg.get("whisper_model", "base"))
        shared_model = WhisperModel(resolved_model, device="cpu", compute_type="int8")
        take_results = []
        for src in sources:
            rel_src = src.resolve().relative_to(draft_dir).as_posix()
            res = transcribe_video_words(src, pacing_mode=pacing_mode, model_size=resolved_model, whisper_model=shared_model)
            res["source"] = rel_src
            take_results.append(res)

        transcript_doc = {
            "schema_version": "2.0",
            "slug": draft_dir.name,
            "pacing_mode": pacing_mode,
            "pacing_label": preset["label"],
            "takes": take_results,
        }
        transcript_file.write_text(json.dumps(transcript_doc, ensure_ascii=False, indent=2), encoding="utf-8")

    # 组装非破坏性 a_roll 片段与字幕轨
    title = remotion_edit._parse_hook_title(draft_dir / "script.md")
    tl = timeline.create_empty_timeline(
        slug=draft_dir.name,
        title=title,
        badge_text="实测秀",
        visual_style=resolved_style,
        pacing_mode=pacing_mode,
    )

    aroll_clips: list[dict[str, Any]] = []
    captions: list[dict[str, Any]] = []
    timeline_cursor = 0.0
    clip_idx = 0
    cap_idx = 0
    dropped_count = 0

    for take in take_results:
        rel_src = str(take["source"])
        take_dur = float(take.get("duration", 10.0) or 10.0)
        sents = take.get("sentences", [])

        if not sents:
            clip_idx += 1
            aroll_clips.append(
                {
                    "id": f"aroll-{clip_idx}",
                    "source": rel_src,
                    "source_in": 0.0,
                    "source_out": round(max(1.0, take_dur), 4),
                    "zoom": 1.0,
                    "volume": 1.0,
                    "text": "",
                    "removed_before": [],
                }
            )
            timeline_cursor += max(1.0, take_dur)
            continue

        # 按保留句子合并连续呼吸片段，并记录每段前被删掉的口误/废词
        pending_removed: list[dict[str, Any]] = []
        grouped: list[dict[str, Any]] = []
        for sent in sents:
            if not sent.get("keep", True):
                dropped_count += 1
                pending_removed.append(
                    {
                        "source": rel_src,
                        "start": sent["start"],
                        "end": sent["end"],
                        "text": sent["text"],
                        "reason": sent.get("drop_reason", "dropped"),
                    }
                )
                continue

            gap_limit = float(preset["merge_gap_sec"])
            if grouped and not pending_removed and (sent["start"] - grouped[-1]["raw_end"]) <= gap_limit:
                grouped[-1]["raw_end"] = sent["end"]
                grouped[-1]["sentences"].append(sent)
            else:
                grouped.append(
                    {
                        "raw_start": sent["start"],
                        "raw_end": sent["end"],
                        "sentences": [sent],
                        "removed_before": pending_removed,
                    }
                )
                pending_removed = []

        for grp in grouped:
            clip_idx += 1
            s_in = max(0.0, grp["raw_start"] - float(preset["pad_before_sec"]))
            s_out = min(take_dur, grp["raw_end"] + float(preset["pad_after_sec"]))
            if s_out <= s_in + 0.12:
                s_out = min(take_dur, s_in + 0.25)
            seg_dur = s_out - s_in
            combined_text = " ".join(s["text"] for s in grp["sentences"]).strip()

            aroll_clips.append(
                {
                    "id": f"aroll-{clip_idx}",
                    "source": rel_src,
                    "source_in": round(s_in, 4),
                    "source_out": round(s_out, 4),
                    "zoom": 1.0 if (clip_idx % 2 == 1) else 1.08,
                    "volume": 1.0,
                    "text": combined_text,
                    "removed_before": grp["removed_before"],
                }
            )

            # 映射字幕到新时间轴
            for s in grp["sentences"]:
                rel_s = max(0.0, s["start"] - s_in)
                rel_e = min(seg_dur, max(rel_s + 0.15, s["end"] - s_in))
                chunks = remotion_edit._split_caption_chunks(s["text"], timeline_cursor + rel_s, timeline_cursor + rel_e)
                for ch in chunks:
                    cap_idx += 1
                    row: dict[str, Any] = {
                        "id": f"cap-{cap_idx}",
                        "text": ch["text"],
                        "start": round(ch["start"], 4),
                        "end": round(ch["end"], 4),
                    }
                    hl = remotion_edit._pick_highlight(ch["text"])
                    if hl:
                        row["highlight"] = hl
                    captions.append(row)

            timeline_cursor += seg_dur

    tl["tracks"]["a_roll"] = aroll_clips
    tl["tracks"]["captions"] = captions
    timeline.recompute_timeline_metrics(tl)

    brolls, overlays = _collect_initial_broll_and_overlays(draft_dir, tl["duration_sec"], resolved_style)
    tl["tracks"]["b_roll"] = brolls
    tl["tracks"]["overlay"] = overlays

    # 生成内置 UI 音效库并同步 audio 轨
    sfx_library.ensure_sfx_pack(draft_dir / "assets" / "sfx")
    timeline.sync_overlay_sfx_track(tl, draft_dir=draft_dir)

    tl_path = timeline.save_timeline(draft_dir, tl)
    contract_path = timeline.write_style_contract(draft_dir, resolved_style)

    # 同步生成兼容旧版的 remotion_props.json（若未烘焙 jumpcut.mp4，先指回第一条原片）
    first_rel_src = aroll_clips[0]["source"] if aroll_clips else "raw.mp4"
    legacy_props = timeline.to_legacy_remotion_props(tl, video_src=first_rel_src)
    (draft_dir / "remotion_props.json").write_text(
        json.dumps(legacy_props, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 生成交互式 storyboard.html 分镜门控板
    storyboard_path: Optional[Path] = None
    try:
        from engine import storyboard

        storyboard_path = storyboard.generate_storyboard_html(draft_dir)
    except Exception:
        storyboard_path = None

    return {
        "ok": True,
        "slug": draft_dir.name,
        "pacing_mode": pacing_mode,
        "visual_style": resolved_style,
        "takes_count": len(take_results),
        "aroll_clips": len(aroll_clips),
        "dropped_sentences": dropped_count,
        "brolls_count": len(brolls),
        "overlays_count": len(overlays),
        "captions_count": len(captions),
        "duration_sec": tl["duration_sec"],
        "timeline_path": str(tl_path),
        "transcript_path": str(transcript_file),
        "style_contract_path": str(contract_path),
        "storyboard_path": str(storyboard_path) if storyboard_path else "",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Media Desk V2 词级双档非破坏性粗剪引擎")
    parser.add_argument("--draft", default="", help="草稿目录名（留空自动选最近草稿）")
    parser.add_argument("--source", default="", help="可选：指定单条原片文件名（留空则自动扫描 footage/a-roll/ 或 raw.mp4）")
    parser.add_argument("--pacing", choices=("natural", "tight"), default="natural", help="节奏档位：natural(自然呼吸) / tight(紧凑干货)")
    parser.add_argument("--style", default="", help="视觉预设 ID（如 studio-light / minimal-dark）")
    parser.add_argument("--model", default="", help="Whisper 模型：tiny / base / small")
    parser.add_argument("--skip-transcribe", action="store_true", help="复用已有 transcript_words.json 仅重算粗剪")
    args = parser.parse_args()

    draft_dir = config.resolve_draft_dir(args.draft or None)
    res = build_nondestructive_roughcut(
        draft_dir,
        source_name=args.source or None,
        pacing_mode=args.pacing,
        visual_style=args.style or None,
        model_size=args.model or None,
        skip_transcribe=args.skip_transcribe,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
