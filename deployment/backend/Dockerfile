FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    YOLO_CONFIG_DIR=/tmp/ultralytics \
    MPLCONFIGDIR=/tmp/matplotlib \
    PCB_MODEL_PATH=/app/model/best.pt \
    PCB_PUBLIC=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 libgomp1 ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY phase2/requirements.txt /app/phase2/requirements.txt

# CPU-only PyTorch avoids unnecessary CUDA packages on cloud CPU instances.
RUN python -m pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu \
    && python -m pip install --no-cache-dir -r /app/phase2/requirements.txt

COPY phase2/ /app/phase2/
COPY outputs/dataset_samples/ /app/outputs/dataset_samples/
COPY deployment/backend/bootstrap.py /app/deployment/backend/bootstrap.py

RUN useradd --create-home --uid 10001 inspector \
    && mkdir -p /app/model && chown -R inspector:inspector /app/model /tmp
USER inspector

EXPOSE 10000
CMD ["sh", "-c", "python deployment/backend/bootstrap.py && exec python -m uvicorn phase2.app:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1"]
