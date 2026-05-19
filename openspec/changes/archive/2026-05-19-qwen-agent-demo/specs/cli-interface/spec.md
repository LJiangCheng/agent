## ADDED Requirements

### Requirement: CLI provides an interactive chat loop
The system SHALL provide a command-line interface that continuously accepts user input, sends it to the chat engine, and prints the model's response.

#### Scenario: Interactive chat loop
- **WHEN** the user starts the CLI application
- **THEN** the system enters an interactive loop, printing a prompt and awaiting user input; after each input, it displays the model response and waits for the next input

### Requirement: CLI supports session management commands
The system SHALL recognize special commands during the chat loop to manage sessions.

#### Scenario: Clear current session with /clear
- **WHEN** the user types `/clear`
- **THEN** the system clears the in-memory conversation history and prints a confirmation message

#### Scenario: Save session with /save
- **WHEN** the user types `/save`
- **THEN** the system persists the current conversation history to disk and prints the session ID

#### Scenario: List sessions with /sessions
- **WHEN** the user types `/sessions`
- **THEN** the system displays all saved session IDs and their last modified timestamps

#### Scenario: Exit with /exit or /quit
- **WHEN** the user types `/exit` or `/quit`
- **THEN** the system gracefully terminates the CLI after saving the current session

### Requirement: CLI accepts startup arguments
The system SHALL accept command-line arguments to configure the session and model behavior at startup.

#### Scenario: Start with a specific session ID
- **WHEN** the user starts the CLI with `--session-id my-session`
- **THEN** the system loads the session `my-session` if it exists, or creates a new one with that ID

#### Scenario: Start with custom model parameters
- **WHEN** the user starts the CLI with `--temperature 0.5 --max-tokens 1024`
- **THEN** the system uses the specified parameters for all subsequent API calls

### Requirement: CLI displays helpful error messages
The system SHALL print user-friendly error messages when the model service is unreachable or returns errors, without crashing the application.

#### Scenario: Handle connection error
- **WHEN** the API client fails to connect to the model service
- **THEN** the CLI prints an error message explaining the issue and prompts the user to check the service status, then continues the chat loop
