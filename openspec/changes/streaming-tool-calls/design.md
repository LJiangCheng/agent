## Context

当前项目有两条独立的对话路径：流式输出路径（`chat_stream`）和工具调用路径（`chat_with_tools`），两者在 `handle_turn()` 中通过互斥检查 (`enable_streaming && enable_tools`) 强制二选一。DeepSeek API 的 OpenAI 兼容流式格式已原生支持在 SSE chunk 中返回 `delta.tool_calls`，但项目尚未利用此能力。

核心挑战在于：
1. SSE 流式响应中 `tool_calls` 是增量返回的（分片），需要在客户端拼接完整的 tool_calls 对象
2. 流式过程中出现 tool_calls 时，需中断文本渲染、执行工具、回传结果并以流式方式继续生成
3. 用户体验需要在"流式打字机效果"和"工具调用中间状态提示"之间平滑过渡

## Goals / Non-Goals

**Goals:**
- 在一个统一的流式+工具调用路径中同时支持文本增量渲染和 tool_calls 检测与执行
- 用户感知接近纯流式模式：文本逐字显示，工具调用以状态提示形式穿插
- 用单一环境变量 `QWEN_AGENT_MODE` 控制模式切换，消除两个独立 bool 开关的配置心智负担
- 通过 `/think` 命令动态控制 DeepSeek 思考模式，开启时实时展示 reasoning_content
- `MAX_TOOL_ROUNDS` 限制在 agent 模式中同样生效
- 普通模式（`normal`）保持现有 `chat()` 行为不变

**Non-Goals:**
- 不支持并行工具调用（`chat_stream` 中同时出现多个 tool_calls 是串行执行的，与当前工具调用路径行为一致）
- 不修改工具定义格式或 `execute_tool` 内部逻辑
- 不改变 `ChatEngine` 的消息存储结构
- 不保留旧的 `QWEN_ENABLE_STREAMING` / `QWEN_ENABLE_TOOLS` 独立开关作为兼容

## Decisions

### 1. 新增 `StreamChunk` dataclass 替代 `chat_stream` 的 `(content, reasoning)` 元组

- **理由**：当前 `chat_stream` 通过 `yield (content_chunk, reasoning_chunk)` 返回，无法表达 tool_calls 增量。引入 `StreamChunk` 结构（含 content、reasoning_content、tool_call）统一承载所有流式事件类型。
- **替代方案**：直接在现有 `chat_stream` 中新增 yield 类型（混合 str 和 dict），但这会破坏类型安全且调用方需要做 `isinstance` 判断。

### 2. 新增 `chat_stream_with_tools()` 方法，保留 `chat_stream()` 和 `chat_with_tools()` 不动

- **理由**：
  - `chat_stream_with_tools()` 需要携带 `tools` 参数并使用 `StreamChunk` 作为返回类型，语义上是一条独立的 API 路径
  - 保留 `chat_stream()` 和 `chat_with_tools()` 不动（只在 client 层存在），降低 client 层测试和验证的工作量
  - CLI 层仅使用 `chat()` 和 `chat_stream_with_tools()`，旧方法虽然保留但不再被调用
- **替代方案**：给 `chat_stream()` 加可选 `tools` 参数，但会引入 `Optional` 和条件分支，增加调用方心智负担。

### 3. 流式 tool_calls 累积策略：客户端逐 chunk 拼接

- **理由**：OpenAI 流式格式中，tool_calls delta 按 index 分片返回——同一 tool_call 的 `function.name` 可能在第一个 chunk、`function.arguments` 在后续 chunk 中逐步追加。客户端需要维护一个 `{index: accumulated_tool_call}` 字典，当某 tool_call 收集完整（遇到下一个不同 index 或流结束）时产出一个 `StreamChunk` 携带该 tool_call 的完整信息。
- **替代方案**：不累积，每收到一个 delta 就 yield，由调用方拼接。这会迫使 `handle_turn()` 承担本应由 client 层处理的 ACM 逻辑。

### 4. `handle_turn()` 简化为两分支：`normal` / `agent`

- **理由**：用 `QWEN_AGENT_MODE` 替代两个独立 bool 后，模式从四种组合（00/01/10/11）简化为两种（`normal` / `agent`）：
  - `normal`：走 `chat()`，一次性返回纯文本
  - `agent`：走 `chat_stream_with_tools()`，流式渲染 + 工具调用闭环
- **替代方案**：保留旧的三分支（流式/工具/普通），但违反"合并开关、不向后兼容"的设计目标，且代码冗余。

### 5. CLI UX：工具调用时显示 `[调用工具: <name> (<args>)]`

- **理由**：在流式输出中穿插工具调用提示，让用户感知到"Agent 正在查找/计算信息"，而不是看到文本突然停顿。工具执行完毕后，流式文本无缝继续。
- **替代方案**：静默执行工具（不回显）。虽然更简洁，但用户对"Agent 为什么停顿"感到困惑。

### 6. 流式文本在 tool_calls 出现时的处理策略：先累积不渲染

