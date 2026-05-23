## 1. 扩展 ChatEngine 消息模型

- [x] 1.1 将 `ChatEngine` 内部类型从 `list[dict[str, str]]` 放宽为 `list[dict]`
- [x] 1.2 新增 `add_tool_message(tool_call_id, content)` 方法，生成 `{"role": "tool", "tool_call_id": ..., "content": ...}` 消息
- [x] 1.3 新增 `add_assistant_message_with_tool_calls(tool_calls, content=None)` 方法，生成带 `tool_calls` 的 assistant 消息
- [x] 1.4 更新 `MemoryManager` 所有 `list[dict[str, str]]` 类型签名为 `list[dict]`，与 ChatEngine 保持一致
- [x] 1.5 验证历史消息序列化/反序列化仍兼容现有 JSON 存储格式（json.dump/load 天然支持 dict 内任意类型，无需改动）

## 2. QwenClient 支持流式输出

- [x] 2.1 新增 `chat_stream(messages)` 方法，请求体设置 `stream: true`
- [x] 2.2 使用 `requests.post(..., stream=True)` 和 `iter_lines()` 读取 SSE
- [x] 2.3 解析 `data:` 行，提取 `choices[0].delta.content`，跳过 `data: [DONE]`
- [x] 2.4 流式过程中捕获网络异常并抛出 `QwenConnectionError`
- [x] 2.5 流式遇到非 2xx 状态码时抛出 `QwenAPIError`

## 3. QwenClient 支持工具调用

- [x] 3.1 新建 `ChatResponse` dataclass，包含 `content: str | None` 和 `tool_calls: list[dict] | None`
- [x] 3.2 新增 `chat_with_tools(messages, tools)` 方法，请求体包含 `tools` 字段并设置 `tool_choice: "auto"`
- [x] 3.3 解析响应中的 `choices[0].message.content` 和 `choices[0].message.tool_calls`
- [x] 3.4 `chat_with_tools()` 始终返回 `ChatResponse`；无 `tool_calls` 时 `tool_calls` 为 `None`
- [x] 3.5 保持原有 `chat(messages)` 签名和纯字符串返回行为不变（向后兼容）

## 4. 内置工具实现

- [x] 4.1 新建 `src/tools.py`，定义 `BUILTIN_TOOLS` 列表（OpenAI function schema 格式）
- [x] 4.2 实现 `get_current_time()`：返回当前本地时间 ISO-8601 字符串
- [x] 4.3 实现 `calculator(expression: str)`：使用 `ast.parse` + 节点白名单安全求值算术表达式，返回结果或错误描述
- [x] 4.4 实现 `execute_tool(name, arguments)` 分发函数，支持按名称调用并捕获异常
- [x] 4.5 明确拒绝 `eval()`，calculator 的白名单仅包含 `Expression`、`BinOp`、`UnaryOp`、`Constant`、`Num`、`Add`、`Sub`、`Mult`、`Div`、`Pow`、`USub`、`UAdd`、`Load`

## 5. 改造 CLI 交互循环

- [x] 5.1 在 `main.py` 中读取 `QWEN_ENABLE_STREAMING` 和 `QWEN_ENABLE_TOOLS` 环境变量
- [x] 5.2 抽离 `handle_turn(client, chat_engine, user_input, max_history, enable_streaming, enable_tools)` 函数，封装单轮完整对话逻辑
- [x] 5.3 流式模式下调用 `chat_stream()`，逐 chunk 打印（`print(chunk, end="", flush=True)`），外层包裹 `try/except KeyboardInterrupt`：中断时提示用户、不将未完成内容写入历史
- [x] 5.4 非流式模式下，若工具调用开启，调用 `chat_with_tools()` 并传入 `BUILTIN_TOOLS`
- [x] 5.5 实现工具调用循环：检测 `tool_calls` → 执行工具 → `add_tool_message()` → 再次请求模型（最多 `MAX_TOOL_ROUNDS=5` 轮）
- [x] 5.6 工具调用循环中，每轮先添加 assistant 的 `tool_calls` 消息到历史（`add_assistant_message_with_tool_calls`），再添加 tool 结果消息
- [x] 5.7 工具调用超限或异常时输出友好提示，并回滚本次用户消息（`chat_engine.messages.pop()`）

## 6. 代码注释与可读性

- [x] 6.1 `client.py`：为 `chat_stream()` 的 SSE 解析循环、`chat_with_tools()` 的响应解析分支添加注释
- [x] 6.2 `chat_engine.py`：为新增的 `add_tool_message()`、`add_assistant_message_with_tool_calls()` 添加注释，说明 OpenAI 消息格式要求
- [x] 6.3 `tools.py`：为 `calculator()` 的 AST 白名单逻辑、`execute_tool()` 的分发逻辑添加注释
- [x] 6.4 `main.py`：为 `handle_turn()` 的流式打印、工具调用循环、异常回滚逻辑添加注释

## 7. 配置与文档更新

- [x] 7.1 在 `.env.example` 中新增 `QWEN_ENABLE_STREAMING` 和 `QWEN_ENABLE_TOOLS` 示例
- [x] 7.2 在 `README.md` 中补充流式输出和工具调用的使用说明与命令示例
