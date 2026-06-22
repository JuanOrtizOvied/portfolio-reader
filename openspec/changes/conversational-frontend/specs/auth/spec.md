## specs/auth.md — Autenticación

### Feature: Anonymous mode (MVP)

#### Scenario: First visit creates anonymous session
- **GIVEN** the investor visits the app for the first time
- **WHEN** the page loads
- **THEN** a browser session-based user ID is created via assistant-ui anonymous mode
- **AND** a new conversation thread is initialized
- **AND** no login is required

#### Scenario: Returning anonymous visitor sees their threads
- **GIVEN** the investor previously used the app anonymously in the same browser
- **WHEN** the investor returns to the app
- **THEN** their previous threads are loaded from the session
- **AND** the most recent thread is active

### Feature: Authenticated mode (production)

#### Scenario: Investor signs up with Clerk
- **GIVEN** the app is running in authenticated mode
- **WHEN** the investor clicks "Crear cuenta"
- **THEN** Clerk's signup flow handles email/password or Google/social login
- **AND** upon success, the `authToken` is passed to `useLangGraphRuntime`

#### Scenario: Authenticated investor sees only their threads
- **GIVEN** the investor is logged in
- **WHEN** the thread list loads
- **THEN** only threads belonging to this investor's user ID are shown

#### Scenario: Session token expires
- **GIVEN** the investor's Clerk session token has expired
- **WHEN** the investor sends a message or loads a page
- **THEN** the app redirects to the login page
- **AND** after re-authentication, the investor returns to their last active thread
