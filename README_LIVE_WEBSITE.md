# PCB Vision Inspector — Start the Live AI Backend

**Public website:** https://codewithomsai77.github.io/PCB-Vision-Inspector/

The **website itself is hosted on GitHub Pages and stays online**. These commands turn on **real YOLO11n defect detection**, which runs from your Windows laptop through FastAPI and Tailscale Funnel.

> **Requirements:** The laptop must be on and awake, connected to the internet, and signed in to Tailscale. The trained `best.pt` must exist at `outputs\pcb_clean_group_60e\weights\best.pt`. Keep both PowerShell windows open while you want visitors to run detections.

## Window 1 — Start FastAPI + YOLO11n

Open **PowerShell Window 1** and copy/paste:

```powershell
cd "D:\Programming Languages\PYTHON\PCB Vision Inspector"
.\.venv\Scripts\Activate.ps1
$env:PCB_PUBLIC = "1"
python -m uvicorn phase2.app:app --host 127.0.0.1 --port 8000
```

**Expected message:**

```text
Uvicorn running on http://127.0.0.1:8000
```

Do **not** close this window.

## Window 2 — Make the backend public

Ensure the **Tailscale Windows app shows Connected**.

Open a **second PowerShell window** and copy/paste:

```powershell
& "C:\Program Files\Tailscale\tailscale.exe" funnel 8000
```

**Expected message:**

```text
Available on the internet:

https://omsai.tail55d6e2.ts.net/
|-- proxy http://127.0.0.1:8000

Press Ctrl+C to exit.
```

Do **not** close this window.

## Verify

1. Open **https://codewithomsai77.github.io/PCB-Vision-Inspector/**.
2. Refresh the page (`Ctrl+Shift+R` if needed).
3. Confirm the status says **AI model connected**.
4. Upload a PCB image and click **Analyze PCB image**. Bounding boxes and scores should appear.

You can also check the local checkpoint using a **third** PowerShell window:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
```

The `model_available` value should be `True`. `model_loaded: False` before the first prediction is normal.

## Turn off AI detection

1. In **PowerShell Window 2**, press **Ctrl+C** to stop Funnel.
2. In **PowerShell Window 1**, press **Ctrl+C** to stop Uvicorn.

The GitHub Pages website will **still open**, but **AI detection will not work** until you restart these two processes.

## Troubleshooting

| Problem | Action |
|---|---|
| `tailscale` is not recognized | Use the full executable path in Window 2 above. |
| Website says `Server unavailable` | Check that both PowerShell windows are running, Tailscale is connected, and the Funnel URL is unchanged. |
| Website says `Checkpoint missing` | Check that `outputs\pcb_clean_group_60e\weights\best.pt` exists, or configure `PCB_MODEL_PATH` before starting Uvicorn. |
| Port 8000 already in use | Stop the previous Uvicorn process before starting a new one. |
| Site loads, but Analyze fails | Inspect the error message in the website and logs in Window 1; confirm a test image succeeds locally. |

**Public-access warning:** Funnel exposes the inference API to the internet. Do not upload confidential PCB designs or leave the backend running unattended. Your project has basic per-IP rate limiting and a single inference slot, but these are not comprehensive security or cost controls.

**Note:** The public site's backend address is currently configured as `https://omsai.tail55d6e2.ts.net`. If your Tailscale hostname changes, the GitHub Pages build configuration needs to be updated before detections work again.
