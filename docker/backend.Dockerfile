# The backend and the approvals console. Build context: the repository root.
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.12.3 /uv /usr/local/bin/uv
WORKDIR /srv
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 PATH="/srv/.venv/bin:$PATH"
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY app ./app
COPY db/queries ./db/queries
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
