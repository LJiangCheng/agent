## MODIFIED Requirements

### Requirement: Agent supports streaming chat completions
The system SHALL provide a streaming-via-agent-mode variant that yields response tokens incrementally together with tool call events.

#### Scenario: Agent mode streaming with tools
- **WHEN** the client calls `chat_stream_with_tools(messages, tools)` with tool definitions
- **THEN** the client receives a generator that yields `StreamChunk` objects containing text, reasoning, or completed tool_call events

### Requirement: CLI displays streaming output with typewriter effect in agent mode
The system SHALL print each yielded text chunk to standard output in agent mode, and SHALL display tool call status when tools are invoked during streaming.

#### Scenario: User sees real-time generation in agent mode
- **WHEN** `QWEN_AGENT_MODE=agent` and the user sends a message
- **THEN** the CLI buffers then prints text after confirming no tool_calls, or after tool execution completes
- **AND** appends the complete response to the chat history after the turn ends

#### Scenario: Tool call appears during streaming
- **WHEN** a `StreamChunk` with `tool_call` is yielded during agent mode streaming
- **THEN** the CLI prints a status line indicating the tool being called (e.g., `[调用工具: get_current_time]`)
- **AND** after the tool executes, streaming resumes with the model's follow-up response

#### Scenario: Reasoning content displayed when thinking is on
- **WHEN** thinking mode is enabled and a `StreamChunk` with `reasoning_content` arrives during agent mode streaming
- **THEN** the CLI SHALL print the reasoning content in real time prefixed with `[思考] `
- **AND** the reasoning text SHALL be accumulated and appended to the assistant message in history
