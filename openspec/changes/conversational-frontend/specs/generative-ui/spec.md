## specs/generative-ui.md — Componentes ricos en el chat

### Feature: Portfolio summary card (human-in-the-loop)

#### Scenario: Agent presents portfolio for confirmation
- **GIVEN** the agent sends a `push_ui_message("portfolio_summary", {...})` event
- **WHEN** the UI message renders in the chat
- **THEN** an interactive card appears listing each fund with name, amount, currency, and percentage
- **AND** each fund row has "Editar" and "Eliminar" action buttons
- **AND** an "Agregar fondo" button appears below the list
- **AND** a prominent "Confirmar portafolio" button appears at the bottom

#### Scenario: Investor edits a fund from the summary card
- **GIVEN** the portfolio summary card is displayed
- **WHEN** the investor clicks "Editar" on a fund row
- **THEN** the row becomes editable with inline inputs for name, amount, and currency
- **AND** a "Guardar" button replaces the "Editar" button
- **AND** clicking "Guardar" sends the updated data to the agent via `sendPrompt`

#### Scenario: Investor removes a fund from the summary card
- **GIVEN** the portfolio summary card is displayed
- **WHEN** the investor clicks "Eliminar" on a fund row
- **THEN** a confirmation appears: "¿Eliminar [fund name]?"
- **AND** if confirmed, the fund row is removed from the card
- **AND** a message is sent to the agent to update the portfolio state

#### Scenario: Investor adds a fund from the summary card
- **GIVEN** the portfolio summary card is displayed
- **WHEN** the investor clicks "Agregar fondo"
- **THEN** a new empty row appears with inputs for name, amount, and currency
- **AND** clicking "Guardar" sends the new fund to the agent

#### Scenario: Investor confirms portfolio from the card
- **GIVEN** the portfolio summary card is displayed with at least one fund
- **WHEN** the investor clicks "Confirmar portafolio"
- **THEN** a message "Confirmo mi portafolio" is sent to the agent via `sendPrompt`
- **AND** the card becomes read-only (all action buttons disabled)
- **AND** a "✓ Confirmado" badge replaces the confirm button

#### Scenario: Summary card rendered from history
- **GIVEN** the investor switches to a previous thread
- **WHEN** the thread loads and contains a `portfolio_summary` UI message
- **THEN** the card renders in its final state (confirmed or unconfirmed) based on the thread state
- **AND** if already confirmed, all buttons are disabled

### Feature: Fund analysis card

#### Scenario: Agent presents fund analysis results
- **GIVEN** the agent sends a `push_ui_message("fund_analysis", {...})` event
- **WHEN** the UI message renders in the chat
- **THEN** a card appears with the fund name as header
- **AND** a table lists each of the 10 attributes with value, confidence dot, and source badge
- **AND** confidence colors: green = high, yellow = medium, red = low
- **AND** source badges: "doc" (from uploaded document), "web" (from internet), "inferido" (inferred)

#### Scenario: Confidence dot shows tooltip on hover
- **GIVEN** a fund analysis card is displayed
- **WHEN** the investor hovers over a confidence dot
- **THEN** a tooltip shows: confidence level, source type, and source detail (filename or URL)
- **AND** if source is "web", the URL in the tooltip is clickeable

#### Scenario: Pie charts render for geographic focus and asset class
- **GIVEN** a fund analysis card is displayed
- **AND** `foco_geografico` and `clase_activo` have valid percentage data
- **WHEN** the card renders
- **THEN** two pie charts appear inside the card
- **AND** each segment shows category name and percentage
- **AND** segment colors are consistent across all fund cards

#### Scenario: Collapsible sources section
- **GIVEN** a fund analysis card is displayed
- **WHEN** the investor clicks "📎 Fuentes" at the bottom of the card
- **THEN** a section expands showing all sources used for this fund
- **AND** document sources show filename and page number
- **AND** web sources show clickeable URLs that open in a new tab

#### Scenario: Copy fund data to clipboard
- **GIVEN** a fund analysis card is displayed
- **WHEN** the investor clicks the "Copiar" icon button on the card header
- **THEN** the 10 attributes are copied to clipboard in tab-separated format (paste-ready for Excel)
- **AND** a toast confirms: "Datos copiados — pégalos en Excel o Google Sheets"

### Feature: Investigation progress

#### Scenario: Progress component renders during investigation
- **GIVEN** the agent sends a `push_ui_message("investigation_progress", {...})` event
- **WHEN** the UI message renders in the chat
- **THEN** a component shows each fund with its status: ✅ done, 🔄 in progress (X/10 attrs), ⏳ pending

#### Scenario: Progress updates in real-time without duplicating
- **GIVEN** the investigation progress component is already displayed
- **WHEN** the agent sends an updated `investigation_progress` event
- **THEN** the existing component updates in place (not a new message)
- **AND** a fund transitioning from 🔄 to ✅ has a subtle fade animation

### Feature: Export button

#### Scenario: Export button appears after investigation
- **GIVEN** investigation is complete and fund analyses exist
- **WHEN** the agent sends a `push_ui_message("export_button", {...})` event
- **THEN** an "Exportar a Excel" button renders in the chat
- **AND** the button includes a download icon

#### Scenario: Investor clicks export
- **GIVEN** the export button is displayed
- **WHEN** the investor clicks it
- **THEN** a GET request is sent to the backend export endpoint
- **AND** the browser downloads the .xlsx file
- **AND** the button shows a brief loading spinner during download

#### Scenario: Export fails
- **GIVEN** the investor clicks the export button
- **WHEN** the backend returns an error
- **THEN** a toast message appears: "Error al exportar. Intenta de nuevo."
- **AND** the button returns to its default state (clickeable)
