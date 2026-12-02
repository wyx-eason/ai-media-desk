# 可选增强工具：独立 API 生图脚本 (`extras/gemini_image.py`)

> **先说结论：绝大多数用户完全不需要配置 API Key，也不需要用到本目录。**

## 推荐方式（零配置、零 API 费用）

直接用你当前使用的 AI 助手**自带的生图 / 多模态能力**即可生成封面图、B-roll 配图与黑白线稿分镜图，例如：
- **Antigravity**（内置生图子代理）
- **豆包 / 扣子**（内置图像生成）
- **Codex / ChatGPT / Kimi / 其他支持生图工具的 Agent**

只需在对话中照常发送创作指令，Agent 会直接调用自身生图能力，无需额外申请密钥。

## 什么时候需要本目录下的脚本？

仅当你使用的纯文本客户端没有内置生图能力、或者你想在本地批量通过命令行调用 Gemini 生图模型时，才需要配置：

1. 安装可选依赖：
   ```bash
   pip install google-genai>=3.5.0 python-dotenv>=1.0.0
   ```
2. 复制 `extras/.env.example` 为 `.env`，填入你在 Google AI Studio 申请的 `GEMINI_API_KEY`。
3. 运行命令：
   ```bash
   python extras/gemini_image.py generate "自然光木质书桌，简约生活感竖屏封面，上方留白" --aspect-ratio 9:16
   ```
