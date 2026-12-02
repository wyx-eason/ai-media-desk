"""Media Desk 本地可视化工作台服务（零第三方 Web 框架依赖，基于 Python 标准库）。

启动方式：
    python engine/dashboard_server.py
默认访问地址：
    http://localhost:8765
"""

from __future__ import annotations

import csv
import json
import mimetypes
import os
import re
import subprocess
import sys
from datetime import date
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import auto_edit, config, doctor, jianying_draft, remotion_edit

MEDIA_DIR = config.MEDIA_DIR
UI_HTML_PATH = config.UI_DIR / "dashboard.html"


def _parse_markdown_table(md_text: str) -> list[list[str]]:
    rows: list[list[str]] = []
    table_lines: list[str] = []
    in_table = False

    for raw_line in md_text.splitlines():
        line = raw_line.strip()
        if line.startswith("|") and line.endswith("|"):
            in_table = True
            table_lines.append(line)
        elif in_table:
            break

    if len(table_lines) < 2:
        return rows

    for line in table_lines[2:]:
        cells = [c.strip() for c in line.strip("|").split("|")]
        if any(cells):
            rows.append(cells)
    return rows


def load_ideas() -> list[dict[str, str]]:
    ideas_path = MEDIA_DIR / "ideas.md"
    if not ideas_path.is_file():
        return []
    rows = _parse_markdown_table(ideas_path.read_text(encoding="utf-8"))
    ideas: list[dict[str, str]] = []
    for cells in rows:
        while len(cells) < 7:
            cells.append("")
        ideas.append(
            {
                "id": cells[0],
                "title": cells[1],
                "format": cells[2],
                "angle": cells[3],
                "status": cells[4],
                "date": cells[5],
                "draft_link": cells[6],
            }
        )
    return ideas


def load_schedule() -> list[dict[str, str]]:
    sched_path = MEDIA_DIR / "schedule.md"
    if not sched_path.is_file():
        return []
    rows = _parse_markdown_table(sched_path.read_text(encoding="utf-8"))
    items: list[dict[str, str]] = []
    for cells in rows:
        while len(cells) < 8:
            cells.append("")
        items.append(
            {
                "date": cells[0],
                "weekday": cells[1],
                "platform": cells[2],
                "idea_id": cells[3],
                "title": cells[4],
                "format": cells[5],
                "status": cells[6],
                "notes": cells[7],
            }
        )
    return items


def load_drafts() -> list[dict[str, object]]:
    result: list[dict[str, object]] = []
    for folder in config.list_draft_folders():
        script_path = folder / "script.md"
        storyboard_path = folder / "storyboard.md"
        assets_dir = folder / "assets"
        assets: list[dict[str, str]] = []
        if assets_dir.is_dir():
            for asset in sorted(assets_dir.iterdir()):
                if asset.is_file() and asset.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".svg"}:
                    assets.append({"name": asset.name, "url": f"/media-assets/{folder.name}/{asset.name}"})

        videos: list[dict[str, str]] = []
        for vname, vlabel in (
            ("final_remotion.mp4", "动效直出成片 (final_remotion.mp4)"),
            ("jumpcut.mp4", "已切气口母带 (jumpcut.mp4)"),
            ("final.mp4", "快速粗剪成片 (final.mp4)"),
            ("preview.mp4", "免拍摄测试样片 (preview.mp4)"),
            ("raw.mp4", "原始口播素材 (raw.mp4)"),
        ):
            vp = folder / vname
            if vp.is_file():
                videos.append(
                    {
                        "name": vname,
                        "label": vlabel,
                        "url": f"/media-draft-file/{folder.name}/{vname}",
                    }
                )

        has_srt = (folder / "subtitles.srt").is_file()
        parts = folder.name.split("-")
        idea_id = f"{parts[0]}-{parts[1]}" if len(parts) >= 2 else folder.name

        result.append(
            {
                "slug": folder.name,
                "idea_id": idea_id,
                "script": script_path.read_text(encoding="utf-8") if script_path.is_file() else "",
                "storyboard": storyboard_path.read_text(encoding="utf-8") if storyboard_path.is_file() else "",
                "assets": assets,
                "videos": videos,
                "has_director_timeline": (folder / "remotion_props.json").is_file(),
                "srt_url": f"/media-draft-file/{folder.name}/subtitles.srt" if has_srt else "",
                "folder_path": str(folder.resolve()),
            }
        )
    return result


