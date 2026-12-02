"""Gemini API 生图与对话式修图模块（基于 Interactions API 与 Nano Banana 2.1）。

既可以作为 Python 模块导入到其他项目中使用，也可以直接作为命令行工具运行：
  - 文生图：python gemini_image.py generate "一只戴墨镜的橘猫在赛博朋克街头"
  - 参考图编辑：python gemini_image.py edit "把背景换成雪山日落" --images cat.png
  - 多轮对话修图：python gemini_image.py chat
"""

from __future__ import annotations

import argparse
import base64
import mimetypes
import os
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional

from dotenv import load_dotenv
from google import genai

DEFAULT_MODEL = "gemini-nano-banana-2.1"

AVAILABLE_MODELS = (
    "gemini-nano-banana-2.1",      # Nano Banana 2.1（默认：高效率生成与对话式编辑）
    "gemini-3-pro-image",          # Nano Banana Pro（高质量生成与编辑）
    "gemini-3.1-flash-lite-image", # Nano Banana 2 Lite（超快轻量生成）
)

VALID_ASPECT_RATIOS = (
    "1:1", "1:4", "1:8", "2:3", "3:2", "3:4",
    "4:1", "4:3", "4:5", "5:4", "8:1", "9:16", "16:9",
)

VALID_IMAGE_SIZES = ("1K", "2K", "4K")

MIME_TO_EXT = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
}


@dataclass
class ImageResult:
    """单次生图或编辑的返回结果。"""

    interaction_id: str
    output_path: Optional[Path]
    mime_type: Optional[str]
    text: Optional[str]


