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
    CONTROLLER_DATABASE_PATH=/data/controller.db

WORKDIR /app

COPY controller/requirements.txt ./requirements.txt
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY controller/app/ ./app/
COPY --from=protobuf-generator /generated/device_pb2.py ./app/grpc_client/device_pb2.py
COPY --from=protobuf-generator /generated/device_pb2_grpc.py ./app/grpc_client/device_pb2_grpc.py

RUN groupadd --system controller \
    && useradd --system --gid controller --home-dir /app --no-create-home controller \
    && mkdir -p /data \
    && chown controller:controller /data

USER controller

EXPOSE 8000
VOLUME ["/data"]

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
