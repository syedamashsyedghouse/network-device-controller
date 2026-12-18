FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DEVICE_DATABASE_PATH=/data/device.db

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/

RUN groupadd --system device \
    && useradd --system --gid device --home-dir /app --no-create-home device \
    && mkdir -p /data \
    && chown device:device /data

USER device

EXPOSE 8080
VOLUME ["/data"]

CMD ["python", "-m", "app.main"]