- **理由**：DeepSeek 在需要调用工具时，可能先输出少量文本再返回 tool_calls（如 "I'll calculate that for you." 然后 tool_calls）。这段文本不应立即打印，因为模型在获取工具结果后可能给出完全不同的回复。策略：收到 `content` chunk 时只累积到 `pending_content`，仅当确认本轮流结束且无 tool_calls 时才打印全部内容。若出现 tool_calls，丢弃 `pending_content`。
- **替代方案**：直接打印所有 content chunk，然后在中间插入工具调用提示。但这可能导致输出混乱（如打印了一段被后续回合否定的文本）。

### 7. 思考模式通过 `/think` 命令动态切换，默认关闭

- **理由**：
  - DeepSeek V4 支持 thinking 模式，可让模型先进行内部推理再输出，提升复杂问题的回答质量
  - 思考链对用户有透明度价值，但并非所有场景都需要（会增加 token 消耗和延迟），因此默认关闭
  - 通过 CLI 命令 `/think on|off` 动态切换，无需重启，灵活度高于环境变量
  - reasoning_content 在 `StreamChunk` 中以独立字段承载，CLI 打印时用 `[思考]` 前缀区分于正文
- **替代方案**：用环境变量控制（如 `QWEN_ENABLE_THINKING`）而非命令。缺点是运行中无法动态切换，且又增加了一个开关。命令方式更符合交互式 CLI 的使用习惯。
- **实现要点**：
  - `QwenClient.chat()` 和 `chat_stream_with_tools()` 新增 `enable_thinking: bool = False` 参数，控制请求体中的 `thinking` 字段（`{"type": "enabled"}` vs `{"type": "disabled"}`）
  - `handle_turn()` 将当前 thinking 状态传入 client 方法
  - CLI 在打印 reasoning_content 时以 `[思考]` 开头，与正文视觉分离

### 8. `ChatResponse` 扩展 `reasoning_content` 字段，`chat()` 返回类型改为 `ChatResponse`

- **理由**：
  - 当前 `chat()` 返回 `str`，无法承载 `reasoning_content`，导致 normal 模式下的思考模式功能无法实现
  - `ChatResponse` 已是 `chat_with_tools()` 的返回类型，扩展后保持 client API 的一致性
  - `ChatResponse` 新增 `reasoning_content: str | None` 字段，`chat()` 解析响应时提取 `reasoning_content` 并填充
- **影响**：`handle_turn()` 中 normal 路径需从 `ChatResponse` 对象提取 `content` 和 `reasoning_content`，而非直接使用 `str`
- **替代方案**：让 `chat()` 返回元组 `(content, reasoning_content)`，但与 `chat_with_tools()` 的返回类型风格不一致

## Risks / Trade-offs

- **[Risk] DeepSeek API 流式 tool_calls 格式与标准 OpenAI 行为存在差异** → **Mitigation**: `chat_stream_with_tools` 中采用宽松解析策略，对 `delta.tool_calls` 的字段做 `None` 安全检查；若字段缺失则跳过该 chunk。
- **[Risk] 流式 tool_calls 拼接错误导致格式不符合 OpenAI 规范** → **Mitigation**: 累积完成后验证关键字段（`index`, `id`, `function.name`, `function.arguments`）的存在性，不完整的 tool_call 在流结束时丢弃并打印警告。
- **[Trade-off] 延迟渲染策略降低了实时感**：在工具调用场景下，用户看不到模型在调用工具前生成的文本片段。但避免了混乱输出，且大多数情况下文本量很小（一行提示语），是可接受的折中。

## Migration Plan

1. `QwenClient` 新增 `StreamChunk` 和 `chat_stream_with_tools()`——不与现有代码冲突；`ChatResponse` 扩展 `reasoning_content` 字段；`chat()` 返回类型从 `str` 改为 `ChatResponse`；`chat()` 和 `chat_stream_with_tools()` 新增 `enable_thinking` 参数
2. `main.py`：
   - 删除 `QWEN_ENABLE_STREAMING` 和 `QWEN_ENABLE_TOOLS` 的读取及互斥检查
   - 新增 `QWEN_AGENT_MODE` 读取（`os.getenv("QWEN_AGENT_MODE", "normal")`），合法值 `normal` / `agent`
   - 新增 `enable_thinking` 局部变量（默认 `False`），由 `/think` 命令修改
   - `handle_turn()` 签名改为接收 `mode: str` + `enable_thinking: bool`，内部拆为 if/else 两分支，将 `enable_thinking` 传递给 client 方法
   - 新增 `/think` 命令处理：无参数显示当前状态，`on`/`off` 切换；`print_welcome()` 展示当前模式和思考状态
   - 在流式消费循环中，收到 `reasoning_content` 且 `enable_thinking=True` 时以 `[思考] ` 前缀实时打印
3. `.env.example` 更新：移除旧变量，改为 `QWEN_AGENT_MODE=normal`
4. 无需数据迁移；session 文件格式不受影响

## Open Questions

- **Q**: 在工具调用流式场景中，是否需要向用户展示模型的 reasoning_content（思考链）？
  - **决定**：由 `/think` 命令控制。默认关闭，用户可显式开启。开启后 reasoning_content 通过 `StreamChunk` 的 `reasoning_content` 字段传递，CLI 以 `[思考]` 前缀展示。
