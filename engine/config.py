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


def _resolve_media_dir() -> Path:
    ws = os.environ.get("MEDIA_DESK_WORKSPACE", "").strip()
    if ws:
        p = Path(ws).expanduser().resolve()
        if p.name == "media-desk" or (p / "ideas.md").exists():
            return p
        return p / "media-desk"
    return PROJECT_ROOT / "media-desk"


MEDIA_DIR = _resolve_media_dir()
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
    "jianying_template_name": "",
    "allow_c_drive_drafts": False,
    "dashboard_port": 8765,
    "default_visual_style": "studio-light",
    "default_pacing_mode": "natural",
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
    """若工作区尚未初始化，则从 templates/ 复制干净的空模板文件与视觉预设。"""
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    (MEDIA_DIR / "drafts").mkdir(parents=True, exist_ok=True)
    (MEDIA_DIR / "styles").mkdir(parents=True, exist_ok=True)
    (MEDIA_DIR / "visual-styles").mkdir(parents=True, exist_ok=True)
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

    vs_src_dir = TEMPLATES_DIR / "visual-styles"
    vs_dst_dir = MEDIA_DIR / "visual-styles"
    if vs_src_dir.is_dir():
        for src in vs_src_dir.iterdir():
            if src.is_file():
                dst = vs_dst_dir / src.name
                if not dst.is_file():
                    shutil.copy2(src, dst)

    return MEDIA_DIR


def list_visual_styles() -> list[dict[str, Any]]:
    """列出所有可用视觉动效预设（media-desk/visual-styles 优先，templates 兜底）。"""
    ensure_workspace_initialized()
    styles: dict[str, dict[str, Any]] = {}
    for directory in (TEMPLATES_DIR / "visual-styles", MEDIA_DIR / "visual-styles"):
        if not directory.is_dir():
            continue
        for p in sorted(directory.glob("*.json")):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict) and data.get("id"):
                    styles[str(data["id"])] = data
            except Exception:
                continue
    return list(styles.values())


def load_visual_style(style_id: str | None = None) -> dict[str, Any]:
    """按 ID 加载视觉预设，找不到时回退到 studio-light。"""
    cfg = load_config()
    target = (style_id or str(cfg.get("default_visual_style", "studio-light"))).strip() or "studio-light"
    all_styles = {str(s["id"]): s for s in list_visual_styles()}
    if target in all_styles:
        return all_styles[target]
    if "studio-light" in all_styles:
        return all_styles["studio-light"]
    return {
        "id": target,
        "name": target,
        "palette": {
            "surface": "#F4F5F7",
            "cardBg": "#FFFFFF",
            "textPrimary": "#0F172A",
            "accent": "#2563EB",
            "highlight": "#F59E0B",
        },
        "defaultSfx": {
            "ScreenFocusCard": "whoosh",
            "DocHighlightCard": "marker",
            "SplitCompareCard": "switch",
        },
    }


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
            # 浅层探测其他盘的常见 Node 目录（无个人机器硬编码）
            for drive_letter in ("D", "E", "F"):
                drive_root = Path(f"{drive_letter}:/")
                if not drive_root.exists():
                    continue
                for folder in ("nodejs", "node"):
                    extra_candidates.append(drive_root / folder / "node.exe")
                try:
                    for child in drive_root.iterdir():
                        if not child.is_dir() or child.name.startswith(("$", ".")):
                            continue
                        for folder in ("nodejs", "node"):
                            extra_candidates.append(child / folder / "node.exe")
                except OSError:
                    continue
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


def is_jianying_draft_encrypted(draft_dir: Path) -> bool:
    """检测剪映草稿的 draft_content.json 是否已被 6.x+/11.x 客户端加密。"""
    content_file = Path(draft_dir) / "draft_content.json"
    if not content_file.is_file():
        return False
    try:
        head = content_file.read_bytes()[:64].lstrip()
        return bool(head) and not head.startswith(b"{")
    except OSError:
        return False


def detect_jianying_version() -> dict[str, Any]:
    """探测本机剪映专业版版本号并评估 pyJianYingDraft 兼容性。

    返回字段：
      - installed: bool
      - version: str (如 "5.9.0" / "11.9.1.14912" / "")
      - major_minor: tuple[int, int] | None
      - full_compatible: bool (<= 5.9 明文双向读写为 True；>= 6.0 客户端保存后会加密)
      - import_compatible: bool (已安装客户端即可导入明文新建草稿)
      - draft_encrypted: bool (>= 6.0 为 True)
      - exe_path: str
    """
    import re

    exe = find_jianying_executable()
    version_str = ""

    if IS_WINDOWS:
        # 1. 注册表检查
        try:
            import winreg  # type: ignore

            for reg_path in (
                r"Software\ByteDance\JianyingPro",
                r"Software\Microsoft\Windows\CurrentVersion\Uninstall\JianyingPro",
            ):
                try:
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_path) as key:
                        for val_name in ("DisplayVersion", "version", "Version", "appVersion"):
                            try:
                                v, _ = winreg.QueryValueEx(key, val_name)
                                if v and re.search(r"\d+\.\d+", str(v)):
                                    version_str = str(v).strip()
                                    break
                            except OSError:
                                continue
                    if version_str:
                        break
                except OSError:
                    continue
        except Exception:
            pass

        # 2. Apps 目录子版本号文件夹检查（如 %LOCALAPPDATA%\JianyingPro\Apps\5.9.0.11632）
        if not version_str:
            candidates: list[Path] = []
            if exe:
                candidates.append(exe.parent)
            local_app = os.environ.get("LOCALAPPDATA", "")
            if local_app:
                candidates.append(Path(local_app) / "JianyingPro" / "Apps")
            for base in candidates:
                if not base.is_dir():
                    continue
                ver_dirs: list[tuple[tuple[int, ...], str]] = []
                try:
                    for child in base.iterdir():
                        if child.is_dir() and re.match(r"^\d+\.\d+(\.\d+)*$", child.name):
                            parts = tuple(int(x) for x in child.name.split("."))
                            ver_dirs.append((parts, child.name))
                except OSError:
                    continue
                if ver_dirs:
                    ver_dirs.sort(reverse=True)
                    version_str = ver_dirs[0][1]
                    break

    major_minor: Optional[tuple[int, int]] = None
    m = re.match(r"^(\d+)\.(\d+)", version_str)
    if m:
        major_minor = (int(m.group(1)), int(m.group(2)))

    full_compat = bool(major_minor is not None and major_minor <= (5, 9))
    draft_encrypted = bool(major_minor is not None and major_minor >= (6, 0))
    installed = bool(exe or version_str)
    return {
        "installed": installed,
        "version": version_str,
        "major_minor": list(major_minor) if major_minor else None,
        "full_compatible": full_compat,
        "import_compatible": installed,
        "draft_encrypted": draft_encrypted,
        "exe_path": str(exe) if exe else "",
    }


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
