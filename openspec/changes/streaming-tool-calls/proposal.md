## Why

当前项目支持流式输出和工具调用两个独立功能，但它们被设计为互斥——用户只能在"开启流式输出（纯文本对话，无工具调用）"和"开启工具调用（非流式，一次性返回）"之间二选一。这导致体验割裂：在需要工具调用的场景下，用户看到一个漫长的等待后整段回复才一次性出现；而在流式场景下，模型无法利用工具获取实时信息（如当前时间）。让流式输出和工具调用协同工作是现代 LLM Agent 的核心能力，DeepSeek API 的 OpenAI 兼容流式格式已原生支持在 SSE chunk 中返回 tool_calls 增量，本项目应当消除此限制。

## What Changes

- **BREAKING**: 移除 `QWEN_ENABLE_STREAMING` 和 `QWEN_ENABLE_TOOLS` 两个独立的 bool 环境变量，合并为单一 `QWEN_AGENT_MODE` 变量，取值为 `"normal"`（默认，纯文本对话）或 `"agent"`（流式输出 + 工具调用协同工作）
- `QwenClient` 新增 `chat_stream_with_tools()` 方法：在流式 SSE 解析中同时提取 `delta.content`（文本增量）和 `delta.tool_calls`（工具调用增量），产出统一的 `StreamChunk` 结构
- `handle_turn()` 重构为两条路径：`normal` 模式走 `chat()`，`agent` 模式走统一的"流式 + 工具调用"循环（流式渲染文本 → 检测到 tool_calls → 执行工具 → 回传结果并以流式方式继续生成）
- CLI 输出新增工具调用中间状态提示（如"[调用工具: calculator (1+2)]"）
- CLI 新增 `/think` 命令，动态开启/关闭模型的思考模式（thinking），开启时实时展示思考链（reasoning_content）

## Capabilities

### New Capabilities
- `streaming-tool-calls`: 在流式 SSE 响应中解析并处理 tool_calls 增量，支持流式文本渲染与工具调用协同工作
- `thinking-mode-toggle`: 通过 `/think` 命令动态控制模型的思考模式（thinking），开启后实时展示思考链（reasoning_content）

### Modified Capabilities
- `streaming-output`: 流式输出路径不再局限于纯文本对话，新增对 tool_calls delta 的解析和事件产出能力
- `tool-calling`: 工具调用回路扩展为支持流式模式：首次请求使用流式接口，在流式 chunk 中检测 tool_calls 并执行，后续补充请求（携带工具结果）也使用流式接口

## Impact

- **文件改动**: `demo/src/client.py`（新增 `chat_stream_with_tools()` 方法，`ChatResponse` 扩展 `reasoning_content` 字段，`chat()` 返回类型从 `str` 改为 `ChatResponse`，`chat()`/`chat_stream_with_tools()` 支持 `enable_thinking` 参数控制 thinking 字段）、`demo/main.py`（替换两个 bool 开关为单一的 `QWEN_AGENT_MODE`，重构 `handle_turn` 为两分支结构，新增 `/think` 命令，normal 模式解析 `ChatResponse` 展示 reasoning）、`demo/src/chat_engine.py`（无需改动，现有接口兼容）
- **API 变更**: `QwenClient` 新增 `StreamChunk` dataclass 和 `chat_stream_with_tools()` 方法；`chat_stream()` 和 `chat_with_tools()` 保留不动；`ChatResponse` 扩展 `reasoning_content: str | None` 字段，`chat()` 返回类型从 `str` 改为 `ChatResponse` 以支持思考模式；新增 `chat()` 和 `chat_stream_with_tools()` 的 `enable_thinking: bool = False` 参数
- **环境变量**: **BREAKING** — `QWEN_ENABLE_STREAMING` 和 `QWEN_ENABLE_TOOLS` 移除，替换为 `QWEN_AGENT_MODE=normal|agent`（默认 `normal`）
- **新命令**: `/think` 查看当前思考模式状态；`/think on` 开启；`/think off` 关闭（默认关闭）
- **向后兼容**: 无。旧的独立开关不再支持，需迁移到新变量
