"""Media Desk 基础 FFmpeg 样片与轻量粗剪工具（可选辅助模块）。

支持两种模式：
1. preview（免拍摄快速样片）：提取 script.md 口播词 + 系统语音合成 + 配图拼接 + 烧录字幕 -> preview.mp4
2. raw（轻量原片粗剪）：对 raw.mp4 做静音压缩 + 竖屏裁剪 + 字幕烧录 -> final.mp4
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import wave
from pathlib import Path

if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import config


def extract_spoken_lines(script_text: str) -> list[str]:
    if "## 二、口播脚本" in script_text:
        body = script_text.split("## 二、口播脚本", 1)[1]
    else:
        body = script_text
    if "## 三、" in body:
        body = body.split("## 三、", 1)[0]

    lines: list[str] = []
    for raw in body.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("---"):
            continue
        line = re.sub(r"`\[.*?\]`", "", line)
        line = line.replace("**", "").strip()
        if not line:
            continue
        parts = re.split(r"(?<=[。！？!?])", line)
        for p in parts:
            cleaned = p.strip()
            if cleaned:
                lines.append(cleaned)
    return lines


def _format_srt_time(seconds: float) -> str:
    ms = int(round((seconds - int(seconds)) * 1000))
    total_sec = int(seconds)
    hrs = total_sec // 3600
    mins = (total_sec % 3600) // 60
    secs = total_sec % 60
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def _require_ffmpeg() -> str:
    exe = config.resolve_ffmpeg_exe()
    if not exe:
        raise FileNotFoundError("未检测到 FFmpeg，请先安装 FFmpeg 后重试。")
    return str(exe)


def _synthesize_wav_system(lines: list[str], out_dir: Path) -> list[tuple[Path, float]]:
    """使用系统自带语音合成生成临时样音（Windows 使用 System.Speech，macOS 使用 say + ffmpeg）。"""
    seg_dir = out_dir / "_tts_segments"
    seg_dir.mkdir(parents=True, exist_ok=True)

    if config.IS_WINDOWS:
        txt_list_file = seg_dir / "lines.txt"
        txt_list_file.write_text("\n".join(lines), encoding="utf-8")
        ps_script = f"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.Rate = 1
$lines = Get-Content -Path "{txt_list_file}" -Encoding UTF8
for ($i = 0; $i -lt $lines.Count; $i++) {{
    $out = Join-Path "{seg_dir}" ("seg_" + $i.ToString("000") + ".wav")
    $synth.SetOutputToWaveFile($out)
    $synth.Speak($lines[$i])
}}
$synth.Dispose()
"""
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], check=True)
    elif config.IS_MACOS:
        ffmpeg = _require_ffmpeg()
        for i, line in enumerate(lines):
            aiff_path = seg_dir / f"seg_{i:03d}.aiff"
            wav_path = seg_dir / f"seg_{i:03d}.wav"
            subprocess.run(["say", "-o", str(aiff_path), line], check=True)
            subprocess.run(
                [ffmpeg, "-y", "-i", str(aiff_path), "-ar", "22050", "-ac", "1", str(wav_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            aiff_path.unlink(missing_ok=True)
    else:
        raise RuntimeError("当前操作系统不支持免拍摄系统语音样片合成，请直接放入真人录制的 raw.mp4 使用 AI 导演粗剪。")

    results: list[tuple[Path, float]] = []
    for i in range(len(lines)):
        wav_path = seg_dir / f"seg_{i:03d}.wav"
        with wave.open(str(wav_path), "rb") as wf:
            duration = wf.getnframes() / float(wf.getframerate())
        results.append((wav_path, duration))
    return results


def _concat_wavs(wav_paths: list[Path], output_wav: Path) -> None:
    if not wav_paths:
        return
    with wave.open(str(wav_paths[0]), "rb") as first:
        params = first.getparams()
        frames = [first.readframes(first.getnframes())]
    for p in wav_paths[1:]:
        with wave.open(str(p), "rb") as wf:
            frames.append(wf.readframes(wf.getnframes()))
    with wave.open(str(output_wav), "wb") as out:
        out.setparams(params)
        for chunk in frames:
            out.writeframes(chunk)


def write_srt(lines: list[str], durations: list[float], srt_path: Path) -> float:
    entries: list[str] = []
    cursor = 0.0
    for idx, (text, dur) in enumerate(zip(lines, durations), start=1):
        start = _format_srt_time(cursor)
        end = _format_srt_time(cursor + dur)
        entries.append(f"{idx}\n{start} --> {end}\n{text}\n")
        cursor += dur
    srt_path.write_text("\n".join(entries), encoding="utf-8")
    return cursor


def build_preview_video(draft_dir: Path) -> Path:
    ffmpeg = _require_ffmpeg()
    script_path = draft_dir / "script.md"
    if not script_path.is_file():
        raise FileNotFoundError(f"找不到脚本文件：{script_path}")

    lines = extract_spoken_lines(script_path.read_text(encoding="utf-8"))
    if not lines:
        raise ValueError("未能从 script.md 提取到口播句子")

    segments = _synthesize_wav_system(lines, draft_dir)
    wav_paths = [p for p, _ in segments]
    durations = [d for _, d in segments]

    voice_wav = draft_dir / "voiceover.wav"
    _concat_wavs(wav_paths, voice_wav)

    srt_path = draft_dir / "subtitles.srt"
    total_duration = write_srt(lines, durations, srt_path)

    assets_dir = draft_dir / "assets"
    imgs = sorted(
        [p for p in assets_dir.iterdir() if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}]
    ) if assets_dir.is_dir() else []
    if not imgs:
        raise FileNotFoundError("assets 目录下没有可用的配图")

    seg_dur = max(total_duration / len(imgs), 2.0)
    concat_txt = draft_dir / "_slides.txt"
    slide_lines: list[str] = []
    for img in imgs:
        rel_img = img.relative_to(draft_dir).as_posix()
        slide_lines.append(f"file '{rel_img}'")
        slide_lines.append(f"duration {seg_dur:.2f}")
    slide_lines.append(f"file '{imgs[-1].relative_to(draft_dir).as_posix()}'")
    concat_txt.write_text("\n".join(slide_lines), encoding="utf-8")

    output_mp4 = draft_dir / "preview.mp4"
    vf_filter = (
        "scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920,"
        "subtitles=subtitles.srt:force_style='FontName=Microsoft YaHei,FontSize=14,"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=3,Outline=2,Shadow=0,MarginV=45'"
    )

    cmd = [
        ffmpeg,
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        "_slides.txt",
        "-i",
        "voiceover.wav",
        "-vf",
        vf_filter,
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-pix_fmt",
        "yuv420p",
        "-r",
        "24",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-t",
        f"{total_duration:.2f}",
        "-shortest",
        "preview.mp4",
    ]
    subprocess.run(cmd, cwd=str(draft_dir), check=True)
    return output_mp4


def auto_edit_raw_video(draft_dir: Path, raw_filename: str = "raw.mp4") -> Path:
    ffmpeg = _require_ffmpeg()
    raw_path = draft_dir / raw_filename
    if not raw_path.is_file():
        raise FileNotFoundError(
            f"未找到拍摄原片：{raw_path}。请先把手机拍好的视频重命名为 raw.mp4 放入该草稿文件夹。"
        )

    srt_path = draft_dir / "subtitles.srt"
    if not srt_path.is_file():
        script_path = draft_dir / "script.md"
        if script_path.is_file():
            lines = extract_spoken_lines(script_path.read_text(encoding="utf-8"))
            est_durations = [max(len(line) * 0.23, 1.8) for line in lines]
            write_srt(lines, est_durations, srt_path)

    output_mp4 = draft_dir / "final.mp4"
    sub_clause = (
        ",subtitles=subtitles.srt:force_style='FontName=Microsoft YaHei,FontSize=14,"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=3,Outline=2,MarginV=45'"
        if srt_path.is_file()
        else ""
    )
    vf = f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920{sub_clause}"
    af = "silenceremove=stop_periods=-1:stop_duration=0.65:stop_threshold=-38dB"
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        raw_filename,
        "-vf",
        vf,
        "-af",
        af,
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "final.mp4",
    ]
    subprocess.run(cmd, cwd=str(draft_dir), check=True)
    return output_mp4


def main() -> None:
    parser = argparse.ArgumentParser(description="Media Desk 轻量 FFmpeg 样片与粗剪工具")
    parser.add_argument("--draft", default="", help="草稿目录名（留空则自动选择最近草稿）")
    parser.add_argument("--mode", choices=("preview", "raw"), default="preview")
    args = parser.parse_args()
    draft_dir = config.resolve_draft_dir(args.draft or None)

    if args.mode == "preview":
        out = build_preview_video(draft_dir)
        print(f"已生成免拍摄样片：{out}")
    else:
        out = auto_edit_raw_video(draft_dir)
        print(f"已粗剪完成原片：{out}")


if __name__ == "__main__":
    main()
