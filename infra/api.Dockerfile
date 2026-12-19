FROM python:3.12-slim
WORKDIR /srv
COPY apps/api/pyproject.toml ./
RUN pip install --no-cache-dir uv && uv pip install --system -r pyproject.toml && uv pip install --system "psycopg[binary]" boto3 "redis>=5"
COPY apps/api/ ./
COPY evals/ /evals/
ENV PORT=8000
# The seed imports `evals.driver`, which lives at /evals. Without this the seed crashed with
# "No module named 'evals'" on every deploy, and `|| true` hid it, so the sample sites never existed.
ENV PYTHONPATH=/srv:/
# Migrate, seed the 6 demo businesses (idempotent), then serve. A failed seed is now loud in the logs.
CMD ["sh", "-c", "alembic upgrade head && (python -m app.seed || echo '!!! SEED FAILED: sample websites will be missing') && uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
