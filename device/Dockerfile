FROM python:3.11-slim AS protobuf-generator

WORKDIR /source

RUN python -m pip install --no-cache-dir grpcio-tools==1.80.1

COPY proto/device.proto ./proto/device.proto
COPY tools/generate_protobuf.py ./tools/generate_protobuf.py

RUN python tools/generate_protobuf.py \
    --proto /source/proto/device.proto \
    --output-dir /generated

FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DEVICE_DATABASE_PATH=/data/device.db

WORKDIR /app

COPY device/requirements.txt ./requirements.txt
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY device/app/ ./app/
COPY --from=protobuf-generator /generated/device_pb2.py ./app/grpc_server/device_pb2.py
COPY --from=protobuf-generator /generated/device_pb2_grpc.py ./app/grpc_server/device_pb2_grpc.py

RUN groupadd --system device \
    && useradd --system --gid device --home-dir /app --no-create-home device \
    && mkdir -p /data \
    && chown device:device /data

USER device

EXPOSE 8080
VOLUME ["/data"]

CMD ["python", "-m", "app.main"]
