# Phase 02 · PCB Vision Inspector v0.3

A local **FastAPI + Ultralytics YOLO11n** inspection interface. This is a real inference application, not a static demonstration. It uses your trained clean-split checkpoint and keeps all Phase 01 training data and metrics unchanged.

## Run on Windows

In a fresh PowerShell window, from the repository root:

```powershell
cd "D:\Programming Languages\PYTHON\PCB Vision Inspector"
git pull origin main
.\.venv\Scripts\Activate.ps1
python -m pip install -r phase2/requirements.txt
Test-Path "outputs\pcb_clean_group_60e\weights\best.pt"
python -m uvicorn phase2.app:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. The `Test-Path` command must report `True`. If the file lives elsewhere, run `$env:PCB_MODEL_PATH="D:\path\to\best.pt"` before starting Uvicorn. Restart the Python server after pulling changes; then hard-refresh the browser with `Ctrl+Shift+R`.

## Inspect an image

1. Upload a JPG/PNG/WebP, drag and drop it, or click **Use sample PCB image** (uses the repository's missing-hole dataset example).
2. Select **Analyze PCB image**. The backend checks and normalizes the file, applies EXIF orientation, resizes the long edge to at most 2,200 pixels, and performs YOLO11n inference at 640 input resolution.
3. Adjust **Detection confidence** any time between 10% and 90%. The browser immediately filters a **fixed** candidate set inferred at a 10% floor. The model is **not rerun** while moving the slider. This stabilizes high-confidence candidates across threshold changes.
4. Click any detection row or overlay for a visual highlight; use **Detection overlays**, **Zoom**, and **Full screen** to inspect.
5. Export annotated PNG or JSON. Both exports reflect the *currently selected threshold*. The JSON includes threshold, source filename, processed image dimensions, inference time, and the visible detections.

**Important:** 10% is a deliberately permissive candidate floor, not a recommended defect-confidence level. Low-confidence predictions are likely to contain false positives. A blank result means "nothing over the selected threshold", not that the PCB passed inspection.

## Local architecture

```
phase2/
  app.py                      FastAPI routes, validation, local YOLO inference
  static/index.html           Semantic accessible application layout
  static/styles.css           Responsive offline-capable design system
  static/app.js               Client-side viewer, filtering, export and states
  static/favicon.svg          Brand/favicon
  tests/test_api.py           Backend endpoint and validation regression tests
  requirements.txt            Runtime dependencies
```

### Endpoints

- `GET /`, `GET /styles.css`, `GET /app.js`, `GET /favicon.svg` — app assets
- `GET /api/health` — availability of model checkpoint (*not* guaranteed inference success)
- `GET /api/samples`, `GET /api/sample/{sample_id}` — bundled dataset examples
- `POST /api/predict` — multipart image file, normalized JPEG preview, processed dimensions, six-class detection candidates, elapsed inference time
- `GET /api/docs` — local interactive API docs

### Operational notes

- Single-process local inference uses a thread lock around the YOLO model, preventing concurrent model access.
- Images stay in memory and are not saved to the repo by the API.
- Inputs must be supported image types, up to 12 MB and 20 million source pixels.
- Avoid more than one Uvicorn worker per GPU. The single-worker default is deliberate.
- If `GET /favicon.ico` appears as 404 in older browser sessions, clear the browser cache; the new version provides `/favicon.svg`.
- The model is not stored on GitHub, and there is **no public production deployment yet**. GitHub Pages cannot execute PyTorch.
- Running this on a publicly accessible domain requires authentication, resource controls, privacy policy, and secure model deployment.

## Checks

Run backend API tests (no browser required):

```powershell
python -m pip install pytest httpx
python -m pytest phase2/tests/test_api.py -q
```

To run the full Chromium UI suite as well:

```powershell
python -m pip install playwright
python -m playwright install chromium
python -m pytest phase2/tests/test_ui.py -q
```

Run JavaScript syntax check when Node is installed:

```powershell
node --check phase2/static/app.js
```

CI runs the same checks on GitHub. They verify validation and protocol behavior with fake inference, not model precision or a real trained checkpoint.

## Evaluation disclaimer

Final held-out cleaned test: **93.04% precision**, **82.50% recall**, **89.25% mAP@50**, **44.82% mAP@50–95** on **84 images / 341 defect instances**. These are detector metrics, not percent classification accuracy. Cross-split filename-family overlap was removed, but design-level independence of physical PCB images remains unverified. This is an experimental assistant, not certified manufacturing QA.
