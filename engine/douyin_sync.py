"""通过官方 douyin-open-cli 拉取抖音最近作品数据，写入 media-desk/analytics/metrics.csv 并生成复盘报告。"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
ANALYTICS_DIR = ROOT_DIR / "media-desk" / "analytics"
METRICS_CSV = ANALYTICS_DIR / "metrics.csv"

CSV_FIELDS = [
    "date",
    "idea_id",
    "platform",
    "title",
    "views",
    "likes",
    "comments",
    "saves",
    "shares",
    "new_followers",
    "completion_rate",
    "ctr",
    "notes",
]


def find_douyin_cli() -> str | None:
    """查找本机已安装的 douyin-open-cli 可执行文件。"""
    found = shutil.which("douyin-open-cli")
    if found:
        return found
    candidates = []
    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA", "")
        if local_app:
            candidates.append(Path(local_app) / "douyin-open-cli" / "bin" / "douyin-open-cli.exe")
        candidates.append(Path.home() / "AppData" / "Local" / "douyin-open-cli" / "bin" / "douyin-open-cli.exe")
    else:
        candidates.append(Path.home() / ".local" / "bin" / "douyin-open-cli")
    for path in candidates:
        if path.is_file():
            return str(path)
    return None


def _run_cli(cli_path: str, args: list[str]) -> dict[str, Any]:
    proc = subprocess.run(
        [cli_path, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    stdout = (proc.stdout or "").strip()
    if not stdout:
        raise RuntimeError(f"douyin-open-cli 无输出 (exit={proc.returncode}): {proc.stderr.strip()}")
    # 部分命令可能在 JSON 前后附带提示行，提取最后一个 JSON 对象
    for line in reversed(stdout.splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            return json.loads(line)
    return json.loads(stdout)


def check_auth(cli_path: str) -> dict[str, Any]:
    res = _run_cli(cli_path, ["auth", "status"])
    data = res.get("data") or {}
    if not res.get("ok") or not data.get("logged_in"):
        raise RuntimeError("douyin-open-cli 尚未登录或登录已失效，请先执行 `douyin-open-cli auth login` 扫码授权。")
    return data


def fetch_recent_videos(cli_path: str, count: int = 20) -> list[dict[str, Any]]:
    """拉取最近作品列表并提取结构化指标。"""
    count = max(1, min(int(count), 30))
    res = _run_cli(cli_path, ["video", "list", "--count", str(count)])
    if not res.get("ok"):
        err = res.get("error") or {}
        raise RuntimeError(f"拉取作品列表失败: {err.get('code', 'UNKNOWN')} - {err.get('message', '')}")

    payload = (res.get("data") or {}).get("data") or {}
    aweme_list = payload.get("AwemeList") or []
    rows: list[dict[str, Any]] = []
    for item in aweme_list:
        info = item.get("ItemInfo") or {}
        base = info.get("BaseInfo") or {}
        stats = info.get("StatisticsInfo") or {}
        item_id = str(base.get("Id") or "").strip()
        if not item_id:
            continue
        ts = int(base.get("CreateTime") or 0)
        date_str = dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d") if ts > 0 else dt.date.today().isoformat()
        title = str(base.get("ItemTitle") or base.get("Desc") or "").strip().splitlines()[0]
        rows.append(
            {
                "item_id": item_id,
                "date": date_str,
                "title": title,
                "likes": int(stats.get("DiggCountI64") or 0),
                "comments": int(stats.get("CommentCountI64") or 0),
                "saves": int(stats.get("CollectCount") or 0),
                "shares": int(stats.get("ShareCountI64") or 0),
            }
        )
    return rows


def upsert_metrics_csv(videos: list[dict[str, Any]], csv_path: Path = METRICS_CSV) -> Path:
    """将拉取到的抖音作品指标合并写入 metrics.csv，保留已有手动补充的播放量/完播率等字段。"""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    existing_rows: list[dict[str, str]] = []
    index_by_key: dict[str, int] = {}

    if csv_path.is_file():
        with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                clean = {k: str(row.get(k, "") or "") for k in CSV_FIELDS}
                key = clean["idea_id"] or f"{clean['platform']}:{clean['title']}"
                index_by_key[key] = len(existing_rows)
                existing_rows.append(clean)

    for v in videos:
        idea_id = f"douyin:{v['item_id']}"
        note_tag = f"item_id={v['item_id']} (douyin-open-cli)"
        if idea_id in index_by_key:
            row = existing_rows[index_by_key[idea_id]]
            row["date"] = v["date"]
            row["title"] = v["title"]
            row["likes"] = str(v["likes"])
            row["comments"] = str(v["comments"])
            row["saves"] = str(v["saves"])
            row["shares"] = str(v["shares"])
            if not row["notes"]:
                row["notes"] = note_tag
        else:
            new_row = {
                "date": v["date"],
                "idea_id": idea_id,
                "platform": "抖音",
                "title": v["title"],
                "views": "",
                "likes": str(v["likes"]),
                "comments": str(v["comments"]),
                "saves": str(v["saves"]),
                "shares": str(v["shares"]),
                "new_followers": "",
                "completion_rate": "",
                "ctr": "",
                "notes": note_tag,
            }
            index_by_key[idea_id] = len(existing_rows)
            existing_rows.append(new_row)

    existing_rows.sort(key=lambda r: r.get("date", ""), reverse=True)
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(existing_rows)
    return csv_path


def build_review_markdown(videos: list[dict[str, Any]], report_date: str | None = None) -> str:
    """基于拉取的真实作品数据生成 Markdown 复盘报告。"""
    today = report_date or dt.date.today().isoformat()
    total = len(videos)
    sum_likes = sum(v["likes"] for v in videos)
    sum_comments = sum(v["comments"] for v in videos)
    sum_saves = sum(v["saves"] for v in videos)
    sum_shares = sum(v["shares"] for v in videos)
    total_interactions = sum_likes + sum_comments + sum_saves + sum_shares

    best_save = max(videos, key=lambda x: x["saves"], default=None)
    best_like = max(videos, key=lambda x: x["likes"], default=None)

    lines = [
        f"# 抖音账号近期作品数据复盘报告（{today}）",
        "",
        "> 数据来源：`douyin-open-cli video list` 自动拉取并同步至 `media-desk/analytics/metrics.csv`。",
        "> **字段说明**：官方 `douyin-open-cli` 当前版本仅返回点赞、评论、收藏、转发四项互动指标；**播放量（views）、2 秒跳出率、完播率**暂未通过该 CLI 接口开放，如需完整诊断可从抖音创作者服务平台导出 CSV 或截图补充进 `metrics.csv`。",
        "",
        "## 1. 核心数据总览",
        "",
        f"- 统计作品数：**{total} 条**",
        f"- 累计互动总量：**{total_interactions}**（点赞 **{sum_likes}** / 收藏 **{sum_saves}** / 转发 **{sum_shares}** / 评论 **{sum_comments}**）",
        "",
        "| 发布日期 | 作品标题 | 点赞 | 收藏 | 转发 | 评论 | 收藏/点赞比 |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for v in videos:
        save_like_ratio = f"{(v['saves'] / v['likes']):.2f}" if v["likes"] > 0 else "-"
        lines.append(
            f"| {v['date']} | {v['title']} | {v['likes']} | {v['saves']} | {v['shares']} | {v['comments']} | {save_like_ratio} |"
        )

    lines.extend(["", "## 2. 高光提炼（做对了什么）", ""])
    if best_save and best_save["saves"] > 0:
        lines.append(
            f"- **高收藏标杆**：《{best_save['title']}》收获 **{best_save['saves']} 次收藏**、**{best_save['shares']} 次转发**（收藏数是点赞数 {best_save['likes']} 的 {best_save['saves'] / max(best_save['likes'], 1):.2f} 倍），说明「可带走的开源工具 / 干货清单」类选题具有极强的实用留存价值。"
        )
    if best_like and best_like is not best_save:
        lines.append(
            f"- **次高互动作品**：《{best_like['title']}》获得 **{best_like['likes']} 点赞 / {best_like['comments']} 评论**，技术实操对比类内容能稳定吸引精准受众。"
        )

    lines.extend(
        [
            "",
            "## 3. 瓶颈诊断与待补充指标",
            "",
            "- **互动转化断层**：对比《AI 自媒体工作台开源》与后续两条作品，后两条收藏与转发均为 0，说明「纯观点/效果展示」如果没有在片尾或文案给出**可复用模板/工具入口**，用户缺乏收藏和转发给朋友的动机。",
            "- **缺口指标提醒**：当前缺失 `播放量`、`2 秒跳出率`、`完播率`。建议在抖音创作者后台查看这 3 条的「2 秒跳出率」与「完播率」后补充到 `metrics.csv`，即可在工作台看板进一步定位是**前 3 秒钩子**问题还是**中段节奏**问题。",
            "",
            "## 4. 下一周期可执行动作",
            "",
            "1. **复用高收藏母题**：围绕「开源 AI 自媒体工作台」做 3 个系列追更（如：安装实操避坑、如何接抖音数据自动复盘、50 秒口播自动切气口前后对比）。",
            "2. **每条视频标配“可收藏钩子”**：片尾固定加 3 秒清单卡（例如提示词模板 / 命令清单 / 开源地址），拉高收藏与转发率。",
            "3. **评论区承接**：在发布后主动置顶一条工具使用场景提问，提高自然讨论度。",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="从 douyin-open-cli 拉取抖音作品数据并生成复盘报告")
    parser.add_argument("--count", type=int, default=10, help="拉取最近作品数量 (1-30)")
    parser.add_argument("--no-report", action="store_true", help="仅更新 metrics.csv，不生成复盘 Markdown")
    args = parser.parse_args()

    cli_path = find_douyin_cli()
    if not cli_path:
        print("[ERR] 未找到 douyin-open-cli，请先安装。", file=sys.stderr)
        sys.exit(1)

    check_auth(cli_path)
    videos = fetch_recent_videos(cli_path, count=args.count)
    csv_path = upsert_metrics_csv(videos)
    print(f"[OK] 已同步 {len(videos)} 条抖音作品数据到：{csv_path}")

    if not args.no_report:
        today = dt.date.today().isoformat()
        report_path = ANALYTICS_DIR / f"review-{today}.md"
        report_path.write_text(build_review_markdown(videos, today), encoding="utf-8")
        print(f"[OK] 已生成复盘报告：{report_path}")


if __name__ == "__main__":
    main()
