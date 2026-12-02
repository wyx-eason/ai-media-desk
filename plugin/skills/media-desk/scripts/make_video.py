"""Media Desk 跨平台零门槛视频成片脚本（内置于 Skill，兼容 Windows / macOS / Linux 沙盒）。

解决“在豆包/扣子/Claude/Codex 等任意 Agent 里跑完脚本和生图后，没有本地 Remotion/Whisper 也能立刻生成可播放 MP4”的问题：

支持两种模式：
1. `--mode demo`（免拍摄一键出竖屏演示成片）：
   - 读取 script.md 提取纯口播词 + 读取 assets/ 下的封面与配图
   - 自动配音优先级：外部传入 `--audio`（如 Agent 内置 TTS 生成的语音）
     -> Python `edge-tts` 真人感中文语音（若已安装且联网）
     -> Windows `System.Speech` / macOS `say`
     -> 纯净静音时长轨（确保任何 Linux 沙盒都 100% 不报错产出可播放 MP4）
   - 自动生成 subtitles.srt + 1080×1920 竖屏慢推拉运镜（Ken Burns）+ 自动探测中文字体烧录字幕
   - 输出 `demo_video.mp4`

2. `--mode raw`（无 Whisper 也能用的轻量真人原片自动切气口成片）：
   - 读取 `raw.mp4`，使用 FFmpeg `silencedetect` 检测长静音并做音画同步 Jump Cut
   - 自动叠加 assets/ 下的 B-roll 配图与字幕，输出 `final_video.mp4`
"""

from __future__ import annotations

import argparse
import asyncio
import math
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from typing import Optional

IS_WINDOWS = sys.platform.startswith("win")
IS_MACOS = sys.platform == "darwin"


def find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    raise FileNotFoundError("未检测到 ffmpeg。请确认当前环境已安装 ffmpeg（或 pip install imageio-ffmpeg）。")


def find_ffprobe() -> Optional[str]:
    return shutil.which("ffprobe")


