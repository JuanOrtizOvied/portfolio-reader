"""Locust load test for the portfolio advisor API.

Scenarios tested:
  - Concurrent conversations (start new sessions, send greetings)
  - Chat with text messages across existing sessions
  - History retrieval

Run manually (never in CI):
    locust -f tests/load/locustfile.py --host=http://localhost:8000

Then open http://localhost:8089 to configure users/spawn rate and start.

For a quick headless run:
    locust -f tests/load/locustfile.py --host=http://localhost:8000 \
        --headless -u 10 -r 2 --run-time 60s
"""

from __future__ import annotations

import random
import uuid

from locust import HttpUser, between, task


# ---------------------------------------------------------------------------
# Sample messages that exercise different agent intents
# ---------------------------------------------------------------------------

_GREETINGS = [
    "Hola, quiero analizar mi portafolio de inversiones.",
    "Buenos días, necesito revisar mis fondos de inversión.",
    "Buenas tardes, ¿me puede ayudar con mi portafolio?",
]

_FUND_DESCRIPTIONS = [
    "Tengo invertido S/ 25,000 en el fondo Credicorp Crecimiento.",
    "También tengo USD 10,000 en Sura Acciones Perú.",
    "Y S/ 15,000 en Interfondos Renta Fija de BBVA.",
]

_QUESTIONS = [
    "¿Cuál es la comisión del fondo Credicorp Crecimiento?",
    "¿En qué moneda está denominado el fondo?",
    "¿Cuál es el foco geográfico de mis inversiones?",
    "¿Puedo ver el resumen de mi portafolio?",
]


# ---------------------------------------------------------------------------
# Locust user
# ---------------------------------------------------------------------------


class PortfolioAdvisorUser(HttpUser):
    """Simulates an investor interacting with the portfolio advisor.

    Task weights:
    - 40% new conversation (start session + greeting)
    - 40% continue existing conversation (text message)
    - 20% retrieve history
    """

    # Wait 1–5 seconds between tasks (simulates real user think time)
    wait_time = between(1, 5)

    def on_start(self) -> None:
        """Called once when a simulated user starts."""
        self._session_id: str | None = None

    # ------------------------------------------------------------------

    @task(4)
    def start_conversation(self) -> None:
        """Start a new session with a greeting message."""
        response = self.client.post(
            "/api/v1/chat",
            data={"message": random.choice(_GREETINGS)},
            name="/api/v1/chat [new session]",
        )
        if response.status_code == 200:
            self._session_id = response.json().get("session_id")

    @task(4)
    def continue_conversation(self) -> None:
        """Send a text message to an existing or new session."""
        session_id = self._session_id or str(uuid.uuid4())
        message = random.choice(_FUND_DESCRIPTIONS + _QUESTIONS)

        payload: dict = {"message": message}
        if self._session_id:
            payload["session_id"] = self._session_id

        response = self.client.post(
            "/api/v1/chat",
            data=payload,
            name="/api/v1/chat [existing session]",
        )
        if response.status_code == 200:
            self._session_id = response.json().get("session_id", session_id)

    @task(2)
    def get_history(self) -> None:
        """Retrieve conversation history for the current session."""
        if not self._session_id:
            return  # Skip if no session started yet

        self.client.get(
            f"/api/v1/chat/{self._session_id}/history",
            name="/api/v1/chat/{id}/history",
        )

    @task(1)
    def health_check(self) -> None:
        """Poll the health endpoint."""
        self.client.get("/health", name="/health")
