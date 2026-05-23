## Why

当前 Agent 采用"请求-等待-返回"的阻塞式交互模式，用户必须等到模型生成完整回复后才能看到内容，体验较差。同时 Agent 不具备与外部世界交互的能力（如查询天气、执行计算、调用 API），限制了其解决复杂问题的潜力。为了提升交互体验并扩展 Agent 的能力边界，需要引入流式输出和工具调用两大核心能力。

## What Changes

- **QwenClient 支持流式输出**：新增 `chat_stream()` 方法，通过 SSE 逐字返回模型生成的内容，降低用户等待感知。
- **QwenClient 支持工具调用**：新增 `chat_with_tools()` 方法，接收 `tools` 参数，处理模型返回的 `tool_calls`，并允许将工具执行结果以 `tool` 角色消息回传；原有 `chat()` 保持纯字符串返回不变。
- **ChatEngine 扩展消息类型**：支持 `assistant` 消息携带 `tool_calls`，以及 `tool` 角色消息（工具执行结果），兼容 OpenAI 工具调用消息格式。
- **交互层支持流式打印**：`main.py` 的交互循环集成流式输出，实现打字机效果；新增工具调用示例（内置 `get_current_time` 和 `calculator` 工具）。
- **配置扩展**：`.env.example` 新增 `QWEN_ENABLE_STREAMING`、`QWEN_ENABLE_TOOLS` 等开关配置。
- **代码可读性**：所有新增/修改的关键代码须附带清晰的中文注释，方便后续阅读和维护。

## Capabilities

### New Capabilities
- `streaming-output`: 流式响应生成与逐字输出展示
- `tool-calling`: 模型工具调用声明、执行与结果回传闭环

### Modified Capabilities
- （无现有 spec 需要修改，此项目尚未建立 openspec/specs/ 目录）

## Impact

- **API 格式**：流式需兼容 OpenAI Chat Completions `stream=true` 格式，工具调用需兼容 `tools` / `tool_calls` / `tool` 字段。
- **消息格式**：ChatEngine 内部消息列表从 `list[dict[str, str]]` 扩展为 `list[dict]`，以容纳 `tool_calls` 和 `tool_call_id` 等字段。
- **依赖**：无需新增第三方依赖，流式基于 `requests` 的 `stream=True` + `iter_lines()` 实现。
- **向后兼容**：`chat()` 保持原有签名和纯字符串返回行为不变；工具调用通过新增的 `chat_with_tools()` 进行；流式通过新增的 `chat_stream()` 进行。现有代码无需修改即可继续运行。
