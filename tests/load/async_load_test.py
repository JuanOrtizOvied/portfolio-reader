"""Async load test using asyncio + httpx (no Locust required).

Scenarios:
  - Concurrent conversations with random text messages
  - Tests: 10 concurrent sessions, each sending 5 messages

Run manually:
    uv run python tests/load/async_load_test.py --base-url http://localhost:8000 \
        --sessions 10 --messages-per-session 5

The script prints a summary with:
  - Total requests / success rate
  - p50 / p95 / p99 response times
  - Throughput (req/s)
"""

from __future__ import annotations

import argparse
import asyncio
import statistics
import time
import uuid
from dataclasses import dataclass, field

import httpx


# ---------------------------------------------------------------------------
# Test configuration
# ---------------------------------------------------------------------------

_MESSAGES = [
    "Hola, quiero analizar mi portafolio de fondos de inversión.",
    "Tengo S/ 25,000 en el fondo Credicorp Crecimiento.",
    "También USD 10,000 en Sura Acciones Perú.",
    "¿Puedes resumir lo que encontraste?",
    "Sí, eso es correcto. Confirmo el portafolio.",
]


# ---------------------------------------------------------------------------
# Metrics collection
# ---------------------------------------------------------------------------


@dataclass
class RequestResult:
    success: bool
    status_code: int
    latency_ms: float
    error: str | None = None


@dataclass
class LoadTestResults:
    results: list[RequestResult] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def successful(self) -> int:
        return sum(1 for r in self.results if r.success)

    @property
    def success_rate(self) -> float:
        return self.successful / self.total if self.total > 0 else 0.0

    @property
    def latencies(self) -> list[float]:
        return [r.latency_ms for r in self.results if r.success]

    def percentile(self, p: float) -> float:
        lats = sorted(self.latencies)
        if not lats:
            return 0.0
        idx = int(len(lats) * p / 100)
        return lats[min(idx, len(lats) - 1)]

    def print_summary(self, elapsed: float) -> None:
        print("\n" + "=" * 60)
        print("Load Test Results")
        print("=" * 60)
        print(f"Total requests   : {self.total}")
        print(f"Successful       : {self.successful} ({self.success_rate:.1%})")
        print(f"Failed           : {self.total - self.successful}")
        print(f"Elapsed time     : {elapsed:.1f}s")
        print(f"Throughput       : {self.total / elapsed:.1f} req/s")
        if self.latencies:
            print(f"\nLatency (success only):")
            print(f"  p50  : {self.percentile(50):.0f} ms")
            print(f"  p95  : {self.percentile(95):.0f} ms")
            print(f"  p99  : {self.percentile(99):.0f} ms")
            print(f"  mean : {statistics.mean(self.latencies):.0f} ms")
        print("=" * 60)


# ---------------------------------------------------------------------------
# Single-session scenario
# ---------------------------------------------------------------------------


async def run_session(
    client: httpx.AsyncClient,
    session_id: str,
    messages: list[str],
    results: LoadTestResults,
) -> None:
    """Send a sequence of messages for one simulated investor session."""
    current_session_id: str | None = None

    for msg in messages:
        payload: dict = {"message": msg}
        if current_session_id:
            payload["session_id"] = current_session_id

        start = time.perf_counter()
        try:
            response = await client.post("/api/v1/chat", data=payload)
            elapsed_ms = (time.perf_counter() - start) * 1000

            success = response.status_code == 200
            if success:
                current_session_id = response.json().get("session_id", current_session_id)

            results.results.append(
                RequestResult(
                    success=success,
                    status_code=response.status_code,
                    latency_ms=elapsed_ms,
                )
            )
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000
            results.results.append(
                RequestResult(
                    success=False,
                    status_code=0,
                    latency_ms=elapsed_ms,
                    error=str(exc),
                )
            )

        # Small delay between messages within a session
        await asyncio.sleep(0.1)


# ---------------------------------------------------------------------------
# Main runner
# ---------------------------------------------------------------------------


async def main(base_url: str, num_sessions: int, messages_per_session: int) -> None:
    print(f"\nStarting load test against {base_url}")
    print(f"Sessions: {num_sessions}, Messages per session: {messages_per_session}")
    print("Running...\n")

    results = LoadTestResults()

    async with httpx.AsyncClient(base_url=base_url, timeout=30.0) as client:
        start = time.perf_counter()

        tasks = [
            run_session(
                client=client,
                session_id=str(uuid.uuid4()),
                messages=_MESSAGES[:messages_per_session],
                results=results,
            )
            for _ in range(num_sessions)
        ]
        await asyncio.gather(*tasks)

        elapsed = time.perf_counter() - start

    results.print_summary(elapsed)

    # Exit with non-zero status if success rate is below 80%
    if results.success_rate < 0.80:
        print(f"\nWARNING: Success rate {results.success_rate:.1%} below 80% threshold.")
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Portfolio advisor async load test")
    parser.add_argument(
        "--base-url",
        default="http://localhost:8000",
        help="Base URL of the API (default: http://localhost:8000)",
    )
    parser.add_argument(
        "--sessions",
        type=int,
        default=10,
        help="Number of concurrent sessions (default: 10)",
    )
    parser.add_argument(
        "--messages-per-session",
        type=int,
        default=5,
        help="Messages sent per session (default: 5)",
    )
    args = parser.parse_args()

    asyncio.run(main(args.base_url, args.sessions, args.messages_per_session))
