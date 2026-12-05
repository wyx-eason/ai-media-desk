"""Media Desk V2 一键环境自检工具（Doctor）。

既支持命令行独立运行：
    python engine/doctor.py
也支持被本地可视化工作台调用，返回结构化检查结果与新手友好的修复建议。
V2 新增：
- FFmpeg 核显硬件编码器（QSV / AMF / NVENC）与 ProRes 4444 透明通道编码探测；
- 剪映专业版版本号探测（<= 5.9 完整无损多轨/模板支持 vs >= 6.0 加密受限提示）。
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import config


def _run_version(cmd: list[str]) -> str:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=6)
        out = (res.stdout or res.stderr or "").strip()
        return out.splitlines()[0] if out else ""
    except Exception:
        return ""


def _probe_ffmpeg_encoders(ffmpeg_exe: Path) -> dict[str, bool]:
    caps = {"h264_qsv": False, "h264_amf": False, "h264_nvenc": False, "prores_ks": False}
    try:
        res = subprocess.run(
            [str(ffmpeg_exe), "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=6,
        )
        out = res.stdout or ""
        for k in caps:
            if k in out:
                caps[k] = True
    except Exception:
        pass
    return caps


def _has_python_module(mod_name: str) -> bool:
    return importlib.util.find_spec(mod_name) is not None


def run_diagnostics() -> dict[str, Any]:
    """执行完整分层体检：L0 轻量创作 / L1 实拍粗剪 / L2 剪映 5.9 多轨 / L3 动效实验室。"""
    cfg = config.load_config()
    items: list[dict[str, Any]] = []

    # 1. Python
    py_ver = sys.version.split()[0]
    py_ok = sys.version_info >= (3, 10)
    items.append(
        {
            "id": "python",
            "name": "Python 运行环境",
            "tier": "L1 实拍粗剪必需",
            "status": "ok" if py_ok else "warn",
            "detail": f"Python {py_ver}",
            "fix": "" if py_ok else "建议安装 Python 3.10 或以上版本：https://www.python.org/downloads/",
        }
    )

    # 2. FFmpeg / FFprobe + 核显编码器与 ProRes 4444
    ffmpeg = config.resolve_ffmpeg_exe()
    ffprobe = config.resolve_ffprobe_exe()
    ff_ok = ffmpeg is not None and ffprobe is not None
    ff_ver = _run_version([str(ffmpeg), "-version"]) if ffmpeg else ""
    encoders = _probe_ffmpeg_encoders(ffmpeg) if ffmpeg else {}
    hw_list = [k for k in ("h264_qsv", "h264_amf", "h264_nvenc") if encoders.get(k)]
    enc_summary = f" ｜ ProRes4444:{'✅' if encoders.get('prores_ks') else '❌'} ｜ 硬件加速:{','.join(hw_list) or 'CPU libx264'}"
    items.append(
        {
            "id": "ffmpeg",
            "name": "音视频与透明贴片引擎 (FFmpeg)",
            "tier": "L1 实拍粗剪必需",
            "status": "ok" if ff_ok else "missing",
            "detail": (ff_ver + enc_summary) if ff_ok else "未检测到 ffmpeg / ffprobe",
            "fix": (
                ""
                if ff_ok
                else (
                    "Windows 可在终端运行：winget install Gyan.FFmpeg（装完重启终端）"
                    if config.IS_WINDOWS
                    else "macOS 可运行：brew install ffmpeg"
                )
            ),
        }
    )

    # 3. faster-whisper
    whisper_ok = _has_python_module("faster_whisper")
    items.append(
        {
            "id": "faster_whisper",
            "name": "本地词级语音识别 (faster-whisper CPU int8)",
            "tier": "L1 实拍粗剪必需",
            "status": "ok" if whisper_ok else "missing",
            "detail": f"已安装（模型：{cfg.get('whisper_model', 'base')}，默认自然呼吸粗剪，镜像：{cfg.get('hf_endpoint', '默认')}）"
            if whisper_ok
            else "未安装",
            "fix": ""
            if whisper_ok
            else "运行：pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt",
        }
    )

    # 4. Node.js & Remotion Studio
    node_exe = config.resolve_node_exe()
    node_ver = _run_version([str(node_exe), "-v"]) if node_exe else ""
    remotion_cli = config.REMOTION_DIR / "node_modules" / "@remotion" / "cli" / "remotion-cli.js"
    node_ok = node_exe is not None
    remotion_ok = node_ok and remotion_cli.is_file()
    items.append(
        {
            "id": "node",
            "name": "透明动效渲染环境 (Node.js)",
            "tier": "L3 弹簧动效贴片推荐",
            "status": "ok" if node_ok else "warn",
            "detail": f"{node_ver} ({node_exe})" if node_ok else "未检测到 Node.js（透明贴片将自动降级为 FFmpeg 兜底渲染）",
            "fix": ""
            if node_ok
            else "前往 https://nodejs.org 安装 LTS 版本（或在 config.json 中指定 node_exe 路径）",
        }
    )
    items.append(
        {
            "id": "remotion",
            "name": "Remotion 透明贴片依赖 (remotion-studio)",
            "tier": "L3 弹簧动效贴片推荐",
            "status": "ok" if remotion_ok else "warn",
            "detail": "依赖已就绪，可渲染高帧率物理弹簧透明贴片 (.mov)"
            if remotion_ok
            else "尚未安装前端渲染依赖（不影响 L1 粗剪与剪映导出，贴片将走 FFmpeg 兜底）",
            "fix": ""
            if remotion_ok
            else "在终端进入 remotion-studio 目录运行：npm install --registry=https://registry.npmmirror.com",
        }
    )

    # 5. 剪映专业版多轨草稿与版本检测
    pyjy_ok = _has_python_module("pyJianYingDraft")
    jy_dir = config.find_default_jianying_drafts_dir()
    jy_ver_info = config.detect_jianying_version()
    jy_ver_str = jy_ver_info.get("version", "")
    jy_full = bool(jy_ver_info.get("full_compatible", False))

    if pyjy_ok and jy_dir and jy_full:
        jy_status = "ok"
        jy_detail = f"完整模式就绪 · 剪映 v{jy_ver_str} (<=5.9 明文草稿完全兼容) · 非 C 盘草稿：{jy_dir}"
        jy_fix = ""
    elif pyjy_ok and jy_ver_str and not jy_full:
        if jy_dir:
            jy_status = "ok"
            jy_detail = (
                f"单向导出就绪 · 剪映 v{jy_ver_str} (支持明文新建草稿导入；已在剪映保存的加密草稿/模板不可二次读取)"
                f" · 非 C 盘草稿：{jy_dir}"
            )
            jy_fix = ""
        else:
            jy_status = "warn"
            jy_detail = f"检测到剪映 v{jy_ver_str} (支持明文新建草稿导入) · 未探测到非 C 盘草稿目录"
            jy_fix = "请在剪映设置中将草稿目录改到 D 盘或 E 盘（如 D:\\JianyingPro Drafts）"
    elif pyjy_ok:
        jy_status = "warn"
        jy_detail = (
            f"pyJianYingDraft 已安装 · {'非 C 盘草稿：' + str(jy_dir) if jy_dir else '未探测到非 C 盘草稿目录（将导出到本地备份）'}"
            + (f" · 剪映 v{jy_ver_str}" if jy_ver_str else " · 未检测到剪映客户端")
        )
        jy_fix = "建议在剪映 5.9 设置中将草稿目录改到 D 盘或 E 盘（如 D:\\JianyingPro Drafts）"
    else:
        jy_status = "optional"
        jy_detail = "未安装 pyJianYingDraft（不影响文案、生图与 FFmpeg/Remotion 直出）"
        jy_fix = "如需导出剪映草稿，可运行：pip install pyJianYingDraft>=0.3.1"

    items.append(
        {
            "id": "jianying_export",
            "name": "剪映专业版无损多轨导出 (pyJianYingDraft)",
            "tier": "L2 实拍精修推荐",
            "status": jy_status,
            "detail": jy_detail,
            "fix": jy_fix,
        }
    )

    core_ready = all(
        item["status"] == "ok" for item in items if item["id"] in {"python", "ffmpeg", "faster_whisper"}
    )
    render_ready = core_ready and remotion_ok

    return {
        "system": config.get_system_summary(),
        "encoders": encoders,
        "jianying_version": jy_ver_info,
        "tiers": {
            "lite_creation": True,
            "voice_jumpcut": core_ready,
            "dynamic_render": render_ready,
            "jianying_export": pyjy_ok,
            "jianying_v59_full": pyjy_ok and jy_full,
        },
        "jianying_drafts_dir": str(jy_dir) if jy_dir else "",
        "whisper_model": cfg.get("whisper_model", "base"),
        "hf_endpoint": cfg.get("hf_endpoint", "https://hf-mirror.com"),
        "visual_styles": [s.get("id") for s in config.list_visual_styles()],
        "items": items,
    }


def main() -> None:
    report = run_diagnostics()
    if "--json" in sys.argv:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return

    print("=" * 64)
    print("  Media Desk V2 自媒体工作台 · 环境自检报告")
    print("=" * 64)
    print(f"系统环境：{report['system']['os']} | Python {report['system']['python']}")
    print(f"工作区路径：{report['system']['project_root']}")
    print(f"内置视觉预设：{', '.join(report.get('visual_styles') or [])}\n")

    status_icon = {
        "ok": "[OK]  ",
        "warn": "[提示]",
        "missing": "[缺失]",
        "optional": "[可选]",
    }
    for item in report["items"]:
        icon = status_icon.get(item["status"], "[--]  ")
        print(f"{icon} {item['name']} ({item['tier']})")
        print(f"       状态：{item['detail']}")
        if item["fix"]:
            print(f"       建议：{item['fix']}")
    print("\n能力就绪度总结：")
    tiers = report["tiers"]
    jy_ver_str = (report.get("jianying_version") or {}).get("version", "")
    jy_dir = report.get("jianying_drafts_dir", "")
    print("  - L0 轻量创作（灵感 / 脚本 / 分镜 / 复盘）：✅ 开箱即用")
    print(f"  - L1 词级非破坏性粗剪 + 分镜门控板：{'✅ 已就绪' if tiers['voice_jumpcut'] else '⚠️ 待补齐 FFmpeg / faster-whisper'}")
    print(
        f"  - L2 剪映无损多轨草稿：{'✅ 剪映 5.9 双向明文模式' if tiers['jianying_v59_full'] else (f'✅ 剪映 v{jy_ver_str} 单向导出模式（源头在 timeline/Remotion）' if (tiers['jianying_export'] and jy_dir) else ('⚠️ 依赖已装（未设非 C 盘目录）' if tiers['jianying_export'] else 'ℹ️ 可选未启用'))}"
    )
    print(f"  - L3 Remotion 弹簧透明贴片：{'✅ 已就绪' if tiers['dynamic_render'] else '⚠️ 未装 Remotion（自动走 FFmpeg 透明贴片兜底）'}")
    print("=" * 64)


if __name__ == "__main__":
    main()
