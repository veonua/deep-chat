FROM python:3.12-slim-bullseye

# Install uv.
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# Copy the application into the container.
COPY . /app

# Install the application dependencies.
WORKDIR /app
RUN uv sync --locked --no-cache

# Run the application.
ENV PYTHONPATH=/app/src
CMD ["/app/.venv/bin/fastapi", "run", "./src/app/main.py", "--port", "8000", "--host", "0.0.0.0"]
