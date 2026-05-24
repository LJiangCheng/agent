## ADDED Requirements

### Requirement: StreamChunk dataclass unifies streaming events
The system SHALL provide a `StreamChunk` dataclass that carries all possible events from a streaming tool-call response, allowing callers to handle text rendering and tool invocation through a single generator interface.

#### Scenario: StreamChunk contains text content
- **WHEN** a streaming SSE chunk contains `delta.content`
- **THEN** the yielded `StreamChunk` SHALL have `content` set to the text increment and `tool_call` set to `None`

#### Scenario: StreamChunk contains a completed tool call
- **WHEN** the client has accumulated all deltas for a complete tool_call from the streaming SSE
- **THEN** the yielded `StreamChunk` SHALL have `tool_call` set to a dict with `id`, `function.name`, and `function.arguments` and `content` set to `None`

#### Scenario: StreamChunk carries reasoning content
- **WHEN** a streaming SSE chunk contains `delta.reasoning_content`
- **THEN** the yielded `StreamChunk` SHALL have `reasoning_content` set to the reasoning increment

### Requirement: Client supports streaming chat with tools
The system SHALL provide a `chat_stream_with_tools(messages, tools)` method that streams the model response while detecting and yielding tool calls in real time.

#### Scenario: Stream with tools - no tool call
- **WHEN** `chat_stream_with_tools(messages, tools)` is called and the model does not request any tool
- **THEN** the method SHALL yield `StreamChunk` objects with only `content` set, one per text token
- **AND** the accumulated text equals the complete assistant response

#### Scenario: Stream with tools - tool call detected
- **WHEN** the streaming SSE response contains `delta.tool_calls`
- **THEN** the method SHALL accumulate tool_call deltas by `index`
- **AND** SHALL yield a `StreamChunk` with a complete `tool_call` dict when accumulation finishes
- **AND** subsequent `content` chunks after tool_call completion SHALL be yielded separately

### Requirement: Tool call accumulation handles incremental deltas
The system SHALL correctly assemble a complete tool_call object from incremental SSE delta chunks, regardless of how many chunks the tool_call spans.

#### Scenario: Single-chunk tool call
- **WHEN** a single SSE chunk contains the complete `tool_call` (id, function.name, function.arguments)
- **THEN** the accumulator SHALL yield it as one `StreamChunk` with `tool_call`

#### Scenario: Multi-chunk tool call
- **WHEN** `function.arguments` is split across multiple SSE chunks for the same tool_call index
- **THEN** the accumulator SHALL concatenate the argument fragments
- **AND** yield the complete tool_call only after the last fragment for that index is received

#### Scenario: Multiple tool calls in sequence
- **WHEN** the model requests two different tool calls (index 0 and index 1) in the same streaming response
- **THEN** the first completed tool_call (index 0) SHALL be yielded first
- **AND** the second completed tool_call (index 1) SHALL be yielded after

### Requirement: Unified handle_turn supports streaming with tools
The system SHALL provide a single `agent` conversation mode that combines streaming text output and tool call invocation, controlled by the `QWEN_AGENT_MODE` environment variable.

#### Scenario: Agent mode active
- **WHEN** `QWEN_AGENT_MODE=agent`
- **THEN** the system SHALL call `chat_stream_with_tools()` for every user turn
- **AND** text content SHALL be buffered and printed upon stream completion or tool_call detection
- **AND** tool calls SHALL interrupt text accumulation, execute, and resume streaming

#### Scenario: Normal mode active
- **WHEN** `QWEN_AGENT_MODE=normal` or the variable is unset
- **THEN** the system SHALL use the existing `chat()` method without tools or streaming

#### Scenario: Tool call middleware state display
- **WHEN** a tool_call is detected during a streaming conversation
- **THEN** the CLI SHALL print a status line showing the tool name and arguments (e.g., `[调用工具: calculator (1+2)]`)
- **AND** after tool execution, SHALL re-initiate streaming with the tool result appended to history

### Requirement: Client APIs support configurable thinking mode
The `chat()` and `chat_stream_with_tools()` methods SHALL accept an `enable_thinking` parameter to control whether the model's reasoning chain is requested.

#### Scenario: chat() with thinking enabled
- **WHEN** `chat(messages, enable_thinking=True)` is called
- **THEN** the request payload SHALL include `"thinking": {"type": "enabled"}` instead of `{"type": "disabled"}`
- **AND** the method SHALL return a `ChatResponse` with `reasoning_content` populated when present in the API response
- **AND** `content` and `reasoning_content` SHALL be independently accessible from the returned `ChatResponse`

#### Scenario: chat_stream_with_tools() with thinking enabled
- **WHEN** `chat_stream_with_tools(messages, tools, enable_thinking=True)` is called
- **THEN** the request payload SHALL include `"thinking": {"type": "enabled"}`
- **AND** `StreamChunk` objects SHALL carry `reasoning_content` when the SSE delta contains it

### Requirement: Agent mode enforces max tool rounds
The system SHALL enforce `MAX_TOOL_ROUNDS` in the streaming tool-call path to prevent infinite loops.

#### Scenario: Max tool rounds exceeded in agent mode
- **WHEN** the number of tool-call rounds in a single user turn exceeds `MAX_TOOL_ROUNDS` (5) under `QWEN_AGENT_MODE=agent`
- **THEN** the system SHALL break the loop and display an error message
- **AND** the user's last input SHALL be rolled back from history
