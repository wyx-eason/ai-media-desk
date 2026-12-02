"""Media Desk 智能动效粗剪与导演单构建引擎。

核心工作流：
1. 读取草稿目录下的 raw.mp4（或样片 preview.mp4）
2. 调用本地 faster-whisper + VAD 静音检测，获取逐句时间戳与停顿切点
3. 使用 FFmpeg trim + atrim + concat 做音画同步 Jump Cut（自动切除长气口）
4. 生成统一导演时间轴文件 `remotion_props.json`（可供 AI 助手审片纠错与编排）
5. 支持一键渲染 1080×1920 动效成片 `final_remotion.mp4`，或启动本地预览工作台微调
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np

if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import config

config.apply_runtime_env()

FPS = 30
HIGHLIGHT_KEYWORDS = [
    "核心",
    "重点",
    "关键",
    "第一步",
    "第二步",
    "第三步",
    "第一个",
    "第二个",
    "第三个",
    "省时间",
    "效率",
    "翻倍",
    "方法",
    "技巧",
    "步骤",
    "工具",
    "模板",
    "别再",
    "真正",
    "避坑",
]


def _parse_hook_title(script_path: Path) -> str:
    if not script_path.is_file():
        return "实用干货分享"
    text = script_path.read_text(encoding="utf-8")
    for line in text.splitlines():
        m = re.match(r"^\s*1\.\s*(.+)$", line)
        if m:
            title = m.group(1).strip()
            title = re.sub(r"【.*?】", "", title)
            title = re.sub(r"（.*?）", "", title)
            title = title.replace("**", "").strip()
            if title:
                first_clause = re.split(r"[！!？?]", title)[0].strip()
                if 8 <= len(first_clause) <= 24:
                    return first_clause
                return title[:24]
    return "实用干货分享"


def _pick_highlight(sentence: str) -> str | None:
    for kw in HIGHLIGHT_KEYWORDS:
        if kw in sentence:
            return kw
    m = re.search(r"(\d+\s*[个条步招种倍%分钟秒])", sentence)
    if m:
        return m.group(1)
    return None


def _split_caption_chunks(text: str, start_s: float, end_s: float, max_chars: int = 14) -> list[dict[str, Any]]:
    cleaned = re.sub(r"[，。！？、；：,.!?;:\s]+", " ", text).strip()
    if not cleaned:
        return []
    parts = [p.strip() for p in cleaned.split(" ") if p.strip()]
    merged: list[str] = []
    buf = ""
    for p in parts:
        if not buf:
            buf = p
        elif len(buf) + len(p) + 1 <= max_chars:
            buf = f"{buf} {p}"
        else:
            merged.append(buf)
            buf = p
    if buf:
        merged.append(buf)

    final_chunks: list[str] = []
    for item in merged:
        if len(item) <= max_chars + 2:
            final_chunks.append(item)
        else:
            for i in range(0, len(item), max_chars):
                final_chunks.append(item[i : i + max_chars])

    total_chars = max(1, sum(len(c) for c in final_chunks))
    total_dur = max(0.2, end_s - start_s)
    cursor = start_s
    out: list[dict[str, Any]] = []
    for idx, chunk in enumerate(final_chunks):
        dur = total_dur * (len(chunk) / total_chars)
        seg_end = end_s if idx == len(final_chunks) - 1 else cursor + dur
        out.append({"text": chunk, "start": cursor, "end": seg_end})
        cursor = seg_end
    return out


def _require_ffmpeg() -> str:
    exe = config.resolve_ffmpeg_exe()
    if not exe:
        raise FileNotFoundError(
            "未检测到 FFmpeg。请先安装 FFmpeg（Windows 可运行：winget install Gyan.FFmpeg），或运行 python engine/doctor.py 查看指引。"
        )
    return str(exe)


def _extract_audio_16k_float32(video_path: Path) -> np.ndarray:
    """用 FFmpeg 提取 16kHz 单声道 WAV 并转为 float32 数组。"""
    ffmpeg = _require_ffmpeg()
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_wav = Path(tmp.name)
    try:
        subprocess.run(
            [
                ffmpeg,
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


def transcribe_and_segment(video_path: Path, model_size: str | None = None) -> tuple[list[dict[str, Any]], float]:
    """使用 faster-whisper 识别语音并返回合并后的有效口播片段。"""
    cfg = config.apply_runtime_env()
    resolved_model = model_size or str(cfg.get("whisper_model", "base"))
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise ImportError(
            "尚未安装 faster-whisper。请运行：pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt"
        ) from exc

    audio_array = _extract_audio_16k_float32(video_path)
    model = WhisperModel(resolved_model, device="cpu", compute_type="int8")
    segments_iter, info = model.transcribe(
        audio_array,
        language="zh",
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 420, "speech_pad_ms": 120},
        word_timestamps=False,
        initial_prompt="以下是一段清晰自然的中文普通话短视频口播分享。",
    )
    raw_segs: list[dict[str, Any]] = []
    for seg in segments_iter:
        txt = (seg.text or "").strip()
        if not txt:
            continue
        raw_segs.append(
            {
                "start": max(0.0, float(seg.start)),
                "end": max(float(seg.start) + 0.1, float(seg.end)),
                "text": txt,
            }
        )

    duration = float(getattr(info, "duration", 0.0) or 0.0)
    if not raw_segs:
        return (
            [{"start": 0.0, "end": max(1.0, duration), "sub_segments": [{"start": 0.0, "end": max(1.0, duration), "text": ""}]}],
            max(1.0, duration),
        )

    merged: list[dict[str, Any]] = []
    for seg in raw_segs:
        if merged and (seg["start"] - merged[-1]["end"]) < 0.35:
            merged[-1]["end"] = seg["end"]
            merged[-1]["sub_segments"].append(seg)
        else:
            merged.append(
                {
                    "start": max(0.0, seg["start"] - 0.06),
                    "end": seg["end"] + 0.06,
                    "sub_segments": [seg],
                }
            )
    if duration > 0:
        for m in merged:
            m["end"] = min(duration, m["end"])
    return merged, duration


def build_jumpcut_video(source_video: Path, segments: list[dict[str, Any]], out_video: Path) -> list[dict[str, Any]]:
    """使用 FFmpeg trim + atrim + concat 做音画同步 Jump Cut，并重映射时间轴。"""
    ffmpeg = _require_ffmpeg()
    n = len(segments)
    filter_parts: list[str] = []
    concat_inputs: list[str] = []

    for i, seg in enumerate(segments):
        s = seg["start"]
        e = seg["end"]
        filter_parts.append(
            f"[0:v]trim=start={s:.3f}:end={e:.3f},setpts=PTS-STARTPTS,"
            f"fps={FPS},scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1[v{i}];"
        )
        filter_parts.append(
            f"[0:a]atrim=start={s:.3f}:end={e:.3f},asetpts=PTS-STARTPTS[a{i}];"
        )
        concat_inputs.append(f"[v{i}][a{i}]")

    filter_parts.append(f"{''.join(concat_inputs)}concat=n={n}:v=1:a=1[vout][aout]")
    filter_complex = "".join(filter_parts)

    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(source_video),
        "-filter_complex",
        filter_complex,
        "-map",
        "[vout]",
        "-map",
        "[aout]",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        str(out_video),
    ]
    subprocess.run(cmd, check=True)

    remapped: list[dict[str, Any]] = []
    cursor = 0.0
    for seg in segments:
        seg_dur = seg["end"] - seg["start"]
        new_subs = []
        for sub in seg["sub_segments"]:
            rel_s = max(0.0, sub["start"] - seg["start"])
            rel_e = max(rel_s + 0.1, sub["end"] - seg["start"])
            new_subs.append(
                {
                    "start": cursor + rel_s,
                    "end": cursor + rel_e,
                    "text": sub["text"],
                }
            )
        remapped.append(
            {
                "new_start": cursor,
                "new_end": cursor + seg_dur,
                "sub_segments": new_subs,
            }
        )
        cursor += seg_dur
    return remapped


def _collect_broll_configs(draft_dir: Path, public_dir: Path, total_frames: int) -> list[dict[str, Any]]:
    assets_dir = draft_dir / "assets"
    if not assets_dir.is_dir():
        return []

    candidates: list[Path] = []
    for pattern in ("broll-*.jpg", "broll-*.jpeg", "broll-*.png", "broll-*.webp", "visual-*.jpg", "visual-*.png"):
        candidates.extend(sorted(assets_dir.glob(pattern)))
    # 去重保序
    seen: set[Path] = set()
    unique_candidates: list[Path] = []
    for c in candidates:
        if c not in seen:
            seen.add(c)
            unique_candidates.append(c)

    if not unique_candidates:
        return []

    brolls: list[dict[str, Any]] = []
    count = len(unique_candidates)
    default_span = max(FPS * 3, min(FPS * 4, int(total_frames * 0.18)))

    for idx, img_path in enumerate(unique_candidates):
        dest_name = f"broll_{idx + 1}{img_path.suffix}"
        shutil.copy2(img_path, public_dir / dest_name)

        ratio = 0.22 + (0.58 * idx / max(1, count))
        start_frame = int(total_frames * ratio)
        start_frame = max(FPS * 3, min(max(FPS * 3, total_frames - default_span - 10), start_frame))
        brolls.append(
            {
                "imageSrc": f"current/{dest_name}",
                "label": f"核心图解 {idx + 1}",
                "startFrame": int(start_frame),
                "durationFrames": int(default_span),
            }
        )
    return brolls


def prepare_remotion_project(
    draft_dir: Path,
    source_name: str = "raw.mp4",
    model_size: str | None = None,
) -> tuple[Path, Path]:
    """完成语音识别、自动切气口并写入统一导演时间轴 remotion_props.json。"""
    source_video = draft_dir / source_name
    if not source_video.is_file():
        raise FileNotFoundError(
            f"未找到视频文件：{source_video}。请先把拍好的口播视频重命名为 raw.mp4 放入草稿目录。"
        )

    public_dir = config.REMOTION_PUBLIC_DIR / "current"
    public_dir.mkdir(parents=True, exist_ok=True)

    segments, _ = transcribe_and_segment(source_video, model_size=model_size)
    jumpcut_video = public_dir / "jumpcut.mp4"
    remapped = build_jumpcut_video(source_video, segments, jumpcut_video)

    # 持久化一份到草稿目录，供后续任意出口长期引用
    draft_jumpcut = draft_dir / "jumpcut.mp4"
    shutil.copy2(jumpcut_video, draft_jumpcut)

    total_sec = remapped[-1]["new_end"] if remapped else 10.0
    total_frames = max(FPS * 2, int(round(total_sec * FPS)))

    cuts: list[dict[str, Any]] = []
    for idx, seg in enumerate(remapped):
        cuts.append(
            {
                "startFrame": int(round(seg["new_start"] * FPS)),
                "zoom": 1.0 if idx % 2 == 0 else 1.09,
            }
        )

    captions: list[dict[str, Any]] = []
    for seg in remapped:
        for sub in seg["sub_segments"]:
            chunks = _split_caption_chunks(sub["text"], sub["start"], sub["end"])
            for c in chunks:
                sf = int(round(c["start"] * FPS))
                ef = max(sf + 4, int(round(c["end"] * FPS)))
                item: dict[str, Any] = {
                    "text": c["text"],
                    "startFrame": sf,
                    "endFrame": ef,
                }
                hl = _pick_highlight(c["text"])
                if hl:
                    item["highlight"] = hl
                captions.append(item)

    brolls = _collect_broll_configs(draft_dir, public_dir, total_frames)
    title = _parse_hook_title(draft_dir / "script.md")

    props = {
        "title": title,
        "badgeText": "💡 实用干货",
        "videoSrc": "current/jumpcut.mp4",
        "fps": FPS,
        "durationInFrames": total_frames,
        "cuts": cuts,
        "captions": captions,
        "brolls": brolls,
    }

    props_path = draft_dir / "remotion_props.json"
    props_path.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")
    (config.REMOTION_DIR / "src" / "defaultProps.json").write_text(
        json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return props_path, jumpcut_video


def _require_node_and_cli() -> tuple[Path, Path]:
    node_exe = config.resolve_node_exe()
    if not node_exe:
        raise FileNotFoundError(
            "未检测到 Node.js。请前往 https://nodejs.org 安装 LTS 版本，或在 config.json 的 node_exe 中填入路径。"
        )
    cli_js = config.REMOTION_DIR / "node_modules" / "@remotion" / "cli" / "remotion-cli.js"
    if not cli_js.is_file():
        raise FileNotFoundError(
            "动效渲染模板依赖尚未安装。请进入 remotion-studio 目录运行：npm install --registry=https://registry.npmmirror.com"
        )
    return node_exe, cli_js


def render_remotion(draft_dir: Path, props_path: Path) -> Path:
    out_mp4 = draft_dir / "final_remotion.mp4"
    try:
        node_exe, cli_js = _require_node_and_cli()
    except FileNotFoundError:
        # 若未安装 Node.js 或 Remotion，无缝调用内置 1:1 Python 精装导演渲染器，输出同款精装成片与杂志封面
        py_renderer = config.PROJECT_ROOT / "skills" / "media-desk" / "scripts" / "make_video.py"
        if not py_renderer.is_file():
            raise
        subprocess.run(
            [sys.executable, str(py_renderer), "--dir", str(draft_dir), "--action", "render", "--out", out_mp4.name],
            check=True,
        )
        return out_mp4

    # 确保 jumpcut.mp4 已同步至 public/current，避免切换草稿后误渲染上一个项目
    draft_jumpcut = draft_dir / "jumpcut.mp4"
    public_dir = config.REMOTION_PUBLIC_DIR / "current"
    public_dir.mkdir(parents=True, exist_ok=True)
    if draft_jumpcut.is_file():
        shutil.copy2(draft_jumpcut, public_dir / "jumpcut.mp4")

    env = os.environ.copy()
    env["PATH"] = f"{node_exe.parent}{os.pathsep}{env.get('PATH', '')}"

    cmd = [
        str(node_exe),
        str(cli_js),
        "render",
        "src/index.ts",
        "TalkingHead",
        str(out_mp4),
        f"--props={props_path}",
    ]
    subprocess.run(cmd, cwd=str(config.REMOTION_DIR), env=env, check=True)
    return out_mp4


def launch_remotion_studio() -> None:
    node_exe, cli_js = _require_node_and_cli()
    env = os.environ.copy()
    env["PATH"] = f"{node_exe.parent}{os.pathsep}{env.get('PATH', '')}"
    subprocess.Popen(
        [str(node_exe), str(cli_js), "studio", "src/index.ts"],
        cwd=str(config.REMOTION_DIR),
        env=env,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Media Desk AI 导演粗剪与动效成片渲染工具")
    parser.add_argument("--draft", default="", help="草稿目录名（位于 media-desk/drafts/ 下，留空则自动选择最近草稿）")
    parser.add_argument("--source", default="raw.mp4", help="源视频文件名（如 raw.mp4 或 preview.mp4）")
    parser.add_argument("--model", default="", help="语音识别模型大小：tiny / base / small（留空读取配置）")
    parser.add_argument(
        "--action",
        choices=("prepare", "render", "render-only", "studio"),
        default="render",
    )
    args = parser.parse_args()

    if args.action == "studio":
        launch_remotion_studio()
        print("已启动本地时间轴预览工作台 (http://localhost:3000)")
        return

    draft_dir = config.resolve_draft_dir(args.draft or None)

    if args.action == "render-only":
        props_path = draft_dir / "remotion_props.json"
        if not props_path.is_file():
            raise FileNotFoundError(f"未找到导演时间轴文件：{props_path}，请先运行 --action prepare。")
        (config.REMOTION_DIR / "src" / "defaultProps.json").write_text(
            props_path.read_text(encoding="utf-8"), encoding="utf-8"
        )
        out_mp4 = render_remotion(draft_dir, props_path)
        print(f"已按导演编排渲染完成动效成片：{out_mp4}")
        return

    props_path, _ = prepare_remotion_project(
        draft_dir,
        source_name=args.source,
        model_size=args.model or None,
    )
    print(f"已生成导演时间轴文件：{props_path}")

    if args.action == "render":
        out_mp4 = render_remotion(draft_dir, props_path)
        print(f"已渲染完成动效成片：{out_mp4}")


if __name__ == "__main__":
    main()
