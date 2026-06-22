# ── Stage 1: dependency builder ───────────────────────────────────────────────
# Installs all runtime dependencies into a venv so the final image
# copies only the pre-built wheels — no compiler or pip cache included.
FROM python:3.11-slim AS builder

WORKDIR /build

# Install uv for fast, reproducible dependency resolution
RUN pip install --no-cache-dir uv

# Copy manifests before source so this layer is cached when only code changes
COPY pyproject.toml .

# Create a virtual environment and install runtime dependencies only
# (no dev extras: pytest, ruff, mypy, locust)
RUN uv venv /build/.venv && \
    uv pip install --python /build/.venv/bin/python --no-cache-dir -e .

# ── Stage 2: runtime image ────────────────────────────────────────────────────
FROM python:3.11-slim AS runtime

WORKDIR /app

# Install only the shared libraries required at runtime by Docling / Pillow
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Create a non-root user for the application
RUN addgroup --system app && adduser --system --ingroup app app

# Copy the pre-built virtual environment from the builder stage
COPY --from=builder /build/.venv /app/.venv

# Ensure venv binaries take precedence
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Copy application source (owner = app user)
COPY --chown=app:app src/ ./src/

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "1", "--log-level", "info"]
