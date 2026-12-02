"""Media Desk 统一配置与跨平台路径探测模块。

彻底移除个人机器硬编码路径，支持：
1. config.json + 环境变量 + 系统自动探测三级优先级；
2. 首次启动自动从 templates/ 初始化干净的 media-desk/ 工作区；
3. Windows 剪映草稿目录自动探测 + 默认禁止写入 C 盘保护；
4. 自动应用 HuggingFace 国内镜像源（便于国内用户免翻墙下载 Whisper 语音模型）。
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import sys
from pathlib import Path
from typing import Any, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MEDIA_DIR = PROJECT_ROOT / "media-desk"
TEMPLATES_DIR = PROJECT_ROOT / "templates"
UI_DIR = PROJECT_ROOT / "ui"
REMOTION_DIR = PROJECT_ROOT / "remotion-studio"
REMOTION_PUBLIC_DIR = REMOTION_DIR / "public"
CONFIG_PATH = PROJECT_ROOT / "config.json"

IS_WINDOWS = sys.platform.startswith("win")
IS_MACOS = sys.platform == "darwin"

DEFAULT_CONFIG: dict[str, Any] = {
    "whisper_model": "base",
    "hf_endpoint": "https://hf-mirror.com",
    "node_exe": "",
    "ffmpeg_exe": "",
    "ffprobe_exe": "",
    "jianying_drafts_dir": "",
    "allow_c_drive_drafts": False,
    "dashboard_port": 8765,
}


def load_config() -> dict[str, Any]:
    """加载配置：默认值 < config.json < 环境变量。"""
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.is_file():
        try:
            user_cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(user_cfg, dict):
                cfg.update(user_cfg)
        except Exception:
            pass

    env_map = {
        "MEDIA_DESK_WHISPER_MODEL": "whisper_model",
        "HF_ENDPOINT": "hf_endpoint",
        "NODE_EXE": "node_exe",
        "FFMPEG_EXE": "ffmpeg_exe",
        "FFPROBE_EXE": "ffprobe_exe",
        "JIANYING_DRAFTS_DIR": "jianying_drafts_dir",
        "MEDIA_DESK_PORT": "dashboard_port",
    }
    for env_key, cfg_key in env_map.items():
        val = os.environ.get(env_key, "").strip()
        if val:
            if cfg_key == "dashboard_port":
                try:
                    cfg[cfg_key] = int(val)
                except ValueError:
                    pass
            else:
                cfg[cfg_key] = val

    allow_c = os.environ.get("MEDIA_DESK_ALLOW_C_DRIVE", "").strip().lower()
    if allow_c in {"1", "true", "yes"}:
        cfg["allow_c_drive_drafts"] = True

    return cfg


def save_config(updates: dict[str, Any]) -> dict[str, Any]:
    """更新并持久化到本地 config.json（不纳入 Git 版本控制）。"""
    cfg = load_config()
    cfg.update(updates)
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return cfg


def apply_runtime_env() -> dict[str, Any]:
    """为语音模型下载与科学计算设置安全的默认环境变量。"""
    cfg = load_config()
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    hf_endpoint = str(cfg.get("hf_endpoint", "")).strip()
    if hf_endpoint and not os.environ.get("HF_ENDPOINT"):
        os.environ["HF_ENDPOINT"] = hf_endpoint
    return cfg


def ensure_workspace_initialized() -> Path:
    """若工作区尚未初始化，则从 templates/ 复制干净的空模板文件。"""
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    (MEDIA_DIR / "drafts").mkdir(parents=True, exist_ok=True)
    (MEDIA_DIR / "styles").mkdir(parents=True, exist_ok=True)
    (MEDIA_DIR / "analytics").mkdir(parents=True, exist_ok=True)

    template_pairs = [
        (TEMPLATES_DIR / "ideas.md", MEDIA_DIR / "ideas.md"),
        (TEMPLATES_DIR / "schedule.md", MEDIA_DIR / "schedule.md"),
        (TEMPLATES_DIR / "default-voice.md", MEDIA_DIR / "styles" / "default-voice.md"),
        (TEMPLATES_DIR / "metrics.csv", MEDIA_DIR / "analytics" / "metrics.csv"),
    ]
    for src, dst in template_pairs:
        if src.is_file() and not dst.is_file():
            shutil.copy2(src, dst)

    return MEDIA_DIR


def resolve_executable(name: str, config_key: str) -> Optional[Path]:
    """按「config.json/环境变量 → 系统 PATH → 常见安装目录」顺序解析可执行文件。"""
    cfg = load_config()
    configured = str(cfg.get(config_key, "")).strip()
    if configured:
        p = Path(configured).expanduser()
        if p.is_file():
            return p

    found = shutil.which(name)
    if found:
        return Path(found)

    # 常见默认安装路径兜底（无个人机器硬编码）
    extra_candidates: list[Path] = []
    if name == "node":
        if IS_WINDOWS:
            for env_var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
                base = os.environ.get(env_var, "")
                if base:
                    extra_candidates.append(Path(base) / "nodejs" / "node.exe")
        else:
            extra_candidates.extend(
                [
                    Path("/opt/homebrew/bin/node"),
                    Path("/usr/local/bin/node"),
                    Path("/usr/bin/node"),
                ]
            )
    elif name in {"ffmpeg", "ffprobe"} and not IS_WINDOWS:
        extra_candidates.extend(
            [
                Path(f"/opt/homebrew/bin/{name}"),
                Path(f"/usr/local/bin/{name}"),
                Path(f"/usr/bin/{name}"),
            ]
        )

    for cand in extra_candidates:
        if cand.is_file():
            return cand
    return None


def resolve_node_exe() -> Optional[Path]:
    return resolve_executable("node", "node_exe")


def resolve_ffmpeg_exe() -> Optional[Path]:
    return resolve_executable("ffmpeg", "ffmpeg_exe")


def resolve_ffprobe_exe() -> Optional[Path]:
    return resolve_executable("ffprobe", "ffprobe_exe")


def is_windows_c_drive(path: Path) -> bool:
    if not IS_WINDOWS:
        return False
    return path.resolve().drive.upper() == "C:"


def find_default_jianying_drafts_dir() -> Optional[Path]:
    """探测剪映草稿目录（Windows 默认严格跳过 C 盘，避免视频缓存塞满系统盘）。"""
    cfg = load_config()
    allow_c = bool(cfg.get("allow_c_drive_drafts", False))

    configured = str(cfg.get("jianying_drafts_dir", "")).strip()
    if configured:
        p = Path(configured).expanduser()
        if p.is_dir() and (allow_c or not is_windows_c_drive(p)):
            return p

    if IS_WINDOWS:
        # 扫描非 C 盘根目录及常见二级目录（不包含任何个人机器路径）
        folder_names = ("JianyingPro Drafts", "JianyingDrafts", "剪映草稿")
        for drive_letter in ("D", "E", "F", "G", "H"):
            drive_root = Path(f"{drive_letter}:/")
            if not drive_root.exists():
                continue
            for sub in folder_names:
                cand = drive_root / sub
                if cand.is_dir():
                    return cand
            # 浅层探测一级软件目录（如 D:\Software\JianyingPro Drafts）
            try:
                for child in drive_root.iterdir():
                    if not child.is_dir() or child.name.startswith(("$", ".")):
                        continue
                    for sub in folder_names:
                        cand = child / sub
                        if cand.is_dir():
                            return cand
            except OSError:
                continue
        return None

    if IS_MACOS:
        mac_cand = Path.home() / "Movies" / "JianyingPro" / "User Data" / "Projects" / "com.lveditor.draft"
        if mac_cand.is_dir():
            return mac_cand

    return None


def find_jianying_executable() -> Optional[Path]:
    """跨平台探测剪映专业版可执行程序（仅作可选快捷启动，失败不影响主流程）。"""
    if IS_WINDOWS:
        try:
            import winreg  # type: ignore

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\ByteDance\JianyingPro") as key:
                install_dir, _ = winreg.QueryValueEx(key, "installDir")
                cand = Path(str(install_dir)) / "JianyingPro.exe"
                if cand.is_file():
                    return cand
        except Exception:
            pass

        local_app = os.environ.get("LOCALAPPDATA", "")
        if local_app:
            apps_dir = Path(local_app) / "JianyingPro" / "Apps"
            if apps_dir.is_dir():
                for exe in apps_dir.glob("JianyingPro.exe"):
                    return exe
        return None

    if IS_MACOS:
        mac_app = Path("/Applications/VideoFusion-macOS.app")
        if mac_app.exists():
            return mac_app

    return None


def list_draft_folders() -> list[Path]:
    """按最近修改时间倒序列出所有草稿目录。"""
    drafts_root = MEDIA_DIR / "drafts"
    if not drafts_root.is_dir():
        return []
    folders = [p for p in drafts_root.iterdir() if p.is_dir()]
    folders.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return folders


def resolve_draft_dir(draft_slug: Optional[str] = None) -> Path:
    """解析目标草稿目录；未指定时自动选择最近修改的一个草稿。"""
    ensure_workspace_initialized()
    if draft_slug and draft_slug.strip():
        return MEDIA_DIR / "drafts" / draft_slug.strip()

    folders = list_draft_folders()
    if folders:
        return folders[0]

    raise FileNotFoundError(
        f"在 {MEDIA_DIR / 'drafts'} 中尚未找到任何成稿目录。"
        "请先让你的 AI 助手根据一条灵感生成成稿（例如 IDEA-001），再运行剪辑命令。"
    )


def get_system_summary() -> dict[str, str]:
    return {
        "os": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "project_root": str(PROJECT_ROOT),
    }
