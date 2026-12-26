# Deploy PCB Vision Inspector — GitHub Pages + Python API

## Status and important dependency

The source repository includes a complete deployable **frontend** and a Docker-based **inference API**. The frontend can run from GitHub Pages at:

```
https://codewithomsai77.github.io/PCB-Vision-Inspector/
```

This URL is only live **after the Pages deployment succeeds**. The frontend cannot run YOLO by itself. **Do not call this a working AI demo** until the API has a trained model checkpoint and an end-to-end uploaded-image test succeeds.

The pretrained YOLO11n weights you need are located locally at:
`outputs/pcb_clean_group_60e/weights/best.pt`.
They are excluded by `.gitignore` and not available in the repository. The owner must make the **trained checkpoint** accessible to the cloud backend through a direct HTTPS file URL; generic `yolo11n.pt` is **not** an equivalent checkpoint.

## 1. Enable GitHub Pages once

In GitHub open the repository **Settings → Pages → Build and deployment → Source → GitHub Actions**. The workflow `.github/workflows/publish-pages.yml` builds and deploys the frontend. In **Actions**, run **Publish PCB Inspector to GitHub Pages** manually if it did not trigger after enabling Pages.

If the site displays "Backend setup required", the frontend is live but **detection is unavailable**. This is intentional: there are no fabricated results.

## 2. Host the trained model securely

On Windows PowerShell, from your project root:

```powershell
Get-FileHash "outputs\pcb_clean_group_60e\weights\best.pt" -Algorithm SHA256
```

Upload the checkpoint to a storage service that provides a **direct HTTPS download URL**. Suitable examples include a private object-storage bucket with a download endpoint or a model repository on Hugging Face. If private, arrange a long-lived read token and set `PCB_MODEL_TOKEN` as a hosting secret.

Do **not** commit the model to GitHub and do not paste access tokens in README or public code. If the URL expires, the service will not restart successfully when redeployed.

## 3. Deploy FastAPI on Render

- Connect the **Render** app/account and link this GitHub repository.
- Create a **Blueprint** from the root `render.yaml`, or manually create a Docker web service using `deployment/backend/Dockerfile`.
- Review the **paid** `standard` CPU instance plan before authorizing any charge. Free/small plans may run out of RAM with PyTorch.
- Set `PCB_MODEL_URL` to the direct HTTPS checkpoint download URL.
- Set `PCB_MODEL_SHA256` to the checksum from Step 2. An empty value skips the integrity check; using it is strongly recommended.
- Set `PCB_MODEL_TOKEN` only if your model host requires bearer authentication.
- Keep `PCB_MODEL_PATH=/app/model/best.pt` and `PCB_ALLOWED_ORIGINS=https://codewithomsai77.github.io`.
- Render runs a container on port `$PORT`. The Docker startup script downloads and verifies the checkpoint before Uvicorn starts.

Verify the backend:

```
https://YOUR-ACTUAL-RENDER-SERVICE.onrender.com/api/ready
```

Expected: HTTP 200 and `{"status":"ready"}`. A 200 only confirms checkpoint presence, not model inference.

## 4. Connect GitHub Pages to the backend

Copy the **actual** Render service URL (without trailing slash). In the GitHub repository, go to **Settings → Secrets and variables → Actions → Variables → New repository variable**:

- Name: `PCB_API_BASE_URL`
- Value: `https://YOUR-ACTUAL-RENDER-SERVICE.onrender.com`

Do not guess the service URL. Then run **Actions → Publish PCB Inspector to GitHub Pages → Run workflow**.

The build injects the URL into the static HTML. The frontend calls the hosted FastAPI API. The Python server permits the GitHub Pages HTTPS origin through CORS.

## 5. End-to-end acceptance check

Open the actual GitHub Pages URL, confirm "Local model available" means the **remote** checkpoint is available (the label may still say "Local" for historical reasons), upload a known PCB defect sample, click **Analyze**, verify labeled boxes and counts, change confidence to 50%, then export the PNG/JSON report.

On the host, check errors and latency. A 429 means the single-model inference slot is busy or the per-IP limit was reached; a 503 indicates a checkpoint problem.

## Security and limitations

- Public rate limiting is a **best-effort in-memory limiter**. It is not a substitute for a reverse-proxy rate limit, service authentication, quota protection, monitoring, cost limits or a WAF.
- The API sets a 12 MB file limit and a 20-megapixel decoded-image limit; inference concurrency is one.
- The API transmits the image over HTTPS and does not save uploads to disk. Do not claim that a host never observes or logs request data.
- The site should remain a research prototype until independently tested on representative production boards.
- Review the Ultralytics licensing requirements (AGPL-3.0 or an appropriate commercial license) before publicly serving the model.
- GitHub Pages can only publish static assets. It cannot execute the Python API.

## Local regression

```powershell
python -m pip install pytest httpx
python -m pytest phase2/tests/test_api.py -q
node --check phase2/static/app.js
python deployment/pages/build.py
```

No paid hosting service, secret, or production model is created just by committing these files.
