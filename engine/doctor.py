"""Media Desk 一键环境自检工具（Doctor）。

既支持命令行独立运行：
    python engine/doctor.py
也支持被本地可视化工作台调用，返回结构化检查结果与新手友好的修复建议。
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

# 允许直接以 `python engine/doctor.py` 运行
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


def _has_python_module(mod_name: str) -> bool:
    return importlib.util.find_spec(mod_name) is not None


def run_diagnostics() -> dict[str, Any]:
    """执行完整分层体检：轻量版（纯创作）vs 完整版（智能粗剪与成片渲染）。"""
    cfg = config.load_config()
    items: list[dict[str, Any]] = []

    # 1. Python
    py_ver = sys.version.split()[0]
    py_ok = sys.version_info >= (3, 10)
    items.append(
        {
            "id": "python",
            "name": "Python 运行环境",
            "tier": "完整版必需",
            "status": "ok" if py_ok else "warn",
            "detail": f"Python {py_ver}",
            "fix": "" if py_ok else "建议安装 Python 3.10 或以上版本：https://www.python.org/downloads/",
        }
    )

    # 2. FFmpeg / FFprobe
    ffmpeg = config.resolve_ffmpeg_exe()
    ffprobe = config.resolve_ffprobe_exe()
    ff_ok = ffmpeg is not None and ffprobe is not None
    ff_ver = _run_version([str(ffmpeg), "-version"]) if ffmpeg else ""
    items.append(
        {
            "id": "ffmpeg",
            "name": "音视频处理工具 (FFmpeg)",
            "tier": "完整版必需",
            "status": "ok" if ff_ok else "missing",
            "detail": ff_ver or "未检测到 ffmpeg / ffprobe",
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
            "name": "本地语音识别引擎 (faster-whisper)",
            "tier": "完整版必需",
            "status": "ok" if whisper_ok else "missing",
            "detail": f"已安装（默认模型：{cfg.get('whisper_model', 'base')}，镜像：{cfg.get('hf_endpoint', '默认')}）"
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
            "name": "动效渲染运行环境 (Node.js)",
            "tier": "动效直出必需",
            "status": "ok" if node_ok else "missing",
            "detail": f"{node_ver} ({node_exe})" if node_ok else "未检测到 Node.js",
            "fix": ""
            if node_ok
            else "前往 https://nodejs.org 安装 LTS 版本（或在 config.json 中指定 node_exe 路径）",
        }
    )
    items.append(
        {
            "id": "remotion",
            "name": "动效成片模板依赖 (remotion-studio)",
            "tier": "动效直出必需",
            "status": "ok" if remotion_ok else "missing",
            "detail": "依赖已就绪，可直接一键渲染成片" if remotion_ok else "尚未安装前端渲染依赖",
            "fix": ""
            if remotion_ok
            else "在终端进入 remotion-studio 目录运行：npm install --registry=https://registry.npmmirror.com",
        }
    )

    # 5. 可选：外部剪辑软件草稿导出（如剪映专业版）
    pyjy_ok = _has_python_module("pyJianYingDraft")
    jy_dir = config.find_default_jianying_drafts_dir()
    items.append(
        {
            "id": "jianying_export",
            "name": "剪辑软件工程导出（可选：剪映专业版）",
            "tier": "可选项",
            "status": "ok" if (pyjy_ok and jy_dir) else ("warn" if pyjy_ok else "optional"),
            "detail": (
                f"已就绪 · 非 C 盘草稿目录：{jy_dir}"
                if (pyjy_ok and jy_dir)
                else (
                    "依赖已安装，但未探测到非 C 盘草稿目录（导出时将保存在本地草稿备份目录，避免塞满 C 盘）"
                    if pyjy_ok
                    else "未安装 pyJianYingDraft（不影响文案、生图与动效直出）"
                )
            ),
            "fix": (
                ""
                if (pyjy_ok and jy_dir)
                else (
                    "建议在剪映设置中将草稿位置改到 D 盘或 E 盘（如 D:\\JianyingPro Drafts），再在工作台填入该路径"
                    if pyjy_ok
                    else "如需导出剪映草稿，可运行：pip install pyJianYingDraft>=0.3.1"
                )
            ),
        }
    )

    core_ready = all(
        item["status"] == "ok" for item in items if item["id"] in {"python", "ffmpeg", "faster_whisper"}
    )
    render_ready = core_ready and remotion_ok

    return {
        "system": config.get_system_summary(),
        "tiers": {
            "lite_creation": True,
            "voice_jumpcut": core_ready,
            "dynamic_render": render_ready,
            "jianying_export": pyjy_ok,
        },
        "jianying_drafts_dir": str(jy_dir) if jy_dir else "",
        "whisper_model": cfg.get("whisper_model", "base"),
        "hf_endpoint": cfg.get("hf_endpoint", "https://hf-mirror.com"),
        "items": items,
    }


def main() -> None:
    report = run_diagnostics()
    if "--json" in sys.argv:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return

    print("=" * 60)
    print("  Media Desk 自媒体工作台 · 环境自检报告")
    print("=" * 60)
    print(f"系统环境：{report['system']['os']} | Python {report['system']['python']}")
    print(f"工作区路径：{report['system']['project_root']}\n")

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
    print(f"  - 轻量创作（灵感 / 脚本 / 分镜 / 复盘）：✅ 开箱即用（无需上述本地依赖）")
    print(f"  - 语音识别 + 自动切气口：{'✅ 已就绪' if tiers['voice_jumpcut'] else '⚠️ 待补齐 FFmpeg / faster-whisper'}")
    print(f"  - 动效成片直出：{'✅ 已就绪' if tiers['dynamic_render'] else '⚠️ 待安装 Node.js 与 remotion-studio 依赖'}")
    print(f"  - 外部剪辑软件工程导出（可选）：{'✅ 已就绪' if tiers['jianying_export'] else 'ℹ️ 可选未启用'}")
    print("=" * 60)


if __name__ == "__main__":
    main()
