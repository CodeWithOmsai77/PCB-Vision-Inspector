# Phase 02 — Improve PCB defect detection (experimental)

## Objective

Increase detection recall and mAP@50-95 without creating unacceptable false positives. Do not call precision "accuracy."

### Fixed reference baseline

| Split | Images | Precision | Recall | mAP@50 | mAP@50-95 |
|---|---:|---:|---:|---:|---:|
| Held-out test | 366 | 80.47% | 55.22% | 62.16% | 29.41% |

Baseline: YOLO11n, 5 epochs, 640px images, batch 4, 6 defect classes. The existing scripts and results remain unchanged.

The full dataset and trained checkpoint are not stored on GitHub. New metrics cannot be reported until the model is trained and evaluated locally.

## Step 1 — Validate the dataset

Use PowerShell in the repository directory and activate the project's virtual environment.

    git pull origin main
    python -m pip install ultralytics pillow pyyaml
    python src/check_dataset.py
    python src/check_split_leakage.py

The file data.yaml must point to the existing local PKU-Market-PCB dataset. The original dataset checker also has a hardcoded DATASET_PATH; update it before running.

The leakage checker finds identical image bytes across train/val/test splits, but cannot detect crops, rotations, enhancement variants, or near duplicates. If multiple images were derived from the same PCB image, keep all derivatives in the same split. In particular, inspect whether the "data enhanced version" was split after augmentation.

## Step 2 — Train a longer controlled experiment

Start with the same YOLO11n architecture, 640px input and batch 4 as Phase 01; the main experimental change is more training:

    python src/train_improved.py --epochs 60 --patience 20 --imgsz 640 --batch 4 --name pcb_improved_60e

The script chooses the CUDA GPU when available, sets a fixed seed, saves plots/checkpoints in a new folder (for example outputs/pcb_improved_60e/) and uses early stopping. Ultralytics selects best.pt using validation performance. If the RTX 3050 runs out of GPU memory, retry with --batch 2 (a new experiment, not strictly identical to the baseline).

Do not use the test set to tune the model. More epochs may help because the 5-epoch baseline was still improving, but results are not guaranteed.

## Step 3 — Evaluate validation performance first

    python src/evaluate_experiment.py --weights outputs/pcb_improved_60e/weights/best.pt --split val --imgsz 640 --batch 4

The script prints overall precision, recall, mAP@50, and mAP@50-95, prints per-class metrics, and saves a metrics.json in a new evaluation folder.

Inspect errors by class: missed open circuit, short, missing hole, and the other defects can carry different practical costs.

## Step 4 — Run a second experiment only if useful

If 640px training plateaus and small defects are missed, try higher resolution while keeping the model family:

    python src/train_improved.py --epochs 60 --patience 20 --imgsz 800 --batch 2 --name pcb_improved_800px

Evaluate it on validation with --imgsz 800, then compare recall and mAP@50-95. Higher resolution uses more GPU memory and may not improve results. On limited VRAM, keep batch small. Do not use test metrics to choose between these runs.

## Step 5 — Final test once

After selecting the experiment using validation results:

    python src/evaluate_experiment.py --weights outputs/pcb_improved_60e/weights/best.pt --split test --imgsz 640 --batch 4

Replace the checkpoint and image size with the selected experiment if needed. Record the resulting metrics.json, and compare it against the fixed Phase 01 test numbers.

Report both recall and precision, along with mAP@50 and mAP@50-95, the split, number of test images, model checkpoint, training epochs, and image size. Do not replace the original baseline results with unmeasured estimates.

## Further improvements

- Review false negatives, false positives, per-class support and label quality.
- Address class imbalance with additional real, labeled examples, especially for frequently missed classes.
- If augmentation is changed, run it only on training data and compare experiments on the same validation split.
- Consider yolo11s.pt as a separate capacity experiment if GPU memory permits.
- Use validation data to choose a deployment confidence threshold, then evaluate the frozen configuration once on the test set.
- Re-evaluate on truly new PCB images from a different camera, board, or production run before claiming deployment reliability.

## Experiment status

- [x] Phase 01 reference metrics preserved.
- [x] Reproducible train/evaluate scripts committed.
- [x] Cross-split exact-duplicate checker added.
- [ ] New 60-epoch training executed on local dataset.
- [ ] Validation metrics reviewed.
- [ ] Final held-out test metrics recorded.
