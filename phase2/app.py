"""PCB Vision Inspector — Phase 02 inference API."""
from __future__ import annotations

import base64
import io
import os
from collections import Counter
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from PIL import Image, ImageDraw, ImageFont, UnidentifiedImageError

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = Path(__file__).resolve().parent / "static"
DEFAULT_MODEL = ROOT / "outputs" / "pcb_clean_group_60e" / "weights" / "best.pt"
MODEL_PATH = Path(os.getenv("PCB_MODEL_PATH", str(DEFAULT_MODEL))).expanduser()
MAX_BYTES = 12 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 25_000_000
CLASS_NAMES = ("Missing hole", "Mouse bite", "Open circuit", "Short", "Spur", "Spurious copper")
COLORS = ("#34d399", "#60a5fa", "#fbbf24", "#fb7185", "#c4b5fd", "#2dd4bf")

app = FastAPI(title="PCB Vision Inspector", version="0.2.0", docs_url="/api/docs")


@lru_cache(maxsize=1)
def load_model():
    if not MODEL_PATH.is_file():
        raise FileNotFoundError(f"Model checkpoint not found: {MODEL_PATH}")
    from ultralytics import YOLO
    return YOLO(str(MODEL_PATH))


def inspect(image: Image.Image, threshold: float) -> dict:
    model = load_model()
    result = model.predict(source=image, conf=threshold, iou=0.45, imgsz=640, verbose=False)[0]
    predictions = []
    for box in result.boxes:
        cls_id = int(box.cls[0].item())
        if not 0 <= cls_id < len(CLASS_NAMES):
            continue
        xyxy = [round(float(v), 1) for v in box.xyxy[0].tolist()]
        predictions.append({
            "class_id": cls_id,
            "label": CLASS_NAMES[cls_id],
            "confidence": round(float(box.conf[0].item()), 4),
            "box": xyxy
        })
    predictions.sort(key=lambda x: x["confidence"], reverse=True)

    annotated = image.copy()
    draw = ImageDraw.Draw(annotated)
    font = ImageFont.load_default()
    width = max(2, round(min(image.size) / 300))
    for pred in predictions:
        x1, y1, x2, y2 = pred["box"]
        color = COLORS[pred["class_id"]]
        draw.rectangle((x1, y1, x2, y2), outline=color, width=width)
        caption = f'{pred["label"]} {pred["confidence"]:.0%}'
        bbox = draw.textbbox((x1, y1), caption, font=font)
        tw, th = bbox[2] - bbox[0] + 12, bbox[3] - bbox[1] + 8
        label_y = max(0, y1 - th)
        draw.rectangle((x1, label_y, x1 + tw, label_y + th), fill=color)
        draw.text((x1 + 6, label_y + 4), caption, fill="#07121d", font=font)

    output = io.BytesIO()
    annotated.save(output, format="PNG", optimize=True)
    counts = Counter(p["label"] for p in predictions)
    return {
        "image": "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii"),
        "width": image.width,
        "height": image.height,
        "total": len(predictions),
        "classes_found": len(counts),
        "counts": dict(counts),
        "detections": predictions,
        "model": "YOLO11n — clean source-family split"
    }


@app.get("/")
def homepage():
    return FileResponse(FRONTEND / "index.html")


@app.get("/styles.css")
def styles():
    return FileResponse(FRONTEND / "styles.css", media_type="text/css")


@app.get("/app.js")
def javascript():
    return FileResponse(FRONTEND / "app.js", media_type="application/javascript")


@app.get("/api/health")
def health():
    # Readiness means the checkpoint file is available, not that GPU inference has been tested.
    return {"status": "ready" if MODEL_PATH.is_file() else "missing_model",
            "model_available": MODEL_PATH.is_file(), "model": MODEL_PATH.name}


@app.post("/api/predict")
async def predict(file: UploadFile = File(...), confidence: float = Form(0.35)):
    if not 0.1 <= confidence <= 0.9:
        raise HTTPException(status_code=422, detail="Confidence must be between 0.1 and 0.9.")
    if file.content_type not in ("image/png", "image/jpeg", "image/webp"):
        raise HTTPException(status_code=415, detail="Upload a PNG, JPEG, or WebP image.")
    data = await file.read(MAX_BYTES + 1)
    await file.close()
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds 12 MB.")
    try:
        with Image.open(io.BytesIO(data)) as source:
            source.verify()
        with Image.open(io.BytesIO(data)) as source:
            image = source.convert("RGB")
    except (UnidentifiedImageError, ValueError, OSError, Image.DecompressionBombError):
        raise HTTPException(status_code=400, detail="Invalid or unsupported image file.")
    if max(image.size) > 2200:
        image.thumbnail((2200, 2200), Image.Resampling.LANCZOS)
    try:
        return await run_in_threadpool(inspect, image, confidence)
    except FileNotFoundError:
        raise HTTPException(status_code=503, detail="Model checkpoint missing. Set PCB_MODEL_PATH to your best.pt.")
    except Exception:
        # Avoid exposing local paths or framework tracebacks to untrusted clients.
        raise HTTPException(status_code=500, detail="Inference failed. Check application server logs.")
