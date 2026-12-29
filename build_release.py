"""Media Desk 发行包一键打包脚本。

在 dist/ 目录生成两份开箱即用的标准压缩包（适合上传到 GitHub Releases 或直接发给观众）：
1. dist/media-desk-skill.zip
   - 符合 Agent Skills 开放标准的单入口技能包（media-desk/SKILL.md + references/ + templates/）
   - 适用于支持「上传 Skill ZIP」或「解压放入 skills 目录」的平台（豆包、扣子、Claude、Codex、Cursor、Trae 等）
2. dist/media-desk-antigravity-plugin.zip
   - 标准 Antigravity 原生插件包（含 plugin.json、rules/AGENTS.md、assets/logo.svg 与 4 套完整 skills）
"""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILLS_DIR = ROOT / "skills"
PLUGIN_DIR = ROOT / "plugin"
TEMPLATES_DIR = ROOT / "templates"
DIST_DIR = ROOT / "dist"


def _strip_frontmatter(md_text: str) -> str:
    lines = md_text.splitlines()
    if lines and lines[0].strip() == "---":
        for idx in range(1, len(lines)):
            if lines[idx].strip() == "---":
                return "\n".join(lines[idx + 1 :]).lstrip()
    return md_text


def _build_all_in_one_skill_md() -> str:
    core_body = _strip_frontmatter((SKILLS_DIR / "media-desk" / "SKILL.md").read_text(encoding="utf-8"))
    return f"""---
name: media-desk
description: 跨 Agent 开源自媒体工作台（一体化技能包）：一句话记灵感、建立个人口播人设风格、一键产出 5 组标题 + 45-55 秒口播脚本 + 分镜表 + 内置生图封面配图、排期与数据复盘，以及 AI 导演自动切气口出片流程。
license: MIT
---

# 自媒体工作台 (Media Desk) · 一体化技能包

本技能包整合了完整的自媒体创作闭环，按用户需求自动触发对应模块：
- **记灵感 / 一键出成稿 / 写口播或图文 / 生成封面与分镜 / 局部改稿** → 直接遵循下方核心规范。
- **建立或提炼个人写作风格 / 人设** → 读取并遵循 `references/style-voice.md`。
- **安排发布排期 / 录入或导入数据做复盘** → 读取并遵循 `references/schedule-review.md`。
- **本地 AI 导演切气口 / 动效直出成片 / 可选导出剪辑软件工程** → 读取并遵循 `references/video-director.md`。

> **重要原则**：生成封面、配图与分镜图时，**优先调用当前 AI 助手内置的生图能力（零配置、无需外部 API Key）**；仅当当前助手无内置生图能力时，输出中文生图提示词。

## 首次试跑演示（当用户说“装好了，跑个例子试一下”）
**不要只停留在写稿和生图，必须跑通完整的 AI 导演流程并交付精装成片 `final_video.mp4` 与杂志感封面：**
1. 用一个通用示例选题（如“普通人每天用 AI 省出 1 小时的 3 个实用小习惯”）记入灵感 `IDEA-001`。
2. 一次性输出：5 组候选标题 + 45–55 秒口播脚本（含 0–3 秒钩子与片尾 3 秒可截图清单卡）+ 分镜表。
3. 直接调用内置生图能力生成 1 张自然光生活感竖屏封面底图（`assets/cover.jpg`）+ 2 张手绘简笔画 B-roll 配图（`assets/broll-1.jpg`, `assets/broll-2.jpg`，提示词严禁要求画文字，避免错字和英文乱码）。
4. **AI 导演审片 + 精装渲染**：
   - 运行 `python scripts/make_video.py --dir <输出目录> --action prepare`（若当前助手自带 TTS 配音，可先生成音频再传 `--audio <音频路径>`）生成 `remotion_props.json`；
   - 亲自审校 `remotion_props.json`（优化 Hook 标题、金黄高亮词 `highlight`、`brolls` 弹窗时机与标签、`cover` 封面文案和片尾 3 秒 `endCard` 收藏清单）；
   - 运行 `python scripts/make_video.py --dir <输出目录> --action render --out final_video.mp4`，直接交付 1080×1920 精装成片 `final_video.mp4` 以及暖陶红杂志感封面 `cover_douyin.jpg` & `cover_xhs.jpg`。
5. 询问用户是否要微调导演单任意细节，或发真实选题 / 真人原片 `raw.mp4` 开始正式创作。

---

{core_body}
"""


def build_single_skill_zip() -> Path:
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    out_zip = DIST_DIR / "media-desk-skill.zip"
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("media-desk/SKILL.md", _build_all_in_one_skill_md().encode("utf-8"))

        ref_map = {
            "media-style-voice": "media-desk/references/style-voice.md",
            "media-schedule-review": "media-desk/references/schedule-review.md",
            "media-video-director": "media-desk/references/video-director.md",
        }
        for skill_name, arc_path in ref_map.items():
            src = SKILLS_DIR / skill_name / "SKILL.md"
            if src.is_file():
                zf.write(src, arc_path)

        if TEMPLATES_DIR.is_dir():
            for tpl in sorted(TEMPLATES_DIR.iterdir()):
                if tpl.is_file():
                    zf.write(tpl, f"media-desk/assets/templates/{tpl.name}")

        scripts_dir = SKILLS_DIR / "media-desk" / "scripts"
        if scripts_dir.is_dir():
            for script_file in sorted(scripts_dir.iterdir()):
                if script_file.is_file():
                    zf.write(script_file, f"media-desk/scripts/{script_file.name}")

    print(f"[OK] 已打包通用单包 Skill：{out_zip} ({out_zip.stat().st_size / 1024:.1f} KB)")
    return out_zip


def build_antigravity_plugin_zip() -> Path:
    # 先同步顶层标准 skills/ 到 plugin/skills/（跳过 __pycache__）
    plugin_skills = PLUGIN_DIR / "skills"
    if plugin_skills.exists():
        shutil.rmtree(plugin_skills)
    shutil.copytree(SKILLS_DIR, plugin_skills, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    out_zip = DIST_DIR / "media-desk-antigravity-plugin.zip"
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(PLUGIN_DIR.rglob("*")):
            if file_path.is_file() and "__pycache__" not in file_path.parts and file_path.suffix != ".pyc":
                rel = file_path.relative_to(PLUGIN_DIR).as_posix()
                zf.write(file_path, f"media-desk/{rel}")

    print(f"[OK] 已打包 Antigravity 插件：{out_zip} ({out_zip.stat().st_size / 1024:.1f} KB)")
    return out_zip


def sync_to_global_plugin() -> Path:
    """将 plugin/ 同步安装到 Antigravity 全局插件目录 ~/.gemini/config/plugins/media-desk/。"""
    plugin_skills = PLUGIN_DIR / "skills"
    if plugin_skills.exists():
        shutil.rmtree(plugin_skills)
    shutil.copytree(SKILLS_DIR, plugin_skills, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

    global_dst = Path.home() / ".gemini" / "config" / "plugins" / "media-desk"
    if global_dst.exists():
        shutil.rmtree(global_dst)
    shutil.copytree(PLUGIN_DIR, global_dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    print(f"[OK] 已同步到全局 Antigravity 插件目录：{global_dst}")
    return global_dst


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Media Desk 发行包打包与全局插件同步脚本")
    parser.add_argument("--sync-global", action="store_true", help="同步到 ~/.gemini/config/plugins/media-desk/")
    args = parser.parse_args()

    build_single_skill_zip()
    build_antigravity_plugin_zip()
    if args.sync_global:
        sync_to_global_plugin()


if __name__ == "__main__":
    main()