def probe_duration(media_path: Path, ffmpeg: str) -> float:
    ffprobe = find_ffprobe()
    if ffprobe:
        try:
            res = subprocess.run(
                [
                    ffprobe,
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
            val = float(res.stdout.strip())
            if val > 0:
                return val
        except Exception:
            pass
    # Fallback: parse ffmpeg -i stderr
    res = subprocess.run([ffmpeg, "-i", str(media_path)], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr or "")
    if m:
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    return 0.0


def extract_spoken_lines(script_text: str) -> list[str]:
    """从任意结构的 script.md 智能提取适合字幕与配音的纯口播短句。"""
    body = script_text
    for marker in ("## 二、口播脚本", "## 口播脚本", "## 核心脚本", "### 口播脚本"):
        if marker in body:
            body = body.split(marker, 1)[1]
            break
    for end_marker in ("## 三、", "## 发布配套", "## 分镜", "## 结尾配套", "## 配套信息"):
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
        # 去掉 Markdown 修饰和 [停顿]/[切换画面] 等导演提示
        line = re.sub(r"`?\[[^\]]*\]`?", "", line)
        line = re.sub(r"（[^）]{1,16}）", "", line)
        line = re.sub(r"^>\s*", "", line)
        line = re.sub(r"^\d+\.\s*", "", line)
        line = line.replace("**", "").replace("*", "").replace("`", "").strip()
        if not line or len(line) < 2:
            continue
        parts = re.split(r"(?<=[。！？!?])", line)
        for p in parts:
            cleaned = p.strip(" -—：:")
            if len(cleaned) >= 2:
                # 过长句子按逗号二次切分，保证单屏字幕不超过约 18 字
                if len(cleaned) > 20 and "，" in cleaned:
                    for sub in cleaned.split("，"):
                        sub = sub.strip()
                        if len(sub) >= 2:
                            lines.append(sub)
                else:
                    lines.append(cleaned)
    return lines[:40]


def format_srt_time(seconds: float) -> str:
    ms = int(round((seconds - int(seconds)) * 1000))
    total_sec = int(seconds)
    if ms >= 1000:
        total_sec += 1
        ms -= 1000
    hrs = total_sec // 3600
    mins = (total_sec % 3600) // 60
    secs = total_sec % 60
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def write_srt(lines: list[str], durations: list[float], srt_path: Path) -> float:
    entries: list[str] = []
    cursor = 0.0
    for idx, (text, dur) in enumerate(zip(lines, durations), start=1):
        start = format_srt_time(cursor)
        end = format_srt_time(cursor + dur)
        entries.append(f"{idx}\n{start} --> {end}\n{text}\n")
        cursor += dur
    srt_path.write_text("\n".join(entries), encoding="utf-8")
    return cursor


def _try_edge_tts(lines: list[str], seg_dir: Path, ffmpeg: str, voice: str = "zh-CN-YunxiNeural") -> Optional[list[tuple[Path, float]]]:
    try:
        import edge_tts  # type: ignore
    except ImportError:
        return None

    async def _gen_all() -> None:
        for i, line in enumerate(lines):
            mp3_path = seg_dir / f"seg_{i:03d}.mp3"
            comm = edge_tts.Communicate(line, voice=voice, rate="+8%")
            await comm.save(str(mp3_path))

    try:
        asyncio.run(_gen_all())
        results: list[tuple[Path, float]] = []
        for i in range(len(lines)):
            mp3_path = seg_dir / f"seg_{i:03d}.mp3"
            wav_path = seg_dir / f"seg_{i:03d}.wav"
            subprocess.run(
                [ffmpeg, "-y", "-i", str(mp3_path), "-ar", "24000", "-ac", "1", str(wav_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            dur = probe_duration(wav_path, ffmpeg) or max(1.4, len(lines[i]) * 0.22)
            results.append((wav_path, dur))
        return results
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
            results: list[tuple[Path, float]] = []
            for i in range(len(lines)):
                wav_path = seg_dir / f"seg_{i:03d}.wav"
                with wave.open(str(wav_path), "rb") as wf:
                    dur = wf.getnframes() / float(wf.getframerate())
                results.append((wav_path, dur))
            return results

        if IS_MACOS and shutil.which("say"):
            results = []
            for i, line in enumerate(lines):
                aiff = seg_dir / f"seg_{i:03d}.aiff"
                wav = seg_dir / f"seg_{i:03d}.wav"
                subprocess.run(["say", "-o", str(aiff), line], check=True)
                subprocess.run(
                    [ffmpeg, "-y", "-i", str(aiff), "-ar", "24000", "-ac", "1", str(wav)],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                dur = probe_duration(wav, ffmpeg) or max(1.4, len(line) * 0.22)
                results.append((wav, dur))
            return results
    except Exception:
        return None
    return None


def _concat_wavs(wav_paths: list[Path], out_wav: Path, ffmpeg: str) -> None:
    list_txt = out_wav.parent / "_wav_list.txt"
    list_txt.write_text(
        "\n".join(f"file '{p.resolve().as_posix()}'" for p in wav_paths),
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
            str(list_txt),
            "-ar",
            "24000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _generate_silent_audio(duration_s: float, out_wav: Path, ffmpeg: str) -> None:
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=24000:cl=mono",
            "-t",
            f"{duration_s:.2f}",
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _pick_cjk_font_name() -> str:
    """尽量挑选当前系统已安装的中文字体名，避免 Linux 沙盒字幕出现方块乱码。"""
    if IS_WINDOWS:
        return "Microsoft YaHei"
    if IS_MACOS:
        return "PingFang SC"
    if shutil.which("fc-list"):
        try:
            res = subprocess.run(["fc-list", ":lang=zh", "family"], capture_output=True, text=True, timeout=4)
            families = [line.split(",")[0].strip() for line in (res.stdout or "").splitlines() if line.strip()]
            for pref in ("Noto Sans CJK SC", "Source Han Sans SC", "WenQuanYi Micro Hei", "Droid Sans Fallback"):
                for fam in families:
                    if pref.lower() in fam.lower():
                        return fam
            if families:
                return families[0]
        except Exception:
            pass
    return "Sans"


def _collect_images(work_dir: Path, extra_images: list[str]) -> list[Path]:
    imgs: list[Path] = []
    for p_str in extra_images:
        p = Path(p_str)
        if p.is_file():
            imgs.append(p)
    if imgs:
        return imgs

    search_dirs = [work_dir / "assets", work_dir]
    exts = {".jpg", ".jpeg", ".png", ".webp"}
    found: list[Path] = []
    for d in search_dirs:
        if not d.is_dir():
            continue
        for f in sorted(d.iterdir()):
            if f.is_file() and f.suffix.lower() in exts and "storyboard-sketch" not in f.name.lower():
                found.append(f)
        if found:
            break
    # 如果只有分镜线稿图，也纳入兜底
    if not found:
        for d in search_dirs:
            if d.is_dir():
                found.extend(sorted(f for f in d.iterdir() if f.is_file() and f.suffix.lower() in exts))
    return found


def build_demo_video(
    work_dir: Path,
    script_path: Optional[Path] = None,
    audio_path: Optional[Path] = None,
    extra_images: Optional[list[str]] = None,
    voice: str = "zh-CN-YunxiNeural",
    out_name: str = "demo_video.mp4",
) -> Path:
    """零原片一键合成 1080×1920 动态运镜 + 配音 + 字幕成片。"""
    ffmpeg = find_ffmpeg()
    work_dir = work_dir.resolve()
    work_dir.mkdir(parents=True, exist_ok=True)

    resolved_script = script_path or (work_dir / "script.md")
    if resolved_script.is_file():
        lines = extract_spoken_lines(resolved_script.read_text(encoding="utf-8"))
    else:
        lines = ["欢迎体验 Media Desk 自媒体工作台", "一句话记灵感，自动生成口播脚本与配图", "支持一键合成竖屏短视频成片"]
    if not lines:
        lines = ["欢迎体验 Media Desk 自媒体工作台"]

    seg_dir = work_dir / "_video_tmp"
    seg_dir.mkdir(parents=True, exist_ok=True)
    voice_wav = work_dir / "voiceover.wav"
    tts_mode = "external_audio"

    if audio_path and audio_path.is_file():
        subprocess.run(
            [ffmpeg, "-y", "-i", str(audio_path), "-ar", "24000", "-ac", "1", str(voice_wav)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        total_dur = probe_duration(voice_wav, ffmpeg) or sum(max(1.5, len(l) * 0.22) for l in lines)
        total_chars = max(1, sum(len(l) for l in lines))
        durations = [total_dur * (len(l) / total_chars) for l in lines]
    else:
        segs = _try_edge_tts(lines, seg_dir, ffmpeg, voice=voice)
        if segs:
            tts_mode = "edge-tts"
        else:
            segs = _try_system_tts(lines, seg_dir, ffmpeg)
            if segs:
                tts_mode = "system-tts"

        if segs:
            _concat_wavs([p for p, _ in segs], voice_wav, ffmpeg)
            durations = [d for _, d in segs]
            total_dur = sum(durations)
        else:
            tts_mode = "silent-timed"
            durations = [max(1.6, len(l) * 0.22) for l in lines]
            total_dur = sum(durations)
            _generate_silent_audio(total_dur, voice_wav, ffmpeg)

    srt_path = work_dir / "subtitles.srt"
    write_srt(lines, durations, srt_path)

    imgs = _collect_images(work_dir, extra_images or [])
    fps = 30
    clip_paths: list[Path] = []

    if imgs:
        # 每张图配缓慢 Ken Burns 放大运镜，打破静态幻灯片感
        per_dur = max(2.5, total_dur / len(imgs))
        for idx, img in enumerate(imgs):
            clip_mp4 = seg_dir / f"clip_{idx:02d}.mp4"
            frames = max(fps * 2, int(math.ceil(per_dur * fps)))
            # 注意：zoompan 的 d=frames 会自动将单张图扩展为 frames 帧，切勿加 -loop 1（否则会导致重复放大且极慢）
            zoom_expr = (
                f"1.0+0.08*(on/{frames})" if idx % 2 == 0 else f"1.08-0.08*(on/{frames})"
            )
            vf = (
                "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
                f"zoompan=z='{zoom_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps={fps},"
                "format=yuv420p"
            )
            subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-i",
                    str(img),
                    "-vf",
                    vf,
                    "-frames:v",
                    str(frames),
                    "-c:v",
                    "libx264",
                    "-preset",
                    "ultrafast",
                    "-crf",
                    "22",
                    "-an",
                    str(clip_mp4),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            clip_paths.append(clip_mp4)
    else:
        # 无图片时生成柔和暖灰质感底图，保证永远能出片
        clip_mp4 = seg_dir / "clip_bg.mp4"
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color=c=#1c1917:s=1080x1920:r={fps}:d={total_dur:.2f}",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                str(clip_mp4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        clip_paths.append(clip_mp4)

    concat_list = seg_dir / "clips.txt"
    concat_list.write_text(
        "\n".join(f"file '{c.resolve().as_posix()}'" for c in clip_paths),
        encoding="utf-8",
    )

    out_mp4 = work_dir / out_name
    font_name = _pick_cjk_font_name()
    sub_style = (
        f"FontName={font_name},FontSize=15,Bold=1,"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BackColour=&H80000000,"
        "BorderStyle=3,Outline=2,Shadow=0,Alignment=2,MarginV=52"
    )

    # 先尝试带字幕烧录渲染；若某些极简 FFmpeg 没编译 libass，则优雅降级为无烧录字幕（保留 subtitles.srt）
    cmd_with_sub = [
        ffmpeg,
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_list.relative_to(work_dir).as_posix()),
        "-i",
        voice_wav.name,
        "-vf",
        f"subtitles=subtitles.srt:force_style='{sub_style}'",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-t",
        f"{total_dur:.2f}",
        "-shortest",
        out_name,
    ]
    res = subprocess.run(cmd_with_sub, cwd=str(work_dir), capture_output=True, text=True)
    if res.returncode != 0:
        cmd_no_sub = [
            ffmpeg,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list.relative_to(work_dir).as_posix()),
            "-i",
            voice_wav.name,
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-t",
            f"{total_dur:.2f}",
            "-shortest",
            out_name,
        ]
        subprocess.run(cmd_no_sub, cwd=str(work_dir), check=True)

    shutil.rmtree(seg_dir, ignore_errors=True)
    print(f"[OK] 已生成竖屏演示成片：{out_mp4}（时长约 {total_dur:.1f}s，配音模式：{tts_mode}，配图：{len(imgs)} 张）")
    return out_mp4


def build_raw_jumpcut_video(work_dir: Path, raw_name: str = "raw.mp4", out_name: str = "final_video.mp4") -> Path:
    """无 Whisper 环境也能用的 FFmpeg 音画同步切气口粗剪（通过 silencedetect 自动保留有声段）。"""
    ffmpeg = find_ffmpeg()
    work_dir = work_dir.resolve()
    raw_path = work_dir / raw_name
    if not raw_path.is_file():
        raise FileNotFoundError(f"未找到原片：{raw_path}")

    total_dur = probe_duration(raw_path, ffmpeg)
    if total_dur <= 0:
        raise RuntimeError(f"无法读取视频时长：{raw_path}")

    # 1. 用 silencedetect 找长静音段（>= 0.45s, -35dB）
    detect = subprocess.run(
        [
            ffmpeg,
            "-i",
            str(raw_path),
            "-af",
            "silencedetect=noise=-35dB:d=0.45",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
    )
    silences: list[tuple[float, float]] = []
    cur_start: Optional[float] = None
    for line in (detect.stderr or "").splitlines():
        m_s = re.search(r"silence_start:\s*([\d.]+)", line)
        if m_s:
            cur_start = float(m_s.group(1))
        m_e = re.search(r"silence_end:\s*([\d.]+)", line)
        if m_e and cur_start is not None:
            silences.append((cur_start, float(m_e.group(1))))
            cur_start = None
    if cur_start is not None:
        silences.append((cur_start, total_dur))

    # 反推出有声片段
    keep: list[tuple[float, float]] = []
    cursor = 0.0
    pad = 0.08
    for s_start, s_end in silences:
        seg_e = min(total_dur, s_start + pad)
        if seg_e - cursor >= 0.25:
            keep.append((max(0.0, cursor - pad), seg_e))
        cursor = max(cursor, s_end)
    if total_dur - cursor >= 0.25:
        keep.append((max(0.0, cursor - pad), total_dur))
    if not keep:
        keep = [(0.0, total_dur)]

    # 2. 用 trim + atrim + concat 保证音画 100% 同步
    filter_parts: list[str] = []
    concat_inputs: list[str] = []
    for idx, (st, ed) in enumerate(keep):
        zoom = 1.0 if idx % 2 == 0 else 1.06
        zoom_filter = (
            f"scale=iw*{zoom:.2f}:ih*{zoom:.2f},crop=1080:1920," if zoom > 1.0 else ""
        )
        filter_parts.append(
            f"[0:v]trim=start={st:.3f}:end={ed:.3f},setpts=PTS-STARTPTS,"
            f"fps=30,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,{zoom_filter}setsar=1[v{idx}];"
        )
        filter_parts.append(f"[0:a]atrim=start={st:.3f}:end={ed:.3f},asetpts=PTS-STARTPTS[a{idx}];")
        concat_inputs.append(f"[v{idx}][a{idx}]")
    filter_parts.append(f"{''.join(concat_inputs)}concat=n={len(keep)}:v=1:a=1[vout][aout]")

    out_mp4 = work_dir / out_name
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(raw_path),
            "-filter_complex",
            "".join(filter_parts),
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
            str(out_mp4),
        ],
        check=True,
    )
    print(f"[OK] 已完成音画同步切气口成片：{out_mp4}（保留 {len(keep)} 个有效口播段）")
    return out_mp4


def main() -> None:
    parser = argparse.ArgumentParser(description="Media Desk 跨平台零门槛视频成片脚本")
    parser.add_argument("--dir", default=".", help="草稿或输出目录（默认当前目录）")
    parser.add_argument("--mode", choices=("demo", "raw"), default="demo", help="demo: 免拍摄样片; raw: 原片自动切气口")
    parser.add_argument("--script", default="", help="可选：自定义 script.md 路径")
    parser.add_argument("--audio", default="", help="可选：外部配音音频路径（如 Agent 内置 TTS 生成的 mp3/wav）")
    parser.add_argument("--images", nargs="*", default=[], help="可选：手动指定配图路径列表")
    parser.add_argument("--raw", default="raw.mp4", help="raw 模式下的源视频文件名")
    parser.add_argument("--voice", default="zh-CN-YunxiNeural", help="edge-tts 中文音色名称")
    parser.add_argument("--out", default="", help="输出 MP4 文件名")
    args = parser.parse_args()

    work_dir = Path(args.dir)
    if args.mode == "demo":
        build_demo_video(
            work_dir=work_dir,
            script_path=Path(args.script) if args.script else None,
            audio_path=Path(args.audio) if args.audio else None,
            extra_images=args.images,
            voice=args.voice,
            out_name=args.out or "demo_video.mp4",
        )
    else:
        build_raw_jumpcut_video(
            work_dir=work_dir,
            raw_name=args.raw,
            out_name=args.out or "final_video.mp4",
        )


if __name__ == "__main__":
    main()
