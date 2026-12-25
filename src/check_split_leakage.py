"""Check exact duplicate PCB image files across train, validation and test splits.

This catches identical file bytes but NOT resized, cropped or augmented variants
derived from the same original PCB. Group all such variants before splitting.
Usage:
    python src/check_split_leakage.py
"""
import argparse
import hashlib
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description="Check split integrity for PCB dataset")
    parser.add_argument("--data", type=Path, default=ROOT / "data.yaml")
    args = parser.parse_args()

    config_path = args.data.expanduser().resolve()
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    root = Path(config.get("path") or config_path.parent).expanduser()
    if not root.is_absolute():
        root = config_path.parent / root

    digest_occurrences = defaultdict(list)
    stem_occurrences = defaultdict(set)
    counts = {}
    for split in ("train", "val", "test"):
        raw_split = config.get(split)
        if not isinstance(raw_split, str):
            raise ValueError(f"Expected a directory path for '{split}' in {config_path}")
        image_dir = Path(raw_split).expanduser()
        if not image_dir.is_absolute():
            image_dir = root / image_dir
        if not image_dir.is_dir():
            raise FileNotFoundError(f"Missing {split} image directory: {image_dir}")

        paths = sorted(p for p in image_dir.rglob("*")
                       if p.is_file() and p.suffix.lower() in IMAGE_EXTS)
        counts[split] = len(paths)
        for path in paths:
            digest_occurrences[file_sha256(path)].append((split, path))
            stem_occurrences[path.stem.lower()].add(split)

    print("Images by split:", counts)
    duplicate_groups = [
        occurrences for occurrences in digest_occurrences.values()
        if len({split for split, _ in occurrences}) > 1
    ]
    duplicate_stems = [stem for stem, splits in stem_occurrences.items()
                       if len(splits) > 1]
    print(f"Exact-byte duplicate groups across different splits: {len(duplicate_groups)}")
    for group in duplicate_groups[:10]:
        print("  " + " | ".join(f"{split}:{path.name}" for split, path in group))
    if len(duplicate_groups) > 10:
        print(f"  ... {len(duplicate_groups)-10} more groups")
    print(f"Filename stems appearing across splits (investigate): {len(duplicate_stems)}")
    for stem in duplicate_stems[:10]:
        print(" ", stem)

    print("\nLIMITATION: A transformed/cropped/augmented copy may have a different hash and filename.")
    print("For reliable evaluation, group augmented variants of the same original PCB BEFORE splitting.")
    if duplicate_groups:
        raise SystemExit("FAIL: exact image duplication across splits. Fix split leakage before training.")
    print("PASS: no exact-byte duplicate image files between splits.")


if __name__ == "__main__":
    main()
