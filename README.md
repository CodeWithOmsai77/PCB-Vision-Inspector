<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:052E2B,45:047857,100:34D399&height=210&section=header&text=PCB%20Vision%20Inspector&fontSize=42&fontColor=FFFFFF&fontAlignY=36&desc=AI-Powered%20PCB%20Defect%20Detection&descAlignY=60&descSize=18" width="100%" alt="PCB Vision Inspector — AI-powered PCB defect detection" />

<p>
  <img src="https://img.shields.io/badge/Phase-01%20Evaluation%20Complete-059669?style=for-the-badge" alt="Phase 01 evaluation complete" />
  <img src="https://img.shields.io/badge/Model-YOLO11n-0F766E?style=for-the-badge" alt="YOLO11n" />
  <img src="https://img.shields.io/badge/Framework-PyTorch-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white" alt="PyTorch" />
  <img src="https://img.shields.io/badge/Language-Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Task-Object%20Detection-2563EB?style=for-the-badge" alt="Object detection" />
</p>

[**Open Live Website — PCB Vision Inspector**](https://codewithomsai77.github.io/PCB-Vision-Inspector/)

**Small PCB defects. Big manufacturing consequences.**

An experimental computer-vision system that detects and localizes six categories of printed circuit board defects using a YOLO11n object-detection model.

[Dataset](#-dataset--preparation) · [Final Results](#-clean-split-results) · [Baseline](#-baseline-results) · [Predictions](#-prediction-showcase) · [Setup](#-getting-started) · [Roadmap](#-whats-next)

</div>

---


> **Phase 02 · Live PCB Inspector:** [Open the interactive website](https://codewithomsai77.github.io/PCB-Vision-Inspector/). The static frontend is hosted on GitHub Pages. AI detection uses your trained `best.pt` on the Windows laptop through FastAPI and Tailscale Funnel. **The website stays online when the laptop is off, but AI inference is available only while both local processes are running.** The project remains experimental, not a manufacturing certification tool.

## Live website

[**Launch PCB Vision Inspector**](https://codewithomsai77.github.io/PCB-Vision-Inspector/)

**To enable AI detection whenever you turn on your laptop:**

1. Connect Tailscale and open a first PowerShell terminal.
2. Start the FastAPI model server:

```powershell
cd "D:\Programming Languages\PYTHON\PCB Vision Inspector"
.\.venv\Scripts\Activate.ps1
$env:PCB_PUBLIC = "1"
python -m uvicorn phase2.app:app --host 127.0.0.1 --port 8000
```

3. In a **second PowerShell terminal**, make that running server publicly accessible:

```powershell
& "C:\Program Files\Tailscale\tailscale.exe" funnel 8000
```

4. Keep **both terminal windows open** and your laptop awake while visitors use AI detection. Then open the [website](https://codewithomsai77.github.io/PCB-Vision-Inspector/) and confirm **AI model connected** before uploading a test PCB image.

The expected HTTPS backend endpoint is `https://omsai.tail55d6e2.ts.net`. If Tailscale changes that address, you must update the GitHub Pages backend URL as well. Public Funnel access allows anyone with the address to submit requests; do not use sensitive images and disable Funnel when not needed.

**Deployment resources:** [Live website startup/shutdown guide](README_LIVE_WEBSITE.md) · [Pages publishing workflow](.github/workflows/publish-pages.yml) · [Phase 02 implementation and local tests](phase2/README.md) · [Optional cloud deployment guide](deployment/README.md).

## 🔍 Project Overview

A solder bridge, a broken trace, or a missing hole can compromise a printed circuit board. Detecting these defects reliably is an important part of PCB quality inspection.

**PCB Vision Inspector** explores how deep learning can assist this process. The project uses labeled PCB images to train a YOLO11n model to identify defect classes and predict their locations with bounding boxes and confidence scores.

### ⚙️ How the detection pipeline works

<div align="center">

`PCB Images`　→　`Dataset Validation`　→　`YOLO11n Training`　→　`Model Evaluation`　→　`Defect Predictions`

</div>

1. **Input data** — PCB images and YOLO-format bounding-box annotations.
2. **Validation** — checks image/label pairing, annotation format, class IDs, normalized coordinates, and box geometry.
3. **Training** — fine-tunes a pretrained YOLO11n model on the training split.
4. **Evaluation** — selects a checkpoint on the validation split and measures final performance on the separately allocated test split.
5. **Prediction** — draws predicted defect boxes and reports confidence scores.

> **Current status — Phase 01 evaluation complete:** After identifying leakage in the original split, YOLO11n was retrained using a source-filename-family-separated dataset. **Clean-split final test: 89.25% mAP@50, 93.04% precision, 82.50% recall.** Phase 02 is an interactive inspection application. The model is experimental, not production-certified.

## 🧩 Defects the model targets

The model uses six defect classes from the PKU-Market-PCB dataset.

| ID | Defect category | What it represents |
|---:|---|---|
| 0 | **Missing hole** | A required hole is absent |
| 1 | **Mouse bite** | An irregular cut or bite along a copper/board edge |
| 2 | **Open circuit** | A break in a conductive path |
| 3 | **Short** | An unintended electrical connection between conductive regions |
| 4 | **Spur** | An unwanted protrusion of copper |
| 5 | **Spurious copper** | Unwanted copper material in an area that should be clear |

## 📦 Dataset & Preparation

**Dataset:** PKU-Market-PCB (Data enhanced version) · **Annotation:** YOLO-format object detection · **Classes:** 6

### Current experiment: cleaned, source-family-separated data

Audit findings: the original validation and test sets contained augmented versions of source images also present in training. In addition, `train/images/train1/` held **1,333 byte-identical duplicates** of main training images, without labels in their expected nested locations. The cleaned experiment excluded this folder and created new splits from the **2,772 root training images**, assigning each filename family to exactly one split.

| Split | Source-image families | Images | Role |
|---|---:|---:|---|
| Training | **483** | **1,932** | Model fitting; includes augmented variants |
| Validation | **126** | **126** | Model selection |
| Test | **84** | **84** | Final held-out evaluation |
| **Total** | **693** | **2,142** | |

**Split checks:** zero cross-split filename-family overlaps and zero exact-image hash collisions across distinct filename families in the input audit. Validation/test use unsuffixed original images only; all related augmented variants stay in training if their source family is assigned there. The original dataset was not altered.

**Limitation:** The split has not been verified at *physical PCB design / manufacturing-board identity* level. Differently named photographs might still depict the same board design. The test set contains only 84 images; results may not generalize to new PCB sources.

[Read split report](docs/clean_split_report.json).

### Historical original data

The initial dataset validator counted **3,504 top-level images** (2,772 training / 366 validation / 366 test) and **14,426 annotations**. The original test split was subsequently found to contain related source-image families across partitions, so its test results below are historical and **not independently reliable**.

Structural annotation checks cover readable images, image-label matching, five-value YOLO rows, finite normalized coordinates, class IDs 0–5, positive box sizes and box boundaries. Such checks do not verify semantic label correctness.

### Dataset class examples

<div align="center">
  <table>
    <tr>
      <td align="center"><img src="outputs/dataset_samples/Missing_hole.jpg" width="260" alt="Missing hole dataset example" /><br/><b>Missing hole</b></td>
      <td align="center"><img src="outputs/dataset_samples/Mouse_bite.jpg" width="260" alt="Mouse bite dataset example" /><br/><b>Mouse bite</b></td>
      <td align="center"><img src="outputs/dataset_samples/Open_circuit.jpg" width="260" alt="Open circuit dataset example" /><br/><b>Open circuit</b></td>
    </tr>
    <tr>
      <td align="center"><img src="outputs/dataset_samples/Short.jpg" width="260" alt="Short dataset example" /><br/><b>Short</b></td>
      <td align="center"><img src="outputs/dataset_samples/Spur.jpg" width="260" alt="Spur dataset example" /><br/><b>Spur</b></td>
      <td align="center"><img src="outputs/dataset_samples/Spurious_copper.jpg" width="260" alt="Spurious copper dataset example" /><br/><b>Spurious copper</b></td>
    </tr>
  </table>
</div>

## 🧠 Model & Training Configuration

| Parameter | Clean-split experiment (current) | Historical baseline |
|---|---|---|
| Model | Pretrained YOLO11n | Pretrained YOLO11n |
| Epochs | **60 completed** | 5 |
| Image size | 640 × 640 | 640 × 640 |
| Batch size | 4 initially, **8 after resume** | 4 |
| Data loading | **2 workers + disk cache** after resume | 0 workers |
| GPU | NVIDIA RTX 3050 Laptop GPU (4 GB) | NVIDIA RTX 3050 |
| Dataset | Clean group-separated split | Original overlapping split |
| Saved weights | `outputs/pcb_clean_group_60e/weights/best.pt` (local only) | `outputs/pcb_baseline/weights/best.pt` (local only) |

The new experiment resumed from a checkpoint with batch 8, 2 workers, disk caching and mixed precision. See [actual training configuration](outputs/pcb_clean_group_60e/args.yaml) and [60-epoch history](outputs/pcb_clean_group_60e/results.csv).

**Model files (`*.pt`) are intentionally not stored in GitHub.** The checked-in `src/predict.py` still references the historical baseline checkpoint; change its `model_path` to the clean-split checkpoint for new predictions.

[Training and evaluation workflow](docs/IMPROVE_DETECTION.md).

## 📊 Clean-Split Results

### Final test — 84 images and 341 annotated defect instances

<div align="center">
  <table>
    <tr>
      <td align="center"><h2>93.04%</h2><sub>PRECISION</sub></td>
      <td align="center"><h2>82.50%</h2><sub>RECALL</sub></td>
      <td align="center"><h2>89.25%</h2><sub>mAP@50</sub></td>
      <td align="center"><h2>44.82%</h2><sub>mAP@50–95</sub></td>
    </tr>
  </table>
</div>

**These are object-detection metrics, not classification accuracy.** mAP@50 is mean average precision at IoU 0.50; mAP@50–95 averages over stricter IoU thresholds.

### Validation vs. final test

| Metric | Validation: 126 images / 550 defects | Test: 84 images / 341 defects |
|---|---:|---:|
| Precision | **94.93%** | **93.04%** |
| Recall | **86.07%** | **82.50%** |
| mAP@50 | **92.09%** | **89.25%** |
| mAP@50–95 | **48.34%** | **44.82%** |

### Per-class final test metrics

| Defect class | Precision | Recall | mAP@50 | mAP@50–95 |
|---|---:|---:|---:|---:|
| Missing hole | 97.73% | 100.00% | 99.25% | 57.19% |
| Mouse bite | 92.17% | 78.57% | 87.21% | 43.59% |
| Open circuit | 88.78% | 80.36% | 87.73% | 44.32% |
| Short | 97.09% | 92.73% | 96.01% | 43.26% |
| Spur | 93.24% | 73.88% | 85.66% | 41.05% |
| Spurious copper | 89.23% | 69.49% | 79.66% | 39.50% |

**Remaining weaknesses:** spurious copper recall **69.49%** and spur recall **73.88%**. Stricter box localization is also less reliable than mAP@50 alone suggests.

### Training history

<div align="center">
  <img src="outputs/pcb_clean_group_60e/results.png" width="88%" alt="Clean-split YOLO11n training progress over 60 epochs" />
</div>

### Final test diagnostics

<table>
  <tr>
    <td align="center"><b>Confusion matrix</b><br/><img src="outputs/pcb_clean_group_60e_test_evaluation/confusion_matrix.png" width="100%" alt="Clean-split final test confusion matrix" /></td>
    <td align="center"><b>Normalized confusion matrix</b><br/><img src="outputs/pcb_clean_group_60e_test_evaluation/confusion_matrix_normalized.png" width="100%" alt="Normalized clean-split test confusion matrix" /></td>
  </tr>
</table>

<div align="center">
  <b>Precision–recall curve</b><br/>
  <img src="outputs/pcb_clean_group_60e_test_evaluation/BoxPR_curve.png" width="78%" alt="Clean-split final test precision–recall curve" />
</div>

[Test metrics JSON](outputs/pcb_clean_group_60e_test_evaluation/metrics.json) · [Validation metrics JSON](outputs/pcb_clean_group_60e_val_evaluation/metrics.json) · [Precision curve](outputs/pcb_clean_group_60e_test_evaluation/BoxP_curve.png) · [Recall curve](outputs/pcb_clean_group_60e_test_evaluation/BoxR_curve.png) · [F1 curve](outputs/pcb_clean_group_60e_test_evaluation/BoxF1_curve.png)

**Interpretation:** The detected filename-family leakage was removed before retraining, but design-level identity across different filenames has not been audited. Do not compare this test score directly to the historical baseline's test score: they use different splits and the historical test split was affected by leakage.

## 📊 Baseline Results

The historical five-epoch checkpoint was measured on the **original test split: 366 images and 1,307 annotated defects**. Source-image-family leakage was found afterward; these results are retained for historical transparency and are **not an independently valid test benchmark**.

<div align="center">
  <table>
    <tr>
      <td align="center"><h2>80.47%</h2><sub>PRECISION</sub></td>
      <td align="center"><h2>55.22%</h2><sub>RECALL</sub></td>
      <td align="center"><h2>62.16%</h2><sub>mAP@50</sub></td>
      <td align="center"><h2>29.41%</h2><sub>mAP@50–95</sub></td>
    </tr>
  </table>
</div>

| Metric | Test result | Meaning |
|---|---:|---|
| Precision | **80.47%** | Fraction of predicted detections that were correct |
| Recall | **55.22%** | Fraction of ground-truth objects detected |
| mAP@50 | **62.16%** | Mean average precision at IoU 0.50 |
| mAP@50–95 | **29.41%** | Mean average precision across IoU thresholds 0.50–0.95 |

**Historical result only:** The original split and the cleaned split differ, so these values do not support a direct before/after performance comparison.

### Training progress

<div align="center">
  <img src="outputs/pcb_baseline/results.png" width="88%" alt="YOLO11n baseline training and validation metrics over five epochs" />
</div>

### Original test-split diagnostics

<table>
  <tr>
    <td align="center"><b>Confusion Matrix</b><br/><img src="outputs/test_evaluation/confusion_matrix.png" width="100%" alt="Test-set confusion matrix" /></td>
    <td align="center"><b>Normalized Confusion Matrix</b><br/><img src="outputs/test_evaluation/confusion_matrix_normalized.png" width="100%" alt="Normalized test-set confusion matrix" /></td>
  </tr>
</table>

<div align="center">
  <b>Precision–Recall Curve</b><br/>
  <img src="outputs/test_evaluation/BoxPR_curve.png" width="78%" alt="Test-set precision recall curve" />
</div>

### Additional test-set metric plots

- [Precision curve](outputs/test_evaluation/BoxP_curve.png)
- [Recall curve](outputs/test_evaluation/BoxR_curve.png)
- [F1-confidence curve](outputs/test_evaluation/BoxF1_curve.png)

## 🖼️ Prediction Showcase

The following are saved model prediction outputs from the Phase 01 experiments. Bounding boxes, class labels, and confidence scores are model predictions; they are not independent confirmation that every marked region is defective.

<div align="center">
  <table>
    <tr>
      <td align="center"><img src="outputs/predictions/pcb_defect.jpg" width="390" alt="PCB prediction example" /><br/><b>PCB defect example</b></td>
      <td align="center"><img src="outputs/predictions/01_open_circuit_20_3.jpg" width="390" alt="Open circuit prediction example" /><br/><b>Open-circuit example</b></td>
    </tr>
    <tr>
      <td align="center"><img src="outputs/predictions/01_short_04_2.jpg" width="390" alt="Short prediction example" /><br/><b>Short example</b></td>
      <td align="center"><img src="outputs/predictions/Spurious_copper.jpg" width="390" alt="Spurious copper prediction example" /><br/><b>Spurious-copper example</b></td>
    </tr>
  </table>
</div>

## 🧪 Phase 02 — Website Testing Evidence

The following screenshots were converted from the three-page **Testing.pdf** captured on **26 December 2026** during a local inspection run of the Phase 02 FastAPI + YOLO11n application. They demonstrate the interface, annotated predictions, and report generation.

**Observed test run:** Uploaded `SC.jpg` at a **35% confidence threshold**. The application displayed **four predictions of the “Short” defect class** with confidence scores **79%, 74%, 59%, and 52%**. Reported model inference time was **166 ms** for the processed **1316 × 1337** image. These values are from this particular screenshot, not a reproducible latency benchmark or independently verified ground truth.

<div align="center">

### Annotated inspection canvas · Page 2

<a href="docs/testing/phase02-testing-page-2.webp"><img src="docs/testing/phase02-testing-page-2.webp" alt="Phase 02 website test page 2 showing PCB inspection canvas with four Short defect predictions and colored bounding boxes" width="690" /></a>

<sub>Actual local browser screenshot · bounding boxes and predicted confidence labels (click for full-size)</sub>

### Upload workflow and inspection report · Pages 1 and 3

<table>
  <tr>
    <td align="center" width="50%">
      <a href="docs/testing/phase02-testing-page-1.webp"><img src="docs/testing/phase02-testing-page-1.webp" alt="Phase 02 website test page 1 showing the input workflow, selected SC.jpg image, 35 percent threshold, and model-available status" width="360" /></a>
      <br/><sub>Page 1 — Upload interface and model status</sub>
    </td>
    <td align="center" width="50%">
      <a href="docs/testing/phase02-testing-page-3.webp"><img src="docs/testing/phase02-testing-page-3.webp" alt="Phase 02 website test page 3 showing four Short candidate detections, their confidence scores, model timing, and evaluation context" width="360" /></a>
      <br/><sub>Page 3 — Inspection report and candidate list</sub>
    </td>
  </tr>
</table>

</div>

> **Testing scope:** These images document one successful local end-to-end inference session. They do **not** establish that all four predicted boxes match independently annotated defects, nor that the model generalizes to unfamiliar PCB designs. For measured detection performance, use the [held-out test evaluation](#-clean-split-results).

[Browse all testing screenshots](docs/testing/) · [Phase 02 setup and automated tests](phase2/README.md)

---

## 🗂️ Repository Structure

```text
PCB-Vision-Inspector/
├── src/
│   ├── check_dataset.py
│   ├── check_split_leakage.py
│   ├── select_dataset_samples.py
│   ├── train.py
│   ├── train_improved.py
│   ├── evaluate.py
│   ├── evaluate_experiment.py
│   └── predict.py
├── docs/
│   ├── IMPROVE_DETECTION.md
│   └── clean_split_report.json
├── sample_images/
├── outputs/
│   ├── pcb_baseline/                           # Historical experiment
│   ├── test_evaluation/                        # Historical test results
│   ├── pcb_improved_60e/                       # Earlier overlapping-split run
│   ├── pcb_improved_60e_val_evaluation/
│   ├── pcb_clean_group_60e/                    # Current training metrics
│   ├── pcb_clean_group_60e_val_evaluation/
│   ├── pcb_clean_group_60e_test_evaluation/
│   ├── dataset_samples/
│   └── predictions/
├── data.yaml                                    # Author-specific original dataset path
├── .gitignore
├── LICENSE
└── README.md
```

Datasets, clean-split images, model weights (`*.pt`), and the local clean split builder/manifest are not committed. The repository contains code, experiment summaries, metrics and plots, but not a ready-to-run trained model.

## 🚀 Getting Started

### 1. Clone and install

```powershell
git clone https://github.com/CodeWithOmsai77/PCB-Vision-Inspector.git
cd PCB-Vision-Inspector
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

Install a compatible CUDA/PyTorch build from the [official PyTorch selector](https://pytorch.org/get-started/locally/), then:

```powershell
python -m pip install ultralytics pillow pyyaml
```

### 2. Prepare dataset

Download PKU-Market-PCB source data and construct a **source-family-separated** dataset with matching YOLO labels. Do **not** reuse the original leaking train/validation/test allocation. Expected layout:

```text
PKU-Market-PCB-clean/
├── train/images/    train/labels/
├── valid/images/    valid/labels/
├── test/images/     test/labels/
└── data.yaml
```

Refer to the [split report](docs/clean_split_report.json) for the published allocation counts and seed. **The local splitting script and exact split manifest are not yet published**, so this repository alone cannot reproduce the exact split. Audit potential design-level near-duplicates separately.

The top-level `data.yaml` currently contains a local Windows path for the *original* dataset. For the current experiment, **always pass your cleaned dataset configuration via `--data`**. Older helpers `src/check_dataset.py` and `src/select_dataset_samples.py` also have machine-specific dataset paths.

### 3. Train the cleaned model

```powershell
python src/train_improved.py --data "D:\path\to\PKU-Market-PCB-clean\data.yaml" --epochs 60 --patience 20 --imgsz 640 --batch 4 --name pcb_clean_group_60e
```

The recorded experiment started at batch 4 and was **resumed** with batch 8, 2 data-loader workers and disk caching. See [`args.yaml`](outputs/pcb_clean_group_60e/args.yaml).

### 4. Evaluate the selected checkpoint

```powershell
python src/evaluate_experiment.py --weights outputs/pcb_clean_group_60e/weights/best.pt --data "D:\path\to\PKU-Market-PCB-clean\data.yaml" --split val --imgsz 640 --batch 8
python src/evaluate_experiment.py --weights outputs/pcb_clean_group_60e/weights/best.pt --data "D:\path\to\PKU-Market-PCB-clean\data.yaml" --split test --imgsz 640 --batch 8
```

Keep the test split out of checkpoint and threshold selection. The evaluation script saves `metrics.json` and diagnostic plots in `outputs/`.

### 5. Run a prediction

The committed `src/predict.py` currently loads the old baseline. Set `model_path` to `ROOT / "outputs" / "pcb_clean_group_60e" / "weights" / "best.pt"` and set `image_path` to an existing sample, then:

```powershell
python src/predict.py
```

The sample confidence threshold (`0.10`) is exploratory, not production validated.

## 🛣️ What's Next

### Phase 01 — Dataset audit, training and test evaluation <sub>Completed</sub>

- [x] Validate six-class YOLO annotations and create sample predictions
- [x] Train and document the original five-epoch baseline
- [x] Identify cross-split filename-family leakage and 1,333 exact nested duplicates
- [x] Create a clean split across 693 filename families without altering the original dataset
- [x] Retrain YOLO11n for 60 epochs on the clean split
- [x] Evaluate validation (126 images) and final test (84 images)
- [ ] Audit cross-filename overlap between photos of the same physical PCB design
- [ ] Publish split-generation script and exact file manifest for full reproducibility

### Phase 02 — PCB inspection application <sub>Local application implemented; public frontend online</sub>

- [x] Build the FastAPI backend and responsive browser interface (not Streamlit).
- [x] Upload images and inspect YOLO defect bounding boxes, classes and confidences.
- [x] Adjust the display threshold and export annotated PNG and JSON results.
- [x] Publish the static frontend through GitHub Pages; support optional laptop-hosted inference using Tailscale Funnel.
- [ ] Implement batch inspection and persistent inspection history.
- [ ] Validate on additional independently sourced PCB photographs.
- [ ] Deploy an independently hosted, secured, always-on inference backend.

**Availability:** The GitHub Pages interface stays available, but AI inference requires the local model server and Funnel to be running. See [live website instructions](README_LIVE_WEBSITE.md) and [Phase 02 setup](phase2/README.md).

## 🧰 Tech Stack

<div align="center">
  <img src="https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/PyTorch-EE4C2C?style=flat-square&logo=pytorch&logoColor=white" alt="PyTorch" />
  <img src="https://img.shields.io/badge/Ultralytics-YOLO11n-111827?style=flat-square" alt="Ultralytics YOLO11n" />
  <img src="https://img.shields.io/badge/OpenCV-5C3EE8?style=flat-square&logo=opencv&logoColor=white" alt="OpenCV" />
  <img src="https://img.shields.io/badge/Pillow-3776AB?style=flat-square" alt="Pillow" />
  <img src="https://img.shields.io/badge/Git%20%26%20GitHub-181717?style=flat-square&logo=github&logoColor=white" alt="Git and GitHub" />
</div>

## 🙏 Acknowledgements

- **PKU-Market-PCB** dataset and its contributors.
- [Ultralytics](https://github.com/ultralytics/ultralytics) for the YOLO object-detection framework.
- [PyTorch](https://pytorch.org/) for the deep-learning framework.

---

<div align="center">

**PCB Vision Inspector · Phase 01 + Phase 02**

*From PCB images to AI-assisted defect detection.*

<sub>Phase 02: Interactive local inference implemented; public frontend requires a running backend for predictions.</sub>

</div>


## Evaluation and Threshold Notes

The checked-in `src/predict.py` uses a confidence threshold of `0.10` for visualization, not a validated production operating point. Choose deployment thresholds using validation data and the precision/recall trade-off; do not tune on test data.

- **Current primary results:** clean filename-family-separated dataset, 60-epoch YOLO11n checkpoint, test split of 84 images and 341 defects.
- **Historical baseline:** five epochs, original dataset split with subsequently discovered source-family overlap. Its metrics are retained only for context.
- **Remaining limitations:** potential board-design-level leakage under different filenames, small test sample, misses in spur/spurious-copper classes, and limited performance at higher IoU thresholds.
- **Reproducibility:** model weights and clean-split manifest are not yet published; the GitHub repo contains training/evaluation code, logged settings, summaries and plots.
