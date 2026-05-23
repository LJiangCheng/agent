## Context

当前 Agent 是一个基于内网 Qwen 模型服务的命令行对话工具，核心模块包括：
- `QwenClient`（`src/client.py`）：通过 HTTP POST 调用 OpenAI 兼容的 Chat Completions API，仅支持同步非流式调用。
- `ChatEngine`（`src/chat_engine.py`）：在内存中维护 `list[dict[str, str]]` 格式的消息列表，仅支持 `user` 和 `assistant` 角色。
- `main.py`：命令行入口，交互循环为阻塞式：发送请求 → 等待完整响应 → 一次性打印。

模型服务端点支持 OpenAI 格式，天然兼容 `stream=true` 以及 `tools` 字段。

## Goals / Non-Goals

**Goals:**
- 实现流式输出，让用户实时看到模型生成内容，降低等待感知。
- 实现工具调用闭环：模型声明调用 → Agent 执行工具 → 结果回传模型 → 模型继续生成最终回复。
- 保持现有非流式 `chat()` 的向后兼容性。
- 内置两个示例工具（获取当前时间、简单计算器），用于验证功能。

**Non-Goals:**
- 不引入异步框架（如 `asyncio`、`aiohttp`），保持代码简单。
- 不实现工具注册发现机制（不引入复杂的插件系统），工具在代码中显式定义。
- 不修改记忆持久化格式（MemoryManager 继续按 JSON 列表保存，工具消息以扩展字段兼容存储）。
- 不支持多轮工具调用中的并行工具调用（先支持串行，为后续扩展留接口）。

## Decisions

### 1. 流式基于 `requests` 的 `stream=True` + `iter_lines()`
- **理由**：项目已依赖 `requests`，无需引入 `httpx`、`openai` SDK 等新依赖。`requests` 的流式读取 SSE 格式简单可靠。
- **替代方案**：引入 `openai` Python SDK（太重，且内网环境可能无法 pip 安装）；引入 `httpx`（无显著优势）。

### 2. 工具调用消息格式遵循 OpenAI 规范
- **理由**：服务端点已是 OpenAI 兼容格式，遵循其 `tool_calls` / `tool` 角色规范可零适配成本。
- **格式**：
  - Assistant 消息带 `tool_calls: [{id, type, function: {name, arguments}}]`
  - Tool 结果消息：`{"role": "tool", "tool_call_id": "...", "content": "..."}`

### 3. ChatEngine 内部存储从 `list[dict[str, str]]` 放宽为 `list[dict]`
- **理由**：工具调用需要存储 `tool_calls` 和 `tool_call_id` 等非字符串字段。
- **影响**：类型提示变更，但 JSON 序列化/反序列化完全兼容，不影响 MemoryManager。

### 4. 流式和工具调用在主循环中通过配置开关启用
- **理由**：方便用户按需开启，降低回归风险。环境变量 `QWEN_ENABLE_STREAMING=true` 和 `QWEN_ENABLE_TOOLS=true` 控制。

### 5. 工具调用使用独立接口 `chat_with_tools()`，原 `chat()` 保持不变
- **理由**：`chat()` 当前返回 `str`，若改为返回结构化对象，所有调用方（包括 main.py 现有逻辑、潜在的外部脚本）都需要修改。新增 `chat_with_tools()` 返回一个包含 `content` 和 `tool_calls` 的 dataclass，职责边界清晰，零回归风险。
- **替代方案**：让 `chat()` 统一返回 dataclass（向后不兼容，需要改所有调用方）。

### 6. ChatEngine 新增 `add_assistant_message_with_tool_calls()`，Assistant 带 tool_calls 的消息必须完整存储
- **理由**：模型返回的 tool_calls 是后续请求的必要上下文，如果仅存储 tool 结果而漏掉 assistant 的 tool_calls 声明，下一次 API 调用会格式错误。必须支持存储 `"role": "assistant", "content": null, "tool_calls": [...]` 这种消息。

### 7. calculator 工具使用 `ast.parse` + 节点白名单实现安全求值
- **理由**：直接用 `eval()` 存在任意代码执行风险。只允许 `Expression`、`BinOp`、`UnaryOp`、`Num`、`Constant`、`Add`、`Sub`、`Mult`、`Div`、`Pow`、`USub`、`UAdd`、`Load`、`Paren` 等算术相关 AST 节点，拒绝一切 Name、Call、Attribute 等节点。
- **替代方案**：引入 `simpleeval` 库（增加外部依赖，内网环境可能不便安装）。

### 8. CLI 主循环抽离 `handle_turn()` 函数
- **理由**：工具调用循环（检测 tool_calls → 执行 → 回传 → 再请求，最多 5 轮）逻辑复杂，直接塞进 `while True` 会让主循环臃肿难读。抽离后主循环只负责输入读取和命令分发，单轮对话逻辑独立封装。

### 9. 关键代码须附带中文注释
- **理由**：Agent 项目面向中文开发者，清晰的中文注释能显著降低后续维护者理解成本，尤其是流式 SSE 解析、工具调用循环、AST 安全求值等非直观逻辑。
- **范围**：所有新增/修改的模块（`client.py`、`chat_engine.py`、`tools.py`、`main.py`）中，凡涉及状态转换、边界条件、异常分支、协议解析的位置，均须添加注释。

## Risks / Trade-offs

- **[Risk] 流式输出时无法提前捕获完整响应用于异常回滚** → **Mitigation**：流式生成器在内部拼接待完整内容，生成结束后由调用方追加到 ChatEngine；若中途异常，已打印内容不会写入历史，用户可重试。
- **[Risk] 工具调用循环可能被模型滥用（无限循环）** → **Mitigation**：设置最大工具调用轮次 `MAX_TOOL_ROUNDS=5`，超限则强制终止并提示用户。
- **[Risk] 流式 SSE 解析对不规范服务端的兼容性** → **Mitigation**：解析逻辑保守处理，忽略无法解析的行，以空字符串累积；异常时抛出 `QwenAPIError` 并附带原始数据片段。
- **[Risk] 流式打印过程中用户按 Ctrl+C 会导致程序崩溃且会话未保存** → **Mitigation**：在 `handle_turn()` 的流式打印循环外层包裹 `try/except KeyboardInterrupt`，捕获后优雅终止生成、提示用户、保持历史完整，不写入未完成的 assistant 消息。

## Migration Plan

无需数据迁移或部署步骤。本次变更纯代码层面：
1. 更新代码后，原有 `.env` 不添加新变量亦可运行（流式和工具默认关闭）。
2. 若需开启，在 `.env` 中添加 `QWEN_ENABLE_STREAMING=true` 和 `QWEN_ENABLE_TOOLS=true`。
3. 回滚：还原代码并删除新增环境变量即可。

## Open Questions

- 是否需要支持流式输出中的工具调用（即流式返回 `tool_calls`）？—— **决定**：第一阶段仅支持非流式模式下的工具调用，流式模式暂不支持工具调用，避免复杂度叠加。
