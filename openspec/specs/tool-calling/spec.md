## ADDED Requirements

### Requirement: Client supports tool declarations in chat requests
The system SHALL allow callers to pass a list of tool definitions to the chat API.

#### Scenario: Chat with tools
- **WHEN** `chat(messages, tools=[...])` is called
- **THEN** the request payload includes the `tools` field with OpenAI-compatible function schemas
- **AND** the model may respond with `tool_calls` instead of plain content

### Requirement: Client handles tool_calls in assistant responses
The system SHALL detect when the model response contains `tool_calls` and expose them to the caller.

#### Scenario: Assistant requests a tool call
- **WHEN** the model returns a message with `tool_calls`
- **THEN** `chat()` returns a structured result containing the list of `tool_calls`
- **AND** the caller can inspect `name` and `arguments` for each call

### Requirement: Agent executes built-in tools and returns results
The system SHALL execute requested tool calls and allow the results to be sent back to the model.

#### Scenario: Execute get_current_time
- **WHEN** the model requests `get_current_time` with no arguments
- **THEN** the system returns the current local time as an ISO-8601 string

#### Scenario: Execute calculator
- **WHEN** the model requests `calculator` with arguments `{"expression": "1+2"}`
- **THEN** the system evaluates the expression and returns the numeric result as a string
- **AND** invalid expressions return an error description instead of crashing

### Requirement: ChatEngine supports tool messages
The system SHALL allow `tool` role messages to be added to the conversation history.

#### Scenario: Append tool result to history
- **WHEN** a tool execution completes
- **THEN** `ChatEngine.add_tool_message(tool_call_id, content)` appends a message with `role: tool`, `tool_call_id`, and `content`
- **AND** `get_messages_for_api()` includes it in the returned list

### Requirement: Tool calling loop enforces a maximum depth
The system SHALL prevent infinite tool-call loops by limiting the number of back-and-forth rounds.

#### Scenario: Exceed maximum tool rounds
- **WHEN** the number of tool rounds exceeds `MAX_TOOL_ROUNDS` (default 5)
- **THEN** the system breaks the loop and returns a fallback message to the user
- **AND** no further tool calls are executed in that turn

### Requirement: Tool calling integrates into the main CLI loop
The system SHALL handle the full tool-calling lifecycle within the normal conversation flow.

#### Scenario: End-to-end tool call in CLI
- **WHEN** the user asks a question requiring a tool (e.g., "现在几点")
- **THEN** the agent detects the tool call request
- **AND** executes the tool
- **AND** sends the result back to the model
- **AND** displays the final assistant reply to the user
- **AND** all messages (assistant with tool_calls, tool results, final assistant) are stored in history
