FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1
ENV PORT=8000

WORKDIR /app

# Install pinned dependencies.
COPY requirements.lock.txt .
RUN python -m pip install --upgrade pip && \
    python -m pip install -r requirements.lock.txt

# Copy only application runtime files.
COPY api ./api
COPY src ./src
COPY migrations ./migrations
COPY alembic.ini .

# Create an unprivileged application user.
RUN useradd --create-home --shell /usr/sbin/nologin appuser && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

# Liveness check: does not depend on PostgreSQL or Redis.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=3)"

CMD ["sh", "-c", "python -m uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
