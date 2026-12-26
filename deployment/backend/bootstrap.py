"""Securely download the user's trained model checkpoint at container startup.

No checkpoint is committed to GitHub. Set PCB_MODEL_URL to a direct HTTPS file
URL controlled by the project owner (optionally PCB_MODEL_TOKEN, SHA256).
"""
import hashlib
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

MODEL_PATH = Path(os.getenv("PCB_MODEL_PATH", "/app/model/best.pt"))
MAX_MODEL_BYTES = 150 * 1024 * 1024


def main():
    if MODEL_PATH.is_file():
        print("Model checkpoint already present.")
        return 0
    url = os.getenv("PCB_MODEL_URL", "").strip()
    if not url:
        print("ERROR: PCB_MODEL_URL not configured. The local best.pt file is not in GitHub.", file=sys.stderr)
        return 2
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        print("ERROR: PCB_MODEL_URL must be a valid HTTPS file URL.", file=sys.stderr)
        return 2

    expected_hash = os.getenv("PCB_MODEL_SHA256", "").strip().lower()
    if expected_hash and (len(expected_hash) != 64 or any(c not in "0123456789abcdef" for c in expected_hash)):
        print("ERROR: PCB_MODEL_SHA256 must be a 64-character hex checksum.", file=sys.stderr)
        return 2

    request = urllib.request.Request(url, headers={"User-Agent": "PCB-Vision-Inspector/1.0"})
    token = os.getenv("PCB_MODEL_TOKEN", "")
    if token:
        request.add_header("Authorization", "Bearer " + token)

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp = MODEL_PATH.with_suffix(".part")
    size = 0
    checksum = hashlib.sha256()
    try:
        with urllib.request.urlopen(request, timeout=90) as response, open(temp, "wb") as target:
            if urllib.parse.urlparse(response.geturl()).scheme != "https":
                raise ValueError("Model URL redirect did not use HTTPS")
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_MODEL_BYTES:
                    raise ValueError("Checkpoint exceeds 150 MB")
                checksum.update(chunk)
                target.write(chunk)
        if size < 1000:
            raise ValueError("Downloaded file is too small to be a valid checkpoint")
        if expected_hash and checksum.hexdigest() != expected_hash:
            raise ValueError("Checkpoint SHA256 checksum mismatch")
        temp.replace(MODEL_PATH)
        print(f"Checkpoint downloaded: {size} bytes, SHA256={checksum.hexdigest()}.")
        return 0
    except Exception as exc:
        print("ERROR: Failed to acquire checkpoint: " + str(exc), file=sys.stderr)
        temp.unlink(missing_ok=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
