FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CONTROLLER_DATABASE_PATH=/data/controller.db

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/

RUN groupadd --system controller \
    && useradd --system --gid controller --home-dir /app --no-create-home controller \
    && mkdir -p /data \
    && chown controller:controller /data

USER controller

EXPOSE 8000
VOLUME ["/data"]

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
