# Colmena · Parcero - Tutorías (App Web + API de Materias)
FROM python:3.12-slim

LABEL org.opencontainers.image.title="colmena-parcero-tutorias" \
      org.opencontainers.image.description="App web y API de tutorias por materias de la empresa Colmena"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    DATA_DIR=/data

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/
COPY web/ ./web/

RUN useradd --create-home --uid 10001 colmena \
    && mkdir -p /data && chown colmena:colmena /data
USER colmena

ARG APP_VERSION=1.0.0
ENV APP_VERSION=${APP_VERSION}

EXPOSE 8080

HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/salud' % os.getenv('PORT', '8080'), timeout=2)" || exit 1

CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