def load_styles() -> list[dict[str, str]]:
    styles_dir = MEDIA_DIR / "styles"
    if not styles_dir.is_dir():
        return []
    return [
        {"name": f.stem, "filename": f.name, "content": f.read_text(encoding="utf-8")}
        for f in sorted(styles_dir.glob("*.md"))
    ]


def load_metrics() -> list[dict[str, str]]:
    csv_path = MEDIA_DIR / "analytics" / "metrics.csv"
    if not csv_path.is_file():
        return []
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        return [dict(row) for row in reader if any(row.values())]


def append_idea(title: str, fmt: str, angle: str) -> dict[str, str]:
    config.ensure_workspace_initialized()
    ideas_path = MEDIA_DIR / "ideas.md"
    existing = load_ideas()
    next_num = len(existing) + 1
    for item in existing:
        m = re.match(r"IDEA-(\d+)", item.get("id", ""))
        if m:
            next_num = max(next_num, int(m.group(1)) + 1)

    idea_id = f"IDEA-{next_num:03d}"
    today_str = date.today().isoformat()
    new_row = f"| {idea_id} | {title} | {fmt} | {angle} | 💡 灵感中 | {today_str} | 待生成 |"

    text = ideas_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    insert_idx = len(lines)
    in_table = False
    for idx, line in enumerate(lines):
        if line.strip().startswith("|") and line.strip().endswith("|"):
            in_table = True
        elif in_table:
            insert_idx = idx
            break
    lines.insert(insert_idx, new_row)
    ideas_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"id": idea_id, "title": title, "status": "💡 灵感中", "date": today_str}


def update_idea_status(idea_id: str, new_status: str) -> bool:
    ideas_path = MEDIA_DIR / "ideas.md"
    if not ideas_path.is_file():
        return False
    lines = ideas_path.read_text(encoding="utf-8").splitlines()
    updated = False
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if len(cells) >= 5 and cells[0] == idea_id:
                cells[4] = new_status
                lines[idx] = "| " + " | ".join(cells) + " |"
                updated = True
                break
    if updated:
        ideas_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return updated


def append_schedule(
    plan_date: str,
    weekday: str,
    platform: str,
    idea_id: str,
    title: str,
    fmt: str,
    notes: str,
) -> None:
    config.ensure_workspace_initialized()
    sched_path = MEDIA_DIR / "schedule.md"
    row = f"| {plan_date} | {weekday} | {platform} | {idea_id} | {title} | {fmt} | 📅 已排期 | {notes} |"
    text = sched_path.read_text(encoding="utf-8").rstrip() + "\n" + row + "\n"
    sched_path.write_text(text, encoding="utf-8")
    if idea_id:
        update_idea_status(idea_id, "📅 已排期")


