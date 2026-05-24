## ADDED Requirements

### Requirement: CLI provides /think command to toggle thinking mode
The system SHALL provide a `/think` command that allows users to view and toggle the model's thinking (reasoning) mode during an interactive session.

#### Scenario: View current thinking status
- **WHEN** the user types `/think` with no arguments
- **THEN** the CLI SHALL display the current thinking mode status (e.g., `思考模式: 关闭` or `思考模式: 开启`)

#### Scenario: Enable thinking mode
- **WHEN** the user types `/think on`
- **THEN** the thinking mode SHALL be enabled for subsequent turns
- **AND** the CLI SHALL confirm with a status message

#### Scenario: Disable thinking mode
- **WHEN** the user types `/think off`
- **THEN** the thinking mode SHALL be disabled for subsequent turns
- **AND** the CLI SHALL confirm with a status message

#### Scenario: Invalid argument
- **WHEN** the user types `/think` with an unrecognized argument (not `on` or `off`)
- **THEN** the CLI SHALL display usage hint (e.g., `用法: /think [on|off]`)

### Requirement: Thinking mode controls the thinking field in API requests
The system SHALL set the `thinking` field in the API request payload based on the current toggle state.

#### Scenario: Thinking enabled in request
- **WHEN** thinking mode is enabled
- **THEN** the `chat()` and `chat_stream_with_tools()` methods SHALL include `"thinking": {"type": "enabled"}` in the request payload

#### Scenario: Thinking disabled in request
- **WHEN** thinking mode is disabled (default)
- **THEN** the `chat()` and `chat_stream_with_tools()` methods SHALL include `"thinking": {"type": "disabled"}` in the request payload

### Requirement: Reasoning chain is displayed when thinking mode is enabled
The system SHALL display the model's reasoning content in real time when thinking mode is active.

#### Scenario: Reasoning displayed during streaming
- **WHEN** thinking mode is enabled and a `StreamChunk` with `reasoning_content` is yielded
- **THEN** the CLI SHALL print the reasoning content prefixed with `[思考] ` (e.g., `[思考] 用户询问当前时间，我需要调用 get_current_time 工具...`)
- **AND** the reasoning content SHALL be accumulated and appended to the chat history as `reasoning_content`

#### Scenario: Reasoning hidden when disabled
- **WHEN** thinking mode is disabled and a `StreamChunk` with `reasoning_content` is yielded
- **THEN** the CLI SHALL NOT print the reasoning content
- **AND** the reasoning content SHALL still be accumulated for history preservation (so multi-turn context is not broken)
- **NOTE**: When `enable_thinking=False`, the API request includes `"thinking": {"type": "disabled"}` and the model typically does not return `reasoning_content`. This scenario is a defensive measure for unexpected API behavior.

### Requirement: Thinking mode is independent of agent mode
The system SHALL allow thinking mode to be toggled independently of agent mode.

#### Scenario: Thinking enabled in normal mode
- **WHEN** `QWEN_AGENT_MODE=normal` and the user runs `/think on`
- **THEN** subsequent `chat()` calls SHALL include `"thinking": {"type": "enabled"}`
- **AND** `chat()` SHALL return a `ChatResponse` with `reasoning_content` field populated when present in the API response
- **AND** the CLI SHALL display the assistant reply first, then display the reasoning content as a complete block prefixed with `[思考] `

#### Scenario: Thinking enabled in agent mode
- **WHEN** `QWEN_AGENT_MODE=agent` and the user runs `/think on`
- **THEN** subsequent `chat_stream_with_tools()` calls SHALL include `"thinking": {"type": "enabled"}`
- **AND** the CLI SHALL display reasoning content in real time as `StreamChunk` yields it

#### Scenario: Thinking toggled mid-session
- **WHEN** the user toggles thinking mode during a session
- **THEN** the change SHALL take effect starting from the next user turn
- **AND** previous conversation history SHALL NOT be affected
