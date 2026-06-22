## specs/portfolio-panel.md — Panel de portafolio

### Feature: Portfolio panel displays current composition

#### Scenario: Empty portfolio
- **GIVEN** no funds have been detected or added
- **WHEN** the investor views the portfolio panel
- **THEN** the panel shows a placeholder message: "Tu portafolio aparecerá aquí conforme compartas tu información"
- **AND** no chart is displayed

#### Scenario: Funds detected — panel updates in real-time
- **GIVEN** the agent processes a document and detects funds
- **WHEN** the `portfolio_funds` state updates via LangGraph `onValues` event
- **THEN** the panel updates without page refresh
- **AND** each fund shows name, amount, currency, and percentage of total
- **AND** a donut chart renders showing the distribution by fund

#### Scenario: Portfolio pending confirmation
- **GIVEN** funds exist in the panel but `portfolio_confirmed` is `false`
- **WHEN** the investor views the panel
- **THEN** a badge shows "⏳ Pendiente de confirmación"

#### Scenario: Portfolio confirmed — investigation starts
- **GIVEN** `portfolio_confirmed` changes to `true`
- **WHEN** the panel re-renders
- **THEN** the badge changes to "🔄 Investigando X/Y fondos"
- **AND** a progress section appears listing each fund with its investigation status

#### Scenario: Investigation complete
- **GIVEN** all funds have been fully investigated
- **WHEN** the last fund's status changes to "done"
- **THEN** the badge changes to "✅ Análisis completo"
- **AND** the "Exportar a Excel" button becomes enabled

#### Scenario: Donut chart hover/tap interaction
- **GIVEN** the donut chart is displayed with multiple fund segments
- **WHEN** the investor hovers (desktop) or taps (mobile) a segment
- **THEN** a tooltip shows the fund name, amount, and exact percentage

### Feature: Responsive layout

#### Scenario: Desktop layout (≥1024px)
- **GIVEN** the viewport width is 1024px or wider
- **WHEN** the chat page loads
- **THEN** the layout renders 3 columns: thread list (250px) | chat (flexible) | portfolio panel (320px)

#### Scenario: Tablet layout (768px–1023px)
- **GIVEN** the viewport width is between 768px and 1023px
- **WHEN** the chat page loads
- **THEN** the layout renders 2 columns: chat (flexible) | portfolio panel (280px)
- **AND** the thread list is accessible via a hamburger drawer from the left

#### Scenario: Mobile layout (<768px)
- **GIVEN** the viewport width is less than 768px
- **WHEN** the chat page loads
- **THEN** the chat occupies the full screen
- **AND** the portfolio panel is accessible via a bottom sheet (swipe up or tap icon)
- **AND** the thread list is accessible via a left drawer (hamburger icon)
