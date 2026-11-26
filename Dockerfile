FROM python:3.11-slim

WORKDIR /app

# System dependencies for PyMuPDF and wheel builds
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend ./backend
COPY prompts ./prompts
COPY demo_data ./demo_data
COPY artifacts ./artifacts
COPY scripts ./scripts

ENV FORGEAI_ENV=production
ENV FORGEAI_HOST=0.0.0.0
ENV FORGEAI_PORT=8000
ENV FORGEAI_DEFAULT_PROVIDER=auto

EXPOSE 8000

CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
