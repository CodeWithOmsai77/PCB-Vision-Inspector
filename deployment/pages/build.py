"""Build GitHub Pages static frontend. No inference or model code is bundled."""
from __future__ import annotations

import html
import os
import shutil
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "phase2" / "static"
TARGET = ROOT / "_site"


def main() -> None:
    api_base = os.environ.get("PCB_API_BASE_URL", "").strip().rstrip("/")
    if api_base:
        parts = urlsplit(api_base)
        if parts.scheme != "https" or not parts.netloc or parts.username or parts.password or parts.path not in ("", "/") or parts.query or parts.fragment:
            raise ValueError("PCB_API_BASE_URL must be a bare HTTPS origin, e.g. https://api.example.com")

    if TARGET.exists():
        shutil.rmtree(TARGET)
    shutil.copytree(SOURCE, TARGET)
    page = TARGET / "index.html"
    contents = page.read_text(encoding="utf-8")
    placeholder = '<meta name="pcb-api-base" content="">'
    if placeholder not in contents:
        raise RuntimeError("API meta placeholder missing from frontend")
    contents = contents.replace(placeholder,
                                '<meta name="pcb-api-base" content="' + html.escape(api_base, quote=True) + '">')
    page.write_text(contents, encoding="utf-8")
    (TARGET / ".nojekyll").write_text("", encoding="utf-8")
    print("GitHub Pages frontend built; backend configured:", bool(api_base))


if __name__ == "__main__":
    main()
