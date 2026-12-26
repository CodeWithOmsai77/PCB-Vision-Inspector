"""Phase 02 local inference API for PCB Vision Inspector.

The browser filters a stable set of candidates returned at 10% confidence.
This avoids re-running non-maximum suppression when the UI slider moves.
"""
from __future__ import annotations

import base64
import io
import logging
import os
import threading
import time
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from PIL import Image, ImageOps, UnidentifiedImageError

LOGGER = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent.parent
FRONTEND = Path(__file__).resolve().parent / "static"
MODEL_PATH = Path(os.getenv(
    "PCB_MODEL_PATH",
    str(ROOT / "outputs" / "pcb_clean_group_60e" / "weights" / "best.pt")
)).expanduser()

MAX_BYTES = 12 * 1024 * 1024
MAX_PIXELS = 20_000_000
MAX_EDGE = 2200
CANDIDATE_CONFIDENCE = 0.10
CLASS_NAMES = (
    "Missing hole", "Mouse bite", "Open circuit",
    "Short", "Spur", "Spurious copper",
)
COLORS = ("#059669", "#2563eb", "#d97706", "#e11d48", "#7c3aed", "#0891b2")
SUPPORTED_FORMATS = frozenset(("JPEG", "PNG", "WEBP"))
SAMPLES = {
    "missing-hole": "Missing_hole.jpg",
    "mouse-bite": "Mouse_bite.jpg",
    "open-circuit": "Open_circuit.jpg",
    "short": "Short.jpg",
    "spur": "Spur.jpg",
    "spurious-copper": "Spurious_copper.jpg",
}

# Serialize access to a single model instance. Parallel inference calls are not
# guaranteed to be thread-safe in every Ultralytics/backend configuration.
_MODEL_LOCK = threading.Lock()
Image.MAX_IMAGE_PIXELS = MAX_PIXELS
_ALLOWED_ORIGINS = [origin.strip().rstrip("/") for origin in
                    os.getenv("PCB_ALLOWED_ORIGINS", "https://codewithomsai77.github.io").split(",")
                    if origin.strip()]
_RATE_LOCK = threading.Lock()
_CALL_TIMES: dict[str, list[float]] = {}
_PUBLIC_RATE_LIMIT = int(os.getenv("PCB_RATE_LIMIT_PER_MINUTE", "6"))
_INFERENCE_SLOT = threading.BoundedSemaphore(1)


app = FastAPI(
    title="PCB Vision Inspector API",
    version="0.3.0",
    docs_url="/api/docs",
    redoc_url=None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
    allow_credentials=False,
)


def check_public_rate(request: Request):
    if os.getenv("PCB_PUBLIC", "0") != "1":
        return
    address = request.client.host if request.client else "unknown"
    now = time.monotonic()
    with _RATE_LOCK:
        # Remove inactive entries to avoid retaining old IP keys.
        if len(_CALL_TIMES) > 1000:
            for key in list(_CALL_TIMES):
                _CALL_TIMES[key] = [t for t in _CALL_TIMES[key] if now - t < 60]
                if not _CALL_TIMES[key]:
                    del _CALL_TIMES[key]
        recent = [t for t in _CALL_TIMES.get(address, []) if now - t < 60]
        if len(recent) >= _PUBLIC_RATE_LIMIT:
            raise HTTPException(
                status_code=429,
                detail="Rate limit reached. Try again in one minute."
            )
        recent.append(now)
        _CALL_TIMES[address] = recent


@lru_cache(maxsize=1)
def load_model():
    if not MODEL_PATH.is_file():
        raise FileNotFoundError("Model checkpoint is missing")
    from ultralytics import YOLO
    return YOLO(str(MODEL_PATH))


