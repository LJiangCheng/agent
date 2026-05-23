## ADDED Requirements

### Requirement: Agent supports streaming chat completions
The system SHALL provide a streaming variant of the chat API that yields response tokens incrementally.

#### Scenario: Successful streaming response
- **WHEN** the client calls `chat_stream(messages)`
- **THEN** the client receives a generator that yields text chunks as the model generates them
- **AND** the final accumulated text equals the complete assistant response

### Requirement: Streaming follows OpenAI SSE format
The system SHALL parse the server-sent events (SSE) stream returned by the model service.

#### Scenario: Parse SSE data lines
- **WHEN** the model service responds with `stream=true`
- **THEN** the client reads the response line-by-line
- **AND** extracts `choices[0].delta.content` from each `data:` line
- **AND** stops when it encounters `data: [DONE]`

### Requirement: Streaming errors are handled gracefully
The system SHALL surface network and API errors during streaming without crashing the consumer.

#### Scenario: Connection error during stream
- **WHEN** a network error occurs while reading the stream
- **THEN** a `QwenConnectionError` is raised

#### Scenario: API error during stream initiation
- **WHEN** the model service returns a non-2xx status code for a streaming request
- **THEN** a `QwenAPIError` is raised with the error message

### Requirement: CLI displays streaming output with typewriter effect
The system SHALL print each yielded chunk immediately to standard output in the CLI loop.

#### Scenario: User sees real-time generation
- **WHEN** streaming is enabled and the user sends a message
- **THEN** the CLI prints chunks as they arrive without waiting for the full response
- **AND** appends the complete response to the chat history after the stream ends
