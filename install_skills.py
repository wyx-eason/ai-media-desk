"""Media Desk 跨 Agent 一键安装与打包脚本。

既支持用户双击运行，也支持任意 AI 助手在收到“帮我安装这个插件”时直接调用：
  - python install_skills.py --target auto        : 自动探测本机已安装的 AI 客户端并同步
  - python install_skills.py --target antigravity : 安装为 Antigravity 原生插件 (~/.gemini/config/plugins/media-desk)
  - python install_skills.py --target agents      : 安装到通用 Agent Skills (~/.agents/skills — Codex/Cursor/OpenCode等)
  - python install_skills.py --target claude      : 安装到 Claude Code (~/.claude/skills)
  - python install_skills.py --target doubao      : 安装到当前目录/用户目录 .doubao/skills（豆包工作区/桌面端）
  - python install_skills.py --target all         : 全部安装
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILLS_SRC = ROOT / "skills"
PLUGIN_SRC = ROOT / "plugin"
PROMPT_FILE = ROOT / "prompts" / "standalone-agent-prompt.md"


def _copy_tree_clean(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def _sync_plugin_skills_from_root() -> None:
    """确保 plugin/skills 与顶层标准 skills/ 保持单一数据源一致。"""
    if SKILLS_SRC.is_dir():
        _copy_tree_clean(SKILLS_SRC, PLUGIN_SRC / "skills")


def install_antigravity() -> Path:
    _sync_plugin_skills_from_root()
    dst = Path.home() / ".gemini" / "config" / "plugins" / "media-desk"
    dst.parent.mkdir(parents=True, exist_ok=True)
    _copy_tree_clean(PLUGIN_SRC, dst)
    print(f"[OK] 已安装 Antigravity 插件：{dst}")
    return dst


def install_generic_skills(target_root: Path, label: str) -> list[Path]:
    target_root.mkdir(parents=True, exist_ok=True)
    installed: list[Path] = []
    for skill_dir in sorted(SKILLS_SRC.iterdir()):
        if not skill_dir.is_dir() or not (skill_dir / "SKILL.md").is_file():
            continue
        dst = target_root / skill_dir.name
        _copy_tree_clean(skill_dir, dst)
        installed.append(dst)
    print(f"[OK] 已安装 {len(installed)} 个 {label} 技能到：{target_root}")
    return installed


def detect_installed_targets() -> list[str]:
    home = Path.home()
    found: list[str] = []
    if (home / ".gemini").exists():
        found.append("antigravity")
    if (home / ".agents").exists():
        found.append("agents")
    if (home / ".claude").exists():
        found.append("claude")
    if (home / ".doubao").exists():
        found.append("doubao")
    # 至少安装到通用 ~/.agents/skills，保证主流客户端都能发现
    if "agents" not in found:
        found.append("agents")
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description="Media Desk 跨 Agent 一键安装工具")
    parser.add_argument(
        "--target",
        choices=("auto", "antigravity", "agents", "claude", "doubao", "all"),
        default="",
        help="安装目标客户端（留空进入交互菜单；AI 自动安装推荐传入 auto）",
    )
    args = parser.parse_args()

    target = args.target
    if not target:
        print("=" * 60)
        print("  Media Desk 自媒体工作台 · 跨 Agent 一键安装向导")
        print("=" * 60)
        print("请选择你要安装的 AI 助手类型：")
        print("  1. 自动探测本机已安装的 AI 客户端（推荐）")
        print("  2. Antigravity 插件 (~/.gemini/config/plugins/media-desk)")
        print("  3. Codex / Cursor / 通用 Agent Skills (~/.agents/skills)")
        print("  4. Claude Code Skills (~/.claude/skills)")
        print("  5. 豆包工作区 / 桌面端 Skills (~/.doubao/skills)")
        print("  6. 全部安装（多客户端通吃）")
        print("  7. 豆包网页版 / 扣子 / GPTs / Kimi（查看提示词与 ZIP 包位置）")
        choice = input("\n请输入编号 (1-7，默认 1): ").strip() or "1"
        mapping = {
            "1": "auto",
            "2": "antigravity",
            "3": "agents",
            "4": "claude",
            "5": "doubao",
            "6": "all",
            "7": "web",
        }
        target = mapping.get(choice, "auto")

    if target == "web":
        print("\n网页端 / 手机端智能体（豆包、扣子、ChatGPT、Kimi 等）有两种零门槛用法：")
        print(f"  方式 A（支持上传 Skill 压缩包的平台）：直接上传 dist/media-desk-skill.zip")
        print(f"  方式 B（自定义智能体/提示词框）：全选复制 {PROMPT_FILE} 粘贴到人设指令即可！")
        return

    targets = detect_installed_targets() if target == "auto" else (
        ["antigravity", "agents", "claude", "doubao"] if target == "all" else [target]
    )

    if "antigravity" in targets:
        install_antigravity()
    if "agents" in targets:
        install_generic_skills(Path.home() / ".agents" / "skills", "通用 Agent (Codex/Cursor)")
    if "claude" in targets:
        install_generic_skills(Path.home() / ".claude" / "skills", "Claude Code")
    if "doubao" in targets:
        install_generic_skills(Path.home() / ".doubao" / "skills", "豆包 Skills")

    print("\n安装完成！重启或新开对话，直接发一句：")
    print('  「用 Media Desk 帮我记个灵感，并一键做成完整短视频成稿和配图」')


if __name__ == "__main__":
    main()
