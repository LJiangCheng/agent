## 1. Client 层 —— StreamChunk、chat_stream_with_tools、thinking 参数

- [ ] 1.1 在 `demo/src/client.py` 中新增 `StreamChunk` dataclass，包含 `content: str | None`、`reasoning_content: str | None`、`tool_call: dict | None` 三个字段
- [ ] 1.2 在 `QwenClient` 中新增 `chat_stream_with_tools(self, messages: list[dict], tools: list[dict], enable_thinking: bool = False)` 方法，构建携带 `tools`、`stream=true`、以及 `thinking` 字段的请求体
- [ ] 1.3 修改 `QwenClient.chat()` 签名，新增 `enable_thinking: bool = False` 参数，根据该参数动态设置请求体中的 `thinking` 字段（`{"type": "enabled"}` / `{"type": "disabled"}`）
- [ ] 1.4 实现 SSE 流中 tool_calls 的增量累积逻辑：维护 `{index: {id, function_name, function_arguments}}` 字典，当某 index 的 tool_call 收集完整时 yield `StreamChunk(tool_call=<complete_dict>)`
- [ ] 1.5 处理边界情况：`delta.tool_calls` 为空或 `None`、单个 SSE chunk 包含部分字段、多个 tool_calls 穿插返回
- [ ] 1.6 对累积完成的 tool_call 验证关键字段（`id`, `function.name`, `function.arguments`）的存在性，不完整则打印警告并跳过
- [ ] 1.7 扩展 `ChatResponse` dataclass，新增 `reasoning_content: str | None` 字段
- [ ] 1.8 修改 `chat()` 返回类型从 `str` 改为 `ChatResponse`，在响应解析中提取 `reasoning_content` 并填充到 `ChatResponse`

## 2. CLI 交互层 —— QWEN_AGENT_MODE + /think 命令 + 两分支 handle_turn

- [ ] 2.1 在 `demo/main.py` 的 `main()` 中移除 `QWEN_ENABLE_STREAMING` 和 `QWEN_ENABLE_TOOLS` 的读取及互斥检查（第 236-244 行），替换为 `QWEN_AGENT_MODE = os.getenv("QWEN_AGENT_MODE", "normal")`，仅接受 `"normal"` 或 `"agent"`，非法值按 `"normal"` 处理
- [ ] 2.2 新增 `enable_thinking = False` 局部变量，实现 `/think` 命令处理：无参数显示当前状态，`on`/`off` 切换并打印确认信息
- [ ] 2.3 更新 `print_welcome()` 签名和实现，展示当前模式（`normal` / `agent`）和思考模式状态（开启/关闭）
- [ ] 2.4 `handle_turn()` 签名改为接收 `mode: str` + `enable_thinking: bool`（替代 `enable_streaming` + `enable_tools`），内部拆为两分支：`normal` 走 `chat(messages, enable_thinking=...)` 返回 `ChatResponse`，解析 `content` 和 `reasoning_content` 分别打印；`agent` 走 `chat_stream_with_tools(messages, tools, enable_thinking=...)`
- [ ] 2.5 实现 agent 模式的流式消费循环：收到 `StreamChunk.tool_call` 时，暂停文本累积，打印 `[调用工具: <name> (<args>)]`，执行工具，将结果以 tool 角色追加到历史，裁剪消息列表后重新发起流式请求
- [ ] 2.6 实现 reasoning_content 展示逻辑：当 `enable_thinking=True` 且收到 `reasoning_content` chunk 时，以 `[思考] ` 前缀实时打印；reasoning_content 累积并在流结束后写入 chat history（当 `enable_thinking=False` 时 API 不返回 `reasoning_content`，无需处理）
- [ ] 2.7 实现文本延迟渲染：收到 `content` chunk 时累积到 `pending_content`，仅当流结束且本轮无 tool_calls 时才打印完整文本并写入历史；若出现 tool_calls，丢弃 `pending_content`
- [ ] 2.8 确保 `MAX_TOOL_ROUNDS` 在 agent 模式中同样生效，超限时回滚用户消息并提示

## 3. 集成与验证

- [ ] 3.1 手动测试：`QWEN_AGENT_MODE=agent`，发送"现在几点"验证工具调用+流式文本联动的完整流程
- [ ] 3.2 手动测试：`QWEN_AGENT_MODE=normal`（或不设置），确认原有 `chat()` 行为不受影响
- [ ] 3.3 手动测试：`QWEN_AGENT_MODE=agent`，发送"计算 123 + 456"验证 calculator 工具在流式模式下正常工作
- [ ] 3.4 手动测试：`QWEN_AGENT_MODE=agent`，发送需要多轮工具调用的问题（如"先告诉我当前时间，然后计算 3600 秒之后是什么时间"）验证 MAX_TOOL_ROUNDS 限制和连续工具调用行为
- [ ] 3.5 手动测试：在 agent 模式下执行 `/think on`，发送任意问题，验证 `[思考]` 前缀的 reasoning 实时展示
- [ ] 3.6 手动测试：在 agent 模式下执行 `/think off`，确认 reasoning 内容不显示但仍写入历史
- [ ] 3.7 手动测试：在 normal 模式下执行 `/think on`，发送问题验证 reasoning 在非流式场景下正常显示
- [ ] 3.8 更新 `.env.example`：移除 `QWEN_ENABLE_STREAMING` 和 `QWEN_ENABLE_TOOLS`，新增 `QWEN_AGENT_MODE=normal` 并附注释说明取值
