## MODIFIED Requirements

### Requirement: Client supports tool declarations in chat requests
The system SHALL allow callers to pass a list of tool definitions to the streaming chat API used in agent mode.

#### Scenario: Chat stream with tools
- **WHEN** `chat_stream_with_tools(messages, tools=[...])` is called
- **THEN** the request payload includes `tools`, `stream=true`, and `tool_choice="auto"`
- **AND** the model SHALL stream both text content and tool_calls as SSE chunks

### Requirement: Tool calling loop enforces a maximum depth
The system SHALL prevent infinite tool-call loops in the agent mode by limiting the number of back-and-forth rounds.

#### Scenario: Exceed maximum tool rounds in agent mode
- **WHEN** the number of tool rounds exceeds `MAX_TOOL_ROUNDS` (default 5) in the streaming tool-call path
- **THEN** the system breaks the loop and returns a fallback message to the user
- **AND** no further tool calls are executed in that turn

### Requirement: Tool calling integrates into the main CLI loop
The system SHALL handle the full tool-calling lifecycle within the agent mode conversation flow.

#### Scenario: End-to-end tool call in agent mode
- **WHEN** the user asks a question requiring a tool (e.g., "现在几点") under `QWEN_AGENT_MODE=agent`
- **THEN** the agent streams text and detects the tool call request
- **AND** displays a tool invocation status line
- **AND** executes the tool
- **AND** sends the result back to the model via a new streaming request
- **AND** continues streaming the final assistant reply to the user
- **AND** all messages are stored in history
