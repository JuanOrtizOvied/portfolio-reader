FROM python:3.11-slim

WORKDIR /app

# Install system dependencies required by Docling / Pillow
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Install uv for fast dependency resolution
RUN pip install --no-cache-dir uv

# Copy dependency manifest first to leverage Docker layer caching
COPY pyproject.toml .

# Install project dependencies (no dev extras in production image)
RUN uv pip install --system --no-cache-dir -e .

# Copy application source
COPY src/ ./src/

EXPOSE 8000

CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