@app.get("/")
def homepage():
    return FileResponse(FRONTEND / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/styles.css")
def styles():
    return FileResponse(
        FRONTEND / "styles.css", media_type="text/css",
        headers={"Cache-Control": "no-store"}
    )


@app.get("/app.js")
def javascript():
    return FileResponse(
        FRONTEND / "app.js", media_type="application/javascript",
        headers={"Cache-Control": "no-store"}
    )


@app.get("/favicon.svg")
def favicon():
    return FileResponse(FRONTEND / "favicon.svg", media_type="image/svg+xml")


@app.get("/favicon.ico")
def legacy_favicon():
    return RedirectResponse(url="/favicon.svg", status_code=307)


@app.get("/api/health")
def health(response: Response):
    response.headers["Cache-Control"] = "no-store"
    exists = MODEL_PATH.is_file()
    return {
        "status": "checkpoint_available" if exists else "missing_model",
        "model_available": exists,
        "model_name": MODEL_PATH.name,
        "model_loaded": load_model.cache_info().currsize > 0,
    }


@app.get("/api/ready")
def readiness():
    if not MODEL_PATH.is_file():
        raise HTTPException(status_code=503, detail="Model checkpoint is missing.")
    return {"status": "ready"}


@app.get("/api/samples")
def samples():
    sample_dir = ROOT / "outputs" / "dataset_samples"
    return [
        {
            "id": slug,
            "label": label,
            "available": (sample_dir / filename).is_file(),
            "url": f"/api/sample/{slug}",
        }
        for (slug, filename), label in zip(SAMPLES.items(), CLASS_NAMES)
    ]


@app.get("/api/sample/{sample_id}")
def sample_image(sample_id: str):
    filename = SAMPLES.get(sample_id)
    if filename is None:
        raise HTTPException(status_code=404, detail="Unknown sample.")
    path = ROOT / "outputs" / "dataset_samples" / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Sample is not installed.")
    return FileResponse(path, media_type="image/jpeg")


def decode_image(data: bytes) -> tuple[Image.Image, tuple[int, int]]:
    try:
        with Image.open(io.BytesIO(data)) as source:
            if source.format not in SUPPORTED_FORMATS:
                raise HTTPException(status_code=415, detail="The file is not a supported image format.")
            source.verify()

        with Image.open(io.BytesIO(data)) as source:
            original_size = source.size
            if source.width * source.height > MAX_PIXELS:
                raise HTTPException(
                    status_code=413,
                    detail="Image dimensions are too large. Maximum is 20 megapixels."
                )
            image = ImageOps.exif_transpose(source).convert("RGB")
            if max(image.size) > MAX_EDGE:
                image.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)
            image.load()
            return image, original_size
    except HTTPException:
        raise
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        UnidentifiedImageError,
        ValueError,
        OSError,
    ) as exc:
        raise HTTPException(status_code=400, detail="Invalid, damaged, or unsupported image.") from exc


def infer(image: Image.Image) -> tuple[list[dict], int]:
    started = time.perf_counter()
    with _MODEL_LOCK:
        model = load_model()
        results = model.predict(
            source=image,
            conf=CANDIDATE_CONFIDENCE,
            iou=0.45,
            imgsz=640,
            verbose=False,
        )
    detections = []
    for box in results[0].boxes:
        cls = int(box.cls[0].item())
        if cls < 0 or cls >= len(CLASS_NAMES):
            continue
        xyxy = [round(float(v), 2) for v in box.xyxy[0].tolist()]
        x1, y1, x2, y2 = xyxy
        xyxy = [
            max(0, min(image.width, x1)), max(0, min(image.height, y1)),
            max(0, min(image.width, x2)), max(0, min(image.height, y2))
        ]
        detections.append({
            "id": f"d{len(detections) + 1}",
            "class_id": cls,
            "label": CLASS_NAMES[cls],
            "color": COLORS[cls],
            "confidence": round(float(box.conf[0].item()), 4),
            "box": xyxy,
        })
    detections.sort(key=lambda detection: detection["confidence"], reverse=True)
    elapsed_ms = round((time.perf_counter() - started) * 1000)
    return detections, elapsed_ms


@app.post("/api/predict")
async def predict(request: Request, file: UploadFile = File(...)):
    check_public_rate(request)
    # Public instances are constrained by per-IP best-effort rate limiting and a single inference slot.
    if file.content_type not in ("image/png", "image/jpeg", "image/webp"):
        raise HTTPException(status_code=415, detail="Upload a PNG, JPG, or WebP file.")
    data = await file.read(MAX_BYTES + 1)
    await file.close()
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds the 12 MB limit.")

    image, original_size = await run_in_threadpool(decode_image, data)
    if not _INFERENCE_SLOT.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="Inspector is busy; retry shortly.")
    try:
        detections, elapsed_ms = await run_in_threadpool(infer, image)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail="Checkpoint missing. Set PCB_MODEL_PATH to your trained best.pt.",
        ) from exc
    except Exception as exc:
        LOGGER.exception("PCB model inference failed")
        raise HTTPException(
            status_code=500,
            detail="Model inference failed. Check the PowerShell server log.",
        ) from exc
    finally:
        _INFERENCE_SLOT.release()

    # Lightweight preview matches the exact pixels/coordinates used by the model.
    # The browser renders interactive boxes and exports a labeled PNG itself.
    out = io.BytesIO()
    image.save(out, format="JPEG", quality=90, optimize=True)
    return Response(
        content=__import__("json").dumps({
            "preview": "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode("ascii"),
            "width": image.width,
            "height": image.height,
            "original_width": original_size[0],
            "original_height": original_size[1],
            "candidate_floor": CANDIDATE_CONFIDENCE,
            "total_candidates": len(detections),
            "inference_ms": elapsed_ms,
            "model": "YOLO11n / cleaned dataset",
            "detections": detections,
        }),
        media_type="application/json",
        headers={"Cache-Control": "no-store"},
    )