class GeminiImageGenerator:
    """封装 Gemini Interactions API 图像生成、参考图编辑与多轮对话修图能力。"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        default_model: str = DEFAULT_MODEL,
        output_dir: str | Path = "outputs",
    ) -> None:
        load_dotenv()
        resolved_key = api_key or os.getenv("GEMINI_API_KEY")
        if not resolved_key:
            raise ValueError(
                "未检测到 GEMINI_API_KEY。请在环境变量或 .env 文件中配置 GEMINI_API_KEY。"
            )
        self.client = genai.Client(api_key=resolved_key)
        self.default_model = default_model
        self.output_dir = Path(output_dir)

    def _build_response_format(
        self,
        aspect_ratio: Optional[str] = None,
        image_size: Optional[str] = None,
        mime_type: Optional[str] = None,
    ) -> Optional[dict[str, str]]:
        if not any((aspect_ratio, image_size, mime_type)):
            return None
        fmt: dict[str, str] = {"type": "image"}
        if aspect_ratio:
            fmt["aspect_ratio"] = aspect_ratio
        if image_size:
            fmt["image_size"] = image_size
        if mime_type:
            fmt["mime_type"] = mime_type
        return fmt

    def _save_output_image(
        self,
        interaction: object,
        output_path: Optional[str | Path] = None,
        prefix: str = "image",
    ) -> tuple[Optional[Path], Optional[str]]:
        output_image = getattr(interaction, "output_image", None)
        if not output_image or not getattr(output_image, "data", None):
            return None, None

        mime_type = getattr(output_image, "mime_type", None) or "image/png"
        ext = MIME_TO_EXT.get(mime_type, ".png")

        if output_path is not None:
            target = Path(output_path)
            target.parent.mkdir(parents=True, exist_ok=True)
        else:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            target = self.output_dir / f"{prefix}_{timestamp}{ext}"

        image_bytes = base64.b64decode(output_image.data)
        target.write_bytes(image_bytes)
        return target, mime_type

    def generate(
        self,
        prompt: str,
        *,
        model: Optional[str] = None,
        aspect_ratio: Optional[str] = None,
        image_size: Optional[str] = None,
        mime_type: Optional[str] = None,
        use_search: bool = False,
        output_path: Optional[str | Path] = None,
    ) -> ImageResult:
        """文生图（Text-to-Image）。"""
        kwargs: dict[str, object] = {
            "model": model or self.default_model,
            "input": prompt,
        }
        response_format = self._build_response_format(aspect_ratio, image_size, mime_type)
        if response_format:
            kwargs["response_format"] = response_format
        if use_search:
            kwargs["tools"] = [{"type": "google_search"}]

        interaction = self.client.interactions.create(**kwargs)
        saved_path, saved_mime = self._save_output_image(
            interaction, output_path=output_path, prefix="gen"
        )
        return ImageResult(
            interaction_id=interaction.id,
            output_path=saved_path,
            mime_type=saved_mime,
            text=getattr(interaction, "output_text", None),
        )

    def edit_with_images(
        self,
        prompt: str,
        image_paths: Iterable[str | Path],
        *,
        model: Optional[str] = None,
        aspect_ratio: Optional[str] = None,
        image_size: Optional[str] = None,
        mime_type: Optional[str] = None,
        use_search: bool = False,
        output_path: Optional[str | Path] = None,
    ) -> ImageResult:
        """图生图 / 多参考图融合编辑（Nano Banana 2.1 最多支持 14 张参考图）。"""
        content_blocks: list[dict[str, str]] = [{"type": "text", "text": prompt}]
        paths = [Path(p) for p in image_paths]
        if not paths:
            raise ValueError("请至少提供一张参考图片路径。")

        for img_path in paths:
            if not img_path.is_file():
                raise FileNotFoundError(f"找不到参考图片：{img_path}")
            guessed_mime, _ = mimetypes.guess_type(img_path.name)
            img_mime = guessed_mime or "image/png"
            b64_data = base64.b64encode(img_path.read_bytes()).decode("utf-8")
            content_blocks.append(
                {
                    "type": "image",
                    "data": b64_data,
                    "mime_type": img_mime,
                }
            )

        kwargs: dict[str, object] = {
            "model": model or self.default_model,
            "input": content_blocks,
        }
        response_format = self._build_response_format(aspect_ratio, image_size, mime_type)
        if response_format:
            kwargs["response_format"] = response_format
        if use_search:
            kwargs["tools"] = [{"type": "google_search"}]

        interaction = self.client.interactions.create(**kwargs)
        saved_path, saved_mime = self._save_output_image(
            interaction, output_path=output_path, prefix="edit"
        )
        return ImageResult(
            interaction_id=interaction.id,
            output_path=saved_path,
            mime_type=saved_mime,
            text=getattr(interaction, "output_text", None),
        )

    def follow_up_edit(
        self,
        prompt: str,
        previous_interaction_id: str,
        *,
        model: Optional[str] = None,
        aspect_ratio: Optional[str] = None,
        image_size: Optional[str] = None,
        mime_type: Optional[str] = None,
        use_search: bool = False,
        output_path: Optional[str | Path] = None,
    ) -> ImageResult:
        """基于 previous_interaction_id 的多轮对话式修图。"""
        kwargs: dict[str, object] = {
            "model": model or self.default_model,
            "input": prompt,
            "previous_interaction_id": previous_interaction_id,
        }
        response_format = self._build_response_format(aspect_ratio, image_size, mime_type)
        if response_format:
            kwargs["response_format"] = response_format
        if use_search:
            kwargs["tools"] = [{"type": "google_search"}]

        interaction = self.client.interactions.create(**kwargs)
        saved_path, saved_mime = self._save_output_image(
            interaction, output_path=output_path, prefix="turn"
        )
        return ImageResult(
            interaction_id=interaction.id,
            output_path=saved_path,
            mime_type=saved_mime,
            text=getattr(interaction, "output_text", None),
        )


def _add_common_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        choices=AVAILABLE_MODELS,
        help=f"使用的生图模型（默认：{DEFAULT_MODEL}）",
    )
    parser.add_argument(
        "--aspect-ratio",
        choices=VALID_ASPECT_RATIOS,
        default=None,
        help="输出图片宽高比（例如 1:1、16:9、9:16）",
    )
    parser.add_argument(
        "--image-size",
        choices=VALID_IMAGE_SIZES,
        default=None,
        help="输出分辨率档位（1K / 2K / 4K）",
    )
    parser.add_argument(
        "--mime-type",
        choices=("image/png", "image/jpeg", "image/webp"),
        default=None,
        help="输出图片格式",
    )
    parser.add_argument(
        "--search",
        action="store_true",
        help="启用 Google Search 联网参考（适用于实时信息、地标、海报等场景）",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="输出文件路径（不指定则自动保存到 outputs/ 目录）",
    )


def _print_result(result: ImageResult) -> None:
    print(f"Interaction ID: {result.interaction_id}")
    if result.output_path:
        print(f"图片已保存至: {result.output_path} ({result.mime_type})")
    else:
        print("本次响应未包含图片数据。")
    if result.text:
        print(f"模型说明: {result.text}")


def _run_chat_loop(generator: GeminiImageGenerator, args: argparse.Namespace) -> None:
    print("进入 Gemini 多轮对话生图模式（输入 exit / quit 退出，输入 /reset 开启新会话）。")
    previous_id: Optional[str] = None
    turn = 0

    while True:
        try:
            prompt = input("\n你 > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n已退出。")
            break

        if not prompt:
            continue
        if prompt.lower() in {"exit", "quit"}:
            print("已退出。")
            break
        if prompt == "/reset":
            previous_id = None
            turn = 0
            print("已重置对话上下文。")
            continue

        turn += 1
        print("正在生成，请稍候...")
        if previous_id is None:
            result = generator.generate(
                prompt,
                model=args.model,
                aspect_ratio=args.aspect_ratio,
                image_size=args.image_size,
                mime_type=args.mime_type,
                use_search=args.search,
            )
        else:
            result = generator.follow_up_edit(
                prompt,
                previous_interaction_id=previous_id,
                model=args.model,
                aspect_ratio=args.aspect_ratio,
                image_size=args.image_size,
                mime_type=args.mime_type,
                use_search=args.search,
            )

        previous_id = result.interaction_id
        print(f"\n[第 {turn} 轮]")
        _print_result(result)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Gemini API 生图与对话式修图工具（基于 Nano Banana 2.1）"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # 1. 文生图
    p_gen = subparsers.add_parser("generate", help="根据文本提示词生成图片")
    p_gen.add_argument("prompt", help="生图提示词")
    _add_common_options(p_gen)

    # 2. 参考图编辑
    p_edit = subparsers.add_parser("edit", help="基于一张或多张参考图进行编辑或融合")
    p_edit.add_argument("prompt", help="编辑指令")
    p_edit.add_argument(
        "--images",
        nargs="+",
        required=True,
        help="一张或多张参考图片路径",
    )
    _add_common_options(p_edit)

    # 3. 多轮对话修图
    p_chat = subparsers.add_parser("chat", help="进入交互式多轮对话生图/修图模式")
    _add_common_options(p_chat)

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        generator = GeminiImageGenerator(default_model=args.model)
    except ValueError as exc:
        print(f"配置错误: {exc}", file=sys.stderr)
        return 1

    if args.command == "generate":
        result = generator.generate(
            args.prompt,
            model=args.model,
            aspect_ratio=args.aspect_ratio,
            image_size=args.image_size,
            mime_type=args.mime_type,
            use_search=args.search,
            output_path=args.out,
        )
        _print_result(result)
    elif args.command == "edit":
        result = generator.edit_with_images(
            args.prompt,
            image_paths=args.images,
            model=args.model,
            aspect_ratio=args.aspect_ratio,
            image_size=args.image_size,
            mime_type=args.mime_type,
            use_search=args.search,
            output_path=args.out,
        )
        _print_result(result)
    elif args.command == "chat":
        _run_chat_loop(generator, args)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
