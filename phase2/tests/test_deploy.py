"""Cloud deployment validation. Does not require trained model or network access."""
import os
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient
import phase2.app as module

client = TestClient(module.app)
ROOT = Path(__file__).resolve().parents[2]


def test_readiness_fails_when_checkpoint_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(module, "MODEL_PATH", tmp_path / "not-there.pt")
    response = client.get("/api/ready")
    assert response.status_code == 503


def test_readiness_with_checkpoint(monkeypatch, tmp_path):
    checkpoint = tmp_path / "best.pt"
    checkpoint.write_bytes(b"only presence check")
    monkeypatch.setattr(module, "MODEL_PATH", checkpoint)
    assert client.get("/api/ready").json()["status"] == "ready"


def test_cors_allows_only_pages_origin():
    allowed = client.get(
        "/api/health", headers={"Origin": "https://codewithomsai77.github.io"}
    )
    assert allowed.headers["access-control-allow-origin"] == "https://codewithomsai77.github.io"
    blocked = client.get(
        "/api/health", headers={"Origin": "https://untrusted.example"}
    )
    assert "access-control-allow-origin" not in blocked.headers


def test_rate_limit(monkeypatch):
    monkeypatch.setenv("PCB_PUBLIC", "1")
    monkeypatch.setattr(module, "_PUBLIC_RATE_LIMIT", 1)
    module._CALL_TIMES.clear()
    test_image = {"file": ("bad.jpg", b"not an image", "image/jpeg")}
    first = client.post("/api/predict", files=test_image)
    assert first.status_code == 400
    second = client.post("/api/predict", files=test_image)
    assert second.status_code == 429
    module._CALL_TIMES.clear()


def test_pages_build(tmp_path, monkeypatch):
    from deployment.pages import build
    monkeypatch.setattr(build, "TARGET", tmp_path / "site")
    monkeypatch.setenv("PCB_API_BASE_URL", "https://pcb-backend.example.com")
    build.main()
    page = (build.TARGET / "index.html").read_text(encoding="utf-8")
    assert '<meta name="pcb-api-base" content="https://pcb-backend.example.com">' in page
    assert 'href="./styles.css"' in page
    assert 'src="./app.js"' in page
    for file in ("app.js", "styles.css", "favicon.svg", ".nojekyll"):
        assert (build.TARGET / file).is_file()


def test_pages_build_rejects_insecure_url(tmp_path, monkeypatch):
    from deployment.pages import build
    monkeypatch.setattr(build, "TARGET", tmp_path / "site2")
    monkeypatch.setenv("PCB_API_BASE_URL", "http://insecure.example")
    try:
        build.main()
    except ValueError:
        pass
    else:
        assert False, "Insecure API URL must be rejected"


def test_checkpoint_bootstrap_does_not_fetch_without_url(tmp_path, monkeypatch):
    from deployment.backend import bootstrap
    monkeypatch.setattr(bootstrap, "MODEL_PATH", tmp_path / "best.pt")
    monkeypatch.delenv("PCB_MODEL_URL", raising=False)
    assert bootstrap.main() == 2
    assert not (tmp_path / "best.pt").exists()
