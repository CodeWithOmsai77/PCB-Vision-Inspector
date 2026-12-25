"""Train a new YOLO11n experiment without overwriting the Phase 01 baseline.

Usage (from the repository root):
    python src/train_improved.py --epochs 60 --batch 4 --imgsz 640

The baseline remains under outputs/pcb_baseline. Selection uses validation
metrics; reserve the held-out test split for the final chosen checkpoint.
"""
import argparse
from pathlib import Path

import torch
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parent.parent


def parse_args():
    parser = argparse.ArgumentParser(description="Train a reproducible PCB detection experiment")
    parser.add_argument("--data", type=Path, default=ROOT / "data.yaml")
    parser.add_argument("--model", default="yolo11n.pt", help="Pretrained Ultralytics model, e.g. yolo11n.pt")
    parser.add_argument("--epochs", type=int, default=60, help="Maximum epochs (baseline used only 5)")
    parser.add_argument("--patience", type=int, default=20, help="Early stopping patience in epochs")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=4, help="Reduce to 2 if CUDA runs out of memory")
    parser.add_argument("--workers", type=int, default=0, help="0 works reliably on Windows")
    parser.add_argument("--seed", type=int, default=0, help="Fixed seed to aid comparison")
    parser.add_argument("--name", default="pcb_improved_60e", help="New output run name")
    parser.add_argument("--cos-lr", action="store_true",
                        help="Optional future experiment: cosine LR (off for baseline comparability)")
    return parser.parse_args()


def main():
    args = parse_args()
    data_path = args.data.expanduser().resolve()
    if not data_path.is_file():
        raise FileNotFoundError(f"Dataset configuration not found: {data_path}")
    if args.epochs < 1 or args.patience < 1 or args.batch < 1 or args.imgsz < 32:
        raise ValueError("epochs, patience and batch must be positive; imgsz must be >= 32")

    device = 0 if torch.cuda.is_available() else "cpu"
    print(f"Device: {device}")
    print(f"Dataset config: {data_path}")
    print("Experiment: longer training; same YOLO11n model, image size and batch as baseline by default.")
    print("Do not use test-set results to choose hyperparameters.")

    model = YOLO(args.model)
    model.train(
        data=str(data_path),
        epochs=args.epochs,
        patience=args.patience,
        imgsz=args.imgsz,
        batch=args.batch,
        workers=args.workers,
        device=device,
        seed=args.seed,
        deterministic=True,
        cos_lr=args.cos_lr,
        plots=True,
        project=str(ROOT / "outputs"),
        name=args.name,
        exist_ok=False,  # Create a new experiment directory; never overwrite baseline
    )

    save_dir = Path(model.trainer.save_dir)
    print(f"\nExperiment saved in: {save_dir}")
    print(f"Best validation checkpoint: {save_dir / 'weights' / 'best.pt'}")
    print("Next: evaluate this checkpoint on the validation split first.")


if __name__ == "__main__":
    main()
