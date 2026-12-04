"""Media Desk V2 内置 UI 交互音效合成库（零外链、CC0 原创、Studio 质感）。

解决演示视频“无声干切”痛点：无需用户到处找版权音效，程序化生成 10 个干净清脆、
无爆音削波的 48kHz 16-bit WAV UI 微音效，自动与 Remotion / 剪映时间轴动效对齐。
"""

from __future__ import annotations

import argparse
import json
import sys
import wave
from pathlib import Path
from typing import Any

import numpy as np

if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

SAMPLE_RATE = 48000


def _fade(sig: np.ndarray, attack_ms: float = 4.0, release_ms: float = 18.0) -> np.ndarray:
    n = len(sig)
    out = sig.copy()
    atk = min(n // 2, max(1, int(SAMPLE_RATE * attack_ms / 1000.0)))
    rel = min(n // 2, max(1, int(SAMPLE_RATE * release_ms / 1000.0)))
    out[:atk] *= np.linspace(0.0, 1.0, atk) ** 1.5
    out[-rel:] *= np.linspace(1.0, 0.0, rel) ** 1.8
    return out


def _normalize(sig: np.ndarray, peak: float = 0.82) -> np.ndarray:
    mx = float(np.max(np.abs(sig))) if len(sig) else 0.0
    if mx > 1e-6:
        return (sig / mx) * peak
    return sig


def _one_pole_lowpass(sig: np.ndarray, cutoff_hz: np.ndarray) -> np.ndarray:
    """时变一阶低通滤波器，用于平滑空气感 Whoosh 与质感滤波。"""
    dt = 1.0 / SAMPLE_RATE
    out = np.zeros_like(sig)
    y = 0.0
    for i in range(len(sig)):
        rc = 1.0 / (2.0 * np.pi * max(40.0, float(cutoff_hz[i])))
        alpha = dt / (rc + dt)
        y = y + alpha * (float(sig[i]) - y)
        out[i] = y
    return out


def _synth_whoosh() -> np.ndarray:
    """柔和空气推进声（适用于卡片滑入 / 镜头放大推进）。"""
    dur = 0.34
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    rng = np.random.default_rng(101)
    noise = rng.standard_normal(len(t))
    # 中心隆起滤波扫频 220Hz -> 2400Hz -> 320Hz
    env_shape = np.sin(np.pi * (t / dur)) ** 1.4
    cutoff = 240.0 + 2200.0 * env_shape
    filtered = _one_pole_lowpass(noise, cutoff)
    # 叠加极轻低频空气体量
    sub = 0.22 * np.sin(2 * np.pi * (95.0 + 110.0 * (t / dur)) * t) * env_shape
    sig = filtered * env_shape * 1.4 + sub
    return _normalize(_fade(sig, 12, 45), 0.78)


def _synth_swoosh_out() -> np.ndarray:
    """轻快退场声（高频回落到低频）。"""
    dur = 0.26
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    rng = np.random.default_rng(202)
    noise = rng.standard_normal(len(t))
    env = (1.0 - t / dur) ** 1.3 * np.sin(np.pi * (t / dur)) ** 0.6
    cutoff = 2600.0 * (1.0 - 0.85 * (t / dur)) + 180.0
    filtered = _one_pole_lowpass(noise, cutoff)
    return _normalize(_fade(filtered * env, 8, 38), 0.72)


def _synth_pop() -> np.ndarray:
    """清脆圆润气泡弹出声（适用于弹窗 / 标签 / 弹簧回弹）。"""
    dur = 0.13
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    freq = 280.0 + 520.0 * (1.0 - np.exp(-t * 48.0))
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    env = np.exp(-t * 34.0)
    sig = (np.sin(phase) + 0.22 * np.sin(2.0 * phase)) * env
    return _normalize(_fade(sig, 2, 18), 0.82)


def _synth_click() -> np.ndarray:
    """干脆极简 UI 点击声（适用于按钮 / 选项确认）。"""
    dur = 0.055
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    freq = 1650.0 * np.exp(-t * 40.0) + 420.0
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    env = np.exp(-t * 85.0)
    sig = np.sin(phase) * env
    return _normalize(_fade(sig, 1, 10), 0.76)


def _synth_tick() -> np.ndarray:
    """精密机械刻度声（适用于虚线聚焦框锁定 / 时间轴吸附）。"""
    dur = 0.07
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    env = np.exp(-t * 72.0)
    sig = (0.7 * np.sin(2 * np.pi * 2400 * t) + 0.45 * np.sin(2 * np.pi * 3850 * t)) * env
    return _normalize(_fade(sig, 1, 12), 0.74)


def _synth_marker() -> np.ndarray:
    """荧光笔划过纸面的丝滑沙沙声（适用于 DocHighlightCard 划线强调）。"""
    dur = 0.28
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    rng = np.random.default_rng(303)
    noise = rng.standard_normal(len(t))
    # 带通质感：低通 3400Hz 减去低通 950Hz
    hi = _one_pole_lowpass(noise, np.full_like(t, 3400.0))
    lo = _one_pole_lowpass(noise, np.full_like(t, 950.0))
    band = hi - lo
    env = np.sin(np.pi * (t / dur)) ** 0.8
    # 轻微笔尖摩擦起伏
    mod = 0.85 + 0.15 * np.sin(2 * np.pi * 18.0 * t)
    return _normalize(_fade(band * env * mod, 12, 35), 0.68)


def _synth_switch() -> np.ndarray:
    """双音节轻盈切换声（适用于 SplitCompareCard / 一键换风格）。"""
    dur = 0.19
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    p1 = np.exp(-t * 42.0) * np.sin(2 * np.pi * 520.0 * t)
    t2 = np.maximum(0.0, t - 0.065)
    mask2 = (t >= 0.065).astype(np.float64)
    p2 = mask2 * np.exp(-t2 * 34.0) * np.sin(2 * np.pi * 780.0 * t2)
    return _normalize(_fade(p1 * 0.75 + p2, 2, 24), 0.80)


def _synth_chime() -> np.ndarray:
    """清透双和弦提示音（适用于成品完成 / 重点结论揭晓）。"""
    dur = 0.45
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    e1 = np.exp(-t * 8.5)
    t2 = np.maximum(0.0, t - 0.07)
    m2 = (t >= 0.07).astype(np.float64)
    e2 = m2 * np.exp(-t2 * 7.5)
    sig = 0.65 * np.sin(2 * np.pi * 587.33 * t) * e1 + 0.75 * np.sin(2 * np.pi * 880.0 * t2) * e2
    return _normalize(_fade(sig, 4, 60), 0.74)


def _synth_thud() -> np.ndarray:
    """柔和低频落定声（适用于数据大字落位 / 章节重音）。"""
    dur = 0.22
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    freq = 155.0 * np.exp(-t * 20.0) + 52.0
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    env = np.exp(-t * 16.0)
    return _normalize(_fade(np.sin(phase) * env, 2, 30), 0.84)


def _synth_reveal() -> np.ndarray:
    """轻柔上扬揭晓声（适用于 Hook 标题卡 / 对比揭晓）。"""
    dur = 0.36
    t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
    freq = 330.0 + 330.0 * (t / dur) ** 1.2
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    env = np.sin(np.pi * (t / dur)) ** 1.1
    sig = (0.75 * np.sin(phase) + 0.25 * np.sin(2 * phase)) * env
    return _normalize(_fade(sig, 10, 45), 0.72)


SFX_CATALOG: dict[str, tuple[str, Any]] = {
    "whoosh": ("柔和空气推进声（悬浮卡片入场 / 镜头缩放）", _synth_whoosh),
    "swoosh_out": ("轻快空气退场声（卡片退出）", _synth_swoosh_out),
    "pop": ("清脆气泡弹出声（标签 / 弹窗回弹）", _synth_pop),
    "click": ("极简 UI 点击声（按钮点击）", _synth_click),
    "tick": ("精密机械刻度声（虚线聚焦框锁定）", _synth_tick),
    "marker": ("荧光笔划线沙沙声（文档高亮划线）", _synth_marker),
    "switch": ("轻盈双音切换声（一键换风格 / 前后对比）", _synth_switch),
    "chime": ("清透和弦提示音（重点揭晓 / 交付完成）", _synth_chime),
    "thud": ("柔和低频落定声（重音大字落位）", _synth_thud),
    "reveal": ("柔和上扬揭晓声（开场 Hook 卡片）", _synth_reveal),
}


def _write_wav(path: Path, samples: np.ndarray) -> float:
    pcm = np.clip(samples, -1.0, 1.0)
    int16 = (pcm * 32767.0).astype(np.int16)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(int16.tobytes())
    return round(len(samples) / SAMPLE_RATE, 4)


def ensure_sfx_pack(target_dir: Path, force: bool = False) -> dict[str, dict[str, Any]]:
    """确保目标目录中存在全套内置 UI 音效 WAV，返回清单字典。"""
    target_dir.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, dict[str, Any]] = {}
    for name, (desc, synth_fn) in SFX_CATALOG.items():
        wav_path = target_dir / f"{name}.wav"
        if force or not wav_path.is_file():
            samples = synth_fn()
            dur = _write_wav(wav_path, samples)
        else:
            try:
                with wave.open(str(wav_path), "rb") as wf:
                    dur = round(wf.getnframes() / max(1, wf.getframerate()), 4)
            except Exception:
                samples = synth_fn()
                dur = _write_wav(wav_path, samples)
        manifest[name] = {
            "name": name,
            "description": desc,
            "path": str(wav_path.resolve()),
            "duration": dur,
        }
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 Media Desk V2 内置 UI 交互音效库")
    parser.add_argument("--out", default="", help="输出目录（默认 media-desk/sfx）")
    parser.add_argument("--force", action="store_true", help="强制重新合成覆盖")
    args = parser.parse_args()

    from engine import config

    out_dir = Path(args.out) if args.out else (config.MEDIA_DIR / "sfx")
    manifest = ensure_sfx_pack(out_dir, force=args.force)
    print(json.dumps({"ok": True, "dir": str(out_dir.resolve()), "count": len(manifest), "items": manifest}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
