## Why

当前 Agent 后端使用本地部署的 Qwen 模型服务（内网地址 192.168.2.241:8888），受限于本地算力、网络可达性和模型版本固定等问题。切换到 DeepSeek 云端 API 可以获得更强大的模型能力（deepseek-v4-flash / deepseek-v4-pro）、更高的可用性，并支持在对话中动态切换模型以适应不同场景（快速回复 vs 深度推理）。

## What Changes

- **QwenClient 配置迁移**：默认 `base_url` 从 `http://192.168.2.241:8888/v1` 切换为 `https://api.deepseek.com`，默认 `model` 切换为 `deepseek-v4-flash`。
- **API Key 认证**：QwenClient 新增 `api_key` 参数，在请求头中加入 `Authorization: Bearer <api_key>`，用于 DeepSeek API 身份认证。
- **动态模型切换**：CLI 新增 `/model` 命令，用户可在对话中随时在 `deepseek-v4-flash` 和 `deepseek-v4-pro` 之间切换，无需重启程序。
- **环境变量更新**：`.env.example` 新增 `QWEN_API_KEY`，更新 `QWEN_BASE_URL` 和 `QWEN_MODEL_NAME` 为 DeepSeek 配置。
- **流式与工具调用兼容**：DeepSeek API 完全兼容 OpenAI Chat Completions 格式，现有的 `chat_stream()` 和 `chat_with_tools()` 无需修改即可继续工作。

## Capabilities

### New Capabilities
- `dynamic-model-switching`: 在 CLI 对话中通过 `/model` 命令动态切换模型（deepseek-v4-flash ↔ deepseek-v4-pro）
- `deepseek-api-integration`: 对接 DeepSeek 云端 API（base_url + api_key 认证）

### Modified Capabilities
- `streaming-output`: 底层 API 端点变更，流式输出行为不变，无需 spec 级变更（仅实现层调整）
- `tool-calling`: 底层 API 端点变更，工具调用行为不变，无需 spec 级变更（仅实现层调整）

## Impact

- **client.py**：默认 `base_url`、`model` 变更；新增 `api_key` 属性；`_post()` 增加 `Authorization` 请求头。
- **main.py**：交互循环中新增 `/model` 命令处理逻辑；QwenClient 实例化时需支持传入初始化模型名，并暴露 `model` 的读写接口以支持运行时切换。
- **.env.example**：更新默认配置值，新增 `QWEN_API_KEY`。
- **向后兼容**：现有环境变量名称保持 `QWEN_*` 前缀不变；`chat()` / `chat_stream()` / `chat_with_tools()` 签名和行为不变。仅默认目标服务从内网 Qwen 变为 DeepSeek 云端。
