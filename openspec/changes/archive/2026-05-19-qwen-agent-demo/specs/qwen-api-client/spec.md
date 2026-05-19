## ADDED Requirements

### Requirement: API client can communicate with the Qwen model service
The system SHALL provide an HTTP client that sends chat completion requests to the Qwen model service at `http://192.168.2.241:8888/v1/chat/completions`.

#### Scenario: Successful single-turn request
- **WHEN** the API client sends a chat completion request with a single user message
- **THEN** the model service returns a successful response containing the assistant's reply text

#### Scenario: Successful multi-turn request
- **WHEN** the API client sends a chat completion request containing a list of historical messages (user and assistant roles)
- **THEN** the model service returns a successful response that considers the provided conversation context

### Requirement: API client supports configurable model parameters
The system SHALL allow configuration of the model name, temperature, max_tokens, and request timeout through configuration or environment variables.

#### Scenario: Override default model name
- **WHEN** the user sets the environment variable `QWEN_MODEL_NAME` to a custom value
- **THEN** the API client uses the specified model name in its requests

### Requirement: API client handles errors gracefully
The system SHALL catch network errors, HTTP errors, and model service errors, and raise descriptive exceptions that can be consumed by the CLI layer.

#### Scenario: Service unreachable
- **WHEN** the API client attempts to connect to `192.168.2.241:8888` and the service is unreachable
- **THEN** the client raises a descriptive connection error within the configured timeout period

#### Scenario: Model returns HTTP error
- **WHEN** the model service responds with an HTTP 4xx or 5xx status code
- **THEN** the client raises an error containing the HTTP status code and the response body message
