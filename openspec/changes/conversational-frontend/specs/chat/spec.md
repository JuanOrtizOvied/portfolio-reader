## specs/chat.md — Interfaz conversacional

### Feature: Chat with streaming

#### Scenario: First interaction displays welcome message
- **GIVEN** the investor opens the app for the first time
- **WHEN** the chat page loads
- **THEN** the agent displays a welcome message explaining it can receive documents or verbal descriptions
- **AND** the composer is active and ready for input

#### Scenario: Agent response streams token by token
- **GIVEN** the investor is in an active conversation
- **WHEN** the investor sends a text message
- **THEN** the agent's response appears word by word via SSE streaming
- **AND** the send button is replaced by a stop button during streaming
- **AND** the chat auto-scrolls to follow the response

#### Scenario: Auto-scroll pauses when user scrolls up
- **GIVEN** the agent is streaming a long response
- **WHEN** the investor scrolls up to read previous messages
- **THEN** auto-scroll stops
- **AND** a "Scroll to bottom" button appears at the bottom of the chat

#### Scenario: Stop generation mid-stream
- **GIVEN** the agent is currently streaming a response
- **WHEN** the investor clicks the stop button
- **THEN** the streaming stops immediately
- **AND** the partial response remains visible in the chat
- **AND** the composer becomes active again

#### Scenario: Retry a failed response
- **GIVEN** the agent's response was interrupted or returned an error
- **WHEN** the investor clicks "Reintentar" on the failed message
- **THEN** the agent regenerates the response from the same input

### Feature: File upload

#### Scenario: Upload files via clip button
- **GIVEN** the investor is on the chat page
- **WHEN** the investor clicks the paperclip icon in the composer
- **THEN** a file picker opens filtering for PNG, JPG, WEBP, PDF
- **AND** selected files appear as chips in the composer showing filename and a remove (✕) button

#### Scenario: Upload files via drag and drop
- **GIVEN** the investor is on the chat page
- **WHEN** the investor drags files over the chat area
- **THEN** a visual drop zone indicator appears
- **AND** dropping the files adds them as chips in the composer

#### Scenario: Take photo from mobile camera
- **GIVEN** the investor is on a mobile device
- **WHEN** the investor taps the camera icon in the composer
- **THEN** the device camera opens with `capture="environment"`
- **AND** the captured photo is added as a chip in the composer

#### Scenario: Remove a file before sending
- **GIVEN** one or more files are attached as chips in the composer
- **WHEN** the investor clicks the ✕ button on a file chip
- **THEN** that file is removed
- **AND** remaining files stay in place

#### Scenario: Send message with attached files
- **GIVEN** one or more files are attached in the composer
- **WHEN** the investor clicks send (with or without accompanying text)
- **THEN** the files are uploaded via multipart/form-data
- **AND** the files appear as attachment badges in the user's message bubble
- **AND** the agent processes the files and streams a response

#### Scenario: Reject file exceeding size limit
- **GIVEN** the investor selects a file in the file picker
- **WHEN** the file exceeds 20MB
- **THEN** the file is not added to the composer
- **AND** a toast message appears: "El archivo excede el límite de 20MB"

#### Scenario: Reject unsupported file format
- **GIVEN** the investor selects a file in the file picker
- **WHEN** the file is not PNG, JPG, WEBP, or PDF
- **THEN** the file is not added to the composer
- **AND** a toast message appears: "Formato no soportado. Usa PNG, JPG, WEBP o PDF."

### Feature: Thread history

#### Scenario: View list of past conversations
- **GIVEN** the investor has had previous conversations
- **WHEN** the chat page loads
- **THEN** the left sidebar shows threads with auto-generated titles and dates, most recent first
- **AND** the most recent thread is highlighted as active

#### Scenario: Switch to a previous conversation
- **GIVEN** the sidebar shows multiple threads
- **WHEN** the investor clicks on a different thread
- **THEN** the chat loads all messages from that conversation including Generative UI components
- **AND** the portfolio panel updates to reflect that conversation's state

#### Scenario: Start a new conversation
- **GIVEN** the investor is in an existing conversation
- **WHEN** the investor clicks "Nueva conversación"
- **THEN** a new empty thread is created and becomes active
- **AND** the chat shows the welcome message
- **AND** the portfolio panel resets to empty

#### Scenario: Delete a conversation
- **GIVEN** the sidebar shows a thread
- **WHEN** the investor right-clicks (desktop) or long-presses (mobile) and selects "Eliminar"
- **THEN** a confirmation dialog appears
- **AND** if confirmed, the thread is deleted from backend and removed from the sidebar
