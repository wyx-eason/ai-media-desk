"""Media Desk V2 非破坏性多轨时间轴内核 (director_timeline.json)。

职责：
1. 定义、初始化、校验与持久化 V2 唯一事实源 `director_timeline.json`；
2. 维护五轨结构：a_roll / b_roll / overlay / captions / audio；
3. 自动重算非破坏性 A-roll 的连续时间轴偏移（源素材永不被破坏）；
4. 支持一键切换视觉动效预设（如 studio-light <-> minimal-dark），并同步 style_contract.md 与默认 UI 音效；
5. 提供与旧版 `remotion_props.json` 的向后兼容桥接（无缝支持旧版 TalkingHead / make_video.py）。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Optional

if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import config

SCHEMA_VERSION = "2.0"
DEFAULT_FPS = 30
DEFAULT_WIDTH = 1080
DEFAULT_HEIGHT = 1920


def timeline_path(draft_dir: Path) -> Path:
    return draft_dir / "director_timeline.json"


def create_empty_timeline(
    slug: str,
    title: str = "实用干货分享",
    badge_text: str = "实测秀",
    visual_style: Optional[str] = None,
    pacing_mode: Optional[str] = None,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    fps: int = DEFAULT_FPS,
) -> dict[str, Any]:
    cfg = config.load_config()
    resolved_style = (visual_style or str(cfg.get("default_visual_style", "studio-light"))).strip() or "studio-light"
    resolved_pacing = (pacing_mode or str(cfg.get("default_pacing_mode", "natural"))).strip() or "natural"
    return {
        "schema_version": SCHEMA_VERSION,
        "slug": slug,
        "title": title,
        "badge_text": badge_text,
        "visual_style": resolved_style,
        "pacing_mode": resolved_pacing,
        "canvas": {
            "width": int(width),
            "height": int(height),
            "fps": int(fps),
        },
        "duration_sec": 0.0,
        "tracks": {
            "a_roll": [],
            "b_roll": [],
            "overlay": [],
            "captions": [],
            "audio": [],
        },
    }


def recompute_timeline_metrics(tl: dict[str, Any]) -> dict[str, Any]:
    """根据 a_roll 源切片范围重新计算连续时间轴位置与总时长。"""
    tracks = tl.setdefault("tracks", {})
    for key in ("a_roll", "b_roll", "overlay", "captions", "audio"):
        tracks.setdefault(key, [])

    cursor = 0.0
    for idx, clip in enumerate(tracks["a_roll"]):
        clip.setdefault("id", f"aroll-{idx + 1}")
        src_in = max(0.0, float(clip.get("source_in", 0.0)))
        src_out = max(src_in + 0.08, float(clip.get("source_out", src_in + 1.0)))
        dur = round(src_out - src_in, 4)
        clip["source_in"] = round(src_in, 4)
        clip["source_out"] = round(src_out, 4)
        clip["timeline_start"] = round(cursor, 4)
        clip["timeline_end"] = round(cursor + dur, 4)
        clip.setdefault("zoom", 1.0 if idx % 2 == 0 else 1.08)
        clip.setdefault("volume", 1.0)
        cursor += dur

    max_end = cursor
    for b in tracks["b_roll"]:
        end = float(b.get("timeline_start", 0.0)) + float(b.get("duration", 0.0))
        if end > max_end:
            max_end = end
    for ov in tracks["overlay"]:
        end = float(ov.get("timeline_start", 0.0)) + float(ov.get("duration", 0.0))
        if end > max_end:
            max_end = end
    for cap in tracks["captions"]:
        end = float(cap.get("end", 0.0))
        if end > max_end:
            max_end = end

    tl["duration_sec"] = round(max_end, 4)
    return tl


def validate_timeline(tl: dict[str, Any]) -> list[str]:
    """校验时间轴数据结构，返回问题列表（空列表代表通过）。"""
    errors: list[str] = []
    if not isinstance(tl, dict):
        return ["时间轴根节点必须是 JSON 对象"]
    if "tracks" not in tl or not isinstance(tl["tracks"], dict):
        errors.append("缺少 tracks 字段")
        return errors

    tracks = tl["tracks"]
    for req in ("a_roll", "b_roll", "overlay", "captions", "audio"):
        if req not in tracks or not isinstance(tracks[req], list):
            errors.append(f"tracks.{req} 必须是数组")

    for i, clip in enumerate(tracks.get("a_roll", [])):
        if not clip.get("source"):
            errors.append(f"a_roll[{i}] 缺少 source 路径")
        if float(clip.get("source_out", 0)) <= float(clip.get("source_in", 0)):
            errors.append(f"a_roll[{i}] 的 source_out 必须大于 source_in")

    for i, ov in enumerate(tracks.get("overlay", [])):
        if not ov.get("component"):
            errors.append(f"overlay[{i}] 缺少 component 名称")
        if float(ov.get("duration", 0)) <= 0:
            errors.append(f"overlay[{i}] 的 duration 必须大于 0")

    return errors


def write_style_contract(draft_dir: Path, style_id: str) -> Path:
    """将当前视觉风格预设与动效物理合同固化写入草稿目录的 style_contract.md。"""
    style = config.load_visual_style(style_id)
    palette = style.get("palette", {})
    motion = style.get("motion", {})
    spring_cfg = motion.get("spring", {})
    neg_rules = style.get("negativeContract", [])

    lines = [
        f"# 本期视觉风格与动效合同 ({style.get('id', style_id)})",
        "",
        f"- **视觉预设**：{style.get('name', style_id)} (`{style.get('id', style_id)}`)",
        f"- **风格说明**：{style.get('tagline', '')}",
        f"- **主色板**：底板 `{palette.get('surface', '')}` / 卡片 `{palette.get('cardBg', '')}` / 主强调 `{palette.get('accent', '')}` / 重点高亮 `{palette.get('highlight', '')}`",
        "",
        "## 动效物理合同（预备 → 回弹 → 停稳）",
        f"- **预备帧**：{motion.get('anticipationFrames', 4)} 帧蓄力",
        f"- **弹簧参数**：damping={spring_cfg.get('damping', 13)}, stiffness={spring_cfg.get('stiffness', 195)}, mass={spring_cfg.get('mass', 0.72)}",
        f"- **停稳帧**：入场回弹后静置至少 {motion.get('settleFrames', 6)} 帧再聚焦/划线",
        "",
        "## 负面禁用清单（Negative Contract）",
    ]
    for rule in neg_rules:
        lines.append(f"- {rule}")
    lines.append("")

    out_path = draft_dir / "style_contract.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def sync_overlay_sfx_track(tl: dict[str, Any], draft_dir: Optional[Path] = None) -> dict[str, Any]:
    """根据 overlay 轨道声明的 sfx（或视觉风格默认 sfx）自动生成对齐的 UI 音效音轨条目。"""
    from engine import sfx_library

    style = config.load_visual_style(tl.get("visual_style"))
    default_sfx_map = style.get("defaultSfx", {})
    tracks = tl.setdefault("tracks", {})
    audio_items = tracks.setdefault("audio", [])

    # 保留非自动生成的音频（如 BGM 或用户手工添加的 sfx），重建 auto_overlay_sfx
    kept_audio = [a for a in audio_items if not a.get("auto_from_overlay")]

    sfx_dir = (draft_dir / "assets" / "sfx") if draft_dir else (config.MEDIA_DIR / "sfx")
    sfx_manifest = sfx_library.ensure_sfx_pack(sfx_dir)

    for idx, ov in enumerate(tracks.get("overlay", [])):
        comp = str(ov.get("component", ""))
        sfx_name = str(ov.get("sfx") or default_sfx_map.get(comp, "whoosh")).strip()
        if not sfx_name or sfx_name.lower() == "none":
            continue
        info = sfx_manifest.get(sfx_name)
        if not info:
            continue
        src_path = Path(info["path"])
        if draft_dir:
            try:
                rel_src = src_path.resolve().relative_to(draft_dir.resolve()).as_posix()
            except ValueError:
                rel_src = str(src_path.resolve())
        else:
            rel_src = str(src_path.resolve())

        start_s = max(0.0, float(ov.get("timeline_start", 0.0)))
        kept_audio.append(
            {
                "id": f"auto-sfx-{ov.get('id', idx + 1)}",
                "role": "sfx",
                "sfx_name": sfx_name,
                "source": rel_src,
                "timeline_start": round(start_s, 4),
                "duration": round(float(info["duration"]), 4),
                "volume": 0.62,
                "auto_from_overlay": True,
            }
        )

    kept_audio.sort(key=lambda x: float(x.get("timeline_start", 0.0)))
    tracks["audio"] = kept_audio
    return tl


def switch_visual_style(draft_dir: Path, new_style_id: str) -> dict[str, Any]:
    """一键切换草稿视觉预设：更新 timeline、所有未锁定的 overlay 样式、UI 音效与 style_contract.md。"""
    style = config.load_visual_style(new_style_id)
    resolved_id = str(style["id"])
    tl = load_timeline(draft_dir)
    tl["visual_style"] = resolved_id
    default_sfx = style.get("defaultSfx", {})

    for ov in tl.get("tracks", {}).get("overlay", []):
        if not ov.get("lock_style"):
            ov["style"] = resolved_id
            comp = str(ov.get("component", ""))
            if comp in default_sfx and not ov.get("lock_sfx"):
                ov["sfx"] = default_sfx[comp]
            # 风格变更后标记需要重新渲染透明贴片
            if ov.get("rendered_mov"):
                ov["needs_render"] = True

    sync_overlay_sfx_track(tl, draft_dir=draft_dir)
    save_timeline(draft_dir, tl)
    write_style_contract(draft_dir, resolved_id)
    return tl


def load_timeline(draft_dir: Path) -> dict[str, Any]:
    p = timeline_path(draft_dir)
    if p.is_file():
        return json.loads(p.read_text(encoding="utf-8"))

    # 兼容旧版 remotion_props.json 自动升维
    legacy_path = draft_dir / "remotion_props.json"
    if legacy_path.is_file():
        legacy = json.loads(legacy_path.read_text(encoding="utf-8"))
        return from_legacy_remotion_props(draft_dir, legacy)

    raise FileNotFoundError(
        f"在 {draft_dir} 未找到 director_timeline.json 或 remotion_props.json，请先运行粗剪准备命令。"
    )


def save_timeline(draft_dir: Path, tl: dict[str, Any]) -> Path:
    recompute_timeline_metrics(tl)
    p = timeline_path(draft_dir)
    p.write_text(json.dumps(tl, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def from_legacy_remotion_props(draft_dir: Path, props: dict[str, Any]) -> dict[str, Any]:
    """将 V1 remotion_props.json 无损转换为 V2 director_timeline.json 结构。"""
    fps = int(props.get("fps", DEFAULT_FPS) or DEFAULT_FPS)
    dur_frames = int(props.get("durationInFrames", fps * 10) or fps * 10)
    total_sec = dur_frames / max(fps, 1)

    tl = create_empty_timeline(
        slug=draft_dir.name,
        title=str(props.get("title", "实用干货分享")),
        badge_text=str(props.get("badgeText", "💡 实用干货")),
        fps=fps,
    )

    main_src = "jumpcut.mp4" if (draft_dir / "jumpcut.mp4").is_file() else "raw.mp4"
    cuts = props.get("cuts") or [{"startFrame": 0, "zoom": 1.0}]
    for i, cut in enumerate(cuts):
        st = float(cut.get("startFrame", 0)) / max(fps, 1)
        ed = float(cuts[i + 1]["startFrame"]) / max(fps, 1) if i + 1 < len(cuts) else total_sec
        if ed <= st + 0.05:
            continue
        tl["tracks"]["a_roll"].append(
            {
                "id": f"aroll-{i + 1}",
                "source": main_src,
                "source_in": round(st, 4),
                "source_out": round(ed, 4),
                "zoom": float(cut.get("zoom", 1.0)),
                "volume": 1.0,
                "text": "",
            }
        )

    for i, br in enumerate(props.get("brolls") or []):
        tl["tracks"]["b_roll"].append(
            {
                "id": f"broll-{i + 1}",
                "kind": "image",
                "source": str(br.get("imageSrc", "")),
                "timeline_start": round(float(br.get("startFrame", 0)) / max(fps, 1), 4),
                "duration": round(float(br.get("durationFrames", 90)) / max(fps, 1), 4),
                "label": str(br.get("label", "")),
                "volume": 0.0,
                "scale": 0.78,
                "pos_y": 0.18,
            }
        )

    for i, cap in enumerate(props.get("captions") or []):
        item: dict[str, Any] = {
            "id": f"cap-{i + 1}",
            "text": str(cap.get("text", "")),
            "start": round(float(cap.get("startFrame", 0)) / max(fps, 1), 4),
            "end": round(float(cap.get("endFrame", 0)) / max(fps, 1), 4),
        }
        if cap.get("highlight"):
            item["highlight"] = str(cap["highlight"])
        tl["tracks"]["captions"].append(item)

    return recompute_timeline_metrics(tl)


def to_legacy_remotion_props(tl: dict[str, Any], video_src: str = "current/jumpcut.mp4") -> dict[str, Any]:
    """从 V2 director_timeline.json 生成兼容旧版 TalkingHead / make_video.py 的 remotion_props.json。"""
    canvas = tl.get("canvas", {})
    fps = int(canvas.get("fps", DEFAULT_FPS) or DEFAULT_FPS)
    total_frames = max(fps * 2, int(round(float(tl.get("duration_sec", 10.0)) * fps)))

    tracks = tl.get("tracks", {})
    cuts = [
        {
            "startFrame": int(round(float(c.get("timeline_start", 0.0)) * fps)),
            "zoom": float(c.get("zoom", 1.0)),
        }
        for c in tracks.get("a_roll", [])
    ]
    if not cuts:
        cuts = [{"startFrame": 0, "zoom": 1.0}]

    captions = []
    for cap in tracks.get("captions", []):
        sf = int(round(float(cap.get("start", 0.0)) * fps))
        ef = max(sf + 4, int(round(float(cap.get("end", 0.0)) * fps)))
        row: dict[str, Any] = {"text": cap.get("text", ""), "startFrame": sf, "endFrame": ef}
        if cap.get("highlight"):
            row["highlight"] = cap["highlight"]
        captions.append(row)

    brolls = []
    for br in tracks.get("b_roll", []):
        if br.get("kind", "image") != "image":
            continue
        brolls.append(
            {
                "imageSrc": br.get("source", ""),
                "label": br.get("label", ""),
                "startFrame": int(round(float(br.get("timeline_start", 0.0)) * fps)),
                "durationFrames": max(fps, int(round(float(br.get("duration", 3.0)) * fps))),
            }
        )

    return {
        "title": tl.get("title", "实用干货分享"),
        "badgeText": tl.get("badge_text", "💡 实用干货"),
        "visualStyle": tl.get("visual_style", "studio-light"),
        "videoSrc": video_src,
        "fps": fps,
        "durationInFrames": total_frames,
        "cuts": cuts,
        "captions": captions,
        "brolls": brolls,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Media Desk V2 时间轴管理与一键换风格工具")
    parser.add_argument("--draft", default="", help="草稿目录名（留空自动选最近草稿）")
    parser.add_argument("--action", choices=("validate", "switch-style", "list-styles"), default="validate")
    parser.add_argument("--style", default="", help="目标视觉预设 ID（如 studio-light / minimal-dark）")
    args = parser.parse_args()

    if args.action == "list-styles":
        print(json.dumps(config.list_visual_styles(), ensure_ascii=False, indent=2))
        return

    draft_dir = config.resolve_draft_dir(args.draft or None)
    if args.action == "switch-style":
        if not args.style:
            raise ValueError("切换风格请提供 --style（例如 --style minimal-dark）")
        tl = switch_visual_style(draft_dir, args.style)
        print(f"已将草稿 {draft_dir.name} 切换为视觉预设：{tl['visual_style']}（已更新 style_contract.md 与默认 UI 音效）")
        return

    tl = load_timeline(draft_dir)
    errs = validate_timeline(tl)
    if errs:
        print("校验失败：", errs)
        sys.exit(1)
    print(
        json.dumps(
            {
                "ok": True,
                "slug": tl.get("slug"),
                "visual_style": tl.get("visual_style"),
                "pacing_mode": tl.get("pacing_mode"),
                "duration_sec": tl.get("duration_sec"),
                "counts": {k: len(v) for k, v in tl.get("tracks", {}).items()},
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
