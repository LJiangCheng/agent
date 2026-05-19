## ADDED Requirements

### Requirement: Memory manager persists conversation history
The system SHALL save the current conversation history to a local JSON file when instructed, using a unique session identifier.

#### Scenario: Save session to file
- **WHEN** the user triggers a save action or the session ends
- **THEN** the system writes the full conversation history to `sessions/<session_id>.json`

### Requirement: Memory manager loads conversation history
The system SHALL load a previously saved conversation history from a local JSON file given a session identifier.

#### Scenario: Load existing session
- **WHEN** the user starts the CLI with an existing `--session-id`
- **THEN** the system loads the conversation history from `sessions/<session_id>.json` and restores the chat context

#### Scenario: Load non-existent session
- **WHEN** the user starts the CLI with a `--session-id` that has no saved file
- **THEN** the system initializes an empty conversation history for that session

### Requirement: Memory manager enforces context window limits
The system SHALL automatically truncate the conversation history when it exceeds a configured maximum number of messages, retaining only the most recent messages.

#### Scenario: History exceeds message limit
- **WHEN** the conversation history grows beyond the configured `max_history_messages` limit
- **THEN** the system removes the oldest messages so that only the most recent `max_history_messages` are retained before sending to the model

### Requirement: Memory manager lists available sessions
The system SHALL provide a way to list all saved session files in the `sessions/` directory.

#### Scenario: List all sessions
- **WHEN** the user requests to view all available sessions
- **THEN** the system displays the session IDs and their last modified timestamps
