FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=5004

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p instance data/faiss_index

EXPOSE 5004

CMD ["sh", "-c", "python scripts/initialize_database.py && python scripts/seed_data.py && python scripts/ingest_documents.py && gunicorn --bind 0.0.0.0:${PORT} --workers 2 --threads 4 --timeout 120 main:app"]