def append_metric(payload: dict[str, object]) -> None:
    config.ensure_workspace_initialized()
    csv_path = MEDIA_DIR / "analytics" / "metrics.csv"
    fieldnames = [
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
    file_exists = csv_path.is_file() and csv_path.stat().st_size > 0
    with csv_path.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        writer.writerow({k: payload.get(k, "") for k in fieldnames})


def _open_folder_native(target: Path) -> None:
    if config.IS_WINDOWS:
        subprocess.Popen(["explorer.exe", str(target)])
    elif config.IS_MACOS:
        subprocess.Popen(["open", str(target)])
    else:
        subprocess.Popen(["xdg-open", str(target)])


def _launch_jianying_native() -> dict[str, object]:
    exe = config.find_jianying_executable()
    if not exe:
        return {"ok": False, "error": "未自动检测到剪映安装路径，请手动打开你的剪辑软件。"}

    if config.IS_WINDOWS:
        import ctypes

        ctypes.windll.ole32.CoInitialize(None)
        try:
            rc = ctypes.windll.shell32.ShellExecuteW(None, "open", str(exe), None, None, 1)
        finally:
            ctypes.windll.ole32.CoUninitialize()
        return {"ok": True, "exe": str(exe), "rc": rc}

    if config.IS_MACOS:
        subprocess.Popen(["open", str(exe)])
        return {"ok": True, "exe": str(exe)}

    return {"ok": False, "error": "当前操作系统暂不支持自动启动剪映，请手动打开。"}


class DashboardHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return

    def _send_json(self, data: object, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path in {"/", "/index.html", "/dashboard"}:
            if not UI_HTML_PATH.is_file():
                self.send_error(HTTPStatus.NOT_FOUND, "ui/dashboard.html not found")
                return
            body = UI_HTML_PATH.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/api/workspace":
            config.ensure_workspace_initialized()
            jy_dir = config.find_default_jianying_drafts_dir()
            cfg = config.load_config()
            self._send_json(
                {
                    "ideas": load_ideas(),
                    "drafts": load_drafts(),
                    "schedule": load_schedule(),
                    "styles": load_styles(),
                    "metrics": load_metrics(),
                    "jianying_drafts_dir": str(jy_dir) if jy_dir else "",
                    "config": {
                        "whisper_model": cfg.get("whisper_model", "base"),
                        "hf_endpoint": cfg.get("hf_endpoint", "https://hf-mirror.com"),
                        "jianying_drafts_dir": cfg.get("jianying_drafts_dir", ""),
                    },
                }
            )
            return

        if path == "/api/doctor":
            self._send_json(doctor.run_diagnostics())
            return

        if path.startswith("/media-assets/"):
            parts = path[len("/media-assets/") :].split("/", 1)
            if len(parts) == 2:
                slug, filename = parts[0], parts[1]
                asset_path = (MEDIA_DIR / "drafts" / slug / "assets" / filename).resolve()
                drafts_root = (MEDIA_DIR / "drafts").resolve()
                if str(asset_path).startswith(str(drafts_root)) and asset_path.is_file():
                    mime, _ = mimetypes.guess_type(asset_path.name)
                    data = asset_path.read_bytes()
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", mime or "application/octet-stream")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
            self.send_error(HTTPStatus.NOT_FOUND, "Asset not found")
            return

        if path.startswith("/media-draft-file/"):
            parts = path[len("/media-draft-file/") :].split("/", 1)
            if len(parts) == 2:
                slug, filename = parts[0], parts[1]
                file_path = (MEDIA_DIR / "drafts" / slug / filename).resolve()
                drafts_root = (MEDIA_DIR / "drafts").resolve()
                if str(file_path).startswith(str(drafts_root)) and file_path.is_file():
                    mime, _ = mimetypes.guess_type(file_path.name)
                    data = file_path.read_bytes()
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", mime or "application/octet-stream")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
            self.send_error(HTTPStatus.NOT_FOUND, "Draft file not found")
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            self._send_json({"error": "请求格式无效"}, status=HTTPStatus.BAD_REQUEST)
            return

        if parsed.path == "/api/config":
            allowed = {"whisper_model", "hf_endpoint", "jianying_drafts_dir", "node_exe"}
            updates = {k: str(v).strip() for k, v in payload.items() if k in allowed}
            if updates.get("jianying_drafts_dir"):
                p = Path(updates["jianying_drafts_dir"]).expanduser()
                if config.is_windows_c_drive(p) and not config.load_config().get("allow_c_drive_drafts", False):
                    self._send_json(
                        {"ok": False, "error": "为避免占满系统盘，默认禁止将剪映草稿目录设为 C 盘，请选择 D/E 盘目录。"},
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return
            saved = config.save_config(updates)
            self._send_json({"ok": True, "config": saved})
            return

        if parsed.path == "/api/ideas":
            title = str(payload.get("title", "")).strip()
            if not title:
                self._send_json({"error": "灵感内容不能为空"}, status=HTTPStatus.BAD_REQUEST)
                return
            fmt = str(payload.get("format", "短视频口播（50s，竖屏 9:16）")).strip()
            angle = str(payload.get("angle", "痛点共鸣 + 实操演示")).strip()
            created = append_idea(title, fmt, angle)
            self._send_json({"ok": True, "idea": created})
            return

        if parsed.path == "/api/ideas/status":
            ok = update_idea_status(str(payload.get("id", "")).strip(), str(payload.get("status", "")).strip())
            self._send_json({"ok": ok})
            return

        if parsed.path == "/api/schedule":
            title = str(payload.get("title", "")).strip()
            if not title:
                self._send_json({"error": "请填写排期标题或选题"}, status=HTTPStatus.BAD_REQUEST)
                return
            append_schedule(
                plan_date=str(payload.get("date", date.today().isoformat())).strip(),
                weekday=str(payload.get("weekday", "周五")).strip(),
                platform=str(payload.get("platform", "抖音 / 小红书")).strip(),
                idea_id=str(payload.get("idea_id", "")).strip(),
                title=title,
                fmt=str(payload.get("format", "短视频口播")).strip(),
                notes=str(payload.get("notes", "晚上 20:00 发布")).strip(),
            )
            self._send_json({"ok": True})
            return

        if parsed.path == "/api/metrics":
            append_metric(payload)
            self._send_json({"ok": True})
            return

        if parsed.path == "/api/auto-edit":
            slug = str(payload.get("slug", "")).strip()
            mode = str(payload.get("mode", "preview")).strip()
            try:
                draft_dir = config.resolve_draft_dir(slug or None)
                out = auto_edit.auto_edit_raw_video(draft_dir) if mode == "raw" else auto_edit.build_preview_video(draft_dir)
                self._send_json({"ok": True, "output": out.name})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if parsed.path == "/api/remotion-edit":
            slug = str(payload.get("slug", "")).strip()
            source = str(payload.get("source", "raw.mp4")).strip() or "raw.mp4"
            model_size = str(payload.get("model", "")).strip() or None
            render_only = bool(payload.get("render_only", False))
            try:
                draft_dir = config.resolve_draft_dir(slug or None)
                if render_only and (draft_dir / "remotion_props.json").is_file():
                    props_path = draft_dir / "remotion_props.json"
                else:
                    props_path, _ = remotion_edit.prepare_remotion_project(
                        draft_dir, source_name=source, model_size=model_size
                    )
                out = remotion_edit.render_remotion(draft_dir, props_path)
                self._send_json({"ok": True, "output": out.name})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if parsed.path == "/api/remotion-studio":
            slug = str(payload.get("slug", "")).strip()
            source = str(payload.get("source", "raw.mp4")).strip() or "raw.mp4"
            try:
                draft_dir = config.resolve_draft_dir(slug or None)
                if not (draft_dir / "remotion_props.json").is_file():
                    if (draft_dir / source).is_file():
                        remotion_edit.prepare_remotion_project(draft_dir, source_name=source)
                    elif (draft_dir / "preview.mp4").is_file():
                        remotion_edit.prepare_remotion_project(draft_dir, source_name="preview.mp4")
                remotion_edit.launch_remotion_studio()
                self._send_json({"ok": True, "url": "http://localhost:3000"})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if parsed.path == "/api/open-folder":
            slug = str(payload.get("slug", "")).strip()
            try:
                target = config.resolve_draft_dir(slug or None).resolve()
                _open_folder_native(target)
                self._send_json({"ok": True, "path": str(target)})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.NOT_FOUND)
            return

        if parsed.path == "/api/export-jianying":
            slug = str(payload.get("slug", "")).strip()
            jy_root = str(payload.get("jy_root", "")).strip()
            try:
                draft_dir = config.resolve_draft_dir(slug or None)
                res = jianying_draft.generate_jianying_draft(draft_dir, custom_jy_root=jy_root or None)
                if jy_root and res.get("synced_to_jianying"):
                    config.save_config({"jianying_drafts_dir": jy_root})
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if parsed.path == "/api/open-jianying":
            self._send_json(_launch_jianying_native())
            return

        self._send_json({"error": "Unknown endpoint"}, status=HTTPStatus.NOT_FOUND)


def main() -> None:
    config.ensure_workspace_initialized()
    cfg = config.load_config()
    port = int(cfg.get("dashboard_port", 8765))
    server = ThreadingHTTPServer(("127.0.0.1", port), DashboardHandler)
    print(f"Media Desk 可视化工作台已启动：http://localhost:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
