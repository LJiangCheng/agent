## Context

当前 Demo 项目使用 `QwenClient` 通过 OpenAI 兼容的 Chat Completions API 与本地 Qwen 模型服务通信。现需切换到 DeepSeek 云端 API，并支持在 CLI 对话中动态切换模型（flash / pro）。

DeepSeek API 的 base URL 为 `https://api.deepseek.com`，完全兼容 OpenAI Chat Completions 格式，因此现有 `chat()`、`chat_stream()`、`chat_with_tools()` 的实现无需修改请求/响应解析逻辑。

## Goals / Non-Goals

**Goals:**
- 将默认 API 端点从内网 Qwen 无缝切换为 DeepSeek 云端
- 支持 Bearer Token 认证（`Authorization: Bearer <api_key>`）
- CLI 中通过 `/model` 命令实时切换 `deepseek-v4-flash` 与 `deepseek-v4-pro`
- 保持现有环境变量命名体系（`QWEN_*` 前缀），避免大范围改名

**Non-Goals:**
- 不重命名 QwenClient 类（类名保留，避免牵连 main.py 中所有引用）
- 不引入第三方 OpenAI SDK（继续使用 `requests` 库）
- 不支持同时调用多个模型（单次对话只使用一个模型）

## Decisions

### 1. Base URL 格式：`https://api.deepseek.com`（不带 `/v1`）
DeepSeek 官方文档确认 base URL 为 `https://api.deepseek.com`，Chat Completions 端点路径为 `/chat/completions`，无需 `/v1` 版本前缀。现有代码中 `self.base_url + "/chat/completions"` 拼接方式保持不变。

**替代方案**: 使用 `https://api.deepseek.com/v1` 拼接，但经官方文档验证该路径无效（会 404）。选择不带 `/v1` 的方式。

### 2. API Key 传递：通过 `Authorization` 请求头
DeepSeek 采用标准 `Authorization: Bearer <api_key>` 认证，在所有 `_post()` 调用中统一携带此 header。

**替代方案**: 使用 DeepSeek 官方 SDK（需要新增依赖），但 `requests` 方案更轻量且已验证可用。选择直接加 header。

### 3. 模型列表定义：硬编码两个选项
`deepseek-v4-flash`（快速推理）和 `deepseek-v4-pro`（深度推理）是当前支持的模型。模型列表硬编码在 `QwenClient` 中作为 `SUPPORTED_MODELS` 常量，避免额外配置文件。

### 4. 模型切换实现：修改 client.model 属性 + CLI 命令
在 `QwenClient` 上暴露 `model` 实例属性（可读写），`main.py` 中 `/model` 命令直接修改 `client.model` 并显示当前生效模型。无需重新实例化客户端。

**替代方案**: 在 `/model` 命令中热替换整个 client 实例。这更"干净"但引入不必要的复杂性，且可能丢失 client 的状态配置（如 temperature）。选择直接修改属性。

### 5. 环境变量命名：保留 `QWEN_*` 前缀
虽然已切换到 DeepSeek，但变量名改为 `DEEPSEEK_*` 会破坏现有用户配置。保留 `QWEN_*` 前缀，仅修改默认值，实现最小侵入。

## Risks / Trade-offs

- **[Risk] API Key 泄露**：`QWEN_API_KEY` 写入 `.env.example` 模板文件，用户需自行创建 `.env` 并确保 `.gitignore` 包含 `.env`。→ 在 `.env.example` 中注释提醒用户使用独立的 `.env` 文件。
- **[Risk] DeepSeek 服务不可用**：本地 Qwen 不再作为 fallback。→ 错误提示中将 URL 展示给用户，方便排查。
- **[Trade-off] 类名 QwenClient 不再语义准确**：客户端现在连接 DeepSeek 而非 Qwen。但重命名类会扩散改动到所有引用处，收益不大。暂不重命名。

## Migration Plan

1. 用户更新 `.env` 文件，修改 `QWEN_BASE_URL`、`QWEN_MODEL_NAME`，新增 `QWEN_API_KEY`。
2. 运行 `python main.py`，客户端自动使用 DeepSeek 云端 API。
3. 回滚策略：将 `.env` 中的值恢复为原 Qwen 内网地址即可。
