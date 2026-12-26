# Phase 02 — PCB Vision Inspector web application

A responsive, locally hosted inference web app using the **clean-split YOLO11n checkpoint**. Phase 01 data, models, and metrics remain unchanged.

## Run locally (Windows PowerShell)

From the repository root:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r phase2/requirements.txt
Test-Path "outputs\pcb_clean_group_60e\weights\best.pt"
python -m uvicorn phase2.app:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**.

If your weights are elsewhere, set `$env:PCB_MODEL_PATH="D:\path\to\best.pt"` before starting Uvicorn. The model loads on the first prediction. The health indicator checks checkpoint *presence*, not a successful GPU load.

## Features

- Responsive desktop/mobile interface, drag-and-drop or file-picker upload
- PNG/JPEG/WebP inputs, max 12 MB; image decoding and image-size constraints
- Six class YOLO11n predictions, confidence threshold 10–90%
- Annotated PNG, per-region confidence, total detections and class counts
- Client-side JSON report and annotated-image download
- Server-side inference; **not** a fake browser-only model
- Missing checkpoint and invalid upload errors

## Security and limitations

- Keep `best.pt` local/private. GitHub ignores `*.pt`.
- Public deployment requires a Python host capable of running PyTorch, uploading the checkpoint securely, setting `PCB_MODEL_PATH`, and adding auth, request rate limiting, file-retention and privacy controls appropriate for the deployment.
- This version is intended for trusted/local use, **not an unauthenticated public inference endpoint**.
- Never use GitHub Pages alone for inference: it serves static assets, not Python.
- Use `--host 127.0.0.1` unless the service has been intentionally secured.
- Test mAP@50 89.25%, precision 93.04%, recall 82.50%, mAP@50–95 44.82% on 84 held-out images. This is **not** a model accuracy percentage. Filename-family overlap was addressed but physical board-design independence was not verified.
- This application is an experimental aid, not a certified PCB quality-control system.

## Deployment and releases

When the backend is deployed and externally validated, add the **actual deployed URL** to the GitHub repository About → Website and create a GitHub Release (for example `v0.2.0`) linking to it. Do not advertise a deployment or release URL before either exists.
