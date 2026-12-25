"""Evaluate a specified checkpoint on validation or held-out test data.

Example:
    python src/evaluate_experiment.py --weights outputs/pcb_improved_60e/weights/best.pt --split val
    python src/evaluate_experiment.py --weights outputs/pcb_improved_60e/weights/best.pt --split test

Do not tune epochs, model, or thresholds using the test split.
"""
import argparse
import json
from pathlib import Path

import torch
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parent.parent


def parse_args():
    parser = argparse.ArgumentParser(description="Evaluate a PCB defect detection checkpoint")
    parser.add_argument("--weights", type=Path, required=True, help="Path to trained best.pt")
    parser.add_argument("--data", type=Path, default=ROOT / "data.yaml")
    parser.add_argument("--split", choices=("val", "test"), default="val")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=4)
    parser.add_argument("--workers", type=int, default=0)
    parser.add_argument("--name", default=None, help="Output directory under outputs/")
    return parser.parse_args()


def main():
    args = parse_args()
    weights = args.weights.expanduser().resolve()
    data = args.data.expanduser().resolve()
    if not weights.is_file():
        raise FileNotFoundError(f"Checkpoint not found: {weights}")
    if not data.is_file():
        raise FileNotFoundError(f"Data YAML not found: {data}")

    device = 0 if torch.cuda.is_available() else "cpu"
    name = args.name or f"{weights.parent.parent.name}_{args.split}_evaluation"
    model = YOLO(str(weights))

    # Ultralytics default low validation confidence is retained for comparable AP.
    metrics = model.val(
        data=str(data),
        split=args.split,
        imgsz=args.imgsz,
        batch=args.batch,
        workers=args.workers,
        device=device,
        plots=True,
        project=str(ROOT / "outputs"),
        name=name,
        exist_ok=False,
    )

    report = {
        "checkpoint": str(weights),
        "dataset": str(data),
        "split": args.split,
        "imgsz": args.imgsz,
        "precision": float(metrics.box.mp),
        "recall": float(metrics.box.mr),
        "map50": float(metrics.box.map50),
        "map50_95": float(metrics.box.map),
        "per_class": {},
    }

    names = model.names
    for position, class_index in enumerate(metrics.box.ap_class_index):
        class_index = int(class_index)
        if isinstance(names, dict):
            class_name = names.get(class_index, names.get(str(class_index), str(class_index)))
        else:
            class_name = names[class_index]
        p, r, ap50, ap5095 = metrics.box.class_result(position)
        report["per_class"][class_name] = {
            "precision": float(p),
            "recall": float(r),
            "map50": float(ap50),
            "map50_95": float(ap5095),
        }

    save_dir = Path(metrics.save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)
    report_path = save_dir / "metrics.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"\n{args.split.upper()} EVALUATION")
    for key in ("precision", "recall", "map50", "map50_95"):
        print(f"{key:11s}: {report[key]:.2%}")
    print("\nPer-class metrics:")
    for class_name, values in report["per_class"].items():
        print(f"  {class_name}: P={values['precision']:.2%} R={values['recall']:.2%} "
              f"mAP50={values['map50']:.2%} mAP50-95={values['map50_95']:.2%}")
    print(f"\nSaved report: {report_path}")


if __name__ == "__main__":
    main()
