FROM python:3.12-slim

RUN useradd --uid 1000 --create-home app
WORKDIR /app

# Dependencies change rarely, so they get their own layer
COPY deploy/constraints.txt deploy/
COPY metadata-harmonizer /tmp/metadata-harmonizer
RUN pip install --no-cache-dir -c deploy/constraints.txt /tmp/metadata-harmonizer && rm -rf /tmp/metadata-harmonizer

COPY pyproject.toml ./
COPY emso_status emso_status
RUN pip install --no-cache-dir -c deploy/constraints.txt .

USER app
ENV PYTHONUNBUFFERED=1 EMSO_STATUS_DB=/data/status.db
EXPOSE 8000
CMD ["uvicorn", "emso_status.web:app", "--host", "0.0.0.0", "--port", "8000"]
