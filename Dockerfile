# Same Python version as local development, so both run the same code paths.
FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependencies first: this layer is reused from cache until requirements.txt
# changes, so editing application code does not reinstall every package.
# Runtime dependencies only: no pytest, no ruff.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY alembic.ini .
COPY migrations ./migrations
COPY app ./app

# Never run as root. /data holds the SQLite file and is mounted as a volume.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir /data \
    && chown appuser /data
USER appuser

ENV DATABASE_URL=sqlite:////data/tasks.db

EXPOSE 8000

# Apply pending migrations, then replace the shell with uvicorn (exec) so it
# receives stop signals directly and shuts down cleanly.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
