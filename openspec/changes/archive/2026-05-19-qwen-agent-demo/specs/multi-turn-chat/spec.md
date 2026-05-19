## ADDED Requirements

### Requirement: Chat engine maintains conversation context
The system SHALL maintain an ordered list of conversation messages, where each message has a role (`user` or `assistant`) and content text.

#### Scenario: Append user message
- **WHEN** the user inputs a new message
- **THEN** the system appends a message with role `user` to the conversation history

#### Scenario: Append assistant response
- **WHEN** the model returns a reply
- **THEN** the system appends a message with role `assistant` and the reply content to the conversation history

### Requirement: Chat engine formats messages for the API
The system SHALL format the internal conversation history into the OpenAI Chat Completions message array format before sending to the API client.

#### Scenario: Format history for API request
- **WHEN** the chat engine prepares an API request
- **THEN** the payload contains a `messages` field with all historical messages in chronological order, each having `role` and `content` fields

### Requirement: Chat engine supports starting a new conversation
The system SHALL provide a mechanism to clear the current in-memory conversation history and start a fresh chat session.

#### Scenario: Clear current session
- **WHEN** the user invokes the clear-session command
- **THEN** the in-memory conversation history is emptied, and subsequent messages start a new context
